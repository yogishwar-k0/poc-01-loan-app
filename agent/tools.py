"""The 5 LangChain tools the loan agent can call (AGENTS.md section 6.1).

Four tools read the live Phase 1 REST API; `search_loan_policy` answers from the Phase 2 RAG chain.
Every tool returns a string and never raises: API outages, 404s and bad input come back as readable
error text so the agent can explain them instead of crashing.
"""
import json
import re
import time
from functools import lru_cache

import requests

import agent  # noqa: F401  (puts the Phase 1 backend on sys.path)
from agent.config import SUMMARY_THRESHOLD, api_base, api_timeout, api_token
from agent.summarizer import summarize_text

from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langchain_core.tools import tool

STATUSES = ("submitted", "under_review", "approved", "rejected", "disbursed")
LOAN_TYPES = ("personal", "home", "auto")
# One pass with word boundaries: _UNDER_REVIEW_ALIASES runs first ("pending review" -> under_review),
# then _SUBMITTED_ALIASES maps standalone "pending" / "new" -> submitted.
_UNDER_REVIEW_ALIASES = re.compile(r"\b(?:pending review|under review|in review|review)\b")
_SUBMITTED_ALIASES = re.compile(r"\b(?:newly submitted|new|awaiting review|pending)\b")
# words that carry no filter meaning ("status=all", "all applications", "all loans", "loan_type: ")
_NOISE_WORDS = {"all", "any", "none", "everything", "empty", "blank", "applications", "application", "status",
                "loan", "loans", "type", "loan_type", "filter", "filters", "show", "list", "the", "please"}


# --------------------------------------------------------------------------- HTTP helpers


def _get_api_base() -> str:
    return api_base()


def _get_headers() -> dict:
    token = api_token()
    return {"Authorization": f"Bearer {token}"} if token else {}


def _call_api(method: str, path: str, params: dict | None = None, not_found: str = "Resource not found",
              phase: int = 3) -> dict:
    """Call the Phase 1 API and return parsed JSON, or `{"error": ...}`. Never raises."""
    base = _get_api_base()
    url = f"{base}{path}"
    log = get_logger("agent.api").bind(poc_id=get_poc_id(), phase=phase)
    with get_tracer("agent.api").start_as_current_span("api.call") as span:
        span.set_attribute("api.endpoint", path)
        span.set_attribute("api.method", method)
        start = time.perf_counter()
        try:
            response = requests.request(method, url, headers=_get_headers(), params=params, timeout=api_timeout())
        except (requests.ConnectionError, requests.Timeout) as exc:
            span.set_attribute("api.status_code", 0)
            log.warning("api_unavailable", operation="api_call", status="error", endpoint=path,
                        error=type(exc).__name__)
            return {"error": f"Phase 1 API is unavailable at {base} (connection error: {type(exc).__name__}). "
                             "Start the backend and try again."}
        except requests.RequestException as exc:
            span.set_attribute("api.status_code", 0)
            return {"error": f"Phase 1 API request failed: {exc}"}

        span.set_attribute("api.status_code", response.status_code)
        log.info("api_call", operation="api_call", endpoint=path, method=method, status_code=response.status_code,
                 duration_ms=round((time.perf_counter() - start) * 1000, 2),
                 status="success" if response.ok else "error")
        if response.status_code == 404:
            return {"error": not_found, "status_code": 404}
        if response.status_code == 401:
            return {"error": "Phase 1 API rejected the credentials (401). Set API_JWT_TOKEN to a valid token.",
                    "status_code": 401}
        if not response.ok:
            try:
                detail = response.json().get("detail")
            except ValueError:
                detail = response.text[:200]
            return {"error": f"Phase 1 API error {response.status_code}: {detail}", "status_code": response.status_code}
        try:
            return response.json()
        except ValueError:
            return {"error": "Phase 1 API returned a non-JSON response."}


def _traced(tool_name: str, tool_input, fn) -> str:
    """Run a tool body inside an `agent.tool_call` span and log the call."""
    log = get_logger("agent.tools").bind(poc_id=get_poc_id(), phase=3)
    start = time.perf_counter()
    with get_tracer("agent.tools").start_as_current_span("agent.tool_call") as span:
        span.set_attribute("tool.name", tool_name)
        span.set_attribute("tool.input", str(tool_input)[:500])
        output = fn()
        span.set_attribute("tool.output_length", len(output))
    log.info("tool_called", operation="tool_call", tool_name=tool_name, tool_input=str(tool_input)[:200],
             output_length=len(output), duration_ms=round((time.perf_counter() - start) * 1000, 2))
    return output


# --------------------------------------------------------------------------- input + formatting helpers


def _parse_id(value) -> int | None:
    """Pull an integer ID out of loose agent input: 5, "5", "#5", "application 5", '{"application_id": 5}'."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, dict):
        ids = [v for k, v in value.items() if str(k).endswith("id")]
        return _parse_id(ids[0]) if ids else None
    text = str(value or "").strip()
    if text.startswith("{"):
        try:
            return _parse_id(json.loads(text))
        except (ValueError, RecursionError):
            pass
    numbers = re.findall(r"\d+(?:\.\d+)?", text)
    # Exactly one whole number: "applicant 3 of application 7" and "1.9" are ambiguous, not "3" and "1".
    return int(numbers[0]) if len(numbers) == 1 and "." not in numbers[0] else None


def _parse_filters(status, loan_type) -> tuple[str, str, str | None]:
    """Normalise filters that a text ReAct agent may pass as one string (JSON, 'key=value' or free text).

    Returns `(status, loan_type, error)`. A filter that cannot be understood is reported, never silently
    dropped: ignoring "pending" would make the tool return everything and the agent report a wrong count.
    """
    status, loan_type = str(status or "").strip(), str(loan_type or "").strip()
    if status.startswith("{"):
        try:
            data = json.loads(status)
            status, loan_type = str(data.get("status") or ""), str(data.get("loan_type") or loan_type)
        except (ValueError, AttributeError, RecursionError):
            pass
    text = f"{status} {loan_type}".lower().replace("-", " ")
    text = _UNDER_REVIEW_ALIASES.sub("under_review", text)
    text = _SUBMITTED_ALIASES.sub("submitted", text)
    words = {w for w in re.split(r"[^a-z_]+", text) if w}
    found_statuses = [s for s in STATUSES if s in words]
    found_types = [t for t in LOAN_TYPES if t in words]
    valid = f"statuses: {', '.join(STATUSES)}; loan types: {', '.join(LOAN_TYPES)}"
    if words & {"not", "except", "exclude", "excluding", "without"} or len(found_statuses) > 1 or len(found_types) > 1:
        return "", "", f"filters cannot be negated or combine several values; use one status and/or one loan type ({valid})"
    leftover = words - _NOISE_WORDS - set(found_statuses) - set(found_types)
    if leftover and not (found_statuses or found_types):
        return "", "", f"unknown filter '{' '.join(sorted(leftover))}' (valid {valid})"
    return (found_statuses[0] if found_statuses else ""), (found_types[0] if found_types else ""), None


def _inr(amount) -> str:
    """Indian digit grouping: 1250000 -> ₹12,50,000."""
    try:
        whole = int(round(float(amount)))
    except (TypeError, ValueError):
        return str(amount)
    digits = str(abs(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        head = ",".join(re.findall(r"\d{1,2}", head[::-1]))[::-1]
        digits = f"{head},{tail}"
    return f"{'-' if whole < 0 else ''}₹{digits}"


def _date(value) -> str:
    return str(value or "")[:10] or "unknown"


def _label(value) -> str:
    return str(value or "").replace("_", " ")


def _summarize_if_long(text: str, threshold: int = SUMMARY_THRESHOLD) -> str:
    """Return `text` unchanged when it fits the context budget, otherwise a model-written summary."""
    if len(text) <= threshold:
        return text
    return summarize_text(text)


# --------------------------------------------------------------------------- tools


@tool
def get_application_details(application_id: str) -> str:
    """Look up one loan application by its numeric ID in the live system. Use this when the user asks about
    a specific application: its status, loan type, amount, tenure, purpose, submission date or latest update.
    Input: the application ID, for example "5"."""

    def run() -> str:
        app_id = _parse_id(application_id)
        if app_id is None:
            return f"Error: '{application_id}' is not a valid application ID. Provide a number such as 5."
        data = _call_api("GET", f"/applications/{app_id}", not_found=f"Application {app_id} not found")
        if "error" in data:
            return f"Error: {data['error']}"
        history = data.get("status_history") or []
        latest = history[-1] if history else None
        documents = ", ".join(
            "{} ({})".format(d["doc_type"], "verified" if d.get("verified") else "unverified")
            for d in data.get("documents") or []
        )
        applicant_name = (data.get("applicant") or {}).get("name") or data.get("applicant_name")
        lines = [
            f"Application ID: {data['id']}",
            f"Applicant: {applicant_name or 'unknown'} (applicant ID {data.get('applicant_id')})",
            f"Loan Type: {data.get('loan_type')}",
            f"Amount Requested: {_inr(data.get('amount_requested'))}",
            f"Tenure: {data.get('tenure_months')} months",
            f"Status: {data.get('status')}",
            f"Submitted: {_date(data.get('submitted_at'))}",
            f"Purpose: {data.get('purpose')}",
            f"Documents: {documents or 'none uploaded'}",
        ]
        if latest:
            change = f"{latest.get('old_status') or 'new'} -> {latest.get('new_status')}"
            remark = f", remarks: {latest['remarks']}" if latest.get("remarks") else ""
            lines.append(f"Latest Update: {change} on {_date(latest.get('changed_at'))} by {latest.get('changed_by')}{remark}")
        return "\n".join(lines)

    return _traced("get_application_details", application_id, run)


@tool
def list_applications(status: str = "", loan_type: str = "") -> str:
    """List loan applications in the live system, optionally filtered. Use this when the user asks how many
    applications there are, or wants applications with a given status (submitted, under_review, approved,
    rejected, disbursed) or loan type (personal, home, auto). Leave a filter empty to include everything."""

    def run() -> str:
        status_f, type_f, filter_error = _parse_filters(status, loan_type)
        if filter_error:
            return f"Error: {filter_error}"
        params = {"limit": 100, **({"status": status_f} if status_f else {}), **({"loan_type": type_f} if type_f else {})}
        data = _call_api("GET", "/applications", params=params)
        if "error" in data:
            return f"Error: {data['error']}"
        items, total = data.get("items", []), data.get("total_count", 0)
        filters = ", ".join(f for f in (status_f and f"status={status_f}", type_f and f"loan_type={type_f}") if f)
        header = f"Found {total} application(s){f' with {filters}' if filters else ''}."
        if not items:
            return f"{header} There are no applications matching these filters."
        rows = [
            f"- #{a['id']} | {a.get('applicant_name') or 'applicant ' + str(a.get('applicant_id'))} | {a.get('loan_type')} | "
            f"{_inr(a.get('amount_requested'))} | {a.get('status')} | submitted {_date(a.get('submitted_at'))}"
            for a in items
        ]
        more = f"\n(showing first {len(items)} of {total})" if total > len(items) else ""
        # Only the rows are summarised when the listing is long; the header keeps the exact count.
        body = _summarize_if_long("\n".join(rows), threshold=SUMMARY_THRESHOLD - len(header) - len(more))
        return f"{header}\n{body}{more}"

    return _traced("list_applications", {"status": status, "loan_type": loan_type}, run)


@tool
def get_dashboard_summary(query: str = "") -> str:
    """Get portfolio-wide totals from the live system: total applications, counts by status and by loan
    type, and the total amount requested. Use this when the user asks for an overview, statistics or totals
    across all applications. No input is needed."""

    def run() -> str:
        data = _call_api("GET", "/dashboard/summary")
        if "error" in data:
            return f"Error: {data['error']}"
        by_status = ", ".join(f"{_label(k)}: {v}" for k, v in (data.get("by_status") or {}).items())
        by_type = ", ".join(f"{k}: {v}" for k, v in (data.get("by_loan_type") or {}).items())
        return (
            "Dashboard Summary:\n"
            f"Total Applications: {data.get('total_applications', 0)}\n"
            f"By Status: {by_status or 'none'}\n"
            f"By Loan Type: {by_type or 'none'}\n"
            f"Total Amount Requested: {_inr(data.get('total_amount_requested', 0))}"
        )

    return _traced("get_dashboard_summary", query, run)


@lru_cache(maxsize=4)
def _policy_chain(persist_dir: str, model: str, embedder: str, top_k: int, key_fingerprint: int):
    # Arguments only key the cache, so a settings change builds a fresh chain.
    from rag.rag_chain import build_rag_chain

    return build_rag_chain()


@tool
def search_loan_policy(query: str) -> str:
    """Answer questions about loan policy from the official user manual: eligibility (age, income, CIBIL
    score), required documents, interest rates, fees, processing times, EMI rules and the status workflow.
    Use this when the user asks a general policy or how-to question rather than about a specific record.
    Input: the question in plain English."""

    def run() -> str:
        question = str(query or "").strip()
        if not question:
            return "Error: provide a policy question, for example 'What documents are required for a home loan?'"
        try:
            from rag.config import chat_model, chroma_dir, embedding_model, google_api_key, top_k
            from rag.rag_chain import answer_question

            chain, retriever = _policy_chain(chroma_dir(), chat_model(), embedding_model(), top_k(),
                                             hash(google_api_key()))
            result = answer_question(question, chain, retriever)
        except Exception as exc:  # noqa: BLE001
            return f"Error: the policy search is unavailable ({type(exc).__name__}: {str(exc)[:150]})."
        return f"{result['answer']}\n(Source: user manual, {result['num_sources']} excerpt(s))"

    return _traced("search_loan_policy", query, run)


@tool
def get_applicant_details(applicant_id: str) -> str:
    """Look up one applicant (the borrower) by numeric applicant ID: name, email, employment status, annual
    income and credit score. Use this when the user asks about the person behind an application, for
    example their income or CIBIL score. Input: the applicant ID, for example "3"."""

    def run() -> str:
        person_id = _parse_id(applicant_id)
        if person_id is None:
            return f"Error: '{applicant_id}' is not a valid applicant ID. Provide a number such as 3."
        data = _call_api("GET", f"/applicants/{person_id}", not_found=f"Applicant {person_id} not found")
        if "error" in data:
            return f"Error: {data['error']}"
        return "\n".join([
            f"Applicant ID: {data['id']}",
            f"Name: {data.get('name')}",
            f"Email: {data.get('email')}",
            f"Employment Status: {_label(data.get('employment_status'))}",
            f"Annual Income: {_inr(data.get('annual_income'))}",
            f"Credit Score: {data.get('credit_score') if data.get('credit_score') is not None else 'not available'}",
        ])

    return _traced("get_applicant_details", applicant_id, run)


TOOLS = [get_application_details, list_applications, get_dashboard_summary, search_loan_policy, get_applicant_details]
