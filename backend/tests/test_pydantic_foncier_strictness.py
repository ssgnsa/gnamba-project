"""Strict nullability contracts for Foncier write schemas."""

import json

import pytest
from pydantic import ValidationError

from app.schemas.foncier import (
    IlotCreate,
    IlotUpdate,
    LotCreate,
    LotissementCreate,
    LotissementUpdate,
    LotUpdate,
    VillageCreate,
    VillageUpdate,
)


@pytest.mark.parametrize(
    "payload",
    [
        {"nom": None},
        {"code": None},
        {"primary_color": None},
        {"secondary_color": None},
        {"layout_preference": None},
        {"config_jsonb": None},
        {"actif": None},
    ],
)
def test_village_update_rejects_explicit_null_for_not_null_fields(payload):
    with pytest.raises(ValidationError):
        VillageUpdate(**payload)


def test_village_update_accepts_non_null_and_omission():
    assert VillageUpdate(nom="Village")
    omitted = VillageUpdate()
    assert omitted
    assert not omitted.code
    assert omitted.model_fields_set == set()
    assert omitted.model_dump(exclude_unset=True) == {}
    schema = VillageUpdate.model_json_schema()
    for field in (
        "nom", "code", "primary_color", "secondary_color",
        "layout_preference", "config_jsonb", "actif",
    ):
        assert "anyOf" not in schema["properties"][field]


@pytest.mark.parametrize(
    "field",
    [
        "region", "departement", "commune", "chef_nom", "chef_telephone",
        "chef_email", "arrete_prefectoral", "arrete_date", "lieu_signature",
        "nom_signataire",
    ],
)
def test_village_update_accepts_null_for_nullable_fields(field):
    assert getattr(VillageUpdate(**{field: None}), field) is None


@pytest.mark.parametrize(
    "field",
    ["numero_lot", "superficie", "statut", "gps_bornage", "publier_sur_vitrine"],
)
def test_lot_update_rejects_explicit_null_for_not_null_fields(field):
    with pytest.raises(ValidationError):
        LotUpdate(**{field: None})


@pytest.mark.parametrize("field", ["prix_catalogue", "prix_cession"])
def test_lot_update_accepts_null_for_nullable_prices(field):
    assert getattr(LotUpdate(**{field: None}), field) is None
    schema = LotUpdate.model_json_schema()
    assert "null" in json.dumps(schema["properties"][field])
    assert "null" in json.dumps(schema["properties"]["proprietaire_nom"])


@pytest.mark.parametrize(
    "field",
    [
        "proprietaire_client_id", "proprietaire_nom", "proprietaire_prenom",
        "proprietaire_naissance_date", "proprietaire_naissance_lieu",
        "proprietaire_cni_numero", "proprietaire_cni_date", "proprietaire_cni_lieu",
        "proprietaire_profession", "proprietaire_telephone", "proprietaire_email",
        "gps_lat", "gps_lng", "gps_precision", "chef_village",
        "arrete_prefectoral", "arrete_date", "date_cession", "notes",
    ],
)
def test_lot_update_accepts_null_for_other_nullable_fields(field):
    assert getattr(LotUpdate(**{field: None}), field) is None


def test_lot_update_accepts_total_omission():
    omitted = LotUpdate()
    assert omitted
    assert not omitted.numero_lot
    assert omitted.model_fields_set == set()
    assert omitted.model_dump(exclude_unset=True) == {}
    schema = LotUpdate.model_json_schema()
    for field in (
        "numero_lot", "superficie", "statut", "gps_bornage",
        "publier_sur_vitrine",
    ):
        assert "anyOf" not in json.dumps(schema["properties"][field])


@pytest.mark.parametrize("field", ["row_version", "reference", "code_barre"])
def test_lot_update_rejects_service_managed_fields(field):
    with pytest.raises(ValidationError):
        LotUpdate(**{field: None})


@pytest.mark.parametrize(
    ("schema", "payload"),
    [
        (LotCreate, {"numero_lot": "L-1", "superficie": 100, "statut": None}),
        (LotCreate, {"numero_lot": "L-1", "superficie": 100, "gps_bornage": None}),
        (LotCreate, {"numero_lot": "L-1", "superficie": 100, "publier_sur_vitrine": None}),
        (LotCreate, {"numero_lot": None, "superficie": 100}),
        (LotCreate, {"numero_lot": "L-1", "superficie": None}),
        (VillageCreate, {"nom": None, "code": "VG"}),
        (VillageCreate, {"nom": "Village", "code": None}),
        (VillageCreate, {"nom": "Village", "code": "VG", "primary_color": None}),
        (VillageCreate, {"nom": "Village", "code": "VG", "secondary_color": None}),
        (VillageCreate, {"nom": "Village", "code": "VG", "layout_preference": None}),
        (VillageCreate, {"nom": "Village", "code": "VG", "config_jsonb": None}),
        (VillageCreate, {"nom": "Village", "code": "VG", "actif": None}),
    ],
)
def test_create_rejects_explicit_null_for_not_null_defaults(schema, payload):
    with pytest.raises(ValidationError):
        schema(**payload)


def test_lot_create_requires_business_fields_but_uses_model_defaults():
    with pytest.raises(ValidationError):
        LotCreate()

    lot = LotCreate(numero_lot="L-1", superficie=100)
    assert lot.statut == "actif"
    assert lot.gps_bornage == {}
    assert lot.publier_sur_vitrine is False


def test_lot_create_accepts_null_for_nullable_price_fields():
    lot = LotCreate(
        numero_lot="L-1",
        superficie=100,
        prix_catalogue=None,
        prix_cession=None,
    )
    assert lot.prix_catalogue is None
    assert lot.prix_cession is None


def test_village_create_accepts_defaulted_fields_when_omitted():
    village = VillageCreate(nom="Village", code="VG")
    assert village.primary_color == "#1e3a5f"
    assert village.secondary_color == "#d4a843"
    assert village.layout_preference == "standard"
    assert village.config_jsonb == {}
    assert village.actif is True


@pytest.mark.parametrize(
    ("schema", "payload"),
    [
        (LotissementUpdate, {"nom": None}),
        (IlotUpdate, {"numero": None}),
    ],
)
def test_hierarchy_updates_reject_null_for_not_null_fields(schema, payload):
    with pytest.raises(ValidationError):
        schema(**payload)


def test_hierarchy_updates_accept_omission_and_nullable_fields():
    lotissement = LotissementUpdate()
    assert lotissement
    assert not lotissement.nom
    assert lotissement.model_dump(exclude_unset=True) == {}
    assert LotissementUpdate(code=None, superficie_totale=None)
    ilot = IlotUpdate()
    assert ilot
    assert not ilot.numero
    assert ilot.model_dump(exclude_unset=True) == {}
    assert IlotUpdate(description=None, superficie_totale=None)


def test_nested_create_schemas_do_not_expose_parent_ids_in_body_contract():
    assert "village_id" not in LotissementCreate.model_fields
    assert "lotissement_id" not in IlotCreate.model_fields
    assert "ilot_id" not in LotCreate.model_fields
