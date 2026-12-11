"""Phase 2 retrieval tests: TC-01-P2-RET-01..06."""
import time

import pytest

from tests.phase2.conftest import requires_gemini

pytestmark = requires_gemini


def _text(docs) -> str:
    return " ".join(doc.page_content.lower() for doc in docs)


def test_tc_01_p2_ret_01_relevant_chunk_for_document_query(retriever):
    """TC-01-P2-RET-01: a home-loan documents query retrieves the document requirements."""
    docs = retriever.invoke("What documents are required for a home loan?")

    assert any(term in _text(docs) for term in ["id_proof", "income_proof", "property", "bank_statement"])


def test_tc_01_p2_ret_02_top_k_returns_k_results(retriever):
    """TC-01-P2-RET-02: the retriever returns exactly k=4 chunks."""
    assert len(retriever.invoke("loan application status")) == 4


def test_tc_01_p2_ret_03_irrelevant_query_returns_loan_content(retriever):
    """TC-01-P2-RET-03: an off-topic query still only surfaces loan-manual content."""
    combined = _text(retriever.invoke("What is the best recipe for pasta carbonara?"))

    assert "pasta" not in combined
    assert "recipe" not in combined


def test_tc_01_p2_ret_04_credit_score_query(retriever):
    """TC-01-P2-RET-04: a credit-score query retrieves CIBIL / credit content."""
    combined = _text(retriever.invoke("What is the minimum credit score for a home loan?"))

    assert "credit" in combined or "cibil" in combined


def test_tc_01_p2_ret_05_empty_query_handled(retriever):
    """TC-01-P2-RET-05: an empty query returns a list instead of raising."""
    try:
        docs = retriever.invoke("")
    except Exception as exc:  # noqa: BLE001
        pytest.fail(f"Empty query raised exception: {exc}")
    assert isinstance(docs, list)


def test_tc_01_p2_ret_06_retrieval_latency(retriever):
    """TC-01-P2-RET-06: a standard retrieval completes in under 5 seconds."""
    start = time.time()
    retriever.invoke("How long does loan approval take?")
    elapsed = time.time() - start

    assert elapsed < 5.0, f"Retrieval took {elapsed:.2f}s, expected < 5s"
