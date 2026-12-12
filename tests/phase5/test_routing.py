"""Phase 5 routing tests: TC-01-P5-ROUTE-01..06.

These exercise the graph topology, not the model's prose, so they run with the `no_llm` fixture (the agents'
template summaries). Gemini-written prose is covered by AGENT-03/04/07 and the E2E tests.
"""
import json

from multi_agent.graph import (
    AGENT_NODES,
    build_loan_evaluation_graph,
    should_continue_after_data_collection,
)
from multi_agent.state import initial_state


def run_graph(application_id) -> dict:
    return build_loan_evaluation_graph().invoke(initial_state(str(application_id)))


def test_tc_01_p5_route_01_continues_to_risk_assessor(running_api, no_llm):
    """TC-01-P5-ROUTE-01: after a successful data collection the graph carries on to the risk assessor."""
    result = run_graph(running_api["application_id"])

    assert result["risk_assessment"] != {}
    assert result["compliance_check"] != {}
    assert result["final_decision"] != ""


def test_tc_01_p5_route_02_terminates_early_on_error(running_api, no_llm):
    """TC-01-P5-ROUTE-02: an unknown application ends the run after data collection."""
    result = run_graph("99999")

    assert len(result["errors"]) > 0
    assert result["risk_assessment"] == {}
    assert result["compliance_check"] == {}
    assert result["final_decision"] == ""


def test_tc_01_p5_route_03_graph_has_all_nodes():
    """TC-01-P5-ROUTE-03: the compiled graph contains the four agent nodes."""
    graph = build_loan_evaluation_graph()

    assert set(AGENT_NODES) <= set(graph.get_graph().nodes)
    assert len(AGENT_NODES) == 4
    # the conditional edge returns exactly the keys the graph maps
    assert should_continue_after_data_collection({"errors": []}) == "continue"
    assert should_continue_after_data_collection({"errors": ["Application 9 not found"]}) == "end"


def test_tc_01_p5_route_04_messages_accumulate(running_api, no_llm):
    """TC-01-P5-ROUTE-04: every executed agent adds a message, in pipeline order."""
    result = run_graph(running_api["application_id"])

    assert len(result["messages"]) >= 3
    assert [m["agent"] for m in result["messages"]] == list(AGENT_NODES)


def test_tc_01_p5_route_05_decision_maker_skipped_on_error(running_api, no_llm):
    """TC-01-P5-ROUTE-05: with data collection failed, the decision maker never runs."""
    result = run_graph("99999")

    assert result["final_decision"] == ""
    assert result["reasoning"] == ""
    assert [m["agent"] for m in result["messages"]] == ["data_collector"]


def test_tc_01_p5_route_06_supervisor_routing_logged(running_api, no_llm, capsys):
    """TC-01-P5-ROUTE-06: the supervisor's routing decision is logged and traced with from, to and reason."""
    run_graph(running_api["application_id"])
    run_graph("99999")
    out = capsys.readouterr().out

    entries = []
    for line in out.splitlines():
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    routing = [e for e in entries if e.get("event") == "supervisor_routing"]
    assert [e["to_agent"] for e in routing] == ["risk_assessor", "END"]
    assert all(e["from_agent"] == "data_collector" and e["reason"] for e in routing)
    assert routing[0]["poc_id"] == "POC-01" and routing[0]["phase"] == 5
    spans = [e for e in entries if e.get("name") == "supervisor.route"]
    assert [s["attributes"]["supervisor.to_agent"] for s in spans] == ["risk_assessor", "END"]

