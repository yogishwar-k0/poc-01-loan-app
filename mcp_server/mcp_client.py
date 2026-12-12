"""LangChain adapters for the 6 MCP tools (AGENTS.md section 7.2).

A text ReAct agent hands every tool a single string as `Action Input` ("5", '{"application_id": 5}',
"status=approved, loan_type=home"). Stock `StructuredTool` validates that string against only the first
schema field, so multi-argument tools would fail. `LenientStructuredTool` first turns the string (or dict)
into the argument dict, then validates it against the real schema, so the same tools also work with
native tool-calling models.
"""
import ast
import json
import re
from typing import Any

import mcp_server  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field, ValidationError

from mcp_server import mcp_app

MAX_OBSERVATION_CHARS = 6000

_KEY_VALUE = re.compile(r"""(\w+)\s*[=:]\s*("[^"]*"|'[^']*'|[^,]+?)\s*(?:,|$)""")


def coerce_input(raw: Any, schema: type[BaseModel]) -> dict:
    """Best-effort conversion of loose agent input into an argument dict for `schema`.

    Accepts a dict, a JSON object string, a Python-literal dict string, `key=value` / `key: value`
    pairs, or a bare value that is assigned to the first field.
    """
    fields = list(schema.model_fields)
    if isinstance(raw, dict):
        return raw
    text = str(raw if raw is not None else "").strip().strip("`").strip()
    if text.lower() in ("", "none", "null", "{}", "{ }"):
        return {}
    if text.startswith("{"):
        for loader in (json.loads, ast.literal_eval):
            try:
                data = loader(text)
            except (ValueError, SyntaxError):
                continue
            if isinstance(data, dict):
                return data
    pairs = {k: v.strip().strip("\"'") for k, v in _KEY_VALUE.findall(text)}
    if pairs and set(pairs) <= set(fields):
        return pairs
    if not fields:
        return {}
    first = fields[0]
    value = text.strip("\"'")
    if schema.model_fields[first].annotation is int and not value.isdigit():
        digits = re.search(r"\d+", value)  # "application 5" / "#5" -> 5
        value = digits.group() if digits else value
    return {first: value}


class LenientStructuredTool(StructuredTool):
    """StructuredTool that accepts the loose string/dict inputs a ReAct agent produces."""

    def _parse_input(self, tool_input, tool_call_id=None):  # noqa: D401
        if self.args_schema is not None and not isinstance(self.args_schema, dict):
            tool_input = coerce_input(tool_input, self.args_schema)
        return super()._parse_input(tool_input, tool_call_id)


# --------------------------------------------------------------------------- argument schemas


class SubmitLoanApplicationInput(BaseModel):
    applicant_id: int = Field(description="ID of an existing applicant")
    loan_type: str = Field(description="personal, home or auto")
    amount_requested: float = Field(description="Amount in rupees, 10000 to 10000000")
    tenure_months: int = Field(description="Tenure in months, 6 to 360")
    purpose: str = Field(description="Short purpose of the loan")


class ApplicationIdInput(BaseModel):
    application_id: int = Field(description="Numeric application ID")


class UpdateStatusInput(BaseModel):
    application_id: int = Field(description="Numeric application ID")
    new_status: str = Field(description="under_review, approved, rejected or disbursed")
    remarks: str = Field(default="", description="Reason or note; required when rejecting")


class ListFilterInput(BaseModel):
    status: str = Field(default="", description="submitted, under_review, approved, rejected, disbursed or empty")
    loan_type: str = Field(default="", description="personal, home, auto or empty")
    page: int = Field(default=1, description="Page number, starting at 1")
    limit: int = Field(default=10, description="Items per page, 1 to 100")


class NoInput(BaseModel):
    pass


class UploadDocumentInput(BaseModel):
    application_id: int = Field(description="Numeric application ID")
    doc_type: str = Field(description="id_proof, income_proof, bank_statement, property_docs or employment_letter")
    file_name: str = Field(description="File name, for example aadhaar.pdf")


def _observation(result: dict) -> str:
    text = json.dumps(result, ensure_ascii=False, default=str)
    if len(text) > MAX_OBSERVATION_CHARS:
        text = text[:MAX_OBSERVATION_CHARS] + " ...(truncated)"
    return text


def _validation_message(exc: ValidationError) -> str:
    problems = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
    return json.dumps({"error": f"Invalid tool input: {problems}. Check the Action Input and try again."})


def _wrap(fn, args_schema: type[BaseModel], example: str) -> LenientStructuredTool:
    def run(**kwargs) -> str:
        return _observation(fn(**kwargs))

    return LenientStructuredTool(
        name=fn.__name__,
        description=f"{' '.join((fn.__doc__ or '').split())} Action Input example: {example}",
        args_schema=args_schema,
        func=run,
        handle_validation_error=_validation_message,
    )


MCP_TOOLS = [
    _wrap(mcp_app.submit_loan_application, SubmitLoanApplicationInput,
          '{"applicant_id": 1, "loan_type": "personal", "amount_requested": 75000, "tenure_months": 18, '
          '"purpose": "Medical expenses"}'),
    _wrap(mcp_app.get_application_details, ApplicationIdInput, '{"application_id": 5}'),
    _wrap(mcp_app.update_application_status, UpdateStatusInput,
          '{"application_id": 5, "new_status": "approved", "remarks": "Documents verified"}'),
    _wrap(mcp_app.list_applications_by_filter, ListFilterInput,
          '{"status": "submitted", "loan_type": "", "page": 1, "limit": 10}'),
    _wrap(mcp_app.get_dashboard_summary, NoInput, "{}"),
    _wrap(mcp_app.upload_document_metadata, UploadDocumentInput,
          '{"application_id": 5, "doc_type": "id_proof", "file_name": "aadhaar.pdf"}'),
]

__all__ = ["MCP_TOOLS", "LenientStructuredTool", "coerce_input"]
