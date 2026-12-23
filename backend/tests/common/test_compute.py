"""Accelerator selection: TORCH_DEVICE and the Ollama compute options.

These tests exist because of a specific failure mode that produces no
error at all. Ask for a GPU that is not there and a naive implementation
either crashes deep inside a model load — far from the setting that caused
it — or, worse, quietly runs on CPU while the operator believes a GPU is
in use. The second case corrupts every latency number measured afterwards.

So two properties are pinned here:

1. A **misspelled** device is rejected at boot, loudly, by name.
2. An **unavailable** device degrades to CPU and says so, rather than
   crashing or pretending.

এই দুটো আলাদা জিনিস: ভুল বানান → boot-এ reject; হার্ডওয়্যার নেই → CPU-তে
নেমে আসবে, কিন্তু চুপচাপ নয় — warning দিয়ে।

Note what is NOT asserted: that MPS or CUDA is available. That depends on
the machine running the suite, so asserting it would make the suite pass
or fail for reasons unrelated to the code. Availability is probed, and the
assertion is then made about the *mechanism* conditional on the probe.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.config import Settings


def _settings(**overrides) -> Settings:
    """Build Settings directly, bypassing the .env file.

    `_env_file=None` matters: without it pydantic-settings would read the
    developer's own backend/.env and the test would assert against their
    machine's configuration rather than its own arguments.
    """
    base = {
        "jwt_secret_key": "test-only-secret-not-used-in-any-deployment",
        "_env_file": None,
    }
    return Settings(**{**base, **overrides})


def _torch_installed() -> bool:
    """True when PyTorch can be imported at all.

    CI installs only the base and dev dependencies — torch and
    sentence-transformers live in the `[local]` extra, because a CUDA
    wheel is a gigabyte that a lint-and-unit-test job never executes.
    Device resolution has a third, documented outcome in that
    environment: it returns None and warns. The tests below separate the
    two situations rather than assuming a machine that happens to have
    torch.

    CI-তে torch ইনস্টল করা হয় না। তখন device resolution None ফেরত দেয়
    আর warning দেয় — নিচে সেই আচরণটাও আলাদা করে পরীক্ষা করা হয়েছে।
    """
    try:
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


#: Skips a test whose assertion only has meaning when torch is importable.
requires_torch = pytest.mark.skipif(
    not _torch_installed(),
    reason="PyTorch is not installed; device resolution returns None by design",
)


def _cuda_available() -> bool:
    try:
        import torch
    except ImportError:
        return False
    return torch.cuda.is_available()


def _mps_available() -> bool:
    try:
        import torch
    except ImportError:
        return False
    return bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())


# ── The validator: typos die at boot ─────────────────────────────────


@pytest.mark.parametrize("value", ["auto", "cpu", "mps", "cuda", "cuda:0", "cuda:3"])
def test_valid_devices_are_accepted(value: str) -> None:
    assert _settings(torch_device=value).torch_device == value


@pytest.mark.parametrize("value", ["AUTO", "CUDA", "Mps", " cpu "])
def test_device_is_normalised(value: str) -> None:
    """Case and surrounding whitespace are forgiven; nothing else is.

    An operator editing .env by hand writes `CUDA` as readily as `cuda`,
    and that is not the kind of mistake worth refusing to start over.
    """
    assert _settings(torch_device=value).torch_device == value.strip().lower()


@pytest.mark.parametrize(
    "value",
    [
        "gpu",  # the word people reach for first — but torch has no "gpu"
        "metal",  # the Apple API's name; torch calls the backend "mps"
        "mps:0",  # there is only ever one MPS device, so no index exists
        "cuda:",  # index promised, none given
        "cuda:x",  # index not a number
        "rocm",  # a real backend, but one this project does not wire up
        "",
    ],
)
def test_unknown_device_is_rejected_at_boot(value: str) -> None:
    """A wrong value stops startup instead of silently becoming CPU.

    This is the whole point of the validator. Falling back to CPU for a
    *typo* would mean `TORCH_DEVICE=gpu` appears to work on a GPU host
    while using none of it.
    """
    with pytest.raises(ValidationError) as caught:
        _settings(torch_device=value)
    # The message must name the valid set — an error that only says
    # "invalid" sends the operator to the source code.
    assert "cuda:N" in str(caught.value)


# ── Resolution: unavailable hardware degrades, and says so ───────────


def test_auto_defers_to_the_library() -> None:
    """`auto` resolves to None, meaning "pass no device argument".

    sentence-transformers already picks the best available backend. Any
    detection written here would be a second, worse copy of that logic.
    """
    assert _settings(torch_device="auto").resolve_torch_device() is None


@requires_torch
def test_cpu_resolves_to_cpu() -> None:
    assert _settings(torch_device="cpu").resolve_torch_device() == "cpu"


@requires_torch
def test_cuda_on_a_host_without_cuda_falls_back_loudly(
    caplog: pytest.LogCaptureFixture,
) -> None:
    if _cuda_available():
        pytest.skip("this host has CUDA, so there is no fallback to observe")
    with caplog.at_level("WARNING"):
        assert _settings(torch_device="cuda").resolve_torch_device() == "cpu"
    assert "cuda" in caplog.text.lower()


@requires_torch
def test_mps_on_a_host_without_mps_falls_back_loudly(
    caplog: pytest.LogCaptureFixture,
) -> None:
    if _mps_available():
        pytest.skip("this host has MPS, so there is no fallback to observe")
    with caplog.at_level("WARNING"):
        assert _settings(torch_device="mps").resolve_torch_device() == "cpu"
    assert "mps" in caplog.text.lower()


def test_mps_resolves_to_mps_where_available() -> None:
    if not _mps_available():
        pytest.skip("not an Apple Silicon host")
    assert _settings(torch_device="mps").resolve_torch_device() == "mps"


@requires_torch
def test_out_of_range_cuda_index_does_not_crash(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """`cuda:99` must degrade, never raise.

    A bad index is an operator error in configuration, and configuration
    errors should produce a diagnosable message, not a traceback from
    inside a model load several seconds later.
    """
    with caplog.at_level("WARNING"):
        resolved = _settings(torch_device="cuda:99").resolve_torch_device()
    assert resolved is not None
    assert resolved == "cpu" or resolved.startswith("cuda:")


def test_without_torch_the_device_setting_is_ignored_and_said_so(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With no torch installed, resolution returns None and warns.

    This is the CI environment, and it is a third outcome distinct from
    "asked for CPU" and "asked for a GPU that is missing". Returning None
    means "pass no device argument"; the warning names the setting that
    was ignored and how to make it effective, because a silently ignored
    accelerator setting is exactly the failure this module exists to
    prevent.

    torch ইনস্টল না থাকলে setting-টা উপেক্ষা করা হয় — কিন্তু চুপচাপ নয়,
    warning-এ সেটিংয়ের নাম আর সমাধান দুটোই বলা থাকে।
    """
    if _torch_installed():
        pytest.skip("this host has PyTorch, so there is nothing to ignore")
    with caplog.at_level("WARNING"):
        assert _settings(torch_device="cpu").resolve_torch_device() is None
    assert "TORCH_DEVICE" in caplog.text
    assert "not installed" in caplog.text


# ── Rerank batch size: one override, one default ─────────────────────


def test_rerank_batch_size_defaults_to_the_reranker_setting() -> None:
    s = _settings(reranker_batch_size=16)
    assert s.torch_rerank_batch_size is None
    assert s.effective_rerank_batch_size == 16


def test_torch_rerank_batch_size_overrides_it() -> None:
    """The accelerator-specific override wins when present.

    A GPU tolerates a far larger batch than a CPU, so the batch size is
    a property of the device, not of the reranker — hence a separate knob
    that leaves RERANKER_BATCH_SIZE alone as the portable default.
    """
    s = _settings(reranker_batch_size=16, torch_rerank_batch_size=128)
    assert s.effective_rerank_batch_size == 128


# ── Ollama options: a preference, expressed in Ollama's own vocabulary ─


def test_auto_sends_no_options() -> None:
    """`auto` must send an empty dict, not `num_gpu: 0` or any default.

    Sending nothing lets Ollama do its own placement, which is correct far
    more often than a guess made here. Sending `num_gpu: 0` by accident
    would force CPU on every host — a silent, large slowdown.
    """
    assert _settings(llm_accelerator="auto").ollama_compute_options() == {}


def test_cpu_forces_zero_gpu_layers() -> None:
    assert _settings(llm_accelerator="cpu").ollama_compute_options()["num_gpu"] == 0


def test_gpu_requests_every_layer() -> None:
    """999 is Ollama's idiom for "offload as many layers as fit"."""
    assert _settings(llm_accelerator="gpu").ollama_compute_options()["num_gpu"] == 999


def test_explicit_layer_count_beats_the_accelerator_mode() -> None:
    """LLM_GPU_LAYERS is the precise knob, so it wins over the coarse one.

    This is the setting for a model slightly too large for the available
    VRAM: offload most layers, leave the rest on CPU. A mode of `cpu` or
    `gpu` cannot express that, so an explicit count must not be overridden
    by one.
    """
    options = _settings(llm_accelerator="cpu", llm_gpu_layers=20).ollama_compute_options()
    assert options["num_gpu"] == 20


def test_thread_and_gpu_index_pass_through_only_when_set() -> None:
    bare = _settings(llm_accelerator="gpu").ollama_compute_options()
    assert "num_thread" not in bare
    assert "main_gpu" not in bare

    tuned = _settings(
        llm_accelerator="gpu", llm_cpu_threads=8, llm_main_gpu=1
    ).ollama_compute_options()
    assert tuned["num_thread"] == 8
    assert tuned["main_gpu"] == 1


def test_unknown_accelerator_is_rejected_at_boot() -> None:
    with pytest.raises(ValidationError):
        _settings(llm_accelerator="metal")
