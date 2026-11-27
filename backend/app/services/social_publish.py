"""
Service de publication sur les réseaux sociaux.

Les tokens tiers (Meta, LinkedIn, X, Telegram) restent côté serveur,
jamais exposés au frontend. Le frontend appelle POST /api/v1/social/publish
protégé par require_permission("social", "publish").
"""

from __future__ import annotations

import os
from typing import Any

import requests


class SocialPublishService:
    """Publie sur les réseaux sociaux avec des tokens stockés côté serveur."""

    def __init__(self) -> None:
        self.meta_token = os.getenv("META_ACCESS_TOKEN", "")
        self.meta_page_id = os.getenv("META_FACEBOOK_PAGE_ID", "")
        self.meta_instagram_id = os.getenv("META_INSTAGRAM_ACCOUNT_ID", "")
        self.linkedin_token = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
        self.linkedin_org_id = os.getenv("LINKEDIN_ORGANIZATION_ID", "")
        self.linkedin_person_urn = os.getenv("LINKEDIN_PERSON_URN", "")
        self.x_token = os.getenv("X_ACCESS_TOKEN", "")
        self.x_api_key = os.getenv("X_API_KEY", "")
        self.x_access_secret = os.getenv("X_ACCESS_SECRET", "")
        self.telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.telegram_channel = os.getenv("TELEGRAM_CHANNEL", "")

    def publish(self, platform: str, content: str) -> dict[str, Any]:
        """Publie du contenu sur une plateforme donnée."""
        handlers = {
            "facebook": self._publish_facebook,
            "instagram": self._publish_instagram,
            "linkedin": self._publish_linkedin,
            "x": self._publish_x,
            "telegram": self._publish_telegram,
        }
        handler = handlers.get(platform)
        if not handler:
            return {"success": False, "error": f"Plateforme inconnue: {platform}"}
        return handler(content)

    # ---- Facebook ----

    def _publish_facebook(self, content: str) -> dict[str, Any]:
        if not self.meta_token or not self.meta_page_id:
            return {"success": False, "error": "Facebook non configuré"}
        url = f"https://graph.facebook.com/v18.0/{self.meta_page_id}/feed"
        try:
            resp = requests.post(
                url,
                headers={"Authorization": f"Bearer {self.meta_token}"},
                data={"message": content},
                timeout=30,
            )
            if not resp.ok:
                return {"success": False, "error": resp.text}
            return {"success": True, "postId": resp.json().get("id")}
        except requests.RequestException as exc:
            return {"success": False, "error": str(exc)}

    # ---- Instagram ----

    def _publish_instagram(self, content: str) -> dict[str, Any]:
        if not self.meta_token or not self.meta_instagram_id:
            return {"success": False, "error": "Instagram non configuré"}
        try:
            # Étape 1 : créer le conteneur média
            container_resp = requests.post(
                f"https://graph.facebook.com/v18.0/{self.meta_instagram_id}/media",
                headers={"Authorization": f"Bearer {self.meta_token}"},
                data={"caption": content},
                timeout=30,
            )
            if not container_resp.ok:
                return {"success": False, "error": container_resp.text}
            container_id = container_resp.json().get("id")

            # Étape 2 : publier le média
            publish_resp = requests.post(
                f"https://graph.facebook.com/v18.0/{self.meta_instagram_id}/media_publish",
                headers={"Authorization": f"Bearer {self.meta_token}"},
                data={"creation_id": container_id},
                timeout=30,
            )
            if not publish_resp.ok:
                return {"success": False, "error": publish_resp.text}
            return {"success": True, "postId": publish_resp.json().get("id")}
        except requests.RequestException as exc:
            return {"success": False, "error": str(exc)}

    # ---- LinkedIn ----

    def _publish_linkedin(self, content: str) -> dict[str, Any]:
        if not self.linkedin_token:
            return {"success": False, "error": "LinkedIn non configuré"}
        urn = (
            f"urn:li:organization:{self.linkedin_org_id}"
            if self.linkedin_org_id
            else f"urn:li:person:{self.linkedin_person_urn}"
        )
        try:
            resp = requests.post(
                "https://api.linkedin.com/v2/ugcPosts",
                headers={
                    "Authorization": f"Bearer {self.linkedin_token}",
                    "Content-Type": "application/json",
                    "X-Restli-Protocol-Version": "2.0.0",
                },
                json={
                    "author": urn,
                    "lifecycleState": "PUBLISHED",
                    "specificContent": {
                        "com.linkedin.ugc.ShareContent": {
                            "shareCommentary": {"text": content},
                            "shareMediaCategory": "NONE",
                        }
                    },
                    "visibility": {
                        "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
                    },
                },
                timeout=30,
            )
            if not resp.ok:
                return {"success": False, "error": resp.text}
            return {"success": True, "postId": resp.json().get("id")}
        except requests.RequestException as exc:
            return {"success": False, "error": str(exc)}

    # ---- X (Twitter) ----

    def _publish_x(self, content: str) -> dict[str, Any]:
        if not self.x_token:
            return {"success": False, "error": "X non configuré"}
        try:
            resp = requests.post(
                "https://api.twitter.com/2/tweets",
                headers={
                    "Authorization": f"Bearer {self.x_token}",
                    "Content-Type": "application/json",
                },
                json={"text": content[:280]},
                timeout=30,
            )
            if not resp.ok:
                return {"success": False, "error": resp.text}
            return {"success": True, "postId": resp.json().get("data", {}).get("id")}
        except requests.RequestException as exc:
            return {"success": False, "error": str(exc)}

    # ---- Telegram ----

    def _publish_telegram(self, content: str) -> dict[str, Any]:
        if not self.telegram_token or not self.telegram_channel:
            return {"success": False, "error": "Telegram non configuré"}
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{self.telegram_token}/sendMessage",
                headers={"Content-Type": "application/json"},
                json={
                    "chat_id": self.telegram_channel,
                    "text": content,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": False,
                },
                timeout=30,
            )
            if not resp.ok:
                return {"success": False, "error": resp.text}
            return {"success": True, "messageId": str(resp.json().get("result", {}).get("message_id"))}
        except requests.RequestException as exc:
            return {"success": False, "error": str(exc)}
