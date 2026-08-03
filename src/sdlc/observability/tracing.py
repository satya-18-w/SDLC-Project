"""OpenTelemetry setup for the graph, sandbox, MCP, and HTTP layers
(docs/SECURITY.md §8: "OpenTelemetry traces for the graph, agents, sandbox,
and MCP calls").

No collector configured (the default) -> spans are still created (so
`get_tracer(...).start_as_current_span(...)` call sites are always real,
never conditionally skipped) but the `TracerProvider` has zero span
processors, so they're dropped rather than exported anywhere - a genuine
no-op, not a fake one. Set `OTEL_EXPORTER_OTLP_ENDPOINT` to export to a real
collector, or `OTEL_CONSOLE_EXPORT=true` for local debugging via stdout.
"""
from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor

_tracer = trace.get_tracer("sdlc")


def build_tracer_provider(*, service_name: str, otlp_endpoint: str, console_export: bool) -> TracerProvider:
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    if otlp_endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint)))
    elif console_export:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    return provider


def setup_tracing(app, settings) -> None:
    """Call once at app-creation time (not per-request/lifespan) - see
    `api/main.py`. `set_tracer_provider` is a process-global, one-shot call;
    calling it more than once is a silent no-op with a warning, which is
    exactly why this must run exactly once regardless of how many times
    tests import/construct the FastAPI app."""
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    provider = build_tracer_provider(
        service_name=settings.otel_service_name,
        otlp_endpoint=settings.otel_exporter_otlp_endpoint,
        console_export=settings.otel_console_export,
    )
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)


def get_tracer():
    """Returns a `ProxyTracer` bound to whatever provider is (or later
    becomes) the global one - safe to call at import time in any module,
    before `setup_tracing` has necessarily run yet (see the OTel API's
    proxy-tracer design)."""
    return _tracer
