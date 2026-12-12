"""Phase 3 ReAct agent: Gemini + the 5 loan tools, traced to LangSmith project AI-Readiness-POC-01-P3."""
import time

import agent  # noqa: F401  (puts the Phase 1 backend on sys.path)
from agent.config import LANGSMITH_PROJECT, agent_model, google_api_key
from agent.prompts import REACT_PROMPT
from agent.tools import TOOLS
from rag.config import chat_rate_limiter

from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langchain_classic.agents import AgentExecutor, create_react_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langsmith import traceable

PARSING_ERROR_HINT = (
    "Invalid format. Reply with either 'Action:' and 'Action Input:' lines for one tool, "
    "or 'Thought: I now know the final answer' followed by 'Final Answer:'."
)


def build_agent() -> AgentExecutor:
    llm = ChatGoogleGenerativeAI(
        model=agent_model(),
        google_api_key=google_api_key() or "missing-google-api-key",
        temperature=0,
        rate_limiter=chat_rate_limiter(),
    )
    react_agent = create_react_agent(llm, TOOLS, REACT_PROMPT)
    return AgentExecutor(
        agent=react_agent,
        tools=TOOLS,
        max_iterations=8,
        handle_parsing_errors=PARSING_ERROR_HINT,
        return_intermediate_steps=True,
    )


def _tool_input(action) -> str:
    value = action.tool_input
    return value if isinstance(value, str) else str(value)


@traceable(
    name="loan_agent_query",
    tags=["phase-3", "agent"],
    metadata={"poc_id": "POC-01", "phase": 3},
    project_name=LANGSMITH_PROJECT,
)
def run_agent(query: str, executor: AgentExecutor) -> dict:
    """Run one query through the agent.

    Returns `{"output", "intermediate_steps", "tools_used"}`. Emits one `agent.reasoning` span per step.
    """
    tracer = get_tracer("agent.executor")
    poc_id = get_poc_id()
    log = get_logger("agent.executor").bind(poc_id=poc_id, phase=3)
    start = time.perf_counter()
    if not (query or "").strip():
        return {"output": "Please ask a question about a loan application or loan policy.",
                "intermediate_steps": [], "tools_used": []}

    log.info("agent_query_received", operation="agent_query_received", query_length=len(query))
    try:
        result = executor.invoke(
            {"input": query},
            config={"run_name": "loan_agent_executor", "tags": ["phase-3", "agent"],
                    "metadata": {"poc_id": poc_id, "phase": 3}},
        )
    except Exception as exc:
        log.error("agent_error", operation="agent_query", status="error", error_type=type(exc).__name__,
                  error=str(exc)[:500], duration_ms=round((time.perf_counter() - start) * 1000, 2))
        raise

    steps = result.get("intermediate_steps", [])
    for index, (action, observation) in enumerate(steps, 1):
        with tracer.start_as_current_span("agent.reasoning") as span:
            span.set_attribute("agent.step", index)
            span.set_attribute("agent.thought", (getattr(action, "log", "") or "")[:200])
            span.set_attribute("agent.tool", getattr(action, "tool", ""))
            span.set_attribute("agent.observation_length", len(str(observation)))

    tools_used = [action.tool for action, _ in steps if getattr(action, "tool", "") != "_Exception"]
    log.info("agent_query_completed", operation="agent_query", steps=len(steps), tools_used=tools_used,
             output_length=len(result.get("output", "")),
             duration_ms=round((time.perf_counter() - start) * 1000, 2))
    return {"output": result.get("output", ""), "intermediate_steps": steps, "tools_used": tools_used}


__all__ = ["TOOLS", "build_agent", "run_agent"]
