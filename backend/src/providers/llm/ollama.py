"""Ollama — local, free, offline, private. The default.

Why this is the default rather than a cloud provider: the evaluation
harness is the point of this project, and a harness you hesitate to run
because each sweep costs money is a harness that does not get run. A local
model makes measurement free, so it happens constantly.

Any pulled model works. ``ollama list`` shows what is available; set
``OLLAMA_MODEL`` and restart. No code changes.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator

import httpx

from src.common.logging import get_logger
from src.config import LLMSpec, get_settings
from src.exceptions import LLMError, LLMTimeoutError, LLMUnavailableError
from src.llm.client import LLMClient, LLMResponse, Usage

log = get_logger(__name__)


class OllamaClient(LLMClient):
    provider_name = "ollama"
    #: Genuinely incremental: Ollama streams one JSON object per token.
    supports_token_streaming = True

    def __init__(self, spec: LLMSpec) -> None:
        super().__init__(spec)
        settings = get_settings()
        self._host = settings.ollama_host.rstrip("/")
        self._keep_alive = settings.ollama_keep_alive
        self._num_ctx = settings.ollama_num_ctx
        #: GPU offload, main device and CPU threads, from section 21b.
        #: Sent per request, so a change takes effect on the next call —
        #: no Ollama restart, no container rebuild.
        self._compute_options = settings.ollama_compute_options()

    def _payload(
        self,
        prompt: str,
        system: str | None,
        temperature: float,
        max_tokens: int,
        *,
        stream: bool,
    ) -> dict[str, object]:
        """The request body, built once for both call shapes.

        Streaming and non-streaming differ by one field. Building the body
        twice is how the two drift apart, and a drift here is silent: the
        streamed answer would be produced under different options from the
        measured one, so the number in the evaluation report would no
        longer describe what a user sees.

        দুই জায়গায় body বানালে একসময় তারা আলাদা হয়ে যায় — তখন মাপা উত্তর আর
        দেখানো উত্তর আলাদা configuration-এ তৈরি হতো।
        """
        payload: dict[str, object] = {
            "model": self.spec.model,
            "prompt": prompt,
            "stream": stream,
            # Keeps the model resident between calls. Without this an
            # evaluation sweep pays the multi-second load cost per question.
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": self._num_ctx,
                # Empty when LLM_ACCELERATOR=auto: Ollama's own choice is
                # better than anything guessed here, so nothing is sent.
                **self._compute_options,
            },
        }
        if system:
            payload["system"] = system
        return payload

    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        payload = self._payload(prompt, system, temperature, max_tokens, stream=False)

        try:
            with httpx.Client(timeout=self.spec.timeout_seconds) as client:
                response = client.post(f"{self._host}/api/generate", json=payload)
        except httpx.ConnectError as exc:
            raise LLMUnavailableError(
                f"Cannot reach Ollama at {self._host}. Start it with `ollama serve`, "
                "or switch LLM_PROVIDER to 'echo' for an offline stub."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(
                f"Ollama timed out after {self.spec.timeout_seconds}s. A large "
                "model on CPU can exceed this — raise LLM_TIMEOUT_SECONDS or "
                "choose a smaller model."
            ) from exc

        if response.status_code == 404:
            raise LLMError(
                f"Model '{self.spec.model}' is not pulled. Run: ollama pull {self.spec.model}"
            )
        if response.status_code >= 400:
            raise LLMError(f"Ollama returned {response.status_code}: {response.text[:300]}")

        data = response.json()
        return LLMResponse(
            text=(data.get("response") or "").strip(),
            # Ollama reports exact counts, so no estimation is needed.
            usage=Usage(
                prompt_tokens=int(data.get("prompt_eval_count", 0)),
                completion_tokens=int(data.get("eval_count", 0)),
                estimated=False,
            ),
            model=self.spec.model,
            provider=self.provider_name,
            finish_reason=str(data.get("done_reason", "")),
        )

    def stream_complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> Iterator[str]:
        """Yield each piece of the answer as Ollama produces it.

        Deliberately NOT retried. A retry would restart generation after
        part of the answer had already been shown, and the reader would
        see one answer replaced by another with no explanation — worse
        than a visible failure. Transient failures are retried on the
        measured, non-streaming path, which is the one every published
        number comes from.

        Usage is recorded from the final frame, so a streamed answer still
        appears in the cost report rather than being free by accident.

        এখানে retry নেই: অর্ধেক উত্তর দেখানোর পর আবার শুরু করলে পাঠক এক
        উত্তরের জায়গায় আরেকটা দেখতেন, কোনো ব্যাখ্যা ছাড়া।
        """
        temp = self.spec.temperature if temperature is None else temperature
        limit = max_tokens or self.spec.max_tokens
        payload = self._payload(prompt, system, temp, limit, stream=True)
        started = time.perf_counter()
        usage = Usage(calls=1)

        try:
            with (
                httpx.Client(timeout=self.spec.timeout_seconds) as client,
                client.stream("POST", f"{self._host}/api/generate", json=payload) as response,
            ):
                if response.status_code >= 400:
                    # The body must be read before it can be reported:
                    # a streamed response has no `.text` until then.
                    response.read()
                    raise LLMError(f"Ollama returned {response.status_code}: {response.text[:300]}")
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        frame = json.loads(line)
                    except json.JSONDecodeError:
                        # One malformed frame must not discard the
                        # answer that has already been produced.
                        log.warning("Skipped a malformed Ollama stream frame")
                        continue
                    piece = frame.get("response") or ""
                    if piece:
                        yield piece
                    if frame.get("done"):
                        usage.prompt_tokens = int(frame.get("prompt_eval_count", 0))
                        usage.completion_tokens = int(frame.get("eval_count", 0))
        except httpx.ConnectError as exc:
            raise LLMUnavailableError(
                f"Cannot reach Ollama at {self._host}. Start it with `ollama serve`, "
                "or switch LLM_PROVIDER to 'echo' for an offline stub."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(
                f"Ollama timed out after {self.spec.timeout_seconds}s while streaming."
            ) from exc
        finally:
            usage.latency_ms = (time.perf_counter() - started) * 1000
            self.usage.add(usage)

    def health(self) -> tuple[bool, str]:
        """Reachable, and is the configured model actually present?

        Checking model presence matters: a running daemon without the
        model produces a 404 on the first real question, which is a much
        worse place to find out.
        """
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self._host}/api/tags")
                response.raise_for_status()
                available = {m.get("name", "") for m in response.json().get("models", [])}
        except Exception as exc:
            return False, f"unreachable at {self._host}: {type(exc).__name__}"

        if self.spec.model in available:
            return True, "ok"
        # Ollama reports "llama3.1:8b"; a config of "llama3.1" should still
        # be recognised as present rather than reported missing.
        base = self.spec.model.split(":")[0]
        if any(name.split(":")[0] == base for name in available):
            return True, f"ok (tag differs from '{self.spec.model}')"
        return False, (
            f"model '{self.spec.model}' not pulled — available: {sorted(available) or 'none'}"
        )
