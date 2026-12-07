# Matrice de Permissions — Module Foncier M04

**Référence** : REG-ARBITRAGES-FONCIER-004  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Nature** : Audit et formalisation — lecture seule, aucune modification de code  
**Dépendance** : lire `ANALYSE-JURIDIQUE-ORGANISATIONNELLE-ARBITRAGES-M04.md` pour le contexte juridique  
**Règle M04** : aucune permission n'est déclarée CONFIRMÉ. L'état actuel est constaté, non validé. Aucun ajout, retrait ou modification de permission n'est effectué par ce document.

---

## 1. Méthode

Cette matrice reconstruit à partir du code réel (`backend/app/api/v1/foncier/router.py`, `src/context/AuthContext.tsx`, `tests/`) les permissions effectives du module Foncier. Elle distingue :

- **Implémenté** : contrôle présent dans le code, vérifié par les tests
- **Partiel** : contrôle présent mais incomplet ou incohérent entre rapport et code
- **Non implémenté** : aucune barrière de code dédiée

Aucune permission n'est ajoutée, retirée ou modifiée par ce document. Il constate l'état actuel et propose des extensions étiquetées.

---

## 2. Contrôle frontend — module "foncier"

### 2.1 ACCESS_LEVEL_MODULES (src/context/AuthContext.tsx)

| Rôle | Accès module "foncier" | Commentaire |
|------|----------------------|-------------|
| admin | Oui (`*`) | Accès universel |
| gerant | Oui | |
| secretaire | Oui | |
| gestionnaire | Oui | |
| ouvrier | Non | N'a pas le module |
| visiteur | Non | N'a pas le module |
| employe | Non | N'a pas le module |

### 2.2 Niveaux d'accès effectifs (`resolveAccessLevel`)

| Rôle applicatif | Niveau effectif | Signification |
|-----------------|-----------------|---------------|
| admin | admin | Global, sans restriction territoriale |
| gerant | gerant | Niveau gestionnaire |
| secretaire | secretaire | Niveau secrétaire |
| gestionnaire | gestionnaire | Niveau gestionnaire (délivrance) |
| ouvrier | employe (par défaut) | Niveau minimal, pas de module foncier |
| visiteur | employe (par défaut) | Niveau minimal, pas de module foncier |
| employe | employe | Niveau minimal, pas de module foncier |

`resolveAccessLevel(role, access_level)` : admin → "admin", gestionnaire → "gestionnaire", sinon `access_level` s'il est valide, sinon "employe".

### 2.3 hasAccess (frontend)

| Rôle | Fonction a accès à "foncier" ? | Note |
|------|------------------------------|------|
| admin | Oui | Toutes les opérations |
| gerant | Oui | Lecture, création, modification |
| secretaire | Oui | Lecture, création, modification |
| gestionnaire | Oui | Lecture, création, modification, délivrance |
| ouvrier | Non | Module absent |
| visiteur | Non | Module absent |
| employe | Non | Module absent |

---

## 3. Contrôle backend — permissions par opération

### 3.1 Répertoire des opérations et de leur contrôle

Toutes les références de ligne ont été vérifiées contre `backend/app/api/v1/foncier/router.py` (1456 lignes lues en intégralité).

| # | Opération | Endpoint | Méthode | Contrôle | Statut | Preuve |
|---|-----------|----------|---------|----------|--------|--------|
| 1 | Lecture villages | `GET /foncier/villages` | GET | Auth + territorial (lecteur) | Implémenté | router.py, test_security.py |
| 2 | Lecture lots | `GET /foncier/lots` | GET | Auth + territorial (lecteur) | Implémenté | router.py, test_security.py |
| 3 | Créer village | `POST /foncier/villages` | POST | Auth + territorial | Implémenté | router.py |
| 4 | Créer ilot | `POST /foncier/ilots` | POST | Auth + territorial | Implémenté | router.py |
| 5 | Créer lot | `POST /foncier/ilots/{id}/lots` | POST | Auth + territorial | Implémenté | router.py |
| 6 | Modifier lot | `PUT /foncier/lots/{id}` | PUT | Auth + territorial + row_version | Implémenté | router.py |
| 7 | Archiver lot | `DELETE /foncier/lots/{id}` | DELETE | Auth + territorial | Implémenté | router.py |
| 8 | Importer CSV lots | `POST /foncier/ilots/{ilot_id}/lots/import` | POST | Auth + territorial (403) | Implémenté | router.py:415, test_csv.py |
| 9 | Exporter CSV lots | `POST /foncier/lots/export` | POST | Auth + territorial (403) | Implémenté | router.py:554, test_csv.py |
| 10 | Générer PDF attestation | `POST /foncier/attestations/{id}/generate-pdf` | POST | Auth + territorial (lecteur) | Implémenté | router.py:818, test_pdf.py |
| 11 | Télécharger PDF | `GET /foncier/attestations/{id}/pdf` | GET | Auth + territorial | Implémenté | router.py:863 |
| 12 | Valider attestation | `POST /foncier/attestations/{id}/validate` | POST | `foncier.validate` (validateur) | Implémenté | router.py, test_security.py |
| 13 | Délivrer attestation | `POST /foncier/attestations/{id}/deliver` | POST | `foncier.deliver` (gestionnaire min) | Implémenté | router.py, test_security.py |
| 14 | Révoquer attestation | `POST /foncier/attestations/{id}/revoke` | POST | `foncier.revoke` (validateur) | Implémenté | router.py, test_security.py |
| 15 | Scanner/archiver | `POST /foncier/attestations/{id}/scan` | POST | `foncier.archive` (agent min) | Implémenté | router.py, test_security.py |
| 16 | Résoudre conflit sync | `POST /foncier/sync/queue/{id}/resolve` | POST | Auth + territorial (403) + version (409) | Implémenté | router.py:1246, test_sync.py |
| 17 | Gérer accès village | `POST /foncier/villages/{id}/access` | POST | `foncier.access.manage` (admin) | Implémenté | router.py:1072 |
| 18 | Révoquer accès village | `DELETE /foncier/villages/{id}/access/{user_id}` | DELETE | `foncier.access.manage` (admin) | Implémenté | router.py:1086 |
| 19 | Exporter audit CSV | `POST /foncier/audit/export-csv` | POST | role == "admin" uniquement | Implémenté | router.py:981 |
| 20 | Exporter audit PDF | `POST /foncier/audit/export-pdf` | POST | role == "admin" uniquement | Implémenté | router.py:1014 |
| 21 | RPC log audit foncier | `POST /foncier/rpc/log_foncier_audit` | POST | Auth requise (anonyme rejeté 401) | Implémenté | router.py, test_security.py |

**Routes supplémentaires non listées dans M03** :
- `POST /foncier/attestations/{id}/print` — router.py:745, aucun décorateur de permission spécifique (pas dans la liste M03)
- `POST /foncier/attestations/{id}/sign` — router.py:791, contrôle territorial niveau agent (pas dans la liste M03)

---

### 3.2 Matrice rôle × opération (effective)

| Opération | admin | gerant | secretaire | gestionnaire | agent | lecteur | ouvrier/visiteur/employe |
|-----------|-------|--------|------------|--------------|-------|---------|--------------------------|
| lecture villages/lots | ✅ | ✅ | ✅ | ✅ | ✅ (territorial) | ✅ (territorial) | ❌ |
| créer village/ilot/lot | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| modifier lot | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| archiver lot | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| importer CSV lots | ✅ | ✅ | ✅ | ✅ | ✅ (territorial) | ❌ | ❌ |
| exporter CSV lots | ✅ | ✅ | ✅ | ✅ | ✅ (territorial) | ✅ (territorial) | ❌ |
| générer PDF attestation | ✅ | ✅ | ✅ | ✅ | ✅ (territorial) | ✅ (territorial) | ❌ |
| valider attestation | ✅ | ❌ | ❌ | ❌ | ✅ (validateur) | ❌ | ❌ |
| délivrer attestation | ✅ | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ |
| révoquer attestation | ✅ | ❌ | ❌ | ❌ | ✅ (validateur) | ❌ | ❌ |
| scanner/archiver attestation | ✅ | ❌ | ❌ | ❌ | ✅ (agent) | ❌ | ❌ |
| résoudre conflit sync | ✅ | ✅ | ✅ | ✅ | ✅ (territorial) | ❌ | ❌ |
| gérer accès village | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| exporter audit CSV/PDF | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |

**Légende** : ✅ implémenté et testé · ❌ non implémenté ou non autorisé

**Écart notable** : l'administrateur global peut valider et révoquer sans `UserVillageAccess` individuel sur le village (pas de garde territorial pour admin sur `validate` et `revoke`). Ceci est constaté, non corrigé par ce document (documentation uniquement).

---

## 4. Écart rapport vs code (constat d'audit M04)

| Source | Affirmation | Réalité du code | Écart M04 |
|--------|-------------|-----------------|-----------|
| M03 CONTRATS-TECHNIQUES P6 | Contrôle d'expiration non impliqué | Implémenté (router.py:938) | P6 corrigé : implémenté, code vérifié |
| M03 DEC-PERM-001 | "(partiellement CONFIRMÉ si MO valide l'existant)" | Aucune permission confirmée | Mention CONFIRMÉ retirée (règle M04) |
| M03 DEC-SYNC-001 | `superficie` non critique (fusion auto) | Instruction M04 : arbitrage humain obligatoire | Reclassé (voir ANALYSE-JURIDIQUE-M04) |
| M03 DEC-ROLE-001 | "chef de ville" | Modèle : `chef_village` (foncier.py:184) | Terminologie corrigée |

---

## 5. Contrôles spécifiques détaillés

### 5.1 Délivrance (`foncier.deliver`)

- Rôle minimum : gestionnaire
- Validateur n'a PAS le droit de délivrer (test_route_deliver_requiert_permission_fonctionnelle)
- Admin peut délivrer sans UserVillageAccess individuel
- Gestionnaire nécessite UserVillageAccess niveau gestionnaire sur le village

### 5.2 Validation (`foncier.validate`)

- Rôle minimum : validateur (chef de village)
- Gestionnaire n'a PAS le droit de valider
- Admin peut valider sans UserVillageAccess individuel

### 5.3 Révocation (`foncier.revoke`)

- Rôle minimum : validateur
- Admin peut révoquer sans UserVillageAccess individuel (écart notable : pas de garde territorial pour admin)

### 5.4 Scan / Archive (`foncier.archive`)

- Rôle minimum : agent
- Niveau territorial agent minimum sur le village

### 5.5 Gestion des accès village (`foncier.access.manage`)

- Réservé à admin uniquement
- Grant et revoke d'accès utilisateur vers village

### 5.6 Signature d'attestation (`foncier.sign`, router.py:791)

- Contrôle territorial niveau agent sur le village
- Route non listée dans les arbitrages M03

### 5.7 Impression d'attestation (`foncier.print`, router.py:745)

- Aucun décorateur de permission spécifique
- Route non listée dans les arbitrages M03

---

## 6. Données personnelles et contrôles d'accès

### 6.1 Colonnes contenant des données personnelles (FoncierLot)

| Champ | Sensibilité | Accès lecture | Accès écriture |
|-------|-------------|---------------|----------------|
| proprietaire_nom / prénom | Élevée | lecteur+ | gestionnaire+ |
| proprietaire_date_naissance | Très élevée | lecteur+ | gestionnaire+ |
| proprietaire_cni | Très élevée | lecteur+ | gestionnaire+ |
| proprietaire_profession | Moyenne | lecteur+ | gestionnaire+ |
| proprietaire_telephone | Élevée | lecteur+ | gestionnaire+ |
| proprietaire_email | Élevée | lecteur+ | gestionnaire+ |
| proprietaire_photo | Très élevée | lecteur+ | gestionnaire+ |
| gps_lat / lng / precision | Moyenne | lecteur+ | gestionnaire+ |
| gps_bornage | Moyenne | lecteur+ | gestionnaire+ |

### 6.2 Colonnes système (jamais exposées en import/export)

`id`, `code_barre`, `row_version`, `created_at`, `updated_at`, `deleted_at`, `deleted_by`, `gps_bornage` (JSON technique), `publier_sur_vitrine`

---

## 7. Extensions proposées (non implémentées, en attente d'arbitrage)

| # | Permission proposée | Rôle cible | Justification | Statut |
|---|---------------------|------------|---------------|--------|
| P1 | `foncier.import` | admin, gerant, gestionnaire, agent | Séparer lecture et import CSV | PROPOSITION |
| P2 | `foncier.export` | admin, gerant, gestionnaire, lecteur | Séparer lecture et export CSV | PROPOSITION |
| P3 | `foncier.audit.export` | admin (extension gestionnaire en attente) | Export journal d'audit contient des données personnelles | PROPOSITION |
| P4 | `foncier.pdf.generate` | admin, gerant, gestionnaire | Conditionné à validation du modèle officiel (DEC-PDF-001) | PROPOSITION |
| P5 | `foncier.sync.resolve` | admin, gerant, gestionnaire, agent | Résolution de conflits de synchronisation | PROPOSITION |

**Règle** : ne pas accorder une permission d'export/audit par héritage simple de `foncier.read`. La lecture du journal d'audit (GET `/foncier/audit`) n'implique pas le droit d'exporter l'intégralité du journal.

---

## 8. Recommandations (documentation uniquement)

1. Confirmer les permissions actuellement implémentées (validate, archive, deliver, revoke, access.manage) comme état de référence, non comme décision confirmée.
2. Ajouter `foncier.import` et `foncier.export` comme permissions distinctes de `foncier.read` (sous réserve d'arbitrage MO).
3. Maintenir `foncier.audit.export` réservé à admin ; extension au gestionnaire sous condition (voir DEC-AUDIT-001).
4. Conditionner `foncier.pdf.generate` à la validation du modèle officiel (voir DEC-PDF-001).
5. Conserver le contrôle territorial sur toutes les opérations village/lot, sauf admin global.
6. Examiner l'écart notable : admin global sans garde territorial sur validate/revoke.
7. Ajouter des tests dédiés pour les routes d'export audit (actuellement non couvertes).
8. Couvrir les routes `print` et `sign` (non listées dans M03) dans la matrice de permissions.

---

## 9. Sources

- `backend/app/api/v1/foncier/router.py` — lignes 415, 554, 745, 791, 818, 863, 923-946, 981, 1014, 1072, 1086, 1117, 1128, 1132, 1246
- `backend/app/models/foncier.py` — modèle FoncierLot (chef_village:184), FoncierAttestation (validation_chef_*:287-289), UserVillageAccess
- `src/context/AuthContext.tsx` — ACCESS_LEVEL_MODULES, resolveAccessLevel, hasAccess
- `backend/tests/test_foncier_security.py` — 24 tests de permission
- `backend/tests/test_foncier_csv.py` — 13 tests import/export
- `backend/tests/test_foncier_pdf_priority2.py` — tests PDF et génération
- `backend/tests/test_foncier_sync_conflict.py` — 17 tests résolution de conflits
- `AUDIT_CONFINEMENT_ARBITRAGES_MISSION_02.md` — rapport d'audit Mission 02
