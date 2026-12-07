"""Tests for foncier CSV import/export (Arbitrage 1 — Option A)."""

import asyncio
import io
import json
from datetime import datetime, timezone
from uuid import UUID

import pytest
from sqlalchemy import (
    Column, String, Text, Numeric, Integer, Boolean, Date, DateTime, JSON,
    ForeignKey, create_engine, MetaData, Table, text,
)
from sqlalchemy.orm import sessionmaker
from starlette.datastructures import UploadFile

from app.api.v1.foncier.router import (
    import_lots, export_lots,
    _detect_delimiter, _neutralize_csv_cell,
    _CSV_CANONICAL_COLUMNS,
)
from app.models.foncier import UUIDAsText, gen_uuid
from fastapi import HTTPException


LOT_ID = UUID("11111111-1111-1111-1111-111111111111")
USER_ID = UUID("33333333-3333-3333-3333-333333333333")
VILLAGE_ID = UUID("44444444-4444-4444-4444-444444444444")
LOTISSEMENT_ID = UUID("55555555-5555-5555-5555-555555555555")
ILOT_ID = UUID("66666666-6666-6666-6666-666666666666")


class MockUploadFile:
    """Minimal async UploadFile mock for import_lots testing."""

    def __init__(self, content: str, filename: str = "test.csv"):
        self.filename = filename
        self.content_type = "text/csv"
        self.file = io.BytesIO(content.encode("utf-8"))

    async def read(self):
        return self.file.read()


def _make_session() -> sessionmaker:
    """Create an in-memory SQLite session with the tables needed."""
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()

    Table(
        "foncier_villages", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("nom", String(255), nullable=False),
        Column("code", String(10), nullable=False),
        Column("region", String(255)),
        Column("departement", String(255)),
        Column("commune", String(255)),
        Column("chef_nom", String(255)),
        Column("chef_telephone", String(50)),
        Column("chef_email", String(255)),
        Column("arrete_prefectoral", Text),
        Column("arrete_date", Date),
        Column("lieu_signature", String(255)),
        Column("nom_signataire", String(255)),
        Column("logo_media_id", UUIDAsText(), nullable=True),
        Column("primary_color", String(7), default="#1e3a5f"),
        Column("secondary_color", String(7), default="#d4a843"),
        Column("layout_preference", String(50), default="standard"),
        Column("config_jsonb", JSON, default={}),
        Column("actif", Boolean, default=True),
        Column("created_by", UUIDAsText()),
        Column("updated_by", UUIDAsText()),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )

    Table(
        "foncier_lotissements", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("village_id", String(), nullable=False),
        Column("nom", String(255), nullable=False),
        Column("code", String(20)),
        Column("description", Text),
        Column("superficie_totale", Numeric(12, 2)),
        Column("nombre_lots_prevus", Integer),
        Column("arrete_lotissement", Text),
        Column("arrete_date", Date),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
        Column("created_by", UUIDAsText()),
        Column("updated_by", UUIDAsText()),
    )

    Table(
        "foncier_ilots", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("lotissement_id", String(), nullable=False),
        Column("numero", String(50), nullable=False),
        Column("description", Text),
        Column("superficie_totale", Numeric(10, 2)),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
        Column("created_by", UUIDAsText()),
        Column("updated_by", UUIDAsText()),
    )

    Table(
        "foncier_lots", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("ilot_id", String(), nullable=False),
        Column("numero_lot", String(50), nullable=False),
        Column("reference", String(100), nullable=False, unique=True),
        Column("code_barre", String(64), nullable=False, unique=True),
        Column("superficie", Numeric(10, 2), nullable=False),
        Column("prix_catalogue", Numeric(12, 2)),
        Column("statut", String(20), nullable=False, default="actif"),
        Column("proprietaire_client_id", String(), nullable=True),
        Column("proprietaire_nom", String(255)),
        Column("proprietaire_prenom", String(255)),
        Column("proprietaire_naissance_date", Date),
        Column("proprietaire_naissance_lieu", String(255)),
        Column("proprietaire_cni_numero", String(50)),
        Column("proprietaire_cni_date", Date),
        Column("proprietaire_cni_lieu", String(255)),
        Column("proprietaire_profession", String(255)),
        Column("proprietaire_telephone", String(50)),
        Column("proprietaire_email", String(255)),
        Column("gps_lat", Numeric(9, 6)),
        Column("gps_lng", Numeric(9, 6)),
        Column("gps_precision", Numeric(5, 2)),
        Column("gps_bornage", JSON, default={}),
        Column("chef_village", String(255)),
        Column("arrete_prefectoral", Text),
        Column("arrete_date", DateTime),
        Column("publier_sur_vitrine", Boolean, default=False),
        Column("date_cession", DateTime),
        Column("prix_cession", Numeric(12, 2)),
        Column("notes", Text),
        Column("row_version", Integer, default=1),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
        Column("deleted_at", DateTime(timezone=True)),
        Column("deleted_by", UUIDAsText()),
        Column("deleted_reason", Text),
        Column("client_updated_at", DateTime(timezone=True)),
        Column("last_modified_device_id", String(100)),
        Column("retention_until", DateTime(timezone=True)),
        Column("created_by", UUIDAsText()),
        Column("updated_by", UUIDAsText()),
    )

    Table(
        "user_village_access", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("user_id", String(), nullable=False),
        Column("village_id", String(), nullable=False),
        Column("access_level", String(20), nullable=False, default="lecteur"),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
    )

    Table(
        "activity_logs", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("entity_type", String(50), nullable=False),
        Column("entity_id", String(), nullable=False),
        Column("entity_reference", String(100)),
        Column("action", String(50), nullable=False),
        Column("action_category", String(20), default="data"),
        Column("old_values", JSON),
        Column("new_values", JSON),
        Column("changed_fields", JSON, default=list),
        Column("user_id", UUIDAsText()),
        Column("user_role", String(50)),
        Column("user_name", String(255)),
        Column("ip_address", String(45)),
        Column("user_agent", Text),
        Column("request_id", UUIDAsText()),
        Column("device_id", String(100)),
        Column("metadata", JSON, default={}),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
    )

    metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)


def _insert_village(session, village_id=VILLAGE_ID, **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(village_id),
        "nom": "Village Test",
        "code": "VT-001",
        "actif": True,
        "created_at": now,
        "updated_at": now,
    }
    data.update(overrides)
    session.execute(
        text(
            "INSERT INTO foncier_villages (id, nom, code, actif, created_at, updated_at) "
            "VALUES (:id, :nom, :code, :actif, :created_at, :updated_at)"
        ),
        data,
    )
    session.commit()
    return village_id


def _insert_lotissement(session, lotissement_id=LOTISSEMENT_ID, village_id=VILLAGE_ID, **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(lotissement_id),
        "village_id": str(village_id),
        "nom": "Lotissement Test",
        "code": "LOT-001",
        "created_at": now,
        "updated_at": now,
    }
    data.update(overrides)
    session.execute(
        text(
            "INSERT INTO foncier_lotissements (id, village_id, nom, code, created_at, updated_at) "
            "VALUES (:id, :village_id, :nom, :code, :created_at, :updated_at)"
        ),
        data,
    )
    session.commit()
    return lotissement_id


def _insert_ilot(session, ilot_id=ILOT_ID, lotissement_id=LOTISSEMENT_ID, **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(ilot_id),
        "lotissement_id": str(lotissement_id),
        "numero": "ILOT-001",
        "created_at": now,
        "updated_at": now,
    }
    data.update(overrides)
    session.execute(
        text(
            "INSERT INTO foncier_ilots (id, lotissement_id, numero, created_at, updated_at) "
            "VALUES (:id, :lotissement_id, :numero, :created_at, :updated_at)"
        ),
        data,
    )
    session.commit()
    return ilot_id


def _insert_lot(session, lot_id=LOT_ID, ilot_id=ILOT_ID, **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(lot_id),
        "ilot_id": str(ilot_id),
        "numero_lot": "LOT-001",
        "reference": "REF-001",
        "code_barre": "CB-001",
        "superficie": 100.0,
        "prix_catalogue": 5000000.0,
        "statut": "actif",
        "row_version": 1,
        "created_at": now,
        "updated_at": now,
    }
    data.update(overrides)
    session.execute(
        text(
            "INSERT INTO foncier_lots "
            "(id, ilot_id, numero_lot, reference, code_barre, superficie, prix_catalogue, statut, row_version, created_at, updated_at) "
            "VALUES (:id, :ilot_id, :numero_lot, :reference, :code_barre, :superficie, :prix_catalogue, :statut, :row_version, :created_at, :updated_at)"
        ),
        data,
    )
    session.commit()
    return lot_id


def _insert_user_village_access(session, user_id=USER_ID, village_id=VILLAGE_ID, access_level="agent"):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(gen_uuid()),
        "user_id": str(user_id),
        "village_id": str(village_id),
        "access_level": access_level,
        "created_at": now,
    }
    session.execute(
        text(
            "INSERT INTO user_village_access (id, user_id, village_id, access_level, created_at) "
            "VALUES (:id, :user_id, :village_id, :access_level, :created_at)"
        ),
        data,
    )
    session.commit()


async def _call_import(
    session,
    csv_content: str,
    ilot_id=ILOT_ID,
    delimiter: str = ",",
    user_id=USER_ID,
    current_user=None,
):
    """Call import_lots directly with a real session and a mock UploadFile."""
    if current_user is None:
        current_user = {"id": str(user_id), "role": "agent"}
    return await import_lots(
        ilot_id=ilot_id,
        file=MockUploadFile(csv_content),
        skip_header=True,
        delimiter=delimiter,
        db=session,
        user_id=user_id,
        current_user=current_user,
        device_id="test-device",
    )


def _call_export(session, village_id=None, statut=None, user_id=USER_ID, current_user=None):
    """Call export_lots directly with a real session.

    export_lots returns a StreamingResponse whose body_iterator is an async
    generator, so it is consumed with asyncio.run() from this sync helper.
    """
    if current_user is None:
        current_user = {"id": str(user_id), "role": "agent"}
    response = export_lots(
        village_id=village_id,
        statut=statut,
        db=session,
        user_id=user_id,
        current_user=current_user,
    )

    async def _consume():
        body_chunks = []
        async for chunk in response.body_iterator:
            body_chunks.append(chunk)
        return "".join(body_chunks) if body_chunks else ""

    body = asyncio.run(_consume())
    return type("_ExportResp", (), {"body": body.encode("utf-8")})()


# ---------------------------------------------------------------- helpers

def test_detect_delimiter_semicolon():
    assert _detect_delimiter("numero_lot;reference;superficie\nLOT-001;REF-001;100.0") == ";"
    assert _detect_delimiter("a;b;c") == ";"


def test_detect_delimiter_comma():
    assert _detect_delimiter("numero_lot,reference,superficie\nLOT-001,REF-001,100.0") == ","
    assert _detect_delimiter("a,b,c") == ","
    # Comma wins when both present
    assert _detect_delimiter("a;b,c") == ","


def test_detect_delimiter_empty():
    assert _detect_delimiter("") == ","
    assert _detect_delimiter("\n") == ","


def test_neutralize_csv_cell_formula():
    assert _neutralize_csv_cell("=1+1") == "'=1+1"
    assert _neutralize_csv_cell("+100") == "'+100"
    assert _neutralize_csv_cell("-5") == "'-5"
    assert _neutralize_csv_cell("@DUDE") == "'@DUDE"
    assert _neutralize_csv_cell("\tvalue") == "'\tvalue"
    assert _neutralize_csv_cell("\rvalue") == "'\rvalue"


def test_neutralize_csv_cell_normal():
    assert _neutralize_csv_cell("normal") == "normal"
    assert _neutralize_csv_cell("123") == "123"
    assert _neutralize_csv_cell(None) == ""
    assert _neutralize_csv_cell("") == ""
    assert _neutralize_csv_cell(42) == "42"


def test_csv_canonical_columns():
    assert _CSV_CANONICAL_COLUMNS == [
        "numero_lot", "reference", "superficie", "prix_catalogue", "statut", "ilot_id",
    ]


# ---------------------------------------------------------------- import_lots

def test_import_valid_csv_all_columns():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie,prix_catalogue,statut,ilot_id\n"
            "LOT-010,REF-010,120.5,8000000,actif,\n"
            "LOT-011,REF-011,200.0,,vendu,\n"
        )
        result = asyncio.run(_call_import(session, csv_content))

        assert result["status"] == "success"
        assert result["imported"] == 2
        assert result["errors"] == []

        audit_rows = session.execute(
            text("SELECT action, user_id, metadata FROM activity_logs WHERE action = 'import_csv'")
        ).mappings().all()
        assert len(audit_rows) == 1
        assert audit_rows[0]["user_id"] == str(USER_ID)
        assert json.loads(audit_rows[0]["metadata"])["imported"] == 2

        # Verify lots were created
        rows = session.execute(
            text("SELECT numero_lot, reference, superficie, prix_catalogue, statut FROM foncier_lots WHERE numero_lot IN ('LOT-010', 'LOT-011')")
        ).mappings().all()
        assert len(rows) == 2


def test_import_unknown_column_rejected():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie,colonne_inconnue\n"
            "LOT-010,REF-010,120.5,foo\n"
        )
        with pytest.raises(HTTPException) as exc:
            asyncio.run(_call_import(session, csv_content))
        assert exc.value.status_code == 400
        assert "colonne_inconnue" in exc.value.detail


def test_import_missing_required_column_rejected():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference\n"
            "LOT-010,REF-010\n"
        )
        with pytest.raises(HTTPException) as exc:
            asyncio.run(_call_import(session, csv_content))
        assert exc.value.status_code == 400


def test_import_intra_file_duplicate_rejected():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie\n"
            "LOT-010,REF-010,120.5\n"
            "LOT-010,REF-011,200.0\n"
        )
        result = asyncio.run(_call_import(session, csv_content))

        assert result["status"] == "partial_success"
        assert result["imported"] == 1
        assert len(result["errors"]) == 1
        assert "Doublon" in result["errors"][0]


def test_import_existing_base_duplicate_rejected():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_lot(session, numero_lot="LOT-EXIST", reference="REF-EXIST")
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie\n"
            "LOT-EXIST,REF-NEW,120.5\n"
        )
        result = asyncio.run(_call_import(session, csv_content))

        assert result["status"] == "partial_success"
        assert result["imported"] == 0
        assert len(result["errors"]) == 1
        assert "existe déjà" in result["errors"][0]


def test_import_missing_numero_lot_error():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie\n"
            ",REF-010,120.5\n"
        )
        result = asyncio.run(_call_import(session, csv_content))

        assert result["status"] == "partial_success"
        assert result["imported"] == 0
        assert len(result["errors"]) == 1
        assert "manquant" in result["errors"][0]


def test_import_formula_injection_neutralized():
    """Formule CSV dans une cellule numérique — doit être refusée car non convertible en float."""
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_user_village_access(session)

        csv_content = (
            "numero_lot,reference,superficie\n"
            "LOT-010,REF-010,=1+1\n"
        )
        result = asyncio.run(_call_import(session, csv_content))

        assert result["status"] == "partial_success"
        assert result["imported"] == 0
        assert len(result["errors"]) == 1


# ---------------------------------------------------------------- export_lots

def test_export_canonical_columns():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_lot(session, numero_lot="LOT-010", reference="REF-010", superficie=120.5, prix_catalogue=8000000.0, statut="actif")
        _insert_user_village_access(session)

        response = _call_export(session)

        # StreamingResponse body
        body = response.body.decode("utf-8") if isinstance(response.body, bytes) else response.body
        lines = [l for l in body.splitlines() if l.strip()]
        assert lines[0] == "numero_lot,reference,superficie,prix_catalogue,statut,ilot_id"
        data_line = lines[1]
        assert "LOT-010" in data_line
        assert "REF-010" in data_line
        assert "120.5" in data_line or "120.50" in data_line
        assert "8000000.0" in data_line or "8000000" in data_line
        audit = session.execute(
            text("SELECT action, user_id, metadata FROM activity_logs WHERE action = 'export_csv'")
        ).mappings().one()
        assert audit["user_id"] == str(USER_ID)
        assert json.loads(audit["metadata"])["row_count"] == 1


def test_export_territorial_scoping():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        # Village 1 with a lot
        _insert_village(session, village_id=VILLAGE_ID)
        _insert_lotissement(session, lotissement_id=LOTISSEMENT_ID, village_id=VILLAGE_ID)
        _insert_ilot(session, ilot_id=ILOT_ID, lotissement_id=LOTISSEMENT_ID)
        _insert_lot(session, lot_id=LOT_ID, ilot_id=ILOT_ID, numero_lot="LOT-010")
        _insert_user_village_access(session, user_id=USER_ID, village_id=VILLAGE_ID)

        # Export scoped to the village — should include the lot
        response = _call_export(session, village_id=VILLAGE_ID)
        body = response.body.decode("utf-8") if isinstance(response.body, bytes) else response.body
        lines = [l for l in body.splitlines() if l.strip()]
        assert len(lines) == 2  # header + 1 lot

        # Export scoped to a different village where user has no access — refused (403)
        other_village = UUID("88888888-8888-8888-8888-888888888888")
        with pytest.raises(HTTPException) as exc:
            _call_export(session, village_id=other_village)
        assert exc.value.status_code == 403


def test_export_formula_injection_protection():
    """Cellules commençant par =, +, -, @ doivent être préfixées d'une apostrophe."""
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_village(session)
        _insert_lotissement(session)
        _insert_ilot(session)
        _insert_lot(session, numero_lot="=1+1", reference="+100", superficie=120.5, prix_catalogue=-5.0, statut="@risky")
        _insert_user_village_access(session)

        response = _call_export(session)
        body = response.body.decode("utf-8") if isinstance(response.body, bytes) else response.body
        lines = [l for l in body.splitlines() if l.strip()]
        data_line = lines[1]
        assert "'=1+1" in data_line
        assert "'+100" in data_line
        assert "'-5.0" in data_line or "'-5" in data_line
        assert "'@risky" in data_line
