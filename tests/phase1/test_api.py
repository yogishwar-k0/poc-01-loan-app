"""Phase 1 API tests — TC-01-P1-API-01..08."""


def test_tc_01_p1_api_01_create_application(client, auth_headers, application_payload):
    """TC-01-P1-API-01: POST /applications with a valid JWT returns 201 and status 'submitted'."""
    response = client.post("/api/v1/applications", json=application_payload, headers=auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] is not None
    assert body["status"] == "submitted"


def test_tc_01_p1_api_02_missing_loan_type(client, auth_headers, application_payload):
    """TC-01-P1-API-02: a missing loan_type returns 422 with 'loan_type' in the error loc."""
    payload = {k: v for k, v in application_payload.items() if k != "loan_type"}
    response = client.post("/api/v1/applications", json=payload, headers=auth_headers)

    assert response.status_code == 422
    assert any("loan_type" in error["loc"] for error in response.json()["detail"])


def test_tc_01_p1_api_03_get_application_nested(client, auth_headers, application):
    """TC-01-P1-API-03: GET /applications/{id} returns nested applicant and status_history."""
    response = client.get(f"/api/v1/applications/{application['id']}", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["applicant"]["id"] == application["applicant_id"]
    assert len(body["status_history"]) >= 1
    assert body["status_history"][0]["new_status"] == "submitted"


def test_tc_01_p1_api_04_application_not_found(client, auth_headers):
    """TC-01-P1-API-04: GET /applications/99999 returns 404 with a detail message."""
    response = client.get("/api/v1/applications/99999", headers=auth_headers)

    assert response.status_code == 404
    assert "detail" in response.json()


def test_tc_01_p1_api_05_update_status(client, auth_headers, application):
    """TC-01-P1-API-05: PATCH status submitted -> under_review returns 200 and persists."""
    response = client.patch(
        f"/api/v1/applications/{application['id']}/status",
        json={"new_status": "under_review", "remarks": "Starting review"},
        headers=auth_headers,
    )
    assert response.status_code == 200

    refreshed = client.get(f"/api/v1/applications/{application['id']}", headers=auth_headers)
    assert refreshed.json()["status"] == "under_review"


def test_tc_01_p1_api_06_status_update_requires_auth(client):
    """TC-01-P1-API-06: PATCH status without an Authorization header returns 401."""
    response = client.patch("/api/v1/applications/1/status", json={"new_status": "under_review"})

    assert response.status_code == 401


def test_tc_01_p1_api_07_filter_by_status(client, auth_headers, application, application_payload):
    """TC-01-P1-API-07: GET /applications?status=submitted returns only submitted applications."""
    second = client.post("/api/v1/applications", json=application_payload, headers=auth_headers).json()
    client.patch(
        f"/api/v1/applications/{second['id']}/status",
        json={"new_status": "under_review"},
        headers=auth_headers,
    )

    response = client.get("/api/v1/applications", params={"status": "submitted"}, headers=auth_headers)

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) >= 1
    assert all(item["status"] == "submitted" for item in items)
    assert second["id"] not in {item["id"] for item in items}


def test_tc_01_p1_api_08_dashboard_summary(client, auth_headers, application):
    """TC-01-P1-API-08: GET /dashboard/summary returns totals and breakdown dicts."""
    response = client.get("/api/v1/dashboard/summary", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total_applications"] >= 1
    assert isinstance(body["by_status"], dict)
    assert isinstance(body["by_loan_type"], dict)
