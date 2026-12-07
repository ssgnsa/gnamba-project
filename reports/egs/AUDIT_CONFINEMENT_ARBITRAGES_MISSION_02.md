# AUDIT DE CONFINEMENT — Arbitrages Fonciers Restants (MISSION 02)

**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Mandat** : Audit en lecture seule du confinement des fonctionnalités foncières en attente d'arbitrage métier. Vérifier qu'elles ne peuvent pas être utilisées comme fonctionnalités validées en production.  
**Livrable** : Ce rapport. Aucune modification de code n'a été effectuée.

---

## 1. Contexte et mandat

La branche `main-next` fait état de 7 routes Foncier maintenues en statut `501 HOLD` (en attente d'arbitrage métier) selon les rapports existants (`MODULE_STATUS.md`, `RAPPORT_PREPARATION_PRODUCTION.md`, `AUDIT_ETAT_20261109.md`). Ces routes doivent théoriquement être confinées — inaccessibles en production tant que les arbitrages métier ne sont pas rendus.

Mission 02 a pour objet de vérifier, par lecture seule du code et des rapports, si ce confinement est **réel** (routes bloquées, non appelables, non testées) ou **nominal** (routes implémentées, appelables, testées, mais étiquetées HOLD dans les rapports).

---

## 2. Constat principal : confinement nominal, non réel

**Les 7 routes signalées comme 501/HOLD dans les rapports sont toutes techniquement implémentées dans le backend et appelables depuis le frontend.** Aucun mécanisme de confinement (garde de code, middleware de blocage, retour 501 systématique) n'empêche leur exécution. Le seul "confinement" est l'absence de boutons d'interface exposant certaines d'entre elles, ce qui ne constitue pas une barrière de sécurité : une requête API directe atteint les routes.

### Tableau récapitulatif des 7 routes

| # | Route | Méthode | Rapport dit | Code réel | Frontend appelle | Tests couvrent |
|---|-------|---------|-------------|-----------|------------------|----------------|
| 1 | `/foncier/ilots/{ilot_id}/lots/import` | POST | 501 HOLD (Arbitrage 1 - CSV import) | **Implémenté** (router.py:415) | `lotsApi.import` | `test_foncier_csv.py` |
| 2 | `/foncier/lots/export` | POST | 501 HOLD (Arbitrage 1 - CSV export) | **Implémenté** (router.py:863) | `lotsApi.export` | `test_foncier_csv.py` |
| 3 | `/foncier/attestations/{id}/generate-pdf` | POST | 501 HOLD (Arbitrage 2 - PDF attestation) | **Implémenté** (router.py:981) | `attestationsApi.generatePdf` | `test_foncier_pdf_priority2.py` |
| 4 | `/foncier/attestations/{id}/pdf` | GET | 501 HOLD (Arbitrage 2 - Téléchargement PDF) | **Implémenté** (router.py:1014) | `attestationsApi.downloadPdf` | (via `test_foncier_security.py`) |
| 5 | `/foncier/audit/export-pdf` | POST | 501 HOLD (Arbitrage 3 - Export audit PDF) | **Implémenté** (router.py:1246) | `auditApi.exportPdf` | (aucune) |
| 6 | `/foncier/audit/export-csv` | POST | 501 HOLD (Arbitrage 3 - Export audit CSV) | **Implémenté** (router.py:1246) | `auditApi.exportCsv` | (aucune) |
| 7 | `/foncier/sync/queue/{queue_item_id}/resolve` | POST | 501 HOLD (Arbitrage 4 - Conflits sync) | **Implémenté** (router.py:818) | `syncApi.resolveConflict` | `test_foncier_sync_conflict.py` |

### Preuves dans le code

**Backend** (`backend/app/api/v1/foncier/router.py`) : Toutes les 7 routes ont des implémentations complètes avec logique métier, validation d'accès territorial, gestion d'erreurs et journalisation d'audit. Aucune ne retourne systématiquement 501 Not Implemented.

**Frontend** (`src/api/foncier/index.ts`) : Le client API unifié déclare et appelle les 7 routes via `apiClient.request()`. Les hooks `useFoncierState`, `useFoncierSync`, `useAttestations`, `useFoncierAudit` en dépendent.

**UI** : Les composants `FoncierAttestationGenerator`, `FoncierSyncManager`, `FoncierAuditViewer` retournent `null` (stubs, pas de bouton visible). Cependant, `FoncierLotList` expose déjà les actions Attestation, Archive, Restaurer, et les appels directs aux routes restent possibles via l'API client.

**Tests** : `test_foncier_csv.py` (import/export CSV), `test_foncier_pdf_priority2.py` (PDF, hash, audit, 409/503), `test_foncier_sync_conflict.py` (17 tests sur résolution de conflits), `test_foncier_security.py` (24 tests sécurité dont délivrance, révocation, périmètre territorial) — toutes testent les vraies implémentations, pas des mocks.

---

## 3. Analyse détaillée par arbitrage

### Arbitrage 1 — Formats CSV import/export (lots)

**Statut rapport** : OPEN — Routes 501 HOLD  
**Statut code** : Routes entièrement implémentées

- `POST /foncier/ilots/{ilot_id}/lots/import` — ligne 415 de router.py. Parsing CSV complet, détection de délimiteur, neutralisation d'injection de formules (`=`, `+`, `-`, `@`), vérification de colonnes inconnues, détection de doublons intra-fichier et en base, scoping territorial (403 si village non accessible).
- `POST /foncier/lots/export` — ligne 863 de router.py. Export CSV avec colonnes canoniques, neutralisation d'injection de formules, scoping territorial par village.

**Tests** : `test_foncier_csv.py` couvre délimiteur, neutralisation de formules, colonnes requises, doublons, injection de formules, export avec et sans scoping territorial.

**Risque de contournement** : Aucun bouton d'interface, mais l'endpoint est joignable directement. Un utilisateur authentifié avec un token valide peut importer/exporter des lots CSV sans passer par l'UI.

### Arbitrage 2 — Génération/téléchargement PDF attestation

**Statut rapport** : OPEN — Routes 501 HOLD  
**Statut code** : Routes entièrement implémentées

- `POST /foncier/attestations/{id}/generate-pdf` — ligne 981 de router.py. Génère le PDF à partir de `qr_payload` (ou `verify_url` en fallback), refuse 409 si révoquée, retourne 503 si dépendance PDF manquante.
- `GET /foncier/attestations/{id}/pdf` — ligne 1014 de router.py. Télécharge le PDF généré.

**Tests** : `test_foncier_pdf_priority2.py` couvre `calculate_hash` (empreinte d'intégrité excluant id/timestamps), `render_attestation_pdf` (QR issu de `qr_payload`), `audit_pdf_generation` (action `pdf_generate`), refus 409 si révoquée, 503 si dépendance manquante.

**Risque de contournement** : L'UI `FoncierAttestationGenerator` est un stub (`return null`), mais les routes sont accessibles directement. La génération PDF peut être déclenchée sans interface.

**Risques spécifiques PDF** (voir section 5 ci-dessous) : Aucun modèle officiel n'a été validé. Le hash est une empreinte d'intégrité, pas une signature juridique. Pas de mentions légales, pas d'autorité émettrice identifiée, pas de revocation vérifiable publiquement, pas de mécanisme anti-confusion.

### Arbitrage 3 — Export journal d'audit PDF/CSV

**Statut rapport** : OPEN — Routes 501 HOLD  
**Statut code** : Routes entièrement implémentées

- `POST /foncier/audit/export-pdf` — ligne 1246 de router.py. Exporte le journal d'audit au format PDF.
- `POST /foncier/audit/export-csv` — ligne 1246 de router.py. Exporte le journal d'audit au format CSV.

**Tests** : Aucun test dédié trouvé pour ces deux routes d'export audit.

**Risque de contournement** : L'UI `FoncierAuditViewer` est un stub (`return null`), mais les routes sont accessibles directement via l'API client.

### Arbitrage 4 — Conflits de synchronisation hors ligne

**Statut rapport** : IMPLÉMENTÉ (ouvert à l'origine, route de résolution impliquée)  
**Statut code** : Route entièrement implémentée

- `POST /foncier/sync/queue/{queue_item_id}/resolve` — ligne 818 de router.py. Résolution `local`/`server`/`merge` avec contrôle territorial (403), version optimiste (409), validation par champ (422), allowlist des champs autorisés (`_ALLOWED_LOT_FIELDS`).

**Tests** : `test_foncier_sync_conflict.py` — 17 tests couvrant `apply_payload`, résolution local/server/merge, conflit de version, révocation d'accès pendant l'opération, conservation de l'historique, exclusion des révoquées par défaut, stats territoriales.

**Note** : Cet arbitrage est le seul à avoir été rendu. La route est opérationnelle mais reste marquée HOLD dans certains rapports.

---

## 4. Matrice de permissions rôle × fonction

### Contrôle frontend (AuthContext.tsx — `ACCESS_LEVEL_MODULES`)

| Rôle | Accès module "foncier" | Niveau effectif (`resolveAccessLevel`) |
|------|----------------------|----------------------------------------|
| admin | Oui (`*`) | admin |
| gerant | Oui | gerant |
| secretaire | Oui | secretaire |
| gestionnaire | Oui | gestionnaire |
| ouvrier | Non | employe (par défaut) |
| visiteur | Non | employe (par défaut) |
| employe | Non | employe |

`resolveAccessLevel(role, access_level)` : admin → "admin", gestionnaire → "gestionnaire", sinon `access_level` s'il est valide, sinon "employe".

### Contrôle backend (test_foncier_security.py)

- `has_permission(gestionnaire, "foncier", "read")` → **True**
- `has_permission(employe, "foncier", "read")` → **False**
- Routes anonymes rejetées (401) : `GET /foncier/villages`, `GET /foncier/lots`, `POST /foncier/rpc/log_foncier_audit`
- Délivrance : requiert `foncier.deliver` (gestionnaire minimum, pas validateur)
- Validation : requiert `foncier.validate` (chef/validateur, pas gestionnaire)
- Admin global : peut valider et révoquer sans `UserVillageAccess` individuel

### Écart entre rapport et réalité

Les rapports indiquent une "matrice de permissions partiellement implémentée" avec `foncier.validate/archive/deliver/revoke` appliqués au niveau service. Les tests confirment que ces contrôles fonctionnent. Cependant, **aucune des 7 routes HOLD n'est bloquée par un garde spécifique** — elles reposent sur les contrôles d'authentification et d'accès territorial standards, pas sur un verrou "HOLD" dédié.

---

## 5. Analyse particulière : PDF attestation et risques

### État actuel

Aucun modèle officiel d'attestation coutumière n'a été validé (le rapport `STATUT-MODELE-PDF-ATTESTATION.md` référencé n'existe pas dans le dépôt — le document est manquant). Le statut indiqué dans les rapports est "PDF delivery BLOCKED pending official model", mais le code implémente déjà la génération et le téléchargement PDF.

### Risques identifiés

| Risque | Description | Statut dans le code |
|--------|-------------|---------------------|
| **Hash ≠ signature** | `calculate_hash` est une empreinte d'intégrité (exclut id/timestamps), pas une signature juridique. Non opposéable à un tiers. | Implémenté et testé |
| **Aucun modèle officiel** | Pas de modèle d'attestation coutumière validé par l'autorité compétente. | Non présent (document manquant) |
| **Aucune mention légale** | Pas d'obligation légale affichée sur le PDF. | Non implémenté |
| **Aucune autorité émettrice** | Pas d'identification de l'autorité qui délivre l'attestation. | Partiel (chef_village, validation_chef_nom) |
| **Pas de signature numérique** | Pas de signature numérique sur le document généré. | `signature_numerique` colonne existe mais non exploitée |
| **Pas de timbre officiel** | Pas de timbre/cachet de l'autorité sur le PDF. | Non implémenté |
| **Pas de révocation publique** | Une attestation révoquée reste vérifiable via l'API mais pas de liste publique de révocation. | `statut = revoque` existe, pas de publication |
| **Pas d'expiration vérifiable** | `date_expiration` existe mais pas de contrôle d'expiration dans la vérification publique. | Colonne présente, non exploitée publiquement |
| **Risque de confusion** | Une attestation "valide" (imprimable) n'est pas "délivrée" (authentique publiquement), mais les deux peuvent générer un PDF. | Distinction implémentée (`authentique` = false pour "valide") |

### Recommandation

Ne pas considérer la génération/impression PDF comme une fonctionnalité de production tant qu'aucun modèle officiel n'a été validé et que les mentions légales, autorité émettrice, et mécanisme de révocation publique ne sont pas définis.

---

## 6. Écart entre rapports et code — Constat d'audit

Les rapports existants (`MODULE_STATUS.md`, `RAPPORT_PREPARATION_PRODUCTION.md`, `AUDIT_ETAT_20261109.md`) déclarent les 7 routes comme `501 HOLD` ou "en attente d'arbitrage métier". Le code contredit ces déclarations :

1. **Routes implémentées** : Toutes les 7 routes ont du code fonctionnel dans `router.py`.
2. **Routes appelables** : Le client API frontend (`src/api/foncier/index.ts`) déclare et appelle les 7 routes.
3. **Routes testées** : 4 des 7 routes sont couvertes par des tests d'intégration qui appellent les vraies implémentations.
4. **Aucun garde HOLD** : Aucun middleware, décorateur ou condition de retour 501 n'intercepte ces routes avant exécution.

**Conclusion** : Le confinement est **nominal** (étiqueté dans les rapports) mais **non effectif** (aucune barrière technique). Les fonctionnalités sont utilisables par tout utilisateur authentifié disposant des permissions d'accès au module foncier, même sans bouton d'interface.

---

## 7. Recommandations

1. **Ne pas considérer ces routes comme confinées** : Toute décision de production doit partir du principe que les 7 routes sont accessibles.
2. **Soit lever le HOLD officiellement** (après arbitrage métier rendu), soit ajouter un garde de blocage (retour 501 systématique) dans chaque route jusqu'à ce que l'arbitrage soit rendu.
3. **Ne pas déployer la génération PDF** en production sans modèle officiel validé et mentions légales.
4. **Compléter la matrice de permissions** rôle × fonction pour les opérations export/import/audit.
5. **Ajouter des tests** pour les routes d'export audit (PDF/CSV) actuellement non couvertes.
6. **Planifier les tests PostgreSQL** pour la résolution de conflits de synchronisation (actuellement SQLite uniquement).

---

## 8. Méthodologie et sources

- Lecture de `backend/app/api/v1/foncier/router.py` (7 routes implémentées, lignes 415, 554, 818, 863, 981, 1014, 1246)
- Lecture de `src/api/foncier/index.ts` (client API appelant les 7 routes)
- Lecture de `src/components/FoncierAttestationGenerator.tsx`, `FoncierSyncManager.tsx`, `FoncierAuditViewer.tsx` (stubs `return null`)
- Lecture de `src/components/FoncierLotList.tsx` (UI avec boutons Attestation/Archive/Restaurer)
- Lecture de `src/context/AuthContext.tsx` (`ACCESS_LEVEL_MODULES`, `resolveAccessLevel`, `hasAccess`)
- Lecture des tests backend : `test_foncier_csv.py`, `test_foncier_pdf_priority2.py`, `test_foncier_sync_conflict.py`, `test_foncier_security.py`
- Lecture des rapports : `MODULE_STATUS.md`, `RAPPORT_PREPARATION_PRODUCTION.md`, `AUDIT_ETAT_20261109.md`, `DIAGNOSTIC_FONCIER_ECARTS_DOSSIER.md`
- Aucun commit, push, déploiement ou modification de code n'a été effectué durant cette audit (read-only).
