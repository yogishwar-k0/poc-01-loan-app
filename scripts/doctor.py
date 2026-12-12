"""Preflight check for any laptop: `python scripts/doctor.py`  (exit code 1 if something blocks the project).

Standard library only, so it also runs before the dependencies are installed. It never prints secrets.
It checks the Python version, the installed packages, Node, `.env.example` / `.env`, the two API keys (and
whether the network lets Gemini and LangSmith through) and the vector store.
"""
import importlib.metadata as md
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_MIN, PY_MAX = (3, 11), (3, 14)
PACKAGES = ["fastapi", "sqlalchemy", "uvicorn", "pydantic", "python-jose", "bcrypt", "structlog", "streamlit",
            "langchain", "langchain-google-genai", "langchain-chroma", "chromadb", "langsmith", "langgraph",
            "langchain-classic", "fastmcp", "pytest"]
LANGSMITH_REGIONS = {"US": "https://api.smith.langchain.com", "EU": "https://eu.api.smith.langchain.com",
                     "APAC": "https://apac.api.smith.langchain.com"}

failures = 0


def report(level: str, message: str, hint: str = "") -> None:
    global failures
    failures += level == "FAIL"
    print(f"[{level:^4}] {message}")
    if hint:
        print(f"         -> {hint}")


def load_env() -> None:
    """Same precedence as the app: real environment variables win over `.env`."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def real(value: str | None) -> bool:
    return bool(value) and not value.startswith(("your-", "replace-"))


def http(url: str, headers: dict | None = None, timeout: float = 15) -> tuple[int, str, str]:
    """(status, content-type, body[:300]); status 0 means the network refused or timed out."""
    request = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read(300).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", ""), exc.read(300).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return 0, "", f"{type(exc).__name__}: {exc}"


def check_python() -> None:
    version = sys.version_info[:2]
    label = f"Python {sys.version.split()[0]}"
    if version < PY_MIN or version > PY_MAX:
        report("FAIL", f"{label} is outside the supported range 3.11-3.14",
               "install 3.12, 3.13 or 3.14 and create the virtual environment with it, e.g. `py -3.14 scripts\\bootstrap.py`")
    else:
        report("OK", label)
    if sys.prefix == sys.base_prefix:
        report("WARN", "not running inside a virtual environment", "run scripts/bootstrap.py, or activate .venv / venv")


def check_packages() -> None:
    missing, versions = [], []
    for name in PACKAGES:
        try:
            versions.append(f"{name} {md.version(name)}")
        except md.PackageNotFoundError:
            missing.append(name)
    if missing:
        report("FAIL", f"missing packages: {', '.join(missing)}", "pip install -r requirements.txt  (or run scripts/bootstrap.py)")
    else:
        report("OK", f"all {len(PACKAGES)} key packages installed")
    try:
        md.version("pip-system-certs")
    except md.PackageNotFoundError:
        pass
    else:
        report("FAIL", "pip-system-certs is installed",
               "it makes every Gemini/LangSmith HTTPS call fail; run `pip uninstall -y pip-system-certs`")


def check_node() -> None:
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        report("WARN", "Node.js / npm not found: the React frontend cannot run", "install Node 18+ from nodejs.org (the Python parts do not need it)")
        return
    report("OK", "Node.js and npm found")
    if not (ROOT / "frontend" / "node_modules").exists():
        report("WARN", "frontend dependencies are not installed", "cd frontend && npm install")


def check_env_files() -> None:
    example, env_file, legacy_local = ROOT / ".env.example", ROOT / ".env", ROOT / ".env.local"
    report("OK" if example.exists() else "FAIL",
           ".env.example template present" if example.exists() else ".env.example is missing",
           "" if example.exists() else "restore it from git: git checkout -- .env.example")
    if env_file.exists():
        report("OK", ".env (local gitignored config) present")
    else:
        report("WARN", ".env is missing: copy .env.example to .env and add your keys",
               "Copy-Item .env.example .env  (or run python scripts/bootstrap.py)")
    if legacy_local.exists():
        report("WARN", "leftover .env.local found (only .env is read now)",
               "run `python scripts/bootstrap.py --skip-node --no-ingest` to migrate its keys into .env")


def check_gemini() -> None:
    key = os.getenv("GOOGLE_API_KEY")
    if not real(key):
        report("WARN", "GOOGLE_API_KEY not set: RAG, agent, chat and underwriting prose need it", "add it to .env")
        return
    status, content_type, body = http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                      {"x-goog-api-key": key})
    if status == 200:
        report("OK", "Gemini reachable and the key is accepted")
    elif status == 0:
        report("FAIL", "cannot reach Gemini", f"network blocked or offline ({body[:90]})")
    elif "json" not in content_type:
        report("FAIL", "Gemini request was answered by something that is not Google (HTTP "
                       f"{status}, {content_type or 'no content type'})",
               "a corporate proxy/firewall is blocking generativelanguage.googleapis.com; ask IT for an exception")
    elif status in (400, 401, 403):
        report("FAIL", f"Gemini rejected the key (HTTP {status})",
               "create a key at aistudio.google.com > Get API key (it normally starts with AIza)")
    else:
        report("WARN", f"Gemini answered HTTP {status}", body[:100])


def check_langsmith() -> None:
    key = os.getenv("LANGCHAIN_API_KEY")
    endpoint = (os.getenv("LANGCHAIN_ENDPOINT") or LANGSMITH_REGIONS["US"]).rstrip("/")
    if not real(key):
        report("WARN", "LANGCHAIN_API_KEY not set: tracing is off and the LangSmith tests skip", "add it to .env")
        return
    headers = {"x-api-key": key}
    if os.getenv("LANGSMITH_WORKSPACE_ID"):
        headers["x-tenant-id"] = os.environ["LANGSMITH_WORKSPACE_ID"]
    status, _, body = http(f"{endpoint}/api/v1/sessions?limit=1", headers)
    if status == 200:
        report("OK", f"LangSmith reachable at {endpoint} and the key is accepted")
    elif status == 0:
        report("FAIL", "cannot reach LangSmith", f"network blocked or offline ({body[:90]})")
    elif status in (401, 403):
        working = [name for name, url in LANGSMITH_REGIONS.items()
                   if url != endpoint and http(f"{url}/api/v1/sessions?limit=1", headers)[0] == 200]
        if working:
            report("FAIL", f"LangSmith returned {status} at {endpoint}, but the key works in the {working[0]} region",
                   f"set LANGCHAIN_ENDPOINT={LANGSMITH_REGIONS[working[0]]} in .env")
        else:
            report("FAIL", f"LangSmith rejected the key (HTTP {status}) in every region",
                   "create a Personal Access Token (Settings > API Keys); add LANGSMITH_WORKSPACE_ID if it is workspace-scoped")
    else:
        report("WARN", f"LangSmith answered HTTP {status}", body[:100])


def check_vector_store() -> None:
    path = ROOT / os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    if not path.exists():
        report("WARN", "vector store (chroma_db) not built yet",
               "python rag/ingest.py  (needs a working Gemini key; the Phase 2-3 code and tests also build it on first use)")
        return
    try:
        import chromadb

        count = chromadb.PersistentClient(str(path)).get_collection("poc_01_loan_manual").count()
        report("OK" if count else "WARN", f"vector store holds {count} chunks", "" if count else "python rag/ingest.py")
    except Exception as exc:  # noqa: BLE001
        report("WARN", f"vector store could not be read ({type(exc).__name__})", "delete chroma_db and run python rag/ingest.py")


def main() -> int:
    load_env()
    print(f"POC-01 environment check ({ROOT})\n")
    for check in (check_python, check_packages, check_node, check_env_files, check_gemini, check_langsmith,
                  check_vector_store):
        check()
    print(f"\n{'Problems found: ' + str(failures) if failures else 'No blocking problems.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
