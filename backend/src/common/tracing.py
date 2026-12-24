"""OpenTelemetry tracing, optional and off by default.

**Why optional.** The OTel SDK and its OTLP exporter pull in protobuf and
a transport stack. An operator running this locally on Ollama, which is
the default and the documented path, gains nothing from them. Tracing
lives behind the ``otel`` extra and a setting, and this module imports
nothing from OpenTelemetry until tracing is actually switched on.

**Why a no-op is returned rather than raising.** Instrumentation must
never be the reason a request fails. If tracing is enabled but the SDK is
not installed, this module logs that once and carries on untraced: a
missing trace is an inconvenience, a 500 on every question is an outage.

**What this does NOT do.** No span attribute carries question text,
answer text, a passage or a user identity. The same boundary as metrics,
for the same reason: a trace backend is not an audit trail, it is a
performance tool with different access control and different retention.

tracing ঐচ্ছিক ও ডিফল্টে বন্ধ। চালু থাকলেও SDK না থাকলে কাজ থেমে যায় না —
একবার লগ করে বিনা-trace-এ চলে। কোনো span-এ প্রশ্ন, উত্তর, passage বা
ব্যবহারকারীর পরিচয় রাখা হয় না।
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.common.logging import get_logger

if TYPE_CHECKING:  # pragma: no cover - typing only
    from fastapi import FastAPI

    from src.config import Settings

log = get_logger(__name__)

_configured = False


def configure_tracing(app: FastAPI, settings: Settings) -> bool:
    """Install tracing if it is enabled and the SDK is present.

    Returns whether tracing ended up active, so the caller can report the
    truth on ``/health`` rather than repeating the setting and implying
    something that may not have happened.

    Called once from the application lifespan. Idempotent, because the
    test suite builds the application repeatedly in one process and a
    second provider registration would be ignored with a warning anyway.
    """
    global _configured

    if not settings.tracing_enabled or _configured:
        return _configured

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
    except ImportError:
        log.warning(
            "TRACING_ENABLED is true but the OpenTelemetry SDK is not "
            "installed. Continuing without traces; install it with "
            "`pip install -e '.[otel]'`."
        )
        return False

    provider = TracerProvider(
        resource=Resource.create({"service.name": settings.otel_service_name}),
        sampler=TraceIdRatioBased(settings.otel_sample_ratio),
    )
    # Batched, not simple: a synchronous export on the request path would
    # add the collector's latency to every answer, and a collector that
    # is slow would then look like an application that is slow.
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint))
    )
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)

    _configured = True
    log.info(
        "Tracing enabled: exporting to %s as %s",
        settings.otel_exporter_otlp_endpoint,
        settings.otel_service_name,
    )
    return True


def tracing_active() -> bool:
    """Whether :func:`configure_tracing` actually installed a provider."""
    return _configured


def reset_for_tests() -> None:
    """Forget that tracing was configured.

    Exists only so a test can assert both branches in one process. Named
    for what it is, rather than hidden behind a leading underscore and
    discovered later by someone wondering why the second test passed.
    """
    global _configured
    _configured = False


__all__: list[str] = ["configure_tracing", "reset_for_tests", "tracing_active"]
