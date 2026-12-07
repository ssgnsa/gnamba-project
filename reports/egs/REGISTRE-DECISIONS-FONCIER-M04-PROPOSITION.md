# Registre des Décisions — Foncier M04 (Proposition)

**Référence** : REG-ARBITRAGES-FONCIER-004  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Nature** : Proposition — aucune décision n'est confirmée tant que le maître d'ouvrage n'a pas arbitré  
**Règle de statut** : Aucun statut n'est `CONFIRMÉ` sans approbation explicite du maître d'ouvrage. Les statuts provisoires sont `PROPOSITION`, `À VALIDER`, `HOLD`, `BLOCKED`, `PASS`.  
**Mission M04** : Consolidation documentaire uniquement. Aucune modification de code, aucune migration, aucun déploiement, aucune levée de HOLD. Aucun arbitrage déclaré CONFIRMÉ sans approbation explicite du maître d'ouvrage.

---

## 1. Légende des statuts

| Statut | Signification | Peut passer en production ? |
|--------|--------------|----------------------------|
| CONFIRMÉ | Décision validée par le maître d'ouvrage, preuves fournies | Oui |
| PROPOSITION | Recommandation instruite, en attente d'arbitrage | Non |
| À VALIDER | Élément devant être validé par une instance externe (juridique, autorité) | Non |
| HOLD | Décision en attente, fonctionnalité confinée (nominalement ou réellement) | Non |
| BLOCKED | Bloqué par une dépendance non levée | Non |
| PASS | Aucun arbitrage requis, état actuel conservé | Oui (si état actuel acceptable) |

---

## 2. Vue d'ensemble des six arbitrages

| # | Référence | Intitulé | Statut proposé | Décision finale (à remplir par le MO) |
|---|-----------|----------|----------------|---------------------------------------|
| 1 | DEC-CSV-001 | Import/export CSV des lots — champs autorisés | PROPOSITION | |
| 2 | DEC-PDF-001 | Document PDF attestation — statut officiel vs brouillon | À VALIDER | |
| 3 | DEC-AUDIT-001 | Export journal d'audit — portée admin / gestionnaire | PROPOSITION | |
| 4 | DEC-SYNC-001 | Synchronisation hors ligne — résolution de conflits | PROPOSITION | |
| 5 | DEC-PERM-001 | Matrice de permissions rôle × fonction | PROPOSITION | |
| 6 | DEC-ROLE-001 | Chef de village — rôle de validateur applicatif | PROPOSITION | |

**Corrections apportées par rapport au registre M03** :
- DEC-PERM-001 : la mention "(partiellement CONFIRMÉ si MO valide l'existant)" a été retirée — aucun arbitrage n'est CONFIRMÉ par ce document (règle M04).
- DEC-SYNC-001 : le champ `superficie` est classé "Arbitrage humain obligatoire" (instruction M04), non plus "Non critique (fusion auto)" comme dans M03.
- Terminologie : "chef de ville" corrigé en "chef de village" (conforme au modèle de données `chef_village`).
- Aucun statut n'a été passé en CONFIRMÉ. Aucun HOLD n'a été levé.

---

## 3. Détail par arbitrage

### 3.1 DEC-CSV-001 — Import/export CSV des lots

**Statut proposé** : PROPOSITION

**Résumé de la décision proposée** :  
Adopter le choix B révisé — champs métier importables (`numero_lot`, `reference`, `superficie`, `prix`, `statut`, `notes` + conditionnels), exclusions système et données personnelles (`id`, `code_barre`, `row_version`, `created_at`/`updated_at`, `deleted_at`/`deleted_by`, `gps_bornage`, `publier_sur_vitrine`, `proprietaire_*` personnelles).

**Preuves techniques** (vérifiées contre le code) :
- `backend/app/api/v1/foncier/router.py:415` — route d'import implémentée
- `router.py:554` — route d'export implémentée
- `_CSV_CANONICAL_COLUMNS` (router.py:1128), `_CSV_REQUIRED_COLUMNS` (router.py:1132)
- Contrôles : colonnes inconnues (400), colonnes requises (400), doublons, superficie > 0, prix >= 0, statut énuméré, neutralisation formules CSV, contrôle territorial (403)
- Tests : `backend/tests/test_foncier_csv.py` (13 tests)

**Conditions à lever avant CONFIRMÉ** :
- [ ] Dictionnaire des champs validé par le maître d'ouvrage (C1)
- [ ] Log d'audit `IMPORT_CSV` implémenté et testé (C10)
- [ ] Tests PostgreSQL planifiés (C11)

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

### 3.2 DEC-PDF-001 — Document PDF attestation

**Statut proposé** : À VALIDER

**Résumé de la décision proposée** :  
Maintenir la génération PDF en mode "brouillon interne / non officiel". Ajouter la mention explicite "DOCUMENT NON OFFICIEL — NE VAUT PAS CERTIFICAT FONCIER". Bloquer le déploiement en production tant qu'aucun modèle officiel n'est validé.

**Preuves techniques** (vérifiées contre le code) :
- `router.py:818` (generate-pdf), `router.py:863` (download-pdf) — implémentés
- `calculate_hash` = empreinte d'intégrité, pas signature juridique
- Aucun modèle officiel trouvé (`STATUT-MODELE-PDF-ATTESTATION.md` absent)
- Pas de mentions légales, pas d'autorité émettrice formelle, pas de signature numérique, pas de révocation publique
- **Contrôle d'expiration dans la vérification publique** : implémenté dans le code (`router.py:938`, `authentique = (statut == "delivre" and expiration is not None and expiration > maintenant)`). Ce point contredit l'affirmation M03 P6 ("Non implémenté") — voir le RAPPORT-CONSOLIDATION-M04 pour l'écart détaillé.
- Tests : `backend/tests/test_foncier_pdf_priority2.py`

**Points nécessitant un avis juridique** :
- Modèle officiel d'attestation coutumière (Arrêté n° 744/MINADER/CAB) — à valider par l'autorité compétente
- Mention légale sur le document
- Autorité émettrice identifiée
- Mécanisme de révocation publique

**Conditions à lever avant CONFIRMÉ** :
- [ ] Modèle officiel validé (P1) — bloquant
- [ ] Mention légale implémentée (P2)
- [ ] Autorité émettrice, signature, révocation publique (P3-P5) implémentés ou acceptés comme non-couverts

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

### 3.3 DEC-AUDIT-001 — Export journal d'audit (PDF/CSV)

**Statut proposé** : PROPOSITION

**Résumé de la décision proposée** :  
Conserver le droit administrateur existant sur les deux routes d'export. Préparer l'extension au gestionnaire comme permission distincte `foncier.audit.export`, non activée par défaut. Ajouter une entrée d'audit sur chaque export lui-même.

**Preuves techniques** (vérifiées contre le code) :
- `router.py:981` (export-csv), `router.py:1014` (export-pdf) — implémentés, `role == "admin"` uniquement
- Aucun test dédié pour ces routes
- Données personnelles dans l'export (user_name, user_role, action, new_values) — Loi 2013-450 applicable

**Conditions à lever avant CONFIRMÉ** :
- [ ] Entrée d'audit sur chaque export (A2)
- [ ] Tests dédiés pour export-csv et export-pdf (A3)
- [ ] Avis du responsable juridique sur la proportionnalité (A4)
- [ ] Arbitrage sur l'extension gestionnaire (A5)

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

### 3.4 DEC-SYNC-001 — Synchronisation hors ligne — résolution de conflits

**Statut proposé** : PROPOSITION

**Résumé de la décision proposée** :  
Fusion automatique des données descriptives **non critiques** (prix, statut, notes). **Arbitrage humain obligatoire pour `superficie`** (instruction M04 — rectification de M03 qui la classait "Non critique (fusion auto)"). Fusion conditionnelle des métadonnées (GPS, arrêté préfectoral, chef village) avec vérification de cohérence. Arbitrage humain obligatoire pour l'identité des détenteurs de droits (`proprietaire_*`).

**Preuves techniques** (vérifiées contre le code) :
- `router.py:1246` — route de résolution implémentée (local/server/merge)
- `_ALLOWED_LOT_FIELDS` (router.py:1117) — 21 champs autorisés, champs système exclus
- Contrôles : territorial (403), version optimiste (409), validation par champ (422)
- Journal de résolution (resolution, resolved_by, resolved_at)
- Tests : `backend/tests/test_foncier_sync_conflict.py` (17 tests, SQLite uniquement)

**Conditions à lever avant CONFIRMÉ** :
- [ ] Classification des champs par criticité validée (S7) — `superficie` classée "arbitrage humain obligatoire"
- [ ] Tests PostgreSQL planifiés (S8)

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

### 3.5 DEC-PERM-001 — Matrice de permissions rôle × fonction

**Statut proposé** : PROPOSITION

**Résumé de la décision proposée** :  
Confirmer les permissions actuellement implémentées (validate, archive, deliver, revoke, access.manage) comme état de référence, non comme décision confirmée. Ajouter `foncier.import` et `foncier.export` comme permissions distinctes. Maintenir `foncier.audit.export` réservé à admin. Conditionner `foncier.pdf.generate` à la validation du modèle officiel (lié à DEC-PDF-001).

**Aucune permission n'est déclarée CONFIRMÉ par ce document.** La règle M04 interdit tout statut CONFIRMÉ sans approbation explicite du maître d'ouvrage.

**Preuves techniques** (vérifiées contre le code) :
- `src/context/AuthContext.tsx` — ACCESS_LEVEL_MODULES, resolveAccessLevel, hasAccess
- `backend/tests/test_foncier_security.py` — 24 tests de permission (tous passés)
- Matrice rôle × opération détaillée dans `MATRICE-PERMISSIONS-FONCIER-M04.md`

**Permissions déjà implémentées et testées (état de référence, pas CONFIRMÉ)** :
- `foncier.validate` (validateur minimum)
- `foncier.deliver` (gestionnaire minimum)
- `foncier.revoke` (validateur minimum)
- `foncier.archive` (agent minimum)
- `foncier.access.manage` (admin uniquement)

**Permissions en attente d'arbitrage** :
- `foncier.import`, `foncier.export` (P1, P2)
- `foncier.audit.export` extension gestionnaire (P3)
- `foncier.pdf.generate` (P4, lié à DEC-PDF-001)
- `foncier.sync.resolve` (P5)

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

### 3.6 DEC-ROLE-001 — Chef de village — rôle de validateur applicatif

**Statut proposé** : PROPOSITION

**Résumé de la décision proposée** :  
Le chef de village peut conserver un rôle de validateur applicatif dans GNAMBA. Son action ne doit pas être assimilée automatiquement à une délibération collective du CVGFR. GNAMBA doit tracer séparément la décision du comité (date, quorum, résultat, membres, signatures, identité du chef de village ayant enregistré).

**Preuves techniques** (vérifiées contre le code) :
- Décret n° 2019-264 : chef de village = président du CVGFR (attribution institutionnelle)
- Le CVGFR délibère collectivement et transmet au CSPGFR
- Rôle de validateur applicatif dans le code ≠ autorité institutionnelle du CVGFR
- Aucun mécanisme de traçabilité de délibération actuel dans le code
- Modèle : champ `chef_village` sur `FoncierLot` (foncier.py:184), `validation_chef_*` sur `FoncierAttestation` (foncier.py:287-289)

**Points nécessitant un avis juridique** :
- Fondement juridique de la révocation d'attestation (ne pas déduire du seul rôle applicatif)
- Distinction rôle applicatif / autorité institutionnelle

**Conditions à lever avant CONFIRMÉ** :
- [ ] Document d'architecture distinguant rôle applicatif et autorité institutionnelle (R1, R3)
- [ ] Traçabilité de la décision du comité implémentée (R2)
- [ ] Avis juridique sur le fondement de la révocation (R4)

**Décision du maître d'ouvrage** : ____________________  
**Statut final** : ____________________  
**Date** : ____________________

---

## 4. Matrice récapitulative des statuts provisoires

| Arbitrage | Statut provisoire | Conditions bloquantes | Responsable de la levée |
|-----------|-------------------|----------------------|------------------------|
| DEC-CSV-001 | PROPOSITION | C1 (dictionnaire validé) | Maître d'ouvrage + équipe technique |
| DEC-PDF-001 | À VALIDER | P1 (modèle officiel), P2-P5 (mentions légales, autorité, signature, révocation) | Maître d'ouvrage + autorité émettrice + responsable juridique |
| DEC-AUDIT-001 | PROPOSITION | A4 (avis juridique), A5 (arbitrage gestionnaire) | Responsable juridique + maître d'ouvrage |
| DEC-SYNC-001 | PROPOSITION | S7 (classification criticité, superficie=arbitrage humain) | Maître d'ouvrage + équipe technique |
| DEC-PERM-001 | PROPOSITION | M4 (arbitrage gestionnaire audit), M5 (lié PDF) | Maître d'ouvrage + équipe technique |
| DEC-ROLE-001 | PROPOSITION | R1-R4 (architecture + avis juridique) | Maître d'ouvrage + responsable juridique |

---

## 5. Règle de passage en CONFIRMÉ

Un arbitrage passe en statut `CONFIRMÉ` uniquement lorsque :
1. Le maître d'ouvrage a rendu sa décision explicite (case "Décision finale" renseignée et signée dans ce registre) ;
2. Toutes les conditions bloquantes listées pour cet arbitrage sont satisfaites avec preuves ;
3. Le registre est mis à jour avec le statut final et la date.

**Aucun arbitrage n'est CONFIRMÉ par défaut.** L'absence de décision du maître d'ouvrage maintient le statut PROPOSITION ou À VALIDER, et le HOLD demeure.

---

## 6. Documents liés

- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md` — analyse juridique et organisationnelle (version M04, écarts M03 corrigés)
- `MATRICE-PERMISSIONS-FONCIER-M04.md` — matrice de permissions détaillée (version M04)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M04.md` — contrats techniques de levée des HOLD (version M04)
- `RAPPORT-CONSOLIDATION-M04.md` — rapport maître de consolidation M04 (écarts M03→M04, vérifications techniques)
- `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M03.md` — version M03 (conservée, non modifiée)
- `MATRICE-PERMISSIONS-FONCIER-M03.md` — version M03 (conservée, non modifiée)
- `CONTRATS-TECHNIQUES-LEVEE-HOLD-M03.md` — version M03 (conservée, non modifiée)
- `REGISTRE-DECISIONS-FONCIER-M03-PROPOSITION.md` — version M03 (conservée, non modifiée)
- `AUDIT_CONFINEMENT_ARBITRAGES_MISSION_02.md` — rapport d'audit Mission 02 (confinement nominal)
