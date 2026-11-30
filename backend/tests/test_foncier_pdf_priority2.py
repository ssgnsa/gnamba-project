"""Tests pour l'arbitrage 2 (PDF) : unification QR, hash != signature, audit.

Couvre :
- calculate_hash est une empreinte d'intégrité (exclut id/timestamps), pas une signature.
- render_attestation_pdf génère le QR à partir de attestation.qr_payload.
- audit_pdf_generation journalise l'action "pdf_generate".
- Routes : refus 409 si révoquée, 503 si dépendance PDF manquante.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.services.foncier import calculate_hash, get_attestation_service
from app.services.attestation_pdf import (
    render_attestation_pdf, PDFDependencyError, _PDF_DEPS_AVAILABLE,
)

LOT_ID = UUID("11111111-1111-1111-1111-111111111111")
USER_ID = UUID("33333333-3333-3333-3333-333333333333")
VILLAGE_ID = UUID("44444444-4444-4444-4444-444444444444")
LOTISSEMENT_ID = UUID("55555555-5555-5555-5555-555555555555")
ILOT_ID = UUID("66666666-6666-6666-6666-666666666666")
ATTESTATION_ID = UUID("c837008e-4762-4388-952d-b6e08520215f")



# ---------------------------------------------------------------------------
# calculate_hash : empreinte d'intégrité, pas une signature
# ---------------------------------------------------------------------------

def test_calculate_hash_exclut_champs_internes():
    """Le hash doit ignorer id, deleted_at, created_at, updated_at (intégrité du contenu métier)."""
    base = {"nom": "X", "id": uuid4(), "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc), "deleted_at": None}
    h_avec = calculate_hash(base)
    h_sans = calculate_hash({"nom": "X"})
    assert h_avec == h_sans, "id/timestamps ne doivent pas influencer le hash"


def test_calculate_hash_deterministe_et_sensible():
    h1 = calculate_hash({"a": 1, "b": 2})
    h2 = calculate_hash({"b": 2, "a": 1})  # même contenu, ordre différent
    assert h1 == h2
    h3 = calculate_hash({"a": 1, "b": 3})
    assert h1 != h3, "un changement de contenu doit changer le hash"


# ---------------------------------------------------------------------------
# render_attestation_pdf : QR issu de qr_payload
# ---------------------------------------------------------------------------

class _FakeQR:
    def __init__(self, payload): self.payload = payload
    def save(self, buf, format=None):
        buf.write(b"fake-png:" + self.payload.encode())


def test_render_attestation_pdf_utilise_qr_payload(monkeypatch):
    """Le QR code est généré à partir de attestation.qr_payload (pas de verify_url)."""
    import app.services.attestation_pdf as pdf_mod

    # Rendre les dépendances "disponibles" sans les vrais paquets.
    monkeypatch.setattr(pdf_mod, "_PDF_DEPS_AVAILABLE", True, raising=False)
    monkeypatch.setattr(pdf_mod, "qrcode", SimpleNamespace(make=lambda p: _FakeQR(p)), raising=False)
    setattr(pdf_mod, "HTML", lambda string: SimpleNamespace(write_pdf=lambda: b"%PDF-fake"))

    captured = {}
    def fake_qr_base64(payload):
        captured["payload"] = payload
        return "data:image/png;base64,fake"
    monkeypatch.setattr(pdf_mod, "_qr_base64", fake_qr_base64)

    attestation = SimpleNamespace(
        id=ATTESTATION_ID, qr_payload="payload-qr", reference="ATT-001",
        date_etablissement=datetime(2026, 9, 22),
    )
    lot = SimpleNamespace(nom="Lot 101", numero="101", reference="LOT-101")
    ilot = SimpleNamespace(nom="Îlot 1", numero="1")
    lotissement = SimpleNamespace(nom="Lotissement Test", code="LT", reference="LOT-TEST")
    village = SimpleNamespace(nom="Village Test", code="VT")
    temoins = []
    render_attestation_pdf(
        attestation, lot, ilot, lotissement, village, temoins,
        verify_url="https://example.com/verify/ATT-001",
    )
    assert captured["payload"] == "payload-qr", "le QR doit encoder qr_payload, pas verify_url"


def test_render_attestation_pdf_fallback_verify_url_sans_qr_payload(monkeypatch):
    """Si qr_payload est absent, on tombe sur verify_url."""
    import app.services.attestation_pdf as pdf_mod

    monkeypatch.setattr(pdf_mod, "_PDF_DEPS_AVAILABLE", True, raising=False)
    monkeypatch.setattr(pdf_mod, "qrcode", SimpleNamespace(make=lambda p: _FakeQR(p)), raising=False)
    setattr(pdf_mod, "HTML", lambda string: SimpleNamespace(write_pdf=lambda: b"%PDF-fake"))

    captured = {}
    def fake_qr_base64(payload):
        captured["payload"] = payload
        return "data:image/png;base64,fake"
    monkeypatch.setattr(pdf_mod, "_qr_base64", fake_qr_base64)

    attestation = SimpleNamespace(
        id=ATTESTATION_ID, qr_payload=None, reference="ATT-002",
        date_etablissement=datetime(2026, 9, 22),
    )
    lot = SimpleNamespace(nom="Lot 102", numero="102", reference="LOT-102")
    ilot = SimpleNamespace(nom="Îlot 1", numero="1")
    lotissement = SimpleNamespace(nom="Lotissement Test", code="LT", reference="LOT-TEST")
    village = SimpleNamespace(nom="Village Test", code="VT")
    temoins = []
    render_attestation_pdf(
        attestation, lot, ilot, lotissement, village, temoins,
        verify_url="https://example.com/verify/ATT-002",
    )
    assert captured["payload"] == "https://example.com/verify/ATT-002"


# ---------------------------------------------------------------------------
# audit_pdf_generation : journalise "pdf_generate"
# ---------------------------------------------------------------------------

def test_audit_pdf_generation_journalise_pdf_generate():
    """audit_pdf_generation écrit une entrée "pdf_generate" avec commit propre."""
    service = get_attestation_service.__wrapped__ if hasattr(get_attestation_service, "__wrapped__") else None
    # On construit un service factice via une session réelle (sans repo nécessaire).
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        svc = get_attestation_service(db)
        logged = []
        svc._log_audit = lambda *a, **k: logged.append((a[3], k.get("commit")))
        att = SimpleNamespace(id=ATTESTATION_ID, reference="ATT-001")
        svc.audit_pdf_generation(att, USER_ID)
        assert logged, "_log_audit doit être appelé"
        assert logged[0][0] == "pdf_generate", "l'action journalisée doit être pdf_generate"
        assert logged[0][1] is True, "le commit doit être autonome (commit=True)"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Routes : refus 409 révoquée / 503 dépendance manquante
# ---------------------------------------------------------------------------

def _call_generate_pdf(statut, deps_available, monkeypatch):
    from importlib import import_module
    router_module = import_module("app.api.v1.foncier.router")
    import app.services.attestation_pdf as pdf_mod

    att = SimpleNamespace(id=ATTESTATION_ID, lot_id=LOT_ID, statut=statut, reference="ATT-001")

    class _FakeRepo:
        def get(self, _attestation_id):
            return att

    class _FakeService:
        def __init__(self): self.repo = _FakeRepo()
        def audit_pdf_generation(self, *a, **k): pass

    class _FakeAccess:
        def check_access(self, *a, **k): return True

    # La route résout ces dépendances depuis les globals du module router,
    # et non depuis l'instance APIRouter.
    monkeypatch.setattr(router_module, "get_attestation_service", lambda _db: _FakeService())
    monkeypatch.setattr(router_module, "get_user_access_service", lambda _db: _FakeAccess())
    monkeypatch.setattr(pdf_mod, "_PDF_DEPS_AVAILABLE", deps_available)

    class _FakeQuery:
        def filter_by(self, **kwargs): return self
        def first(self):
            return SimpleNamespace(id=uuid4(), ilot_id=ILOT_ID,
                                   lotissement_id=LOTISSEMENT_ID, village_id=VILLAGE_ID)
        def all(self): return []

    class _FakeDb:
        def query(self, _model): return _FakeQuery()

    return router_module.generate_attestation_pdf(
        ATTESTATION_ID, db=_FakeDb(), user_id=USER_ID, current_user={"role": "agent"}
    )


def test_route_refuse_pdf_si_revoque(monkeypatch):
    """Une attestation révoquée refuse la génération PDF (409)."""
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        _call_generate_pdf("revoque", True, monkeypatch)
    assert exc.value.status_code == 409


def test_route_retourne_503_si_dependance_manquante(monkeypatch):
    """Si une dépendance PDF est absente, la route retourne 503."""
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        _call_generate_pdf("soumis", False, monkeypatch)
    assert exc.value.status_code == 503
