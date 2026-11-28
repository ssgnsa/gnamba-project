"""
Proxy EGS pour les opérations fichiers via FileBrowser.

Toutes les opérations sont gardées par require_permission("documents", ...).
Le backend s'authentifie auprès de FileBrowser avec ses propres credentials
(stockés en variables d'environnement, jamais exposés au frontend).
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any
from urllib.parse import quote

import requests
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.api.deps import require_permission

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
logger = logging.getLogger(__name__)

FILEBROWSER_API_URL = os.getenv("FILEBROWSER_API_URL", "http://filebrowser:80/api").rstrip("/")
FILEBROWSER_ADMIN_USER = os.getenv("FILEBROWSER_ADMIN_USER", "admin")
FILEBROWSER_ADMIN_PASSWORD = os.getenv("FILEBROWSER_ADMIN_PASSWORD", "")

_fb_token_cache: dict[str, Any] = {"token": None, "expires": 0.0}


def _get_fb_token() -> str | None:
    """Authentifie le backend auprès de FileBrowser avec les credentials serveur."""
    now = time.time()
    if _fb_token_cache["token"] and _fb_token_cache["expires"] > now:
        return _fb_token_cache["token"]

    if not FILEBROWSER_ADMIN_PASSWORD:
        logger.error("FILEBROWSER_ADMIN_PASSWORD non configuré")
        return None

    try:
        resp = requests.post(
            f"{FILEBROWSER_API_URL}/login",
            json={"username": FILEBROWSER_ADMIN_USER, "password": FILEBROWSER_ADMIN_PASSWORD},
            timeout=10,
        )
        if resp.ok:
            token = resp.text.strip()
            _fb_token_cache["token"] = token
            _fb_token_cache["expires"] = now + 3600
            return token
        logger.warning("Échec authentification FileBrowser: %s", resp.status_code)
    except Exception:
        logger.exception("Impossible de contacter FileBrowser pour l'authentification")

    return None


def _fb_headers(token: str) -> dict[str, str]:
    return {"X-Auth": token}


def _fb_path(path: str) -> str:
    """Normalise un chemin pour l'API FileBrowser (commence par /, sans traversée).

    Rejette les octets nuls, les caractères de contrôle (``\r``, ``\n``)
    et les segments ``..`` qui permettraient de sortir de la racine du GED
    (CWE-22 : path traversal, injection d'en-tête HTTP).
    """
    if any(c in path for c in ("\x00", "\r", "\n")):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    if any(seg == ".." for seg in path.split("/")):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    return path if path.startswith("/") else f"/{path}"


@router.get("")
def list_documents(
    path: str = "/",
    _user: dict[str, Any] = Depends(require_permission("documents", "read")),
) -> list[dict[str, Any]]:
    """Liste les fichiers d'un répertoire via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        resp = requests.get(
            f"{FILEBROWSER_API_URL}/resources{_fb_path(path)}",
            headers=_fb_headers(token),
            timeout=10,
        )
        if not resp.ok:
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")
        return resp.json().get("items", [])
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors du listage des documents")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")


@router.get("/download/{path:path}")
def download_document(
    path: str,
    _user: dict[str, Any] = Depends(require_permission("documents", "read")),
):
    """Télécharge un fichier via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        resp = requests.get(
            f"{FILEBROWSER_API_URL}/raw{_fb_path(path)}",
            headers=_fb_headers(token),
            timeout=30,
            stream=True,
        )
        if not resp.ok:
            resp.close()
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")

        safe_name = quote(path.split("/")[-1], safe="")
        return StreamingResponse(
            resp.iter_content(chunk_size=8192),
            media_type=resp.headers.get("content-type", "application/octet-stream"),
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{safe_name}"},
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors du téléchargement")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")


@router.post("/upload")
def upload_document(
    path: str = Form("/"),
    file: UploadFile = File(...),
    _user: dict[str, Any] = Depends(require_permission("documents", "create")),
):
    """Upload un fichier via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        files = {"file": (file.filename, file.file, file.content_type or "application/octet-stream")}
        resp = requests.post(
            f"{FILEBROWSER_API_URL}/raw{_fb_path(path)}/{file.filename}",
            files=files,
            headers=_fb_headers(token),
            timeout=30,
        )
        if not resp.ok:
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")
        return {"status": "ok"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors de l'upload")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")


@router.delete("/{path:path}")
def delete_document(
    path: str,
    _user: dict[str, Any] = Depends(require_permission("documents", "delete")),
):
    """Supprime un fichier via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        resp = requests.delete(
            f"{FILEBROWSER_API_URL}/raw{_fb_path(path)}",
            headers=_fb_headers(token),
            timeout=10,
        )
        if not resp.ok:
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")
        return {"status": "deleted"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors de la suppression")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")


@router.post("/mkdir")
def create_directory(
    path: str = Form(...),
    _user: dict[str, Any] = Depends(require_permission("documents", "create")),
):
    """Crée un répertoire via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        resp = requests.post(
            f"{FILEBROWSER_API_URL}/raw{_fb_path(path)}",
            headers=_fb_headers(token),
            timeout=10,
        )
        if not resp.ok:
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")
        return {"status": "created"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors de la création de répertoire")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")


@router.put("/rename")
def rename_document(
    old_path: str = Form(...),
    new_path: str = Form(...),
    _user: dict[str, Any] = Depends(require_permission("documents", "update")),
):
    """Renomme un fichier/répertoire via FileBrowser (protégé par EGS)."""
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    try:
        resp = requests.put(
            f"{FILEBROWSER_API_URL}/raw{_fb_path(old_path)}",
            headers={**_fb_headers(token), "Content-Type": "application/json"},
            json={"name": new_path},
            timeout=10,
        )
        if not resp.ok:
            raise HTTPException(status_code=resp.status_code, detail="Erreur FileBrowser")
        return {"status": "renamed"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors du renommage")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")
