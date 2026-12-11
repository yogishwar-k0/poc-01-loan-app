"""Phase 3 context-engineering tests: TC-01-P3-CTX-01..04."""
from agent.prompts import LOAN_AGENT_SYSTEM_PROMPT, REACT_PROMPT
from agent.summarizer import summarize_text
from agent.tools import _summarize_if_long
from tests.live_helpers import requires_gemini


def _long_listing() -> str:
    rows = [
        f"- #{i} | Applicant {i} | {('personal', 'home', 'auto')[i % 3]} | ₹{(i + 1) * 75_000:,} | "
        f"{('submitted', 'under_review', 'approved')[i % 3]} | submitted 2026-12-{(i % 28) + 1:02d}"
        for i in range(1, 60)
    ]
    return "Found 59 application(s).\n" + "\n".join(rows)


def test_tc_01_p3_ctx_01_system_prompt():
    """TC-01-P3-CTX-01: the system prompt defines the role and when to use tools."""
    prompt = LOAN_AGENT_SYSTEM_PROMPT.lower()

    assert len(LOAN_AGENT_SYSTEM_PROMPT) > 200
    for term in ("loan", "assistant", "when"):
        assert term in prompt
    assert "when to use" in prompt


@requires_gemini
def test_tc_01_p3_ctx_02_summarize_long_text():
    """TC-01-P3-CTX-02: long tool output is compressed to a shorter, non-empty summary."""
    long_text = _long_listing()
    assert len(long_text) > 2000

    summary = summarize_text(long_text)

    assert 0 < len(summary) < len(long_text)


def test_tc_01_p3_ctx_03_short_text_unchanged():
    """TC-01-P3-CTX-03: output under the 2000-char threshold is passed through untouched."""
    short_text = "Found 2 application(s).\n- #1 | Ravi Kumar | personal | ₹5,00,000 | submitted"

    assert _summarize_if_long(short_text) == short_text


def test_tc_01_p3_ctx_04_react_prompt_renders():
    """TC-01-P3-CTX-04: the ReAct template has all agent variables and renders cleanly."""
    assert {"tools", "tool_names", "input", "agent_scratchpad"} <= set(REACT_PROMPT.input_variables)

    rendered = REACT_PROMPT.format(tools="t1: does x", tool_names="t1", input="Hello?", agent_scratchpad="")

    assert "Question: Hello?" in rendered
    assert "{" not in rendered.split("You have access")[0], "unescaped braces in the system prompt"
