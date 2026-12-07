# Proposition de correction — Secrets, conteneur PostgreSQL local et backups

**Projet :** EGS / GNAMBA ERP  
**Date :** 2026-12-05  
**Phase :** 2 — Proposition de correction (aucune modification de fichier à ce stade)  
**Lien :** voir `AUDIT_SECRETS_BACKUPS_SCRIPTS.md` pour les preuves et anomalies (A1-A10)

---

## 1. Objectif

Garantir :
- un mot de passe PostgreSQL stable et persistant ;
- une configuration cohérente entre `postgres-local.sh` et `backup-manager.sh` ;
- aucune génération aléatoire à chaque exécution ;
- aucune fausse annonce du mot de passe lors du redémarrage d'un conteneur existant ;
- un chargement fiable de la configuration par cron ;
- une correction de l'ordre des branches `case` dans le scheduler ;
- une transmission explicite de `N8N_PASSWORD` ;
- une initialisation des tests Python reproductible et cohérente.

---

## 2. Règles de conduite (contraintes de l'audit)

- Aucun `docker compose up`, `docker run`, `docker start` ou `docker stop`.
- Aucun reset PostgreSQL, suppression de conteneur ou de volume.
- Aucune modification de mot de passe en base.
- Aucune modification de fichier source ou de configuration avant autorisation explicite.
- Aucun changement de `.env` ou `.env.server`.
- Aucun commit, push, déploiement ou migration.
- Ne pas toucher aux 17 suppressions indexées ni aux rapports M03/M04 existants.
- Ne jamais afficher les valeurs des secrets.

---

## 3. Corrections proposées par fichier

### 3.1 `scripts/database/postgres-local.sh`

**Anomalies visées :** A1, A2, A3, A4 (partiellement).

**Principes :**
1. Charger `.env.server` puis `.env` en début de script (fonction `load_env` sourçant `POSTGRES_PASSWORD`), afin que le mot de passe provienne d'une source de référence unique et persistante.
2. Ne pas générer de mot de passe aléatoire : si `POSTGRES_PASSWORD` est absent, le script échoue explicitement avec un message invitant à définir la variable (pas de `head -c 24 /dev/urandom`).
3. Ne pas afficher le mot de passe en clair dans `cmd_start` / `cmd_status` (afficher uniquement l'URL structurelle sans le secret, ou inviter à consulter `.env.server`).
4. Sur conteneur existant (`docker start`), ne pas recalculer ni réannoncer un mot de passe différent : le mot de passe du conteneur est celui de sa création, issu de `POSTGRES_PASSWORD`.
5. Rendre `cmd_backup` explicite en passant `PGPASSWORD="$PASSWORD"` (ou `POSTGRES_PASSWORD`) au lieu de s'appuyer implicitement sur `trust`.

**Cadre de modification (à appliquer après autorisation) :**
- Ajouter `load_env()` sourçant `${PROJECT_DIR}/.env.server` sinon `${PROJECT_DIR}/.env`, extrayant `POSTGRES_PASSWORD`.
- Remplacer la ligne 14 par une lecture de `POSTGRES_PASSWORD` avec `:?` si absent.
- Supprimer l'affichage du mot de passe dans `cmd_start` (ligne 67) et `cmd_status` (ligne 107).
- Ne pas repasser `-e POSTGRES_PASSWORD` au `docker start` de redémarrage (ligne 45).
- Ajouter `PGPASSWORD="$PASSWORD"` à la commande `pg_dump` de `cmd_backup` (ligne 166).

### 3.2 `scripts/backup/backup-manager.sh`

**Anomalies visées :** A4 (cohérence), A5.

**Principes :**
1. `resolve_local_connection` doit utiliser le même port (54322), base (`postgres`) et utilisateur (`postgres`) que `postgres-local.sh`, et lire `POSTGRES_PASSWORD` depuis l'environnement chargé par `load_env`.
2. Conserver le `:?` sur `POSTGRES_PASSWORD` (échec explicite plutôt que fallback silencieux sur `postgres`).
3. `load_env` exporter les variables sourcées (`set -a` / `export`) pour qu'elles soient visibles des sous-processus (`pg_dump`, `psql` via `PGPASSWORD`).
4. `cmd_restore` : éviter la collision de nom lors de la décompression (utiliser un répertoire temporaire dédié via `mktemp -d`).

**Cadre de modification (à appliquer après autorisation) :**
- Dans `load_env`, ajouter `set -a` avant le `source` et `set +a` après, ou préfixer les variables d'un `export`.
- S'assurer que `resolve_local_connection` cible le port 54322 / base `postgres` / user `postgres` (déjà le cas, à maintenir).
- Dans `cmd_restore`, décompresser dans un répertoire temporaire isolé.

### 3.3 `scripts/backup/backup-scheduler.sh`

**Anomalies visées :** A6, A7.

**Principes :**
1. Corriger l'ordre des branches `case` : placer `weekly)` **avant** `daily|*)` afin que l'option `weekly` soit atteinte.
2. La ligne cron installée doit inclure le chargement de l'environnement : préfixer la commande par un sourcing de `.env.server` (ou `.env`) et un `cd "$PROJECT_DIR"`, avec un `PATH` minimal explicite.
3. Conserver le retrait des anciens jobs EGS avant installation (idempotence).

**Cadre de modification (à appliquer après autorisation) :**
- Réordonner le `case` : `hourly)`, `weekly)`, `daily|*)`.
- La ligne cron devient du type : `0 2 * * * . "$PROJECT_DIR/.env.server" 2>/dev/null || . "$PROJECT_DIR/.env" 2>/dev/null; cd "$PROJECT_DIR"; export POSTGRES_PASSWORD; ...` (à adapter selon la syntaxe shell POSIX compatible cron).
- Ajouter `PATH=/usr/local/bin:/usr/bin:/bin` et rediriger les logs vers un fichier dans le projet (droits utilisateur) plutôt que `/var/log/egs-backup.log`.

### 3.4 `scripts/activate-n8n-webhook.sh`

**Anomalie visée :** A8.

**Principes :**
1. Charger `.env.server` puis `.env` en début de script pour sourcer `N8N_PASSWORD` (transmission explicite, pas d'export manuel requis).
2. Conserver le `:?` sur `N8N_PASSWORD` (échec explicite si absent).
3. Utiliser `$N8N_HOST` pour l'URL de test du webhook (ligne 58) au lieu de l'URL en dur.

**Cadre de modification (à appliquer après autorisation) :**
- Ajouter `load_env()` sourçant `${PROJECT_DIR}/.env.server` sinon `${PROJECT_DIR}/.env`, extrayant `N8N_PASSWORD`.
- Remplacer `http://127.0.0.1:5678/webhook/...` (ligne 58) par `"$N8N_HOST/webhook/..."`.

### 3.5 `backend/test_settings.py` et `backend/test_settings_comprehensive.py`

**Anomalies visées :** A9, A10.

**Principes :**
1. Rendre `INITIAL_ADMIN_PASSWORD` déterministe et reproductible : utiliser une valeur de référence définie dans `.env` / `.env.server` (via `os.environ.setdefault` avec une valeur par défaut fixe documentée, non `secrets.token_urlsafe`), ou exiger la variable via `os.environ["INITIAL_ADMIN_PASSWORD"]` avec un message d'erreur explicite.
2. Aligner `DATABASE_URL` par défaut sur l'instance PostgreSQL locale cible (port et base cohérents avec `postgres-local.sh`, ou documenter le port de la stack compose).
3. Lever explicitement si `INITIAL_ADMIN_PASSWORD` est absent, plutôt que de générer une valeur aléatoire à chaque import.

**Cadre de modification (à appliquer après autorisation) :**
- Remplacer `secrets.token_urlsafe(24)` par une valeur par défaut fixe et documentée (ex. valeur de référence dans `.env.example`), ou exiger la variable d'environnement.
- Aligner `DATABASE_URL` par défaut sur l'instance locale ciblée (à préciser selon le choix d'instance unique).

---

## 4. Recommandation d'architecture (non bloquante)

Le dépôt maintient deux topologies PostgreSQL locales distinctes (`postgres-local.sh` sur 54322/base `postgres` et stack `docker-compose.yml` sur 5433/base `egs_local`). Cette dualité est source de confusion (A4). Il est recommandé, dans un cycle ultérieur, de converger vers une instance locale unique documentée, avec un seul port, une seule base et un seul volume, partagée par `postgres-local.sh`, `backup-manager.sh` et les tests Python. Cette convergence est classée **HOLD** (non bloquante pour ce cycle).

---

## 5. Plan de tests de validation (à exécuter après application et autorisation)

| ID | Test | Critère de succès |
|----|------|-------------------|
| T1 | `postgres-local.sh start` avec `POSTGRES_PASSWORD` défini | Conteneur démarré ; URL affichée sans le secret en clair ; cohérente avec le mot de passe du conteneur |
| T2 | `postgres-local.sh status` sur conteneur existant, deux runs consécutifs | Mot de passe/URL stable, pas de régénération aléatoire |
| T3 | `backup-manager.sh backup local --full` avec `POSTGRES_PASSWORD` dans `.env.server` | Fichier `.sql.gz` valide + symlink `latest.sql.gz` |
| T4 | `backup-manager.sh backup local --full` avec `POSTGRES_PASSWORD` absent | Échec explicite, aucun fichier de backup produit |
| T5 | `backup-scheduler.sh install weekly local` | Ligne cron contient `weekly` (pas `daily`) et inclut le chargement de l'environnement |
| T6 | `activate-n8n-webhook.sh` avec `N8N_PASSWORD` depuis `.env`/`.env.server` | Authentification OK, workflow activé, URL de test via `$N8N_HOST` |
| T7 | `test_settings.py` et `test_settings_comprehensive.py` exécutés deux fois | `INITIAL_ADMIN_PASSWORD` identique d'un run à l'autre ; login réussit (reproductible) |
| T8 | Aucun secret en clair dans stdout/logs des scripts modifiés | Zéro occurrence de valeur de mot de passe affichée |

---

## 6. Critères PASS / HOLD / BLOCKED

**PASS (tous requis) :**
- Aucun secret en dur ni généré aléatoirement à chaque run dans les 6 fichiers.
- `postgres-local.sh` charge `.env.server`/`.env` et utilise `POSTGRES_PASSWORD` de façon persistante.
- Pas de fausse annonce du mot de passe sur redémarrage de conteneur existant.
- `backup-scheduler.sh` : option `weekly` fonctionnelle ; ligne cron charge l'environnement.
- `activate-n8n-webhook.sh` : `N8N_PASSWORD` transmis explicitement depuis `.env`/`.env.server`.
- `test_settings*.py` : initialisation admin reproductible et `DATABASE_URL` cohérent.
- Tests T1-T8 verts ; aucun secret en clair affiché.

**HOLD (bloquant partiel) :**
- Convergence des deux topologies PostgreSQL locales (port/base/volume uniques).

**BLOCKED (bloquant total) :**
- Un secret apparaît en clair dans les scripts ou leurs logs/stdout.
- Le backup local en cron peut échouer silencieusement sans `POSTGRES_PASSWORD`.
- `INITIAL_ADMIN_PASSWORD` reste aléatoire et non reproductible.
- L'option `weekly` du scheduler reste inatteignable.

---

## 7. Conclusion

Cette proposition traite les anomalies A1 à A10 identifiées en Phase 1 sans modifier aucun fichier à ce stade. L'application des corrections est soumise à autorisation explicite, conformément aux règles d'intervention du projet (aucune opération irréversible sans validation, aucun changement de `.env`/`.env.server`, aucun commit ni déploiement).
