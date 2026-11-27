"""Tests du proxy backend EGS pour les opérations fichiers (FileBrowser).

Vérifie que ``require_permission("documents", ...)`` est appliqué sur chaque
route du proxy et que les non-autorisés reçoivent un 403, ainsi que le 401 en
l'absence d'authentification. FileBrowser n'étant pas joignable dans les tests,
ses appels réseau sont simulés.
"""
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.v1.documents.router import _fb_path
from app.main import app
from app.api.deps import get_current_user

client = TestClient(app)


def _fake_response(status_code=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    resp.json.return_value = json_data or {}
    resp.text = text
    resp.headers = {"content-type": "application/json"}
    return resp


def _override_user(user):
    app.dependency_overrides[get_current_user] = lambda: user


@pytest.fixture(autouse=True)
def _clear_overrides_after_each():
    yield
    app.dependency_overrides.clear()


def _mock_filebrowser_items(items):
    return (
        patch(
            "app.api.v1.documents.router._get_fb_token",
            return_value="fb-test-token",
        ),
        patch(
            "app.api.v1.documents.router.requests.get",
            return_value=_fake_response(json_data={"items": items}),
        ),
    )


def _mock_filebrowser_write():
    return (
        patch(
            "app.api.v1.documents.router._get_fb_token",
            return_value="fb-test-token",
        ),
        patch(
            "app.api.v1.documents.router.requests.post",
            return_value=_fake_response(json_data={"status": "ok"}),
        ),
        patch(
            "app.api.v1.documents.router.requests.delete",
            return_value=_fake_response(json_data={"status": "deleted"}),
        ),
    )


# ---- LIST (read) ----

def test_documents_list_requires_authentication():
    app.dependency_overrides.clear()
    response = client.get("/api/v1/documents")
    assert response.status_code == 401, response.text


def test_documents_list_read_access_for_authorized_roles():
    items = [{"name": "rapport.pdf", "path": "/rapport.pdf", "size": 1234}]
    token_patch, get_patch = _mock_filebrowser_items(items)
    for role in ("admin", "gerant", "gestionnaire", "secretaire"):
        _override_user(
            {"id": f"u-{role}", "role": role, "mfa_verified": True}
        )
        with token_patch, get_patch:
            response = client.get("/api/v1/documents")
        assert response.status_code == 200, f"{role}: {response.text}"
        assert response.json() == items


def test_documents_list_read_denied_for_client_role():
    _override_user({"id": "u-client", "role": "client", "mfa_verified": True})
    response = client.get("/api/v1/documents")
    assert response.status_code == 403, response.text


# ---- UPLOAD (create, admin-only) ----

def test_documents_upload_denied_for_non_admin():
    _override_user(
        {"id": "u-gestionnaire", "role": "gestionnaire", "mfa_verified": True}
    )
    token_patch, post_patch, _ = _mock_filebrowser_write()
    with token_patch, post_patch:
        response = client.post(
            "/api/v1/documents/upload",
            data={"path": "/"},
            files={"file": ("note.txt", b"contenu", "text/plain")},
        )
    assert response.status_code == 403, response.text


def test_documents_upload_allowed_for_admin():
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch, post_patch, _ = _mock_filebrowser_write()
    with token_patch, post_patch:
        response = client.post(
            "/api/v1/documents/upload",
            data={"path": "/"},
            files={"file": ("note.txt", b"contenu", "text/plain")},
        )
    assert response.status_code == 200, response.text


# ---- DELETE (delete, admin-only) ----

def test_documents_delete_denied_for_non_admin():
    _override_user(
        {"id": "u-secretaire", "role": "secretaire", "mfa_verified": True}
    )
    token_patch, _, delete_patch = _mock_filebrowser_write()
    with token_patch, delete_patch:
        response = client.delete("/api/v1/documents/note.txt")
    assert response.status_code == 403, response.text


# ---- PATH TRAVERSAL (CWE-22) ----

def _mock_filebrowser_request(status_code=200, content=b""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    resp.content = content
    resp.headers = {"content-type": "application/octet-stream"}
    return resp


def test_documents_list_path_traversal_rejected():
    """Les chemins contenant '..' doivent être rejetés avec 400."""
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1.documents.router._get_fb_token",
        return_value="fb-test-token",
    )
    with token_patch:
        response = client.get("/api/v1/documents?path=../../../etc/passwd")
    assert response.status_code == 400, response.text


def test_documents_null_byte_rejected():
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1.documents.router._get_fb_token",
        return_value="fb-test-token",
    )
    with token_patch:
        response = client.get("/api/v1/documents?path=/etc/passwd%00")
    assert response.status_code == 400, response.text


def test_documents_valid_path_still_works():
    """Les chemins valides doivent continuer à fonctionner."""
    items = [{"name": "rapport.pdf", "path": "/rapport.pdf", "size": 1234}]
    token_patch, get_patch = _mock_filebrowser_items(items)
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    with token_patch, get_patch:
        response = client.get("/api/v1/documents?path=/dossier/valide")
    assert response.status_code == 200, response.text


# ---- Tests unitaires directs de _fb_path ----


def test_fb_path_rejects_parent_segments():
    """_fb_path rejette tout segment '..'."""
    for bad in ["../", "foo/../bar", "../../etc/passwd", "a/../../b"]:
        try:
            _fb_path(bad)
            assert False, f"_fb_path({bad!r}) aurait dû lever HTTPException"
        except HTTPException as exc:
            assert exc.status_code == 400


def test_fb_path_rejects_null_byte():
    """_fb_path rejette les octets nuls."""
    try:
        _fb_path("/etc/passwd\x00")
        assert False, "_fb_path avec octet nul aurait dû lever HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 400


def test_fb_path_accepts_valid_paths():
    """_fb_path accepte les chemins valides."""
    assert _fb_path("/dossier/fichier.txt") == "/dossier/fichier.txt"
    assert _fb_path("dossier/fichier.txt") == "/dossier/fichier.txt"
    assert _fb_path("/") == "/"


# ---- Path traversal via paramètres de formulaire (mkdir, rename) ----

def test_documents_mkdir_path_traversal_rejected():
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1.documents.router._get_fb_token",
        return_value="fb-test-token",
    )
    with token_patch:
        response = client.post("/api/v1/documents/mkdir", data={"path": "../../../tmp/evil"})
    assert response.status_code == 400, response.text


def test_documents_rename_path_traversal_rejected():
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1.documents.router._get_fb_token",
        return_value="fb-test-token",
    )
    with token_patch:
        response = client.put(
            "/api/v1/documents/rename",
            data={"old_path": "../../../etc/passwd", "new_path": "safe.txt"},
        )
    assert response.status_code == 400, response.text


# ---- PROXY FILEBROWSER UI ----

def _mock_filebrowser_ui_request(status_code=200, content=b"<html></html>"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    resp.content = content
    resp.headers = {"content-type": "text/html"}
    return resp


def test_filebrowser_ui_proxy_requires_authentication():
    app.dependency_overrides.clear()
    response = client.get("/api/v1/filebrowser-ui/files/")
    assert response.status_code == 401, response.text


def test_filebrowser_ui_proxy_denied_for_client_role():
    _override_user({"id": "u-client", "role": "client", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1._get_fb_token", return_value="fb-test-token"
    )
    request_patch = patch(
        "app.api.v1.requests.request", return_value=_mock_filebrowser_ui_request()
    )
    with token_patch, request_patch:
        response = client.get("/api/v1/filebrowser-ui/files/")
    assert response.status_code == 403, response.text


def test_filebrowser_ui_proxy_allowed_for_admin():
    _override_user({"id": "u-admin", "role": "admin", "mfa_verified": True})
    token_patch = patch(
        "app.api.v1._get_fb_token", return_value="fb-test-token"
    )
    request_patch = patch(
        "app.api.v1.requests.request", return_value=_mock_filebrowser_ui_request()
    )
    with token_patch, request_patch:
        response = client.get("/api/v1/filebrowser-ui/files/")
    assert response.status_code == 200, response.text
