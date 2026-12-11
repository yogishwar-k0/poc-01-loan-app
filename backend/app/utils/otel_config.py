"""OpenTelemetry setup with a capsys-safe ConsoleSpanExporter.

`ConsoleSpanExporter` normally captures sys.stdout when constructed, so spans would
bypass pytest's capsys. We pass a proxy that resolves sys.stdout at emit time and use
SimpleSpanProcessor so spans are written synchronously when they end.
"""
import os
from collections.abc import Iterator
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from app.config import get_otel_service_name, get_phase, get_poc_id, otel_console_export_enabled
from app.utils.logging_config import _DynamicStdout


def _single_line(span) -> str:
    return span.to_json(indent=None) + os.linesep


def setup_tracing() -> TracerProvider:
    """Install the SDK TracerProvider once; repeated calls return the existing provider."""
    current = trace.get_tracer_provider()
    if isinstance(current, TracerProvider):
        return current
    provider = TracerProvider(
        resource=Resource.create(
            {"service.name": get_otel_service_name(), "poc.id": get_poc_id(), "poc.phase": get_phase()}
        )
    )
    if otel_console_export_enabled():
        provider.add_span_processor(
            SimpleSpanProcessor(ConsoleSpanExporter(out=_DynamicStdout(), formatter=_single_line))
        )
    trace.set_tracer_provider(provider)
    return provider


def get_tracer(name: str = "poc-01-loan-app"):
    setup_tracing()
    return trace.get_tracer(name)


@contextmanager
def db_span(operation: str, table: str) -> Iterator[trace.Span]:
    with get_tracer("app.db").start_as_current_span("db.query") as span:
        span.set_attribute("db.operation", operation)
        span.set_attribute("db.table", table)
        yield span


def instrument_app(app) -> None:
    setup_tracing()
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)
