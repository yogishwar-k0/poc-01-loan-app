# Two-Laptop Windows Setup & Run Guide (`poc-01-loan-app`)

Portable commands for building seamlessly across two Windows laptops (**Claude Opus 5.5 in VS Code** <-> **Google Antigravity**). See `AGENTS.md` for the full 5-phase engineering blueprint.

---

## 1. Prerequisites (Both Windows Laptops)

- **Python 3.11 – 3.14** (**NEVER Python 3.15+**)
  - Each laptop uses whichever of `py -3.12` / `py -3.13` / `py -3.14` is installed locally. If `py -3.15` is also installed, ignore it — always pass the explicit version to `py`.
  - The venv is local to each laptop and gitignored (`venv/` or `.venv/` both work); never commit it.
  ```powershell
  py -0p    # list installed interpreters; pick 3.12, 3.13, or 3.14
  ```
- **Node.js 18+ & npm**
  ```powershell
  node --version
  npm --version
  ```
- **Git** installed and configured (`git config --global user.name`, `git config --global user.email`).

---

## 2. One-Time Setup After Cloning

```powershell
git clone <YOUR_PRIVATE_REPO_URL>
cd poc-01-loan-app

# 1. Create & activate a local virtual environment with the Python installed on THIS laptop
#    (py -3.12, py -3.13, or py -3.14 -- never py -3.15)
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
# Do NOT install pip-system-certs. pip (24.2+) and httpx2 (used by google-genai and langsmith)
# already trust the Windows certificate store, and pip-system-certs makes every Gemini/LangSmith
# HTTPS call fail with infinite recursion inside truststore. If it is installed:
#   pip uninstall -y pip-system-certs

# 2. Create local .env from template and add your API keys
Copy-Item .env.example .env

# 3. Install Python & Frontend dependencies (once created in Phase 1+)
if (Test-Path requirements.txt) { pip install -r requirements.txt }
if (Test-Path backend\requirements.txt) { pip install -r backend\requirements.txt }
if (Test-Path frontend\package.json) { Push-Location frontend; npm install; Pop-Location }
```

---

## 3. Sync Routine When Switching Laptops (`git pull`)

```powershell
git pull origin main
.\venv\Scripts\Activate.ps1    # or .\.venv\Scripts\Activate.ps1, whichever this laptop uses
pip uninstall -y pip-system-certs 2>$null   # see section 2: it breaks Gemini/LangSmith HTTPS calls

# Refresh dependencies if updated
if (Test-Path requirements.txt) { pip install -r requirements.txt }
if (Test-Path frontend\package.json) { Push-Location frontend; npm install; Pop-Location }

# Rebuild local ChromaDB if on Phase 2+ and chroma_db/ does not exist locally
if ((Test-Path rag\ingest.py) -and -not (Test-Path chroma_db)) { python rag\ingest.py }
```

---

## 4. Phase Run & Verification Commands (From Repo Root)

### Phase 1 — Full-Stack CRUD App
```powershell
# Terminal 1: FastAPI Backend (http://localhost:8000/docs)
uvicorn app.main:app --app-dir backend --reload --port 8000

# Terminal 2: React Primary Frontend (http://localhost:3000, Vite dev server)
cd frontend; npm start
# Production build check: cd frontend; npm run build

# Terminal 3: Streamlit Secondary Frontend (http://localhost:8501)
streamlit run frontend_streamlit\app.py

# Phase 1 Gate (20 tests)
pytest tests\phase1\ -v --junitxml=results\phase1-results.xml
```

> **LangSmith region:** set `LANGCHAIN_ENDPOINT` to the region your LangSmith account lives in (the host you log in at):
> US `https://api.smith.langchain.com`, EU `https://eu.api.smith.langchain.com`, APAC `https://apac.api.smith.langchain.com`.
> A valid key sent to the wrong region returns 403 on every call.

### Phase 2 — RAG Q&A Chatbot
Needs `GOOGLE_API_KEY` and `LANGCHAIN_API_KEY` in `.env` and direct access to `generativelanguage.googleapis.com`.
The Wipro work laptop's Zscaler policy blocks the "Generative AI and ML Applications" category, so run Phase 2 on
the personal laptop (or after an Infosec exception is approved).
```powershell
python rag\ingest.py                 # embeds the manual into .\chroma_db (re-runnable, no duplicates)
streamlit run rag\chatbot.py         # http://localhost:8501
pytest tests\phase1 tests\phase2 -v --junitxml=results\phase2-results.xml
```

### Phase 3 — Context-Aware Agent + Live API Tools
```powershell
# UI: start the Phase 1 API on port 8000 first, then sign in from the agent's sidebar
# (or put a token from POST /api/v1/auth/login in API_JWT_TOKEN)
streamlit run agent\agent_app.py
# Tests are self-contained: the running_api fixture starts its own seeded API on a free port
pytest tests\phase1 tests\phase2 tests\phase3 -v --junitxml=results\phase3-results.xml
```

### Phase 4 — FastMCP Server + Stateful Chat Interface
```powershell
# Chat UI: start the Phase 1 API on port 8000 first, then sign in from the sidebar
streamlit run mcp_server\chat_interface.py

# The MCP server itself (for any MCP client such as Claude Desktop); needs API_BASE_URL / API_JWT_TOKEN
python -m mcp_server.mcp_app            # stdio
python -m mcp_server.mcp_app --http     # http://127.0.0.1:8080/mcp  (MCP_SERVER_HOST / MCP_SERVER_PORT)

# Tests are self-contained: Phase 4 starts its own seeded API (its tests submit and update applications)
pytest tests\phase1 tests\phase2 tests\phase3 tests\phase4 -v --junitxml=results\phase4-results.xml
```
Gemini's free tier allows 15 chat requests per minute per model, and a chat turn makes several. Every chat call
waits in one shared limiter (`GEMINI_REQUESTS_PER_MINUTE`, default 12; `0` disables it), so the full suite takes
a few minutes instead of failing with 429s. Raise it if your plan allows more.

### Phase 5 — LangGraph Multi-Agent Underwriting Pipeline
```powershell
# Needs the Phase 1 API (API_BASE_URL) and a token (API_JWT_TOKEN, or sign in on the page)
python -m multi_agent.main 5            # recommendation for application 5 (exit code 1 if it cannot be loaded)
python -m multi_agent.main 5 --json     # the full final state
streamlit run multi_agent\main.py       # the same pipeline as a page

# Tests are self-contained: Phase 5 starts its own seeded API (plus a weak-applicant and a complete home-loan case)
pytest tests\phase1 tests\phase2 tests\phase3 tests\phase4 tests\phase5 -v --junitxml=results\phase5-results.xml
```
The pipeline only recommends (approve, reject or request more information); it never changes an application's status.
