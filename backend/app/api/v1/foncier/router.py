# Foncier API Routes - FastAPI
# Endpoints REST pour le module Foncier

import csv
import io
import math
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import bindparam, text
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db, SessionLocal
from app.api.deps import get_current_user, require_permission
from app.services.foncier import (
    get_village_service, get_lotissement_service, get_ilot_service,
    get_lot_service, get_attestation_service, get_audit_service,
    get_user_access_service
)
from app.models.foncier import (
    FoncierAttestation, FoncierLot, FoncierIlot,
    FoncierLotissement, FoncierVillage, FoncierAttestationTemoin,
    SyncQueueItem, ActivityLog,
)
from app.schemas.foncier import (
    VillageCreate, VillageUpdate, VillageResponse, VillageWithStats, VillageStats,
    LotissementCreate, LotissementUpdate, LotissementResponse,
    IlotCreate, IlotUpdate, IlotResponse,
    LotCreate, LotUpdate, LotResponse, LotSearchParams, LotArchiveRequest,
    AttestationCreate, AttestationUpdate, AttestationResponse, AttestationRevokeRequest, AttestationSignRequest,
    AttestationSubmitRequest, AttestationValidateRequest, AttestationScanRequest,
    AttestationPrintRequest, AttestationDeliverRequest,
    TemoinCreate, TemoinResponse, DuplicateCheckParams,
    AttestationVerificationResponse, PaginatedResponse, PaginatedAttestationResponse,
    ActivityLogResponse, AuditSearchParams, TimelineResponse,
    SyncStatusResponse, SyncQueueItem as SyncQueueItemSchema, ConflictResolutionRequest
)

router = APIRouter(
    prefix="/api/v1/foncier",
    tags=["foncier"],
    dependencies=[Depends(require_permission("foncier", "read"))],
)

public_router = APIRouter(
    prefix="/api/v1/foncier",
    tags=["foncier-public"],
)

# ============================================
# DEPENDENCY - USER ID
# ============================================

def get_user_id(current_user: dict = Depends(get_current_user)) -> str:
    user_id = current_user.get("id") or current_user.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Utilisateur non authentifié")
    return user_id

def get_device_id(current_user: dict = Depends(get_current_user)) -> str:
    return current_user.get("device_id", "web")


def _record_foncier_audit_event(
    db: Session,
    *,
    action: str,
    user_id: UUID | str,
    current_user: dict,
    metadata: dict[str, Any],
) -> None:
    """Persist the actor, filters, and outcome of a bulk operation."""
    db.add(
        ActivityLog(
            entity_type="foncier_audit",
            entity_id=str(uuid4()),
            action=action,
            action_category="audit",
            user_id=str(user_id),
            user_role=current_user.get("role"),
            user_name=current_user.get("full_name"),
            log_metadata=metadata,
        )
    )
    db.commit()


def _require_village_scope(
    db: Session,
    village_id: UUID,
    user_id: UUID,
    user_role: str | None,
    required_level: str = "lecteur",
) -> None:
    service = get_village_service(db)
    if not service.has_village_access(user_id, village_id, user_role, required_level):
        raise HTTPException(status_code=404, detail="Village introuvable")


def _authorized_lotissement(
    db: Session,
    lotissement_id: UUID,
    user_id: UUID,
    user_role: str | None,
    required_level: str = "lecteur",
) -> FoncierLotissement:
    lotissement = db.query(FoncierLotissement).filter(
        FoncierLotissement.id == lotissement_id
    ).first()
    if not lotissement:
        raise HTTPException(status_code=404, detail="Lotissement introuvable")
    _require_village_scope(db, lotissement.village_id, user_id, user_role, required_level)
    return lotissement


def _authorized_ilot(
    db: Session,
    ilot_id: UUID,
    user_id: UUID,
    user_role: str | None,
    required_level: str = "lecteur",
) -> FoncierIlot:
    ilot = db.query(FoncierIlot).filter(FoncierIlot.id == ilot_id).first()
    if not ilot:
        raise HTTPException(status_code=404, detail="Îlot introuvable")
    _authorized_lotissement(db, ilot.lotissement_id, user_id, user_role, required_level)
    return ilot

# ============================================
# VILLAGES
# ============================================

@router.post(
    "/villages",
    response_model=VillageResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("foncier", "create"))],
)
def create_village(
    data: VillageCreate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    # La création n'a pas de village cible sur lequel appliquer UserVillageAccess.
    # Elle est donc réservée à l'administrateur global; les accès territoriaux
    # individuels servent ensuite à borner les lectures et mutations.
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Création de village réservée à l'administrateur")
    service = get_village_service(db)
    try:
        return service.create(data, user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/villages", response_model=List[VillageResponse])
def list_villages(
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    params = LotSearchParams(search=search, limit=limit, offset=offset)
    items, _ = service.search(params, user_id, current_user.get("role"))
    return items

@router.get("/villages/with-stats", response_model=List[VillageWithStats])
def list_villages_with_stats(
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    return service.get_all_with_stats(user_id, current_user.get("role"))

@router.get("/villages/{village_id:uuid}", response_model=VillageResponse)
def get_village(
    village_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    village = service.get(village_id, user_id, current_user.get("role"))
    if not village:
        raise HTTPException(status_code=404, detail="Village introuvable")
    return village

@router.get("/villages/{village_id}/with-stats", response_model=VillageWithStats)
def get_village_with_stats(
    village_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    result = service.get_with_stats(village_id, user_id, current_user.get("role"))
    if not result:
        raise HTTPException(status_code=404, detail="Village introuvable")
    return result

@router.patch("/villages/{village_id}", response_model=VillageResponse)
def update_village(
    village_id: UUID,
    data: VillageUpdate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    try:
        village = service.update(village_id, data, user_id, current_user.get("role"))
        if not village:
            raise HTTPException(status_code=404, detail="Village introuvable")
        return village
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/villages/{village_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_village(
    village_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    if not service.delete(village_id, user_id, current_user.get("role")):
        raise HTTPException(status_code=404, detail="Village introuvable")

# ============================================
# LOTISSEMENTS
# ============================================

@router.post("/villages/{village_id}/lotissements", response_model=LotissementResponse, status_code=status.HTTP_201_CREATED)
def create_lotissement(
    village_id: UUID,
    data: LotissementCreate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _require_village_scope(
        db, village_id, user_id, current_user.get("role"), "agent"
    )
    service = get_lotissement_service(db)
    try:
        return service.create(village_id, data, user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/villages/{village_id}/lotissements", response_model=List[LotissementResponse])
def list_lotissements(
    village_id: UUID,
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _require_village_scope(
        db, village_id, user_id, current_user.get("role"), "lecteur"
    )
    service = get_lotissement_service(db)
    params = LotSearchParams(search=search, limit=limit, offset=offset)
    items, _ = service.search(village_id, params)
    return items

@router.get("/lotissements/{lotissement_id}", response_model=LotissementResponse)
def get_lotissement(
    lotissement_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_lotissement(db, lotissement_id, user_id, current_user.get("role"))
    service = get_lotissement_service(db)
    lotissement = service.repo.get(lotissement_id)
    if not lotissement:
        raise HTTPException(status_code=404, detail="Lotissement introuvable")
    return lotissement

@router.patch("/lotissements/{lotissement_id}", response_model=LotissementResponse)
def update_lotissement(
    lotissement_id: UUID,
    data: LotissementUpdate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_lotissement(
        db, lotissement_id, user_id, current_user.get("role"), "agent"
    )
    service = get_lotissement_service(db)
    try:
        lotissement = service.update(lotissement_id, data, user_id)
        if not lotissement:
            raise HTTPException(status_code=404, detail="Lotissement introuvable")
        return lotissement
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/lotissements/{lotissement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lotissement(
    lotissement_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_lotissement(
        db, lotissement_id, user_id, current_user.get("role"), "gestionnaire"
    )
    service = get_lotissement_service(db)
    if not service.repo.get(lotissement_id):
        raise HTTPException(status_code=404, detail="Lotissement introuvable")
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Suppression physique désactivée; règle d'archivage à valider.",
    )

# ============================================
# ÎLOTS
# ============================================

@router.post("/lotissements/{lotissement_id}/ilots", response_model=IlotResponse, status_code=status.HTTP_201_CREATED)
def create_ilot(
    lotissement_id: UUID,
    data: IlotCreate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_lotissement(
        db, lotissement_id, user_id, current_user.get("role"), "agent"
    )
    service = get_ilot_service(db)
    try:
        return service.create(lotissement_id, data, user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/lotissements/{lotissement_id}/ilots", response_model=List[IlotResponse])
def list_ilots(
    lotissement_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_lotissement(db, lotissement_id, user_id, current_user.get("role"))
    service = get_ilot_service(db)
    return service.get_by_lotissement(lotissement_id)

@router.get("/ilots/{ilot_id}", response_model=IlotResponse)
def get_ilot(
    ilot_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_ilot(db, ilot_id, user_id, current_user.get("role"))
    service = get_ilot_service(db)
    ilot = service.repo.get(ilot_id)
    if not ilot:
        raise HTTPException(status_code=404, detail="Îlot introuvable")
    return ilot

@router.patch("/ilots/{ilot_id}", response_model=IlotResponse)
def update_ilot(
    ilot_id: UUID,
    data: IlotUpdate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_ilot(
        db, ilot_id, user_id, current_user.get("role"), "agent"
    )
    service = get_ilot_service(db)
    try:
        ilot = service.update(ilot_id, data, user_id)
        if not ilot:
            raise HTTPException(status_code=404, detail="Îlot introuvable")
        return ilot
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/ilots/{ilot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ilot(
    ilot_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    _authorized_ilot(db, ilot_id, user_id, current_user.get("role"), "gestionnaire")
    service = get_ilot_service(db)
    if not service.repo.get(ilot_id):
        raise HTTPException(status_code=404, detail="Îlot introuvable")
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Suppression physique désactivée; règle d'archivage à valider.",
    )

# ============================================
# LOTS
# ============================================

@router.post("/ilots/{ilot_id}/lots", response_model=LotResponse, status_code=status.HTTP_201_CREATED)
def create_lot(
    ilot_id: UUID,
    data: LotCreate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    device_id: str = Depends(get_device_id)
):
    service = get_lot_service(db)
    try:
        return service.create(ilot_id, data, user_id, device_id)
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Ce numéro de lot existe déjà dans cet îlot")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/ilots/{ilot_id}/lots", response_model=PaginatedResponse)
def list_lots_by_ilot(
    ilot_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    service = get_lot_service(db)
    params = LotSearchParams(ilot_id=ilot_id, limit=page_size, offset=(page - 1) * page_size)
    items, total = service.search(params)
    items_pydantic = [LotResponse.model_validate(item, from_attributes=True) for item in items]
    return PaginatedResponse(
        items=items_pydantic,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )

@router.get("/lots", response_model=PaginatedResponse)
def search_lots(
    search: Optional[str] = None,
    statut: Optional[str] = None,
    village: Optional[str] = None,
    lotissement: Optional[str] = None,
    village_id: Optional[UUID] = None,
    lotissement_id: Optional[UUID] = None,
    ilot_id: Optional[UUID] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    limit: Optional[int] = Query(None, ge=1, le=200),
    include_archived: bool = False,
    sort: str = "created_at",
    dir: str = "desc",
    db: Session = Depends(get_db)
):
    service = get_lot_service(db)
    effective_page_size = limit or page_size
    params = LotSearchParams(
        search=search, statut=statut, village=village, lotissement=lotissement,
        sort=sort, dir=dir, include_archived=include_archived,
        village_id=village_id, lotissement_id=lotissement_id, ilot_id=ilot_id,
        limit=effective_page_size, offset=(page - 1) * effective_page_size
    )
    items, total = service.search(params)
    items_pydantic = [LotResponse.model_validate(item, from_attributes=True) for item in items]
    return PaginatedResponse(
        items=items_pydantic,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )

@router.get("/lots/{lot_id:uuid}", response_model=LotResponse)
def get_lot(lot_id: UUID, db: Session = Depends(get_db)):
    service = get_lot_service(db)
    lot = service.get_with_hierarchy(lot_id)
    if not lot:
        raise HTTPException(status_code=404, detail="Lot introuvable")
    return lot

@router.patch("/lots/{lot_id}", response_model=LotResponse)
def update_lot(
    lot_id: UUID,
    data: LotUpdate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    device_id: str = Depends(get_device_id)
):
    service = get_lot_service(db)
    try:
        lot = service.update(lot_id, data, user_id, device_id)
        if not lot:
            raise HTTPException(status_code=404, detail="Lot introuvable")
        return lot
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Ce numéro de lot existe déjà dans cet îlot")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/lots/{lot_id}/archive", response_model=LotResponse)
def archive_lot(
    lot_id: UUID,
    data: LotArchiveRequest = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id)
):
    if data is None:
        data = LotArchiveRequest()
    service = get_lot_service(db)
    lot = service.archive(lot_id, data.reason, user_id)
    if not lot:
        raise HTTPException(status_code=404, detail="Lot introuvable ou déjà archivé")
    return lot

@router.post("/lots/{lot_id}/restore", response_model=LotResponse)
def restore_lot(
    lot_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id)
):
    service = get_lot_service(db)
    lot = service.restore(lot_id, user_id)
    if not lot:
        raise HTTPException(status_code=404, detail="Lot introuvable ou non archivé")
    return lot

@router.post("/lots/check-duplicate")
def check_duplicate(params: DuplicateCheckParams, db: Session = Depends(get_db)):
    service = get_lot_service(db)
    duplicates = service.check_duplicate(params)
    return {"duplicates": duplicates, "is_duplicate": len(duplicates) > 0}

@router.get("/lots/exists")
def check_lot_exists(
    reference: Optional[str] = None,
    numero_lot: Optional[str] = None,
    ilot_id: Optional[UUID] = None,
    db: Session = Depends(get_db)
):
    query = db.query(FoncierLot).filter(FoncierLot.deleted_at.is_(None))
    if reference:
        query = query.filter(FoncierLot.reference == reference)
    if numero_lot:
        query = query.filter(FoncierLot.numero_lot == numero_lot)
    if ilot_id:
        query = query.filter(FoncierLot.ilot_id == ilot_id)

    lot = query.first()
    if lot:
        return {"exists": True, "lot_id": str(lot.id), "reference": lot.reference, "numero_lot": lot.numero_lot}
    return {"exists": False}

@router.post(
    "/ilots/{ilot_id}/lots/import",
    dependencies=[Depends(require_permission("foncier", "import"))],
)
async def import_lots(
    ilot_id: UUID,
    file: UploadFile = File(...),
    skip_header: bool = Form(True),
    delimiter: str = Form(","),
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
    device_id: str = Depends(get_device_id)
):
    """Import lots from CSV with territorial security check.

    Seules les colonnes canoniques sont acceptées (numero_lot, reference,
    superficie, prix_catalogue, statut, ilot_id). Toute colonne inconnue est rejetée
    (400). Les doublons de numero_lot (intra-fichier ou en base) sont refusés
    (400). Les cellules sont neutralisées contre l'injection de formules.
    """
    ilot_service = get_ilot_service(db)
    ilot = ilot_service.repo.get(ilot_id)
    if not ilot:
        raise HTTPException(404, "Îlot introuvable")

    lotissement = get_lotissement_service(db).repo.get(ilot.lotissement_id)
    if not lotissement:
        raise HTTPException(404, "Lotissement introuvable")

    access_service = get_user_access_service(db)
    if not access_service.check_access(user_id, lotissement.village_id, "agent", user_role=current_user.get("role")):
        raise HTTPException(403, "Accès refusé : vous n'avez pas les droits sur ce village")

    try:
        content = await file.read()
        decoded = content.decode('utf-8-sig')
    except Exception as e:
        raise HTTPException(400, f"Erreur de lecture du fichier : {str(e)}")

    delim = delimiter or _detect_delimiter(decoded)

    try:
        reader = csv.reader(io.StringIO(decoded), delimiter=delim)
        rows = list(reader)
    except Exception as e:
        raise HTTPException(400, f"Erreur de lecture du CSV : {str(e)}")

    if not rows:
        return {"status": "success", "imported": 0, "errors": []}

    header = [h.strip() for h in rows[0]]
    unknown = [c for c in header if c and c not in _CSV_CANONICAL_COLUMNS]
    if unknown:
        raise HTTPException(400, f"Colonnes CSV inconnues : {', '.join(unknown)}")

    missing = _CSV_REQUIRED_COLUMNS - set(header)
    if missing:
        raise HTTPException(400, f"Colonnes requises manquantes : {', '.join(sorted(missing))}")

    col_index = {name: i for i, name in enumerate(header) if name}

    lot_service = get_lot_service(db)
    success_count = 0
    errors = []
    seen_numero = set()

    # Numéros déjà présents en base pour cet îlot (hors archivés).
    existing = db.query(FoncierLot.numero_lot).filter(
        FoncierLot.ilot_id == ilot_id,
        FoncierLot.deleted_at.is_(None),
    ).all()
    existing_numero = {row[0] for row in existing}

    for i, row in enumerate(rows[1:], start=2):
        if not row or all(not cell.strip() for cell in row):
            continue  # ligne vide ignorée

        def get(col: str) -> Optional[str]:
            idx = col_index.get(col)
            if idx is None or idx >= len(row):
                return None
            return row[idx].strip() or None

        try:
            numero_lot = get("numero_lot")
            if not numero_lot:
                raise ValueError("Le numéro de lot est manquant")

            # Doublon intra-fichier
            if numero_lot in seen_numero:
                raise ValueError(f"Doublon de numero_lot '{numero_lot}' dans le fichier")
            seen_numero.add(numero_lot)

            # Doublon en base sur cet îlot
            if numero_lot in existing_numero:
                raise ValueError(f"Le lot numéro '{numero_lot}' existe déjà dans cet îlot")

            superficie_s = get("superficie")
            if not superficie_s:
                raise ValueError("La superficie est requise")
            try:
                superficie = float(superficie_s.replace(",", "."))
            except ValueError:
                raise ValueError(f"Superficie invalide : {superficie_s}")
            if superficie <= 0:
                raise ValueError("La superficie doit être positive")

            prix_catalogue_s = get("prix_catalogue")
            prix_catalogue = None
            if prix_catalogue_s is not None:
                try:
                    prix_catalogue = float(prix_catalogue_s.replace(",", "."))
                except ValueError:
                    raise ValueError(f"Prix catalogue invalide : {prix_catalogue_s}")
                if prix_catalogue < 0:
                    raise ValueError("Le prix ne peut être négatif")

            statut = get("statut") or "actif"
            if statut not in ("actif", "vendu", "litige", "reserve", "annule", "archive"):
                raise ValueError(f"Statut invalide : {statut}")

            reference = get("reference")

            lot_data = LotCreate(
                numero_lot=numero_lot,
                reference=reference,
                superficie=superficie,
                prix_catalogue=prix_catalogue,
                statut=statut,
            )
            lot_service.create(ilot_id, lot_data, user_id, device_id)
            success_count += 1
        except Exception as e:
            errors.append(f"Ligne {i} ({row[0] if row else 'inconnu'}) : {str(e)}")

    _record_foncier_audit_event(
        db,
        action="import_csv",
        user_id=user_id,
        current_user=current_user,
        metadata={
            "ilot_id": str(ilot_id),
            "village_id": str(lotissement.village_id),
            "imported": success_count,
            "error_count": len(errors),
        },
    )

    return {
        "status": "success" if not errors else "partial_success",
        "imported": success_count,
        "errors": errors
    }

@router.post(
    "/lots/export",
    dependencies=[Depends(require_permission("foncier", "export"))],
)
def export_lots(
    village_id: Optional[UUID] = None,
    statut: Optional[str] = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user)
):
    """Export lots to CSV with territorial scoping.

    Colonnes canoniques (Arbitrage 1 — Option A) :
    numero_lot, reference, superficie, prix_catalogue, statut, ilot_id.
    Toutes les cellules sont neutralisées contre l'injection de formules.
    """
    access_service = get_user_access_service(db)
    user_role = current_user.get("role")

    if village_id:
        if not access_service.check_access(user_id, village_id, "lecteur", user_role=user_role):
            raise HTTPException(403, "Accès refusé à ce village")
        village_ids = [str(village_id)]
    else:
        if user_role == "admin":
            village_ids = None
        else:
            accesses = access_service.get_user_villages(user_id)
            village_ids = [a.village_id for a in accesses]
            if not village_ids:
                raise HTTPException(403, "Aucun village accessible")

    lot_service = get_lot_service(db)
    all_lots = []
    offset = 0
    while True:
        params = LotSearchParams(village_id=village_id, statut=statut, limit=200, offset=offset)
        batch, total = lot_service.search(params)
        all_lots.extend(batch)
        offset += len(batch)
        if offset >= total:
            break
    lots = all_lots

    if village_ids is not None:
        lots = [
            l for l in lots
            if getattr(getattr(l, 'ilot', None), 'lotissement', None)
            and getattr(l.ilot.lotissement, 'village_id', None) in village_ids
        ]

    output = io.StringIO()
    writer = csv.writer(output, delimiter=',')
    writer.writerow([_neutralize_csv_cell(c) for c in _CSV_CANONICAL_COLUMNS])

    for lot in lots:
        writer.writerow([
            _neutralize_csv_cell(lot.numero_lot),
            _neutralize_csv_cell(lot.reference),
            _neutralize_csv_cell(lot.superficie),
            _neutralize_csv_cell(lot.prix_catalogue),
            _neutralize_csv_cell(lot.statut),
            _neutralize_csv_cell(str(lot.ilot_id)),
        ])

    _record_foncier_audit_event(
        db,
        action="export_csv",
        user_id=user_id,
        current_user=current_user,
        metadata={
            "village_id": str(village_id) if village_id else None,
            "status_filter": statut,
            "row_count": len(lots),
        },
    )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=export_lots.csv"}
    )

# ============================================
# ATTESTATIONS
# ============================================

@router.post("/lots/{lot_id}/attestations", response_model=AttestationResponse, status_code=status.HTTP_201_CREATED)
def create_attestation(
    lot_id: UUID,
    data: AttestationCreate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    device_id: str = Depends(get_device_id)
):
    service = get_attestation_service(db)
    try:
        return service.create(lot_id, data, user_id, device_id)
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Une attestation active existe déjà pour cette version du lot")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/lots/{lot_id}/attestations", response_model=List[AttestationResponse])
def list_attestations_by_lot(lot_id: UUID, db: Session = Depends(get_db)):
    service = get_attestation_service(db)
    return service.get_by_lot(lot_id)

@router.get("/attestations", response_model=PaginatedAttestationResponse)
def search_attestations(
    lot_id: Optional[UUID] = None,
    statut: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    include_revoked: bool = False,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    items, total = service.search(
        lot_id=lot_id, statut=statut, limit=page_size, offset=(page - 1) * page_size,
        exclude_revoked=not include_revoked,
    )
    return PaginatedAttestationResponse(
        items=[AttestationResponse.model_validate(item, from_attributes=True) for item in items],
        total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )

@router.get("/attestations/{attestation_id}", response_model=AttestationResponse)
def get_attestation(attestation_id: UUID, db: Session = Depends(get_db)):
    service = get_attestation_service(db)
    attestation = service.get_with_relations(attestation_id)
    if not attestation:
        raise HTTPException(status_code=404, detail="Attestation introuvable")
    return attestation

@router.patch("/attestations/{attestation_id}", response_model=AttestationResponse)
def update_attestation(
    attestation_id: UUID,
    data: AttestationUpdate,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id)
):
    service = get_attestation_service(db)
    try:
        attestation = service.update_draft(attestation_id, data, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not attestation:
        raise HTTPException(status_code=409, detail="Seules les attestations brouillon peuvent être modifiées")
    return attestation

@router.post("/attestations/{attestation_id}/submit", response_model=AttestationResponse)
def submit_attestation(
    attestation_id: UUID,
    data: AttestationSubmitRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    actor_name = (current_user.get("full_name") or "").strip()
    if not actor_name:
        raise HTTPException(status_code=400, detail="Le profil utilisateur doit avoir un nom")
    attestation = service.submit(attestation_id, data.model_copy(update={"agent_nom": actor_name}), user_id)
    if not attestation:
        raise HTTPException(status_code=400, detail="Attestation introuvable ou ne peut pas être soumise")
    return attestation

@router.post("/attestations/{attestation_id}/validate", response_model=AttestationResponse, dependencies=[Depends(require_permission("foncier", "validate"))])
def validate_attestation(
    attestation_id: UUID,
    data: AttestationValidateRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    actor_name = (current_user.get("full_name") or "").strip()
    if not actor_name:
        raise HTTPException(status_code=400, detail="Le profil utilisateur doit avoir un nom")
    attestation = service.validate(
        attestation_id, data.model_copy(update={"chef_nom": actor_name}),
        user_id, user_role=current_user.get("role"),
    )
    if not attestation:
        raise HTTPException(status_code=400, detail="Attestation introuvable ou ne peut pas être validée")
    return attestation

@router.post("/attestations/{attestation_id}/scan", response_model=AttestationResponse, dependencies=[Depends(require_permission("foncier", "archive"))])
def scan_attestation(
    attestation_id: UUID,
    data: AttestationScanRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    attestation = service.scan(attestation_id, data, user_id, user_role=current_user.get("role"))
    if not attestation:
        raise HTTPException(status_code=400, detail="Attestation introuvable ou ne peut pas être archivée")
    return attestation

@router.post(
    "/attestations/{attestation_id}/print",
    dependencies=[Depends(require_permission("foncier", "pdf.generate"))],
)
def print_attestation(
    attestation_id: UUID,
    data: AttestationPrintRequest = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    attestation_record = service.repo.get(attestation_id)
    if not attestation_record:
        raise HTTPException(status_code=404, detail="Attestation introuvable")
    hierarchy = service.lot_repo.get_with_hierarchy(attestation_record.lot_id)
    village_id = hierarchy.get("village_id") if hierarchy else None
    if not village_id or not service.access_service.check_access(
        user_id, village_id, "lecteur", user_role=current_user.get("role")
    ):
        raise HTTPException(status_code=403, detail="Accès refusé : hors de votre zone territoriale")
    if data is None:
        data = AttestationPrintRequest()
    attestation = service.print(attestation_id, data.raison, user_id)
    if not attestation:
        raise HTTPException(status_code=409, detail="L'attestation doit être validée avant impression")
    return attestation

@router.post("/attestations/{attestation_id}/deliver", dependencies=[Depends(require_permission("foncier", "deliver"))])
def deliver_attestation(
    attestation_id: UUID,
    data: AttestationDeliverRequest = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    if data is None:
        data = AttestationDeliverRequest()
    service = get_attestation_service(db)
    attestation = service.deliver(attestation_id, data.raison, user_id, user_role=current_user.get("role"))
    if not attestation:
        raise HTTPException(status_code=409, detail="Délivrance refusée: scan signé manquant ou attestation non archivée")
    return attestation

@router.post("/attestations/{attestation_id}/revoke", response_model=AttestationResponse, dependencies=[Depends(require_permission("foncier", "revoke"))])
def revoke_attestation(
    attestation_id: UUID,
    data: AttestationRevokeRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_attestation_service(db)
    attestation = service.revoke(attestation_id, data.reason.strip(), user_id, user_role=current_user.get("role"))
    if not attestation:
        raise HTTPException(status_code=400, detail="Attestation introuvable ou ne peut pas être révoquée")
    return attestation

# 🚨 CORRECTION SECURITE P1 : sign_attestation
@router.post("/attestations/{attestation_id}/sign")
def sign_attestation(
    attestation_id: UUID,
    data: AttestationSignRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    """Enregistre une signature uniquement après soumission ou validation."""
    service = get_attestation_service(db)
    attestation = service.repo.get(attestation_id)
    if not attestation:
        raise HTTPException(status_code=404, detail="Attestation introuvable")

    lot_hierarchy = service.lot_repo.get_with_hierarchy(attestation.lot_id)
    village_id = lot_hierarchy.get("village_id") if lot_hierarchy else None

    if not village_id or not service.access_service.check_access(
        user_id, village_id, "agent", user_role=current_user.get("role")
    ):
        raise HTTPException(status_code=403, detail="Accès refusé : hors de votre zone territoriale")

    attestation = service.sign(attestation_id, data.signature, user_id)
    if not attestation:
        raise HTTPException(status_code=409, detail="L’attestation doit être soumise ou validée avant signature")
    return attestation

@router.post(
    "/attestations/{attestation_id}/generate-pdf",
    dependencies=[Depends(require_permission("foncier", "pdf.generate"))],
)
def generate_attestation_pdf(
    attestation_id: UUID,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user)
):
    from app.services.attestation_pdf import PDFDependencyError, render_attestation_pdf
    service = get_attestation_service(db)
    attestation = service.repo.get(attestation_id)
    if not attestation:
        raise HTTPException(404, "Attestation introuvable")

    # Révocation : refus de générer un PDF pour une attestation révoquée (409).
    if attestation.statut == "revoque":
        raise HTTPException(409, "Impossible de générer un PDF pour une attestation révoquée")

    lot = db.query(FoncierLot).filter_by(id=attestation.lot_id).first()
    ilot = db.query(FoncierIlot).filter_by(id=lot.ilot_id).first() if lot.ilot_id else None
    lotissement = db.query(FoncierLotissement).filter_by(id=ilot.lotissement_id).first() if ilot else None

    if not lotissement:
        raise HTTPException(500, "Impossible de trouver le village associé")

    access_service = get_user_access_service(db)
    if not access_service.check_access(user_id, lotissement.village_id, "lecteur", user_role=current_user.get("role")):
        raise HTTPException(403, "Accès refusé : hors de votre zone territoriale")

    village = db.query(FoncierVillage).filter_by(id=lotissement.village_id).first()
    temoins = db.query(FoncierAttestationTemoin).filter_by(attestation_id=attestation.id).all()
    verify_url = f"https://api.gnambaservices.ci/api/v1/foncier/attestations/verify/{attestation.reference}"

    try:
        pdf_bytes = render_attestation_pdf(attestation, lot, ilot, lotissement, village, temoins, verify_url)
    except PDFDependencyError as e:
        raise HTTPException(503, f"Génération PDF indisponible : {e}")

    service.audit_pdf_generation(attestation, user_id)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="attestation-{attestation.reference}.pdf"'},
    )

@router.get(
    "/attestations/{attestation_id:uuid}/pdf",
    dependencies=[Depends(require_permission("foncier", "pdf.generate"))],
)
def download_attestation_pdf(
    attestation_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    user_id: UUID = Depends(get_user_id),
):
    from app.services.attestation_pdf import PDFDependencyError, render_attestation_pdf
    service = get_attestation_service(db)
    attestation = db.query(FoncierAttestation).filter_by(id=attestation_id).first()
    if not attestation:
        raise HTTPException(404, "Attestation introuvable")

    # Révocation : refus de générer un PDF pour une attestation révoquée (409).
    if attestation.statut == "revoque":
        raise HTTPException(409, "Impossible de générer un PDF pour une attestation révoquée")

    lot = db.query(FoncierLot).filter_by(id=attestation.lot_id).first()
    if not lot:
        raise HTTPException(404, "Lot associé introuvable")
    ilot = db.query(FoncierIlot).filter_by(id=lot.ilot_id).first() if lot.ilot_id else None
    lotissement = (
        db.query(FoncierLotissement).filter_by(id=ilot.lotissement_id).first()
        if ilot and ilot.lotissement_id
        else None
    )
    village = (
        db.query(FoncierVillage).filter_by(id=lotissement.village_id).first()
        if lotissement
        else None
    )
    if not village:
        raise HTTPException(404, "Village associé introuvable")

    access_service = get_user_access_service(db)
    if not access_service.check_access(
        user_id, village.id, "lecteur", user_role=current_user.get("role")
    ):
        raise HTTPException(403, "Accès refusé : hors de votre zone territoriale")

    temoins = db.query(FoncierAttestationTemoin).filter_by(attestation_id=attestation.id).all()
    verify_url = str(request.base_url).rstrip("/") + f"/api/v1/foncier/attestations/verify/{attestation.reference}"
    try:
        pdf_bytes = render_attestation_pdf(attestation, lot, ilot, lotissement, village, temoins, verify_url)
    except PDFDependencyError as e:
        raise HTTPException(503, f"Génération PDF indisponible : {e}")

    service.audit_pdf_generation(attestation, user_id)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="attestation-{attestation.reference}.pdf"'},
    )

# ============================================
# VÉRIFICATION PUBLIQUE
# ============================================

@public_router.get("/attestations/verify/{reference}", response_model=AttestationVerificationResponse)
def verify_attestation(reference: str, db: Session = Depends(get_db)):
    service = get_attestation_service(db)
    result = service.verify(reference)
    if not result:
        raise HTTPException(status_code=404, detail="Attestation introuvable")

    statut = result["statut"]
    expiration = result.get("date_expiration")
    if isinstance(expiration, str):
        expiration = datetime.fromisoformat(expiration)
    if expiration and expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=timezone.utc)
    maintenant = datetime.now(timezone.utc)

    authentique = (statut == "delivre" and expiration is not None and expiration > maintenant)

    return AttestationVerificationResponse(
        reference=result["reference"], statut=statut,
        date_etablissement=result.get("date_etablissement"), date_expiration=result.get("date_expiration"),
        lot={"reference": result["lot_reference"], "numero": result["numero_lot"], "superficie": result["superficie"]},
        village={"nom": result["village_nom"], "code": result["village_code"]},
        proprietaire={}, verifie_le=maintenant, authentique=authentique
    )

# ============================================
# AUDIT / HISTORIQUE
# ============================================

@router.get("/audit/timeline/{entity_type}/{entity_id}", response_model=TimelineResponse)
def get_timeline(entity_type: str, entity_id: UUID, db: Session = Depends(get_db)):
    service = get_audit_service(db)
    return service.get_timeline(entity_type, entity_id)

@router.get("/audit", response_model=PaginatedResponse)
def search_audit(
    entity_type: Optional[List[str]] = Query(None),
    entity_id: Optional[UUID] = None,
    action: Optional[str] = None,
    user_id: Optional[UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db)
):
    service = get_audit_service(db)
    params = AuditSearchParams(
        entity_type=entity_type, entity_id=entity_id, action=action, user_id=user_id,
        date_from=date_from, date_to=date_to, limit=page_size, offset=(page - 1) * page_size
    )
    items, total = service.search(params)
    items = [ActivityLogResponse.model_validate(item, from_attributes=True) for item in items]
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )

@router.post(
    "/audit/export-csv",
    dependencies=[Depends(require_permission("foncier", "audit.export"))],
)
def export_audit_csv(
    entity_type: Optional[str] = None,
    entity_id: Optional[UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") != "admin":
        raise HTTPException(403, "Accès réservé à l'administrateur")

    service = get_audit_service(db)
    items = []
    offset = 0
    total = 0
    while offset < 10000:
        params = AuditSearchParams(
            entity_type=entity_type,
            entity_id=entity_id,
            date_from=date_from,
            date_to=date_to,
            limit=500,
            offset=offset,
        )
        batch, total = service.search(params)
        if not batch:
            break
        items.extend(batch)
        offset += len(batch)
        if offset >= total:
            break

    output = io.StringIO()
    writer = csv.writer(output, delimiter=',')
    writer.writerow(["Date", "Utilisateur", "Rôle", "Action", "Entité", "ID Entité", "Détails"])
    for item in items:
        writer.writerow([
            item.created_at.strftime("%Y-%m-%d %H:%M:%S"), item.user_name, item.user_role,
            item.action, item.entity_type, item.entity_id, item.new_values
        ])

    _record_foncier_audit_event(
        db,
        action="export_audit_csv",
        user_id=current_user.get("id") or current_user.get("sub"),
        current_user=current_user,
        metadata={
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "row_count": len(items),
        },
    )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_log.csv"}
    )

@router.post(
    "/audit/export-pdf",
    dependencies=[Depends(require_permission("foncier", "audit.export"))],
)
def export_audit_pdf(
    entity_type: Optional[str] = None,
    entity_id: Optional[UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    if current_user.get("role") != "admin":
        raise HTTPException(403, "Accès réservé à l'administrateur")

    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
    except ImportError:
        raise HTTPException(501, "Module reportlab non installé sur le serveur")

    service = get_audit_service(db)
    items = []
    offset = 0
    total = 0
    while offset < 1000:
        params = AuditSearchParams(
            entity_type=entity_type,
            entity_id=entity_id,
            date_from=date_from,
            date_to=date_to,
            limit=500,
            offset=offset,
        )
        batch, total = service.search(params)
        if not batch:
            break
        items.extend(batch)
        offset += len(batch)
        if offset >= total:
            break

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    p.drawString(100, 750, "Rapport d'Audit - EGS GNAMBA")

    y = 700
    for item in items:
        text = f"{item.created_at.strftime('%d/%m/%Y')} | {item.user_name} | {item.action} | {item.entity_type}"
        p.drawString(100, y, text[:100])
        y -= 20
        if y < 50:
            p.showPage()
            y = 750

    p.save()
    buffer.seek(0)

    _record_foncier_audit_event(
        db,
        action="export_audit_pdf",
        user_id=current_user.get("id") or current_user.get("sub"),
        current_user=current_user,
        metadata={
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id else None,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "row_count": len(items),
        },
    )

    return StreamingResponse(
        buffer, media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=audit_report.pdf"}
    )

# ============================================
# ACCÈS UTILISATEUR / VILLAGE
# ============================================

@router.post("/access/{user_id}/villages/{village_id}")
def grant_village_access(
    user_id: UUID,
    village_id: UUID,
    access_level: str,
    db: Session = Depends(get_db),
    user_id_from_token: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Accès réservé à l'administrateur")
    service = get_user_access_service(db)
    access = service.grant_access(user_id, village_id, access_level, user_id_from_token)
    return {"status": "ok", "access": access}

@router.delete("/access/{user_id}/villages/{village_id}")
def revoke_village_access(
    user_id: UUID,
    village_id: UUID,
    db: Session = Depends(get_db),
    user_id_from_token: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Accès réservé à l'administrateur")
    service = get_user_access_service(db)
    service.revoke_access(user_id, village_id)
    return {"status": "ok"}

@router.get("/access/me/villages")
def get_my_villages(db: Session = Depends(get_db), user_id: UUID = Depends(get_user_id)):
    service = get_user_access_service(db)
    accesses = service.get_user_villages(user_id)
    return {"accesses": accesses}

@router.get("/villages/{village_id}/users")
def get_village_users(
    village_id: UUID,
    db: Session = Depends(get_db),
    current_user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_user_access_service(db)
    if not service.check_access(
        current_user_id,
        village_id,
        "validateur",
        user_role=current_user.get("role"),
    ):
        raise HTTPException(status_code=404, detail="Village introuvable")
    users = service.get_village_users(village_id)
    return {"users": users}

# ============================================
# SYNC OFFLINE
# ============================================

# Champs d'un lot pouvant être mis à jour lors d'une résolution de conflit.
# Liste blanche explicite pour éviter toute écriture non intentionnelle
# (id, row_version, created_at, updated_at, deleted_at...).
_ALLOWED_LOT_FIELDS = {
    "numero_lot", "reference", "superficie", "prix_catalogue", "statut",
    "proprietaire_client_id", "proprietaire_nom", "proprietaire_prenom",
    "gps_lat", "gps_lng", "gps_precision", "gps_bornage",
    "chef_village", "arrete_prefectoral", "arrete_date",
    "publier_sur_vitrine", "date_cession", "prix_cession", "notes",
    "client_updated_at", "last_modified_device_id",
}

# Colonnes canoniques CSV pour import/export lots (Arbitrage 1 — Option A).
# L'ordre définit l'ordre des colonnes à l'export.
_CSV_CANONICAL_COLUMNS = [
    "numero_lot", "reference", "superficie", "prix_catalogue", "statut", "ilot_id",
]

_CSV_REQUIRED_COLUMNS = {"numero_lot", "superficie"}

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _detect_delimiter(sample: str) -> str:
    """Détermine le délimiteur CSV (',' ou ';') à partir de la première ligne."""
    first_line = sample.split("\n", 1)[0] if sample else ""
    if ";" in first_line and "," not in first_line:
        return ";"
    return ","


def _neutralize_csv_cell(value: Any) -> str:
    """Protège contre l'injection de formules CSV.

    Toute cellule commençant par =, +, -, @, tab ou retour chariot est
    préfixée d'une apostrophe pour qu'elle soit traitée comme du texte
    par les tableurs (Excel, LibreOffice, etc.).
    """
    text = "" if value is None else str(value)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def _validate_lot_field(field: str, value: Any) -> None:
    """Valide la valeur d'un champ autorisé sur un lot.

    Lève HTTPException(422) si la valeur est invalide pour le champ.
    """
    if value is None:
        return

    # Champs numériques : doivent être convertibles en float
    numeric_fields = {"superficie", "prix_catalogue", "gps_lat", "gps_lng", "gps_precision"}
    if field in numeric_fields:
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=422,
                detail=f"Champ invalide: {field} doit être numérique",
            )
        if not math.isfinite(numeric_value):
            raise HTTPException(status_code=422, detail=f"Champ invalide: {field} doit être fini")
        if field == "superficie" and numeric_value <= 0:
            raise HTTPException(status_code=422, detail="La superficie doit être positive")
        if field == "prix_catalogue" and numeric_value < 0:
            raise HTTPException(status_code=422, detail="Le prix ne peut pas être négatif")

    # Statut : doit figurer dans l'énumération autorisée
    if field == "statut":
        allowed_statuts = {"actif", "vendu", "litige", "reserve", "annule", "archive"}
        if value not in allowed_statuts:
            raise HTTPException(
                status_code=422,
                detail=f"Champ invalide: {field} doit être l'un de {sorted(allowed_statuts)}",
            )

    # Booléen : doit être un véritable booléen
    if field == "publier_sur_vitrine" and not isinstance(value, bool):
        raise HTTPException(
            status_code=422,
            detail=f"Champ invalide: {field} doit être un booléen",
        )

    # Champs texte obligatoires non vides
    text_non_vide = {"numero_lot", "reference"}
    if field in text_non_vide:
        if not isinstance(value, str) or not value.strip():
            raise HTTPException(
                status_code=422,
                detail=f"Champ invalide: {field} doit être une chaîne non vide",
            )


def _apply_payload(db: Session, item: SyncQueueItem, override=None):
    """Applique le payload de l'item sur l'entité métier cible.

    Seuls les lots (foncier_lots) sont supportés pour l'instant. Les champs
    hors liste blanche sont ignorés. Chaque champ présent est validé avant
    écriture (HTTP 422 en cas de valeur invalide).
    """
    data = override or item.payload
    if item.entity_type != "lot":
        raise HTTPException(
            status_code=400,
            detail=f"Type d'entité non supporté pour la résolution: {item.entity_type}",
        )
    lot = db.query(FoncierLot).filter(FoncierLot.id == item.entity_id).first()
    if not lot:
        raise HTTPException(status_code=404, detail="Lot cible introuvable")
    for field in _ALLOWED_LOT_FIELDS:
        if field in data:
            _validate_lot_field(field, data[field])
            setattr(lot, field, data[field])
    lot.row_version = (lot.row_version or 1) + 1
    lot.updated_at = datetime.utcnow()
    db.add(lot)


@router.get("/sync/status", response_model=SyncStatusResponse)
def get_sync_status(db: Session = Depends(get_db), user_id: UUID = Depends(get_user_id)):
    return SyncStatusResponse(pending=0, last_sync=None, last_error=None, queue_size=0)

@router.post("/sync/trigger")
def trigger_sync(db: Session = Depends(get_db), user_id: UUID = Depends(get_user_id)):
    return {"synced": 0, "failed": 0, "errors": []}

@router.get("/sync/queue", response_model=List[SyncQueueItemSchema])
def get_sync_queue(
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    items = (
        db.query(SyncQueueItem)
        .filter(SyncQueueItem.status != "resolved")
        .order_by(SyncQueueItem.created_at.asc())
        .all()
    )
    if current_user.get("role") == "admin" or current_user.get("access_level") == "admin":
        return items

    access_service = get_user_access_service(db)
    visible_items = []
    for item in items:
        if item.entity_type != "lot":
            continue
        lot = db.query(FoncierLot).filter(FoncierLot.id == item.entity_id).first()
        ilot = db.query(FoncierIlot).filter(FoncierIlot.id == lot.ilot_id).first() if lot else None
        lotissement = (
            db.query(FoncierLotissement).filter(FoncierLotissement.id == ilot.lotissement_id).first()
            if ilot else None
        )
        if lotissement and access_service.check_access(
            user_id, lotissement.village_id, "agent", user_role=current_user.get("role")
        ):
            visible_items.append(item)
    return visible_items

@router.post(
    "/sync/queue/{queue_item_id}/resolve",
    dependencies=[Depends(require_permission("foncier", "sync.resolve"))],
)
def resolve_sync_conflict(
    queue_item_id: UUID,
    data: ConflictResolutionRequest,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user)
):
    item = (
        db.query(SyncQueueItem)
        .filter(SyncQueueItem.id == str(queue_item_id))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item de sync introuvable")
    if item.status == "resolved":
        raise HTTPException(status_code=409, detail="Item déjà résolu")

    if item.entity_type != "lot":
        raise HTTPException(
            status_code=400,
            detail=f"Type d'entité non supporté pour la résolution: {item.entity_type}",
        )
    lot = db.query(FoncierLot).filter(FoncierLot.id == item.entity_id).first()
    if not lot:
        raise HTTPException(status_code=404, detail="Lot cible introuvable")
    ilot = db.query(FoncierIlot).filter(FoncierIlot.id == lot.ilot_id).first()
    lotissement = (
        db.query(FoncierLotissement).filter(FoncierLotissement.id == ilot.lotissement_id).first()
        if ilot else None
    )
    if not lotissement:
        raise HTTPException(status_code=404, detail="Village du lot introuvable")
    access_service = get_user_access_service(db)
    if not access_service.check_access(
        user_id, lotissement.village_id, "agent", user_role=current_user.get("role")
    ):
        raise HTTPException(status_code=403, detail="Accès refusé : hors de votre zone territoriale")

    # Contrôle de version optimiste avant toute stratégie de résolution.
    if data.expected_row_version is not None and lot.row_version != data.expected_row_version:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Conflit de version: attendu {data.expected_row_version}, "
                f"actuel {lot.row_version}"
            ),
        )

    if data.resolution == "server":
        # Abandonne les modifications locales, garde l'état serveur inchangé
        item.status = "resolved"
        item.resolution = "server"
        item.resolved_at = datetime.utcnow()
        item.resolved_by = str(user_id)
        db.commit()
        return {"status": "resolved", "resolution": "server"}

    # Résolutions qui modifient le lot : local et merge.
    if data.resolution == "local":
        # This endpoint is the explicit human decision point. The selected
        # resolution and actor are persisted below; area values are validated
        # before they can be applied by _apply_payload.
        _apply_payload(db, item)
        item.status = "resolved"
        item.resolution = "local"
        item.resolved_at = datetime.utcnow()
        item.resolved_by = str(user_id)
        db.commit()
        return {"status": "resolved", "resolution": "local"}

    if data.resolution == "merge":
        if not data.merged_data:
            raise HTTPException(
                status_code=400, detail="merged_data requis pour une résolution merge"
            )
        _apply_payload(db, item, override=data.merged_data)
        item.status = "resolved"
        item.resolution = "merge"
        item.resolved_at = datetime.utcnow()
        item.resolved_by = str(user_id)
        db.commit()
        return {"status": "resolved", "resolution": "merge"}

@router.post("/sync/cleanup")
def cleanup_sync(db: Session = Depends(get_db), user_id: UUID = Depends(get_user_id)):
    return {"deleted": 0}

# ============================================
# STATISTIQUES / DASHBOARD
# ============================================

@router.get("/dashboard/stats")
def get_dashboard_stats(
    village_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    service = get_village_service(db)
    access_service = get_user_access_service(db)
    user_role = current_user.get("role")

    if village_id:
        if not access_service.check_access(user_id, village_id, "lecteur", user_role=user_role):
            raise HTTPException(status_code=403, detail="Accès refusé")
        stats = service.get_stats(village_id)
        if not stats:
            raise HTTPException(status_code=404, detail="Village introuvable")
        return {
            "total_villages": 1, "village_id": stats.get("village_id"), "village_nom": stats.get("village_nom"),
            "village_code": stats.get("village_code"), "total_lots": stats.get("total_lots") or 0,
            "lots_actifs": stats.get("lots_actifs") or 0, "lots_vendus": stats.get("lots_vendus") or 0,
            "lots_litiges": stats.get("lots_litiges") or 0, "lots_reserves": stats.get("lots_reserves") or 0,
            "lots_archives": stats.get("lots_archives") or 0, "superficie_totale": float(stats.get("superficie_totale") or 0),
            "superficie_vendue": float(stats.get("superficie_vendue") or 0), "ca_total": float(stats.get("ca_total") or 0),
            "total_attestations": stats.get("nb_attestations") or 0,
            "attestations_actives": (stats.get("nb_attestations") or 0) - (stats.get("nb_attestations_delivrees") or 0) - (stats.get("nb_attestations_revoquees") or 0),
            "attestations_validees": stats.get("nb_attestations_validees") or 0,
            "attestations_delivrees": stats.get("nb_attestations_delivrees") or 0,
            "attestations_revoquees": stats.get("nb_attestations_revoquees") or 0,
        }

    village_ids = service.accessible_village_ids(user_id, user_role)
    village_stats = service.get_all_with_stats(user_id, user_role)

    result = {
        "total_villages": len(village_stats), "total_lotissements": 0, "total_ilots": 0, "total_lots": 0,
        "lots_actifs": 0, "lots_vendus": 0, "lots_litiges": 0, "lots_reserves": 0,
        "superficie_totale": 0, "total_attestations": 0, "attestations_actives": 0,
        "attestations_validees": 0, "attestations_delivrees": 0, "attestations_revoquees": 0,
    }
    aggregate_fields = {
        "total_lots": "total_lots", "lots_actifs": "lots_actifs", "lots_vendus": "lots_vendus",
        "lots_litiges": "lots_litiges", "lots_reserves": "lots_reserves", "superficie_totale": "superficie_totale",
        "nb_attestations": "total_attestations", "nb_attestations_validees": "attestations_validees",
        "nb_attestations_delivrees": "attestations_delivrees", "nb_attestations_revoquees": "attestations_revoquees",
    }
    for stats in village_stats:
        for source, target in aggregate_fields.items():
            result[target] += stats.get(source) or 0

    result["attestations_actives"] = result["total_attestations"] - result["attestations_delivrees"] - result["attestations_revoquees"]

    scope_clause = " AND v.id IN :village_ids" if village_ids is not None else ""
    counts_query = text(f"""
        SELECT COUNT(DISTINCT ls.id) AS total_lotissements, COUNT(DISTINCT i.id) AS total_ilots
        FROM foncier_villages v
        LEFT JOIN foncier_lotissements ls ON ls.village_id = v.id
        LEFT JOIN foncier_ilots i ON i.lotissement_id = ls.id
        WHERE v.actif = true{scope_clause}
    """)
    if village_ids is not None:
        counts_query = counts_query.bindparams(bindparam("village_ids", expanding=True))
        counts = db.execute(counts_query, {"village_ids": village_ids}).one()
    else:
        counts = db.execute(counts_query).one()
    result["total_lotissements"] = counts.total_lotissements
    result["total_ilots"] = counts.total_ilots
    return result

# ============================================
# ADDITIONAL ENDPOINTS FOR FRONTEND COMPATIBILITY
# ============================================

@router.get("/lotissements", response_model=List[LotissementResponse])
def list_all_lotissements(
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    query = db.query(FoncierLotissement)
    village_ids = get_village_service(db).accessible_village_ids(
        user_id, current_user.get("role")
    )
    if village_ids is not None:
        if not village_ids:
            return []
        query = query.filter(FoncierLotissement.village_id.in_(village_ids))
    if search:
        query = query.filter(FoncierLotissement.nom.ilike(f"%{search}%") | FoncierLotissement.code.ilike(f"%{search}%"))
    return query.order_by(FoncierLotissement.created_at.desc()).offset(offset).limit(limit).all()

@router.get("/ilots", response_model=List[IlotResponse])
def list_all_ilots(
    lotissement_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    village_service = get_village_service(db)
    user_role = current_user.get("role")
    village_ids = village_service.accessible_village_ids(user_id, user_role)
    if lotissement_id:
        _authorized_lotissement(db, lotissement_id, user_id, user_role)
    query = db.query(FoncierIlot)
    if lotissement_id:
        query = query.filter(FoncierIlot.lotissement_id == lotissement_id)
    elif village_ids is not None:
        if not village_ids:
            return []
        query = query.join(
            FoncierLotissement,
            FoncierLotissement.id == FoncierIlot.lotissement_id,
        ).filter(FoncierLotissement.village_id.in_(village_ids))
    return query.order_by(FoncierIlot.lotissement_id, FoncierIlot.numero).all()

@router.get("/assembly")
def get_assembly(
    village_id: Optional[UUID] = None,
    lotissement_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    village_service = get_village_service(db)
    user_role = current_user.get("role")
    village_ids = village_service.accessible_village_ids(user_id, user_role)
    if village_id:
        _require_village_scope(db, village_id, user_id, user_role)
        lotissements = db.query(FoncierLotissement).filter(FoncierLotissement.village_id == village_id).order_by(FoncierLotissement.nom).all()
        return [{"id": str(l.id), "village_id": str(l.village_id), "nom": l.nom, "code": l.code, "description": l.description} for l in lotissements]
    elif lotissement_id:
        _authorized_lotissement(db, lotissement_id, user_id, user_role)
        ilots = db.query(FoncierIlot).filter(FoncierIlot.lotissement_id == lotissement_id).order_by(FoncierIlot.numero).all()
        return [{"id": str(i.id), "lotissement_id": str(i.lotissement_id), "numero": i.numero, "description": i.description} for i in ilots]
    else:
        villages = village_service.get_active_villages(user_id, user_role)
        return [{"id": str(v.id), "nom": v.nom, "code": v.code} for v in villages]

@router.get("/villages/names")
def get_village_names(
    db: Session = Depends(get_db),
    user_id: UUID = Depends(get_user_id),
    current_user: dict = Depends(get_current_user),
):
    villages = get_village_service(db).get_active_villages(
        user_id, current_user.get("role")
    )
    return [{"id": str(v.id), "nom": v.nom, "code": v.code} for v in villages]
