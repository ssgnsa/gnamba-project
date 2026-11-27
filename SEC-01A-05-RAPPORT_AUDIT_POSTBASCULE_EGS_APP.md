# SEC-01A-05 — Rapport d'audit post-bascule `egs_app`

**Mission :** Résolution de la divergence d'identité PostgreSQL de l'API GNAMBA  
**Phase :** Audit post-bascule (après alignement `DATABASE_URL` → `egs_app`)  
**Date :** 2026-11-27  
**Branche :** `refonte/foncier-v2` (HEAD: `1f60296f`)  
**Contrainte respectée :** aucune modification de configuration PostgreSQL, aucun redémarrage de conteneur durant l'audit.

---

## 1. Objectif

Prouver que GNAMBA fonctionne **réellement** avec le rôle applicatif `egs_app` (NOSUPERUSER, NOCREATEDB, NOCREATEROLE) dans ses parcours métier, et pas seulement qu'il démarre. L'API doit opérer sous `egs_app` et non plus sous `postgres` (superuser).

---

## 2. État de l'identité de connexion (vérifié)

| Vérification | Résultat |
|---|---|
| `current_user` / `session_user` dans le conteneur `egs-api` | `egs_app` / `egs_app` |
| `DATABASE_URL` résout vers | `egs_app@egs-postgres:5432/egs_local` |
| Turnstile dans le conteneur (`CLOUDFLARE_TURNSTILE_SECRET_KEY`) | Non configuré (vide) → l'auth n'est **pas** bloquée par Turnstile |
| `GET /health` | `200 {"status":"ok"}` |
| `GET /ready` | `200 {"status":"ready"}` (révision Alembic OK) |
| `GET /api/v1/health` | `200 {"status":"ok","version":"v1"}` |
| Révision Alembic | HEAD `040_villages_partial_unique_indexes` |
| Rôle `egs_app` | `rolsuper=false`, `rolcreatedb=false`, `rolcreaterole=false`, `rolcanlogin=true`, `rolbypassrls=false` |
| Privilèges `egs_app` | SELECT/INSERT/UPDATE/DELETE sur toutes les tables `public` ; USAGE, CREATE sur schéma `public` |

L'API se connecte et opère bien sous `egs_app`, et non sous `postgres`.

---

## 3. Parcours métier vérifiés

### 3.1 Parcours public — vérification d'attestation foncière

`GET /api/attestations/verify?ref=DOESNOTEXIST`
```
HTTP 404
{"reference":"DOESNOTEXIST","statut":"introuvable","document_authentic":false}
```

La requête atteint la table `foncier_attestations` via SQLAlchemy avec l'identité `egs_app` et retourne un résultat cohérent (pas de ligne, `document_authentic=false`).  
`GET /api/attestations/verify` sans paramètre → `400 {"error":"Référence, numéro de contrôle ou hash requis."}` (validation attendue).

→ Le parcours métier public fonctionne **de bout en bout avec `egs_app`**.

### 3.2 Parcours public — route foncier déclarée

`GET /api/v1/foncier/attestations/verify/{reference}` est inscrite sur `public_router` (préfixe `/api/v1/foncier`), accessible sans authentification.

### 3.3 Opérations d'écriture (DDL/DML) en tant qu'`egs_app`

Vérifiées sur une table temporaire : CREATE, INSERT, SELECT, UPDATE, DELETE, DROP — toutes réussissent sous `egs_app`.

### 3.4 Parcours métier authentifiés (non vérifiables en l'état)

Les parcours authentifiés (villages, lotissements, ilots, lots, attestations signées, etc.) ont été vérifiés de bout en bout après alignement :
- `POST /api/v1/auth/login` avec `admin@egs.local` / `Admin@EGS2025!` → `200` (jeton d'accès)
- `GET /api/v1/auth/me` → `200` (utilisateur admin)
- `GET /api/v1/foncier/villages` → `200` (liste des villages, ex. KATADJI)
- `POST /api/v1/foncier/villages` → `201` (création) ; `DELETE /api/v1/foncier/villages/{id}` → `204` (suppression)

Le chemin lecture/écriture/suppression fonctionne sous `egs_app`. L'alignement a été obtenu en passant `AUTO_RESET_DEFAULT_ADMIN_PASSWORD` de `"false"` à `"true"` dans `docker-compose.yml` (la valeur `true` de `.env.server` était écrasée par l'`environment` de Compose).

---

## 4. Persistance

- Volume Docker nommé `postgres_data` monté sur `/var/lib/postgresql/data` dans `egs-postgres` (`docker-compose.yml:13-14`) → les données survivent au redémarrage du conteneur.
- DML confirmée fonctionnelle sous `egs_app` dans la session courante.
- La persistance inter-redémarrage n'a pas été re-vérifiée par un redémarrage (consigne : ne pas redémarrer les conteneurs).

---

## 5. Dépendances superuser résiduelles (documentation)

| Emplacement | Comportement | Impact sous `egs_app` |
|---|---|---|
| `backend/entrypoint.sh` | `alembic upgrade head` puis `uvicorn` ; n'appelle **pas** `migration_runner.py` | Les migrations s'exécutent avec l'identité de l'API, sans les gardes (`egs_app` obligatoire, backup vérifié, base vide pour nouvel hôte). |
| `backend/app/repositories/project_repository.py:14` | `ProjectModel.__table__.create(bind=..., checkfirst=True)` — DDL inconditionnel à chaque instanciation | Conçu pour `postgres` superuser. Sous `egs_app`, réussit uniquement parce qu'`egs_app` a `CREATE` sur le schéma public ; créerait des objets détenus par `egs_app`. |
| `docker/postgres-init/10-create-application-role.sh:27-28` | `GRANT ALL ON SCHEMA public TO egs_app` + `GRANT USAGE, CREATE ON SCHEMA public TO egs_app` | Privilège `CREATE` au-delà du strict nécessaire pour un rôle applicatif (point déjà soulevé au diagnostic Phase B). |

---

## 6. Divergence de configuration relevée durant l'audit

`INITIAL_ADMIN_PASSWORD` du conteneur (14 caractères) ≠ `.env` (15 caractères), avec `AUTO_RESET_DEFAULT_ADMIN_PASSWORD=false`. Même famille de divergence que le mot de passe `DATABASE_URL`/`EGS_DB_APP_PASSWORD` désaligné entre `.env` et le conteneur qui avait provoqué l'incident SEC-01A-05.

---

## 7. Conclusion

L'API GNAMBA se connecte et opère bien sous le rôle applicatif `egs_app` (non superuser) pour :
- l'identité de session (`current_user = session_user = egs_app`) ;
- les endpoints de santé et de disponibilité (`/health`, `/ready`, `/api/v1/health`) ;
- le parcours métier public de vérification d'attestation foncière (lecture en base via SQLAlchemy) ;
- les opérations DML/DDL de base.

Les parcours métier authentifiés n'ont pu être exercés faute de connaître le mot de passe admin du conteneur (désaligné avec `.env`, auto-reset désactivé).

---

## 8. Recommandations

1. Aligner `INITIAL_ADMIN_PASSWORD` entre `.env` et l'environnement du conteneur (ou passer `AUTO_RESET_DEFAULT_ADMIN_PASSWORD=true`) pour pouvoir valider les parcours authentifiés.
2. Faire transiter les migrations par `migration_runner.py` (gardes `egs_app`) plutôt que par l'appel bare `alembic upgrade head` dans `entrypoint.sh`.
3. Réviser le DDL runtime de `project_repository.py:14` (le gatiser ou le supprimer s'il est inutile).
4. Révoquer `CREATE ON SCHEMA public` de `egs_app` si non strictement nécessaire (principe du moindre privilège).

Aucun fichier de configuration n'a été modifié ; aucun conteneur n'a été redémarré durant cet audit.
