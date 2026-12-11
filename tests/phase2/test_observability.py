"""Phase 2 observability tests: TC-01-P2-OBS-01..04."""
import json

import pytest

from tests.phase2.conftest import recent, requires_gemini, requires_langsmith, wait_for_runs

pytestmark = requires_gemini


@requires_langsmith
def test_tc_01_p2_obs_01_langsmith_trace_created(rag_chain):
    """TC-01-P2-OBS-01: answering a question records a run in AI-Readiness-POC-01-P2."""
    from rag.rag_chain import answer_question

    since = recent()
    answer_question("What documents are needed for a personal loan?", *rag_chain)

    runs = wait_for_runs(lambda rs: any(r.name == "loan_rag_query" for r in rs), start_time=since, is_root=True)
    assert any(r.name == "loan_rag_query" for r in runs), "No LangSmith trace found for loan_rag_query"


def test_tc_01_p2_obs_02_otel_spans_during_ingestion(capsys):
    """TC-01-P2-OBS-02: ingestion exports rag.document_load, rag.chunk and rag.embed spans to stdout."""
    from rag.ingest import ingest_manual

    ingest_manual("rag/user_manual.md")
    out = capsys.readouterr().out

    for span_name in ("rag.document_load", "rag.chunk", "rag.embed"):
        assert f'"name": "{span_name}"' in out, f"Span {span_name} not exported"


def test_tc_01_p2_obs_03_structured_log_fields(rag_chain, capsys):
    """TC-01-P2-OBS-03: answer_question logs operation=question_answered with poc_id=POC-01 and phase=2."""
    from rag.rag_chain import answer_question

    answer_question("What is the maximum personal loan amount?", *rag_chain)
    out = capsys.readouterr().out

    for line in out.splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if entry.get("operation") == "question_answered":
            assert entry["poc_id"] == "POC-01"
            assert entry["phase"] == 2
            assert entry["duration_ms"] is not None
            return
    pytest.fail("No structured log entry with operation=question_answered found")


@requires_langsmith
def test_tc_01_p2_obs_04_trace_contains_retrieval(rag_chain):
    """TC-01-P2-OBS-04: the loan_rag_query trace includes a retriever run (retrieval metadata)."""
    from rag.rag_chain import answer_question

    since = recent()
    answer_question("How is my EMI calculated?", *rag_chain)

    roots = wait_for_runs(lambda rs: any(r.name == "loan_rag_query" for r in rs), start_time=since, is_root=True)
    root = next((r for r in roots if r.name == "loan_rag_query"), None)
    assert root is not None, "No loan_rag_query trace found"

    retrievals = wait_for_runs(bool, trace_id=root.trace_id, run_type="retriever")
    assert retrievals, "Trace has no retriever run"
    assert any(r.outputs and r.outputs.get("documents") for r in retrievals), "Retriever run has no documents"
