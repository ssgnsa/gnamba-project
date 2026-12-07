# Analyse Juridique et Organisationnelle — Arbitrages Foncier M04

**Référence** : REG-ARBITRAGES-FONCIER-004  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Nature** : Consolidation documentaire — lecture seule, aucune modification de code  
**Mission M04** : Documentation uniquement. Aucun développement, aucune modification de permission, aucune migration, aucun déploiement, aucune levée de HOLD. Aucun arbitrage déclaré CONFIRMÉ sans approbation explicite du maître d'ouvrage. Aucune preuve technique inventée, aucune référence juridique non vérifiable.

---

## 1. Objet et méthode

Ce document consolide, corrifie et harmonise les six arbitrages fonciers instruits lors de la Mission M03. Il constitue la version M04 de l'analyse juridique et organisationnelle. Les quatre documents M03 sont conservés intacts ; ce document ne les modifie pas, il les complète et les corrige là où le code réel contredit les affirmations rapportées.

**Méthode de vérification** : chaque affirmation technique a été recoupée contre le code présent dans le dépôt :
- `backend/app/api/v1/foncier/router.py` (lues en intégralité, 1456 lignes)
- `backend/app/models/foncier.py` (modèles FoncierLot, FoncierAttestation, UserVillageAccess, SyncQueueItem)
- `src/context/AuthContext.tsx` (contrôle frontend, ACCESS_LEVEL_MODULES, resolveAccessLevel, hasAccess)
- `backend/tests/test_foncier_csv.py`, `test_foncier_pdf_priority2.py`, `test_foncier_sync_conflict.py`, `test_foncier_security.py`

---

## 2. Cadre légal et référentiels (vérifiés)

Les références juridiques citées dans M03 sont conservées sans ajout. Aucun nouvel article, aucune nouvelle compétence institutionnelle n'a été inventé.

| Référence | Objet | Statut dans le dépôt |
|-----------|-------|---------------------|
| Loi 98-750 | Domaine foncier rural | Cité, non vérifié indépendamment |
| Décret 2019-266 | CSPGFR | Cité, non vérifié indépendamment |
| Décret 2019-264 | CVGFR, chef de village président | Cité, non vérifié indépendamment |
| Arrêté 744/MINADER/CAB | Modèles officiels d'attestation | Référencé, document `STATUT-MODELE-PDF-ATTESTATION.md` absent du dépôt |
| Loi 2013-450 | Protection des données | Cité, applicable aux exports d'audit contenant des données personnelles |

**Règle M04** : aucune référence juridique n'est présentée comme une obligation légale sans fondement documentaire vérifiable dans le dépôt.

---

## 3. Détail des six arbitrages (version M04)

### 3.1 DEC-CSV-001 — Import/export CSV des lots

**Statut** : PROPOSITION

**Contexte** : L'import et l'export CSV des lots fonciers sont techniquement implémentés (router.py:415 et router.py:554). Le champ `ilot_id` figure dans les colonnes canoniques d'export (`_CSV_CANONICAL_COLUMNS`, router.py:1128). Les colonnes requises sont `numero_lot` et `superficie` (`_CSV_REQUIRED_COLUMNS`, router.py:1132).

**Vérifications techniques effectuées** :
- Colonnes inconnues → rejet 400 (implémenté et testé)
- Colonnes requises manquantes → rejet 400 (implémenté et testé)
- Doublons intra-fichier et en base → rejet (implémenté et testé)
- Superficie > 0 (implémenté et testé)
- Prix >= 0 (implémenté et testé)
- Statut dans énumération autorisée (implémenté et testé)
- Neutralisation d'injection de formules CSV (`=`, `+`, `-`, `@`, tab, retour chariot) (implémenté et testé)
- Contrôle territorial (403 si le village n'est pas accessible) (implémenté et testé)
- Log d'audit `IMPORT_CSV` : **non implémenté** (condition C10 en attente)
- Tests PostgreSQL : **non planifiés** (uniquement SQLite actuellement, condition C11 en attente)

**Position M04** : Le choix B révisé (champs métier uniquement, exclusions système et données personnelles) est maintenu comme proposition. Aucun changement de code n'est autorisé par ce document.

---

### 3.2 DEC-PDF-001 — Document PDF attestation

**Statut** : À VALIDER

**Contexte** : La génération et le téléchargement PDF d'attestation sont implémentés (router.py:818 generate-pdf, router.py:863 download-pdf). Aucun modèle officiel d'attestation coutumière n'a été validé (document `STATUT-MODELE-PDF-ATTESTATION.md` absent du dépôt).

**Vérifications techniques effectuées** :
- `calculate_hash` = empreinte d'intégrité (exclut id/timestamps), **pas une signature juridique** (testé dans test_foncier_pdf_priority2.py)
- QR code généré à partir de `qr_payload` (ou `verify_url` en fallback)
- Refus 409 si l'attestation est révoquée (implémenté et testé)
- Retour 503 si dépendance PDF manquante (implémenté et testé)
- Audit de génération PDF (action `pdf_generate`) implémenté
- Contrôle territorial (lecteur sur le village du lotissement) implémenté

**Écart M03 → M04 sur le contrôle d'expiration (point P6)** :
- M03 CONTRATS-TECHNIQUES-P6 affirmait : "Contrôle d'expiration dans la vérification publique : **Non implémenté**"
- Le code réel (`router.py:923-946`, endpoint `verify_attestation`) implémente ce contrôle :
  ```python
  authentique = (statut == "delivre" and expiration is not None and expiration > maintenant)
  ```
- **Correction M04** : le contrôle d'expiration est bien implémenté dans le code. Le point P6 passe de "Non implémenté" à "Implémenté (code vérifié, ligne 938)". Cette implémentation technique ne vaut pas acceptation juridique du modèle par le maître d'ouvrage ; le HOLD reste en attente de validation du modèle officiel (P1).

**Points nécessitant un avis juridique** :
- Modèle officiel d'attestation coutumière (Arrêté n° 744/MINADER/CAB) — à valider par l'autorité compétente (P1, bloquant)
- Mention légale sur le PDF (P2)
- Autorité émettrice identifiée (P3)
- Signature numérique ou empreinte juridique opposable (P4)
- Mécanisme de révocation publique vérifiable (P5)

---

### 3.3 DEC-AUDIT-001 — Export journal d'audit (PDF/CSV)

**Statut** : PROPOSITION

**Contexte** : Les deux routes d'export du journal d'audit sont implémentées (router.py:981 export-csv, router.py:1014 export-pdf), réservées à `role == "admin"` uniquement. Aucun test dédié ne couvre ces routes.

**Vérifications techniques effectuées** :
- Contrôle `role == "admin"` sur les deux routes (implémenté)
- Données personnelles dans l'export (user_name, user_role, action, new_values) — Loi 2013-450 applicable
- Entrée d'audit sur chaque export lui-même : **non implémentée** (condition A2 en attente)
- Tests dédiés pour export-csv et export-pdf : **absents** (condition A3 en attente)

**Position M04** : Conserver l'existant (admin uniquement) comme état de référence. L'extension au gestionnaire (`foncier.audit.export`) reste en attente d'arbitrage (condition A5).

---

### 3.4 DEC-SYNC-001 — Synchronisation hors ligne — résolution de conflits

**Statut** : PROPOSITION

**Contexte** : La route de résolution de conflits est implémentée (router.py:1246) avec trois stratégies : `local`, `server`, `merge`. L'allowlist `_ALLOWED_LOT_FIELDS` (router.py:1117) définit 21 champs autorisés ; les champs système (`id`, `row_version`, `created_at`, `updated_at`, `deleted_at`, `deleted_by`) sont exclus.

**Vérifications techniques effectuées** :
- Contrôle territorial (403) implémenté et testé
- Contrôle de version optimiste (409) implémenté et testé
- Validation par champ (422) implémenté et testé
- Journal de résolution (resolution, resolved_by, resolved_at) implémenté
- Tests sur SQLite uniquement (17 tests), PostgreSQL non couvert (condition S8 en attente)

**Rectification M04 sur la criticité des champs** :
- M03 classait `superficie` comme "Non critique (fusion auto)"
- **Instruction M04** : `superficie` fait l'objet d'un **arbitrage humain obligatoire**
- Nouvelle classification proposée :
  - Fusion automatique : prix, statut, notes (non critiques)
  - Fusion conditionnelle : GPS, arrêté préfectoral, chef village (vérification de cohérence)
  - Arbitrage humain obligatoire : `superficie`, `proprietaire_*` (identité des détenteurs de droits)

---

### 3.5 DEC-PERM-001 — Matrice de permissions rôle × fonction

**Statut** : PROPOSITION

**Règle M04** : aucune permission n'est déclarée CONFIRMÉ par ce document. L'état actuel est constaté, non validé.

**Permissions implémentées et testées (état de référence)** :
- `foncier.validate` (validateur minimum) — testé
- `foncier.deliver` (gestionnaire minimum) — testé
- `foncier.revoke` (validateur minimum) — testé
- `foncier.archive` (agent minimum) — testé
- `foncier.access.manage` (admin uniquement) — testé

**Écart notable identifié** : l'administrateur global peut valider et révoquer sans `UserVillageAccess` individuel sur le village (pas de garde territorial pour admin sur ces opérations). Ceci est constaté, non corrigé par ce document (documentation uniquement).

**Permissions en attente d'arbitrage** :
- `foncier.import`, `foncier.export`
- `foncier.audit.export` (extension gestionnaire en attente)
- `foncier.pdf.generate` (conditionné à DEC-PDF-001)
- `foncier.sync.resolve`

**Règle** : ne pas accorder une permission d'export/audit par héritage simple de `foncier.read`.

---

### 3.6 DEC-ROLE-001 — Chef de village — rôle de validateur applicatif

**Statut** : PROPOSITION

**Rectification terminologique** : M03 utilisait l'expression "chef de ville". Le modèle de données utilise le champ `chef_village` (`foncier.py:184` sur `FoncierLot`, `foncier.py:287-289` sur `FoncierAttestation` pour `validation_chef_*`). Ce document emploie systématiquement "chef de village".

**Contexte** : Le Décret n° 2019-264 désigne le chef de village comme président du CVGFR (attribution institutionnelle). Le CVGFR délibère collectivement et transmet au CSPGFR. Le rôle de validateur applicatif dans le code GNAMBA n'est pas assimilable à l'autorité institutionnelle du CVGFR.

**Écarts identifiés** :
- Aucun mécanisme de traçabilité de délibération du comité dans le code (date, quorum, résultat, membres, signatures)
- Fondement juridique de la révocation d'attestation à examiner séparément du rôle applicatif

**Points nécessitant un avis juridique** :
- Distinction rôle applicatif / autorité institutionnelle (R1, R3)
- Traçabilité de la décision du comité (R2)
- Fondement juridique de la révocation (R4)

---

## 4. Synthèse des écarts M03 → M04

| Point | Affirmation M03 | Réalité du code (vérifiée) | Correction M04 |
|-------|----------------|---------------------------|----------------|
| DEC-PDF-001 P6 | Contrôle d'expiration non implémenté | Implémenté (router.py:938) | P6 = "Implémenté, code vérifié" |
| DEC-PERM-001 | "(partiellement CONFIRMÉ si MO valide)" | Aucune permission confirmée | Retrait de la mention CONFIRMÉ |
| DEC-SYNC-001 | `superficie` non critique (fusion auto) | Instruction M04 : arbitrage humain obligatoire | Reclassé "arbitrage humain obligatoire" |
| DEC-ROLE-001 | "chef de ville" | Modèle : `chef_village` | Terminologie corrigée |

---

## 5. Règles de non-dépassement (Mission M04)

1. **Aucun arbitrage n'est CONFIRMÉ** par ce document. Seul le maître d'ouvrage peut confirmer, après décision explicite.
2. **Aucun HOLD n'est levé.** Toutes les fonctionnalités restent en l'état.
3. **Aucune modification de code, de permission, de migration ou de déploiement** n'est autorisée par ce document.
4. **Aucune référence juridique n'est inventée.** Les textes cités (Loi 98-750, Décrets 2019-266/2019-264, Arrêté 744, Loi 2013-450) sont repris de M03 sans extension.
5. **Aucune preuve technique n'est inventée.** Toutes les affirmations de ce document sont recoupables contre le code présent dans le dépôt.

---

## 6. Documents liés

- `REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md` — registre consolidé (version M04)
- `MATRICE-PERMISSIONS-FONCIER-M04.md` — matrice de permissions détaillée (version M04)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M04.md` — contrats techniques de levée des HOLD (version M04)
- `RAPPORT-CONSOLIDATION-M04.md` — rapport maître de consolidation M04
- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M03.md` — version M03 (conservée, non modifiée)
- `REGISTRE-DECISIONS-FONCIER-M03-PROPOSITION.md` — version M03 (conservée, non modifiée)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M03.md` — version M03 (conservée, non modifiée)
- `MATRICE-PERMISSIONS-FONCIER-M03.md` — version M03 (conservée, non modifiée)
- `AUDIT_CONFINEMENT_ARBITRAGES_MISSION_02.md` — rapport d'audit Mission 02
