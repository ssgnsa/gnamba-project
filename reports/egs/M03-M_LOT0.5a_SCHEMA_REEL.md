# M03-M / LOT 0.5a — Schéma réel sur DB test jetable

**Verdict : PASS**  
**Date :** 2026-12-06  
**Branche / HEAD :** `main-next` / `b7dee10a`  
**Base jetable :** `egs_test` (conteneur PostgreSQL éphémère, supprimé)  
**Alembic head atteint :** `041_add_foncier_sync_queue`

Ce rapport clôt LOT 0.5a à partir des runs v1 à v5 exécutés en console et des preuves empiriques conservées. Aucun secret n’est reproduit ici. Le dump de référence est `/tmp/egs_foncier_schema_v5.sql` (394 lignes).

## 1. Rappel des itérations v1 → v5

| Version | Verdict | Cause du blocage / résultat | Finding associé |
|---|---|---|---|
| v1 | BLOCKED | Mauvais binaire Alembic système et mauvais driver `postgresql+psycopg` (v3), absent de l’environnement. | Environnement d’exécution incorrect. |
| v2 | Diagnostic | Confirmation que le dépôt fournit psycopg2 et que le code applicatif accepte le DSN canonique psycopg2 ; erreur propre à la v1. | Le dépôt est cohérent avec psycopg2. |
| v3 | BLOCKED | La table `alembic_version` était absente ; le garde-fou `validate_capacity` a arrêté l’upgrade. | Bootstrap explicite requis. |
| v4 | BLOCKED | `uuid_generate_v4()` manquait parce que l’extension `uuid-ossp` n’était pas créée. | F1 — migration 006 non self-contained. |
| v5 | PASS | Bon binaire/driver, base `egs_test`, extension créée et rôle `egs_test_user` créé ; toutes les migrations ont atteint head 041. | Préconditions de migration établies et schéma inspecté. |

## 2. Environnement du run v5

- Binaire : `backend/.venv/bin/alembic` (Alembic 1.13.1, Python 3.12 du projet).
- Driver : psycopg2 2.9.10 (`psycopg2-binary`), pas psycopg v3.
- Base : `egs_test`, créée dans un conteneur jetable `postgres:16`.
- Extension PostgreSQL : `uuid-ossp`, créée dans la base `egs_test`.
- Rôle : `egs_test_user` (LOGIN, non-superuser).
- Bootstrap de capacité Alembic : `./.venv/bin/python -m app.core.alembic_version_capacity --apply`.
- Conteneur éphémère supprimé après l’inspection ; aucune base réelle n’a été utilisée.

## 3. Résultat de `alembic upgrade head`

Toutes les migrations de la chaîne `001 → 041` ont été exécutées sans erreur sur la base jetable. La lecture de `alembic_version.version_num` a retourné :

```text
041_add_foncier_sync_queue
```

Aucun `DuplicateColumn` n’a été rencontré. Aucun drift `b350fd2b6f19` n’a été constaté sur cette base vierge. Le finding F4 requalifie T4 : un échec de T4 concerne le test, et ne constitue pas à lui seul un échec de migration 041.

## 4. Dump et inspection du schéma

- Dump : `/tmp/egs_foncier_schema_v5.sql`, 394 lignes.
- Serveur PostgreSQL : 16.15.
- Les nullabilités ci-dessous ont été vérifiées sur le schéma construit par les migrations jusqu’à 041. Le dump est limité aux objets Foncier demandés et ne contient pas de lignes métier.

| Table | Champ | Type constaté | Nullable réel |
|---|---|---|---|
| `foncier_villages` | `primary_color` | `VARCHAR(7)` | NOT NULL |
| `foncier_villages` | `secondary_color` | `VARCHAR(7)` | NOT NULL |
| `foncier_villages` | `layout_preference` | `VARCHAR(50)` | NOT NULL |
| `foncier_villages` | `config_jsonb` | `JSON` | NOT NULL |
| `foncier_villages` | `actif` | `BOOLEAN` | NOT NULL |
| `foncier_villages` | `statut` | `VARCHAR` | NULL |
| `foncier_villages` | `superficie_totale` | `DOUBLE PRECISION` | NULL |
| `foncier_lots` | `gps_bornage` | `JSON` | NOT NULL |
| `foncier_lots` | `publier_sur_vitrine` | `BOOLEAN` | NOT NULL |
| `foncier_lots` | `row_version` | `INTEGER` | NOT NULL |
| `foncier_lots` | `code_barre` | `VARCHAR(64)` | NOT NULL |
| `foncier_lots` | `limites_nord/sud/est/ouest` | `TEXT` | NULL |
| `foncier_lots` | `prix` | `NUMERIC(12,2)` | NULL |
| `foncier_lots` | `prix_cession` | `NUMERIC(12,2)` | NULL |

`foncier_lots.prix_catalogue` est absente. Les variantes `limite_*_lat/lng`, ainsi que `latitude` et `longitude`, sont absentes de `foncier_lots`. Les coordonnées persistées sont nommées `gps_lat` et `gps_lng`.

## 5. Décisions B — verdicts empiriques

### B1 — `Village.statut` / `superficie_totale`

Les deux colonnes sont présentes en base : `statut VARCHAR NULL`, `superficie_totale DOUBLE PRECISION NULL`. Elles n’ont pas de consommateur identifié dans l’ORM, les DTO générés ou les types TypeScript partagés examinés.

**Décision : DROP** de ces colonnes dans la migration corrective 042.

### B2 — `Lot.limites_nord/sud/est/ouest`

Les quatre colonnes sont présentes en `TEXT NULL` dans `foncier_lots`. Aucun consommateur backend Lot n’a été identifié. Les limites textuelles propres à `foncier_attestations` restent un contrat séparé et ne sont pas visées par cette décision.

**Décision : DROP** des quatre colonnes de `foncier_lots` dans la migration corrective 043. Les champs `limite_*_lat/lng` (8 propriétés) et les alias `latitude`/`longitude` (2 propriétés) sont absents de la DB ; les retirer du TypeScript en LOT 1.

### B3 — `Lot.prix` / `prix_cession`

Les deux colonnes sont présentes séparément en `NUMERIC(12,2) NULL`. `prix_catalogue` est absent du schéma.

**Décision : CONSERVER LES DEUX.** Renommer `prix` en `prix_catalogue` par la migration corrective 044 ; maintenir `prix_cession` distinct, sans le fusionner ni le renommer.

## 6. Findings consolidés F1 → F6

- **F1 (Majeur) — migration 006 non self-contained :** elle utilise `uuid_generate_v4()` sans créer `uuid-ossp`. Correctif proposé : placer `CREATE EXTENSION IF NOT EXISTS "uuid-ossp"` au début de `upgrade()` de 006, avant les créations de tables et defaults concernés.
- **F2 (Critique) — garde de migration 032 :** trois conditions doivent être documentées : nom DB autorisé (`egs_test` ou `egs_local`), existence de `egs_test_user` pour `egs_test`, et cohérence du propriétaire/rôle d’exécution. Sans procédure out-of-band, un nouvel environnement est bloqué.
- **F3 (Moyen) — propriété mixte observée sur `egs_test` :** migrations 001–031 donnent les objets à `postgres`; migrations 032+ donnent les objets à `egs_test_user`. Les droits ne doivent pas être uniformisés par un changement global aveugle.
- **F4 (Positif) — 041 :** l’upgrade de la migration 041 passe sur une base vierge jusqu’au head 041. T4 est un test ; un échec du test ne doit pas être attribué sans preuve à la migration.
- **F5 (Critique) — procédure nouvel hôte incomplète :** les trois prérequis de bootstrap doivent être documentés dans `MIGRATION_DRIFT_AUDIT.md` et la documentation/scripts de déploiement : cible DB/rôle conformes à la garde, extension `uuid-ossp`, et table `alembic_version` préparée au type/capacité requis.
- **F6 (Moyen) — huit propriétés TS fantômes :** `limite_{nord,sud,est,ouest}_{lat,lng}` ne correspondent à aucune colonne backend Lot. `latitude` et `longitude` sont deux alias supplémentaires absents du schéma. Les retirer de `FoncierLot` en LOT 1, ou utiliser uniquement les champs GPS canoniques après mapping explicite.

## 7. Intégrité

- Aucun commit, push, fetch, checkout ou stash n’a été effectué.
- L’index Git est inchangé.
- Seul fichier modifié par cette clôture documentaire : `reports/egs/M03-M_LOT0.5a_SCHEMA_REEL.md` (remplacement de la v3 BLOCKED par la clôture PASS v5).
- Aucun code, aucune migration, aucune configuration, aucun secret et aucun autre rapport n’a été modifié.

## Critère de sortie

**PASS.** Le rapport v5 devient la pièce de référence officielle de LOT 0.5a. Le head 041 est atteint sur la base jetable et les décisions B sont documentées avec les preuves empiriques collectées. LOT 0.5b peut être relancé en s’appuyant sur cette pièce synchronisée.
