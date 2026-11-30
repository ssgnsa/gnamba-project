"""Tests pour le middleware SecurityHeadersMiddleware.

Vérifie que les en-têtes de sécurité sont ajoutés à chaque réponse HTTP.
"""

from fastapi.testclient import TestClient

from app.main import app


EXPECTED_HEADERS = {
    "X-Content-Type-Options",
    "X-Frame-Options",
    "X-XSS-Protection",
    "Referrer-Policy",
    "Content-Security-Policy",
}


def test_security_headers_present_on_response():
    """Chaque réponse HTTP doit porter les en-têtes de sécurité."""
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/health")
    for header_name in EXPECTED_HEADERS:
        assert header_name in response.headers, f"En-tête manquant: {header_name}"


def test_security_headers_values():
    """Les valeurs des en-têtes de sécurité doivent être conformes."""
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-XSS-Protection"] == "1; mode=block"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    csp = response.headers["Content-Security-Policy"]
    assert "default-src" in csp
    assert "script-src" in csp
    assert "style-src" in csp


def test_security_headers_on_error_response():
    """Les en-têtes de sécurité doivent aussi s'appliquer aux réponses d'erreur."""
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/nonexistent-route")
    assert "X-Content-Type-Options" in response.headers
    assert "X-Frame-Options" in response.headers
    assert "Content-Security-Policy" in response.headers


def test_security_headers_hsts_uniquement_en_https():
    """HSTS doit être présent en HTTPS et absent en HTTP."""
    client_https = TestClient(app, raise_server_exceptions=False, base_url="https://testserver")
    response_https = client_https.get("/api/v1/health")
    assert response_https.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"

    client_http = TestClient(app, raise_server_exceptions=False, base_url="http://testserver")
    response_http = client_http.get("/api/v1/health")
    assert "Strict-Transport-Security" not in response_http.headers
