"""Context compression for long tool outputs (span `agent.summarize`)."""
import agent  # noqa: F401  (puts the Phase 1 backend on sys.path)
from agent.config import agent_model, google_api_key
from rag.config import chat_rate_limiter

from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langchain_google_genai import ChatGoogleGenerativeAI

SUMMARY_PROMPT = """Summarize the following loan-system data for a loan officer.
Keep every application ID, applicant name, status, loan type, amount and count exactly as written.
Drop repetition and formatting noise. Use short lines. Do not add facts that are not in the data.

DATA:
{text}

SUMMARY:"""


def _message_text(message) -> str:
    # Gemini 3 models return a list of content blocks; `.text` joins the text parts.
    text = getattr(message, "text", None)
    if callable(text):
        text = text()
    return (text if isinstance(text, str) else str(message.content)).strip()


def _first_lines(text: str) -> str:
    """Fallback when the model is unavailable: the first whole lines that fit in half the text, plus a note.

    Whole lines (never a row cut in half), and the note says how much was dropped.
    """
    lines, kept, size = text.splitlines(), [], 0
    for line in lines:
        if size + len(line) + 1 > len(text) // 2:
            break
        kept.append(line)
        size += len(line) + 1
    note = f"… (summary unavailable; showing the first {len(kept)} of {len(lines)} lines)"
    summary = "\n".join([*kept, note])
    return summary if len(summary) < len(text) else text[: max(1, len(text) // 2)]


def summarize_text(text: str) -> str:
    """Return a concise summary of `text` that is shorter than the input.

    If the model is unavailable, falls back to a truncated copy so callers never fail on long context.
    """
    tracer = get_tracer("agent.summarizer")
    log = get_logger("agent.summarizer").bind(poc_id="POC-01", phase=3)
    with tracer.start_as_current_span("agent.summarize") as span:
        span.set_attribute("summarize.input_length", len(text))
        try:
            llm = ChatGoogleGenerativeAI(
                model=agent_model(), google_api_key=google_api_key(), temperature=0, rate_limiter=chat_rate_limiter(),
            )
            summary = _message_text(llm.invoke(SUMMARY_PROMPT.format(text=text)))
        except Exception as exc:  # noqa: BLE001  (summaries are best-effort)
            log.warning("summarize_failed", operation="summarize_text", status="error", error=str(exc)[:200])
            summary = ""
        if not summary or len(summary) >= len(text):
            summary = _first_lines(text)
        span.set_attribute("summarize.output_length", len(summary))
        span.set_attribute("summarize.compression_ratio", round(len(summary) / max(1, len(text)), 4))
    log.info("context_summarized", operation="summarize_text", input_length=len(text), output_length=len(summary))
    return summary
