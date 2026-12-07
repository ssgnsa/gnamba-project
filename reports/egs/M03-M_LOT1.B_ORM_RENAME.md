# GNAMBA EGS — M03-M / LOT 1.B — ORM nullable + rename coordonné

**Verdict : PASS**  
**Date :** 2026-12-06  
**Référence :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`  
**Dépendance :** LOT 1.A PASS, schéma cible Alembic `044_rename_lot_prix_catalogue`

## 1. État Git avant/après

Le relevé initial `/tmp/lot1b-status-before.txt` montre des modifications locales préexistantes, notamment dans `backend/app/api/v1/foncier/router.py`, `backend/tests/test_foncier_csv.py` et `backend/tests/test_foncier_sync_conflict.py`, ainsi que les 15 rapports déjà indexés. Ces fichiers préexistants ont été conservés; les modifications de LOT 1.B y ont été appliquées sans remplacer leurs autres changements.

Changements apportés pour LOT 1.B :

- `backend/app/models/foncier.py` : nullabilité ORM et renommage de l’attribut.
- `backend/app/schemas/foncier.py` : renommage des champs Lot hérités/créés/mis à jour.
- `backend/app/api/v1/foncier/router.py` : accès ORM, CSV et whitelist sync.
- `backend/tests/test_foncier_csv.py` et `backend/tests/test_foncier_sync_conflict.py` : schémas de test, données et assertions alignés sur le contrat renommé.
- `reports/egs/M03-M_LOT1.B_ORM_RENAME.md` : présent rapport.

Les autres changements de `git status --short` restent ceux du relevé initial. Aucun changement d’index : `git diff --cached --name-only` présente toujours les mêmes 15 rapports préexistants; le rapport LOT 1.A est non indexé. Aucun commit, push, fetch, checkout ou stash n’a été effectué.

## 2. Sites Foncier `prix` modifiés

| Fichier | Site | Ancien → nouveau |
|---|---|---|
| `backend/app/models/foncier.py:156` | attribut de `FoncierLot` et colonne SQL | `prix` → `prix_catalogue` |
| `backend/app/schemas/foncier.py:161,204` | `LotBase` et `LotUpdate` (transmis par héritage à `LotCreate` et `LotResponse`) | `prix` → `prix_catalogue` |
| `backend/app/api/v1/foncier/router.py:457,548-568,609,656,1257,1268,1306,1319` | import/export CSV, validation numérique et liste blanche sync | `prix` → `prix_catalogue` |
| `backend/tests/test_foncier_csv.py:115,261,271-272,386,401,420,550,558,601` | table SQLite, fixtures, CSV et assertions | `prix` → `prix_catalogue` |
| `backend/tests/test_foncier_sync_conflict.py:83,160,199,603` | table SQLite, fixture SQL et whitelist attendue | `prix` → `prix_catalogue` |

Le code Foncier ne conserve aucun accès `lot.prix`. Le champ CSV canonique devient `prix_catalogue`; l’ancien en-tête `prix` est désormais rejeté comme colonne inconnue, conformément au breaking change coordonné avec la migration 044. L’import et l’export utilisent le même nouveau nom.

Les occurrences `prix` dans `backend/app/api/v1/site/router.py`, `backend/app/models/property.py`, `backend/app/models/public_site.py` et les routes génériques de tables concernent d’autres contrats et n’ont pas été changées.

## 3. `prix_cession` vérifié intact

Le champ demeure distinct et présent dans le modèle `FoncierLot`, les schémas Lot, la whitelist sync, les repositories et les requêtes de `entity_service`. Les fixtures Foncier conservent également la colonne et les paramètres `prix_cession`. Aucun renommage, alias ou fusion avec `prix_catalogue` n’a été introduit.

## 4. Diff ORM ciblé

```diff
- primary_color = Column(String(7), default="#1e3a5f")
- secondary_color = Column(String(7), default="#d4a843")
- layout_preference = Column(String(50), default="standard")
- config_jsonb = Column(JSON, default={})
- actif = Column(Boolean, default=True)
+ primary_color = Column(String(7), default="#1e3a5f", nullable=False)
+ secondary_color = Column(String(7), default="#d4a843", nullable=False)
+ layout_preference = Column(String(50), default="standard", nullable=False)
+ config_jsonb = Column(JSON, default={}, nullable=False)
+ actif = Column(Boolean, default=True, nullable=False)

- prix = Column(Numeric(12, 2))
+ prix_catalogue = Column("prix_catalogue", Numeric(12, 2), nullable=True)

- gps_bornage = Column(JSON, default={})
- publier_sur_vitrine = Column(Boolean, default=False)
- row_version = Column(Integer, default=1)
+ gps_bornage = Column(JSON, default={}, nullable=False)
+ publier_sur_vitrine = Column(Boolean, default=False, nullable=False)
+ row_version = Column(Integer, default=1, nullable=False)
```

Les noms de colonne ORM explicites préservent le nom physique produit par la révision 044. Les valeurs par défaut ORM sont conservées.

## 5. Diff Pydantic ciblé

```diff
class LotBase(FoncierBase):
-    prix: Optional[float] = Field(None, ge=0)
+    prix_catalogue: Optional[float] = Field(None, ge=0)

class LotUpdate(BaseModel):
-    prix: Optional[float] = Field(None, ge=0)
+    prix_catalogue: Optional[float] = Field(None, ge=0)
```

`LotCreate` et `LotResponse` héritent de `LotBase`. Aucune règle de nullabilité, d’omission ou de validation Pydantic n’a été durcie; cela relève du LOT 1.C.

## 6. Validation des imports ORM et application

Commande exécutée depuis `backend/` avec `.venv/bin/python` : import de `FoncierLot`, `FoncierVillage`, puis `app.main`.

Résultat : `App imports OK`.

Champs et nullabilité observés dans les métadonnées SQLAlchemy :

```text
Village: primary_color=False, secondary_color=False,
         layout_preference=False, config_jsonb=False, actif=False
Lot: prix_catalogue=True, gps_bornage=False,
     publier_sur_vitrine=False, prix_cession=True, row_version=False
```

Ici `False` signifie `nullable=False`. `prix_catalogue` et `prix_cession` restent nullable.

## 7. Validation des schémas Pydantic

`LotCreate.model_fields`, `LotUpdate.model_fields` et `LotResponse.model_fields` ont été inspectés. Chacun expose `prix_catalogue`, n’expose plus `prix` et conserve `prix_cession`. La commande s’est terminée sans erreur.

## 8. Pytest Foncier ciblé

Recherche demandée `FoncierLot|FoncierVillage` dans `backend/tests/` : aucune correspondance littérale. En complément, les fichiers couvrant les tables et contrats Foncier ont été sélectionnés :

```text
tests/test_foncier_csv.py             16
tests/test_foncier_security.py         46
tests/test_foncier_sync_conflict.py    21
tests/test_foncier_village_crud.py      1
Total collecté                          84
```

Résultat : **83 pass, 1 skip, 0 fail**. Le skip est `test_foncier_village_crud.py:24`, test d’intégration PostgreSQL qui requiert explicitement `EGS_ALLOW_FONCIER_INTEGRATION=1`. Les tests non ignorés utilisent leurs bases SQLite en mémoire; aucun PostgreSQL ni service externe n’a été contacté. Des avertissements de dépréciation Python/SQLAlchemy/FastAPI/Pydantic ont été émis, sans échec.

## 9. Holds des lots suivants

- **LOT 1.C — HOLD :** alignement de la nullabilité/omission Pydantic avec les contrats d’écriture, sans changement dans ce lot.
- **LOT 1.D — HOLD :** régénération et validation des DTO/API générés.
- **LOT 1.E — HOLD :** adaptation TypeScript au champ `prix_catalogue` et aux colonnes supprimées.
- **Déploiement coordonné — HOLD :** le backend renommé et le schéma 044 sont incompatibles avec l’ancien couple backend/base. Le déploiement devra coordonner migration, backend et consommateurs CSV/API.

## Critère de sortie

**PASS.** L’import backend et les contrats Pydantic sont cohérents avec le schéma 044, les huit champs ORM attendus sont explicitement `NOT NULL`, le renommage Foncier est complet dans le code et les tests ciblés n’ont aucun échec. `prix_cession` reste indépendant et inchangé. L’index et les modifications locales préexistantes ont été préservés.
