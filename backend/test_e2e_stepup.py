"""End-to-end test: step-up (réauthentification) flow for settings upsert.

Proven flow, end to end, against the real FastAPI app:

  1. Login as admin        -> access token WITHOUT step_up claim
  2. POST /api/v1/settings -> 403 "Réauthentification step-up requise"
  3. POST /auth/step-up    -> 200 + new access token WITH step_up=true
  4. POST /api/v1/settings -> 200 (write authorised by step-up token)

Run:
    python backend/test_e2e_stepup.py
    # or
    pytest backend/test_e2e_stepup.py -s

The script configures its own environment (SQLite test DB + a known admin
password) before importing the app, so it is self-contained and deterministic.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent

# Load backend/.env for secrets (LOCAL_AUTH_SECRET, JWT settings, CORS, ...)
# override=False so values we set below take precedence.
load_dotenv(BACKEND_DIR / ".env", override=False)

# Point the app at the local PostgreSQL dev DB BEFORE importing it: the
# SQLAlchemy engine is built at import time from DATABASE_URL. database.py
# injects POSTGRES_PASSWORD from the environment for password-less postgresql
# URLs, so POSTGRES_PASSWORD (loaded from .env above) is used automatically.
os.environ["DATABASE_URL"] = "postgresql://postgres@127.0.0.1:5433/egs_local"

# Admin password generated at runtime (no secret committed) and force-reset
# into the admin@egs.local account by the startup seed solely for this E2E
# run. Startup runs via TestClient lifespan.
ADMIN_PASSWORD = secrets.token_urlsafe(24)
os.environ["INITIAL_ADMIN_PASSWORD"] = ADMIN_PASSWORD
os.environ["AUTO_RESET_DEFAULT_ADMIN_PASSWORD"] = "true"

# No test TOTP secret -> MFA is not required for the admin, so the settings
# write is gated only by step-up (not by "Vérification MFA requise").
os.environ.pop("EGS_TEST_TOTP_SECRET", None)
os.environ.pop("EGS_ADMIN_TOTP_SECRET", None)

import jwt  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.core.config import settings  # noqa: E402

ADMIN_EMAIL = "admin@egs.local"
SETTINGS_KEY = "app_title"  # whitelisted key (see settings_service.ALLOWED_SETTINGS_KEYS)
SETTINGS_VALUE = "StepUp E2E Test"


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _decode(token: str) -> dict:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def main() -> int:
    failures = 0

    def check(label: str, cond: bool, extra: str = "") -> None:
        nonlocal failures
        print(f"[{'PASS' if cond else 'FAIL'}] {label}" + (f" {extra}".strip() if extra else ""))
        if not cond:
            failures += 1

    with TestClient(app) as client:  # triggers startup -> system seed
        # ---- Step 1: login -> token WITHOUT step_up ---------------------
        login = client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        check("login -> 200", login.status_code == 200, f"(got {login.status_code})")
        if login.status_code != 200:
            print("  body:", login.text)
            return 1
        token = login.json().get("access_token")
        check("login token present", bool(token))

        payload = _decode(token)
        check("login token has no step_up claim", payload.get("step_up") is not True)

        # ---- Step 2: settings write without step-up -> 403 --------------
        r1 = client.post(
            "/api/v1/settings",
            json={"key": SETTINGS_KEY, "value": SETTINGS_VALUE},
            headers=_headers(token),
        )
        check("settings without step-up -> 403", r1.status_code == 403,
              f"(got {r1.status_code}) {r1.text[:160]}")

        # ---- Step 3: step-up with correct password -> 200 + token -------
        su = client.post(
            "/api/v1/auth/step-up",
            json={"password": ADMIN_PASSWORD},
            headers=_headers(token),
        )
        check("step-up -> 200", su.status_code == 200, f"(got {su.status_code}) {su.text[:160]}")
        if su.status_code != 200:
            return 1
        step_token = su.json().get("access_token")
        check("step-up token present", bool(step_token))

        payload2 = _decode(step_token)
        check("step-up token has step_up=true", payload2.get("step_up") is True)

        # ---- Step 4: settings write with step-up token -> 200 -----------
        r2 = client.post(
            "/api/v1/settings",
            json={"key": SETTINGS_KEY, "value": SETTINGS_VALUE},
            headers=_headers(step_token),
        )
        check("settings with step-up -> 200", r2.status_code == 200,
              f"(got {r2.status_code}) {r2.text[:160]}")

        # ---- Negative: wrong password on step-up -> 401 -----------------
        su_bad = client.post(
            "/api/v1/auth/step-up",
            json={"password": "wrong-password!!!"},
            headers=_headers(token),
        )
        check("step-up wrong password -> 401", su_bad.status_code == 401,
              f"(got {su_bad.status_code})")

    print()
    if failures:
        print(f"E2E step-up: {failures} CHECK(S) FAILED")
        return 1
    print("E2E step-up: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
