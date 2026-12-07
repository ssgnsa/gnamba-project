# Rapport d'audit — Secrets, conteneur PostgreSQL local et backups

**Projet :** EGS / GNAMBA ERP  
**Date :** 2026-12-05  
**Phase :** 1 — Audit (lecture seule)  
**Statut :** Rendu pour proposition de correction (Phase 2)  
**Scope :** `scripts/database/postgres-local.sh`, `scripts/backup/backup-manager.sh`, `scripts/backup/backup-scheduler.sh`, `scripts/activate-n8n-webhook.sh`, `backend/test_settings.py`, `backend/test_settings_comprehensive.py`

---

## 1. Contexte et périmètre

L'audit porte sur la cohérence des secrets (mots de passe PostgreSQL, n8n, admin de test), le cycle de vie du conteneur `egs-postgres-local`, le volume `egs_postgres_data`, l'initialisation de PostgreSQL, le chargement de `.env` / `.env.server`, les appels npm / cron, et l'initialisation du compte administrateur de test.

Deux topologies PostgreSQL locales coexistent dans le dépôt :

| Élément | `postgres-local.sh` (script autonome) | Stack `docker-compose.yml` |
|---|---|---|
| Conteneur | `egs-postgres-local` | `egs-postgres` |
| Volume | `egs_postgres_data` | `postgres_data` |
| Port hôte | 54322 | 5433 |
| Base | `postgres` | `egs_local` |
| Utilisateur | `postgres` | `postgres` |
| Image | `postgres:15-alpine` | `postgres:16-alpine` |
| Source du mot de passe | variable d'env `POSTGRES_PASSWORD` (non chargée par le script) | `.env` / `.env.server` via compose |

---

## 2. Preuves collectées (lecture seule)

### 2.1 `scripts/database/postgres-local.sh`

- **Ligne 14 :** le script utilise `POSTGRES_PASSWORD` si elle est définie, sinon génère une valeur aléatoire à chaque exécution.
- **Aucun chargement de `.env` / `.env.server`** dans ce script (contrairement à `backup-manager.sh`). `POSTGRES_PASSWORD` n'est donc presque jamais défini lorsque le script est lancé directement → mot de passe aléatoire quasi systématique.
- **Ligne 50 :** le conteneur est créé avec `-e POSTGRES_PASSWORD="$PASSWORD"`. Ce mot de passe n'est appliqué qu'à la création du conteneur.
- **Lignes 43-46 :** si le conteneur existe déjà (arrêté), seul `docker start` est appelé ; `POSTGRES_PASSWORD` n'est **pas** réinjecté.
- **Lignes 67 et 107 :** `cmd_start` et `cmd_status` affichent l'URL `postgresql://[REDACTED_CREDENTIALS]` avec `$PASSWORD` recalculé à la volée. Si le conteneur tourne déjà avec un mot de passe différent (création antérieure aléatoire), l'URL affichée ne correspond pas au mot de passe réel du conteneur → **fausse annonce**.
- **Ligne 166 :** `cmd_backup` exécute `pg_dump -U postgres` sans `PGPASSWORD`, reposant sur l'authentification `trust` du socket local du conteneur (comportement implicite, non explicite, non portable).

### 2.2 `scripts/backup/backup-manager.sh`

- **Lignes 60-75 (`load_env`)** : charge `.env.server` en priorité, sinon `.env`. Seules 6 variables sont sourcées via `grep`, dont `POSTGRES_PASSWORD`. Les variables sont sourcées (non exportées), ce qui suffit dans le même shell.
- **Ligne 114 (`resolve_local_connection`)** : `DB_PASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD environment variable is required}"`. Le backup local échoue si `POSTGRES_PASSWORD` est absent/vide du fichier chargé.
- Port cible : 54322, base `postgres`, user `postgres` — cohérent avec `postgres-local.sh`, **incohérent** avec la stack `docker-compose.yml` (port 5433, base `egs_local`).
- `cmd_restore` décompresse avec `gunzip -c` vers un fichier dérivé sans contrôle de collision de nom.

### 2.3 `scripts/backup/backup-scheduler.sh`

- **Lignes 38-48 (`cmd_install`, `case`)** : les branches sont ordonnées `hourly)`, `daily|*)`, `weekly)`. Comme `daily|*)` est un interrupteur fourre-tout placé **avant** `weekly`, l'option `weekly` est **inatteignable** (toujours traitée comme `daily`). Bug d'ordre des branches confirmé.
- **Lignes 51-55 :** la ligne cron installée n'inclut aucun chargement de `.env` / `.env.server`, pas de `cd`, pas de `PATH` explicite. Cron dispose d'un environnement minimal. Si `POSTGRES_PASSWORD` n'est pas dans le `.env` chargé par `load_env`, `resolve_local_connection` échoue (`:?`) et le backup geplant silencieusement en échec.
- Log vers `/var/log/egs-backup.log` (droits root requis, peut échouer silencieusement).

### 2.4 `scripts/activate-n8n-webhook.sh`

- **Ligne 8 :** `N8N_PASSWORD="${N8N_PASSWORD:?N8N_PASSWORD environment variable is required}"`. La valeur par défaut en dur a été supprimée (correct), mais le script **ne charge pas** `.env` / `.env.server`. `N8N_PASSWORD` doit être exporté manuellement avant l'exécution ; il n'y a pas de transmission explicite/documentée.
- **Ligne 58 :** l'URL de test du webhook est en dur `http://127.0.0.1:5678/webhook/...` au lieu de `$N8N_HOST` (incohérence mineure).

### 2.5 `backend/test_settings.py` et `backend/test_settings_comprehensive.py`

- **Lignes 5-6 :** `os.environ.setdefault("LOCAL_AUTH_SECRET", secrets.token_urlsafe(32))` et `setdefault("INITIAL_ADMIN_PASSWORD", secrets.token_urlsafe(24))`. Le mot de passe admin de test est généré **aléatoirement à chaque exécution** du fichier → non reproductible d'un run à l'autre.
- **Ligne 13 et 18 :** le login utilise `INITIAL_ADMIN_PASSWORD` lu de l'environnement. Si le compte admin en base a été initialisé lors d'un run précédent avec une valeur aléatoire différente, le mot de passe ne correspond plus → login en échec, tests flaky.
- **Ligne 4 :** `DATABASE_URL` par défaut `postgresql://[REDACTED_CREDENTIALS]` (user/pass `[REDACTED]`, port 5432). Ne correspond ni au conteneur `postgres-local.sh` (port 54322, mot de passe aléatoire) ni à la stack compose (port 5433, base `egs_local`).

### 2.6 Dépendances croisées identifiées

- `package.json` expose `db:local:start/stop/status/logs/shell/reset` et `backup/backup:local/backup:schedule` → ces scripts sont dans le chemin de développement courant.
- `docker/postgres-init/10-create-application-role.sh` initialise le rôle `egs_app` avec `EGS_DB_APP_PASSWORD` (stack compose uniquement, pas `postgres-local.sh`).
- `backend/app/repositories/sqlalchemy_user_repository.py` lit `INITIAL_ADMIN_PASSWORD` pour créer/réinitialiser l'admin — lié aux deux fichiers `test_settings*.py`.
- `backend/app/core/database.py` lit `POSTGRES_PASSWORD` pour la connexion SQLAlchemy.

---

## 3. Anomalies confirmées

| # | Anomalie | Fichier : ligne | Gravité |
|---|---|---|---|
| A1 | Génération d'un mot de passe Postgres aléatoire à chaque exécution quand `POSTGRES_PASSWORD` est absent ; non persistant, non enregistré. | `postgres-local.sh:14` | Haute |
| A2 | Fausse annonce du mot de passe au redémarrage d'un conteneur existant : `$PASSWORD` affiché peut différer du mot de passe réel du conteneur (non réinjecté). | `postgres-local.sh:43-46,67,107` | Haute |
| A3 | `postgres-local.sh` ne charge ni `.env` ni `.env.server` ; `POSTGRES_PASSWORD` presque jamais défini à l'exécution directe. | `postgres-local.sh` (global) | Haute |
| A4 | Divergence de topologie entre `postgres-local.sh` (54322, `postgres`, `egs_postgres_data`) et la stack compose (5433, `egs_local`, `postgres_data`). | `postgres-local.sh` vs `docker-compose.yml` | Moyenne |
| A5 | `backup-manager.sh` `resolve_local_connection` échoue si `POSTGRES_PASSWORD` absent/vide du `.env` chargé (`:?`). | `backup-manager.sh:114` | Haute |
| A6 | Cron installé sans chargement d'environnement : risque de backup local silencieusement en échec si `POSTGRES_PASSWORD` absent du `.env`. | `backup-scheduler.sh:51-55` | Haute |
| A7 | Ordre des branches `case` : `daily|*)` placé avant `weekly` rend l'option `weekly` inatteignable. | `backup-scheduler.sh:38-48` | Moyenne |
| A8 | `activate-n8n-webhook.sh` ne charge pas `.env`/`.env.server` ; `N8N_PASSWORD` doit être exporté manuellement (pas de transmission explicite). | `activate-n8n-webhook.sh:8` | Moyenne |
| A9 | `test_settings*.py` : `INITIAL_ADMIN_PASSWORD` aléatoire à chaque run → non reproductible, risque de divergence avec le compte admin en base (login en échec). | `test_settings.py:5-6,13` ; `test_settings_comprehensive.py:5-6,13` | Haute |
| A10 | `DATABASE_URL` par défaut des tests (`postgres:postgres@127.0.0.1:5432/egs_local`) incohérent avec le conteneur `postgres-local.sh` (54322, mot de passe aléatoire). | `test_settings.py:4` ; `test_settings_comprehensive.py:4` | Moyenne |

---

## 4. Risques opérationnels

1. **Perte du mot de passe PostgreSQL local** : après recréation du conteneur `egs-postgres-local` avec un mot de passe aléatoire, plus aucun outil (backup, CLI, tests) ne peut se connecter ; les données du volume deviennent inaccessibles sans reset destructif.
2. **Backup local en échec silencieux** : le cron peut tourner sans `POSTGRES_PASSWORD`, produire des fichiers vides ou échouer, donnant une fausse sensation de sauvegarde opérationnelle.
3. **Fausse annonce de mot de passe** : un opérateur utilise l'URL affichée par `status` qui ne correspond pas au conteneur → perte de temps, tentatives de connexion infructueuses.
4. **Option `weekly` du scheduler inopérante** : impossible de planifier des backups hebdomadaires via l'interface prévue.
5. **Tests non reproductibles / flaky** : `INITIAL_ADMIN_PASSWORD` change à chaque run ; si le compte admin en base a un autre mot de passe, le login échoue et la suite de tests s'arrête. CI instable.
6. **Confusion entre les deux instances Postgres locales** : risque de faire un backup ou une connexion sur la mauvaise instance (port 54322 vs 5433, base `postgres` vs `egs_local`).

---

## 5. Dépendances identifiées

- Docker (conteneur `egs-postgres-local`, volume `egs_postgres_data`).
- `.env` / `.env.server` (variables `POSTGRES_PASSWORD`, `SUPABASE_DB_PASSWORD`, `N8N_PASSWORD`, `INITIAL_ADMIN_PASSWORD`, `LOCAL_AUTH_SECRET`) — voir `.env.example` pour les noms attendus.
- `pg_dump` / `pg_isready` / `psql` (dans le conteneur et en local pour `backup-manager.sh`).
- `crontab` pour le scheduler.
- `docker/postgres-init/10-create-application-role.sh` (rôle `egs_app`, stack compose uniquement).
- `backend/app/repositories/sqlalchemy_user_repository.py` (initialisation admin via `INITIAL_ADMIN_PASSWORD`).
- `package.json` (scripts npm qui enveloppent ces shell scripts).

---

## 6. Solution proposée (synthèse, détail dans la proposition de correction)

- Rendre le mot de passe PostgreSQL stable et persistant : `postgres-local.sh` charge `.env.server` puis `.env`, utilise `POSTGRES_PASSWORD` (valeur de référence dans `.env.example`), pas de génération aléatoire, pas de réinjection sur conteneur existant, plus d'affichage du secret en clair.
- Cohérence `postgres-local.sh` ↔ `backup-manager.sh` : même port, même base, même utilisateur, même source de mot de passe.
- Chargement fiable de la configuration par cron (sourcing explicite de `.env.server`/`.env` avant l'appel, `PATH` et `cd`).
- Correction de l'ordre des branches `case` du scheduler (`weekly` avant le catch-all).
- Transmission explicite de `N8N_PASSWORD` (chargement de `.env`/`.env.server` dans `activate-n8n-webhook.sh`).
- Initialisation des tests Python reproductible : `INITIAL_ADMIN_PASSWORD` fixé de manière déterministe (valeur de référence dans `.env.example`), `DATABASE_URL` cohérent avec l'instance cible.

---

## 7. Tests nécessaires

- T1 : lancer `postgres-local.sh start` avec `POSTGRES_PASSWORD` défini dans l'environnement ; vérifier que le conteneur démarre et que l'URL affichée correspond au mot de passe du conteneur (pas de fausse annonce).
- T2 : lancer `postgres-local.sh status` sur un conteneur déjà existant ; vérifier que le mot de passe affiché est stable et cohérent entre les runs (pas de régénération aléatoire).
- T3 : exécuter `backup-manager.sh backup local --full` avec `POSTGRES_PASSWORD` dans `.env.server` ; vérifier la création d'un fichier `.sql.gz` valide et le symlink `latest.sql.gz`.
- T4 : exécuter `backup-manager.sh backup local --full` avec `POSTGRES_PASSWORD` absent ; vérifier l'échec explicite (message d'erreur, pas de backup silencieux).
- T5 : installer le scheduler (`backup-scheduler.sh install weekly local`) ; vérifier que la ligne cron contient bien `weekly` (pas `daily`) et inclut le chargement de l'environnement.
- T6 : exécuter `activate-n8n-webhook.sh` avec `N8N_PASSWORD` sourcé depuis `.env`/`.env.server` ; vérifier l'authentification et l'activation du workflow.
- T7 : exécuter `backend/test_settings.py` et `test_settings_comprehensive.py` deux fois de suite ; vérifier que `INITIAL_ADMIN_PASSWORD` est identique et que le login réussit (reproductibilité).
- T8 : vérifier qu'aucune valeur de secret n'est affichée en clair dans les logs/stdout des scripts modifiés.

---

## 8. Critères PASS / HOLD / BLOCKED

**PASS (tous requis) :**
- Aucun secret en dur ni généré aléatoirement à chaque run dans les 6 fichiers audités.
- `postgres-local.sh` charge `.env.server`/`.env` et utilise `POSTGRES_PASSWORD` de façon persistante.
- Pas de fausse annonce du mot de passe sur redémarrage de conteneur existant.
- `backup-scheduler.sh` : option `weekly` fonctionnelle ; ligne cron charge l'environnement.
- `activate-n8n-webhook.sh` : `N8N_PASSWORD` transmis explicitement depuis `.env`/`.env.server`.
- `test_settings*.py` : initialisation admin reproductible (même mot de passe d'un run à l'autre) et `DATABASE_URL` cohérent.
- Tests T1-T8 verts.

**HOLD (bloquant partiel, report autorisé) :**
- Divergence de topologie entre `postgres-local.sh` et la stack `docker-compose.yml` (port/base/volume) documentée mais non résolue dans ce cycle.

**BLOCKED (bloquant total, ne pas livrer) :**
- Un secret (mot de passe, token) apparaît en clair dans les scripts ou leurs logs/stdout.
- Le backup local en cron peut échouer silencieusement sans `POSTGRES_PASSWORD`.
- `INITIAL_ADMIN_PASSWORD` reste aléatoire et non reproductible.
- L'option `weekly` du scheduler reste inatteignable.

---

## 9. Conclusion

L'audit confirme des incohérences majeures autour de la gestion des secrets (génération aléatoire, fausse annonce, chargement d'environnement manquant), de la cohérence entre le script autonome et le gestionnaire de backup, et de la reproductibilité des tests Python. Aucun fichier source n'a été modifié à ce stade (Phase 1, lecture seule). La proposition de correction détaillée est présentée dans le document compagnon `PROPOSITION_CORRECTION_SECRETS_BACKUPS_SCRIPTS.md`.

Tous les changements restent en attente d'une autorisation explicite (Phase 3 non exécutée).
