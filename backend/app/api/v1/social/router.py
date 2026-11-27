"""
Endpoints de publication sur les réseaux sociaux.

Toutes les routes sont protégées par require_permission("social", ...).
Les tokens tiers restent côté serveur (jamais exposés au frontend).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import require_permission
from app.services.social_publish import SocialPublishService

router = APIRouter(prefix="/api/v1/social", tags=["social"])


class PublishRequest(BaseModel):
    topic: str
    platforms: list[str]
    context: str | None = None
    schedule_at: str | None = None


class PublishResult(BaseModel):
    success: bool
    results: dict[str, Any]


def _get_service() -> SocialPublishService:
    return SocialPublishService()


@router.post("/publish", response_model=PublishResult)
def publish_social(
    request: PublishRequest,
    _user: dict[str, Any] = Depends(require_permission("social", "publish")),
    service: SocialPublishService = Depends(_get_service),
) -> PublishResult:
    """Publie du contenu sur les plateformes demandées.

    Le frontend ne voit jamais les tokens tiers ; ils restent stockés
    dans les variables d'environnement côté serveur.
    """
    results: dict[str, Any] = {}
    for platform in request.platforms:
        results[platform] = service.publish(platform, request.topic)
    return PublishResult(
        success=all(r.get("success") for r in results.values()),
        results=results,
    )
