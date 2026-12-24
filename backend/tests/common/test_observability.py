"""Metrics and tracing: the properties that would otherwise fail silently.

Instrumentation is the kind of code nobody notices is broken, because a
missing counter looks exactly like a quiet system. Four properties are
pinned here, each chosen because breaking it produces no error anywhere:

1. **Label cardinality is bounded.** A raw URL path used as a label grows
   one permanently retained time series per distinct path, which a
   scanner can drive without limit. Only route templates may be labels.
2. **A stage that raises is still timed.** Otherwise the histogram
   silently describes only the requests that succeeded, and a stage that
   fails slowly — the one worth seeing — is invisible.
3. **Nothing sensitive reaches the exposition.** No question text, no
   email, no document id.
4. **Tracing degrades rather than breaks.** Enabled without the SDK
   installed must mean "no traces", never "no service".

এই চারটে বৈশিষ্ট্য ভাঙলে কোনো error হয় না — শুধু ভুল বা ফাঁকা তথ্য আসে।
তাই এগুলোই আলাদা করে পরীক্ষা করা হয়েছে।
"""

from __future__ import annotations

import pytest

from src.common import metrics
from src.common.tracing import configure_tracing, reset_for_tests, tracing_active
from src.config import Settings


def _settings(**overrides) -> Settings:
    """Settings built from arguments only, never from the developer's .env."""
    base = {
        "jwt_secret_key": "test-only-secret-not-used-in-any-deployment",
        "_env_file": None,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


# ── 1. Cardinality ────────────────────────────────────────────────────


def test_a_status_code_is_reduced_to_its_class() -> None:
    """201 and 204 share one series; an alert fires on "5xx", never on 503."""
    assert metrics.status_class(200) == "2xx"
    assert metrics.status_class(204) == "2xx"
    assert metrics.status_class(404) == "4xx"
    assert metrics.status_class(503) == "5xx"


def test_excluded_paths_are_parsed_into_a_set() -> None:
    """Consulted on every request, so membership must be constant time."""
    settings = _settings(metrics_exclude_paths=" /api/v1/health , /api/v1/metrics ,")
    assert settings.metrics_excluded_paths == frozenset({"/api/v1/health", "/api/v1/metrics"})
    assert isinstance(settings.metrics_excluded_paths, frozenset)


def test_the_http_series_carry_only_the_three_intended_labels() -> None:
    """A fourth label added later would multiply every series silently."""
    assert metrics.http_requests_total._labelnames == ("method", "route", "status")
    assert metrics.http_request_duration_seconds._labelnames == ("method", "route")


# ── 2. A failing stage is still measured ──────────────────────────────


def test_a_stage_that_raises_is_still_timed() -> None:
    """The slow failure is the interesting sample; dropping it hides it."""
    before = _histogram_count(metrics.STAGE_RETRIEVE)

    with pytest.raises(ZeroDivisionError), metrics.observe_stage(metrics.STAGE_RETRIEVE):
        _ = 1 / 0

    assert _histogram_count(metrics.STAGE_RETRIEVE) == before + 1


def test_a_stage_that_succeeds_is_timed_once_not_twice() -> None:
    before = _histogram_count(metrics.STAGE_GENERATE)
    with metrics.observe_stage(metrics.STAGE_GENERATE):
        pass
    assert _histogram_count(metrics.STAGE_GENERATE) == before + 1


def _histogram_count(stage: str) -> float:
    """Samples recorded for one stage, read from the live registry."""
    for metric in metrics.REGISTRY.collect():
        if metric.name != "clauselens_rag_stage_duration_seconds":
            continue
        for sample in metric.samples:
            if sample.name.endswith("_count") and sample.labels.get("stage") == stage:
                return sample.value
    return 0.0


# ── 3. Nothing sensitive is exposed ───────────────────────────────────


def test_the_exposition_contains_no_free_text_label() -> None:
    """Every label in the output comes from a fixed vocabulary.

    Asserted structurally rather than by grepping for a secret: a grep
    passes as soon as this particular test's data is absent, while this
    fails the moment someone adds a label that could hold a question, an
    email or a document id.
    """
    allowed = {
        "method",
        "route",
        "status",
        "stage",
        "outcome",
        "guardrail",
        "version",
        "app_env",
        "llm_provider",
        "embedding_provider",
        "le",  # histogram bucket boundary, added by the client library
        "quantile",
    }
    seen: set[str] = set()
    for metric in metrics.REGISTRY.collect():
        for sample in metric.samples:
            seen.update(sample.labels)
    assert seen <= allowed, f"unexpected metric label(s): {sorted(seen - allowed)}"


def test_the_outcome_vocabulary_is_closed() -> None:
    """Abstention is an outcome, not an error — and the set does not grow."""
    assert {
        metrics.OUTCOME_ANSWERED,
        metrics.OUTCOME_ABSTAINED,
        metrics.OUTCOME_FAILED,
    } == {"answered", "abstained", "failed"}


def test_rendering_produces_the_prometheus_text_format() -> None:
    metrics.ask_outcomes.labels(outcome=metrics.OUTCOME_ANSWERED).inc()
    body = metrics.render_latest().decode()
    assert "# TYPE clauselens_ask_outcomes_total counter" in body
    assert 'clauselens_ask_outcomes_total{outcome="answered"}' in body


# ── 4. Tracing degrades, never breaks ─────────────────────────────────


def test_tracing_disabled_installs_nothing() -> None:
    reset_for_tests()
    assert configure_tracing(app=None, settings=_settings()) is False  # type: ignore[arg-type]
    assert tracing_active() is False


def test_tracing_enabled_without_the_sdk_does_not_raise(monkeypatch) -> None:
    """A missing optional dependency must not take the service down.

    The import is forced to fail rather than the package being
    uninstalled, so the test states the same thing on a machine that has
    the `otel` extra and on one that does not.
    """
    import builtins

    real_import = builtins.__import__

    def refuse_opentelemetry(name: str, *args, **kwargs):
        if name.startswith("opentelemetry"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", refuse_opentelemetry)
    reset_for_tests()

    assert configure_tracing(app=None, settings=_settings(tracing_enabled=True)) is False  # type: ignore[arg-type]
    assert tracing_active() is False


def test_production_refuses_an_open_metrics_endpoint() -> None:
    """Metrics on, no token, production → refuse to boot.

    Request rate, error rate and abstention rate are operational
    intelligence about a compliance system. None of it is customer data;
    all of it is worth a password.
    """
    with pytest.raises(ValueError, match="METRICS_TOKEN"):
        _settings(
            app_env="production",
            metrics_enabled=True,
            metrics_token="",
            jwt_secret_key="x" * 40,
            postgres_password="a-real-password",
            enable_api_docs=False,
            cookie_secure=True,
            demo_admin_password="not-the-default",
        )
