"""Helpers shared by the four underwriting agents: activation spans, state updates and the LLM text call."""
import time
from contextlib import contextmanager

import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from agent.config import google_api_key
from agent.summarizer import _message_text
from multi_agent.config import agent_model
from multi_agent.state import LoanProcessingState
from rag.config import chat_rate_limiter

from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langchain_google_genai import ChatGoogleGenerativeAI


@contextmanager
def activation(agent_name: str):
    """Span `agent.<name>.activate` with `agent.name` and `agent.duration_ms`, plus start/finish log lines."""
    log = get_logger(f"multi_agent.{agent_name}").bind(poc_id=get_poc_id(), phase=5, agent=agent_name)
    start = time.perf_counter()
    log.info("agent_started", operation=f"{agent_name}_started")
    with get_tracer("multi_agent").start_as_current_span(f"agent.{agent_name}.activate") as span:
        span.set_attribute("agent.name", agent_name)
        try:
            yield span
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            span.set_attribute("agent.duration_ms", duration_ms)
            log.info("agent_finished", operation=f"{agent_name}_finished", duration_ms=duration_ms)


def update(state: LoanProcessingState, agent_name: str, message: str, **changes) -> LoanProcessingState:
    """A new state with `changes` applied, the agent's message appended and `current_agent` set.

    Never mutates `state`: prior keys are preserved through `{**state, ...}`.
    """
    return {
        **state,
        **changes,
        "messages": [*state.get("messages", []), {"agent": agent_name, "message": message}],
        "current_agent": agent_name,
    }


def write_text(prompt: str, temperature: float = 0) -> str | None:
    """Ask Gemini for a short piece of prose. Returns None on any failure so callers can use a template."""
    log = get_logger("multi_agent.llm").bind(poc_id=get_poc_id(), phase=5)
    try:
        llm = ChatGoogleGenerativeAI(
            model=agent_model(), google_api_key=google_api_key(), temperature=temperature,
            rate_limiter=chat_rate_limiter(),
        )
        return _message_text(llm.invoke(prompt)) or None
    except Exception as exc:  # noqa: BLE001  (prose is best-effort; the numbers and decision never depend on it)
        log.warning("llm_unavailable", operation="write_text", status="error", error_type=type(exc).__name__,
                    error=str(exc)[:200])
        return None
