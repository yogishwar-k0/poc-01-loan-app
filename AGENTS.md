# AGENTS.md — Complete Self-Contained Blueprint (`poc-01-loan-app`)

> **Canonical Cross-Agent Blueprint:** This repository is built across two Windows laptops:
> - **Personal Laptop:** Claude Opus 5.5 in VS Code (`CLAUDE.md` -> `AGENTS.md`)
> - **Office Laptop:** Google Antigravity (`GEMINI.md` -> `AGENTS.md`)
>
> Raw training specification files (`specs/`) are intentionally excluded from Git. **Everything required to implement, instrument, and verify all 5 phases (and all 110 automated test cases) is self-contained in this document.**
> Always read **Section 11 (Current Handoff Status & Next Step)** at session start and update it before committing handoff work.

---

## 1. Target Technology Stack & Constraints

| Component | Mandatory Technology & Version Rules |
|---|---|
| **Python Runtime** | **Python 3.11 – 3.14 ONLY** (**NEVER Python 3.15+**, due to Pydantic, ChromaDB, `grpcio`, and C-extension wheel compatibility). Each laptop builds its own local venv with whichever of `py -3.12` / `py -3.13` / `py -3.14` is installed there (never `py -3.15`, even if present). Dependency pins in `requirements.txt` must stay wide enough to install cleanly on all of 3.12–3.14. |
| **Phase 1 Backend** | **FastAPI**, **SQLAlchemy 2.0**, **SQLite** (`check_same_thread=False` + `PRAGMA foreign_keys=ON`), Pydantic v2 (`email-validator`), JWT (`python-jose[cryptography]`, `HS256`, 24h expiry), `bcrypt` |
| **Phase 1 Frontends** | **React** (primary UI on `http://localhost:3000`, Axios + `react-router-dom`) + **Streamlit** (secondary UI on `http://localhost:8501`) |
| **Phase 2 RAG** | **LangChain 1.x** (`langchain`, `langchain-core`, `langchain-community`, `langchain-text-splitters`, `langchain-chroma`, `langchain-google-genai` 4.x), **ChromaDB** (`./chroma_db`), **Gemini** via `GEMINI_MODEL` / `EMBEDDING_MODEL` (default `gemini-3.5-flash-lite` + `models/gemini-embedding-001`; the spec's `gemini-2.0-flash` and `text-embedding-004` have been retired by Google), **Streamlit** |
| **Phase 3 Agent** | **LangChain** ReAct Agent (`create_react_agent`, `AgentExecutor`, `@tool`), live Phase 1 REST API + Phase 2 RAG tools, summarization chain |
| **Phase 4 MCP + Chat** | **FastMCP** (`fastmcp` server exposing 6 tools) + LangChain `BaseTool` / `StructuredTool` adaptation + stateful **Streamlit** chat interface |
| **Phase 5 Multi-Agent** | **LangGraph** (`StateGraph`, `END`, Supervisor conditional routing across 4 `@traceable` specialized underwriting agents) |
| **Observability** | **`structlog`** (JSON stdout), **OpenTelemetry** (`TracerProvider`, `SimpleSpanProcessor`, `capsys`-safe `ConsoleSpanExporter`, `FastAPIInstrumentor`), **LangSmith** (`AI-Readiness-POC-01-P2` to `P5`) |
| **Testing** | **`pytest`**, `pytest-asyncio`, `httpx`, `pytest-cov`, JUnit XML output (`results/phase{N}-results.xml`, gitignored) |

---

## 2. Complete Project Directory & File Blueprint (Phases 1–5)

Configure `pytest.ini` at the repository root with `pythonpath = . backend` so both `from app...` (Phase 1) and `from rag...` / `from agent...` / `from mcp_server...` / `from multi_agent...` (Phases 2–5) resolve identically from the repo root on every laptop.

```text
poc-01-loan-app/
├── AGENTS.md                        # Canonical 5-phase blueprint & handoff state
├── CLAUDE.md                        # Auto-loaded by Claude Opus in VS Code
├── GEMINI.md                        # Auto-loaded by Antigravity
├── SETUP.md                         # Two-laptop setup & run commands
├── .env.example                     # Phase 1–5 environment variable template (copy to gitignored .env)
├── .gitattributes                   # Consistent LF line endings across laptops
├── .gitignore                       # Excludes .env, venvs, *.db, chroma_db/, results/, specs/
├── pytest.ini                       # pythonpath = . backend
├── requirements.txt                 # Unified Python dependencies (Phases 1–5, Python 3.11–3.14)
├── requirements-lock.txt            # Optional exact-version snapshot (Python 3.14 on Windows)
├── scripts/
│   ├── bootstrap.py                 # One-command setup & .env initializer across laptops
│   └── doctor.py                    # Stdlib-only preflight environment & connectivity check
│
├── backend/                         # PHASE 1: FastAPI + SQLAlchemy 2.0 + SQLite
│   ├── requirements.txt             # Backend/core dependencies
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI app, CORS, request-ID/logging middleware, OTel, routers
│   │   ├── config.py                # Dynamic env-var helpers (never frozen at import time)
│   │   ├── database.py              # Engine (check_same_thread=False + FK pragma), SessionLocal, Base, get_db, init_db
│   │   ├── models/
│   │   │   ├── __init__.py          # Exports User, Applicant, LoanApplication, Document, StatusHistory
│   │   │   ├── user.py              # User model + UserRole enum (applicant, loan_officer, manager)
│   │   │   ├── applicant.py         # Applicant model + EmploymentStatus enum
│   │   │   ├── application.py       # LoanApplication model + LoanType & ApplicationStatus enums
│   │   │   ├── document.py          # Document model + DocumentType enum
│   │   │   └── status_history.py    # StatusHistory audit model
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py              # UserRegisterSchema, UserLoginSchema, TokenResponse, UserResponse
│   │   │   ├── applicant.py         # CreateApplicantSchema (alias ApplicantCreate), ApplicantResponse
│   │   │   ├── application.py       # CreateApplicationSchema (alias ApplicationCreate), StatusUpdateRequest, ApplicationResponse, ApplicationListResponse
│   │   │   └── document.py          # CreateDocumentSchema (alias DocumentCreate), DocumentResponse
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py              # /api/v1/auth/*
│   │   │   ├── applicants.py        # /api/v1/applicants/*
│   │   │   ├── applications.py      # /api/v1/applications/* (CRUD, status PATCH, documents)
│   │   │   └── dashboard.py         # /api/v1/dashboard/summary
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py      # Register, login, password hash/verify
│   │   │   ├── applicant_service.py # create_applicant(db, data), get_applicant, list_applicants
│   │   │   └── application_service.py # validate_status_transition(current, new), CRUD, status updates, dashboard stats
│   │   ├── middleware/
│   │   │   └── logging_middleware.py # Request ID + entry/exit structlog middleware
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── auth.py              # JWT encode/decode, HTTPBearer(auto_error=False) -> 401, get_current_user, RBAC
│   │       ├── finance.py           # calculate_emi(principal, annual_rate, tenure_months)
│   │       ├── logging_config.py    # structlog JSON setup
│   │       └── otel_config.py       # TracerProvider + capsys-safe ConsoleSpanExporter + FastAPIInstrumentor
│   └── tests/                       # Phase 1 test suite (or mirrored under root tests/phase1/)
│       ├── conftest.py
│       ├── test_unit/
│       ├── test_api/
│       └── test_db/
│
├── frontend/                        # PHASE 1: Mandatory React Primary Frontend (Port 3000, Vite)
│   ├── package.json                 # + lucide-react (icons), @fontsource-variable/inter (self-hosted font)
│   └── src/
│       ├── App.jsx                  # Sidebar app shell + routes
│       ├── styles.css               # Design tokens + all component styles (see §12)
│       ├── constants.js             # Enums, REQUIRED_DOCS, INR/lakh/crore + tenure formatters
│       ├── services/api.js          # Axios client with Bearer JWT interceptor
│       └── components/
│           ├── ui.jsx               # PageHeader, Alert, EmptyState, Skeleton(Rows), Field
│           ├── StatusBadge.jsx      # Status chip (colour + icon + label) and STATUS_ICONS
│           ├── Brand.jsx
│           ├── LoginRegister.jsx
│           ├── ApplicationList.jsx  # Status tabs with counts, loan-type + date filters, status badges
│           ├── ApplicationForm.jsx  # Client + server validation, inline new-applicant panel, live summary
│           ├── ApplicationDetail.jsx # Progress stepper, document checklist, status action, vertical timeline
│           └── Dashboard.jsx        # Stat tiles, status share bar + legend table, loan-type bars
│
├── frontend_streamlit/              # PHASE 1: Secondary Frontend in Streamlit (Port 8501)
│   └── app.py                       # st.navigation app: Auth, Overview, Applications, New application, Detail
│
├── ui_kit/                          # SHARED Streamlit design system for Phases 1-5 (see §12)
│   ├── __init__.py                  # apply_theme(), card(), badge(), page_header(), timeline(), ...
│   ├── streamlit_theme.py           # Tokens, injected CSS, Inter @font-face, HTML component helpers
│   ├── fonts/                       # Inter variable woff2 (latin + latin-ext for ₹) + OFL licence
│   └── assets/                      # logo.svg, mark.svg (st.logo / page icon)
│
├── rag/                             # PHASE 2: RAG Pipeline & Chatbot
│   ├── __init__.py                  # Puts repo root + backend/ on sys.path (reuses Phase 1 logging/OTel)
│   ├── config.py                    # Call-time env helpers: models, CHROMA_PERSIST_DIR, TOP_K, chunking
│   ├── store.py                     # get_embeddings(), get_vectorstore()
│   ├── user_manual.md               # 13-section Loan Application Management System User Manual
│   ├── ingest.py                    # ingest_manual(manual_path="rag/user_manual.md") -> int
│   ├── rag_chain.py                 # build_rag_chain() -> (chain, retriever); @traceable answer_question(...)
│   └── chatbot.py                   # Streamlit RAG Q&A UI (ui_kit) with source excerpts & sample questions
│
├── agent/                           # PHASE 3: Context-Engineered ReAct Agent + Live API Tools
│   ├── __init__.py
│   ├── tools.py                     # 5 @tool functions + _call_api + _summarize_if_long(threshold=2000)
│   ├── summarizer.py                # summarize_text(text) -> str with agent.summarize span
│   ├── prompts.py                   # LOAN_AGENT_SYSTEM_PROMPT
│   ├── agent.py                     # TOOLS, build_agent() -> AgentExecutor, @traceable run_agent(query, executor)
│   └── agent_app.py                 # Streamlit Agent UI
│
├── mcp_server/                      # PHASE 4: FastMCP Server + Stateful Conversational UI
│   ├── __init__.py
│   ├── mcp_app.py                   # mcp = FastMCP(...) + 6 loan management tools
│   ├── mcp_client.py                # MCP-to-LangChain BaseTool / StructuredTool adapters
│   └── chat_interface.py            # MCP_TOOLS (len==6), build_executor(), @traceable process_message(...), Streamlit UI
│
├── multi_agent/                     # PHASE 5: LangGraph Multi-Agent Underwriting Pipeline
│   ├── __init__.py
│   ├── state.py                     # RiskAssessment, ComplianceCheck, LoanProcessingState TypedDicts
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── data_collector.py        # @traceable data_collector(state)
│   │   ├── risk_assessor.py         # @traceable risk_assessor(state)
│   │   ├── compliance_checker.py    # @traceable compliance_checker(state)
│   │   └── decision_maker.py        # @traceable decision_maker(state)
│   ├── graph.py                     # should_continue_after_data_collection, build_loan_evaluation_graph, @traceable evaluate_loan_application
│   └── main.py                      # CLI & Streamlit underwriting runner
│
└── tests/                           # Automated Test Suites Across All Phases
    ├── conftest.py                  # Shared fixtures (capsys OTel reset, running_api / ASGI live server fixture)
    ├── phase1/                      # 20 tests (TC-01-P1-*)
    ├── phase2/                      # 20 tests (TC-01-P2-*)
    ├── phase3/                      # 20 tests (TC-01-P3-*)
    ├── phase4/                      # 25 tests (TC-01-P4-*)
    └── phase5/                      # 25 tests (TC-01-P5-*)
```

---

## 3. Cross-Phase Observability Contract (Mandatory Across Phases 1–5)

### 3.1 Structured JSON Logging (`structlog`)
- Configure `structlog` with `TimeStamper(fmt="iso")`, `add_log_level`, `StackInfoRenderer()`, `format_exc_info`, and `JSONRenderer()` outputting single-line JSON to `sys.stdout` (never cache a stale `sys.stdout` stream if `capsys` is active; `PrintLoggerFactory()` without hardcoded file argument delegates to current `sys.stdout`, or configure `stdlib` stream dynamically).
- **Mandatory JSON fields on every operational log line:**
  ```json
  {
    "timestamp": "2026-06-17T14:30:00.123Z",
    "level": "info",
    "poc_id": "POC-01",
    "phase": 1,
    "associate_id": "associate",
    "operation": "create_application",
    "duration_ms": 45,
    "status": "success",
    "error": null,
    "request_id": "req_abc123"
  }
  ```
- Read `poc_id` (`os.getenv("POC_ID", "POC-01")`), `phase` (`int(os.getenv("PHASE", ...))`), and `associate_id` (`os.getenv("ASSOCIATE_ID", "unknown")`) **dynamically at call time**.
- Phase 4 chat logs MUST also bind `session_id` (especially `operation="chat_message_received"` for `TC-01-P4-OBS-04`).
- Phase 2 query logs MUST log `operation="question_answered"` with `poc_id="POC-01"` and `phase=2` (`TC-01-P2-OBS-03`).
- Phase 5 routing logs MUST emit `"supervisor_routing"` with `from_agent`, `to_agent`, and `reason` (`TC-01-P5-ROUTE-06`).

### 3.2 OpenTelemetry (`ConsoleSpanExporter` for `capsys` Tests)
- **Critical `capsys` Implementation Rule:** By default, `ConsoleSpanExporter()` captures `sys.stdout` at object creation time, so `pytest`'s `capsys` fixture misses spans if OTel was configured at import time! Always initialize `ConsoleSpanExporter(out=_DynamicStdout())` where `_DynamicStdout` delegates `write(s)` and `flush()` to `sys.stdout` dynamically at emit time, paired with `SimpleSpanProcessor` (not `BatchSpanProcessor`) so spans flush synchronously before `capsys.readouterr()` runs. Guard `trace.set_tracer_provider(...)` so repeated imports in tests never raise provider-override warnings.
- **Required Span Names & Attributes by Phase:**
  - **Phase 1:**
    - Auto-instrument FastAPI: `FastAPIInstrumentor.instrument_app(app)`
    - `db.query` (`db.operation`, `db.table`)
    - `auth.validate` (`auth.user_id` / `auth.user_email`, `auth.token_valid`)
  - **Phase 2:**
    - `rag.document_load` (`rag.source`, `rag.file_size_bytes`, `rag.document_count`)
    - `rag.chunk` (`rag.chunk_size`, `rag.chunk_overlap`, `rag.chunk_count`)
    - `rag.embed` (`rag.embedding_model="text-embedding-004"`, `rag.vectors_stored`)
    - `rag.retrieve` (`rag.query`, `rag.top_k`, `rag.retrieved_count`)
    - `rag.generate` (`rag.model="gemini-2.0-flash"`, `rag.context_chunks`, `rag.answer_length`)
  - **Phase 3:**
    - `agent.tool_call` (`tool.name`, `tool.input`, `tool.output_length`)
    - `agent.reasoning` (`agent.step`, `agent.thought` truncated to 200 chars)
    - `api.call` (`api.endpoint`, `api.method`, `api.status_code`)
    - `agent.summarize` (`summarize.input_length`, `summarize.output_length`, `summarize.compression_ratio`)
  - **Phase 4:**
    - `mcp.tool_invoke` (`mcp.tool_name`, `mcp.session_id`, `mcp.input`, `mcp.success`)
    - `chat.message` (`chat.session_id`, `chat.message_index`, `chat.message_length`)
    - `mcp.response` (`mcp.response_length`, `mcp.tool_name`)
  - **Phase 5:**
    - `graph.execute` (`graph.input_node="START"`, `graph.application_id`, `graph.final_decision`, `graph.agents_executed`)
    - `agent.data_collector.activate`, `agent.risk_assessor.activate`, `agent.compliance_checker.activate`, `agent.decision_maker.activate` (`agent.name`, `agent.duration_ms`)
    - `supervisor.route` (`supervisor.from_agent`, `supervisor.to_agent`, `supervisor.routing_reason`)

### 3.3 LangSmith Tracing (`P2`–`P5`)
- Call `load_dotenv()` at module top before LangChain/LangGraph execution.
- Keep `LANGCHAIN_TRACING_V2=true` (exact lowercase `"true"`).
- **Mandatory Project Names:**
  - Phase 2: `AI-Readiness-POC-01-P2`
  - Phase 3: `AI-Readiness-POC-01-P3`
  - Phase 4: `AI-Readiness-POC-01-P4` (include `metadata={"poc_id": "POC-01", "phase": 4, "session_id": session_id}`)
  - Phase 5: `AI-Readiness-POC-01-P5` (decorate all 4 agent nodes + `evaluate_loan_application` with `@traceable` so sub-traces appear in tree)

---

## 4. Phase 1 Detailed Blueprint — Full-Stack CRUD Application

### 4.1 Database Models & Enums (`backend/app/models/`)
Enable SQLite foreign keys on every connection:
```python
@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
```

1. **`User` (`users` table — `app/models/user.py`)**:
   - Enum `UserRole(str, Enum)`: `applicant = "applicant"`, `loan_officer = "loan_officer"`, `manager = "manager"`
   - Columns: `id` (PK int), `name` (`String(100)`, not null), `email` (`String(150)`, unique, indexed, not null), `hashed_password` (`String(255)`, not null), `role` (`Enum(UserRole)`, default `UserRole.loan_officer`, not null), `created_at` (`DateTime(timezone=True)`, `server_default=func.now()`).
   - *Guardrail:* Default `role` on `/api/v1/auth/register` when omitted in request JSON MUST be `loan_officer` so integration test fixtures that register `{"name": "Test Officer", "email": "officer@test.com", "password": "Test@1234"}` without specifying `role` can create applicants/applications and PATCH statuses! Also use `bcrypt` directly (`bcrypt.hashpw` / `bcrypt.checkpw`) instead of unmaintained `passlib` to avoid Python 3.12–3.14 `bcrypt.__about__` errors.
2. **`Applicant` (`applicants` table — `app/models/applicant.py`)**:
   - Enum `EmploymentStatus(str, Enum)`: `salaried = "salaried"`, `self_employed = "self_employed"`, `unemployed = "unemployed"`
   - Columns: `id` (PK int), `name` (`String(100)`, not null), `email` (`String(150)`, unique, indexed, not null), `phone` (`String(15)`, not null), `credit_score` (`Integer`, nullable `True`), `annual_income` (`Float`, not null), `employment_status` (`Enum(EmploymentStatus)`, not null), `created_at` (`DateTime(timezone=True)`, `server_default=func.now()`).
   - Relationship: `applications = relationship("LoanApplication", back_populates="applicant")`.
3. **`LoanApplication` (`loan_applications` table — `app/models/application.py`)**:
   - Enum `LoanType(str, Enum)`: `personal = "personal"`, `home = "home"`, `auto = "auto"`
   - Enum `ApplicationStatus(str, Enum)`: `submitted = "submitted"`, `under_review = "under_review"`, `approved = "approved"`, `rejected = "rejected"`, `disbursed = "disbursed"`
   - Columns: `id` (PK int), `applicant_id` (`ForeignKey("applicants.id")`, not null), `loan_type` (`Enum(LoanType)`, not null), `amount_requested` (`Float`, not null), `tenure_months` (`Integer`, not null), `purpose` (`String(500)`, not null), `status` (`Enum(ApplicationStatus)`, default `ApplicationStatus.submitted`, not null), `submitted_at` (`DateTime(timezone=True)`, `server_default=func.now()`), `updated_at` (`DateTime(timezone=True)`, `server_default=func.now()`, `onupdate=func.now()`).
   - Relationships:
     - `applicant = relationship("Applicant", back_populates="applications")`
     - `documents = relationship("Document", back_populates="application", cascade="all, delete-orphan", passive_deletes=True)`
     - `status_history = relationship("StatusHistory", back_populates="application", cascade="all, delete-orphan", order_by="StatusHistory.changed_at.asc()", passive_deletes=True)`
4. **`Document` (`documents` table — `app/models/document.py`)**:
   - Enum `DocumentType(str, Enum)`: `id_proof = "id_proof"`, `income_proof = "income_proof"`, `bank_statement = "bank_statement"`, `property_docs = "property_docs"`, `employment_letter = "employment_letter"`
   - Columns: `id` (PK int), `application_id` (`ForeignKey("loan_applications.id", ondelete="CASCADE")`, not null), `doc_type` (`Enum(DocumentType)`, not null), `file_name` (`String(255)`, not null), `uploaded_at` (`DateTime(timezone=True)`, `server_default=func.now()`), `verified` (`Boolean`, default `False`, not null).
5. **`StatusHistory` (`status_history` table — `app/models/status_history.py`)**:
   - Columns: `id` (PK int), `application_id` (`ForeignKey("loan_applications.id", ondelete="CASCADE")`, not null), `old_status` (`Enum(ApplicationStatus)`, nullable `True` for initial `submitted`), `new_status` (`Enum(ApplicationStatus)`, not null), `changed_by` (`String(150)`, not null — user email), `changed_at` (`DateTime(timezone=True)`, `server_default=func.now()`), `remarks` (`String(1000)`, nullable `True`).

### 4.2 Required Pydantic Schemas & Validation Rules (`backend/app/schemas/`)
Export BOTH `Create*Schema` names (used in unit tests) and `*Create` aliases:
- **`CreateApplicantSchema` / `ApplicantCreate`**:
  - `name: str` (`min_length=1, max_length=100`)
  - `email: EmailStr` (rejects `"not-an-email"` with `ValidationError` mentioning `email` — `TC-01-P1-UNIT-02`)
  - `phone: str` (`min_length=7, max_length=15`)
  - `credit_score: Optional[int] = Field(default=None, ge=300, le=900)` (rejects `1200, 100, -1, 0` — `TC-01-P1-UNIT-08`)
  - `annual_income: float = Field(..., gt=0)`
  - `employment_status: EmploymentStatus`
- **`CreateApplicationSchema` / `ApplicationCreate`**:
  - `applicant_id: int`
  - `loan_type: LoanType` (`personal`, `home`, `auto`)
  - `amount_requested: float = Field(..., ge=10000, le=10000000)` (rejects `5000, 15000000, -100, 0` — `TC-01-P1-UNIT-04`)
  - `tenure_months: int = Field(..., ge=6, le=360)`
  - `purpose: str = Field(..., min_length=1, max_length=500)`
- **`CreateDocumentSchema` / `DocumentCreate`**:
  - `application_id: Optional[int] = None` (optional so unit test `CreateDocumentSchema(application_id=1, doc_type=..., file_name=...)` AND REST body `{"doc_type": ..., "file_name": ...}` both succeed!)
  - `doc_type: DocumentType` (rejects `"passport_copy"` — `TC-01-P1-UNIT-07`)
  - `file_name: str = Field(..., min_length=1, max_length=255)`
- **`UserRegisterSchema`**:
  - `name: str`, `email: EmailStr`, `password: str` (must validate `len >= 8`, at least 1 uppercase `[A-Z]`, at least 1 digit `[0-9]` -> `422` if weak), `role: Optional[UserRole] = UserRole.loan_officer`.

### 4.3 Required Unit-Test Helper Functions
1. **`app/utils/finance.py::calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> float`**:
   - Formula: if `tenure_months <= 0`: raise `ValueError`. If `annual_rate == 0`: return `round(principal / tenure_months, 2)`. Otherwise $r = \text{annual\_rate} / 12 / 100$, $\text{EMI} = P \cdot r \cdot (1+r)^n / ((1+r)^n - 1)$, return `round(emi, 2)`.
   - Verification: `calculate_emi(500000, 12, 36)` returns `16607.15` (within `16597..16617` for `TC-01-P1-UNIT-03`).
2. **`app/services/application_service.py::validate_status_transition(current: ApplicationStatus | str, new: ApplicationStatus | str) -> bool`**:
   - Allowed map:
     - `submitted -> [under_review]`
     - `under_review -> [approved, rejected]`
     - `approved -> [disbursed]`
     - `rejected -> []`
     - `disbursed -> []`
   - Normalizes string/Enum values and returns `True` if valid, `False` otherwise (**never raises** so `TC-01-P1-UNIT-05` and `TC-01-P1-UNIT-06` pass `assert result == True` / `assert result == False`).
3. **`app/services/applicant_service.py::create_applicant(db: Session, data: CreateApplicantSchema | dict) -> Applicant`**:
   - Persists `Applicant`, commits, refreshes, and returns ORM model with `id` and `created_at` populated (`TC-01-P1-UNIT-01`).

### 4.4 REST API Endpoints (`/api/v1`)
Use `HTTPBearer(auto_error=False)` in `get_current_user`: if `credentials is None` or JWT invalid/expired, raise `HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})` (ensures missing header returns `401`, never `403`, for `TC-01-P1-API-06`).

| # | Method & Path | Auth | Success | Error Codes & Behavior |
|---|---|---|---|---|
| 1 | `POST /api/v1/auth/register` | Public | `201` | `409` duplicate email; `422` weak password / invalid email |
| 2 | `POST /api/v1/auth/login` | Public | `200` | Returns `{"access_token", "token_type": "bearer", "expires_in": 86400, "user": {...}}`; `401` invalid credentials |
| 3 | `GET /api/v1/auth/me` | JWT | `200` | Returns current `UserResponse`; `401` invalid/missing token |
| 4 | `POST /api/v1/applicants` | JWT | `201` | Creates `Applicant`; `409` duplicate email; `422` validation error |
| 5 | `GET /api/v1/applicants` | JWT | `200` | Lists applicants (supports pagination/search) |
| 6 | `GET /api/v1/applicants/{id}` | JWT | `200` | Returns `ApplicantResponse`; `404` if not found |
| 7 | `POST /api/v1/applications` | JWT | `201` | Creates `LoanApplication(status="submitted")` + initial `StatusHistory(old_status=None, new_status="submitted", changed_by=user.email, remarks="Application submitted")`; `404` missing applicant; `422` missing/out-of-bounds fields |
| 8 | `GET /api/v1/applications` | JWT | `200` | Query params: `status`, `loan_type`, `date_from`, `date_to`, `page=1`, `limit=20` (max `100`). Sorted by `submitted_at` DESC with `joinedload`. Returns `{"items": [...], "page": page, "limit": limit, "total_count": total}`. **If `status` or `loan_type` is invalid, return `400 Bad Request`** |
| 9 | `GET /api/v1/applications/{id}` | JWT | `200` | Eager-loads nested `applicant`, `documents`, and chronological `status_history`; `404` if not found |
| 10 | `PATCH /api/v1/applications/{id}/status` | JWT (Officer/Mgr) | `200` | Body `{"new_status", "remarks"}`. Validates via `validate_status_transition` (unless manager override explicitly requested); returns `400` `"Invalid status transition..."` on invalid/backward transition; appends `StatusHistory`; updates `updated_at`; `404` if missing; `401` if unauthenticated |
| 11 | `POST /api/v1/applications/{id}/documents` | JWT | `201` | Body `{"doc_type", "file_name"}`. Creates `Document(verified=False)`; keeps multiple uploads unless replacement requested; `422` invalid `doc_type`; `404` missing app |
| 12 | `GET /api/v1/applications/{id}/documents` | JWT | `200` | Lists all documents for application `id`; `404` missing app (plus optional `PATCH .../documents/{doc_id}/verify` for KYC verification) |
| 13 | `GET /api/v1/dashboard/summary` | JWT | `200` | Efficient SQL `GROUP BY` / `SUM` returning `{"total_applications": int, "by_status": {...}, "by_loan_type": {...}, "total_amount_requested": float}` (returns `0` / empty or zeroed dicts on empty DB, never errors) |

### 4.5 Phase 1 Frontends
1. **React Primary Frontend (`frontend/`, Port `3000`)**:
   - Login/Register views storing JWT in `localStorage` (`token`), injected via Axios request interceptor.
   - `ApplicationList.jsx`: table (`id`, applicant name, `loan_type`, `amount_requested`, `status` badge, `submitted_at`), filters (`status` tabs with counts, `loan_type`, submitted date range). Status colours follow §12: `submitted=blue`, `under_review=amber`, `approved=green`, `rejected=red`, `disbursed=violet`.
   - `ApplicationForm.jsx`: controlled inputs with client-side validation (`amount >= 10000 && <= 10000000`, `tenure 6..360`, required `applicant_id` & `purpose`) + server error display + redirect to `/applications/{id}` on success.
   - `ApplicationDetail.jsx`: loading spinner, full application + applicant + documents + vertical `status_history` timeline + status update form/modal + document upload.
   - `Dashboard.jsx`: summary metric cards + counts by status and loan type.
2. **Streamlit Secondary Frontend (`frontend_streamlit/app.py`, Port `8501`)**:
   - Connects to `API_BASE_URL` (`http://127.0.0.1:8000/api/v1` in `.env`; see the note in `.env.example`) with Bearer JWT header stored in `st.session_state`.
   - Provides Login/Register, Application List with filters (row selection opens the detail page), Application Submission Form (applicant creation in an `st.dialog`), Application Detail/Status Update, and Dashboard Summary. All styling comes from `ui_kit` (§12).

---

## 5. Phase 2 Detailed Blueprint — RAG Application (`rag/`)

### 5.1 RAG Pipeline Parameters & Functions
- **Corpus File:** `rag/user_manual.md` (must contain the full 13-section manual below so `RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=50)` produces **>= 20 chunks** and every chunk is `<= 600` chars).
- **Chunking:** `RecursiveCharacterTextSplitter(chunk_size=int(os.getenv("CHUNK_SIZE", 512)), chunk_overlap=int(os.getenv("CHUNK_OVERLAP", 50)), separators=["\n\n", "\n", ". ", " ", ""])`.
- **Embeddings:** `GoogleGenerativeAIEmbeddings(model=os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001"), google_api_key=os.getenv("GOOGLE_API_KEY"))`. The spec's `models/text-embedding-004` now returns 404. Chat uses `os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")`, because `gemini-2.0-flash` is retired. Span attributes `rag.embedding_model` / `rag.model` carry the configured names.
- **Vector Store:** `Chroma(collection_name="poc_01_loan_manual", embedding_function=embeddings, persist_directory=os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))`.
  - Deduplication: pass deterministic IDs `ids=[f"chunk_{i}" for i in range(len(chunks))]` to `vectorstore.add_documents(chunks, ids=ids)` so running `ingest_manual()` twice never duplicates vectors.
- **Required Functions:**
  1. `rag/ingest.py::ingest_manual(manual_path: str = "rag/user_manual.md") -> int`: emits OTel spans `rag.document_load`, `rag.chunk`, `rag.embed` + `structlog` events, returns chunk count.
  2. `rag/rag_chain.py::build_rag_chain() -> tuple[Runnable, VectorStoreRetriever]`: builds similarity retriever (`k = int(os.getenv("TOP_K_RESULTS", 4))`) and LCEL chain with `ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0.1)` + `StrOutputParser()`.
     - **Mandatory Prompt Guardrail:** Instruct LLM to answer ONLY from `{context}` and reply `"I don't have information about that in the user manual. Please contact our helpdesk."` if out of scope (e.g., gold loans, pasta recipes, capital of France).
  3. `rag/rag_chain.py::answer_question(question: str, chain, retriever) -> dict`: decorated with `@traceable(name="loan_rag_query", tags=["phase-2", "rag", "loan-app"], metadata={"poc_id": "POC-01", "phase": 2})`, emits `rag.retrieve` and `rag.generate` spans, logs `operation="question_answered"` with `poc_id="POC-01"`, `phase=2`, `duration_ms`, and returns `{"answer": answer, "source_documents": [doc.page_content[:200] for doc in retrieved_docs], "num_sources": len(retrieved_docs)}`.
  4. `rag/chatbot.py`: Streamlit chat UI (`st.chat_message`, `st.chat_input`, expandable source excerpts, sidebar with 5 sample questions).

### 5.2 Canonical 13-Section User Manual Content (`rag/user_manual.md`)
When implementing Phase 2, write `rag/user_manual.md` (~10,000+ chars so chunk count >= 25 at `chunk_size=512`) containing all 13 sections and exact facts below:
1. **Section 1 — System Overview:** Loan Application Management System (LAMS), 24/7 browser portal supporting 3 loan types (`personal`, `home`, `auto`), online submission, real-time tracking, document upload/verification, loan officer review dashboard, branch manager analytics dashboard, automated notifications.
2. **Section 2 — User Roles and Permissions:**
   - *Applicant:* Submit applications, upload documents, track own application status; cannot view other applicants' data.
   - *Loan Officer:* View all applications, update statuses (`submitted -> under_review -> approved/rejected`), add review remarks, verify documents; cannot approve disbursements.
   - *Branch Manager:* Full access including disbursement initiation (`approved -> disbursed`), analytics dashboard, and exceptional status overrides.
3. **Section 3 — Loan Application Workflow (6 Steps):** (1) Registration -> (2) Application Submission (`submitted`) -> (3) Document Upload (`id_proof`, `income_proof`, `bank_statement`, plus `property_docs` for home loans and `employment_letter` for salaried) -> (4) Loan Officer Review (`under_review`) -> (5) Decision (`approved` or `rejected` with mandatory reason) -> (6) Disbursement (`disbursed` by Branch Manager).
4. **Section 4 — Document Requirements:**
   - *Personal Loan:* `id_proof` (Aadhaar/PAN/Passport), `income_proof` (last 3 months salary slips), `bank_statement` (last 6 months) — all mandatory.
   - *Home Loan:* `id_proof`, `income_proof` (salary slips or 2 years ITR for self-employed), `bank_statement` (last 6 months), `property_docs` (sale deed, NOC, building plan approval), `employment_letter` (for salaried applicants) — all mandatory.
   - *Auto Loan:* `id_proof`, `income_proof`, `bank_statement`, plus vehicle quotation / proforma invoice — all mandatory.
5. **Section 5 — Loan Eligibility Criteria (Exact Figures Tested):**
   - *Personal Loan:* Age `21–60` years; Minimum annual income `₹2,40,000` (`₹20,000/month`); Minimum CIBIL score `650`; Salaried or self-employed; Maximum loan amount `₹25,00,000` (25 lakhs); Tenure `12–60` months.
   - *Home Loan:* Age `21–70` years (repaid before age 70); Minimum annual income `₹4,80,000` (`₹40,000/month`); Minimum CIBIL score `700`; EMI <= `50%` of monthly income; Maximum LTV `80%` of property value; Tenure `12–360` months (up to 30 years).
   - *Auto Loan:* Age `21–65` years; Minimum annual income `₹1,80,000` (`₹15,000/month`); Minimum CIBIL score `600`; Maximum loan amount `90%` of vehicle value; Tenure `12–84` months.
6. **Section 6 — Status Transition Rules:** `submitted -> under_review` (officer), `under_review -> approved` (officer after doc verification), `under_review -> rejected` (officer with mandatory reason), `approved -> disbursed` (manager). No backward transitions; rejected applications cannot be reopened (submit a new application).
7. **Section 7 — EMI Calculation:** Formula `EMI = P × r × (1+r)^n / ((1+r)^n - 1)` where `P` = principal, `r` = monthly rate (`annual_rate / 12 / 100`), `n` = tenure in months. Worked example: `₹5,00,000` at `12%` p.a. for `36` months -> `r = 0.01`, `EMI = ₹16,607/month`.
8. **Section 8 — Using the Dashboard:** Shows total applications, breakdown by status (`submitted`, `under_review`, `approved`, `rejected`, `disbursed`), breakdown by loan type (`personal`, `home`, `auto`), total amount requested; accessed by Branch Manager, refreshes every 5 minutes or manually.
9. **Section 9 — Processing Time Guidelines:**
   - *Personal Loan:* Target `2–3 business days`, Maximum `7 business days`.
   - *Home Loan:* Target `7–10 business days`, Maximum `21 business days`.
   - *Auto Loan:* Target `1–2 business days`, Maximum `5 business days`.
10. **Section 10 — Security and Privacy:** Email/password authentication with 24-hour session expiry; financial data encrypted at rest; full audit trail (`changed_by`, timestamp, remarks) on every status change.
11. **Section 11 — Frequently Asked Questions (21 Q&As):** Include full Q&A pairs covering: checking status ("My Applications"); minimum CIBIL scores (650 personal, 700 home, 600 auto); approval timelines (2–3 / 7–10 / 1–2 business days); home loan documents (5 items); applying without CIBIL score (secured home/auto only, not personal); **rejection process** (rejection reason sent via email & portal, reapply / submit a **new application after 90 days**, common reasons: insufficient income, low CIBIL, incomplete documents, property valuation); modifying after submission (withdraw & resubmit); max personal loan (`₹25,00,000`); EMI formula; early repayment / pre-payment (allowed after 6-month lock-in for personal, 12-month for home, `2%` fee on outstanding principal); sanction vs disbursement amount; replacing wrong unverified document; indicative interest rates (Personal `10.99–18%` p.a., Home `8.5–12%` p.a., Auto `9–14%` p.a.); processing fee (`0.5–2%`, min `₹500`); contacting loan officer; delayed review (>7 business days personal / >21 home -> contact helpdesk); adding co-applicant (must withdraw & resubmit); LTV definition (`80%` max, e.g. `₹40 lakhs` on `₹50 lakhs` property); employment vintage (6 months current employer for salaried, 2 years business vintage for self-employed); age limits; income verification (salary slips + Form 16 for salaried, last 2 years ITR for self-employed).
12. **Section 12 — Troubleshooting:** Login issues (Caps Lock, Forgot Password); Document upload fails (PDF/JPG/PNG only, max `5MB`); Stuck in `submitted` >24h (normal business hours Mon–Sat 9 AM–6 PM; contact helpdesk after 2 business days); EMI discrepancy (check quoted interest rate).
13. **Section 13 — Glossary:** Definitions for `CIBIL Score`, `EMI`, `LTV`, `KYC`, `Sanction Letter`, `Disbursement`, `Collateral`, `NPA`, `FOIR`, `Pre-EMI`.

---

## 6. Phase 3 Detailed Blueprint — Context Engineering & Tool Integration (`agent/`)

### 6.1 Required 5 LangChain `@tool` Functions (`agent/tools.py`)
- **Dynamic Env Lookup Rule:** `_get_api_base()` and `_get_headers()` MUST call `os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")` and `os.getenv("API_JWT_TOKEN", "")` dynamically on every call (so `monkeypatch.setenv("API_BASE_URL", "http://localhost:9999/api/v1")` in `TC-01-P3-EXEC-06` works with or without `importlib.reload`).
- **Tool Docstring Rule:** Every `@tool` docstring MUST be `>= 50` characters and explicitly contain `"Use this when..."` (`TC-01-P3-TOOL-01`, `TC-01-P3-TOOL-03`).
- **Error Handling Rule:** `_call_api` wraps requests in `api.call` span, catches `ConnectionError`/`Timeout` (returning `{"error": "Phase 1 API is unavailable..."}`) and `HTTPError` / `404` (returning `{"error": "Application ... not found"}`), **never raising uncaught exceptions** to the agent (`TC-01-P3-EXEC-05`, `TC-01-P3-EXEC-06`).
- **Exact 5 Tools:**
  1. `get_application_details(application_id: str) -> str` — `GET /applications/{id}`; formats ID, Loan Type, Amount Requested, Tenure, Status, Submitted date, Purpose, and latest `status_history` entry. Wraps in `agent.tool_call` span.
  2. `list_applications(status: str = "", loan_type: str = "") -> str` — `GET /applications` with optional filters; formats count + items; passes output through `_summarize_if_long(summary, threshold=2000)`. Note: also handle single string JSON/query input gracefully when invoked by text ReAct `AgentExecutor`.
  3. `get_dashboard_summary(query: str = "") -> str` (or zero-arg `@tool def get_dashboard_summary() -> str` tolerant of empty string/dict input) — `GET /dashboard/summary`; formats `"Dashboard Summary:\nTotal Applications: ..."`.
  4. `search_loan_policy(query: str) -> str` — calls Phase 2 `build_rag_chain()` + `answer_question()` to answer policy/manual questions.
  5. `get_applicant_details(applicant_id: str) -> str` — `GET /applicants/{id}`; formats ID, Name, Email, Employment Status, Annual Income, Credit Score.

### 6.2 Context Summarization & ReAct Agent
- `agent/tools.py::_summarize_if_long(text: str, threshold: int = 2000) -> str`: returns `text` unchanged when `len(text) <= 2000` (`TC-01-P3-CTX-03`); calls `summarize_text(text)` when `> 2000`.
- `agent/summarizer.py::summarize_text(text: str) -> str`: emits `agent.summarize` span (`summarize.input_length`, `summarize.output_length`, `summarize.compression_ratio`), uses `ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0)` to produce concise summary shorter than `text` (`TC-01-P3-CTX-02`).
- `agent/prompts.py::LOAN_AGENT_SYSTEM_PROMPT`: `> 200` chars, defines `"Loan Application Assistant"` role, `"WHEN TO USE"` guidance for all 5 tools, multi-tool synthesis instructions, and scope redirection (`TC-01-P3-CTX-01`, `TC-01-P3-CTX-04`).
- `agent/agent.py`: exports `TOOLS` (list of 5 tools), `build_agent() -> AgentExecutor` (`max_iterations=8`, `handle_parsing_errors=True`, `return_intermediate_steps=True`), and `@traceable(name="loan_agent_query", tags=["phase-3", "agent"], metadata={"poc_id": "POC-01", "phase": 3}) def run_agent(query: str, executor) -> dict` (also emits `agent.reasoning` spans from intermediate steps).

---

## 7. Phase 4 Detailed Blueprint — MCP Server & Chat Interface (`mcp_server/`)

### 7.1 FastMCP Server (`mcp_server/mcp_app.py`)
- Instantiate `mcp = FastMCP("Loan Application Management MCP Server")`.
- **Critical Compatibility Guardrail:** Tests `TC-01-P4-MCP-03..08` and `TC-01-P4-INT-07` import the 6 tool functions from `mcp_server.mcp_app` and call them **directly as plain Python functions** (`submit_loan_application(applicant_id=1, ...)` returning `dict`), while `TC-01-P4-MCP-01..02` inspect `mcp` (`hasattr(mcp, "run")` and registered tools). In `fastmcp >= 2.0`, `@mcp.tool()` wraps functions in `FunctionTool` objects that are not directly callable! Therefore, define the 6 plain Python functions first, register each with `mcp.tool()(fn)` **without overwriting** the plain function binding (e.g., `_mcp_tool = mcp.tool(); _mcp_tool(submit_loan_application)`), so both `mcp` discovery AND direct Python function calls work across every `fastmcp` version!
- Resolve `API_BASE_URL` and `API_JWT_TOKEN` dynamically inside `_api(...)`, wrap every invocation in OTel span `mcp.tool_invoke` (`mcp.tool_name`, `mcp.success`), and return `{"error": ...}` dicts instead of crashing on HTTP `404`/`400`/`422` or connection errors.
- **Exact 6 MCP Tools & Signatures:**
  1. `submit_loan_application(applicant_id: int, loan_type: str, amount_requested: float, tenure_months: int, purpose: str) -> dict` (`POST /applications`)
  2. `get_application_details(application_id: int) -> dict` (`GET /applications/{application_id}`)
  3. `update_application_status(application_id: int, new_status: str, remarks: str) -> dict` (`PATCH /applications/{application_id}/status`)
  4. `list_applications_by_filter(status: str = "", loan_type: str = "", page: int = 1, limit: int = 10) -> dict` (`GET /applications`)
  5. `get_dashboard_summary() -> dict` (`GET /dashboard/summary`)
  6. `upload_document_metadata(application_id: int, doc_type: str, file_name: str) -> dict` (`POST /applications/{application_id}/documents`)

### 7.2 LangChain `BaseTool` Adaptation & Stateful Chat (`mcp_server/chat_interface.py`)
- **MCP-to-LangChain Adaptation (`mcp_server/mcp_client.py` + `chat_interface.py`):**
  - Wrap all 6 MCP functions as LangChain `BaseTool` / `StructuredTool` instances in `MCP_TOOLS` (`len(MCP_TOOLS) == 6`, exact names matching the 6 tools above for `TC-01-P4-INT-01`).
  - Note: Standard LangChain text `create_react_agent` passes `Action Input` as a single string (often JSON like `'{"application_id": 1}'` or plain `'1'`). Make each `BaseTool` wrapper parse JSON-string/dict/scalar inputs cleanly (or use tool-calling / custom ReAct parser) so multi-argument MCP tools (`submit_loan_application`, `update_application_status`, `list_applications_by_filter`, `upload_document_metadata`) work reliably inside `AgentExecutor`!
- **Stateful Session History & Required Exports (`mcp_server/chat_interface.py`):**
  - Guard top-level Streamlit rendering (`st.chat_input`, etc.) or keep `chat_interface.py` safely importable inside `pytest` without crashing when imported outside `streamlit run`.
  - `build_executor() -> AgentExecutor`: builds ReAct/tool agent over `MCP_TOOLS` with `return_intermediate_steps=True`, `handle_parsing_errors=True`, `max_iterations=8`.
  - `@traceable(name="chat_message", tags=["phase-4", "mcp-chat"]) def process_message(message: str, session_id: str, executor, chat_history: Optional[list] = None) -> dict`:
    - Handle empty/blank `message` gracefully without crashing (`TC-01-P4-CHAT-06`), returning `{"output": "...", "intermediate_steps": []}`.
    - Maintain a per-`session_id` in-memory history store (`SESSION_HISTORIES[session_id]`) and inject recent turns into the agent input so multi-turn follow-ups (`"Show application 5"` -> `"Approve it"`) preserve entity context (`US-01-P4-02`, `TC-01-P4-INT-05`).
    - Log `operation="chat_message_received"` and `operation="chat_message_processed"` with `session_id=session_id`, `poc_id="POC-01"`, `phase=4` (`TC-01-P4-OBS-04`).
    - Emit `chat.message` and `mcp.response` OTel spans, and pass `config={"metadata": {"poc_id": "POC-01", "phase": 4, "session_id": session_id}, "tags": [f"session:{session_id}"]}` to `executor.invoke(...)`.

---

## 8. Phase 5 Detailed Blueprint — LangGraph Multi-Agent Underwriting (`multi_agent/`)

### 8.1 Shared State Schema (`multi_agent/state.py`)
`LoanProcessingState` MUST be a `TypedDict` with **all 11 required annotations** (`TC-01-P5-STATE-01`):
- `application_id: str`
- `applicant_data: dict`
- `application_data: dict`
- `documents: List[dict]`
- `risk_assessment: RiskAssessment` (`debt_to_income_ratio: float`, `emi_amount: float`, `emi_affordability: str`, `credit_risk_level: str`, `employment_risk: str`, `overall_risk_score: float`, `risk_summary: str`)
- `compliance_check: ComplianceCheck` (`documents_complete: bool`, `missing_documents: List[str]`, `kyc_verified: bool`, `amount_within_limit: bool`, `age_eligible: bool`, `compliance_passed: bool`, `compliance_notes: str`)
- `final_decision: str` (`"APPROVE"`, `"REJECT"`, or `"REQUEST_MORE_INFO"`)
- `reasoning: str`
- `messages: List[dict]` (each entry `{"agent": "<agent_name>", "message": "..."}`)
- `current_agent: str`
- `errors: List[str]`

### 8.2 The 4 Specialized `@traceable` Agent Nodes & Underwriting Rules
Every node MUST preserve prior keys via `{**state, ...}`, append to `messages`, set `current_agent`, be decorated with `@traceable`, and emit its `agent.{name}.activate` OTel span:

1. **`data_collector(state: LoanProcessingState) -> LoanProcessingState`** (`multi_agent/agents/data_collector.py`):
   - Fetches `GET /applications/{application_id}` (and `GET /applicants/{applicant_id}` if not already nested) using dynamic `API_BASE_URL` and `API_JWT_TOKEN`.
   - On `404` or connection error: populates `errors=[f"Application {app_id} not found"]` (or connection error details) and sets `current_agent="data_collector"`.
   - On success: populates `application_data`, `applicant_data`, `documents` (`app_data.get("documents", [])`), `current_agent="data_collector"`, and appends summary message.
2. **`risk_assessor(state: LoanProcessingState) -> LoanProcessingState`** (`multi_agent/agents/risk_assessor.py`):
   - Compute deterministic baseline metrics first (using `calculate_emi(amount, 12.0, tenure)`):
     - `monthly_income = annual_income / 12.0`
     - `existing_obligations = 0.10 * monthly_income`
     - `debt_to_income_ratio = round((existing_obligations + emi) / monthly_income, 4)` (if `monthly_income > 0` else `1.0`)
     - `emi_affordability = "yes" if emi < 0.50 * monthly_income else "no"`
     - `credit_risk_level`: `"low"` if `credit_score >= 750`, `"medium"` if `650 <= credit_score <= 749`, `"high"` if `< 650` or `None`
     - `employment_risk`: `"low"` if `salaried`, `"medium"` if `self_employed`, `"high"` if `unemployed`
     - `overall_risk_score` (0–100 starting at 100): `-30` high credit (`-10` medium credit), `-20` `emi_affordability == "no"`, `-15` high employment (`-10` medium employment), clamped `0..100`.
   - Invoke `ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0)` to generate `risk_summary` / JSON assessment while enforcing the deterministic bounds (e.g., CIBIL `< 650` -> `"high"` credit risk and `overall_risk_score <= 70` for `TC-01-P5-AGENT-04`) and falling back gracefully if LLM output fails JSON parsing.
3. **`compliance_checker(state: LoanProcessingState) -> LoanProcessingState`** (`multi_agent/agents/compliance_checker.py`):
   - `REQUIRED_DOCS = {"personal": ["id_proof", "income_proof", "bank_statement"], "home": ["id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"], "auto": ["id_proof", "income_proof", "bank_statement"]}`
   - `LOAN_LIMITS = {"personal": 2500000, "home": 50000000, "auto": 5000000}`
   - Checks `missing_documents`, `documents_complete` (`len(missing) == 0`), `kyc_verified` (`id_proof` uploaded & `verified=True`), `amount_within_limit` (`amount <= limit`), `age_eligible` (`True` unless age explicitly out of bounds), and `compliance_passed = documents_complete and amount_within_limit and age_eligible`.
4. **`decision_maker(state: LoanProcessingState) -> LoanProcessingState`** (`multi_agent/agents/decision_maker.py`):
   - Synthesizes `risk_assessment` + `compliance_check` via `ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0.1)` AND enforces strict underwriting guardrails:
     - **NEVER `"APPROVE"`** when `compliance_passed` is `False` (`TC-01-P5-AGENT-08`, `TC-01-P5-E2E-05`).
     - **`"APPROVE"`** when `compliance_passed == True` AND `overall_risk_score >= 60` AND `emi_affordability == "yes"`.
     - **`"REJECT"`** when `overall_risk_score < 40` OR unfixable compliance failure (`not amount_within_limit` or `not age_eligible`).
     - **`"REQUEST_MORE_INFO"`** when documents are missing (`not documents_complete` with fixable profile) or borderline risk (`40 <= overall_risk_score < 60`).
   - Populates `final_decision` and detailed `reasoning` (`len > 20`).

### 8.3 LangGraph Topology (`multi_agent/graph.py`)
- `should_continue_after_data_collection(state) -> str`: emits OTel span `supervisor.route` AND `structlog` event `"supervisor_routing"` (`from_agent="data_collector"`, `to_agent="END"` if `state.get("errors")` else `"risk_assessor"`), returning `"end"` or `"continue"`.
- `build_loan_evaluation_graph()`: `START -> data_collector -> (conditional: "continue" -> risk_assessor, "end" -> END); risk_assessor -> compliance_checker -> decision_maker -> END`.
- `@traceable(name="evaluate_loan_application", tags=["phase-5", "langgraph"]) def evaluate_loan_application(application_id: str) -> LoanProcessingState`: wraps `graph.invoke(initial_state, config={"metadata": {"poc_id": "POC-01", "phase": 5, "application_id": application_id}})` inside OTel span `graph.execute`.

---

## 9. Complete 110 Test-Case Contract Summary (Phases 1–5)

| Phase | Total | Min Pass (70%) | Target | Categories |
|---|---|---|---|---|
| **Phase 1** | 20 | 14 | **20/20** | 8 Unit (`UNIT-01..08`), 8 API (`API-01..08`), 4 DB (`DB-01..04`) |
| **Phase 2** | 20 | 14 | **20/20** | 4 Ingestion (`ING-01..04`), 6 Retrieval (`RET-01..06`), 6 Generation (`GEN-01..06`), 4 Observability (`OBS-01..04`) |
| **Phase 3** | 20 | 14 | **20/20** | 4 Tool Def (`TOOL-01..04`), 6 Execution (`EXEC-01..06`), 4 Context (`CTX-01..04`), 6 E2E (`E2E-01..06`) |
| **Phase 4** | 25 | 18 | **25/25** | 8 MCP Server (`MCP-01..08`), 6 Chat (`CHAT-01..06`), 7 Integration (`INT-01..07`), 4 Observability (`OBS-01..04`) |
| **Phase 5** | 25 | 18 | **25/25** | 4 State (`STATE-01..04`), 8 Agents (`AGENT-01..08`), 6 Routing (`ROUTE-01..06`), 7 E2E (`E2E-01..07`) |
| **TOTAL** | **110** | **78** | **110/110** | Full automated regression suite |

### 9.1 Phase 1 Test Contract (20 Cases)
- `TC-01-P1-UNIT-01`: `applicant_service.create_applicant(db, CreateApplicantSchema(...))` -> assigns `id`, `created_at`, exact fields.
- `TC-01-P1-UNIT-02`: `CreateApplicantSchema(email="not-an-email", ...)` -> raises `ValidationError` mentioning `"email"`.
- `TC-01-P1-UNIT-03`: `calculate_emi(principal=500000, annual_rate=12, tenure_months=36)` -> `16597 <= result <= 16617`.
- `TC-01-P1-UNIT-04`: `CreateApplicationSchema` with `amount_requested` in `[5000, 15000000, -100, 0]` -> raises `ValidationError`.
- `TC-01-P1-UNIT-05`: `validate_status_transition(ApplicationStatus.submitted, ApplicationStatus.under_review)` -> `True`.
- `TC-01-P1-UNIT-06`: `validate_status_transition(ApplicationStatus.approved, ApplicationStatus.submitted)` -> `False`.
- `TC-01-P1-UNIT-07`: `CreateDocumentSchema` rejects `doc_type="passport_copy"` (`ValidationError`) and accepts `"id_proof"`.
- `TC-01-P1-UNIT-08`: `CreateApplicantSchema` with `credit_score` in `[1200, 100, -1, 0]` -> raises `ValidationError`.
- `TC-01-P1-API-01`: `POST /api/v1/applications` with valid JWT -> `201`, `id != None`, `status == "submitted"`.
- `TC-01-P1-API-02`: `POST /api/v1/applications` missing `loan_type` -> `422` with `"loan_type"` in `detail` loc.
- `TC-01-P1-API-03`: `GET /api/v1/applications/{id}` -> `200`, nested `applicant` & `status_history` (`len >= 1`, first `new_status == "submitted"`).
- `TC-01-P1-API-04`: `GET /api/v1/applications/99999` -> `404` with `"detail"`.
- `TC-01-P1-API-05`: `PATCH /api/v1/applications/{id}/status` (`submitted -> under_review`) -> `200`, subsequent `GET` shows `"under_review"`.
- `TC-01-P1-API-06`: `PATCH /api/v1/applications/1/status` without `Authorization` header -> `401`.
- `TC-01-P1-API-07`: `GET /api/v1/applications?status=submitted` -> `200`, all returned items have `status == "submitted"`.
- `TC-01-P1-API-08`: `GET /api/v1/dashboard/summary` -> `200`, contains `total_applications >= 1`, `by_status` (dict), `by_loan_type` (dict).
- `TC-01-P1-DB-01`: `LoanApplication` persisted in DB with `status == submitted`, `amount_requested`, `submitted_at != None`.
- `TC-01-P1-DB-02`: Status update records 2 `StatusHistory` rows (`None -> submitted`, `submitted -> under_review` with `changed_by`).
- `TC-01-P1-DB-03`: `Document` persisted linked to `application_id` with default `verified == False`.
- `TC-01-P1-DB-04`: Deleting `LoanApplication` cascade-deletes linked `Document` rows (`count == 0`).

### 9.2 Phase 2 Test Contract (20 Cases)
- `TC-01-P2-ING-01`: `TextLoader("rag/user_manual.md", encoding="utf-8").load()` -> `len >= 1`, `len(page_content) > 100`.
- `TC-01-P2-ING-02`: `RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=50)` -> `len(chunks) >= 20`, every chunk `<= 600` chars.
- `TC-01-P2-ING-03`: `GoogleGenerativeAIEmbeddings("models/text-embedding-004").embed_query(...)` -> non-empty `list[float]`.
- `TC-01-P2-ING-04`: `chromadb.PersistentClient("./chroma_db").get_collection("poc_01_loan_manual").count() > 0`.
- `TC-01-P2-RET-01`: Retriever (`k=4`) on `"What documents are required for a home loan?"` -> contains `id_proof` / `income_proof` / `property` / `bank_statement`.
- `TC-01-P2-RET-02`: Retriever (`k=4`) on `"loan application status"` -> `len(docs) == 4`.
- `TC-01-P2-RET-03`: Out-of-scope `"pasta carbonara"` -> chunks contain neither `"pasta"` nor `"recipe"`.
- `TC-01-P2-RET-04`: Query `"What is the minimum credit score for a home loan?"` -> chunks contain `"credit"` or `"cibil"`.
- `TC-01-P2-RET-05`: Empty query `""` -> handled gracefully without exception, returns `list` (guard empty string before embedding API call if Gemini rejects empty strings!).
- `TC-01-P2-RET-06`: Standard retrieval completes in `< 5.0` seconds.
- `TC-01-P2-GEN-01`: `"What is the minimum CIBIL score for a personal loan?"` -> answer contains `"650"`.
- `TC-01-P2-GEN-02`: `"What documents are required for a home loan?"` -> contains >= 3 of `["id", "income", "bank_statement", "property"]`.
- `TC-01-P2-GEN-03`: `"How long does the personal loan approval process take?"` -> mentions `"day"` / `"week"` / `"business"` / `"hours"`.
- `TC-01-P2-GEN-04`: Out-of-scope `"What is the interest rate for gold loans?"` -> contains `"don't have"` / `"not available"` / `"contact"` / `"helpdesk"`.
- `TC-01-P2-GEN-05`: `"What are the age requirements for a personal loan?"` -> non-empty `str`.
- `TC-01-P2-GEN-06`: `"What happens if my loan application is rejected?"` -> mentions `"new application"` / `"90 day"` / `"rejection reason"` / `"reapply"`.
- `TC-01-P2-OBS-01`: LangSmith `AI-Readiness-POC-01-P2` has `> 0` runs after query.
- `TC-01-P2-OBS-02`: `capsys` during `ingest_manual` contains `"rag.document_load"`, `"rag.chunk"`, `"rag.embed"`.
- `TC-01-P2-OBS-03`: `capsys` JSON log during `answer_question` has `operation == "question_answered"`, `poc_id == "POC-01"`, `phase == 2`.
- `TC-01-P2-OBS-04`: LangSmith `AI-Readiness-POC-01-P2` contains chain run with retrieval metadata.

### 9.3 Phase 3 Test Contract (20 Cases)
- `TC-01-P3-TOOL-01`: All 5 tools in `agent.tools` have non-empty `name` and `len(description) > 10`.
- `TC-01-P3-TOOL-02`: `build_agent().tools` contains `{"get_application_details", "list_applications", "get_dashboard_summary", "search_loan_policy", "get_applicant_details"}`.
- `TC-01-P3-TOOL-03`: `get_application_details.description` `>= 50` chars and contains `"use this"` / `"when the user"` / `"use when"`.
- `TC-01-P3-TOOL-04`: `get_application_details.invoke("1")` accepts string without `TypeError`, returns `str`.
- `TC-01-P3-EXEC-01`: `get_application_details.invoke("1")` -> returns formatted string with `"Application ID"`, `"Loan Type"`, `"Status"` (or `"not found"`).
- `TC-01-P3-EXEC-02`: `list_applications.invoke({"status": "submitted", "loan_type": ""})` -> non-empty `str`.
- `TC-01-P3-EXEC-03`: `get_dashboard_summary.invoke({})` -> contains `"Dashboard Summary"` or `"Total Applications"`.
- `TC-01-P3-EXEC-04`: `search_loan_policy.invoke("What documents are required for a personal loan?")` -> mentions required docs.
- `TC-01-P3-EXEC-05`: `get_application_details.invoke("99999")` -> returns `"not found"` / `"error"` string without raising.
- `TC-01-P3-EXEC-06`: With `API_BASE_URL="http://localhost:9999/api/v1"`, `get_application_details.invoke("1")` returns `"unavailable"` / `"error"` / `"connection"` string without raising.
- `TC-01-P3-CTX-01`: `LOAN_AGENT_SYSTEM_PROMPT` `> 200` chars, contains `"loan"`, `"assistant"`, `"when"`.
- `TC-01-P3-CTX-02`: `summarize_text(long_text)` (`> 2000` chars) returns `0 < len(summary) < len(long_text)`.
- `TC-01-P3-CTX-03`: `_summarize_if_long(short_text)` (`< 2000` chars) returns `short_text` unchanged.
- `TC-01-P3-CTX-04`: ReAct `PromptTemplate` renders `{tools}`, `{tool_names}`, `{input}`, `{agent_scratchpad}` cleanly.
- `TC-01-P3-E2E-01`: `run_agent("What is the status of application 1?", executor)` -> mentions valid status or `"not found"`.
- `TC-01-P3-E2E-02`: Combined query (`status of application 1` + `documents for home loan`) invokes BOTH `get_application_details` AND `search_loan_policy`.
- `TC-01-P3-E2E-03`: Policy-only query (`minimum income required for a home loan`) invokes `search_loan_policy` and mentions `"income"` / `"monthly"` / `"annual"` / `"40,000"`.
- `TC-01-P3-E2E-04`: `"How many applications are currently pending review?"` -> returns count or `"no applications"`.
- `TC-01-P3-E2E-05`: Ambiguous `"Tell me about loans"` -> coherent response (`len > 10`) without crashing.
- `TC-01-P3-E2E-06`: LangSmith `AI-Readiness-POC-01-P3` records agent trace runs.

### 9.4 Phase 4 Test Contract (25 Cases)
- `TC-01-P4-MCP-01`: `from mcp_server.mcp_app import mcp` -> `mcp is not None` and `hasattr(mcp, "run")`.
- `TC-01-P4-MCP-02`: All 6 MCP tool functions exist and are registered on `mcp`.
- `TC-01-P4-MCP-03`: `submit_loan_application(1, "personal", 75000.0, 18, "MCP test application")` -> `dict` with `id` and `status == "submitted"`.
- `TC-01-P4-MCP-04`: `get_application_details(application_id=1)` -> `dict` with `id`, `status`, `loan_type`.
- `TC-01-P4-MCP-05`: `update_application_status(new_app["id"], "under_review", "MCP test status update")` -> `dict`.
- `TC-01-P4-MCP-06`: `list_applications_by_filter(status="submitted", loan_type="", page=1, limit=5)` -> `dict` or `list`.
- `TC-01-P4-MCP-07`: `get_dashboard_summary()` -> `dict` with `"total_applications"`.
- `TC-01-P4-MCP-08`: `get_application_details(application_id=99999)` -> `dict` containing `"error"` (never raises).
- `TC-01-P4-CHAT-01`: `build_executor()` returns valid `AgentExecutor` with `.invoke`.
- `TC-01-P4-CHAT-02`: `process_message("What is the dashboard summary?", "test-session-01", executor)` -> `dict` with non-empty `"output"`.
- `TC-01-P4-CHAT-03`: 8-char alphanumeric `session_id` generation helper / state initialization.
- `TC-01-P4-CHAT-04`: Conversation history list tracks user & assistant turns in order.
- `TC-01-P4-CHAT-05`: `intermediate_steps` entries expose `(action, observation)` with `action.tool` (`str`).
- `TC-01-P4-CHAT-06`: `process_message("", "test-session", executor)` handles empty input without crashing, returning `"output"`.
- `TC-01-P4-INT-01`: `MCP_TOOLS` has `len == 6` and exact 6 tool names.
- `TC-01-P4-INT-02`: `"Show me all submitted applications"` invokes `list_applications_by_filter`.
- `TC-01-P4-INT-03`: `"Get details of application number 1"` invokes `get_application_details`.
- `TC-01-P4-INT-04`: `"What is the dashboard summary?"` routes non-empty string output back to caller.
- `TC-01-P4-INT-05`: Multi-turn conversation history preserves prior application context across turns.
- `TC-01-P4-INT-06`: Compound query (`dashboard summary` + `details about application 1`) executes tool chain (`len(steps) >= 1`).
- `TC-01-P4-INT-07`: `upload_document_metadata(1, "id_proof", "test_aadhaar.pdf")` -> returns `dict` without crashing.
- `TC-01-P4-OBS-01`: LangSmith `AI-Readiness-POC-01-P4` records trace run.
- `TC-01-P4-OBS-02`: LangSmith `AI-Readiness-POC-01-P4` run contains `session_id` metadata.
- `TC-01-P4-OBS-03`: `capsys` captures `"mcp.tool_invoke"` span when `get_dashboard_summary()` runs.
- `TC-01-P4-OBS-04`: `capsys` JSON log contains `operation == "chat_message_received"` with matching `session_id`.

### 9.5 Phase 5 Test Contract (25 Cases)
- `TC-01-P5-STATE-01`: `LoanProcessingState.__annotations__` contains all 11 required keys.
- `TC-01-P5-STATE-02`: Initial state dict initializes cleanly with empty dicts/lists/strings.
- `TC-01-P5-STATE-03`: Immutable `{**state, ...}` update sets new keys without mutating original dict or raising `KeyError`.
- `TC-01-P5-STATE-04`: Downstream agent (`compliance_checker`) preserves `applicant_data` populated by earlier node.
- `TC-01-P5-AGENT-01`: `data_collector` populates `applicant_data`, `application_data`, `current_agent == "data_collector"` for existing app.
- `TC-01-P5-AGENT-02`: `data_collector` on `"99999"` appends `"not found"` error to `state["errors"]`.
- `TC-01-P5-AGENT-03`: `risk_assessor` populates `overall_risk_score` (`0..100`) and `credit_risk_level` in `["low", "medium", "high"]`.
- `TC-01-P5-AGENT-04`: `risk_assessor` on CIBIL `580` / low income flags `credit_risk_level` in `["medium", "high"]` and `overall_risk_score <= 70`.
- `TC-01-P5-AGENT-05`: `compliance_checker` on personal loan with all 3 docs sets `documents_complete == True`, `amount_within_limit == True`, `compliance_passed == True`, `missing_documents == []`.
- `TC-01-P5-AGENT-06`: `compliance_checker` on home loan with only `id_proof` sets `documents_complete == False`, `"property_docs"` in `missing_documents` (`len >= 3`), `compliance_passed == False`.
- `TC-01-P5-AGENT-07`: `decision_maker` on low-risk compliant state returns `final_decision` in `["APPROVE", "REQUEST_MORE_INFO"]`, `len(reasoning) > 10`, `current_agent == "decision_maker"`.
- `TC-01-P5-AGENT-08`: `decision_maker` on failed compliance + high risk returns `final_decision` in `["REJECT", "REQUEST_MORE_INFO"]` (NEVER `"APPROVE"`).
- `TC-01-P5-ROUTE-01`: Compiled graph routes to `risk_assessor` when `data_collector` succeeds (`risk_assessment != {}`).
- `TC-01-P5-ROUTE-02`: Compiled graph terminates early on `"99999"` (`len(errors) > 0`, `risk_assessment == {}`, `final_decision == ""`).
- `TC-01-P5-ROUTE-03`: `build_loan_evaluation_graph()` compiles with all 4 nodes (`data_collector`, `risk_assessor`, `compliance_checker`, `decision_maker`).
- `TC-01-P5-ROUTE-04`: `messages` list grows across executed agents (`len >= 3` on valid run).
- `TC-01-P5-ROUTE-05`: Graph skips `decision_maker` on early data collection error (`final_decision == ""`).
- `TC-01-P5-ROUTE-06`: `capsys` captures `"supervisor_routing"` JSON log event during graph execution.
- `TC-01-P5-E2E-01`: `evaluate_loan_application("1")` returns dict with non-empty `final_decision` or `errors`.
- `TC-01-P5-E2E-02`: Valid run sets `final_decision` in `["APPROVE", "REJECT", "REQUEST_MORE_INFO"]`.
- `TC-01-P5-E2E-03`: Valid run populates `len(reasoning) > 20`.
- `TC-01-P5-E2E-04`: LangSmith `AI-Readiness-POC-01-P5` records multi-agent trace runs.
- `TC-01-P5-E2E-05`: Low CIBIL (`550`) + unemployed + missing docs pipeline never returns `"APPROVE"`.
- `TC-01-P5-E2E-06`: Compliant home loan with all 5 docs sets `documents_complete == True`, `compliance_passed == True`, `final_decision` in `["APPROVE", "REQUEST_MORE_INFO"]`.
- `TC-01-P5-E2E-07`: Valid `evaluate_loan_application("1")` output populates `messages` with `{"agent", "message"}` dicts.

---

## 10. Portability & Phase Gate Rules

1. **Zero Hardcoded Machine Paths:**
   - Never commit `C:\Users\...`, `/Users/...`, or any laptop-specific path in code, tests, configs, or docs. Always derive paths from `pathlib.Path(__file__).resolve()` or relative env defaults (`sqlite:///./loan_app.db`, `./chroma_db`).
2. **Dynamic `os.getenv` Lookups at Call Time:**
   - Never bind `os.getenv(...)` values into module-level constants at import time. Resolve `DATABASE_URL`, `SECRET_KEY`, `API_BASE_URL`, `API_JWT_TOKEN`, `GOOGLE_API_KEY`, `CHROMA_PERSIST_DIR`, `POC_ID`, `PHASE`, `ASSOCIATE_ID`, `LANGCHAIN_PROJECT`, `TOP_K_RESULTS`, `CHUNK_SIZE`, and `CHUNK_OVERLAP` dynamically inside functions/helpers at call time so `pytest` `monkeypatch.setenv(...)` works immediately.
3. **Self-Contained `running_api` Test Fixture:**
   - For Phase 3–5 tests that use the `running_api` fixture, start an in-process background `uvicorn` server on a free/test port (or `localhost:8000` if not already running) seeded with a test officer JWT (`API_JWT_TOKEN`), test applicant (`id=1`), and test application (`id=1`) so `pytest` runs 100% self-contained on any laptop without manual server setup!
4. **Mandatory `pytest` + JUnit XML Phase Gate:**
   - Do **not** advance from Phase `N` to Phase `N+1` until all tests for Phase `N` (and prior phase regressions) pass and export JUnit XML:
     ```powershell
     pytest tests/phase{N}/ -v --junitxml=results/phase{N}-results.xml
     ```
   - Note: `results/` and `specs/` are gitignored and must never be staged.
5. **Two-Laptop Git Handoff Protocol:**
   - **Start of Session:** `git pull` (once remote is configured) and read Section 11 below.
   - **End of Session:** Update Section 11 below, verify `git status` is clean (no `.env`, `*.db`, `chroma_db/`, `results/`, `specs/`, `venv/`, `.venv/`, or `node_modules/`), and commit cleanly to `main`.

---

## 11. Current Handoff Status & Next Step

- **Current Status:** *ALL 5 PHASES COMPLETE AND LIVE-VERIFIED: 114/114 tests pass (Phases 1-5, JUnit tests=114, failures=0) against live Gemini and LangSmith*
- **Completed So Far:**
  - Initialized portable Git repository on `main`; `.gitignore`, `AGENTS.md` / `CLAUDE.md` / `GEMINI.md`, `.env.example`, `SETUP.md`.
  - **Phase 1 (2026-12-11, Claude Opus 5.5, personal laptop, Python 3.14.6):**
    - `pytest.ini` (`pythonpath = . backend`, `testpaths = tests`), root `requirements.txt` (includes `backend/requirements.txt` + Streamlit + pytest tooling; Phase 2–5 deps not yet added).
    - Backend `backend/app/`: 5 models, Pydantic v2 schemas (`Create*Schema` + `*Create` aliases), `calculate_emi`, `validate_status_transition`, `create_applicant`, bcrypt + JWT (HS256, 24h) auth, all 13 `/api/v1` endpoints + `PATCH /applications/{id}/documents/{doc_id}/verify`, `GET /health`.
    - Engine/session are created lazily (`app.database.get_engine()` / `SessionLocal()`), so `DATABASE_URL` is read at call time. Service errors (`app/services/exceptions.py`) map to HTTP codes in one handler in `main.py`.
    - RBAC: status PATCH and document verify are `loan_officer`/`manager` only (`applicant` -> `403`); `approved -> disbursed` is manager-only; managers may send `"override": true` to bypass transition rules (non-managers -> `403`).
    - Response timestamps are serialized as UTC (`...Z`) via `app/schemas/common.py::UTCDateTime`.
    - Observability: `structlog` JSON with all mandatory fields (`app/utils/logging_config.py`, plus `log_operation(...)` timing helper used by every route), request-ID middleware (`X-Request-ID`), capsys-safe OTel (`_DynamicStdout` + `SimpleSpanProcessor`, one span per line), `FastAPIInstrumentor`, `db.query` and `auth.validate` spans.
    - Tests: `tests/conftest.py` (session-wide logging/OTel setup) and `tests/phase1/` (`conftest.py` = in-memory SQLite `StaticPool` + `get_db` override + officer JWT fixtures; `test_unit.py`, `test_api.py`, `test_db.py` = exactly 20 cases). Tests live only under root `tests/`, with no `backend/tests/` copy.
    - React frontend `frontend/` uses **Vite** (not Create React App) on port 3000. `npm start` runs the dev server; it reads the repo-root `.env` and accepts the `REACT_APP_API_BASE_URL` name. Components: LoginRegister, ApplicationList, ApplicationForm (with inline applicant creation), ApplicationDetail (timeline, status update, document upload/verify), Dashboard, StatusBadge. No `src/pages/` directory, because routes render the components directly.
    - Streamlit `frontend_streamlit/app.py`: login/register, filtered list, new application (+ applicant helper), detail/status/documents, dashboard.
  - **Verification:** `pytest tests/phase1/ -v --junitxml=results/phase1-results.xml` -> **20 passed** (JUnit: tests=20, failures=0). The React UI was run end-to-end against a live uvicorn server: register, login, create applicant and application, client-side validation, status update, document upload and verify. Every Streamlit view was exercised with `streamlit.testing.v1.AppTest` against the live API (no exceptions). `npm run build` passes.
  - **Cross-laptop re-verification (2026-12-11, work laptop, Python 3.14.10):** fresh `py -3.14 -m venv venv` + `pip-system-certs` + `requirements.txt` installed with no pin changes; `pytest tests/phase1/` -> **20 passed**. A `pip --dry-run --only-binary=:all:` of the Phase 2 stack (`langchain` 1.x, `langchain-chroma`, `langchain-google-genai`, `chromadb` 1.x, `langsmith`) resolves to wheels on 3.14. The spec's 2024 pins (`langchain==0.2.6`, `chromadb==0.5.3`) do not, so use `>=` floors. LangChain 1.x moved `langchain.text_splitter` to `langchain_text_splitters`.
  - **Known non-blocking warning:** the starlette TestClient emits `StarletteDeprecationWarning` (it suggests `httpx2`). Tests are unaffected.
  - **UI redesign (2026-12-11, Claude Opus 5.5, work laptop):** Both Phase 1 frontends were redesigned to the §12 design language. API integrations and every Phase 1 capability are unchanged. React now has a sidebar shell, status tabs with counts and a date-range filter, a detail progress stepper, a document checklist per loan type, and a dashboard share bar. Streamlit was rebuilt on `st.navigation` using the new shared `ui_kit/` package. `npm run build` passes. Both UIs were screenshot-checked at 1440px (React also at 390px) against a seeded API, with no console errors or Streamlit exceptions.
  - **Windows latency fix:** `API_BASE_URL` in `.env.example` is now `http://127.0.0.1:8000/api/v1`. With `localhost`, Python's `requests` tries IPv6 `::1` first and waits about 2 s per call before falling back to uvicorn's IPv4 socket. This affects the Streamlit UIs and the Phase 3–5 API tools. Code defaults are unchanged.
  - **Phase 2 (2026-12-11, Claude Opus 5.5, work laptop, Python 3.14.10):**
    - `requirements.txt` now includes the Phase 2 stack with `>=` floors. Spec 2024 pins have no 3.14 wheels; installed versions were `langchain` 1.6, `langchain-google-genai` 4.6, `chromadb` 1.5, `langsmith` 0.16.
    - `rag/`:
      - `config.py`: call-time env helpers.
      - `store.py`: shared embeddings and Chroma factories.
      - `user_manual.md`: the verbatim 13-section manual. It splits into 34 chunks, the largest 507 chars.
      - `ingest.py`: deterministic `chunk_{i}` IDs; stale IDs are deleted on re-run.
      - `rag_chain.py`:
        - `SafeRetriever` returns `[]` for a blank query without calling the embedder.
        - The chain accepts either a question string, or `{"question", "docs"}` so `answer_question` retrieves only once.
        - The prompt is grounded, with the exact helpdesk fallback.
        - `@traceable(..., project_name="AI-Readiness-POC-01-P2")`.
        - Spans `rag.retrieve` / `rag.generate`; log events `question_received` / `retrieval_complete` / `question_answered` / `llm_error`.
      - `chatbot.py`: built on `ui_kit`. Sample questions really get answered (the spec's sample only appended them to history). Sources appear in an expander, the knowledge-base-empty state is handled, and the caches are keyed on settings.
    - `tests/phase2/` holds 20 cases. `conftest.py` pins the LangSmith project, ingests once if the collection is empty, and polls LangSmith for runs. Network tests skip only when the API keys are missing.
    - **Model change:** Google retired `gemini-2.0-flash` and `text-embedding-004`, so both now 404. The defaults and `.env.example` use `gemini-3.5-flash-lite` (0.6–1.1 s warm) and `models/gemini-embedding-001`. `gemini-3.7/3.8-flash` work too but were returning 503 (overloaded) at the time. Chat retries 503s 6 times by default.
    - **`pip-system-certs` removed:** it recursed infinitely inside `truststore` alongside `httpx2`. `httpx2` and pip 24.2+ already trust the Windows store. `SETUP.md` updated.
    - **Verification on the work laptop:**
      - `pytest tests/phase1 tests/phase2` gives 22 passed: 20 from Phase 1 plus ING-01 and ING-02. The other 18 fail only because Wipro Zscaler blocks `generativelanguage.googleapis.com` (category "Generative AI and ML Applications"); LangSmith is reachable.
      - An offline harness with fake embeddings and a fake chat model confirmed: ingest dedup (34→34), all 5 spans, k=4, empty-query guard, `chain.invoke(str)`, the `answer_question` contract and `question_answered` fields.
      - Streamlit `AppTest` confirmed the chatbot's sample click, typed input, sources and empty-KB warning. A screenshot check against §12 was also done.
  - **Phase 2 live verification (2026-12-11, Claude Opus 5.5, personal laptop, Python 3.14.6):**
    - `python rag/ingest.py` against live Gemini stored 34 chunks. A second run still left 34, so there are no duplicates.
    - `pytest tests/phase1 tests/phase2 --junitxml=results/phase2-results.xml` gave **38 passed, 2 failed**. The two failures are OBS-01 and OBS-04. The LangSmith key in `.env` gets `403` on every authenticated call, including run writes, from both US and EU endpoints, so `@traceable` traces are dropped too. **Re-run those two once `.env` has a working LangSmith Personal Access Token, plus `LANGSMITH_WORKSPACE_ID` for org-scoped keys.**
    - **Fixes from the live run:**
      - GEN-01: `gemini-3.5-flash-lite` answered a bare `"650"` three runs in a row. `RAG_PROMPT_TEMPLATE` now requires at least one complete sentence; out-of-scope questions still get the exact helpdesk sentence.
      - OBS-02: back-to-back ingests hit the free-tier per-minute embedding quota (`429 RESOURCE_EXHAUSTED`). `rag/store.py::RetryingGoogleEmbeddings` retries 429/503 with backoff. It honours Google's `retryDelay`, retries up to `GEMINI_MAX_RETRIES` times (default 5), and logs `gemini_retry`. It fails fast on per-day quota and auth errors.
    - The `rag/chatbot.py` smoke test (Streamlit `AppTest`) passed: the 5 sample questions get grounded answers with a sources expander, "capital of France" gets the helpdesk fallback, and there are no exceptions.
    - Note: `gemini-3.5-flash-lite` uses fixed sampling, so `temperature` is ignored (it emits a UserWarning). Answers were stable across runs.
  - **Phase 3 (2026-12-11, Claude Opus 5.5, personal laptop, Python 3.14.6):**
    - `requirements.txt` adds `langchain-classic` (LangChain 1.x moved `create_react_agent` / `AgentExecutor` there) and `requests`.
    - `agent/`:
      - `config.py`: call-time env helpers. `AGENT_MODEL` overrides `GEMINI_MODEL` (default `gemini-3.5-flash-lite`).
      - `tools.py`: the 5 `@tool`s, each with "Use this when" guidance and an `agent.tool_call` span.
        - `_call_api` emits an `api.call` span and never raises: connection errors become "Phase 1 API is unavailable", 404s become "Application N not found", 401s ask for a token.
        - IDs are parsed from loose input (`"5"`, `"#5"`, JSON).
        - `list_applications` parses filters from a single ReAct string (JSON, `key=value` or free text). "Pending/in review" maps to `under_review`.
        - Output passes through `_summarize_if_long` (threshold 2000).
        - `search_loan_policy` caches the Phase 2 chain.
      - `summarizer.py`: `summarize_text` with an `agent.summarize` span. If the model fails it falls back to a truncated copy, so long context never breaks a tool.
      - `prompts.py`: `LOAN_AGENT_SYSTEM_PROMPT` ("WHEN TO USE" per tool, multi-tool synthesis, overview for vague on-topic questions, refusal only for off-topic ones) and `REACT_PROMPT`.
      - `agent.py`: `TOOLS`, `build_agent()` (`max_iterations=8`, a format-hint `handle_parsing_errors`, intermediate steps) and `@traceable run_agent` (project P3, with `agent.reasoning` spans). It returns `output`, `intermediate_steps` and `tools_used`.
      - `agent_app.py`: a Streamlit chat on `ui_kit`.
        - It shows an API connection status. When signed out, a sidebar form signs in and sets `API_JWT_TOKEN` at runtime.
        - Sample queries are in the sidebar.
        - Each answer has a "Used N tools" expander showing each step's input and output.
        - The last 3 exchanges go to the agent so follow-ups resolve.
    - Tests:
      - `tests/conftest.py::running_api` (§10.3): its own `create_app()` instance with a temp SQLite DB, lifespan off, served by uvicorn on a free port. It is seeded through the real API with an officer, applicant 1 + application 1 (personal, 3 docs) and applicant 2 + application 2 (home, `under_review`), and it sets `API_BASE_URL` / `API_JWT_TOKEN` for the session.
      - `tests/live_helpers.py`: key-presence skips, a `phase_env` project router and `wait_for_runs(project, ...)`.
      - `tests/phase3/`: 20 cases. E2E-04 asserts the exact seeded count (1 under review).
    - **Bug caught by reading live answers (the tests had passed):** the `"review"` alias re-matched inside an already-replaced `"pending under_review"`, so the status filter was dropped and the agent answered "2 pending review", listing a submitted application. Fixed with a single-pass, word-bounded regex. E2E-04 now asserts the count.
    - **Verification:** `pytest tests/phase1 tests/phase2 tests/phase3 --junitxml=results/phase3-results.xml` gave **57 passed, 3 failed** (60 tests). The 3 failures are P2 OBS-01/04 and P3 E2E-06, all LangSmith `403`.
      - A probe of 7 live queries showed correct tools, no parse errors and 1–18 s per answer. It covered a status lookup, a multi-tool record + policy question, a pending-review count, a vague query, a two-hop applicant credit score, a missing ID and an off-topic question.
      - A Streamlit `AppTest` run checked the offline, signed-out, sign-in, sample-question and history-dependent follow-up states, with no exceptions.
  - **Phase 4 (2026-12-12, Claude Sonnet 5.5, personal laptop, Python 3.14.6):**
    - `requirements.txt` adds `fastmcp>=2.0` (installed 4.2.9; its `@mcp.tool()` returns the plain function, but the code does not rely on that).
    - `mcp_server/`:
      - `mcp_app.py`: `mcp = FastMCP(...)`.
        - The 6 tools are plain functions in `TOOL_FUNCTIONS`, registered with `mcp.tool()(fn)` without rebinding the names, so they are both discoverable and directly callable.
        - `_api(...)` reads `API_BASE_URL` / `API_JWT_TOKEN` at call time and wraps each call in an `mcp.tool_invoke` span (`mcp.tool_name`, `mcp.session_id`, `mcp.input`, `mcp.success`) plus an `mcp.response` span.
        - Errors come back as `{"error": ..., "status_code": ...}` and never raise: 401, 403 (RBAC), 404, 422 (messages flattened) and API unreachable.
        - `python -m mcp_server.mcp_app [--http]` serves for real. `--http` uses `MCP_SERVER_HOST` / `MCP_SERVER_PORT` at `/mcp`; I verified `list_tools` and `call_tool` over HTTP with a fastmcp `Client`.
        - `current_session_id` is a ContextVar the chat sets, so tool spans and logs carry the conversation's `session_id`.
      - `mcp_client.py`: `MCP_TOOLS` (6 `LenientStructuredTool`s with pydantic arg schemas, exact MCP names).
        - A text ReAct agent sends one string as `Action Input`, but stock `StructuredTool` validates it against the first field only, so multi-argument tools fail.
        - `_parse_input` first coerces JSON, a Python-literal dict, `key=value` pairs or a bare scalar (`"application 5"` -> 5) into the argument dict.
        - Validation errors become an `{"error": ...}` observation, not an exception. Observations are JSON, capped at 6000 chars.
      - `chat_interface.py`: `build_executor()` (ReAct over `MCP_TOOLS`, `max_iterations=8`), `SESSION_HISTORIES`, `new_session_id()` (8 hex chars) and `@traceable process_message(...)`.
        - `process_message` injects the last 4 exchanges, handles empty input, and logs `chat_message_received` / `chat_message_processed` with `session_id`, `poc_id`, `phase=4`.
        - It emits `chat.message` and `mcp.response` spans, and passes `config={metadata, tags=["session:<id>"]}` to the executor.
        - It returns a friendly `{"output", "error"}` if the model is down, and does not store that turn in history.
        - The UI (`run_ui`) shows API status and inline sign-in (shared `agent/ui_shared.py`, also used by the Phase 3 UI), samples, tool-step expanders (labelled Status update, Application lookup, ...), session ID and New conversation.
      - The system prompt makes writes explicit. The agent must ask for missing submit fields, must ask for a reason before rejecting, and must not retry a refused change with other values. The API enforces RBAC anyway.
    - **Bug caught by driving the UI, not by the contract tests:** `streamlit run` re-executes the script on every rerun, so the module-level `SESSION_HISTORIES` was recreated each time and follow-ups ("Approve it") lost their context in the UI. The file now delegates to its normally imported copy when `__name__ == "__main__"` under Streamlit. `tests/phase4/test_ui_regression.py` (an extra test, not in the 25) reproduces it with `AppTest` and a stub model. It fails without the fix and passes with it.
    - **Gemini free-tier rate limit (found live):** 15 generate requests/min/model; a ReAct turn makes 2+ calls and a policy search adds one, so a compound chat query returned `GoogleRateLimitError`. `rag/config.py::chat_rate_limiter()` is one shared `InMemoryRateLimiter` (`GEMINI_REQUESTS_PER_MINUTE`, default 12, 0 disables) passed to every `ChatGoogleGenerativeAI` (Phase 2 chain, Phase 3 agent and summarizer, Phase 4 chat). Calls are paced about 5 s apart, the full 86-test run takes about 4.7 min, and no 429s occurred.
    - **Test infrastructure:** `tests/conftest.py::serve_seeded_api` is now a reusable generator behind `running_api`. `tests/phase4/conftest.py` overrides `running_api` with its own seeded API, because Phase 4 tests submit, update and upload data and must not disturb Phase 3's exact-count assertions.
    - **Verification:** `pytest tests/phase1 tests/phase2 tests/phase3 tests/phase4 --junitxml=results/phase4-results.xml` -> **81 passed, 5 failed (86 tests)**. All 5 failures are LangSmith `403`. Phase 4 alone: 23 of 25 contract cases pass, plus the regression test.
      - Live probe: "Show application 2" then "Approve it" resolved the pronoun and approved application 2. Rejecting a `submitted` application was refused by the API and explained. Empty input was handled.
      - Chat UI via `AppTest`: offline, signed-out, sign-in, sample, a write action, and New conversation clearing the history. No exceptions.
      - **P4 OBS-01/02 have never run against LangSmith.** The code that sets `session_id` run metadata (`_tag_run` plus the executor `config`) is unverified until a working key is available.
  - **Phase 5 (2026-12-12, Claude Sonnet 5.5, personal laptop, Python 3.14.6):**
    - `requirements.txt` adds `langgraph>=1.0` (installed 1.3.2).
    - `multi_agent/`:
      - `state.py`: the 3 TypedDicts (11 `LoanProcessingState` fields) and `initial_state()`.
      - `common.py`: `activation()` (the `agent.<name>.activate` span with `agent.name` and `agent.duration_ms`, plus logs), `update()` (non-mutating `{**state, ...}` with message and `current_agent`), and `write_text()` (a Gemini call that returns None on failure, so callers fall back to template prose).
      - `agents/`: four `@traceable` nodes.
        - `data_collector` reads application, applicant and documents through the API. A 404 or an outage goes into `errors`.
        - `risk_assessor` uses the exact §8.2 formulas. Gemini only writes `risk_summary`; the numbers never depend on it.
        - `compliance_checker` uses `REQUIRED_DOCS` / `LOAN_LIMITS`. Its KYC note distinguishes "id_proof uploaded but not yet verified" from "no id_proof".
        - `decision_maker`: `decide()` is the rule table (unfixable compliance or score < 40 -> REJECT; compliance failed -> REQUEST_MORE_INFO; compliant with score >= 60 and EMI affordable -> APPROVE; otherwise REQUEST_MORE_INFO). Gemini only explains the decision it is given, so APPROVE with failed compliance is impossible by construction.
      - `graph.py`: `should_continue_after_data_collection` (emits the `supervisor.route` span and the `supervisor_routing` log with from_agent, to_agent and reason), `build_loan_evaluation_graph()`, and `@traceable evaluate_loan_application` (project P5, `graph.execute` span with `graph.final_decision` and `graph.agents_executed`).
      - `main.py`: `python -m multi_agent.main <id> [--json]` (exit 1 on error) and `streamlit run multi_agent/main.py` on `ui_kit` (an application picker, a decision card, risk and compliance cards with a document checklist, and an agent-trace expander). It only recommends and never changes a status.
    - **Rules to be aware of (from the spec, now visible in behaviour):**
      - **KYC is informational.** `compliance_passed` excludes KYC, as §8.2 defines it, so an application whose ID proof is uploaded but unverified can be APPROVED. Revisit if KYC should block approval.
      - **`age_eligible` is always True.** Applicants have no date of birth, and §8.2 says age fails only if it is explicitly out of bounds.
      - **Limits.** The API caps requests at ₹1 crore, so `LOAN_LIMITS["home"]` (₹5 crore) can never be exceeded through the API; the personal (₹25 lakh) and auto (₹50 lakh) limits can.
    - **Tests:** `tests/phase5/` has 25 contract cases plus 3 extras in `test_runner.py` (CLI success, CLI error exit code, Streamlit page via `AppTest`).
      - `conftest.py` overrides `running_api` with its own seeded API plus a weak applicant (CIBIL 550, unemployed, 1 document) and a complete home loan (5 documents).
      - The `no_llm` fixture swaps in template prose for the routing and runner tests, so they check the topology and not the model. AGENT-03/04/07/08 and E2E-01..03/05..07 use real Gemini.
    - **Found while checking real output (the tests had passed):** the compliance note "KYC not verified: no verified id_proof on file" made the model write "no ID proof on file" for an application that had one. The note now says what is actually true.
    - **Windows console:** the CLI reconfigures stdout to UTF-8, because redirected output uses cp1252 and `print("₹")` would raise.
    - **Verification:** `pytest tests/phase1 ... tests/phase5 --junitxml=results/phase5-results.xml` gives **108 passed, 6 failed (114 tests, about 5.7 min)**.
      - Phase 5 alone: 24 of 25 contract cases pass (E2E-04 needs LangSmith), plus the 3 extras.
      - A live probe covered 5 profiles (a strong personal loan, a home loan with no documents, the weak applicant, a fully documented home loan and a missing application) and the decisions matched the rules. The CLI was run as a real subprocess (exit 0 and 1), and `streamlit run multi_agent/main.py` booted healthy.
      - **P5 E2E-04 has never run against LangSmith.** The run and per-agent trace names (`evaluate_loan_application`, `data_collector`, `risk_assessor`, `compliance_checker`, `decision_maker`) are unverified until a working key is available.
  - **LangSmith resolved (2026-12-12):** the 6 trace checks failed only because the account is in LangSmith's **APAC region** (`apac.smith.langchain.com`), and the key was being sent to the US endpoint, which answers 403. The key itself was valid (HTTP 200 on `https://apac.api.smith.langchain.com`). Fix: `LANGCHAIN_ENDPOINT=https://apac.api.smith.langchain.com` in `.env`; no code change. `.env.example` now documents the US/EU/APAC endpoints. **If a new machine gets 403 on every LangSmith call, check the region first.**
    - Final gate: `pytest tests/phase1 tests/phase2 tests/phase3 tests/phase4 tests/phase5 -v --junitxml=results/phase5-results.xml` -> **114 passed, 0 failed (about 5.8 min)**.
    - The three trace checks that had never run now pass against real LangSmith: P2 OBS-04, P4 OBS-02 (`session_id` run metadata) and P5 E2E-04 (a run for `evaluate_loan_application` and each of the four agents).
  - **Forensic Audit & Cross-Laptop Hardening (2026-12-12, Google Antigravity, work laptop, Python 3.14.10):**
    - Reverted the temporary `.env.local` / committed-`.env` split back to the standard Phase 1 checklist pattern: committed `.env.example` (`PHASE=1`, `127.0.0.1` URLs, `gemini-3.5-flash-lite`, `models/gemini-embedding-001`, `LANGCHAIN_ENDPOINT=https://apac.api.smith.langchain.com`, `GEMINI_REQUESTS_PER_MINUTE=12`, blank key placeholders) + gitignored `.env`. `scripts/bootstrap.py` automatically creates `.env` from `.env.example` and migrates any leftover `.env.local` keys into `.env` on `git pull`.
    - Fixed Phase 4 `write_guard` (`mcp_server/mcp_client.py` + `chat_interface.py`) so `"under_review"` (underscore word boundary), 2-turn rejections/submissions after follow-up prompts, and pronoun IDs from prior conversation turns all succeed while mid-turn prompt injection from tool outputs remains blocked.
    - Fixed offline `pytest` regressions: `build_agent()` / `build_executor()` construct cleanly without `GOOGLE_API_KEY`, `build_rag_chain()` guards `ensure_ingested()` behind `google_api_key()`, `test_ui_regression.py` stubs `google_api_key`, and `CHAT-01/03/06` run offline without skipping.
    - Replaced hardcoded `poc_id="POC-01"` across Phases 2–5 with dynamic `get_poc_id()`, auto-disabled `LANGCHAIN_TRACING_V2` when `LANGCHAIN_API_KEY` is blank, switched per-phase `conftest.py` fixtures to `scope="package"`, escaped `{esc(who)}` + guarded `sys.path` / `load_environment()` / `main()` in `frontend_streamlit/app.py`, added `"loans"` / `"pending"` handling in `agent/tools.py::_parse_filters`, removed `LangChainDeprecationWarning` in `agent/summarizer.py`, and logged `mcp_server_starting` (`--http`) and `database_initialized` (Phase 1 startup).
    - Verified on work laptop: `npm run build` passes, `scripts/doctor.py` passes (0 blocking problems), `pytest tests/phase1` -> **20/20 passed**, and `pytest tests/phase2 tests/phase3 tests/phase4 tests/phase5` offline -> **46 passed, 48 skipped, 0 failed, 0 errors** (all 114 items collected cleanly), plus full mock-LLM/FastMCP/AppTest smoke checks across Phases 1–5.
- **Next Step:** On the personal laptop, `git pull`, run `python scripts\bootstrap.py --no-ingest` once (migrates `.env.local` keys into `.env`), and run the final live 5-phase gate (`pytest tests\phase1 tests\phase2 tests\phase3 tests\phase4 tests\phase5 -v --junitxml=results\phase5-results.xml`) to confirm **114/114 passed**. Optional follow-ups:
  1. Decide whether unverified KYC should block approval (see the Phase 5 rules above).
  2. Add a date of birth to applicants if a real age check is wanted.
  3. If your Gemini plan allows more than 15 requests per minute per model, raise `GEMINI_REQUESTS_PER_MINUTE` in `.env` to shorten the full run.

---

## 12. Design Language (All UIs, Phases 1–5)

**Intent: a quiet private-banking ledger.** The UI should feel calm, precise and trustworthy. The data is the loudest thing on the screen. Avoid gradients, emoji, decorative illustration and "AI template" hero sections.

### 12.1 Principles
1. **Hierarchy through type and space, not colour.** Use one page title (24px/600, −0.02em tracking), short descriptions in secondary ink, and generous whitespace. Cards are white on a warm stone canvas with a 1px hairline border and a barely-there shadow.
2. **Ink is the only brand colour.** Primary actions, the brand mark, focus states and single-series data are near-black ink. Nothing else competes with the status hues.
3. **Status colours are reserved for application state.** They are never used decoratively or for unrelated series. A status is never shown by colour alone: every status pairs **colour + icon + text label**.
4. **Numbers are first-class.** Format money as `₹` with Indian grouping (`₹12,50,000`). Use the compact form for headlines (`₹1.39 Cr`, `₹12.5 L`) with the full value nearby. Use `tabular-nums` wherever numbers align in columns, and proportional figures for hero and stat values. Show tenure in friendly form too (`240 months (20 yrs)`).
5. **Every state is designed.** Use skeletons on first load, and keep the previous data dimmed (no layout jump) while refreshing. Empty states get an icon, a one-line explanation and a next action. Errors are inline alerts that say what to do.
6. **Sentence case everywhere** ("Under review", "New application"). Acronyms stay upper case ("ID proof").
7. **Charts follow the dataviz rules.** No dual axes, and thin marks with 4px rounded data ends. Use a 2px surface gap between stacked segments. Every chart has a legend or table twin, so colour is never the only channel.

### 12.2 Tokens (source of truth: `frontend/src/styles.css` `:root`, mirrored in `ui_kit/streamlit_theme.py` and `.streamlit/config.toml`)
| Token | Value | Use |
|---|---|---|
| `--bg` / `--surface` / `--surface-2` | `#f6f5f2` / `#ffffff` / `#faf9f7` | Canvas / cards / insets, table headers, sidebar |
| `--text` / `--text-2` / `--muted` | `#16181d` / `#5b5f68` / `#8b8f97` | Primary / secondary / tertiary ink |
| `--border` / `--border-soft` | `#e6e3dd` / `#efede8` | Card borders / row dividers |
| `--ink` / `--data` | `#16181d` / `#3f4652` | Primary buttons, brand / single-series bars and meters |
| Radius | 12px cards, 8px controls, pills 999px | |
| Font | **Inter Variable**, self-hosted (`@fontsource-variable/inter` for React, `ui_kit/fonts` for Streamlit). No CDN. | |
| Icons | **Lucide** line icons, 1.75–2.25 stroke (`lucide-react`; `ui_kit.icon()` for Streamlit) | |

**Status palette.** Validated with the dataviz `validate_palette.js`: all checks pass. Red/green sits in the CVD floor band, which is legal because icons and labels are always present.
| Status | Mark | Text | Tint | Icon |
|---|---|---|---|---|
| `submitted` | `#4a90d9` | `#1f5fa6` | `#eef4fb` | send |
| `under_review` | `#c08308` | `#855600` | `#fbf4e4` | clock |
| `approved` | `#1f7a4d` | `#1a6b43` | `#eaf5ef` | check-circle |
| `rejected` | `#b42318` | `#a11f16` | `#fcefee` | x-circle |
| `disbursed` | `#6a3fa0` | `#5b3490` | `#f3eefa` | banknote |

### 12.3 Patterns to reuse
- **App shell:** left sidebar (brand, icon + label nav, user block with sign-out at the bottom) and a content column of at most 1160px. On mobile it collapses to a top bar.
- **Page header:** optional uppercase eyebrow, title (plus status badge on detail pages), description, and actions on the right. A hero amount goes on the right of detail headers.
- **Status:** a badge (tinted pill + icon + label), a progress stepper (Submitted → Under review → Decision → Disbursed, with the last step "Not applicable" after rejection), and a vertical newest-first timeline with remarks in inset boxes.
- **Dashboard:** four stat tiles (label, value, muted detail), a status share bar with a legend table, and single-colour horizontal bars for loan types.
- **Forms:** sectioned cards (a heading and helper text on the left, fields on the right). Show live helper text (amount in lakh/crore, tenure in years), field-level errors, and a sticky summary panel.
- **Streamlit (Phases 2–5):** run from the repo root, so `.streamlit/config.toml` applies. Put the repo root on `sys.path`, then call `ui_kit.apply_theme()` right after `st.set_page_config`. Use `card("unique-name")` for white cards and `page_header`, `badge`, `timeline`, `details_list`, `empty_state` for content. Use `st.logo(LOGO, icon_image=LOGO_MARK)`. Use Material icons (`:material/...:`) on native widgets. Inline `<svg>` is stripped by `st.html`, so use `ui_kit.icon()`, which emits a data-URI `<img>`. Chat UIs (Phases 2 and 4) use `st.chat_message` / `st.chat_input` inside the same shell, with sources and tool calls in `st.expander`.
