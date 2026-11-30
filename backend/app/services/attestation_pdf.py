from io import BytesIO
from pathlib import Path
import base64
import logging

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

# Dépendances optionnelles pour la génération PDF.
# En cas d'absence, render_attestation_pdf lève PDFDependencyError
# et les routes retournent un 503 (Service Unavailable).
try:
    import qrcode  # type: ignore
    from jinja2 import Environment, FileSystemLoader, select_autoescape  # type: ignore
    from weasyprint import HTML  # type: ignore
    _PDF_DEPS_AVAILABLE = True
except ImportError as _exc:  # pragma: no cover - depends on environment
    _PDF_DEPS_AVAILABLE = False
    _PDF_IMPORT_ERROR = _exc


class PDFDependencyError(RuntimeError):
    """Levée quand une dépendance de génération PDF est manquante."""


def _require_pdf_deps() -> None:
    if not _PDF_DEPS_AVAILABLE:
        raise PDFDependencyError(str(_PDF_IMPORT_ERROR))


def _qr_base64(payload: str) -> str:
    _require_pdf_deps()
    img = qrcode.make(payload)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def render_attestation_pdf(attestation, lot, ilot, lotissement, village, temoins, verify_url) -> bytes:
    """Rend une attestation en PDF.

    Le QR code est généré à partir de ``attestation.qr_payload`` (arbitrage 2),
    qui ne contient que des identifiants de vérification publique — aucune
    donnée personnelle.
    """
    _require_pdf_deps()
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("attestation_villageoise.html")
    html = template.render(
        attestation=attestation,
        lot=lot,
        ilot=ilot,
        lotissement=lotissement,
        village=village,
        temoins=temoins,
        qr_data_uri=_qr_base64(attestation.qr_payload or verify_url),
        verify_url=verify_url,
    )
    return HTML(string=html).write_pdf()
