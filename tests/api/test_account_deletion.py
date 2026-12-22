"""Deleting an account removes the person and everything they saved."""

import pytest

pytestmark = pytest.mark.usefixtures("database")
PASSWORD = "local-test-only-1"


def _sign_up(client, email):
    body = {"email": email, "password": PASSWORD}
    token = client.post("/api/v1/auth/register", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_deleting_an_account_removes_its_checks_and_sign_in(client):
    headers = _sign_up(client, "leaving@example.test")
    text = {"text": "This is an ordinary sentence for testing account deletion. " * 20}
    created = client.post("/api/v1/analyze/text", json=text, headers=headers).json()

    gone = client.request(
        "DELETE", "/api/v1/auth/account", json={"password": PASSWORD}, headers=headers
    )
    assert gone.status_code == 204

    login = {"email": "leaving@example.test", "password": PASSWORD}
    assert client.post("/api/v1/auth/login", json=login).status_code == 401
    assert client.get("/api/v1/analyses", headers=headers).status_code == 401
    path = f"/api/v1/analyses/{created['analysis_id']}"
    assert (
        client.get(path, headers={"X-Analysis-Token": created["access_token"]}).status_code == 404
    )


def test_deleting_needs_the_right_password_and_a_sign_in(client):
    headers = _sign_up(client, "staying@example.test")
    wrong = client.request(
        "DELETE", "/api/v1/auth/account", json={"password": "nope-nope-1"}, headers=headers
    )
    assert wrong.status_code == 401
    assert client.get("/api/v1/analyses", headers=headers).status_code == 200
    anonymous = client.request("DELETE", "/api/v1/auth/account", json={"password": PASSWORD})
    assert anonymous.status_code == 401


def test_deleting_one_account_leaves_others_alone(client):
    leaving = _sign_up(client, "gone@example.test")
    staying = _sign_up(client, "kept@example.test")
    text = {"text": "This is an ordinary sentence for testing other accounts. " * 20}
    client.post("/api/v1/analyze/text", json=text, headers=staying)
    client.request("DELETE", "/api/v1/auth/account", json={"password": PASSWORD}, headers=leaving)
    assert client.get("/api/v1/analyses", headers=staying).json()["total"] == 1
