import base64
import binascii
import hashlib
import hmac
import ipaddress
import logging
import secrets
import struct
import time
from typing import Any

import jwt
from fastapi import HTTPException, Request
from passlib.hash import bcrypt

from app.core.config import settings

# Initialisation du logger
logger = logging.getLogger(__name__)


class AuthenticationError(Exception):
    """Raised when authentication fails."""


class AuthorizationError(Exception):
    """Raised when a token is invalid or missing."""


class RateLimitError(Exception):
    """Raised when an authentication rate limit has been reached."""


def hash_password(password: str) -> str:
    return bcrypt.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.verify(password, password_hash)
    except Exception:
        return False


def issue_token(
    user: dict[str, Any],
    token_type: str,
    session_id: str,
    *,
    aal: int | None = None,
    step_up: bool = False,
) -> str:
    now = int(time.time())
    ttl = settings.ACCESS_TOKEN_TTL_SECONDS if token_type == "access" else settings.REFRESH_TOKEN_TTL_SECONDS
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "type": token_type,
        "sid": session_id,
        "jti": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + ttl,
    }
    if aal is not None:
        payload["aal"] = aal
    if step_up:
        payload["step_up"] = True
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_totp(secret: str, code: str, *, now: int | None = None) -> bool:
    """Verify an RFC 6238 six-digit TOTP code with a small clock-skew window."""
    normalized = "".join(secret.split()).upper()
    candidate = code.strip()
    if not normalized or len(candidate) != 6 or not candidate.isdigit():
        return False
    try:
        padded = normalized + "=" * ((8 - len(normalized) % 8) % 8)
        key = base64.b32decode(padded, casefold=True)
    except (ValueError, binascii.Error):
        return False

    timestamp = int(time.time() if now is None else now)
    counter = timestamp // 30
    for offset in (-1, 0, 1):
        message = struct.pack(">Q", counter + offset)
        digest = hmac.new(key, message, hashlib.sha1).digest()
        position = digest[-1] & 0x0F
        value = (struct.unpack(">I", digest[position : position + 4])[0] & 0x7FFFFFFF) % 1_000_000
        if hmac.compare_digest(f"{value:06d}", candidate):
            return True
    return False


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _is_trusted_proxy(host: str | None) -> bool:
    """Vérifie si l'hôte connecté est un proxy de confiance configuré."""
    if not host or not settings.TRUSTED_PROXIES:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    for proxy in settings.TRUSTED_PROXIES:
        try:
            if addr in ipaddress.ip_network(proxy, strict=False):
                return True
        except ValueError:
            # Entrée malformée ignorée
            continue
    return False


def get_client_ip(request: Request) -> str | None:
    """Retourne l'IP client réelle, en respectant les proxies de confiance.

    Si la connexion provient d'un proxy de confiance, l'IP est extraite de
    l'en-tête X-Forwarded-For (dernière IP non proxy, c'est-à-dire le client
    originel). Sinon, request.client.host est utilisé tel quel.
    Retourne None si aucune IP n'est déterminable.
    """
    client_host = request.client.host if request.client else None
    if not client_host:
        return None

    if _is_trusted_proxy(client_host):
        forwarded = request.headers.get(settings.TRUSTED_PROXY_HEADER, "")
        if forwarded:
            # X-Forwarded-For: client, proxy1, proxy2 — le client est le plus à gauche.
            # Quand on vient d'un proxy de confiance, on prend l'IP la plus à gauche
            # qui n'est pas un proxy de confiance (sinon un proxy malveillant
            # pourrait usurper l'IP client).
            hops = [h.strip() for h in forwarded.split(",") if h.strip()]
            # Parcourir de droite vers la gauche : le premier non-proxy est le client.
            for hop in reversed(hops):
                if not _is_trusted_proxy(hop):
                    return hop
            # Tous les sauts sont des proxies de confiance : prendre le plus à gauche.
            return hops[0]
    return client_host


def anonymize_ip(ip: str | None) -> str | None:
    """Anonymise une adresse IP pour les journaux (dernier octet IPv4 / 80 derniers bits IPv6)."""
    if not ip:
        return None
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "0.0.0.0"
    if addr.version == 4:
        parts = str(addr).split(".")
        parts[-1] = "0"
        return ".".join(parts)
    # IPv6 : zéroter les 80 derniers bits (dernier hextet de 16 bits + padding)
    return str(addr).rsplit(":", 1)[0] + ":0:0"


def validate_password(password: str) -> None:
    if len(password) < 12:
        raise AuthenticationError("Le mot de passe doit contenir au moins 12 caractères")
    if len(password) > 128:
        raise AuthenticationError("Le mot de passe ne peut pas dépasser 128 caractères")
    if len(password.encode("utf-8")) > 72:
        raise AuthenticationError("Le mot de passe dépasse la taille maximale prise en charge")


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def require_token(token: str | None) -> dict[str, Any]:
    if not token:
        raise AuthorizationError("Authorization header manquant")
    try:
        return decode_token(token)
    except jwt.InvalidTokenError as exc:
        raise AuthorizationError("Token invalide") from exc


def get_user_payload(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "entity_id": user.get("entity_id") or user["id"],
        "email": user.get("email") or "",
        "full_name": user.get("full_name") or "",
        "role": user.get("role", "employe"),
        "access_level": user.get("access_level", "employe"),
        "mfa_required": bool(user.get("mfa_required", False)),
        "mfa_enabled": bool(user.get("mfa_enabled", False)),
        "poste": user.get("poste"),
        "department": user.get("department"),
        "phone": user.get("phone"),
    }


def get_http_exception_for_error(exc: Exception) -> HTTPException:
    """
    Convertit une exception métier en réponse HTTP appropriée.
    Empêche les erreurs 500 génériques de masquer les vraies erreurs (ex: 403 Step-up).
    """
    # 1. Si c'est déjà une erreur HTTP (levée par FastAPI ou nos routes), on la laisse passer
    if isinstance(exc, HTTPException):
        return exc
    
    # 2. Erreurs d'authentification
    if isinstance(exc, AuthenticationError):
        return HTTPException(status_code=401, detail="Identifiants invalides")
    
    # 3. Erreurs d'autorisation (Permissions / Rôles)
    if isinstance(exc, AuthorizationError):
        return HTTPException(status_code=403, detail=str(exc))
    
    # 4. Erreurs de limitation de débit (Rate Limiting)
    if isinstance(exc, RateLimitError):
        return HTTPException(status_code=429, detail=str(exc))
        
    # 5. Erreurs inattendues (500) : on log l'erreur pour les développeurs, 
    # mais on renvoie un message générique à l'utilisateur pour ne pas fuiter d'infos.
    logger.error(f"Erreur interne inattendue : {str(exc)}", exc_info=True)
    return HTTPException(status_code=500, detail="Une erreur interne est survenue. Veuillez contacter l'administrateur.")