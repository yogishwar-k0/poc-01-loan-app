"""Shared fixtures across all phase test suites (run from the repo root)."""
import os
import socket
import threading
import time

import pytest
import requests

from app.utils.logging_config import configure_logging
from app.utils.otel_config import setup_tracing

SEED_OFFICER = {"name": "Seed Officer", "email": "seed.officer@test.com", "password": "Seed@1234"}


@pytest.fixture(autouse=True, scope="session")
def _observability():
    """Install structlog + the capsys-safe OTel provider once per test session.

    Both write through a proxy that resolves sys.stdout at emit time, so `capsys`
    captures spans and JSON logs even though setup happens before capture starts.
    """
    configure_logging()
    setup_tracing()
    yield


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _seed(base: str) -> dict:
    """Create the officer, applicant 1 and application 1 (plus a little variety) through the real API."""
    session = requests.Session()
    session.post(f"{base}/auth/register", json=SEED_OFFICER, timeout=10).raise_for_status()
    login = session.post(f"{base}/auth/login", json={k: SEED_OFFICER[k] for k in ("email", "password")}, timeout=10)
    login.raise_for_status()
    token = login.json()["access_token"]
    session.headers["Authorization"] = f"Bearer {token}"

    def post(path, body):
        response = session.post(f"{base}{path}", json=body, timeout=10)
        response.raise_for_status()
        return response.json()

    applicant = post("/applicants", {
        "name": "Ravi Kumar", "email": "ravi.kumar@example.com", "phone": "9876543210",
        "credit_score": 760, "annual_income": 1200000.0, "employment_status": "salaried",
    })
    application = post("/applications", {
        "applicant_id": applicant["id"], "loan_type": "personal", "amount_requested": 500000.0,
        "tenure_months": 36, "purpose": "Home renovation",
    })
    for doc_type in ("id_proof", "income_proof", "bank_statement"):
        post(f"/applications/{application['id']}/documents", {"doc_type": doc_type, "file_name": f"{doc_type}.pdf"})

    second = post("/applicants", {
        "name": "Meera Iyer", "email": "meera.iyer@example.com", "phone": "9123456780",
        "credit_score": 710, "annual_income": 1800000.0, "employment_status": "self_employed",
    })
    home = post("/applications", {
        "applicant_id": second["id"], "loan_type": "home", "amount_requested": 4000000.0,
        "tenure_months": 240, "purpose": "Purchase of 2BHK flat",
    })
    session.patch(f"{base}/applications/{home['id']}/status",
                  json={"new_status": "under_review", "remarks": "Documents received"}, timeout=10).raise_for_status()

    return {"token": token, "applicant_id": applicant["id"], "application_id": application["id"],
            "under_review_application_id": home["id"]}


def serve_seeded_api(tmp_path_factory):
    """Generator behind `running_api`: a live Phase 1 API on a free local port, seeded with test data.

    Uses its own FastAPI app instance and SQLite file, so it never touches loan_app.db or the Phase 1 test
    overrides. Sets API_BASE_URL and API_JWT_TOKEN while it runs and restores them afterwards. Suites that
    write data (Phase 4+) override `running_api` with their own instance so they cannot disturb the exact
    counts other suites assert on.
    """
    import uvicorn
    from sqlalchemy.orm import sessionmaker

    import app.models  # noqa: F401
    from app.database import Base, build_engine, get_db
    from app.main import create_app

    engine = build_engine(f"sqlite:///{tmp_path_factory.mktemp('running_api') / 'api.db'}")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    api = create_app()
    api.dependency_overrides[get_db] = _get_db
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=port, log_level="warning",
                                           access_log=False, lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("running_api: uvicorn did not start within 15 s")
        time.sleep(0.05)

    base = f"http://127.0.0.1:{port}/api/v1"
    seeded = _seed(base)
    previous = {k: os.environ.get(k) for k in ("API_BASE_URL", "API_JWT_TOKEN")}
    os.environ.update({"API_BASE_URL": base, "API_JWT_TOKEN": seeded["token"]})
    yield {"base_url": base, **seeded}

    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    server.should_exit = True
    thread.join(timeout=10)
    engine.dispose()


@pytest.fixture(scope="session")
def running_api(tmp_path_factory):
    """A live, seeded Phase 1 API (AGENTS.md section 10.3), shared by the read-only suites."""
    yield from serve_seeded_api(tmp_path_factory)
