import os
import unittest
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.repositories.user_repository import InMemoryUserRepository
from app.services.auth_service import AuthService
from app.api import deps


class LocalAuthApiTests(unittest.TestCase):
    """Tests for local auth API using in-memory repository."""

    def setUp(self) -> None:
        # Désactiver Turnstile pour ces tests (pas de vérification anti-bot en local)
        self.turnstile_patch = patch.object(settings, "CLOUDFLARE_TURNSTILE_SECRET_KEY", "")
        self.turnstile_patch.start()

        # Override dependencies to use in-memory repository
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

    def test_health(self) -> None:
        response = self.client.get('/health')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['service'], 'egs-local-api')

    def test_login_and_me(self) -> None:
        response = self.client.post('/api/v1/auth/login', json={
            'email': 'admin@egs.local',
            'password': os.environ["INITIAL_ADMIN_PASSWORD"]
        })
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn('access_token', payload)
        self.assertEqual(payload['user']['email'], 'admin@egs.local')

        me_response = self.client.get('/api/v1/auth/me', headers={
            'Authorization': f"Bearer {payload['access_token']}"
        })
        self.assertEqual(me_response.status_code, 200)
        self.assertEqual(me_response.json()['user']['email'], 'admin@egs.local')

    def test_create_user(self) -> None:
        login = self.client.post('/api/v1/auth/login', json={
            'email': 'admin@egs.local',
            'password': os.environ["INITIAL_ADMIN_PASSWORD"],
        })
        token = login.json()['access_token']
        response = self.client.post('/api/v1/users', json={
            'email': 'user@egs.local',
            'password': 'Test123!',
            'full_name': 'Test User',
            'access_level': 'employe',
        }, headers={
            'Authorization': f'Bearer {token}',
        })
        self.assertEqual(response.status_code, 403)

    def test_create_user_requires_authenticated_admin(self) -> None:
        response = self.client.post('/api/v1/users', json={
            'email': 'attacker@egs.local',
            'password': 'Test123!',
            'full_name': 'Attacker',
            'role': 'admin',
            'access_level': 'admin',
        })
        self.assertEqual(response.status_code, 401)

    def test_admin_can_change_password_with_current_password(self) -> None:
        os.environ['INITIAL_ADMIN_PASSWORD'] = os.environ["INITIAL_ADMIN_PASSWORD"]
        self.memory_repo = InMemoryUserRepository()
        app.dependency_overrides[deps.get_user_repository] = lambda: self.memory_repo
        app.dependency_overrides[deps.get_auth_service] = lambda: AuthService(self.memory_repo)

        login = self.client.post('/api/v1/auth/login', json={
            'email': 'admin@egs.local',
            'password': os.environ["INITIAL_ADMIN_PASSWORD"]
        })
        self.assertEqual(login.status_code, 200)
        token = login.json()['access_token']

        response = self.client.post('/api/v1/auth/change-password', headers={
            'Authorization': f'Bearer {token}'
        }, json={
            'current_password': os.environ["INITIAL_ADMIN_PASSWORD"],
            'new_password': 'NewAdminPass2026!'
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')

        next_login = self.client.post('/api/v1/auth/login', json={
            'email': 'admin@egs.local',
            'password': 'NewAdminPass2026!'
        })
        self.assertEqual(next_login.status_code, 200)


if __name__ == '__main__':
    unittest.main()
