"""Phase 1 fixtures: isolated in-memory SQLite database and an authenticated API client."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, build_engine, get_db
from app.main import app

OFFICER = {"name": "Test Officer", "email": "officer@test.com", "password": "Test@1234"}

APPLICANT_PAYLOAD = {
    "name": "Ravi Kumar",
    "email": "ravi.kumar@example.com",
    "phone": "9876543210",
    "credit_score": 750,
    "annual_income": 1200000.0,
    "employment_status": "salaried",
}


@pytest.fixture
def db_engine(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("PHASE", "1")
    # One shared in-memory connection so the API and the test session see the same data.
    engine = build_engine("sqlite://", poolclass=StaticPool)
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    session = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture
def client(db_engine):
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)

    def _override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(client):
    assert client.post("/api/v1/auth/register", json=OFFICER).status_code == 201
    response = client.post(
        "/api/v1/auth/login", json={"email": OFFICER["email"], "password": OFFICER["password"]}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def applicant(client, auth_headers):
    response = client.post("/api/v1/applicants", json=APPLICANT_PAYLOAD, headers=auth_headers)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def application_payload(applicant):
    return {
        "applicant_id": applicant["id"],
        "loan_type": "personal",
        "amount_requested": 500000.0,
        "tenure_months": 36,
        "purpose": "Home renovation",
    }


@pytest.fixture
def application(client, auth_headers, application_payload):
    response = client.post("/api/v1/applications", json=application_payload, headers=auth_headers)
    assert response.status_code == 201, response.text
    return response.json()
