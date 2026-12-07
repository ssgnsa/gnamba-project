# PHASE 10 BIS — Livrable final : analyse comparative refonte/foncier-v2 vs origin/main

**Date :** 2026-12-02  
**Branches comparées :** `refonte/foncier-v2` (intégrée dans `main-next`, HEAD `08187a27`) vs `origin/main` (HEAD `fc283cce`)  
**Nature :** analyse comparative en lecture seule. Aucun secret exposé. Aucun merge, aucun déploiement, aucune modification de production.  
**Rapports de phase associés :**
- Phase A : équivalence des commits
- Phase B : comparaison fonctionnelle
- Phase C : analyse VERSION.json
- Phase D : audit déploiement (`PHASE_10_BIS_PHASE_D_AUDIT_DEPLOIEMENT.md`)
- Phase E : audit fichiers suspects (`PHASE_10_BIS_PHASE_E_AUDIT_FICHIERS_SUSPECTS.md`)

---

## 1. Verdict d'ensemble : aptitude à la production

**NON confirmée.**

La branche `refonte/foncier-v2` apporte des apports de sécurité et de fonctionnalité réels (verrouillage de compte, en-têtes de sécurité, module Foncier CSV/PDF, chaîne Alembic jusqu'à 041), mais la mise en production n'est pas levée à ce stade. Les blocages identifiés sont :

| Blocage | Origine | Statut |
|---|---|---|
| Arbitrages métier en attente (CSV, PDF attestation, export audit) | métier | OPEN → routes 501/HOLD |
| Matrice de permissions rôle × fonction Foncier incomplète | métier | PARTIELLEMENT IMPLÉMENTÉ |
| Échec pré-existant `test_deployment_readiness::test_readiness_requires_an_alembic_revision` | technique | HEAD Alembic `041` vs figé `040` |
| Fichier suspect avec identifiants en clair (`.environ.setdefault(...)`) | sécurité | À retirer du suivi git |
| Secrets en dur dans settings de test et scripts shell | sécurité | À corriger |
| Deux chemins de déploiement coexistants (v2 signé vs main Docker/SSH) | technique | À consolider |

Aucune route 501 n'a été ouverte unilatéralement. Aucun merge ni déploiement n'a été effectué.

---

## 2. Phase A — Équivalence des commits

**Constat :** les deux lignées n'ont **aucun ancêtre commun** (`git merge-base --all` vide, historiques non apparentés).

| Indicateur | Valeur |
|---|---|
| Fichiers différents | 457 |
| Insertions | 14 655 |
| Suppressions | 45 529 |
| Commits exclusifs v2 | 154 |
| Commits exclusifs main | 53 |
| Ancêtre commun | Aucun |

Deux commits de même message ont été vérifiés comme équivalents (patchs identiques ou équivalents, différence d'index seulement due aux parents différents) :
- `media(client): harden upload`
- `ci: load auth secret`

**Conséquence :** une fusion directe entre `refonte/foncier-v2` et `main` est bloquée par l'absence d'ancêtre commun. Le blocage de création de PR (`gh pr create` refusé, "no history in common") est cohérent avec cet état. Une reprise nécessiterait une décision d'arborescence (rebase sur main, merge d'histoires sans lien, ou adoption de l'une comme canonique — voir §9).

---

## 3. Phase B — Comparaison fonctionnelle

**Fichiers différenciés (v2 vs main) :**
- `backend/app/api/v1/foncier/router.py`
- `backend/app/services/foncier.py`
- `backend/app/models/foncier.py`

**Fichiers présents uniquement en v2 :**
- `backend/app/services/attestation_pdf.py`
- `backend/app/templates/attestation_villageoise.html`
- `backend/app/middleware/security_headers.py`
- `backend/tests/test_account_lockout.py`
- `backend/tests/test_security_headers.py`
- `backend/tests/test_totp.py`
- `backend/tests/test_foncier_csv.py`
- `backend/tests/test_foncier_pdf_priority2.py`

**Résultats des tests (Phase 0 / Phase 1) :**
- Backend complet : 337 tests, 321 passés, 1 échoué (pré-existant `test_deployment_readiness`), 15 skippés
- Frontend : 182 tests, 182 passés, 0 échoué
- Module Foncier : 29 passés, 1 skippé (nécessite PostgreSQL + `EGS_ALLOW_FONCIER_INTEGRATION=1`)
- Sécurité ciblée : lockout (8/8), headers (4/4), foncier (24/24) — tous verts

**Arbitrages métier OPEN (routes 501/HOLD) :**
1. Formats CSV import/export (Foncier) — routes 501
2. Génération/téléchargement PDF attestation — routes 501
3. Export journal d'audit PDF/CSV — routes 501
5. Matrice de permissions rôle × fonction — partiellement implémentée

---

## 4. Phase C — Analyse VERSION.json

**État du fichier `VERSION.json` :**
- Présent dans l'arbre de travail, mais **build obsolète** : `build_date 2026-07-07`, branche `feat/selfhosted-adapter`, `git_commit d6875613`.
- **Absent des commits** de `refonte/foncier-v2` (commit `65052f50`) et de `origin/main` — fichier non tracké, retiré du suivi en commit `2e8e929`.
- `VERSION.json` est dans `.gitignore` (via `.env.*` / patterns associés) ; il est généré à la build, non versionné.

**Mécanismes de génération :**
- v2 : `scripts/write-version.mjs` (génère un manifeste enrichi : `workspace_hash`, `artifact_hash`, `workspace_dirty`, `git_ref`, `git_commit`) invoqué via `EGS_WRITE_ROOT_VERSION=false npm run build` dans `scripts/deploy-production.sh`.
- main : génération inline bash (`write_version_file`) dans `scripts/deploy-production.sh`, hash `sha256sum` de `dist/index.html`.

**Consommateurs :** 17 références en v2 vs 7 en main (`scripts/deploy-production.sh`, `scripts/write-version.mjs`, `scripts/validate-frontend-release.sh`, workflows CI, `docs/PRODUCTION_DEPLOYMENT.md`, etc.).

**Risque :** un `VERSION.json` stale (daté 2026-07-07) traîne dans l'arbre de travail. Le déploiement v2 le régénère à chaque build, mais il ne doit jamais être committé.

---

## 5. Phase D — Audit déploiement

Voir `reports/egs/PHASE_10_BIS_PHASE_D_AUDIT_DEPLOIEMENT.md`.

**Principaux écarts v2 vs main :**

| Élément | v2 (main-next) | origin/main |
|---|---|---|
| Workflow CI | `deploy.yml` (Node 22, build + backend-validation Alembic + container-validation + publish-frontend signé) | `deploy.yml` (Node 18, build + docker-build + deploy SSH) + `deploy-prod.yml` + `deploy-supabase-functions.yml` |
| Déploiement | Publication frontend signée via `ops/deploy/controller.sh` → `gnambaservices.ci` | Docker image → SSH → `docker compose -f docker-compose.prod.yml` |
| Compose ports | `127.0.0.1:` (loopback) pour postgres/API/web | Toutes interfaces |
| Compose PostgreSQL | + `EGS_DB_APP_PASSWORD`, rôle applicatif, init SQL | `postgres/postgres`, toutes interfaces |
| TTL tokens | access 600s / refresh 604800s | access 3600s / refresh 2592000s |
| filebrowser | épinglé `v2.32.0`, `FB_ADMIN_PASSWORD` requis | `latest` |
| Fichiers spécifiques v2 | `write-version.mjs`, `backend/.dockerignore`, `docker-compose.new-host.yml`, `verify-production-runtime.sh` | — |
| Fichiers spécifiques main | — | `deploy-supabase-functions.yml` (legacy Supabase) |

**Risques de régression :** retour à main réexposerait les services sur toutes les interfaces, allongerait les TTL, utiliserait des images non épinglées, et réintroduirait la dépendance Supabase legacy.

---

## 6. Phase E — Audit fichiers suspects

Voir `reports/egs/PHASE_10_BIS_PHASE_E_AUDIT_FICHIERS_SUSPECTS.md`.

**Découvertes principales :**

1. **Fichier aberrant tracké :** `.environ.setdefault('JWT_SECRET', '[REDACTED_SECRET]')` — contient des identifiants utilisateurs en clair (`[REDACTED]`), introduit dans le commit `e8522d09`. Nom de fichier aberrant (ressemble à du code Python). **À retirer du suivi git.**

2. **Secrets en dur dans les tests :** `backend/test_settings.py` et `backend/test_settings_comprehensive.py` contiennent `DATABASE_URL` (`postgres:[REDACTED]`), `LOCAL_AUTH_SECRET` (`[REDACTED_SECRET]`), et un mot de passe admin en dur.

3. **Mots de passe par défaut dans les scripts :** `scripts/activate-n8n-webhook.sh` (`[REDACTED_SECRET]`), `scripts/database/postgres-local.sh` (`postgres`), `scripts/backup/backup-manager.sh` (`postgres`).

4. **Fichier d'environnement versionné malgré `.gitignore` :** `scripts/monitor-config.env`.

5. **Clé placeholder dans doc d'archive :** `docs/PRODUCTION_DEPLOYMENT.md:62`.

**Négatifs :** aucune clé privée, aucun token `sk-`/`ghp_`/`glpat-`, aucun JWT complet hors placeholders.

---

## 7. Matrice d'équivalence synthétique (commits)

| Domaine | v2 (refonte/foncier-v2) | origin/main | Écart |
|---|---|---|---|
| Historique | 154 commits exclusifs, aucune racine commune | 53 commits exclusifs | Non fusionnables en l'état |
| Module Foncier | Implémenté (041, CSV, PDF, sync queue) | Absent | Nouveau en v2 |
| Sécurité (lockout, headers, TOTP) | Implémenté + testé | Partiel | Nouveau en v2 |
| Déploiement frontend | Signé, controller/publisher | Docker/SSH, legacy | Divergent |
| Déploiement backend/API | FastAPI local, Alembic 041 | FastAPI local, Supabase legacy | Divergent |
| VERSION.json | Généré par `write-version.mjs` | Généré inline bash | Divergent |
| Fichiers suspects | 1 fichier aberrant + secrets tests/scripts | Non audité en profondeur | — |

---

## 8. Risques de régression

1. **Fusion directe impossible** : aucune racine commune. Un merge forcé pourrait produire des conflits massifs (457 fichiers différents, 45 529 suppressions).
2. **Déploiement divergent** : v2 et main utilisent des chemins de déploiement incompatibles (publié signé vs Docker/SSH). Retour à main = régression de sécurité (ports ouverts, TTL longs, images `:latest`).
3. **Identifiants en clair** : le fichier `.environ.setdefault(...)` et les secrets en dur dans les tests/scripts sont dans l'historique git. Si poussés sur une branche distante partagée, ils nécessitent une rotation.
4. **VERSION.json stale** : le fichier présent dans l'arbre (build 2026-07-07) ne reflète pas l'état actuel ; risque de servir une version obsolète si le build n'est pas relancé.
5. **Alembic** : `test_deployment_readiness` figé sur `040_villages_partial_unique` tandis que la tête réelle est `041_add_foncier_sync_queue`. À reprendre quand la tête Alembic sera stabilisée.

---

## 9. Recommandations de reconstruction

### Immédiates (sécurité, avant tout merge)
1. Retirer `.environ.setdefault('JWT_SECRET', ...)` du suivi git (`git rm --cached`) et l'ajouter à `.gitignore` ; faire tourner les identifiants `admin`/`employe` qu'il contient.
2. Supprimer les secrets en dur dans `backend/test_settings.py`, `test_settings_comprehensive.py` et les défauts de mot de passe dans les scripts shell.
3. Retirer `scripts/monitor-config.env` du suivi git ou le vider de toute valeur réelle.
4. Ne jamais committer `VERSION.json`.

### Court terme (consolidation)
5. Choisir une lignée canonique pour la production (v2 avec déploiement signé, ou main avec déploiement Docker/SSH) et déprécier l'autre. Ne pas maintenir deux chemins en parallèle.
6. Supprimer ou mettre à jour les références à `docker-compose.prod.secure.yml` / `nginx/nginx-production.conf` (inexistantes) dans la documentation et les scripts.
7. Lever les arbitrages métier OPEN (CSV, PDF attestation, export audit) avant d'ouvrir les routes 501/HOLD.
8. Compléter la matrice de permissions rôle × fonction Foncier.
9. Planifier les tests PostgreSQL pour la résolution de conflits de synchronisation (actuellement SQLite uniquement).
10. Reprendre l'échec pré-existant `test_deployment_readiness` une fois la tête Alembic stabilisée.

### À ne pas faire
- Aucun merge ni déploiement en production tant que les arbitrages métier ne sont pas levés.
- Aucune opération destructive (migration DB, `git reset`, `git clean`) sans preuve et justification.
- Aucune révocation de protection de sécurité pour faire passer un test.

---

## 10. Conclusion

La branche `refonte/foncier-v2` apporte des fonctionnalités et des correctifs de sécurité substantiels par rapport à `origin/main`, mais les deux lignées n'ont aucun ancestre commun et leurs chemins de déploiement sont divergents. La production n'est pas confirmée : des arbitrages métier sont en attente, des secrets sont encore en dur dans le dépôt, et un fichier suspect contient des identifiants en clair. 

**Avant tout merge vers `main` :** appliquer les recommandations de sécurité (§9 immédiates), lever les arbitrages métier, et choisir une unique lignée de déploiement canonique.

---

**Fin du livrable final (Phase F).** Ce rapport synthétise les phases A à E, toutes menées en lecture seule, sans modification du dépôt, sans exposition de secret, et sans merge ni déploiement.