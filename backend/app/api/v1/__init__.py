import logging
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.api.deps import require_permission
from app.api.v1.auth.router import router as v1_auth_router
from app.api.v1.clients.router import router as clients_router
from app.api.v1.dashboard.router import router as dashboard_router
from app.api.v1.documents.router import (
    FILEBROWSER_API_URL,
    _fb_headers,
    _get_fb_token,
    router as v1_documents_router,
)
from app.api.v1.entities.router import router as entities_router
from app.api.v1.employees.router import router as employees_router
from app.api.v1.finance.router import router as finance_router
from app.api.v1.foncier.router import public_router as foncier_public_router
from app.api.v1.foncier.router import router as foncier_router
from app.api.v1.immobilier import immobilier_router
from app.api.v1.leads.router import router as leads_router
from app.api.v1.media.router import router as v1_media_router
from app.api.v1.messages_direction.router import router as messages_direction_router
from app.api.v1.notifications.router import router as notifications_router
from app.api.v1.page_layouts.router import router as v1_page_layouts_router
from app.api.v1.products.router import router as products_router
from app.api.v1.projects.router import router as projects_router
from app.api.v1.rpc.router import router as rpc_router
from app.api.v1.settings.router import router as v1_settings_router
from app.api.v1.site.router import router as v1_site_router
from app.api.v1.site_content.router import router as v1_site_content_router
from app.api.v1.social.router import router as social_router
from app.api.v1.suppliers.router import router as suppliers_router
from app.api.v1.tables.router import router as tables_router
from app.api.v1.tasks.router import router as tasks_router
from app.api.v1.tenants.router import router as tenants_router
from app.api.v1.users.router import router as users_router

logger = logging.getLogger(__name__)

router = APIRouter()
router.include_router(v1_settings_router)
router.include_router(v1_site_content_router)
router.include_router(v1_page_layouts_router)
router.include_router(v1_site_router)
router.include_router(v1_media_router)
router.include_router(v1_auth_router)
router.include_router(users_router)
router.include_router(projects_router)
router.include_router(employees_router)
router.include_router(suppliers_router)
router.include_router(products_router)
router.include_router(finance_router)
router.include_router(immobilier_router)
router.include_router(foncier_public_router)
router.include_router(foncier_router)
router.include_router(leads_router)
router.include_router(messages_direction_router)
router.include_router(rpc_router)
router.include_router(tables_router)
router.include_router(dashboard_router)
router.include_router(clients_router)
router.include_router(tasks_router)
router.include_router(tenants_router)
router.include_router(entities_router)
router.include_router(notifications_router)
router.include_router(v1_documents_router)
router.include_router(social_router)


# --- Proxy FileBrowser UI (protégé par require_permission) ---

# Racine de FileBrowser (dérivée de FILEBROWSER_API_URL qui se termine par /api)
_FB_UI_ROOT = (
    FILEBROWSER_API_URL[:-4]
    if FILEBROWSER_API_URL.endswith("/api")
    else FILEBROWSER_API_URL
)

# FileBrowser est démarré avec --baseurl /api/v1/filebrowser-ui/ (voir docker-compose).
# Toutes les requêtes UI sont Forwarded vers FileBrowser avec ce préfixe.
_FB_UI_PREFIX = "/api/v1/filebrowser-ui"


@router.api_route(
    "/api/v1/filebrowser-ui/{path:path}",
    methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def proxy_filebrowser_ui(
    path: str,
    request: Request,
    _user: dict[str, Any] = Depends(require_permission("documents", "read")),
):
    """Proxy vers l'interface utilisateur FileBrowser (protégé par EGS).

    Toutes les requêtes vers l'UI FileBrowser passent par ce proxy
    et sont gardées par require_permission("documents", "read").
    Cela empêche l'accès direct à FileBrowser depuis le navigateur.
    """
    token = _get_fb_token()
    if not token:
        raise HTTPException(status_code=502, detail="FileBrowser indisponible")

    target_url = f"{_FB_UI_ROOT.rstrip('/')}{_FB_UI_PREFIX}/{path}"

    # Transférer les en-têtes (sauf host et content-length)
    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("content-length", None)
    headers["X-Auth"] = token

    try:
        body = await request.body() if request.method in ("POST", "PUT", "PATCH") else None

        def _fb_request():
            return requests.request(
                method=request.method,
                url=target_url,
                headers=headers,
                params=request.query_params,
                data=body,
                timeout=30,
                stream=True,
            )

        resp = await run_in_threadpool(_fb_request)

        response_headers = dict(resp.headers)
        response_headers.pop("content-length", None)

        return StreamingResponse(
            resp.iter_content(chunk_size=8192),
            status_code=resp.status_code,
            headers=response_headers,
            media_type=resp.headers.get("content-type"),
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erreur lors du proxy FileBrowser UI")
        raise HTTPException(status_code=502, detail="Erreur FileBrowser")
