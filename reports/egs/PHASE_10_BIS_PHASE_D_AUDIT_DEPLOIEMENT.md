# PHASE 10 BIS — Phase D : Audit déploiement

**Date :** 2026-12-02  
**Branche comparée (v2 / refonte/foncier-v2 intégrée) :** `main-next` (HEAD `08187a27`)  
**Branche de référence (main) :** `origin/main` (HEAD `fc283cce`)  
**Nature :** audit en lecture seule, aucun secret exposé, aucune modification du dépôt.

---

## 1. Synthèse

Deux chemins de déploiement coexistent dans le dépôt :

| Ligneage | Workflow CI | Runtime Compose | Script de déploiement | Préflight |
|---|---|---|---|---|
| `main-next` (v2) | `.github/workflows/deploy.yml` ("Build and Deploy") | `docker-compose.yml` | `scripts/deploy-production.sh` | `scripts/validate-prod-deployment.sh` |
| `origin/main` (main) | `.github/workflows/deploy.yml` + `deploy-prod.yml` + `deploy-supabase-functions.yml` | `docker-compose.yml` | `scripts/deploy-production.sh` | `scripts/validate-prod-deployment.sh` |

Les deux branches partagent le même nom de fichier `docker-compose.yml` et `scripts/deploy-production.sh`, mais leur contenu diverge significativement. La branche v2 introduit le pipeline de publication frontend signé (controller + publisher), le générateur `VERSION.json` (`scripts/write-version.mjs`), et une configuration Compose durcie (ports liés à `127.0.0.1`, rôle applicatif non-superutilisateur, TTL courts).

**Fichiers présents uniquement en v2 (absents de `origin/main`) :**
- `scripts/write-version.mjs` — générateur de `VERSION.json` (hashes workspace/artefact, saleté du worktree, `git_ref`)
- `backend/.dockerignore`
- `docker-compose.new-host.yml` — pile isolée pour nouvel hôte
- `scripts/verify-production-runtime.sh`

**Fichiers absents de v2 (présents ou équivalents sur main) :**
- Aucun fichier de déploiement propre à main manque à v2 ; main conserve cependant `deploy-supabase-functions.yml` (Edge Functions Supabase, legacy).

---

## 2. Comparaison des workflows CI/CD

### `.github/workflows/deploy.yml`

| Aspect | v2 (main-next) | origin/main |
|---|---|---|
| Nom | "Build and Deploy" | "Build and Deploy" |
| Déclenchement | push sur `main`/`master`, PR, `workflow_dispatch` | push sur `main`/`master`, PR |
| Node.js | 22 | 18 |
| Supabase JS en dépendance runtime | Interdit (build échoue sinon) | Interdit (message différent) |
| `VITE_SELFHOSTED_MODE` | Doit valoir `"true"` | Non vérifié |
| Variables build API | `VITE_API_URL`, `VITE_LOCAL_API_URL` vérifiées | `VITE_LOCAL_API_URL` uniquement |
| Build frontend | `npm run build` + `validate:frontend --strict` | `npm run build` + `validate:frontend` |
| Artefacts | `dist/` uploadé ; `dist/VERSION.json` vérifié (sha, git_ref) | `dist/` uploadé |
| Backend | Job `backend-validation` : pytest + Alembic `heads`/`history`/`upgrade head`/`check`, extensions `uuid-ossp`, rôle `egs_test_user` | Absent |
| Conteneurs | Job `container-validation` : build images, `docker compose config`, validation nouvel hôte (`test_deploy_new_host.py`, `deploy_new_host.py validate`) | Job `docker-build` : build image Docker, push conditionnel à Docker Hub |
| Déploiement | Job `publish-frontend` : signature frontend via `ops/deploy/controller.sh`, publication vers `gnambaservices.ci`, smoke tests `VERSION.json` + `/api/v1/health` | Job `deploy` : SSH/SCP, `docker compose -f docker-compose.prod.yml`, health check URL |
| Notification | Aucune | Job `notify` (email optionnel) |

**Analyse :** v2 a substitué le déploiement Docker/SSH de main par un pipeline de publication frontend signé, avec validation backend (Alembic) et conteneur plus stricte. main conserve un déploiement Docker classique via SSH et un workflow Supabase Edge Functions séparé (`deploy-supabase-functions.yml`, absent de v2).

### `.github/workflows/deploy-prod.yml` (main uniquement, présent sur les deux branches mais contenu différent)

- main : build/push image `ghcr.io/.../egs-frontend`, déploiement SSH sur `/home/soma/gnamba-project`, `docker compose -f docker-compose.prod.yml`, health check `https://gnambaservices.ci/health`.
- v2 : ce fichier n'est pas utilisé par le pipeline v2 (le déploiement passe par `publish-frontend` + `ops/deploy/controller.sh`).

### `.github/workflows/deploy-supabase-functions.yml` (main uniquement)

Déploie l'Edge Function `send-payment-notification` sur Supabase. Legacy Supabase ; n'a pas d'équivalent en v2 (v2 a supprimé la dépendance runtime `@supabase/supabase-js`).

---

## 3. Comparaison `docker-compose.yml`

| Aspect | v2 (main-next) | origin/main |
|---|---|---|
| PostgreSQL image | `postgres:16-alpine` | `postgres:16-alpine` |
| POSTGRES variables | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, **+ `EGS_DB_APP_PASSWORD`** | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` |
| Port PostgreSQL | `127.0.0.1:5433:5432` (loopback uniquement) | `5433:5432` (toutes interfaces) |
| Init SQL | `docker/postgres-init/10-create-application-role.sh` (rôle applicatif) | Absent |
| Redis | `redis:7-alpine`, pas de port exposé | `redis:7-alpine`, pas de port exposé |
| egs-api variables critiques | `DATABASE_URL`, `LOCAL_AUTH_SECRET`, **`FILEBROWSER_API_URL/USER/PASSWORD`**, `FB_ADMIN_PASSWORD` requis, `INITIAL_ADMIN_PASSWORD` optionnel, TTL access `600s` / refresh `604800s` | `DATABASE_URL`, `LOCAL_AUTH_SECRET`, **`INITIAL_ADMIN_PASSWORD` requis**, TTL access `3600s` / refresh `2592000s` |
| Port egs-api | `127.0.0.1:${API_PORT:-8000}:8000` (loopback) | `${API_PORT:-8000}:8000` (toutes interfaces) |
| Healthcheck egs-api | `/ready` | `/health` |
| egs-web `VITE_API_URL` par défaut | `https://api.gnambaservices.ci/api/v1` | `http://localhost:8000` |
| egs-web `tmpfs` | `/run/egs-runtime` (noexec,nosuid,16m) | Absent |
| Port egs-web | `127.0.0.1:${WEB_PORT:-8080}:80` (loopback) | `${WEB_PORT:-80}:80` (toutes interfaces) |
| filebrowser image | `filebrowser/filebrowser:v2.32.0` (épinglée) | `filebrowser/filebrowser:latest` |
| filebrowser port | `127.0.0.1:8081:80` (loopback) | `8081:80` (toutes interfaces) |
| filebrowser `FB_ADMIN_PASSWORD` | Requis | Absent |
| filebrowser volume hôte | `/home/soma/partage/egs-ged` | `/home/soma/partage` |
| Secrets | Aucun `:latest` sur postgres/redis/filebrowser (filebrowser épinglé) | `filebrowser:latest`, postgres `16-alpine` sans digest |

**Analyse :** v2 durcit l'exposition réseau (ports liés à `127.0.0.1`), ajoute un rôle applicatif PostgreSQL non-superutilisateur, épingle les images, réduit les TTL de tokens, et sépare les credentials FileBrowser. main expose davantage de ports sur toutes les interfaces et utilise des images non épinglées.

---

## 4. Comparaison `scripts/deploy-production.sh`

| Aspect | v2 (main-next) | origin/main |
|---|---|---|
| Génération `VERSION.json` | Delegated to `scripts/write-version.mjs` (`EGS_WRITE_ROOT_VERSION=false npm run build`) | Inline `write_version_file` (bash, hash `sha256sum` de `dist/index.html`) |
| Écriture root `VERSION.json` | Contrôlée par env `EGS_WRITE_ROOT_VERSION` | Toujours copiée à la racine |
| Build frontend | `npm run build` puis `release:check` + `validate:frontend --strict` | `npm run build` puis `release:check` |
| rsync | Sans `--delete` | Avec `--delete` |
| Contrôle pré-build | `configure_production_build_env` : force HTTPS, rejette loopback pour `VITE_API_URL`/`VITE_LOCAL_API_URL` | Aucun contrôle d'URL |
| Worktree propre | Requis (`assert_clean_worktree`) | Non vérifié |
| `VERSION.json` déployé | Vérifié dans `$DEPLOY_DIR` | Vérifié dans `$DEPLOY_DIR` |

**Analyse :** v2 ajoute des gardes de sécurité (HTTPS obligatoire, pas de loopback, worktree propre) et délègue la génération de `VERSION.json` à un script Node dédié produisant un manifeste plus riche (workspace_hash, artifact_hash, git_ref).

---

## 5. Comparaison `scripts/validate-prod-deployment.sh`

| Aspect | v2 (main-next) | origin/main |
|---|---|---|
| Rôle | Préflight lecture seule du contrat de release (v2) | Validateur déploiement tunnel local (Phase 2, legacy Supabase) |
| Fichiers requis | `docker-compose.yml`, `Dockerfile`, `backend/Dockerfile`, `backend/alembic.ini`, `scripts/apply-migrations.sh`, `scripts/verify-production-runtime.sh`, `scripts/deploy-production.sh`, `nginx/nginx-release.conf` | `.env.server`, `docker-compose.prod.secure.yml` (ABSENT du dépôt), `nginx/nginx-production.conf`, SSL `nginx/ssl/` |
| Variables `.env.server` vérifiées | `POSTGRES_PASSWORD`, `DATABASE_URL`, `LOCAL_AUTH_SECRET`, `FB_ADMIN_PASSWORD` | `VITE_SUPABASE_LOCAL_URL`, `VITE_SUPABASE_LOCAL_ANON_KEY`, `VITE_SUPABASE_MODE`, `POSTGRES_PASSWORD`, `JWT_SECRET`, `WOPI_JWT_SECRET`, `WOPI_API_KEY`, `N8N_*`, `SAMBA_*`, `COLLABORA_ADMIN_PASSWORD` |
| Chaîne Alembic | Vérifiée (`alembic heads`, `upgrade head`, `check`) | Non vérifiée |
| Contrat release | `git diff --check`, `release:check` | Non vérifié |
| Images Docker | Non listées (validation Compose uniquement) | `nginx:alpine`, `postgres:16.13-alpine`, `kong`, `filebrowser`, `collabora`, `n8n`, `samba` |
| Certificats TLS | Non vérifiés | Vérifiés (`fullchain.pem`, `privkey.pem`, expiration) |

**Analyse :** Le préflight v2 valide le contrat de release moderne (Alembic, worktree propre, release:check). Le préflight main est orienté legacy Supabase/Kong et référence `docker-compose.prod.secure.yml` qui n'existe plus dans le dépôt (documenté comme archive dans `docs/PRODUCTION_DEPLOYMENT.md`).

---

## 6. Comparaison des Dockerfiles

### `Dockerfile` (frontend)
Identique sur les deux branches : `nginx:alpine@sha256:...`, copie `dist/`, `nginx/nginx-release.conf`, `docker-entrypoint.sh`, healthcheck `/health`.

### `backend/Dockerfile`

| Aspect | v2 (main-next) | origin/main |
|---|---|---|
| Dépendances système | WeasyPrint (pango, cairo, gdk-pixbuf, polices) pour rendu PDF | Aucune |
| Entrée | `entrypoint.sh` | `uvicorn app.main:app` directement |
| Installation dépendances | `pip install -r requirements.txt` | Idem |

**Analyse :** v2 ajoute le support PDF (WeasyPrint) et un entrypoint, cohérent avec le module Foncier (attestation PDF). main est plus minimal.

### `.dockerignore`

- v2 : `.env*`, `.env.server`, `node_modules`, `.vscode`, `backend/.env`, `.DS_Store`, `**/__pycache__/`, `**/*.pyc`, `.venv/`, `venv/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.env.*`
- main : `.env*`, `.env.server`, `node_modules`, `.vscode`, `backend/.env`, `.DS_Store`

v2 est plus complet (exclut les caches Python et environnements virtuels).

---

## 7. Variables d'environnement requises (noms uniquement, sans valeurs)

**v2 — via `docker-compose.yml` / `scripts/deploy-production.sh` :**

Backend (`egs-api`) :
- `POSTGRES_PASSWORD`, `EGS_DB_APP_PASSWORD`, `DATABASE_URL`, `LOCAL_AUTH_SECRET`
- `FILEBROWSER_ADMIN_USER`, `FILEBROWSER_ADMIN_PASSWORD` / `FB_ADMIN_PASSWORD`
- `INITIAL_ADMIN_PASSWORD`, `CORS_ORIGINS`, `PUBLIC_APP_URL`
- `LOCAL_AUTH_ACCESS_TOKEN_TTL_SECONDS`, `LOCAL_AUTH_REFRESH_TOKEN_TTL_SECONDS`
- `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_REQUIRE_HTTPS`, `AUTH_ALLOW_PRIVATE_NETWORK_HTTP`
- `AUTH_LOGIN_RATE_LIMIT`, `AUTH_RESET_RATE_LIMIT`, `AUTH_RATE_LIMIT_WINDOW_SECONDS`, `PASSWORD_RESET_TTL_SECONDS`
- `SQL_ECHO`, `APP_NAME`, `LOCAL_STORAGE_ROOT`, `SMTP_*`

Frontend (`egs-web`) :
- `VITE_API_MODE`, `VITE_API_URL`, `VITE_LOCAL_API_URL`

Orchestration :
- `API_PORT`, `WEB_PORT`, `EGS_DB_APP_PASSWORD`

**main — via `docker-compose.yml` / `scripts/validate-prod-deployment.sh` :**

- `POSTGRES_PASSWORD`, `DATABASE_URL`, `LOCAL_AUTH_SECRET`, `INITIAL_ADMIN_PASSWORD`, `CORS_ORIGINS`, `APP_NAME`
- `VITE_API_MODE`, `VITE_API_URL`, `VITE_LOCAL_API_URL`, `API_PORT`, `WEB_PORT`
- Legacy Supabase/tunnel : `VITE_SUPABASE_LOCAL_URL`, `VITE_SUPABASE_LOCAL_ANON_KEY`, `VITE_SUPABASE_MODE`, `JWT_SECRET`, `WOPI_JWT_SECRET`, `WOPI_API_KEY`, `N8N_USER/PASSWORD/ENCRYPTION_KEY/DB_PASSWORD`, `SAMBA_USERNAME/PASSWORD`, `COLLABORA_ADMIN_PASSWORD`

---

## 8. Fichiers de déploiement spécifiques à chaque branche

**Uniquement en v2 (main-next) :**
- `scripts/write-version.mjs` — manifeste `VERSION.json` enrichi
- `backend/.dockerignore`
- `docker-compose.new-host.yml` — pile isolée nouvel hôte (validée par CI via `test_deploy_new_host.py`)
- `scripts/verify-production-runtime.sh`

**Uniquement sur origin/main :**
- `.github/workflows/deploy-supabase-functions.yml` — Edge Functions Supabase (legacy)
- Références à `docker-compose.prod.secure.yml` et `nginx/nginx-production.conf` (absentes du fichier, archive)

---

## 9. Risques de régression identifiés

1. **`docker-compose.prod.secure.yml` référencé mais absent** — `docs/PRODUCTION_DEPLOYMENT.md` (archive) et le préflight main y font référence ; le fichier n'existe plus dans aucune branche. Le composable actif est `docker-compose.yml`.
2. **`VERSION.json` non tracée** — présente dans l'arbre de travail (build daté 2026-07-07, branche `feat/selfhosted-adapter`), absente des commits. Le build v2 la régénère via `write-version.mjs` ; main via `deploy-production.sh` inline. Risque de manifeste stale si le build n'est pas relancé.
3. **Exposition réseau** — main expose PostgreSQL, API et web sur toutes les interfaces (`0.0.0.0` implicite) ; v2 les restreint à `127.0.0.1`. Un retour en arrière vers main réexposerait les services.
4. **TTL tokens** — main utilise des TTL plus longs (access 1h, refresh 30j) que v2 (access 10 min, refresh 7j). Régression de sécurité en cas de retour.
5. **Images non épinglées** — main utilise `filebrowser:latest` ; v2 épingle `v2.32.0`.
6. **Préflight divergent** — le préflight main vérifie des variables legacy (`JWT_SECRET`, Supabase, N8N, Samba, Collabora) que v2 n'utilise plus ; un script préflight main appliqué à v2 échouerait à tort.

---

## 10. Recommandations

1. Consolider sur le pipeline v2 (Build and Deploy + publish-frontend signé) comme cible de production ; déprécier `deploy-prod.yml` et `deploy-supabase-functions.yml` (legacy Supabase).
2. Supprimer ou mettre à jour les références à `docker-compose.prod.secure.yml` et `nginx/nginx-production.conf` (inexistantes) dans la documentation et les scripts.
3. Garantir que `VERSION.json` est régénérée à chaque build (v2 le fait via `write-version.mjs`) et ne jamais committer un manifeste stale.
4. Maintenir la restriction des ports Compose à `127.0.0.1` et le rôle PostgreSQL non-superutilisateur (`EGS_DB_APP_PASSWORD`).
5. Conserver l'épinglage des images (`filebrowser:v2.32.0`, digestes nginx/postgres).
6. Harmoniser les préfeights : le préflight de production doit valider le contrat v2 (Alembic, worktree propre, release:check) et non les variables legacy Supabase.

---

**Fin de Phase D.** Toutes les observations sont issues de lecture directe des fichiers dans l'arbre de travail et de `git show origin/main:<path>`. Aucun secret n'a été exposé.