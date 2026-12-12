"""Phase 5 fixtures: a seeded API with extra underwriting scenarios, plus LangSmith routing."""
import pytest
import requests

from multi_agent.config import LANGSMITH_PROJECT
from tests.conftest import serve_seeded_api
from tests.live_helpers import phase_env


@pytest.fixture(autouse=True, scope="session")
def _phase5_env():
    """Route traces to AI-Readiness-POC-01-P5 and tag logs with phase 5, whatever .env says."""
    yield from phase_env(LANGSMITH_PROJECT, 5)


def _add_scenarios(api: dict) -> dict:
    """Two more applications through the real API: a weak applicant and a fully documented home loan."""
    base = api["base_url"]
    headers = {"Authorization": f"Bearer {api['token']}"}

    def post(path, body):
        response = requests.post(f"{base}{path}", json=body, headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()

    weak = post("/applicants", {
        "name": "Karan Weak", "email": "karan.weak@example.com", "phone": "9000000001",
        "credit_score": 550, "annual_income": 240000.0, "employment_status": "unemployed",
    })
    weak_app = post("/applications", {
        "applicant_id": weak["id"], "loan_type": "personal", "amount_requested": 200000.0,
        "tenure_months": 24, "purpose": "Debt consolidation",
    })
    post(f"/applications/{weak_app['id']}/documents", {"doc_type": "id_proof", "file_name": "id.pdf"})

    strong = post("/applicants", {
        "name": "Anita Strong", "email": "anita.strong@example.com", "phone": "9000000002",
        "credit_score": 790, "annual_income": 3000000.0, "employment_status": "salaried",
    })
    home = post("/applications", {
        "applicant_id": strong["id"], "loan_type": "home", "amount_requested": 3000000.0,
        "tenure_months": 240, "purpose": "Flat purchase",
    })
    for doc_type in ("id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"):
        post(f"/applications/{home['id']}/documents", {"doc_type": doc_type, "file_name": f"{doc_type}.pdf"})
    return {"weak_application_id": weak_app["id"], "complete_home_application_id": home["id"]}


@pytest.fixture(scope="session")
def running_api(tmp_path_factory):
    """Seeded API for Phase 5: application 1 (personal, 3 docs), 2 (home, none), plus the two scenarios."""
    for api in serve_seeded_api(tmp_path_factory):
        yield {**api, **_add_scenarios(api)}


@pytest.fixture
def no_llm(monkeypatch):
    """Make the agents use their template prose, so graph-level tests exercise routing, not Gemini."""
    for module in ("risk_assessor", "decision_maker"):
        monkeypatch.setattr(f"multi_agent.agents.{module}.write_text", lambda prompt, temperature=0: None)
