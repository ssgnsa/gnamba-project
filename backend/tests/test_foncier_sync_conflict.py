"""Tests for foncier sync conflict resolution (local / server / merge)."""

import json
from datetime import datetime, timezone
from uuid import UUID

import pytest
from sqlalchemy import (
    Column, String, Text, Numeric, Integer, Boolean, Date, DateTime, JSON,
    ForeignKey, create_engine, MetaData, Table, text,
)
from sqlalchemy.orm import sessionmaker

from app.api.v1.foncier.router import (
    resolve_sync_conflict,
    _apply_payload,
    _ALLOWED_LOT_FIELDS,
    _validate_lot_field,
)
from app.models.foncier import SyncQueueItem, UUIDAsText, gen_uuid
from app.schemas.foncier import ConflictResolutionRequest
from fastapi import HTTPException


LOT_ID = UUID("11111111-1111-1111-1111-111111111111")
QUEUE_ITEM_ID = UUID("22222222-2222-2222-2222-222222222222")
USER_ID = UUID("33333333-3333-3333-3333-333333333333")


def _make_session() -> sessionmaker:
    """Create an in-memory SQLite session with the tables needed."""
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()

    Table(
        "foncier_villages", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("nom", String(255), nullable=False),
        Column("code", String(10), nullable=False),
        Column("actif", Boolean, default=True),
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
        "foncier_sync_queue", metadata,
        Column("id", String(), primary_key=True, default=gen_uuid),
        Column("entity_type", String(50), nullable=False),
        Column("entity_id", String(), nullable=False),
        Column("op", String(20), nullable=False),
        Column("payload", JSON, nullable=False),
        Column("client_updated_at", DateTime(timezone=True), nullable=True),
        Column("status", String(20), nullable=False, server_default="pending"),
        Column("attempts", Integer, nullable=False, server_default="0"),
        Column("last_error", Text, nullable=True),
        Column("resolution", String(20), nullable=True),
        Column("resolved_at", DateTime(timezone=True), nullable=True),
        Column("resolved_by", String(), nullable=True),
        Column("created_at", DateTime(timezone=True), default=datetime.utcnow, nullable=False),
        Column("updated_at", DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False),
    )

    metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)


def _insert_lot(session, lot_id=LOT_ID, **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(lot_id),
        "ilot_id": "ilot-1",
        "numero_lot": "LOT-001",
        "reference": "REF-001",
        "code_barre": "CB-001",
        "superficie": 100.0,
        "prix_catalogue": 5000000.0,
        "statut": "actif",
        "proprietaire_client_id": None,
        "proprietaire_nom": "Kouassi",
        "proprietaire_prenom": "Jean",
        "proprietaire_naissance_date": None,
        "proprietaire_naissance_lieu": None,
        "proprietaire_cni_numero": None,
        "proprietaire_cni_date": None,
        "proprietaire_cni_lieu": None,
        "proprietaire_profession": None,
        "proprietaire_telephone": None,
        "proprietaire_email": None,
        "gps_lat": None,
        "gps_lng": None,
        "gps_precision": None,
        "gps_bornage": json.dumps({}),
        "chef_village": None,
        "arrete_prefectoral": None,
        "arrete_date": None,
        "publier_sur_vitrine": False,
        "date_cession": None,
        "prix_cession": None,
        "notes": None,
        "row_version": 1,
        "created_at": now,
        "updated_at": now,
        "deleted_at": None,
        "deleted_by": None,
        "deleted_reason": None,
        "client_updated_at": None,
        "last_modified_device_id": None,
        "retention_until": None,
        "created_by": None,
        "updated_by": None,
    }
    data.update(overrides)
    session.execute(
        text(
            "INSERT INTO foncier_lots (id, ilot_id, numero_lot, reference, code_barre, superficie, prix_catalogue, statut, proprietaire_client_id, proprietaire_nom, proprietaire_prenom, proprietaire_naissance_date, proprietaire_naissance_lieu, proprietaire_cni_numero, proprietaire_cni_date, proprietaire_cni_lieu, proprietaire_profession, proprietaire_telephone, proprietaire_email, gps_lat, gps_lng, gps_precision, gps_bornage, chef_village, arrete_prefectoral, arrete_date, publier_sur_vitrine, date_cession, prix_cession, notes, row_version, created_at, updated_at, deleted_at, deleted_by, deleted_reason, client_updated_at, last_modified_device_id, retention_until, created_by, updated_by) VALUES (:id, :ilot_id, :numero_lot, :reference, :code_barre, :superficie, :prix_catalogue, :statut, :proprietaire_client_id, :proprietaire_nom, :proprietaire_prenom, :proprietaire_naissance_date, :proprietaire_naissance_lieu, :proprietaire_cni_numero, :proprietaire_cni_date, :proprietaire_cni_lieu, :proprietaire_profession, :proprietaire_telephone, :proprietaire_email, :gps_lat, :gps_lng, :gps_precision, :gps_bornage, :chef_village, :arrete_prefectoral, :arrete_date, :publier_sur_vitrine, :date_cession, :prix_cession, :notes, :row_version, :created_at, :updated_at, :deleted_at, :deleted_by, :deleted_reason, :client_updated_at, :last_modified_device_id, :retention_until, :created_by, :updated_by)"
        ),
        data,
    )
    session.commit()


def _insert_queue_item(session, item_id=QUEUE_ITEM_ID, lot_id=LOT_ID, status="conflicted", **overrides):
    now = datetime.now(timezone.utc)
    data = {
        "id": str(item_id),
        "entity_type": "lot",
        "entity_id": str(lot_id),
        "op": "update",
        "payload": json.dumps({"numero_lot": "LOT-002", "superficie": 200.0, "notes": "updated notes"}),
        "client_updated_at": now,
        "status": status,
        "attempts": 0,
        "last_error": None,
        "resolution": None,
        "resolved_at": None,
        "resolved_by": None,
        "created_at": now,
        "updated_at": now,
    }
    data.update(overrides)
    if isinstance(data.get("payload"), dict):
        data["payload"] = json.dumps(data["payload"])
    session.execute(
        text(
            "INSERT INTO foncier_sync_queue (id, entity_type, entity_id, op, payload, client_updated_at, status, attempts, last_error, resolution, resolved_at, resolved_by, created_at, updated_at) VALUES (:id, :entity_type, :entity_id, :op, :payload, :client_updated_at, :status, :attempts, :last_error, :resolution, :resolved_at, :resolved_by, :created_at, :updated_at)"
        ),
        data,
    )
    session.commit()


def _insert_village(session, village_id=None, **overrides):
    vid = village_id or UUID("44444444-4444-4444-4444-444444444444")
    now = datetime.now(timezone.utc)
    data = {
        "id": str(vid),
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
    return vid


def _insert_lotissement(session, lotissement_id=None, village_id=None, **overrides):
    lid = lotissement_id or UUID("55555555-5555-5555-5555-555555555555")
    vid = village_id or UUID("44444444-4444-4444-4444-444444444444")
    now = datetime.now(timezone.utc)
    data = {
        "id": str(lid),
        "village_id": str(vid),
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
    return lid


def _insert_ilot(session, ilot_id=None, lotissement_id=None, **overrides):
    iid = ilot_id or UUID("66666666-6666-6666-6666-666666666666")
    lid = lotissement_id or UUID("55555555-5555-5555-5555-555555555555")
    now = datetime.now(timezone.utc)
    data = {
        "id": str(iid),
        "lotissement_id": str(lid),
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
    return iid


def _insert_user_village_access(session, user_id=USER_ID, village_id=None, access_level="agent"):
    vid = village_id or UUID("44444444-4444-4444-4444-444444444444")
    now = datetime.now(timezone.utc)
    data = {
        "id": str(UUID("77777777-7777-7777-7777-777777777777")),
        "user_id": str(user_id),
        "village_id": str(vid),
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


def _call_resolve(
    session,
    queue_item_id=QUEUE_ITEM_ID,
    resolution="local",
    merged_data=None,
    user_id=USER_ID,
    current_user=None,
    expected_row_version=None,
):
    """Call resolve_sync_conflict directly with a real session."""
    if current_user is None:
        current_user = {"id": str(user_id), "role": "admin", "mfa_verified": True}
    # Les scénarios admin ont besoin d'une hiérarchie réelle, car le routeur
    # vérifie désormais le village du lot avant toute résolution.
    if current_user.get("role") == "admin":
        lot = session.execute(
            text("SELECT ilot_id FROM foncier_lots WHERE id = :id"),
            {"id": str(LOT_ID)},
        ).mappings().first()
        if lot and not session.execute(
            text("SELECT id FROM foncier_ilots WHERE id = :id"),
            {"id": lot["ilot_id"]},
        ).first():
            village_id = _insert_village(session)
            lotissement_id = _insert_lotissement(session, village_id=village_id)
            ilot_id = _insert_ilot(session, lotissement_id=lotissement_id)
            session.execute(
                text("UPDATE foncier_lots SET ilot_id = :ilot_id WHERE id = :id"),
                {"ilot_id": str(ilot_id), "id": str(LOT_ID)},
            )
            session.commit()
    data = ConflictResolutionRequest(
        resolution=resolution,
        merged_data=merged_data,
        expected_row_version=expected_row_version,
    )
    return resolve_sync_conflict(
        queue_item_id=queue_item_id,
        data=data,
        db=session,
        user_id=str(user_id),
        current_user=current_user,
    )


# ---------------------------------------------------------------- apply_payload

def test_apply_payload_updates_allowed_fields_only():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, numero_lot="LOT-001", superficie=100.0, notes="old")
        item = SyncQueueItem(
            id=str(QUEUE_ITEM_ID),
            entity_type="lot",
            entity_id=str(LOT_ID),
            op="update",
            payload={"numero_lot": "LOT-002", "superficie": 200.0, "notes": "new", "forbidden_field": "should-be-ignored"},
        )
        _apply_payload(session, item)
        session.commit()

        row = session.execute(
            text(
                "SELECT numero_lot, superficie, notes, row_version FROM foncier_lots WHERE id = :id"
            ),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["numero_lot"] == "LOT-002"
        assert float(row["superficie"]) == 200.0
        assert row["notes"] == "new"
        assert row["row_version"] == 2


def test_apply_payload_merge_override_replaces_payload():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, numero_lot="LOT-001", superficie=100.0)
        item = SyncQueueItem(
            id=str(QUEUE_ITEM_ID),
            entity_type="lot",
            entity_id=str(LOT_ID),
            op="update",
            payload={"numero_lot": "LOT-002"},
        )
        _apply_payload(session, item, override={"superficie": 300.0})
        session.commit()

        row = session.execute(
            text(
                "SELECT numero_lot, superficie FROM foncier_lots WHERE id = :id"
            ),
            {"id": str(LOT_ID)},
        ).mappings().first()
        # override replaces payload entirely — numero_lot not in override, so unchanged
        assert row["numero_lot"] == "LOT-001"
        assert float(row["superficie"]) == 300.0


def test_apply_payload_unsupported_entity_type_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        item = SyncQueueItem(
            id=str(QUEUE_ITEM_ID),
            entity_type="village",
            entity_id=str(LOT_ID),
            op="update",
            payload={"nom": "New Village"},
        )
        with pytest.raises(HTTPException) as exc:
            _apply_payload(session, item)
        assert exc.value.status_code == 400
        assert "village" in exc.value.detail


def test_apply_payload_missing_lot_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        item = SyncQueueItem(
            id=str(QUEUE_ITEM_ID),
            entity_type="lot",
            entity_id="00000000-0000-0000-0000-000000000000",
            op="update",
            payload={"numero_lot": "LOT-002"},
        )
        with pytest.raises(HTTPException) as exc:
            _apply_payload(session, item)
        assert exc.value.status_code == 404


# ---------------------------------------------------------------- resolve_sync_conflict

def test_resolve_local_applies_payload_and_marks_resolved():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, numero_lot="LOT-001", superficie=100.0, notes="old")
        _insert_queue_item(session, status="conflicted")

        result = _call_resolve(session, resolution="local")

        assert result["status"] == "resolved"
        assert result["resolution"] == "local"

        row = session.execute(
            text(
                "SELECT numero_lot, superficie, notes, row_version FROM foncier_lots WHERE id = :id"
            ),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["numero_lot"] == "LOT-002"
        assert float(row["superficie"]) == 200.0
        assert row["notes"] == "updated notes"
        assert row["row_version"] == 2

        q = session.execute(
            text(
                "SELECT status, resolution, resolved_by FROM foncier_sync_queue WHERE id = :id"
            ),
            {"id": str(QUEUE_ITEM_ID)},
        ).mappings().first()
        assert q["status"] == "resolved"
        assert q["resolution"] == "local"
        assert q["resolved_by"] == str(USER_ID)


def test_resolve_server_keeps_server_state_and_marks_resolved():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, numero_lot="LOT-001", superficie=100.0, notes="old")
        _insert_queue_item(session, status="conflicted", payload={"numero_lot": "LOT-002", "superficie": 200.0})

        result = _call_resolve(session, resolution="server")

        assert result["status"] == "resolved"
        assert result["resolution"] == "server"

        # Lot unchanged — server state preserved
        row = session.execute(
            text(
                "SELECT numero_lot, superficie, notes, row_version FROM foncier_lots WHERE id = :id"
            ),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["numero_lot"] == "LOT-001"
        assert float(row["superficie"]) == 100.0
        assert row["notes"] == "old"
        assert row["row_version"] == 1

        q = session.execute(
            text(
                "SELECT status, resolution FROM foncier_sync_queue WHERE id = :id"
            ),
            {"id": str(QUEUE_ITEM_ID)},
        ).mappings().first()
        assert q["status"] == "resolved"
        assert q["resolution"] == "server"


def test_resolve_merge_applies_merged_data_and_marks_resolved():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, numero_lot="LOT-001", superficie=100.0, notes="old")
        _insert_queue_item(session, status="conflicted", payload={"numero_lot": "LOT-002"})

        result = _call_resolve(session, resolution="merge", merged_data={"superficie": 300.0, "notes": "merged"})

        assert result["status"] == "resolved"
        assert result["resolution"] == "merge"

        row = session.execute(
            text(
                "SELECT numero_lot, superficie, notes FROM foncier_lots WHERE id = :id"
            ),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["numero_lot"] == "LOT-001"
        assert float(row["superficie"]) == 300.0
        assert row["notes"] == "merged"


def test_resolve_merge_without_merged_data_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session)
        _insert_queue_item(session)

        with pytest.raises(HTTPException) as exc:
            _call_resolve(session, resolution="merge", merged_data=None)
        assert exc.value.status_code == 400
        assert "merged_data" in exc.value.detail


def test_resolve_not_found_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        with pytest.raises(HTTPException) as exc:
            _call_resolve(session, queue_item_id=UUID("00000000-0000-0000-0000-000000000000"), resolution="local")
        assert exc.value.status_code == 404


def test_resolve_already_resolved_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session)
        _insert_queue_item(session, status="resolved", resolution="server")

        with pytest.raises(HTTPException) as exc:
            _call_resolve(
                session,
                resolution="local",
                current_user={"id": str(USER_ID), "role": "gestionnaire"},
            )
        assert exc.value.status_code == 409


def test_resolve_unsupported_entity_type_raises():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_queue_item(session, entity_type="village", entity_id="village-1")
        with pytest.raises(HTTPException) as exc:
            _call_resolve(session, resolution="local")
        assert exc.value.status_code == 400
        assert "village" in exc.value.detail


def test_resolve_local_on_missing_lot_raises_404():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_queue_item(session, entity_id="00000000-0000-0000-0000-000000000000")
        with pytest.raises(HTTPException) as exc:
            _call_resolve(session, resolution="local")
        assert exc.value.status_code == 404


# ---------------------------------------------------------------- allowlist

def test_allowlist_contains_expected_fields():
    expected = {
        "numero_lot", "reference", "superficie", "prix_catalogue", "statut",
        "proprietaire_client_id", "proprietaire_nom", "proprietaire_prenom",
        "gps_lat", "gps_lng", "gps_precision", "gps_bornage",
        "chef_village", "arrete_prefectoral", "arrete_date",
        "publier_sur_vitrine", "date_cession", "prix_cession", "notes",
        "client_updated_at", "last_modified_device_id",
    }
    assert _ALLOWED_LOT_FIELDS == expected
    # No dangerous fields (id, row_version, created_at, deleted_at)
    dangerous = {"id", "row_version", "created_at", "updated_at", "deleted_at", "deleted_by"}
    assert not (_ALLOWED_LOT_FIELDS & dangerous)


# ---------------------------------------------------------------- sécurité résolution

def test_resolve_territorial_403():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        vid = _insert_village(session)
        lid = _insert_lotissement(session, village_id=vid)
        iid = _insert_ilot(session, lotissement_id=lid)
        _insert_lot(session, lot_id=LOT_ID, ilot_id=str(iid))
        _insert_queue_item(session, lot_id=LOT_ID)
        # Aucun UserVillageAccess pour USER_ID sur ce village → refus territorial.

        with pytest.raises(HTTPException) as exc:
            _call_resolve(
                session,
                resolution="local",
                current_user={"id": str(USER_ID), "role": "gestionnaire"},
            )
        assert exc.value.status_code == 403
        assert "territoriale" in exc.value.detail

        # Rien n'a été modifié : item non résolu, lot inchangé.
        q = session.execute(
            text("SELECT status FROM foncier_sync_queue WHERE id = :id"),
            {"id": str(QUEUE_ITEM_ID)},
        ).mappings().first()
        assert q["status"] == "conflicted"


def test_resolve_version_mismatch_409():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, row_version=1)
        _insert_queue_item(session)

        with pytest.raises(HTTPException) as exc:
            _call_resolve(session, resolution="local", expected_row_version=2)
        assert exc.value.status_code == 409
        assert "version" in exc.value.detail

        row = session.execute(
            text("SELECT row_version FROM foncier_lots WHERE id = :id"),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["row_version"] == 1
        q = session.execute(
            text("SELECT status FROM foncier_sync_queue WHERE id = :id"),
            {"id": str(QUEUE_ITEM_ID)},
        ).mappings().first()
        assert q["status"] == "conflicted"


def test_resolve_version_match():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session, row_version=1, numero_lot="LOT-001")
        _insert_queue_item(session, payload={"numero_lot": "LOT-002"})

        result = _call_resolve(session, resolution="local", expected_row_version=1)
        assert result["status"] == "resolved"
        assert result["resolution"] == "local"

        row = session.execute(
            text("SELECT numero_lot, row_version FROM foncier_lots WHERE id = :id"),
            {"id": str(LOT_ID)},
        ).mappings().first()
        assert row["numero_lot"] == "LOT-002"
        assert row["row_version"] == 2


def test_apply_payload_invalid_field_422():
    SessionLocal = _make_session()
    with SessionLocal() as session:
        _insert_lot(session)
        item = SyncQueueItem(
            id=str(QUEUE_ITEM_ID),
            entity_type="lot",
            entity_id=str(LOT_ID),
            op="update",
            payload={"statut": "invalide"},
        )
        with pytest.raises(HTTPException) as exc:
            _apply_payload(session, item)
        assert exc.value.status_code == 422
        assert "statut" in exc.value.detail


@pytest.mark.parametrize("value", [0, -1, "nan", "inf"])
def test_superficie_rejects_non_positive_or_non_finite_values(value):
    with pytest.raises(HTTPException) as exc:
        _validate_lot_field("superficie", value)
    assert exc.value.status_code == 422
