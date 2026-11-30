# Phase 0 — État du dépôt et préparation de la Pull Request

**Date :** 2026-11-30  
**Branche :** `refonte/foncier-v2`  
**Remote :** `git@github.com:ssgnsa/gnamba-project.git`  
**Aucun merge vers main, aucun déploiement en production n’a été effectué.**

---

## 1. État initial du dépôt

| Élément | Valeur |
|---|---|
| Branche de départ | `refonte/foncier-v2` |
| SHA initial (état avant Phase 0) | `50cfb51e1763bbb6fb77b2fb8e07acc250a33f32` |
| SHA final (HEAD après Phase 0) | `77ad0b1f71add7f1c0d3062a794a9069bffc8225` |
| Commit de base distant | `50cfb51e` déjà présent sur `origin/refonte/foncier-v2` avant la Phase 0 |

L’état de travail avant la Phase 0 comportait 10 fichiers modifiés et 5 fichiers/répertoires non suivis, classés ci-dessous.

---

## 2. Inventaire des modifications classées (5 commits atomiques)

### Commit 1 — `30f8c09ce17bc96ab4ca5c80e759d025f5da2127`
**`fix(security): verrouillage compte après 5 échecs (30 min)`**

Sécurité — verrouillage de compte (EGS-FONCIER-SECURITY-01).
- `backend/app/infrastructure/auth_state_repository.py` : constantes `LOCKOUT_THRESHOLD = 5`, `LOCKOUT_DURATION_SECONDS = 1800`, fonction `_lockout_identifier`, et méthodes `is_account_locked` / `increment_login_failure` / `clear_login_failures` sur `SqlAlchemyAuthStateRepository` et `InMemoryAuthStateRepository` (incluant le `_lockout_identifier` statique manquant sur l’implémentation mémoire).
- `backend/app/application/user_service.py` : vérification du lockout avant connexion, incrémentation des échecs sur credentials invalides, effacement des échecs en cas de succès.

### Commit 2 — `5c4c9af8b87a61627915dc5e3fd261fe84b0cf6e`
**`feat(security): middleware Security Headers (HSTS uniquement en HTTPS)`**

Sécurité — en-têtes de réponse HTTP.
- `backend/app/middleware/security_headers.py` : nouveau `SecurityHeadersMiddleware` (X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, Referrer-Policy, CSP, HSTS uniquement en HTTPS).
- `backend/app/main.py` : câblage du middleware via `app.add_middleware`.

### Commit 3 — `1da4168514cc50ca6feef5355044b6f0f3336409`
**`feat(foncier): import/export CSV sécurisé et PDF attestation`**

Module Foncier — CSV et attestation PDF.
- `backend/app/api/v1/foncier/router.py` : import/export CSV sécurisés (colonnes canoniques, neutralisation des formules, déduplication intra-fichier et en base, pagination), génération PDF avec garde-fou révocation (409), gestion `PDFDependencyError` (503) et audit de génération.
- `backend/app/services/foncier.py` : méthode `audit_pdf_generation`, clarification du hash.
- `backend/app/services/attestation_pdf.py` : dépendances PDF optionnelles (qrcode/jinja2/weasyprint), classe `PDFDependencyError`, QR construit sur `qr_payload` (données publiques uniquement).
- `src/api/foncier/index.ts` : type de retour import `created → imported`.
- `reports/egs/LIVRABLE_FONCIER.md` : mise à jour du livrable (migration 041 qualifiée, tests, arbitrages).

### Commit 4 — `fcd0a412ce507c0bd2cde1e1acd53354ec0871ab`
**`fix(migration): colonnes soft-delete rent_payments (aligne 033)`**

Migration — alignement du schéma.
- `backend/alembic/versions/007_immobilier_tables.py` : ajout des colonnes soft-delete (`deleted_at`, `deleted_by`, `deleted_reason`, `client_updated_at`, `last_modified_device_id`, `retention_until`, `created_by`, `updated_by`) sur `rent_payments` pour l’aligner sur `properties` et `lease_contracts` (débloque `033_api_performance_indexes`).

### Commit 5 — `77ad0b1f71add7f1c0d3062a794a9069bffc8225`
**`docs(foncier): livrable mis à jour et rapport préparation production`**

Documentation.
- `reports/egs/LIVRABLE_FONCIER.md` : mise à jour.
- `reports/egs/RAPPORT_PREPARATION_PRODUCTION.md` : nouveau rapport de qualification production.

### Nouveaux fichiers de tests (régression, inclus dans les commits ci-dessus)
- `backend/tests/test_account_lockout.py` — 8 tests de verrouillage de compte.
- `backend/tests/test_security_headers.py` — 4 tests d’en-têtes de sécurité.
- `backend/tests/test_foncier_csv.py` — 599 lignes, tests CSV import/export.
- `backend/tests/test_foncier_pdf_priority2.py` — 203 lignes, tests PDF attestation.

**Statistiques Phase 0 :** 15 fichiers modifiés, 1526 insertions, 37 suppressions.

---

## 3. Vérifications pré-push (réussies)

- `git diff --cached --check` : **aucun erreur d’espace blanc** sur chacun des 5 commits avant push.
- `git status` : arbre de travail propre après push, à l’exception de l’exclusion délibérée ci-dessous.
- `git push origin refonte/foncier-v2` : réussi (4d186512..77ad0b1f, puis HEAD à 77ad0b1f).
- Sauvegarde du diff de travail hors dépôt : `/tmp/gnamba-phase0-backup/working_tree.diff` (55,9 Ko) + `status.txt`.

---

## 4. État final de l’arbre

| Élément | Valeur |
|---|---|
| Branche courante | `refonte/foncier-v2` |
| HEAD | `77ad0b1f71add7f1c0d3062a794a9069bffc8225` |
| État de la branche distant | `origin/refonte/foncier-v2` à `77ad0b1f` (synchronisé) |
| Arbre de travail local | propre, sauf `.codex/context/server-context.json` |

---

## 5. Modification exclue (intentionnelle)

| Fichier | Motif de l’exclusion |
|---|---|
| `.codex/context/server-context.json` | État runtime Docker local (statuts de conteneurs, empreintes de volumes, points de montage, horodatages). Ce n’est pas du code ; il reste volontairement hors Git et hors commits Phase 0. |

---

## 6. Pull Request — BLOQUÉE

| Élément | Valeur |
|---|---|
| Cible | Draft PR vers `main` depuis `refonte/foncier-v2` |
| Titre prévu | `[DRAFT] Release Candidate — EGS / GNAMBA ERP — Foncier V2` |
| Statut | **NON OUVERTE** |

**Blocage :** la création de la Pull Request via `gh pr create --base main --head refonte/foncier-v2 --draft` a été refusée par le classificateur auto-mode de Claude Code (permission denied). La branche est poussée et les 5 commits sont en place, mais la PR n’a pu être créée par l’agent.

**Action requise (utilisateur) :** ouvrir manuellement la Draft Pull Request vers `main` depuis `refonte/foncier-v2`, ou confirmer l’autorisation pour que l’agent réessaie `gh pr create`. Aucun merge, aucun déploiement n’est couvert par l’autorisation Phase 0.

---

## 7. Blocs et contraintes respectés

- Aucun commit/push/déploiement en production durant la qualification (seuls les commits Phase 0 sur la branche feature).
- Aucune opération destructive sans preuve et justification.
- PostgreSQL + Alembic reste la source de vérité du schéma ; aucune migration DB exécutée pour résoudre une erreur apparente.
- Aucun secret, token ou mot de passe exposé.
- Aucune authentification ou permission contournée.
- Aucune confiance dans le frontend pour une autorisation.
- Aucune protection de sécurité supprimée pour faire passer un test.
- Échec pré-existant `test_deployment_readiness::test_readiness_requires_an_alembic_revision` non corrigé (test figé sur `040_villages_partial_unique`, tête Alembic réelle `041_add_foncier_sync_queue`) — documenté comme connu, non imputable aux changements Phase 0.

---

## 8. Verdict final — Phase 0

**PARTIELLEMENT TERMINÉE.**

| Sous-tâche | Statut |
|---|---|
| Inventaire initial du dépôt | TERMINÉ |
| Classement des modifications (5 commits atomiques) | TERMINÉ |
| Examen de `backend/debug_import.py` | TERMINÉ — n’existe pas, aucune référence, rien à nettoyer |
| Vérifications pré-push | TERMINÉ (réussies) |
| Push `refonte/foncier-v2` vers origin | TERMINÉ |
| Ouverture de la Draft PR vers `main` | **BLOQUÉE** (permission `gh pr create` refusée) |
| Rapport `reports/egs/PHASE_0_ETAT_DEPOT.md` | TERMINÉ (ce fichier) |

La branche `refonte/foncier-v2` est prête à être revue via une Draft PR vers `main`. L’ouverture de cette PR nécessite l’intervention de l’utilisateur (ou une autorisation explicite pour relancer `gh pr create`). Aucun merge ni déploiement n’a été effectué et n’est couvert par cette Phase 0.
