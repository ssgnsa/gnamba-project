from __future__ import annotations

from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response


# Security headers to add to every response
SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("X-XSS-Protection", "1; mode=block"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Content-Security-Policy",
     "default-src 'self' https: data:; "
     "img-src 'self' data: https:; "
     "style-src 'self' 'unsafe-inline' https:; "
     "script-src 'self' 'unsafe-inline' https:; "),
]

# HSTS n'est envoyé qu'en HTTPS (jamais en clair HTTP)
HSTS_HEADER = ("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to every HTTP response for defense-in-depth."""

    async def dispatch(self, request, call_next):
        response: Response = await call_next(request)
        for header_name, header_value in SECURITY_HEADERS:
            response.headers[header_name] = header_value
        if request.url.scheme == "https":
            response.headers[HSTS_HEADER[0]] = HSTS_HEADER[1]
        return response