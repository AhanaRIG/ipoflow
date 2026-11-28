from app.security import hash_password, sign_callback, verify_callback_signature, verify_password
from tests.helpers import login_headers


def test_password_hash_roundtrip():
    stored = hash_password("correct horse")
    assert verify_password("correct horse", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("anything", "not-a-valid-hash")


def test_callback_signature():
    body = b'{"a": 1}'
    assert verify_callback_signature(body, sign_callback(body))
    assert not verify_callback_signature(b'{"a": 2}', sign_callback(body))


def test_register_login_and_duplicate_email(client):
    login_headers(client, email="a@example.com")
    again = client.post(
        "/auth/register",
        json={"email": "A@example.com", "full_name": "Again", "password": "Passw0rd!123"},
    )
    assert again.status_code == 409


def test_wrong_password_is_rejected(client):
    login_headers(client, email="b@example.com")
    response = client.post("/auth/login", json={"email": "b@example.com", "password": "nope-nope"})
    assert response.status_code == 401


def test_admin_endpoints_need_key(client):
    assert client.get("/admin/stats").status_code == 401
    assert client.get("/admin/stats", headers={"X-Admin-Key": "dev-admin-key"}).status_code == 200
