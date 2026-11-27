# SEC-01A-05 — Rapport de diagnostic (Phase B)

**Mission :** Résolution de la divergence d'identité PostgreSQL de l'API GNAMBA  
**Phase :** B — Rapport de diagnostic (lecture seule, aucune modification)  
**Date :** 2026-11-27  
**Branche :** `refonte/foncier-v2` (HEAD: `1f60296f`)

---

## 1. Constat principal

L'API GNAMBA se connecte à PostgreSQL en tant que **`postgres` (superuser)**, et non en tant que **`egs_app` (rôle applicatif NOSUPERUSER)** déclaré dans la configuration Docker Compose et les fichiers d'environnement.

**Preuves :**
- `docker compose exec egs-api python3` → `current_user=postgres`, `session_user=postgres`, `database=egs_local`
- `docker compose exec -T egs-api python3 -c "from app.core.database import ...; os.getenv('DATABASE_URL')"` → DSN avec `utilisateur=postgres`, mot de passe présent, longueur=114
- `docker compose config --format json` → affiche `DATABASE_URL` avec `utilisateur=egs_app` (divergence entre configuration déclarée et runtime)

## 2. Pourquoi c'est un problème

| Risque | Explication |
|--------|-------------|
| **Privilege escalation** | Le rôle `postgres` est superuser : il peut créer/détruire des bases, modifier des rôles, exécuter `COPY` vers le filesystem, lire n'importe quelle table, etc. Une vulnérabilité dans l'API (SQL injection, RCE) donne un accès complet à PostgreSQL. |
| **Contournement RLS** | `postgres` contourne toutes les politiques Row Level Security. Si des politiques RLS existent sur des tables sensibles, elles sont inopérantes quand l'API agit comme `postgres`. |
| **DDL runtime non contrôlé** | `project_repository.py:14` exécute un `CREATE TABLE` inconditionnel à chaque instantiation. En tant que `postgres`, cela réussit silencieusement. En tant que `egs_app`, cela pourrait échouer (selon les privilèges) ou créer des objets appartenant au mauvais propriétaire. |
| **Non-conformité à l'architecture cible** | `migration_runner.py` et le script `postgres-init/10-create-application-role.sh` définissent `egs_app` comme le rôle applicatif unique. L'API ne l'utilise pas, créant une architecture parallèle (identité dupliquée). |

## 3. Divergence de configuration (Docker Compose)

La configuration Compose déclarée (`docker compose config`) résout `DATABASE_URL` avec `utilisateur=egs_app`, mais le conteneur en cours d'exécution a `utilisateur=postgres`.

**Cause probable :** Le conteneur a été démarré avec une valeur de `DATABASE_URL` différente de celle actuellement dans les fichiers (variable d'environnement shell au moment du `docker compose up`, ou valeur injectée par `env_file: .env.server` qui diffère de `.env`). La commande `docker compose config` montre l'état actuel des fichiers, pas l'état du conteneur déjà lancé.

**Fichiers concernés :**
- `.env` ligne 103 : `DATABASE_URL=postgresql://egs_app:EmSugdoSPkLsxQwkR5r+kaz1lebBEDJrbBj9oc+glsk@egs-postgres:5432/egs_local`
- `.env.server` ligne 52 : `DATABASE_URL=postgresql://egs_app:51c4510f...@egs-postgres:5432/egs_local` (hash différent, même utilisateur)
- `docker-compose.yml` service `egs-api` lignes 31-92 : `env_file: .env.server`, `environment: DATABASE_URL: ${DATABASE_URL:?...}`

**Note :** `docker compose config --format json` affiche `env_file: []` pour le service `egs-api`, ce qui est inattendu compte tenu de la déclaration `env_file: - .env.server` dans `docker-compose.yml`. À investiguer si nécessaire.

## 4. Rôle `egs_app` en base (vérifié)

Le rôle existe et est correctement configuré :
- `rolsuper = false`, `rolcreatedb = false`, `rolcreaterole = false`, `rolcanlogin = true`, `rolbypassrls = false`
- Privilèges DML (SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER) sur **toutes** les tables du schéma `public`
- `GRANT USAGE, CREATE ON SCHEMA public TO egs_app` (permet de créer des objets, ce qui est discutable pour un rôle applicatif)

Le rôle `egs_app` est **prêt à l'emploi** mais **non utilisé** par l'API.

## 5. Chemins DDL runtime identifiés

| Fichier | Ligne | Comportement |
|---------|-------|--------------|
| `backend/app/repositories/project_repository.py` | 14 | `ProjectModel.__table__.create(bind=..., checkfirst=True)` — DDL inconditionnel à chaque instantiation |
| `backend/app/repositories/generic_table_repository.py` | 39-44 | DDL gated par `ALLOW_RUNTIME_SCHEMA_DDL` (défaut `"false"`) |
| `backend/app/infrastructure/sqlalchemy_media_repository.py` | 27-28 | DDL gated par `ALLOW_RUNTIME_SCHEMA_DDL` (défaut `"false"`) |

Le DDL inconditionnel de `project_repository.py` fonctionne car l'API se connecte comme `postgres` (superuser). Passer à `egs_app` rendrait ce chemin risqué (échec silencieux ou création d'objets avec le mauvais propriétaire).

## 6. Moteur SQLAlchemy unique

Un seul moteur est utilisé par tout le code API : `SessionLocal` depuis `app.core.database`. Toutes les routes et tous les repositories partagent la même identité de connexion. Cela signifie qu'un changement de `DATABASE_URL` affecte l'ensemble de l'API d'un seul coup — avantage pour la correction, mais aussi point unique de échec.

## 7. Entrypoint et migration

`backend/entrypoint.sh` exécute `alembic upgrade head` puis `uvicorn app.main:app`. Il n'appelle pas `migration_runner.py` (qui contient les vérifications de sauvegarde et d'approbation, ainsi que le contrôle d'identité `egs_app@egs-postgres:5432/egs_local`). Les migrations s'exécutent donc avec l'identité de connexion de l'API (actuellement `postgres`).

## 8. Conclusion de la Phase A

**L'API se connecte comme `postgres` (superuser) alors que le rôle `egs_app` (applicatif, restreint) existe et est correctement provisionné.** La divergence entre la configuration déclarée (`egs_app`) et le runtime (`postgres`) doit être résolue pour aligner l'API sur l'architecture cible.

---

## 9. Phase C — Arrêt et demande d'autorisation

Conformément à la spécification de mission SEC-01A-05, **aucune modification n'a été apportée** à ce stade. Le présent rapport est le diagnostic de la Phase B.

**Avant de passer à la Phase D (implémentation), une autorisation explicite est requise.** Les corrections prévues incluraient :

1. Aligner `DATABASE_URL` dans le conteneur sur `egs_app` (corriger la source de la divergence : shell env, `.env`, `.env.server`, ou `docker-compose.yml`)
2. S'assurer que `docker compose config` et le conteneur lancé affichent la même identité (`egs_app`)
3. Vérifier que le DDL runtime de `project_repository.py` ne casse pas avec `egs_app` (ou le neutraliser si inutile)
4. Valider que l'API fonctionne entièrement avec `egs_app` (endpoints, migrations, seed)
5. Valider le rollback (retour à `postgres` en cas de problème)

**Authorization requested:** Oui / Non pour procéder à la Phase D (implémentation des corrections).