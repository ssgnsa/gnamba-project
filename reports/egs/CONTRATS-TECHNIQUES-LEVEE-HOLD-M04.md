# Contrats Techniques — Levée des HOLD Foncier M04

**Référence** : REG-ARBITRAGES-FONCIER-004  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Nature** : Audit et formalisation — lecture seule, aucune modification de code  
**Dépendances** : `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md`, `MATRICE-PERMISSIONS-FONCIER-M04.md`, `REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md`  
**Règle d'or** : aucun HOLD n'est levé sur la foi d'un rapport seul. La preuve technique doit être fournie pour chaque condition.  
**Mission M04** : aucun HOLD n'est levé par ce document. Aucune modification de code, aucun déploiement.

---

## 1. Objet

Ce document définit, pour chacun des six arbitrages M03, les conditions techniques préalables à la levée du HOLD (passage en production). Il constitue un contrat de vérification : chaque condition doit être démontrée par des preuves (code, tests, documentation) avant qu'un HOLD ne soit levé.

**Règle M04** : ce document ne lève aucun HOLD. Il recense les conditions et leur état actuel, avec les corrections apportées par rapport à M03.

---

## 2. Contrat DEC-CSV-001 — Import/export CSV des lots

### 2.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| C1 | Dictionnaire des champs importables validé par le maître d'ouvrage | Document listant les champs importables, conditionnels et exclus | À fournir |
| C2 | Contrôle des colonnes inconnues (rejet 400) | Code + test unitaire | Implémenté (router.py:464-466) |
| C3 | Contrôle des colonnes requises manquantes (400) | Code + test unitaire | Implémenté (router.py:468-470) |
| C4 | Détection des doublons intra-fichier et en base (rejet) | Code + test unitaire | Implémenté (router.py:502-508) |
| C5 | Validation superficie > 0 | Code + test unitaire | Implémenté (router.py:517-518) |
| C6 | Validation prix >= 0 | Code + test unitaire | Implémenté (router.py:527-528) |
| C7 | Validation statut dans énumération autorisée | Code + test unitaire | Implémenté (router.py:531-532) |
| C8 | Neutralisation d'injection de formules CSV | Code + test unitaire | Implémenté (_neutralize_csv_cell, router.py:1145) |
| C9 | Contrôle territorial (403 si village inaccessible) | Code + test unitaire | Implémenté (router.py:443-444) |
| C10 | Log d'audit `IMPORT_CSV` par utilisateur et village | Code + test d'audit | À implémenter |
| C11 | Tests sur base PostgreSQL (pas seulement SQLite) | Suite de tests exécutée sur PostgreSQL | À planifier (actuellement SQLite) |

### 2.2 Contrat de levée

Le HOLD CSV est levé lorsque :
- [ ] C1 à C9 sont vérifiés par des preuves (code lu ou tests passés)
- [ ] C10 est implémenté et testé
- [ ] C11 est planifié (calendrier de tests PostgreSQL)
- [ ] Le maître d'ouvrage a validé le dictionnaire des champs (C1)

**Responsable de la levée** : maître d'ouvrage (validation métier) + équipe technique (preuves techniques)

---

## 3. Contrat DEC-PDF-001 — Génération/téléchargement PDF d'attestation

### 3.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| P1 | Modèle officiel d'attestation coutumière validé par l'autorité compétente | Document STATUT-MODELE-PDF-ATTESTATION.md (absent actuellement) | **Manquant** |
| P2 | Mention légale explicite sur le PDF ("DOCUMENT NON OFFICIEL — NE VAUT PAS CERTIFICAT FONCIER") | Code du template PDF + inspection visuelle | **Non implémenté** |
| P3 | Autorité émettrice identifiée sur le PDF | Code du template PDF | **Partiel** (chef_village, validation_chef_nom présents mais pas d'autorité formelle) |
| P4 | Signature numérique ou empreinte juridique opposable | Code de signature + justification juridique | **Non implémenté** (hash = intégrité uniquement) |
| P5 | Mécanisme de révocation publique vérifiable | Endpoint public de liste de révocation | **Non implémenté** |
| P6 | Contrôle d'expiration dans la vérification publique | Code de vérification + date_expiration exploitée | **Implémenté (code vérifié, ligne 938)** — voir note ci-dessous |
| P7 | Contrôle territorial sur generate-pdf et download-pdf | Code + test | Implémenté (lecteur sur village du lotissement) |
| P8 | Refus 409 si attestation révoquée | Code + test | Implémenté (router.py:818) |
| P9 | Retour 503 si dépendance PDF manquante | Code + test | Implémenté (router.py:818) |
| P10 | Audit de génération PDF (action `pdf_generate`) | Code + test | Implémenté (service.audit_pdf_generation) |

### 3.2 Note sur l'écart M03 → M04 (point P6)

M03 CONTRATS-TECHNIQUES affirmait pour P6 : "Contrôle d'expiration dans la vérification publique : **Non implémenté**".

Le code réel (`backend/app/api/v1/foncier/router.py:923-946`, endpoint `verify_attestation`) implémente ce contrôle :
```python
authentique = (statut == "delivre" and expiration is not None and expiration > maintenant)
```

**Correction M04** : P6 passe de "Non implémenté" à "Implémenté (code vérifié, ligne 938)". Cette implémentation technique ne vaut pas acceptation juridique du modèle par le maître d'ouvrage. Le HOLD PDF reste en attente de validation du modèle officiel (P1, bloquant).

### 3.3 Contrat de levée

Le HOLD PDF est levé **uniquement lorsque** :
- [ ] P1 est fourni (modèle officiel validé) — **condition bloquante**
- [ ] P2 est implémenté (mention légale)
- [ ] P3 à P6 sont implémentés ou explicitement acceptés comme non-couverts par le maître d'ouvrage (P6 est désormais implémenté techniquement)
- [ ] P7 à P10 sont vérifiés (déjà implémentés)

**Responsable de la levée** : maître d'ouvrage (validation juridique du modèle) + autorité émettrice

---

## 4. Contrat DEC-AUDIT-001 — Export journal d'audit (PDF/CSV)

### 4.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| A1 | Contrôle role == "admin" sur les deux routes d'export | Code (router.py:981, 1014) | Implémenté |
| A2 | Entrée d'audit sur chaque export lui-même (qui, quand, quels filtres) | Code + test | **Non implémenté** |
| A3 | Tests dédiés pour export-csv et export-pdf | Suite de tests | **Absents** (aucun test dédié) |
| A4 | Validation de proportionnalité au regard de la Loi 2013-450 | Avis du responsable juridique | À fournir |
| A5 | Décision sur l'extension au rôle gestionnaire (permission `foncier.audit.export`) | Arbitrage du maître d'ouvrage | En attente |

### 4.2 Contrat de levée

Le HOLD export audit est levé lorsque :
- [ ] A1 est vérifié (déjà implémenté, admin uniquement)
- [ ] A2 est implémenté et testé
- [ ] A3 est couvert par des tests dédiés
- [ ] A4 est fourni (avis juridique)
- [ ] A5 est rendu (maître d'ouvrage)

**Responsable de la levée** : responsable juridique (A4) + maître d'ouvrage (A5) + équipe technique (A2, A3)

---

## 5. Contrat DEC-SYNC-001 — Résolution de conflits de synchronisation

### 5.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| S1 | Contrôle territorial (403 si village inaccessible) | Code + test | Implémenté (router.py:1246) |
| S2 | Contrôle de version optimiste (409 si row_version mismatch) | Code + test | Implémenté (router.py:1246) |
| S3 | Validation par champ (422 via _validate_lot_field) | Code + test | Implémenté (router.py:1246) |
| S4 | Allowlist des champs autorisés (_ALLOWED_LOT_FIELDS) | Code + test | Implémenté (router.py:1117) |
| S5 | Exclusion des champs système (id, row_version, created_at, updated_at, deleted_at, deleted_by) | Code + test | Implémenté (router.py:1117) |
| S6 | Journal de résolution (resolution, resolved_by, resolved_at) | Code + test | Implémenté (router.py:1246) |
| S7 | Classification des champs par criticité (fusion auto / conditionnelle / arbitrage humain) | Document de classification | À fournir — **`superficie` classée "arbitrage humain obligatoire" (rectification M04)** |
| S8 | Tests sur base PostgreSQL | Suite de tests exécutée sur PostgreSQL | À planifier (actuellement SQLite) |

### 5.2 Note sur l'écart M03 → M04 (champ superficie)

M03 classait `superficie` comme "Non critique (fusion auto)". L'instruction M04 prévoit un **arbitrage humain obligatoire** pour `superficie`. La classification S7 doit refléter cette rectification.

### 5.3 Contrat de levée

Le HOLD synchronisation est levé lorsque :
- [ ] S1 à S6 sont vérifiés (déjà implémentés et testés)
- [ ] S7 est fourni (classification par criticité, `superficie` = arbitrage humain obligatoire)
- [ ] S8 est planifié

**Responsable de la levée** : maître d'ouvrage (validation de la classification S7) + équipe technique (S8)

---

## 6. Contrat DEC-PERM-001 — Matrice de permissions rôle × fonction

### 6.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| M1 | Confirmation des permissions implémentées (validate, archive, deliver, revoke, access.manage) | Tests passés (test_foncier_security.py 24/24) | Implémenté et testé (état de référence, pas CONFIRMÉ) |
| M2 | Ajout de `foncier.import` et `foncier.export` comme permissions distinctes | Code + tests | À implémenter |
| M3 | Maintien de `foncier.audit.export` réservé à admin | Code | Implémenté |
| M4 | Décision sur l'extension `foncier.audit.export` au gestionnaire | Arbitrage maître d'ouvrage | En attente |
| M5 | Conditionnement de `foncier.pdf.generate` à la validation du modèle officiel | Lien avec DEC-PDF-001 | En attente |
| M6 | Pas d'héritage automatique de `foncier.read` vers export/audit | Document de conception | À fournir |

**Règle M04** : M1 est constaté comme état de référence, non comme statut CONFIRMÉ. Aucune permission n'est déclarée confirmée par ce document.

### 6.2 Contrat de levée

Le HOLD permissions est levé lorsque :
- [ ] M1 est confirmé comme état de référence (déjà fait, pas CONFIRMÉ)
- [ ] M2 est implémenté et testé (si le maître d'ouvrage valide l'ajout)
- [ ] M3 est maintenu
- [ ] M4 est rendu
- [ ] M5 est lié à la levée de DEC-PDF-001
- [ ] M6 est documenté

**Responsable de la levée** : maître d'ouvrage (arbitrages M4, M5) + équipe technique (M2, M6)

---

## 7. Contrat DEC-ROLE-001 — Chef de village / validateur

### 7.1 Préconditions techniques

| # | Condition | Preuve attendue | Statut actuel |
|---|-----------|-----------------|---------------|
| R1 | Rôle de validateur applicatif distinct de l'autorité institutionnelle CVGFR | Document d'architecture + code | À fournir |
| R2 | Traçabilité de la décision du comité (date, quorum, résultat, membres, signatures) | Code + modèle de données | À implémenter |
| R3 | Pas d'assimilation automatique : chef de village ≠ CVGFR | Document d'architecture | À fournir |
| R4 | Fondement juridique de la révocation examiné séparément | Avis juridique | À fournir |

**Rectification terminologique** : M03 utilisait "chef de ville". Le modèle de données utilise `chef_village` (foncier.py:184 sur FoncierLot, foncier.py:287-289 sur FoncierAttestation pour validation_chef_*). Ce document emploie systématiquement "chef de village".

### 7.2 Contrat de levée

Le HOLD rôle chef de village est levé lorsque :
- [ ] R1 à R4 sont fournies
- [ ] Le maître d'ouvrage a validé la distinction rôle applicatif / autorité institutionnelle

**Responsable de la levée** : maître d'ouvrage + responsable juridique (R4)

---

## 8. Matrice récapitulative des HOLD

| Arbitrage | HOLD actuel | Conditions bloquantes | Conditions non bloquantes | Responsable de la levée |
|-----------|-------------|----------------------|---------------------------|------------------------|
| DEC-CSV-001 | HOLD | C1 (dictionnaire validé) | C2-C11 (techniques, implémentés ou à planifier) | Maître d'ouvrage + équipe technique |
| DEC-PDF-001 | HOLD | P1 (modèle officiel validé) | P2-P10 (P6 désormais implémenté techniquement) | Maître d'ouvrage + autorité émettrice |
| DEC-AUDIT-001 | HOLD | A4 (avis juridique), A5 (arbitrage gestionnaire) | A1 (implémenté), A2-A3 (techniques) | Responsable juridique + maître d'ouvrage |
| DEC-SYNC-001 | HOLD | S7 (classification criticité, superficie=arbitrage humain) | S1-S6 (implémentés), S8 (à planifier) | Maître d'ouvrage + équipe technique |
| DEC-PERM-001 | HOLD | M4 (arbitrage gestionnaire), M5 (lié PDF) | M1 (état de référence), M2-M3, M6 | Maître d'ouvrage + équipe technique |
| DEC-ROLE-001 | HOLD | R1-R4 (architecture + avis juridique) | Aucune technique bloquante | Maître d'ouvrage + responsable juridique |

---

## 9. Règle de levée globale

Un HOLD est considéré comme levé uniquement lorsque :
1. Toutes ses conditions bloquantes sont satisfaites avec preuves ;
2. Toutes ses conditions non bloquantes sont soit implémentées, soit explicitement acceptées comme reportées par le maître d'ouvrage ;
3. Le registre des décisions (REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md) a été mis à jour avec le statut final.

**Règle M04** : aucun HOLD n'est levé par ce document. Aucune modification de code n'est autorisée par ce contrat seul. Les modifications interviennent après validation des conditions et décision du maître d'ouvrage.

---

## 10. Documents liés

- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md` — analyse juridique et organisationnelle (version M04)
- `MATRICE-PERMISSIONS-FONCIER-M04.md` — matrice de permissions détaillée (version M04)
- `REGISTRE-DECISIONS-FONCIER-M04-PROPOSITION.md` — registre consolidé (version M04)
- `RAPPORT-CONSOLIDATION-M04.md` — rapport maître de consolidation M04
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M03.md` — version M03 (conservée, non modifiée)
- `AUDIT_CONFINEMENT_ARBITRAGES_MISSION_02.md` — rapport d'audit Mission 02
