# PHASE 10 BIS — Phase E : Audit fichiers suspects

**Date :** 2026-12-02  
**Portée :** recherche de contenu suspect dans l'arbre de travail et l'historique git (tracked + index), à l'exclusion stricte de `.codex/context/server-context.json` (non lu, non comparé, non modifié).  
**Nature :** audit en lecture seule, aucun secret révélé en clair dans ce rapport, aucune modification du dépôt.

---

## 1. Synthèse

L'audit a identifié plusieurs catégories de fichiers suspects :

| Catégorie | Nombre | Gravité | Exemple |
|---|---|---|---|
| Fichier au nom aberrant contenant des identifiants en clair | 1 | Élevée | `.environ.setdefault(...)` |
| Secrets en dur dans des fichiers de configuration de test | 2 | Moyenne | `backend/test_settings.py`, `test_settings_comprehensive.py` |
| Mots de passe par défaut en dur dans des scripts shell | 3 | Moyenne | `scripts/activate-n8n-webhook.sh`, `postgres-local.sh`, `backup-manager.sh` |
| Fichier d'environnement versionné malgré le `.gitignore` | 1 | Faible | `scripts/monitor-config.env` |
| Clé placeholder dans doc d'archive | 1 | Faible | `docs/PRODUCTION_DEPLOYMENT.md` |

Aucune clé privée (`-----BEGIN`) n'a été trouvée dans les fichiers trackés.

---

## 2. Détail des découvertes

### 2.1 Fichier au nom aberrant contenant des identifiants en clair (gravité élevée)

**Fichier :** `.environ.setdefault('JWT_SECRET', '[REDACTED_SECRET]')`  
**État :** tracké et présent sur disque  
**Introduit par :** commit `e8522d09 feat(home): Add project selector and reframe services to client results`  
**Contenu :** lignes de type `identifiant | uuid | rôle | mot_de_passe | actif`, dont :
- `admin-local | ... | admin | [REDACTED] | t`
- `local-user-* | ... | employe | [REDACTED] | t`

Ce fichier a un nom qui ressemble à du code Python (`os.environ.setdefault(...)`) utilisé par erreur comme nom de fichier. Il contient des mots de passe en clair (valeurs omises) associés à des comptes utilisateurs. Il constitue une fuite d'identifiants dans l'historique git.

**Recommandation :** retirer ce fichier du suivi git (`git rm --cached`), l'ajouter à `.gitignore`, et faire tourner les identifiants des comptes concernés s'ils ont été utilisés en dehors du dépot.

---

### 2.2 Secrets en dur dans les fichiers de settings de test (gravité moyenne)

**`backend/test_settings.py`**
- `os.environ["DATABASE_URL"] = "postgresql://[REDACTED_CREDENTIALS]"` — credentials `postgres/postgres` en dur
- `os.environ["LOCAL_AUTH_SECRET"] = "[REDACTED_SECRET]"` — secret d'auth en dur
- login test : mot de passe `[REDACTED_SECRET]` en dur

**`backend/test_settings_comprehensive.py`** — mêmes motifs (même valeur `LOCAL_AUTH_SECRET`, même schéma de connexion).

Ces fichiers sont destinés aux tests, mais contiennent des secrets et credentials en dur qui apparaissent dans l'historique git. Ils ne doivent pas contenir de valeurs de production.

**Recommandation :** remplacer ces valeurs par des variables d'environnement injectées à l'exécution ou des valeurs aléatoires générées à la volée (`secrets.token_urlsafe`).

---

### 2.3 Mots de passe par défaut en dur dans les scripts shell (gravité moyenne)

| Fichier | Ligne | Motif |
|---|---|---|
| `scripts/activate-n8n-webhook.sh` | 8 | `N8N_PASSWORD` avec valeur par défaut codée en dur (valeur omise) — défaut en dur |
| `scripts/database/postgres-local.sh` | 14 | Mot de passe PostgreSQL codé en dur (valeur omise) |
| `scripts/backup/backup-manager.sh` | 114 | `DB_PASSWORD="${POSTGRES_PASSWORD:-postgres}"` — défaut `postgres` |

Les valeurs par défaut `postgres` et `[REDACTED_SECRET]` sont prévisibles et apparaissent dans l'historique git.

**Recommandation :** ne pas fournir de défaut devinable ; exiger la variable d'environnement ou générer une valeur aléatoire à l'exécution.

---

### 2.4 Fichier d'environnement versionné malgré le `.gitignore` (gravité faible)

**Fichier :** `scripts/monitor-config.env`  
**État :** tracké (présent dans `git ls-files`)  
**Problème :** `.gitignore` contient la règle `.env.*` qui devrait exclure ce fichier, mais il est néanmoins versionné (ajouté avant la règle ou forcé). Le contenu actuel ne révèle pas de secret en clair (webhooks/tokens commentés), mais le fichier reste une cible de fuite potentielle si des valeurs réelles y sont ajoutées.

**Recommandation :** retirer du suivi git (`git rm --cached`) ou s'assurer qu'il reste un exemple sans valeurs réelles.

---

### 2.5 Clé placeholder dans la documentation d'archive (gravité faible)

**Fichier :** `docs/PRODUCTION_DEPLOYMENT.md` (ligne 62)  
**Contexte :** document marqué archive (ancienne pile Supabase/Kong)  
**Contenu :** `VITE_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...` (tronqué, visiblement un exemple/placeholder)

**Recommandation :** aucune action urgente (document d'archive), mais remplacer par une mention générique pour éviter toute confusion.

---

## 3. Ce qui n'a pas été trouvé (négatifs utiles)

- Aucune clé privée (`-----BEGIN ...`) dans les fichiers trackés.
- Aucun token de type `sk-`, `ghp_`, `glpat-` dans les fichiers trackés (hors `.codex/context/server-context.json`, exclu).
- Aucun JWT réel complet (les occurrences `eyJ` sont des hashs d'intégrité `package-lock.json` ou des placeholders tronqués).

---

## 4. Fichier strictement protégé (exclu de l'audit)

**`.codex/context/server-context.json`** — état runtime Docker local (statuts de conteneurs, empreintes de volumes, points de montage, horodatages). Non lu, non comparé, non diffé, non modifié, non supprimé, conformément à la règle de protection. Cet fichier n'est pas tracké (volontairement hors Git).

---

## 5. Recommandations globales

1. **Supprimer le fichier aberrant** `.environ.setdefault(...)` du suivi git et faire tourner les identifiants qu'il contient.
2. **Dé-secreter les fichiers de test** : remplacer les secrets en dur par des variables d'environnement ou des générations aléatoires.
3. **Supprimer les défauts de mot de passe devinables** (`postgres`, `[REDACTED_SECRET]`) des scripts shell.
4. **Mettre à jour `.gitignore`** et retirer `scripts/monitor-config.env` du suivi git.
5. **Ajouter un hook de pré-commit / secret-scanning** (ex. `pre-commit-secret-guard.sh` déjà présent) pour bloquer tout nouvel ajout de secret en dur.
6. **Vérifier l'historique git** (`git log -p --all`) pour s'assurer qu'aucun de ces secrets n'a été poussé sur une branche distante partagée sans rotation.

---

**Fin de Phase E.** Toutes les observations sont issues de lecture directe de l'arbre de travail et de `git ls-files` / `git log` / `git show`, à l'exclusion de `.codex/context/server-context.json`. Aucun secret n'a été révélé en clair dans ce rapport.
