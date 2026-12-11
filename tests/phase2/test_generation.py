"""Phase 2 generation tests: TC-01-P2-GEN-01..06 (real Gemini calls)."""
from tests.phase2.conftest import requires_gemini

pytestmark = requires_gemini


def test_tc_01_p2_gen_01_answer_grounded_in_context(chain):
    """TC-01-P2-GEN-01: the personal-loan CIBIL minimum (650) comes from the manual."""
    answer = chain.invoke("What is the minimum CIBIL score for a personal loan?")

    assert isinstance(answer, str)
    assert len(answer) > 10
    assert "650" in answer


def test_tc_01_p2_gen_02_home_loan_documents(chain):
    """TC-01-P2-GEN-02: the home-loan answer names at least 3 of the required documents."""
    answer = chain.invoke("What documents are required for a home loan?").lower()

    found = [term for term in ["id", "income", "bank_statement", "property"] if term in answer]
    assert len(found) >= 3, f"Answer missing key documents: {answer}"


def test_tc_01_p2_gen_03_faq_timeframe(chain):
    """TC-01-P2-GEN-03: the approval-time answer states a timeframe."""
    answer = chain.invoke("How long does the personal loan approval process take?").lower()

    assert any(word in answer for word in ["day", "week", "business", "hours"])


def test_tc_01_p2_gen_04_no_hallucination_out_of_scope(chain):
    """TC-01-P2-GEN-04: gold loans are not in the manual, so the bot declines instead of inventing a rate."""
    answer = chain.invoke("What is the interest rate for gold loans?").lower()

    indicators = ["don't have", "not available", "contact", "helpdesk", "not in", "unable to", "no information"]
    assert any(phrase in answer for phrase in indicators), f"Chatbot may have hallucinated: {answer}"


def test_tc_01_p2_gen_05_response_is_string(chain):
    """TC-01-P2-GEN-05: a valid question yields a non-empty string."""
    answer = chain.invoke("What are the age requirements for a personal loan?")

    assert isinstance(answer, str)
    assert len(answer.strip()) > 0


def test_tc_01_p2_gen_06_rejection_process(chain):
    """TC-01-P2-GEN-06: the rejection answer covers reapplying / the rejection reason."""
    answer = chain.invoke("What happens if my loan application is rejected?").lower()

    assert any(p in answer for p in ["new application", "90 day", "rejection reason", "reason", "reapply"])
