from __future__ import annotations

import os

import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.repositories.user_repository import InMemoryUserRepository
from app.services.auth_service import AuthService
from app.api import deps


class UnifiedV1ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        # Désactiver Turnstile pour ces tests (pas de vérification anti-bot en local)
        self.turnstile_patch = patch.object(settings, "CLOUDFLARE_TURNSTILE_SECRET_KEY", "")
        self.turnstile_patch.start()

        self.memory_repo = InMemoryUserRepository()

        def override_get_user_repository():
            return self.memory_repo

        def override_get_auth_service():
            return AuthService(self.memory_repo)

        app.dependency_overrides[deps.get_user_repository] = override_get_user_repository
        app.dependency_overrides[deps.get_auth_service] = override_get_auth_service
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.turnstile_patch.stop()
        app.dependency_overrides.clear()

    def test_v1_auth_login_and_me(self) -> None:
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@egs.local", "password": os.environ["INITIAL_ADMIN_PASSWORD"]},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["access_token"]
        assert payload["user"]["email"] == "admin@egs.local"

        me_response = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {payload['access_token']}"},
        )
        assert me_response.status_code == 200
        assert me_response.json()["user"]["email"] == "admin@egs.local"

    def test_v1_users_listing_requires_verified_admin(self) -> None:
        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@egs.local", "password": os.environ["INITIAL_ADMIN_PASSWORD"]},
        )
        token = login.json()["access_token"]

        response = self.client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        # MFA is only enforced when configured (mfa_required). In the test
        # environment no TOTP secret is set, so an authenticated admin can
        # list users without MFA verification.
        assert response.status_code == 200, response.text

    def test_legacy_user_without_entity_still_maps_identity_fields(self) -> None:
        from app.infrastructure.sqlalchemy_user_repository import _to_domain
        from app.models.user import User as SqlAlchemyUser

        legacy_user = SqlAlchemyUser(
            id="legacy-user-1",
            email="legacy@egs.local",
            full_name="Legacy User",
            password_hash="hash",
            role="employe",
            access_level="employe",
            entity_id=None,
        )

        domain_user = _to_domain(legacy_user)

        assert domain_user.email == "legacy@egs.local"
        assert domain_user.full_name == "Legacy User"
        assert domain_user.entity_id == "legacy-user-1"

    def test_public_lead_capture_endpoint_is_mounted(self) -> None:
        response = self.client.post(
            "/api/v1/site/lead-capture",
            json={
                "phone": "+2250102030405",
                "first_name": "Awa",
                "source": "web_form",
                "source_page": "/contact",
                "source_form": "contact",
                "consent_text": "J'accepte d'être contactée",
            },
        )

        assert response.status_code == 200
        payload = response.json()
        assert payload["success"] is True
        assert payload["data"]["phone"] == "+2250102030405"

    def test_legacy_lead_capture_remains_admin_only(self) -> None:
        response = self.client.post(
            "/api/v1/leads/capture",
            json={"phone": "+2250700000000"},
        )
        assert response.status_code == 401

    def test_public_lead_capture_requires_consent(self) -> None:
        response = self.client.post(
            "/api/v1/site/lead-capture",
            json={"phone": "+2250700000001", "consent_text": " "},
        )
        assert response.status_code == 422
