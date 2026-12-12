"""Agent 1: fetch the application, its applicant and documents from the live Phase 1 API."""
import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from agent.tools import _call_api
from langsmith import traceable
from multi_agent.common import activation, update
from multi_agent.state import LoanProcessingState


@traceable(name="data_collector", tags=["phase-5", "agent"], run_type="chain")
def data_collector(state: LoanProcessingState) -> LoanProcessingState:
    """Populate `application_data`, `applicant_data` and `documents`, or record why that was impossible.

    `API_BASE_URL` / `API_JWT_TOKEN` are read at call time. A missing application or an unreachable API
    adds to `errors`, which makes the graph stop before any risk or compliance work.
    """
    with activation("data_collector"):
        app_id = str(state["application_id"]).strip()
        application = _call_api("GET", f"/applications/{app_id}", not_found=f"Application {app_id} not found", phase=5)
        if "error" in application:
            error = application["error"]
            return update(state, "data_collector", f"Could not load application {app_id}: {error}",
                          errors=[*state.get("errors", []), error])

        applicant = application.get("applicant")
        if not applicant:
            fetched = _call_api("GET", f"/applicants/{application['applicant_id']}",
                                not_found=f"Applicant {application['applicant_id']} not found", phase=5)
            if "error" in fetched:
                return update(state, "data_collector", f"Could not load the applicant: {fetched['error']}",
                              application_data=application, errors=[*state.get("errors", []), fetched["error"]])
            applicant = fetched

        documents = application.get("documents", [])
        summary = (
            f"Loaded application {app_id}: {application.get('loan_type')} loan of "
            f"₹{application.get('amount_requested'):,.0f} over {application.get('tenure_months')} months for "
            f"{applicant.get('name')}, {len(documents)} document(s) on file."
        )
        return update(state, "data_collector", summary, application_data=application, applicant_data=applicant,
                      documents=documents)
