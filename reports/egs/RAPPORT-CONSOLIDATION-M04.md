# Rapport de Consolidation — Arbitrages Foncier M04

**Référence** : REG-ARBITRAGES-FONCIER-004  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Nature** : Rapport maître de consolidation — lecture seule, aucune modification de code  
**Mission M04** : Documentation uniquement. Aucun développement, aucune modification de permission, aucune migration, aucun déploiement, aucune levée de HOLD. Aucun arbitrage déclaré CONFIRMÉ sans approbation explicite du maître d'ouvrage.

---

## 1. Objet et portée

Ce rapport consolide les six arbitrages fonciers instruits lors de la Mission M03 (CSV import/export, PDF attestation, audit export, sync conflits, permissions, chef de village) en cinq livrables M04. Il recense l'ensemble des corrections apportées par rapport à M03, vérifiées contre le code présent dans le dépôt.

**Guardrails M04 respectés** :
- [x] Aucun arbitrage déclaré CONFIRMÉ sans approbation explicite du maître d'ouvrage
- [x] Aucun HOLD levé
- [x] Aucune modification de code
- [x] Aucune migration de base de données
- [x] Aucun déploiement
- [x] Aucune décision métier prise à la place du maître d'ouvrage
- [x] Aucune référence juridique inventée
- [x] Aucune preuve technique inventée (toutes recoupables contre le code)
- [x] Documents M03 conservés intacts (non modifiés)

---

## 2. Les cinq livrables M04

| # | Fichier | Objet |
|---|---------|-------|
| 1 | `REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md` | Registre des six arbitrages avec statuts provisoires (aucun CONFIRMÉ) |
| 2 | `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md` | Analyse détaillée des six arbitrages, écarts M03 corrigés |
| 3 | `MATRICE-PERMISSIONS-FONCIER-M04.md` | Matrice rôle × opération, contrôles frontend et backend |
| 4 | `CONTRATS-TECHNIQUES-LEVEE-HOLD-M04.md` | Conditions techniques de levée des HOLD, état actuel |
| 5 | `RAPPORT-CONSOLIDATION-M04.md` | Ce document — synthèse et corrections M03 → M04 |

---

## 3. Corrections apportées par rapport à M03

### 3.1 DEC-PDF-001, point P6 — Contrôle d'expiration dans la vérification publique

**Affirmation M03** (CONTRATS-TECHNIQUES-P6) : "Contrôle d'expiration dans la vérification publique : **Non implémenté**"

**Réalité du code vérifiée** : `backend/app/api/v1/foncier/router.py`, lignes 923-946, endpoint `verify_attestation` :
```python
expiration = result.get("date_expiration")
...
authentique = (statut == "delivre" and expiration is not None and expiration > maintenant)
```
Le contrôle d'expiration est bien implémenté dans le code. L'attestation n'est authentique publiquement que si `statut == "delivre"` ET `date_expiration` est définie ET postérieure au moment actuel.

**Correction M04** : P6 passe de "Non implémenté" à **"Implémenté (code vérifié, ligne 938)"**. Cette implémentation technique ne vaut pas acceptation juridique du modèle par le maître d'ouvrage. Le HOLD PDF reste en attente de validation du modèle officiel (P1, bloquant).

### 3.2 DEC-PERM-001 — Retrait de toute mention CONFIRMÉ

**Affirmation M03** (REGISTRE ligne 32, ligne 145) : DEC-PERM-001 avait pour statut "PROPOSITION (partiellement CONFIRMÉ si MO valide l'existant)".

**Correction M04** : La mention "(partiellement CONFIRMÉ si MO valide l'existant)" est retirée. Aucune permission n'est déclarée CONFIRMÉ par les documents M04. Les permissions implémentées (validate, archive, deliver, revoke, access.manage) sont constatées comme état de référence, non validées. Seul le maître d'ouvrage peut confirmer, après décision explicite.

### 3.3 DEC-SYNC-001 — Reclassement du champ `superficie`

**Affirmation M03** : `superficie` classé "Non critique (fusion auto)".

**Instruction M04** : `superficie` fait l'objet d'un **arbitrage humain obligatoire**.

**Correction M04** : `superficie` est reclassé dans la catégorie "arbitrage humain obligatoire" dans la classification des champs par criticité (condition S7). La nouvelle classification proposée :
- Fusion automatique : prix, statut, notes
- Fusion conditionnelle : GPS, arrêté préfectoral, chef village
- Arbitrage humain obligatoire : `superficie`, `proprietaire_*`

### 3.4 DEC-ROLE-001 — Corrections terminologique

**Affirmation M03** : utilisation de l'expression "chef de ville".

**Réalité du modèle** : le champ est `chef_village` (`foncier.py:184` sur `FoncierLot`, `foncier.py:287-289` sur `FoncierAttestation` pour `validation_chef_*`).

**Correction M04** : Tous les documents M04 emploient systématiquement "chef de village", conforme au modèle de données.

---

## 4. Éléments vérifiés contre le code (Phase A)

Les éléments techniques suivants ont été recoupés contre le code présent dans le dépôt et confirmés :

| Élément | Référence code | Statut |
|---------|---------------|--------|
| Import CSV (route) | router.py:415 | Implémenté, testé (13 tests) |
| Export CSV (route) | router.py:554 | Implémenté, testé |
| Generate-pdf (route) | router.py:818 | Implémenté, testé (409/503) |
| Download-pdf (route) | router.py:863 | Implémenté |
| Export audit CSV (route) | router.py:981 | Implémenté, admin uniquement |
| Export audit PDF (route) | router.py:1014 | Implémenté, admin uniquement |
| Grant/revoke accès village | router.py:1072, 1086 | Implémenté, admin uniquement |
| Resolve sync (route) | router.py:1246 | Implémenté, testé (17 tests) |
| `_ALLOWED_LOT_FIELDS` | router.py:1117 | 21 champs, système exclu |
| `_CSV_CANONICAL_COLUMNS` | router.py:1128 | 6 colonnes canoniques |
| `_CSV_REQUIRED_COLUMNS` | router.py:1132 | {numero_lot, superficie} |
| Contrôle d'expiration (verify) | router.py:938 | Implémenté |
| `chef_village` (modèle) | foncier.py:184 | Champ présent |
| `validation_chef_*` (modèle) | foncier.py:287-289 | Colonnes présentes |
| `ACCESS_LEVEL_MODULES` | AuthContext.tsx:32-86 | Contrôle frontend |
| `resolveAccessLevel` / `hasAccess` | AuthContext.tsx:463-488 | Contrôle frontend |
| Tests sécurité (24 tests) | test_foncier_security.py | Tous passés |
| Tests CSV (13 tests) | test_foncier_csv.py | Tous passés |
| Tests sync (17 tests) | test_foncier_sync_conflict.py | Tous passés (SQLite) |
| Tests PDF (hash, audit, 409, 503) | test_foncier_pdf_priority2.py | Tous passés |

**Routes supplémentaires non listées dans M03** :
- `POST /foncier/attestations/{id}/print` — router.py:745, aucun décorateur de permission spécifique
- `POST /foncier/attestations/{id}/sign` — router.py:791, contrôle territorial niveau agent

**Tests non couverts** :
- Aucune route d'export audit n'a de test dédié (condition A3)
- Tests PostgreSQL non couverts (uniquement SQLite) (conditions C11, S8)

---

## 5. État des HOLD (aucun levé)

| Arbitrage | HOLD M03 | HOLD M04 | Évolution |
|-----------|----------|----------|-----------|
| DEC-CSV-001 | HOLD | HOLD | Inchangé |
| DEC-PDF-001 | HOLD | HOLD | Inchangé (P1 bloquant) |
| DEC-AUDIT-001 | HOLD | HOLD | Inchangé |
| DEC-SYNC-001 | HOLD | HOLD | Inchangé (S7 rectifié) |
| DEC-PERM-001 | HOLD | HOLD | Inchangé |
| DEC-ROLE-001 | HOLD | HOLD | Inchangé |

**Aucun HOLD n'est levé par ce document.**

---

## 6. État des statuts des arbitrages (aucun CONFIRMÉ)

| Arbitrage | Statut M03 | Statut M04 | Évolution |
|-----------|------------|------------|-----------|
| DEC-CSV-001 | PROPOSITION | PROPOSITION | Inchangé |
| DEC-PDF-001 | À VALIDER | À VALIDER | Inchangé |
| DEC-AUDIT-001 | PROPOSITION | PROPOSITION | Inchangé |
| DEC-SYNC-001 | PROPOSITION | PROPOSITION | Inchangé |
| DEC-PERM-001 | PROPOSITION (partiellement CONFIRMÉ) | PROPOSITION | Retrait mention CONFIRMÉ |
| DEC-ROLE-001 | PROPOSITION | PROPOSITION | Inchangé |

**Aucun arbitrage n'est CONFIRMÉ par les documents M04.**

---

## 7. Cross-references entre les 5 livrables

```
RAPPORT-CONSOLIDATION-M04.md (ce document)
    ├── REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md
    │     → DEC-CSV-001, DEC-PDF-001, DEC-AUDIT-001, DEC-SYNC-001, DEC-PERM-001, DEC-ROLE-001
    ├── ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md
    │     → écarts M03→M04 détaillés (P6, CONFIRMÉ, superficie, chef de village)
    ├── MATRICE-PERMISSIONS-FONCIER-M04.md
    │     → matrice rôle × opération, contrôles frontend/backend, écarts rapport vs code
    └── CONTRATS-TECHNIQUES-LEVEE-HOLD-M04.md
          → conditions C1-C11, P1-P10, A1-A5, S1-S8, M1-M6, R1-R4
```

Tous les documents M04 se réfèrent mutuellement. Les documents M03 sont conservés intacts et non modifiés.

---

## 8. Règles de non-dépassement (Mission M04)

1. **Aucun arbitrage n'est CONFIRMÉ** par ce document ni par les autres livrables M04. Seul le maître d'ouvrage peut confirmer, après décision explicite.
2. **Aucun HOLD n'est levé.** Toutes les fonctionnalités restent en l'état.
3. **Aucune modification de code, de permission, de migration ou de déploiement** n'est autorisée par ce document.
4. **Aucune référence juridique n'est inventée.** Les textes cités sont repris de M03 sans extension.
5. **Aucune preuve technique n'est inventée.** Toutes les affirmations de ce document sont recoupables contre le code présent dans le dépôt.
6. **Les documents M03 sont conservés intacts** et non modifiés.

---

## 9. Documents liés

- `REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md` — registre consolidé (version M04)
- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md` — analyse juridique et organisationnelle (version M04)
- `MATRICE-PERMISSIONS-FONCIER-M04.md` — matrice de permissions détaillée (version M04)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M04.md` — contrats techniques de levée des HOLD (version M04)
- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M03.md` — version M03 (conservée, non modifiée)
- `MATRICE-PERMISSIONS-FONCIER-M03.md` — version M03 (conservée, non modifiée)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M03.md` — version M03 (conservée, non modifiée)
- `REGISTRE-DECISIONS-FONCIER-M03-PROPOSITION.md` — version M03 (conservée, non modifiée)
- `AUDIT_CONFINEMENT_ARBITRAGES_MISSION_02.md` — rapport d'audit Mission 02
