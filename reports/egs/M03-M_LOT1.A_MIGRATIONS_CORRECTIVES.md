# GNAMBA EGS — M03-M / LOT 1.A
## Migrations correctives 042/043/044 + F1

**Verdict : PASS**  
**Date :** 2026-12-06  
**Branche / HEAD de référence :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`  
**Alembic head après corrections :** `044_rename_lot_prix_catalogue`

Les migrations ont été exécutées sur PostgreSQL 16 dans deux conteneurs temporaires locaux, liés à loopback et utilisant tmpfs. Aucun serveur/base métier n’a été contacté. L’index Git n’a pas été modifié.

## 1. Environnement

- Alembic : `backend/.venv/bin/alembic`, version 1.13.1, Python 3.12 projet.
- Driver : psycopg2 2.9.10 ; DSN `postgresql+psycopg2`.
- Serveur : image `postgres:16`; mot de passe de test éphémère `test`, authentification locale `trust`.
- Rôle créé dans le conteneur : `egs_test_user`, LOGIN, non-superuser.
- Bootstrap effectué sur les bases jetables avec `./.venv/bin/python -m app.core.alembic_version_capacity --apply`.
- Conteneur chaîne complète `egs-m03m-lot1a-20261206`, ID `9d6125639d7ff386457cc8836ed24601c8ab337ba567055a1496ec455a31e109`, port loopback `127.0.0.1:32771`, tmpfs 768 MiB.
- Conteneur cycle isolé de 006 `egs-m03m-lot1a-006-cycle-20261206`, ID `468085e86537d4658d9568ebafc409b567f69da9259529c275001bb5ce3bd891`, port loopback `127.0.0.1:32772`, tmpfs 512 MiB.
- Les deux conteneurs ont été arrêtés et supprimés. Le conteneur préexistant `egs-m03m-lot05a-v4-1796557983` a été laissé intact.

## 2. Migrations créées et topologie

| Fichier | Révision | `down_revision` | Objet |
|---|---|---|---|
| [`042_drop_unused_village_columns.py`](../../backend/alembic/versions/042_drop_unused_village_columns.py) | `042_drop_unused_village_columns` | `041_add_foncier_sync_queue` | Supprime `foncier_villages.statut` et `superficie_totale`; downgrade les recrée nullable. |
| [`043_drop_unused_lot_limits.py`](../../backend/alembic/versions/043_drop_unused_lot_limits.py) | `043_drop_unused_lot_limits` | `042_drop_unused_village_columns` | Supprime seulement les quatre colonnes limites de `foncier_lots`; downgrade les recrée en `TEXT NULL`. |
| [`044_rename_lot_prix_catalogue.py`](../../backend/alembic/versions/044_rename_lot_prix_catalogue.py) | `044_rename_lot_prix_catalogue` | `043_drop_unused_lot_limits` | Renomme `foncier_lots.prix` en `prix_catalogue`, sans doublon; downgrade inverse le rename. |

`alembic heads` retourne un seul head : `044_rename_lot_prix_catalogue`. `alembic history` confirme la chaîne linéaire 041 → 042 → 043 → 044 après le mergepoint existant. Aucun head supplémentaire n’est à fusionner.

## 3. Réécriture de 006 — finding F1

Le changement de `backend/alembic/versions/006_foncier_tables.py` se limite à la création de l’extension au début de `upgrade()` et à un commentaire dans `downgrade()` :

```diff
 def upgrade() -> None:
+    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
+
     # FONCIER_VILLAGES
```

Le downgrade conserve l’extension, qui peut être partagée ou appelée par les defaults d’autres tables :

```python
def downgrade() -> None:
    # Keep uuid-ossp installed: it may be shared and defaults may depend on it.
```

Le reste de 006 n’a pas été modifié.

## 4. Upgrade complet jusqu’à 044

Sur une base `egs_test` fraîche, sans `CREATE EXTENSION` manuel, le bootstrap `alembic_version` puis `./.venv/bin/alembic upgrade head` ont réussi. 006 a créé elle-même `uuid-ossp`; les révisions 001 à 044 ont été exécutées sans erreur, y compris 032 sous la garde autorisant `egs_test` et avec le rôle `egs_test_user` présent.

Vérifications :

```text
alembic current: 044_rename_lot_prix_catalogue (head)
SELECT version_num FROM alembic_version: 044_rename_lot_prix_catalogue
```

La chaîne a aussi été lancée sans extension préinstallée sur une base vierge et a atteint 044. Aucun `DuplicateColumn` ni erreur de migration n’a été observé.

## 5. Downgrade 041 puis upgrade head

Sur `egs_test`, `alembic downgrade 041_add_foncier_sync_queue` a exécuté les downgrades 044, 043 et 042 sans erreur. `information_schema` a alors confirmé le retour de `foncier_lots.prix`, des quatre limites et des deux colonnes Village. Un enregistrement hiérarchique synthétique a été inséré avec `prix=123.45` et `prix_cession=678.90`, puis `alembic upgrade head` a réappliqué 042–044 sans erreur.

Après réapplication, l’assertion booléenne `(prix_catalogue = 123.45 AND prix_cession = 678.90)` a retourné `true`. Le rename préserve donc les deux montants et ne touche pas au prix de cession.

## 6. Cycle d’upgrade/downgrade de 006 sans extension préinstallée

Une seconde base vierge `egs_test2` a été créée sans installer l’extension manuellement. Après bootstrap Alembic :

1. `alembic upgrade 006_foncier_tables` a réussi et a créé `uuid-ossp`.
2. `alembic downgrade 005_parties_activity_logs` a réussi ; `alembic_version` est revenu à 005, les tables Foncier ont été supprimées et `uuid-ossp` est restée installée.
3. `alembic upgrade 006_foncier_tables` a réussi à nouveau ; les tables et l’extension étaient présentes, révision 006 confirmée.

### Limite de la garde 032

Le mandat demandait `alembic upgrade head` depuis zéro sur `egs_test2`. Cette cible est rejetée explicitement par la migration 032, qui n’autorise que `egs_test` ou `egs_local`. Aucune modification ni aucun contournement de 032 n’a été fait. F1 a donc été éprouvé jusqu’à 006 sur `egs_test2`, et toute la chaîne vierge jusqu’à 044 sur `egs_test`, base autorisée par la garde et également dépourvue d’extension préinstallée.

## 7. `information_schema` après upgrade 044

Avant le premier upgrade, `egs_test` était une base nouvellement créée et ne contenait aucun schéma EGS fourni. Après upgrade head :

| Contrôle | Résultat observé |
|---|---|
| `foncier_villages.statut`, `superficie_totale` | Absentes |
| `foncier_lots.limites_nord/sud/est/ouest` | Absentes |
| `foncier_lots.prix` | Absente |
| `foncier_lots.prix_catalogue` | Présente, `NUMERIC`, nullable |
| `foncier_lots.prix_cession` | Présente, `NUMERIC`, nullable, inchangée |
| `foncier_attestations.limites_nord/sud/est/ouest` | Toutes présentes, `TEXT`, nullable |
| `SELECT count(*) FROM foncier_attestations` | Requête réussie, résultat `0` sur la base de test vide |

Les assertions `village_removed`, `lot_legacy_removed`, `prix_catalogue_nullable`, `prix_cession_unchanged` et `attestation_limits_intact` ont toutes retourné `true`.

## 8. Risque de déploiement de 044

044 est un breaking change de colonne et de contrat pour l’API et l’import/export CSV. **Le déploiement exige un redémarrage applicatif coordonné : ancien backend et nouvelle base ne doivent jamais fonctionner ensemble.** Aucun alias silencieux ni colonne doublon n’a été créé. La migration de schéma ne met pas à jour les contrats ORM/Pydantic/DTO/TypeScript ; ces modifications restent hors LOT 1.A et doivent précéder la mise en service de 044.

Les migrations 042 et 043 suppriment des colonnes et leurs downgrades ne restaurent pas les éventuelles valeurs supprimées. Le test sur DB vierge valide le DDL, pas l’absence de données en production. Une sauvegarde restaurable et un préflight agrégé des données restent requis avant leur déploiement sur une base contenant des données.

## 9. Intégrité Git et nettoyage

- Aucun commit, push, fetch, checkout ou stash.
- `git diff --cached --name-only` est resté inchangé ; l’index n’a pas été modifié.
- Changements de code introduits par ce lot : uniquement `006_foncier_tables.py` et les trois nouvelles migrations 042/043/044.
- Seul rapport créé par ce lot : `reports/egs/M03-M_LOT1.A_MIGRATIONS_CORRECTIVES.md`.
- Les modifications locales préexistantes ont été préservées.
- `/tmp` contient des artefacts préexistants d’autres missions ; aucun artefact `lot1a` n’y a été créé ou supprimé.
- Le conteneur de cette mission a été arrêté puis supprimé ; aucun volume persistant n’a été créé.
- Aucun test pytest n’a été lancé ; la validation porte sur les migrations, la révision Alembic et les assertions SQL ci-dessus.

## Critère de sortie

**PASS.** 006 crée l’extension en upgrade vierge et conserve celle-ci au downgrade ; 042/043/044 passent en upgrade, downgrade vers 041 et nouvel upgrade jusqu’à 044. Les colonnes et les valeurs synthétiques vérifiées correspondent aux décisions B, et les limites d’attestation restent intactes. La tentative de head complet sur le nom `egs_test2` a été remplacée par le head complet sur `egs_test`, conformément à la garde non modifiée de 032.
