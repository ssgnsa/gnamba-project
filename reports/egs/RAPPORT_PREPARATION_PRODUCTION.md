# Rapport de qualification — Préparation production (EGS / GNAMBA)

Date : 2026-11-30
Branche : `refonte/foncier-v2`
Aucun commit, aucun push, aucun déploiement, aucune modification de production n'a été effectué durant cette phase.

---

## 1. Contexte

Phase 1 de la mission "Pilotage production" : vérifications et qualification du module Foncier avant mise en production. Cette phase couvre l'exécution des suites de tests backend et frontend, la vérification des corrections de sécurité (lockout, headers), et le constat des arbitrages métier encore en attente.

---

## 2. Résultats des tests

### Backend (suite complète, base SQLite isolée)

| Indicateur | Valeur |
|---|---|
| Total | 337 |
| Passés | 321 |
| Échoués | 1 |
| Skippés | 15 |

L'unique échec est **pré-existant** et non lié aux modifications de cette session :

- `tests/test_deployment_readiness.py::test_readiness_requires_an_alembic_revision`
- Cause : le test compare une révision figée `"040_villages_partial_unique"` à la tête réelle de la chaîne Alembic (`041_add_foncier_sync_queue`, déjà committée sur la branche avant cette session).
- Décision : non corrigé (pas de modification de test, pas de réversion de migration). À reprendre quand la tête Alembic sera stabilisée.

Les modules d'authentification (test_auth_api, test_password_lifecycle_security, test_api_security, test_v1_api) qui comptaient des échecs lors du précédent relevé passent désormais.

### Frontend (Vitest, `src/**/*.{test,spec}.{ts,tsx}`)

| Indicateur | Valeur |
|---|---|
| Fichiers de test | 45 |
| Tests | 182 |
| Passés | 182 |
| Échoués | 0 |

Toute la suite frontend est verte.

### Module Foncier (SQLite isolé)

| Fichier | Passés | Skippés | Échoués |
|---|---|---|---|
| tests/test_foncier_security.py | 24 | 0 | 0 |
| tests/test_foncier_attestations_api.py | 5 | 0 | 0 |
| tests/test_foncier_village_crud.py | 0 | 1 | 0 |
| tests/test_foncier_csv.py | inclus dans le total backend | — | — |
| tests/test_foncier_pdf_priority2.py | inclus dans le total backend | — | — |
| tests/test_foncier_sync_conflict.py | 17 | 0 | 0 |

Le test skipped (`test_foncier_village_crud.py`) nécessite `EGS_ALLOW_FONCIER_INTEGRATION=1` et une base PostgreSQL dont le nom se termine par `_test`.

### Sécurité (vérifications ciblées)

- `tests/test_account_lockout.py` : tous passés, dont `test_echecs_expirés_quand_fenetre_depassee` (fix du `_lockout_identifier` sur `InMemoryAuthStateRepository`).
- `tests/test_security_headers.py` : 4 tests passés (HSTS uniquement en HTTPS, en-têtes présents et conformes).
- `tests/test_foncier_security.py` : 24/24 passés (lectures privées rejetées pour anonymes, contrôle de rôle, journal d'audit conservé après révocation).

---

## 3. Arbitrages métier restants (bloquants production)

Ces items sont documentés dans `reports/egs/LIVRABLE_FONCIER.md` et restent ouverts en attente de décision métier. Aucune route 501/HOLD n'a été débloquée unilatéralement.

| # | Arbitrage | Statut | Conséquence technique |
|---|---|---|---|
| 1 | Formats CSV import/export (Foncier) | OPEN | Routes 501 (HOLD) |
| 2 | Génération/téléchargement PDF attestation | OPEN | Routes 501 (HOLD) |
| 3 | Export journal d'audit PDF/CSV | OPEN | Routes 501 (HOLD) |
| 4 | Conflits de synchronisation hors ligne | IMPLÉMENTÉ | Route résolution implémentée (commit 50cfb51e) : contrôle territorial (403), version optimiste (409), validation par champ (422). Tests SQLite uniquement (17/17) ; tests PostgreSQL à planifier. |
| 5 | Matrice de permissions rôle × fonction Foncier | PARTIELLEMENT IMPLÉMENTÉ | `foncier.validate`/`archive`/`deliver`/`revoke` appliqués au niveau service ; `foncier.access.manage` réservé admin. Matrice complète (read/create/update/export/configure/audit.*) encore OPEN. |
| 6 | Confidentialité publique attestation | APPROVÉ | Implémenté et testé (proprietaire vide) |

---

## 4. Aptitude à la production

**NON confirmée.**

Les tests techniques (backend + frontend) sont globalement verts, mais la mise en production est bloquée par les arbitrages métier OPEN (CSV, PDF, journal d'audit) et par la matrice de permissions incomplète. Aucune route 501 n'a été ouverte sans décision métier.

---

## 5. Contraintes respectées (Phase 1)

- Aucun commit, aucun push, aucun déploiement, aucune modification de production.
- Aucune opération destructive sans preuve et justification.
- PostgreSQL + Alembic reste la source de vérité du schéma ; aucune migration DB exécutée simplement pour résoudre une erreur apparente.
- Aucun secret, token ou mot de passe exposé.
- Aucune authentification ou permission contournée.
- Aucune confiance dans le frontend pour une autorisation.
- Aucune protection de sécurité supprimée pour faire passer un test.
- Les tests non exécutés sont déclarés NON EXÉCUTÉS (jamais présentés comme passés).

---

## 6. Recommandations

1. Rendre les arbitrages métier OPEN (CSV, PDF, journal d'audit) avant de lever les HOLD sur les routes 501.
2. Compléter la matrice de permissions rôle × fonction Foncier.
3. Planifier les tests PostgreSQL pour la résolution de conflits de synchronisation (actuellement SQLite uniquement).
4. Reprendre l'échec pré-existant `test_deployment_readiness` une fois la tête Alembic stabilisée (041 → cible à confirmer).
5. Mettre à jour ce rapport à chaque nouveau relevé de tests.
