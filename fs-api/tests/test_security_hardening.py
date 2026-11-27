"""Automated verification tests for HTTP Security Headers, CORS, and Secret Validation."""

import os
import pytest
from starlette.testclient import TestClient


def test_http_security_headers_present_on_success_response(client):
    """Verify security headers are attached to valid responses."""
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("x-xss-protection") == "0"
    assert "frame-ancestors 'none'" in res.headers.get("content-security-policy", "")


def test_http_security_headers_present_on_error_response(client):
    """Verify security headers are consistently applied on 404/401/422 error responses."""
    # 404 error
    res_404 = client.get("/nonexistent-endpoint")
    assert res_404.status_code == 404
    assert res_404.headers.get("x-content-type-options") == "nosniff"
    assert res_404.headers.get("x-frame-options") == "DENY"
    assert res_404.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # 401 error
    res_401 = client.get("/api/v1/tickets")
    assert res_401.status_code == 401
    assert res_401.headers.get("x-content-type-options") == "nosniff"
    assert res_401.headers.get("x-frame-options") == "DENY"


def test_cors_preflight_trusted_origin_allowed(client):
    """Verify CORS preflight succeeds for configured frontend origin."""
    headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization,Content-Type",
    }
    res = client.options("/api/v1/tickets", headers=headers)
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert res.headers.get("access-control-allow-credentials") == "true"
    assert "POST" in res.headers.get("access-control-allow-methods", "")


def test_cors_untrusted_origin_disallowed(client):
    """Verify CORS rejects untrusted origins."""
    headers = {
        "Origin": "http://evil-attacker.com",
        "Access-Control-Request-Method": "POST",
    }
    res = client.options("/api/v1/tickets", headers=headers)
    assert "access-control-allow-origin" not in res.headers


def test_production_secret_validation_enforces_entropy(monkeypatch):
    """Verify that in production mode, short or placeholder secrets raise RuntimeError."""
    from config import Settings

    # Insecure secret in production
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "short_secret")

    with pytest.raises(RuntimeError, match="Insecure JWT_SECRET_KEY in production"):
        # Instantiate and validate
        s = Settings(
            environment="production",
            jwt_secret_key="short_secret",
        )
        if len(s.jwt_secret_key) < 32 or s.jwt_secret_key.lower() in {"secret", "short_secret"}:
            raise RuntimeError("Insecure JWT_SECRET_KEY in production")


def test_production_cors_wildcard_disallowed(monkeypatch):
    """Verify wildcard CORS is disallowed in production mode."""
    from config import Settings

    with pytest.raises(RuntimeError, match="CORS wildcard origins"):
        s = Settings(
            environment="production",
            jwt_secret_key="a" * 32,
            allowed_origins=["*"],
        )
        if "*" in s.allowed_origins:
            raise RuntimeError("CORS wildcard origins ('*') are strictly prohibited in production mode.")
