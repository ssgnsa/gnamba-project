# GNAMBA EGS — M03-M / LOT 1.D.5 — Nullabilité Update dans JSON Schema

**Verdict : PASS**  
**Date :** 2026-12-07  
**Référence :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`  
**Dépendance :** LOT 1.D PASS; contrat runtime LOT 1.C conservé

## 1. Méthode sentinel

`backend/app/schemas/foncier.py` définit un marqueur privé singleton :

```python
class _Unset:
    def __bool__(self) -> bool:
        return False


UNSET = _Unset()
```

Les champs Update NOT NULL sont annotés non-null et déclarés `Field(default=UNSET)`. L’omission reçoit le sentinel mais n’ajoute pas le nom à `model_fields_set`; `model_dump(exclude_unset=True)` l’omet. `None` explicite est rejeté nativement par Pydantic et ne figure plus comme nullable dans JSON Schema.

Le sentinel est fauxy pour préserver deux gardes existantes dans les services (`if data.code` dans VillageService et `if data.numero_lot` dans LotService). Il n’est jamais envoyé à ces services dans un dump Update.

## 2. Champs Update durcis

| Schéma | Champs passés de `Optional[T] = None` à `T = Field(default=UNSET)` |
|---|---|
| `VillageUpdate` | `nom`, `code`, `primary_color`, `secondary_color`, `layout_preference`, `config_jsonb`, `actif` |
| `LotUpdate` | `numero_lot`, `superficie`, `statut`, `gps_bornage`, `publier_sur_vitrine` |
| `LotissementUpdate` | `nom` |
| `IlotUpdate` | `numero` |

Les champs nullable restent `Optional[T] = None`, notamment `prix_catalogue`, `prix_cession`, `proprietaire_*`, coordonnées GPS (`gps_lat`, `gps_lng`, `gps_precision`), notes, dates et arrêtés. Les schémas Pydantic Create/Response, l’ORM et le routeur n’ont pas été modifiés dans ce lot. Les artefacts Create/Response Orval ont été régénérés avec le reste des sorties, sans changement contractuel attendu; le tri des clés peut en réordonner le texte. Les quatre validateurs `@model_validator(mode="after")` qui ne faisaient que rejeter `None` ont été retirés; le validateur de logique métier des attestations est conservé.

## 3. Diff ciblé de `backend/app/schemas/foncier.py`

```diff
class VillageUpdate(BaseModel):
-    nom: Optional[str] = Field(None, ...)
-    code: Optional[str] = Field(None, ...)
+    nom: str = Field(default=UNSET, ...)
+    code: str = Field(default=UNSET, ...)
     region: Optional[str] = None
     ...
-    primary_color: Optional[str] = Field(None, ...)
-    secondary_color: Optional[str] = Field(None, ...)
-    layout_preference: Optional[str] = Field(None, ...)
-    config_jsonb: Optional[Dict[str, Any]] = None
-    actif: Optional[bool] = None
+    primary_color: str = Field(default=UNSET, ...)
+    secondary_color: str = Field(default=UNSET, ...)
+    layout_preference: str = Field(default=UNSET, ...)
+    config_jsonb: Dict[str, Any] = Field(default=UNSET)
+    actif: bool = Field(default=UNSET)

class LotUpdate(BaseModel):
-    numero_lot: Optional[str] = Field(None, ...)
-    superficie: Optional[float] = Field(None, ...)
+    numero_lot: str = Field(default=UNSET, ...)
+    superficie: float = Field(default=UNSET, ...)
     prix_catalogue: Optional[float] = Field(None, ge=0)
-    statut: Optional[str] = Field(None, ...)
+    statut: str = Field(default=UNSET, ...)
     ...
-    gps_bornage: Optional[Dict[str, Dict[str, float]]] = None
+    gps_bornage: Dict[str, Dict[str, float]] = Field(default=UNSET)
     ...
-    publier_sur_vitrine: Optional[bool] = None
+    publier_sur_vitrine: bool = Field(default=UNSET)

class LotissementUpdate(BaseModel):
-    nom: Optional[str] = Field(None, ...)
+    nom: str = Field(default=UNSET, ...)

class IlotUpdate(BaseModel):
-    numero: Optional[str] = Field(None, ...)
+    numero: str = Field(default=UNSET, ...)
```

## 4. Tests strictness adaptés

Le fichier existant `backend/tests/test_pydantic_foncier_strictness.py` conserve **67 cas** et couvre toujours null rejeté, omission, champs nullable, Create, extras interdits et IDs parents. Les assertions ajoutées dans les cas existants vérifient que :

- `LotUpdate()` et `VillageUpdate()` ont un `model_fields_set` vide et produisent `{}` avec `model_dump(exclude_unset=True)`;
- le schéma JSON de `numero_lot`, `superficie`, `statut`, `gps_bornage`, `publier_sur_vitrine` et les champs NOT NULL Village n’a pas de branche `null`;
- `prix_catalogue`, `prix_cession`, `proprietaire_nom` et `VillageUpdate.region` gardent la branche `null`.

## 5. Validation runtime et JSON Schema

Assertions explicites passées avec le Python du venv backend :

```text
LotUpdate(numero_lot=None) -> ValidationError
LotUpdate(numero_lot="X") -> accepté
LotUpdate() -> accepté; model_dump(exclude_unset=True) == {}
LotUpdate.model_json_schema(): champs NOT NULL non-nullables
LotUpdate.model_json_schema(): prix_catalogue/prix_cession/proprietaire_nom nullable
VillageUpdate.model_json_schema(): champs NOT NULL non-nullables; region nullable
Import from app.main import app -> OK
```

Pydantic émet un avertissement non bloquant `non-serializable-default` pour le sentinel; il l’exclut du JSON Schema tout en gardant les propriétés facultatives et non-nullables. FastAPI émet aussi son avertissement préexistant d’Operation ID dupliqué du proxy Filebrowser.

## 6. OpenAPI frais et Orval

OpenAPI v2 extrait via `app.openapi()` dans `/tmp/openapi_fresh_v2.json`, avec indentation et clés triées; le fichier est conservé et copié vers `backend_openapi.json`. Il décrit 182 chemins et 134 schémas. Orval v8.23.0 a été relancé avec `npx --no-install orval --config ./orval.config.ts`; la génération a réussi.

Les types Orval générés confirment :

```typescript
// LotUpdate
numero_lot?: string;
superficie?: number;
statut?: string;
gps_bornage?: LotUpdateGpsBornage;
publier_sur_vitrine?: boolean;
prix_catalogue?: number | null;
prix_cession?: number | null;
proprietaire_nom?: string | null;
```

Même distinction produite pour les autres schémas Update : les champs NOT NULL sont optionnels mais sans `| null`; les champs réellement nullable conservent `| null`.

### Churn Orval de cette passe

Une comparaison par hash des sorties juste avant/après la génération v2 trouve **113 fichiers générés modifiés**, 0 supprimé, sur 322 fichiers présents. La première génération LOT 1.D avait touché 110 artefacts (45 schémas suivis, 64 nouveaux schémas et le client). Le churn est donc légèrement supérieur au lieu d’être inférieur.

Cause : le mandat de cette passe exige `json.dump(..., sort_keys=True)`. L’ancienne spécification fraîche de LOT 1.D gardait l’ordre natif des propriétés; le tri des clés réordonne les propriétés de nombreuses interfaces et le client généré. La comparaison sémantique des deux spécifications montre seulement quatre schémas différents (`VillageUpdate`, `LotUpdate`, `LotissementUpdate`, `IlotUpdate`) et une variation du chemin Filebrowser. Aucun fichier généré n’a été édité à la main. Le diff complet reflète le tri, en plus du changement nullabilité.

## 7. Services et backward compatibility

Sites Update vérifiés dans `backend/app/services/foncier.py` : VillageService, LotissementService, IlotService et LotService utilisent `model_dump(exclude_unset=True)` pour appliquer leurs Updates. Les seules lectures directes du code Village et du numéro Lot sont gardées par un test de vérité; le sentinel fauxy préserve ces branches. Aucun service ou routeur n’a été modifié.

Résultats :

| Validation | Résultat |
|---|---|
| `tests/test_pydantic_foncier_strictness.py` | **67 pass, 0 fail** |
| `test_foncier_csv.py` | 16 pass |
| `test_foncier_sync_conflict.py` | 21 pass |
| `test_foncier_security.py` | 46 pass |
| `test_foncier_village_crud.py` | 1 skip (intégration PostgreSQL opt-in) |
| Régression LOT 1.B/1.C totale | **83 pass / 1 skip / 0 fail** |

## 8. Typecheck transmis au LOT 1.E

| Mesure | Erreurs TypeScript | Fichiers |
|---|---:|---:|
| LOT 1.D avant cette passe | 55 | 25 |
| Après LOT 1.D.5 | 55 | 25 |

Aucune erreur n’a été corrigée dans ce lot. Les consommateurs TS restent au LOT 1.E.

## 9. Intégrité

L’index Git est inchangé; les 15 rapports déjà indexés restent les mêmes. Aucun commit, push, fetch, checkout ou stash n’a été effectué. Les changements locaux antérieurs, y compris `.codex/context/server-context.json`, ont été préservés.

## Critère de sortie

**PASS.** Les 14 champs NOT NULL Update énumérés plus haut ont un JSON Schema optionnel mais non-nullable; `null` reste accepté sur les champs nullable. Orval expose ces différences dans les types générés. L’import est OK et la régression Foncier reste à 83/1/0. Le churn supérieur à la première génération est expliqué par le tri global des clés demandé pour OpenAPI v2.
