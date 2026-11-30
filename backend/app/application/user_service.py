from __future__ import annotations

import hashlib
import secrets
import uuid
import pyotp
import qrcode
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

from app.core.config import settings
from app.core.security import (
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    anonymize_ip,
    get_user_payload,
    hash_opaque_token,
    hash_password,
    issue_token,
    require_token,
    validate_password,
    verify_totp,
    verify_password,
)
from app.domain.user import User
from app.infrastructure.auth_state_repository import (
    AuthStateRepository,
    InMemoryAuthStateRepository,
)
from app.repositories.user_repository import UserRepositoryPort

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _rate_identifier(value: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{value}".encode("utf-8")).hexdigest()


class UserApplicationService:
    def __init__(
        self,
        user_repository: UserRepositoryPort,
        auth_state_repository: AuthStateRepository | None = None,
    ) -> None:
        self.user_repository = user_repository
        # The in-memory repository is used by unit tests. Keep its state attached
        # to the repository so per-request service construction remains coherent.
        if auth_state_repository is None:
            auth_state_repository = getattr(user_repository, "_auth_state_repository", None)
            if auth_state_repository is None:
                auth_state_repository = InMemoryAuthStateRepository()
                setattr(user_repository, "_auth_state_repository", auth_state_repository)
        self.auth_state = auth_state_repository

    def _new_tokens(
        self,
        user: User,
        session_id: str,
        *,
        access_aal: int | None = None,
    ) -> tuple[str, str]:
        payload = user.to_payload()
        return (
            issue_token(payload, "access", session_id, aal=access_aal),
            issue_token(payload, "refresh", session_id),
        )

    def _totp_secret_for(self, user: User) -> str:
        if getattr(user, 'mfa_secret', None):
            return user.mfa_secret
        if user.role != 'admin':
            return ''
        if settings.ADMIN_TOTP_SECRET and (
            not settings.ADMIN_TOTP_USER_ID or str(user.id) == settings.ADMIN_TOTP_USER_ID
        ):
            return settings.ADMIN_TOTP_SECRET
        if settings.TEST_TOTP_SECRET and (
            not settings.TEST_TOTP_USER_ID or str(user.id) == settings.TEST_TOTP_USER_ID
        ):
            return settings.TEST_TOTP_SECRET
        return ''

    def requires_mfa(self, user: dict[str, Any]) -> bool:
        # MFA activée en base pour cet utilisateur (priorité)
        if user.get("mfa_enabled"):
            return True
        # Fallback env pour admin seedé (backward compat)
        if user.get("role") != "admin":
            return False
        user_id = str(user.get("id") or "")
        return bool(
            settings.ADMIN_TOTP_SECRET
            and (not settings.ADMIN_TOTP_USER_ID or user_id == settings.ADMIN_TOTP_USER_ID)
        ) or bool(
            settings.TEST_TOTP_SECRET
            and (not settings.TEST_TOTP_USER_ID or user_id == settings.TEST_TOTP_USER_ID)
        )

    def _consume_rate_limit(self, event_type: str, identifiers: list[str], max_events: int) -> bool:
        now = _now()
        since = now - timedelta(seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS)
        allowed = True
        for value in sorted(set(value for value in identifiers if value)):
            if not self.auth_state.consume_rate_limit_event(
                event_type,
                _rate_identifier(value),
                since,
                now,
                max_events,
            ):
                allowed = False
        return allowed

    def authenticate(
        self,
        email: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> dict[str, Any]:
        normalized_email = email.strip().lower()
        identifiers = [f"email:{normalized_email}", f"ip:{ip_address or ''}"]

        # Vérifier si le compte est verrouillé avant d'essayer de se connecter
        if self.auth_state.is_account_locked(normalized_email, ip_address or ""):
            raise AuthenticationError("Compte verrouillé suite à trop d'échecs de connexion. Réessayez dans 30 minutes.")

        if not self._consume_rate_limit("login_attempt", identifiers, settings.AUTH_LOGIN_RATE_LIMIT):
            raise RateLimitError("Trop de tentatives. Réessayez plus tard.")

        user = self.user_repository.get_by_email(normalized_email)
        if (
            len(password.encode("utf-8")) > 72
            or not user
            or not user.is_active
            or not verify_password(password, user.password_hash)
        ):
            # Enregistrer l'échec de connexion
            self.auth_state.increment_login_failure(normalized_email, ip_address or "")
            raise AuthenticationError("Identifiants invalides")

        # Connexion réussie : réinitialiser les échecs de connexion
        self.auth_state.clear_login_failures(normalized_email, ip_address or "")

        for value in identifiers:
            if value:
                self.auth_state.clear_rate_limit_events("login_attempt", _rate_identifier(value))

        now = _now()
        session_id = str(uuid.uuid4())
        access_token, refresh_token = self._new_tokens(user, session_id)
        refresh_expiry = now + timedelta(seconds=settings.REFRESH_TOKEN_TTL_SECONDS)
        self.auth_state.create_session(
            session_id,
            user.id,
            hash_opaque_token(refresh_token),
            refresh_expiry,
            anonymize_ip(ip_address),
            user_agent,
        )
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": get_user_payload(user.to_payload()),
        }

    def refresh(self, refresh_token: str) -> dict[str, Any]:
        payload = require_token(refresh_token)
        if payload.get("type") != "refresh" or not payload.get("sid"):
            raise AuthorizationError("Refresh token invalide")
        user = self.user_repository.get_by_id(payload.get("sub"))
        if not user or not user.is_active:
            raise AuthorizationError("Refresh token invalide")

        now = _now()
        session_id = payload["sid"]
        session_mfa_verified = self.auth_state.session_mfa_verified(session_id, user.id, now)
        access_token, next_refresh_token = self._new_tokens(
            user,
            session_id,
            access_aal=2 if session_mfa_verified else None,
        )
        rotated = self.auth_state.rotate_session(
            session_id,
            hash_opaque_token(refresh_token),
            hash_opaque_token(next_refresh_token),
            now + timedelta(seconds=settings.REFRESH_TOKEN_TTL_SECONDS),
            now,
        )
        if not rotated:
            raise AuthorizationError("Refresh token invalide ou déjà utilisé")
        return {
            "access_token": access_token,
            "refresh_token": next_refresh_token,
            "user": get_user_payload(user.to_payload()),
        }

    def get_current_user(self, authorization: str | None) -> dict[str, Any]:
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthenticationError("Authorization header manquant")
        payload = require_token(authorization.split(" ", 1)[1])
        if payload.get("type") != "access" or not payload.get("sid"):
            raise AuthenticationError("Access token invalide")
        user_id = payload.get("sub")
        user = self.user_repository.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Token invalide")
        if not self.auth_state.session_is_active(payload["sid"], user.id, _now()):
            raise AuthenticationError("Session révoquée ou expirée")
        current = get_user_payload(user.to_payload())
        # L'indicateur step-up provient du claim JWT (élevé via /auth/step-up).
        current["step_up"] = bool(payload.get("step_up", False))
        aal2 = bool(
            payload.get("aal") == 2
            and self._totp_secret_for(user)
            and self.auth_state.session_mfa_verified(payload["sid"], user.id, _now())
        )
        current["aal"] = "AAL2" if aal2 else "AAL1"
        if aal2:
            current["mfa_verified"] = True
        # L'indicateur mfa_required vient d'abord du domaine utilisateur (colonne DB),
        # puis de la configuration globale (variable d'environnement) comme fallback.
        current["mfa_required"] = bool(
            user.mfa_required or self.requires_mfa(current)
        )
        return current

    def verify_mfa(
        self,
        authorization: str | None,
        code: str,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthorizationError("Authorization header manquant")
        payload = require_token(authorization.split(" ", 1)[1])
        if payload.get("type") != "access" or not payload.get("sid"):
            raise AuthenticationError("Access token invalide")
        user = self.user_repository.get_by_id(payload.get("sub"))
        if not user or not user.is_active or user.role != "admin":
            raise AuthorizationError("Vérification MFA refusée")
        if not self.auth_state.session_is_active(payload["sid"], user.id, _now()):
            raise AuthenticationError("Session révoquée ou expirée")

        identifiers = [f"mfa-user:{user.id}", f"mfa-ip:{ip_address or ''}"]
        if not self._consume_rate_limit("mfa_attempt", identifiers, settings.AUTH_LOGIN_RATE_LIMIT):
            raise RateLimitError("Trop de tentatives. Réessayez plus tard.")
        secret = self._totp_secret_for(user)
        if not secret or not verify_totp(secret, code):
            raise AuthenticationError("Code MFA invalide")
        if not self.auth_state.mark_mfa_verified(payload["sid"], user.id, _now()):
            raise AuthorizationError("Session MFA invalide ou expirée")
        for value in identifiers:
            if value:
                self.auth_state.clear_rate_limit_events("mfa_attempt", _rate_identifier(value))

        user_payload = get_user_payload(user.to_payload())
        user_payload.update({"aal": "AAL2", "mfa_verified": True})
        return {
            "access_token": issue_token(user_payload, "access", payload["sid"], aal=2),
            "user": user_payload,
        }

    def logout(self, authorization: str | None, refresh_cookie: str | None = None) -> None:
        now = _now()
        if authorization and authorization.startswith("Bearer "):
            try:
                payload = require_token(authorization.split(" ", 1)[1])
                if payload.get("type") == "access" and payload.get("sid"):
                    self.auth_state.revoke_session(payload["sid"], "logout", now)
                    return
            except AuthorizationError:
                pass
        if refresh_cookie:
            self.auth_state.revoke_refresh_hash(hash_opaque_token(refresh_cookie), "logout", now)

    def request_password_reset(self, email: str, ip_address: str | None, mailer: Any) -> tuple[str, str] | None:
        normalized_email = email.strip().lower()
        identifiers = [f"reset-email:{normalized_email}", f"ip:{ip_address or ''}"]
        if not self._consume_rate_limit("password_reset_request", identifiers, settings.AUTH_RESET_RATE_LIMIT):
            raise RateLimitError("Trop de tentatives. Réessayez plus tard.")

        user = self.user_repository.get_by_email(normalized_email)
        if not user or not user.is_active or not mailer.is_configured():
            return None
        app_url = urlsplit(settings.PUBLIC_APP_URL)
        local_reset_origin = app_url.hostname in {"localhost", "127.0.0.1", "::1"}
        if app_url.scheme != "https" and not local_reset_origin:
            return None

        raw_token = secrets.token_urlsafe(32)
        now = _now()
        self.auth_state.create_reset_token(
            str(uuid.uuid4()),
            user.id,
            hash_opaque_token(raw_token),
            now + timedelta(seconds=settings.PASSWORD_RESET_TTL_SECONDS),
            now,
        )
        link = f"{settings.PUBLIC_APP_URL}/reset-password#token={raw_token}"
        return normalized_email, link

    def complete_password_reset(self, token: str, new_password: str, ip_address: str | None = None) -> None:
        validate_password(new_password)
        token_identifier = hash_opaque_token(token)
        identifiers = [f"reset-ip:{ip_address or ''}", f"reset-token:{token_identifier}"]
        if not self._consume_rate_limit("password_reset_submit", identifiers, settings.AUTH_RESET_RATE_LIMIT):
            raise RateLimitError("Trop de tentatives. Réessayez plus tard.")
        user_id = self.auth_state.consume_reset_token(token_identifier, _now())
        if not user_id:
            raise AuthenticationError("Lien de réinitialisation invalide ou expiré")
        user = self.user_repository.update(user_id, {"password_hash": hash_password(new_password)})
        if not user:
            raise AuthenticationError("Lien de réinitialisation invalide ou expiré")
        self.auth_state.revoke_user_sessions(user_id, "password_reset", _now())

    def create_user(self, payload: dict[str, Any]) -> dict[str, Any]:
        validate_password(payload["password"])
        email = payload["email"].strip().lower()
        if self.user_repository.get_by_email(email):
            raise AuthenticationError("Utilisateur déjà existant")
        payload = {**payload, "email": email}
        user = self.user_repository.create(payload)
        return get_user_payload(user.to_payload())

    def list_users(self) -> list[dict[str, Any]]:
        return [
            user.to_payload()
            for user in self.user_repository.get_all()
            if user.is_active
        ]

    def update_user(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        user = self.user_repository.update(user_id, payload)
        if not user:
            raise AuthorizationError("Utilisateur introuvable")
        return user.to_payload()

    def delete_user(self, user_id: str) -> None:
        if not self.user_repository.delete(user_id):
            raise AuthorizationError("Utilisateur introuvable")

    def deactivate_user(self, user_id: str, reason: str) -> None:
        if not self.user_repository.deactivate(user_id):
            raise AuthorizationError("Utilisateur introuvable")
        self.auth_state.revoke_user_sessions(user_id, "deactivated", _now())

    def change_password(self, user_id: str, current_password: str, new_password: str) -> None:
        if not self._consume_rate_limit(
            "password_change",
            [f"user:{user_id}"],
            settings.AUTH_RESET_RATE_LIMIT,
        ):
            raise RateLimitError("Trop de tentatives. Réessayez plus tard.")
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise AuthorizationError("Utilisateur introuvable")
        if not current_password:
            raise AuthenticationError("Le mot de passe actuel est requis")
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Le mot de passe actuel est incorrect")
        validate_password(new_password)
        if current_password == new_password:
            raise AuthenticationError("Le nouveau mot de passe doit être différent de l'actuel")
        self.user_repository.update(user_id, {"password_hash": hash_password(new_password)})
        self.auth_state.clear_rate_limit_events(
            "password_change",
            _rate_identifier(f"user:{user_id}"),
        )
        self.auth_state.revoke_user_sessions(user_id, "password_changed", _now())

    def step_up(
        self,
        authorization: str | None,
        password: str,
    ) -> dict[str, Any]:
        """Réauthentifie l'utilisateur (step-up) et émet un token avec claim step_up=True.

        Vérifie le mot de passe de l'utilisateur connecté puis retourne un
        nouvel access token marqué step_up, autorisant les opérations sensibles
        (ex: sauvegarde des paramètres) pour la durée de vie du token.
        """
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthorizationError("Authorization header manquant")

        # Valider la session courante (même logique que get_current_user).
        user = self.get_current_user(authorization)
        user_model = self.user_repository.get_by_id(user["id"])
        if not user_model or not user_model.is_active:
            raise AuthorizationError("Utilisateur introuvable ou inactif")

        # Vérifier le mot de passe.
        if not verify_password(password, user_model.password_hash):
            raise AuthenticationError("Mot de passe incorrect.")

        # Récupérer le session_id du token existant pour le conserver.
        payload = require_token(authorization.split(" ", 1)[1])
        session_id = payload.get("sid")
        if not session_id:
            raise AuthorizationError("Token invalide")

        # Émettre un nouvel access token marqué step_up=True.
        user_payload = get_user_payload(user_model.to_payload())
        user_payload["step_up"] = True
        access_token = issue_token(user_payload, "access", session_id, step_up=True)

        return {
            "access_token": access_token,
            "user": user_payload,
        }

    def setup_mfa(self, user: User) -> dict[str, Any]:
        """Génère un secret TOTP, le stocke, et retourne les détails de setup."""
        import base64
        from io import BytesIO

        secret = pyotp.random_base32()
        otpauth_uri = pyotp.TOTP(secret).provisioning_uri(
            name=user.email, issuer_name="EGS Gnamba Services"
        )

        qr = qrcode.QRCode(version=1, box_size=10, border=2)
        qr.add_data(otpauth_uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        qr_code_png_base64 = base64.b64encode(buffered.getvalue()).decode("ascii")

        user.mfa_secret = secret
        user.mfa_enabled = False
        user.mfa_confirmed_at = None
        self.user_repository.update(
            user.id,
            {"mfa_secret": secret, "mfa_enabled": False, "mfa_confirmed_at": None},
        )

        return {
            "secret": secret,
            "otpauth_uri": otpauth_uri,
            "qr_code_png_base64": qr_code_png_base64,
        }

    def confirm_mfa(self, user: User, code: str) -> None:
        """Vérifie un code TOTP et active la MFA si valide."""
        if not user.mfa_secret:
            raise AuthenticationError("Secret MFA non configuré pour cet utilisateur.")

        if not pyotp.TOTP(user.mfa_secret).verify(code, valid_window=1):
            raise AuthenticationError("Code MFA invalide.")

        now = _now()
        user.mfa_enabled = True
        user.mfa_confirmed_at = now
        self.user_repository.update(
            user.id, {"mfa_enabled": True, "mfa_confirmed_at": now}
        )

    def disable_mfa(self, user: User, password: str) -> None:
        """Désactive la MFA après vérification du mot de passe."""
        if not verify_password(password, user.password_hash):
            raise AuthenticationError("Mot de passe incorrect.")

        user.mfa_secret = None
        user.mfa_enabled = False
        user.mfa_confirmed_at = None
        self.user_repository.update(
            user.id,
            {"mfa_secret": None, "mfa_enabled": False, "mfa_confirmed_at": None},
        )

