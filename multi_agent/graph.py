"""LangGraph topology for the underwriting pipeline (AGENTS.md section 8.3).

START -> data_collector -> (continue) -> risk_assessor -> compliance_checker -> decision_maker -> END
                        \\-> (end, when data collection recorded errors) -> END
"""
from functools import lru_cache

import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langgraph.graph import END, START, StateGraph
from langsmith import traceable
from multi_agent.agents.compliance_checker import compliance_checker
from multi_agent.agents.data_collector import data_collector
from multi_agent.agents.decision_maker import decision_maker
from multi_agent.agents.risk_assessor import risk_assessor
from multi_agent.config import LANGSMITH_PROJECT
from multi_agent.state import LoanProcessingState, initial_state

AGENT_NODES = ("data_collector", "risk_assessor", "compliance_checker", "decision_maker")


def should_continue_after_data_collection(state: LoanProcessingState) -> str:
    """Supervisor routing after data collection: "end" if it recorded errors, otherwise "continue".

    Emits the `supervisor.route` span and a `supervisor_routing` log line with from_agent, to_agent and reason.
    """
    errors = state.get("errors") or []
    to_agent = "END" if errors else "risk_assessor"
    reason = f"data collection failed: {errors[0]}" if errors else "data collected successfully"
    with get_tracer("multi_agent.supervisor").start_as_current_span("supervisor.route") as span:
        span.set_attribute("supervisor.from_agent", "data_collector")
        span.set_attribute("supervisor.to_agent", to_agent)
        span.set_attribute("supervisor.routing_reason", reason)
    get_logger("multi_agent.supervisor").info(
        "supervisor_routing", operation="supervisor_routing", poc_id=get_poc_id(), phase=5,
        from_agent="data_collector", to_agent=to_agent, reason=reason,
    )
    return "end" if errors else "continue"


def build_loan_evaluation_graph():
    """Compile the four-agent underwriting graph."""
    graph = StateGraph(LoanProcessingState)
    graph.add_node("data_collector", data_collector)
    graph.add_node("risk_assessor", risk_assessor)
    graph.add_node("compliance_checker", compliance_checker)
    graph.add_node("decision_maker", decision_maker)
    graph.add_edge(START, "data_collector")
    graph.add_conditional_edges(
        "data_collector", should_continue_after_data_collection, {"continue": "risk_assessor", "end": END},
    )
    graph.add_edge("risk_assessor", "compliance_checker")
    graph.add_edge("compliance_checker", "decision_maker")
    graph.add_edge("decision_maker", END)
    return graph.compile()


@lru_cache(maxsize=1)
def _compiled_graph():
    return build_loan_evaluation_graph()


@traceable(
    name="evaluate_loan_application",
    tags=["phase-5", "langgraph"],
    metadata={"poc_id": "POC-01", "phase": 5},
    project_name=LANGSMITH_PROJECT,
)
def evaluate_loan_application(application_id: str | int) -> LoanProcessingState:
    """Run one application through the underwriting graph and return the final state."""
    application_id = str(application_id)
    poc_id = get_poc_id()
    log = get_logger("multi_agent.graph").bind(poc_id=poc_id, phase=5)
    log.info("evaluation_started", operation="evaluate_loan_application", application_id=application_id)
    with get_tracer("multi_agent.graph").start_as_current_span("graph.execute") as span:
        span.set_attribute("graph.input_node", "START")
        span.set_attribute("graph.application_id", application_id)
        result = _compiled_graph().invoke(
            initial_state(application_id),
            config={"metadata": {"poc_id": poc_id, "phase": 5, "application_id": application_id}},
        )
        executed = list(dict.fromkeys(m["agent"] for m in result.get("messages", [])))
        span.set_attribute("graph.final_decision", result.get("final_decision", ""))
        span.set_attribute("graph.agents_executed", executed)
    log.info("evaluation_completed", operation="evaluate_loan_application", application_id=application_id,
             final_decision=result.get("final_decision", ""), agents_executed=executed,
             errors=result.get("errors", []), status="error" if result.get("errors") else "success")
    return result
