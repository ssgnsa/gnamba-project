# GNAMBA EGS — M03-M / LOT 1.C — Strictness Pydantic

**Verdict : PASS**  
**Date :** 2026-12-06  
**Référence :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`  
**Dépendance :** LOT 1.B PASS; schéma cible Alembic `044_rename_lot_prix_catalogue`

## 1. État Git avant/après

Le statut avant l’édition comportait déjà les modifications locales des lots précédents, dont `backend/app/schemas/foncier.py` et `backend/tests/test_api_security.py`. Ces modifications ont été conservées. LOT 1.C a modifié le contrat Foncier dans le schéma préexistant, ajouté `backend/tests/test_pydantic_foncier_strictness.py` et créé ce rapport. Aucun autre fichier applicatif, modèle SQLAlchemy, routeur, migration, DTO généré ou fichier TypeScript n’a été modifié par ce lot.

Les 15 entrées déjà présentes dans l’index sont inchangées. Les rapports LOT 1.A et LOT 1.B demeurent non indexés. Aucun commit, push, fetch, checkout ou stash n’a été effectué.

## 2. Contrats Create/Update concernés

| Schéma | NOT NULL protégé contre `null` explicite | Champs NULL acceptant omission et `null` | Omission Create |
|---|---|---|---|
| `VillageUpdate` | `nom`, `code`, `primary_color`, `secondary_color`, `layout_preference`, `config_jsonb`, `actif` | `region`, `departement`, `commune`, `chef_nom`, `chef_telephone`, `chef_email`, `arrete_prefectoral`, `arrete_date`, `lieu_signature`, `nom_signataire` | n/a |
| `VillageCreate` / champs partagés `VillageBase` | Les cinq champs par défaut sont désormais typés non-null : `primary_color`, `secondary_color`, `layout_preference`, `config_jsonb`, `actif`; `nom` et `code` sont requis | champs descriptifs facultatifs listés ci-dessus | les valeurs par défaut s’appliquent si omission |
| `LotUpdate` | `numero_lot`, `superficie`, `statut`, `gps_bornage`, `publier_sur_vitrine`; `row_version` est non exposé et rejeté comme extra | `prix_catalogue`, `prix_cession`, `proprietaire_*`, `gps_lat/lng/precision`, `chef_village`, `notes`, dates et arrêtés | n/a |
| `LotCreate` | `numero_lot`, `superficie` requis; `statut`, `gps_bornage`, `publier_sur_vitrine` non-null avec defaults | `prix_catalogue`, `prix_cession`, champs propriétaire, GPS nullable, transactionnels et administratifs | champs defaultés omis acceptés; les deux champs métier sans défaut restent requis |
| `LotissementUpdate` | `nom` | `code`, `description`, `superficie_totale`, `nombre_lots_prevus`, `arrete_lotissement`, `arrete_date` | n/a |
| `IlotUpdate` | `numero` | `description`, `superficie_totale` | n/a |

Le typage de `VillageBase.primary_color` et `secondary_color` a aussi été corrigé de `Optional[str]` à `str`, en conservant leurs valeurs par défaut. Cela garantit que `VillageCreate` refuse explicitement `null` sur des colonnes confirmées `NOT NULL` et laisse les valeurs par défaut s’appliquer en cas d’omission.

Les champs `reference` et `code_barre` ne sont pas présents dans `LotUpdate`; le service les génère. Les extra sont interdits sur `LotUpdate`, ce qui rejette explicitement ces champs ainsi que `row_version` (incrémenté par le service), au lieu de les ignorer silencieusement. `LotCreate` ne déclare pas `row_version`.

## 3. Pattern choisi

**Option A :** validateurs `@model_validator(mode="after")`, fondés sur `model_fields_set`. Ils rejettent `None` uniquement lorsque le champ NOT NULL a été fourni explicitement, et préservent l’omission comme distincte de `null`. Les champs nullable ne sont pas inclus dans ces listes. `LotUpdate` utilise en plus `ConfigDict(extra="forbid")` pour ses champs hors contrat et champs service-gérés.

Les contraintes sont écrites explicitement dans chaque schéma Update; aucune introspection ORM dynamique n’est utilisée. Pour Create, les annotations non-nullables et les defaults Pydantic fournissent le comportement demandé sans mécanisme supplémentaire.

## 4. Diff ciblé de `backend/app/schemas/foncier.py`

Changements fonctionnels du lot :

```diff
- primary_color: Optional[str] = Field(default="#1e3a5f", ...)
- secondary_color: Optional[str] = Field(default="#d4a843", ...)
+ primary_color: str = Field(default="#1e3a5f", ...)
+ secondary_color: str = Field(default="#d4a843", ...)

 class VillageUpdate(BaseModel):
     ...
+    @model_validator(mode="after")
+    def reject_null_for_required_columns(self):
+        # model_fields_set + None => ValueError

 class LotissementCreate(LotissementBase):
-    village_id: UUID | None = None
+    pass
 class LotissementUpdate(BaseModel):
+    # nom explicitement fourni à null => ValueError

 class IlotCreate(IlotBase):
-    lotissement_id: UUID | None = None
+    pass
 class IlotUpdate(BaseModel):
+    # numero explicitement fourni à null => ValueError

 class LotCreate(LotBase):
-    ilot_id: UUID | None = None
+    pass
 class LotUpdate(BaseModel):
+    model_config = ConfigDict(extra="forbid")
+    # numero_lot, superficie, statut, gps_bornage,
+    # publier_sur_vitrine explicitement null => ValueError
```

Le changement de type `VillageBase` couvre aussi le create et la réponse, sans modifier les defaults. Aucun schéma non-Foncier n’a été touché.

## 5. Diff ciblé du nouveau test

`backend/tests/test_pydantic_foncier_strictness.py` ajoute 67 cas paramétrés et directs couvrant :

- null explicite rejeté sur champs village, lot, lotissement et îlot NOT NULL;
- omission acceptée en Update et maintien des defaults Create;
- `null` accepté pour champs nullable, y compris les deux prix du lot;
- champs service-gérés `reference`, `code_barre`, `row_version` rejetés sur `LotUpdate`;
- `numero_lot`/`superficie` requis sur `LotCreate`;
- IDs parents absents des contrats `LotissementCreate`, `IlotCreate`, `LotCreate`.

## 6. Résultats de validation

| Validation | Résultat |
|---|---|
| `pytest tests/test_pydantic_foncier_strictness.py -v` | **67 pass, 0 fail, 0 skip** |
| `pytest tests/test_foncier_csv.py` | 16 pass, 0 fail, 0 skip |
| `pytest tests/test_foncier_sync_conflict.py` | 21 pass, 0 fail, 0 skip |
| `pytest tests/test_api_security.py` | 4 pass, 0 fail, 0 skip |
| Import `from app.main import app` depuis `backend/` | **OK** |
| `git diff --check` | **OK** |

Le lot a émis des avertissements de dépréciation existants Python, SQLAlchemy, FastAPI et Pydantic; aucun n’est un échec de validation.

## 7. Régression du périmètre LOT 1.B

Relance des quatre fichiers du périmètre LOT 1.B après durcissement :

| Fichier | Avant (LOT 1.B) | Après LOT 1.C |
|---|---:|---:|
| `test_foncier_csv.py` | 16 pass | 16 pass |
| `test_foncier_sync_conflict.py` | 21 pass | 21 pass |
| `test_foncier_security.py` | 46 pass | 46 pass |
| `test_foncier_village_crud.py` | 1 skip | 1 skip |
| **Total** | **83 pass / 1 skip / 0 fail** | **83 pass / 1 skip / 0 fail** |

Le skip est le test PostgreSQL opt-in `test_foncier_village_crud.py:24` (`EGS_ALLOW_FONCIER_INTEGRATION=1`). Aucun PostgreSQL ni service externe n’a été contacté. Aucun nouvel échec de compatibilité n’est apparu.

## 8. Décision sur les IDs parents

**Retirés des schémas Create imbriqués.** `LotissementCreate.village_id`, `IlotCreate.lotissement_id` et `LotCreate.ilot_id` n’appartiennent plus au body contractuel. Les routes utilisent respectivement `{village_id}`, `{lotissement_id}` et `{ilot_id}` du chemin; les services écrivent ces IDs de chemin dans leurs données après `model_dump()`. Les endpoints de lecture filtrant par ID parent ne changent pas. Aucun changement du routeur n’a été nécessaire.

## 9. Holds suivants

- **LOT 1.D — HOLD :** DTO générés à régénérer/vérifier.
- **LOT 1.E — HOLD :** adaptation TypeScript.
- **LOT 1.F — HOLD :** tests d’intégration PostgreSQL, dont la suite Village opt-in.

## Critère de sortie

**PASS.** Les schémas Create/Update contrôlés rejettent les null explicites sur champs non-nullables et préservent l’omission; les champs nullable acceptent `null`. Les IDs parents sont établis par le chemin. Les 67 tests strictness, 41 tests prescrits et 83 tests de régression Foncier passent, avec le seul skip PostgreSQL préexistant. Import backend réussi; index inchangé.
