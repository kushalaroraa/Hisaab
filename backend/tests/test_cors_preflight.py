import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PRODUCTION_ORIGIN = "https://hisaab-mu-seven.vercel.app"
DISALLOWED_ORIGIN = "https://unauthorized-domain.com"

def test_cors_options_preflight_register():
    """Verify OPTIONS preflight on /api/auth/register returns correct CORS headers."""
    response = client.options(
        "/api/auth/register",
        headers={
            "Origin": PRODUCTION_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN
    assert response.headers.get("access-control-allow-credentials") == "true"
    allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
    assert "content-type" in allowed_headers
    assert "authorization" in allowed_headers

def test_cors_options_preflight_login():
    """Verify OPTIONS preflight on /api/auth/login returns correct CORS headers."""
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": PRODUCTION_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN
    assert response.headers.get("access-control-allow-credentials") == "true"

def test_cors_options_preflight_upload_with_cache_and_pragma_headers():
    """Verify OPTIONS preflight on /api/invoices/upload succeeds with cache-control and pragma headers."""
    response = client.options(
        "/api/invoices/upload",
        headers={
            "Origin": PRODUCTION_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,cache-control,pragma",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN
    assert response.headers.get("access-control-allow-credentials") == "true"
    allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
    assert "cache-control" in allowed_headers
    assert "pragma" in allowed_headers
    assert "authorization" in allowed_headers

def test_cors_options_disallowed_origin():
    """Verify unauthorized origins are not granted access-control-allow-origin."""
    response = client.options(
        "/api/auth/register",
        headers={
            "Origin": DISALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None

def test_cors_post_register_success():
    """Verify successful POST registration returns CORS headers."""
    import uuid
    uid = uuid.uuid4().hex[:6]
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"cors_user_{uid}@example.com",
            "password": "Password123!",
            "full_name": "CORS User",
        },
        headers={"Origin": PRODUCTION_ORIGIN},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN
    assert response.headers.get("access-control-allow-credentials") == "true"

def test_cors_post_login_success():
    """Verify successful POST login returns CORS headers."""
    import uuid
    uid = uuid.uuid4().hex[:6]
    email = f"cors_login_{uid}@example.com"
    client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Login User"},
    )
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
        headers={"Origin": PRODUCTION_ORIGIN},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN

def test_cors_error_response_contains_cors_headers():
    """Verify 401 and 422 error responses include access-control-allow-origin."""
    # 401 error
    res_401 = client.post(
        "/api/auth/login",
        json={"email": "nonexistent_user@example.com", "password": "wrongpassword"},
        headers={"Origin": PRODUCTION_ORIGIN},
    )
    assert res_401.status_code == 401
    assert res_401.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN

    # 422 error
    res_422 = client.post(
        "/api/auth/login",
        json={},
        headers={"Origin": PRODUCTION_ORIGIN},
    )
    assert res_422.status_code == 422
    assert res_422.headers.get("access-control-allow-origin") == PRODUCTION_ORIGIN
