# Analyse Juridique et Organisationnelle — Arbitrages Foncier M03

**Référence** : REG-ARBITRAGES-FONCIER-001  
**Date** : 2026-12-04  
**Branche** : main-next (HEAD fea72962)  
**Mission** : M03 — Instruction des arbitrages et préparation de la levée des HOLD  
**Nature** : Audit et formalisation uniquement — lecture seule, aucune modification de code

---

## 1. Contexte

Cette analyse instruite les six arbitrages métier en attente sur le module Foncier du projet GNAMBA / EGS. Elle confronte les choix techniques et organisationnels au cadre légal ivoirien applicable, distingue les rôles applicatifs des autorités institutionnelles, et formule des recommandations pour le maître d'ouvrage.

Les textes de référence examinés :

| N° | Texte | Objet |
|----|-------|-------|
| T1 | Loi n° 98-750 du 23 décembre 1998 (modifiée par les lois n° 2004-412 et n° 2013-655) | Domaine foncier rural |
| T2 | Décret n° 2019-266 du 27 mars 2019 | Modalités d'application au domaine foncier rural coutumier |
| T3 | Décret n° 2019-264 du 27 mars 2019 | Organisation et attributions des CSPGFR et CVGFR |
| T4 | Arrêté n° 744/MINADER/CAB du 5 novembre 2019 | Modèles officiels des formulaires de sécurisation foncière rurale |
| T5 | Loi n° 2013-450 du 19 juin 2013 | Protection des données à caractère personnel |

**Principe de distinction appliqué** : obligation légale explicite ≠ organisation institutionnelle ≠ règle interne GNAMBA ≠ proposition de conception ≠ point nécessitant un avis juridique. GNAMBA ne confère aucun droit foncier ni autorité administrative par le seul usage de ses fonctionnalités.

---

## 2. Synthèse des six arbitrages

| # | Arbitrage | Choix initial | Statut preuves | Statut juridique | Statut organisationnel | Recommandation |
|---|-----------|---------------|----------------|------------------|------------------------|----------------|
| DEC-CSV-001 | Import CSV lots | B — tous les champs du modèle | PARTIELLES (modèle lu, pas de dictionnaire métier validé) | N/A (règle interne) | N/A | B révisé : champs métier autorisés, exclusions système/calculés/sensibles |
| DEC-PDF-001 | Document PDF attestation | A — brouillon interne NON OFFICIEL | PARTIELLES (routes implémentées, pas de modèle officiel) | À valider (modèle officiel manquant) | À valider (autorité émettrice non définie) | PROPOSITION : fiche non officielle avec mention explicite |
| DEC-AUDIT-001 | Export journal d'audit | B — admin et gestionnaire | PARTIELLES (routes implémentées, admin uniquement en code) | À valider (Loi 2013-450) | À valider (qui peut exporter l'audit) | CONSERVER admin, préparer gestionnaire comme permission distincte |
| DEC-SYNC-001 | Synchronisation hors ligne | C — fusion automatique guidée | PARTIELLES (route impliquée, tests SQLite uniquement) | N/A (règle interne) | N/A | PROPOSITION : classification par criticité, arbitrage humain pour données sensibles |
| DEC-PERM-001 | Matrice permissions | C — permissions confirmées uniquement | PARTIELLES (contradictions rapport/code/tests identifiées) | N/A | N/A | CONFIRMER les permissions existantes, documenter les écarts |
| DEC-ROLE-001 | Chef de village validateur | Confirmation du rôle validateur | PARTIELLES (code lu, pas de délibération CVGFR tracée) | À valider (décret 2019-264) | À valider (rôle comité distinct) | PROPOSITION : rôle applicatif distinct de l'autorité institutionnelle |

---

## 3. Instruction détaillée par arbitrage

### DEC-CSV-001 — Import CSV (Choix initial : B, tous les champs du modèle)

#### 3.1 Modèle réel examiné (backend/app/models/foncier.py)

**FoncierLot** (table `foncier_lots`) — colonnes réelles :

| Champ | Type | Importable ? | Justification |
|-------|------|-------------|---------------|
| id | UUIDAsText (PK) | NON | Identifiant technique système |
| ilot_id | UUIDAsText (FK) | NON | Identifiant technique, résolu par l'URL de la route |
| numero_lot | String(50), NOT NULL | OUI | Identifiant métier du lot |
| reference | String(100), NOT NULL, unique | OUI | Référence métier |
| code_barre | String(64), NOT NULL, unique | NON | Identifiant technique généré par le système |
| superficie | Numeric(10,2), NOT NULL | OUI | Champ métier mesurable |
| prix | Numeric(12,2) | OUI | Champ métier (prix d'acquisition) |
| statut | String(20), default "actif" | CONDITIONNEL | Valeurs autorisées : actif, vendu, litige, reserve, annule, archive |
| proprietaire_client_id | UUIDAsText (FK parties) | CONDITIONNEL | Référence à une identité métier existante (doit exister) |
| proprietaire_nom/prénom | String(255) | CONDITIONNEL | Données personnelles — voir section protection des données |
| proprietaire_* (naissance, CNI, profession, téléphone, email) | Divers | NON | Données personnelles sensibles — hors scope d'import CSV |
| gps_lat/lng, gps_precision | Numeric | CONDITIONNEL | Données de géolocalisation métier |
| gps_bornage | JSON | NON | Donnée technique complexe |
| chef_village | String(255) | CONDITIONNEL | Référence métier (nom du chef de village) |
| arrete_prefectoral, arrete_date | Text/Date | CONDITIONNEL | Référence administrative |
| publier_sur_vitrine | Boolean | NON | Indicateur technique d'affichage |
| date_cession, prix_cession | Date/Numeric | CONDITIONNEL | Données de transaction |
| notes | Text | OUI | Champ libre métier |
| row_version, created_at, updated_at, deleted_at, deleted_by | Divers | NON | Champs système / audit |
| client_updated_at, last_modified_device_id | Divers | NON | Champs de synchronisation client |
| retention_until, created_by, updated_by | Divers | NON | Champs système / audit |

**_CSV_CANONICAL_COLUMNS** (router.py:1128) : `["numero_lot", "reference", "superficie", "prix", "statut", "ilot_id"]`  
**_CSV_REQUIRED_COLUMNS** (router.py:1132) : `{"numero_lot", "superficie"}`

#### 3.2 Classification proposée

| Classe | Champs | Règle |
|--------|--------|-------|
| Importable sans restriction | numero_lot, reference, superficie, prix, statut, notes | Champs métier canoniques, validés |
| Importable conditionnel | proprietaire_client_id, chef_village, arrete_*, gps_*, date_cession, prix_cession | Doivent respecter des références existantes ou formats valides |
| Non importable | id, code_barre, row_version, created_at, updated_at, deleted_*, gps_bornage, publier_sur_vitrine, proprietaire_* (données personnelles) | Champs système, techniques ou sensibles |

#### 3.3 Contrôles de validation (déjà implémentés)

- Détection du délimiteur (`,` ou `;`) — `_detect_delimiter` (router.py:1137)
- Rejet des colonnes inconnues — 400 (router.py:464-466)
- Colonnes requises manquantes — 400 (router.py:468-470)
- Doublon intra-fichier — rejet (router.py:502-504)
- Doublon en base sur l'îlot — rejet (router.py:507-508)
- Superficie positive — validation (router.py:517-518)
- Prix non négatif — validation (router.py:527-528)
- Statut dans l'énumération autorisée — validation (router.py:531-532)
- Neutralisation d'injection de formules CSV — `_neutralize_csv_cell` (router.py:1145)
- Contrôle territorial — 403 si pas d'accès au village (router.py:443-444)

#### 3.4 Risques métier et techniques

| Risque | Gravité | Mitigation existante | Mitigation recommandée |
|--------|---------|----------------------|------------------------|
| Corruption de données foncières par import massif | Élevée | Scoping territorial, colonnes canoniques, doublons détectés | Log d'audit explicite `IMPORT_CSV` par utilisateur et village |
| Modification de lots existants | Moyenne | Rejet des doublons de `numero_lot` en base | Ajouter une option `mode: upsert | insert-only` explicite |
| Injection de formule CSV | Moyenne | Neutralisation par apostrophe préfixe | Maintenir et tester régulièrement |
| Données personnelles exposées via CSV | Élevée (RGPD ivoirien) | Colonnes personnelles exclues du canon | Ne jamais inclure les champs `proprietaire_*` dans l'export/import CSV |

#### 3.5 Preuves nécessaires à la levée du HOLD

- [ ] Dictionnaire des champs validé par le maître d'ouvrage
- [ ] Tests d'import sur base de production-like (PostgreSQL)
- [ ] Log d'audit `IMPORT_CSV` implémenté et testé
- [ ] Réception métier sur un échantillon de fichiers CSV réels

---

### DEC-PDF-001 — Document PDF attestation (Choix initial : A, brouillon interne NON OFFICIEL)

#### 3.6 Modèles officiels (Arrêté n° 744/MINADER/CAB)

L'arrêté n° 744/MINADER/CAB du 5 novembre 2019 définit les modèles officiels des formulaires relatifs à la sécurisation foncière rurale. Aucun document de ce type n'a été trouvé dans le dépôt (`STATUT-MODELE-PDF-ATTESTATION.md` référencé est absent). Le statut indiqué dans les rapports est "PDF delivery BLOCKED pending official model", mais le code implémente déjà la génération et le téléchargement PDF.

**Point nécessitant un avis juridique** : la production d'un document imitant le certificat foncier officiel sans modèle validé expose GNAMBA à un risque de confusion et de contrefaçon de document administratif.

#### 3.7 État actuel du code (router.py:818-917)

- `POST /foncier/attestations/{id}/generate-pdf` (ligne 818) : génère le PDF à partir de `qr_payload` (ou `verify_url` en fallback), refuse 409 si révoqué, retourne 503 si dépendance PDF manquante
- `GET /foncier/attestations/{id}/pdf` (ligne 863) : télécharge le PDF généré
- Contrôle territorial : `lecteur` sur le village du lotissement (403 sinon)
- Audit : `service.audit_pdf_generation(attestation, user_id)` journalise l'action

#### 3.8 Risques spécifiques PDF (constatés dans le code)

| Risque | Description | Statut dans le code |
|--------|-------------|---------------------|
| Hash ≠ signature | `calculate_hash` est une empreinte d'intégrité (exclut id/timestamps), pas une signature juridique. Non opposéable à un tiers. | Implémenté et testé |
| Aucun modèle officiel | Pas de modèle d'attestation coutumière validé par l'autorité compétente | Document manquant (STATUT-MODELE-PDF-ATTESTATION.md absent) |
| Aucune mention légale | Pas d'obligation légale affichée sur le PDF | Non implémenté |
| Aucune autorité émettrice | Pas d'identification de l'autorité qui délivre l'attestation | Partiel (chef_village, validation_chef_nom) |
| Pas de signature numérique | Pas de signature numérique sur le document généré | Colonne `signature_numerique` existe, non exploitée |
| Pas de timbre officiel | Pas de timbre/cachet de l'autorité sur le PDF | Non implémenté |
| Pas de révocation publique | Une attestation révoquée reste vérifiable via l'API mais pas de liste publique de révocation | `statut = revoque` existe, pas de publication |
| Pas d'expiration vérifiable | `date_expiration` existe mais pas de contrôle d'expiration dans la vérification publique | Colonne présente, non exploitée publiquement |
| Risque de confusion | Une attestation "valide" (imprimable) n'est pas "délivrée" (authentique publiquement), mais les deux peuvent générer un PDF | Distinction implémentée (`authentique` = false pour "valide") |

#### 3.9 Vérification de la mention « DOCUMENT NON OFFICIEL — NE VAUT PAS CERTIFICAT FONCIER »

La route `generate-pdf` n'insère actuellement aucune mention de ce type dans le document généré. Le template PDF (via `render_attestation_pdf`) utilise `qr_payload` ou `verify_url` mais n'inclut pas de mention légale explicite.

**Aucun mécanisme ne permet actuellement de transformer le brouillon en document officiel par simple changement de statut** — le statut `delivre` est un booléen sur l'attestation, mais le PDF généré est identique quel que soit le statut (tant que non révoqué).

#### 3.10 Recommandation

**STATUT : PROPOSITION** (pas de CONFIRMÉ sans approbation du maître d'ouvrage)

1. Maintenir la génération PDF en mode « brouillon interne / non officiel »
2. Ajouter la mention explicite : « DOCUMENT NON OFFICIEL — NE VAUT PAS CERTIFICAT FONCIER »
3. Bloquer le déploiement en production tant qu'aucun modèle officiel n'a été validé et que les mentions légales, autorité émettrice, et mécanisme de révocation publique ne sont pas définis
4. Ne pas considérer la génération/impression PDF comme une fonctionnalité de production à ce stade

---

### DEC-AUDIT-001 — Export journal d'audit (Choix initial : B, administrateur et gestionnaire autorisé)

#### 3.11 État actuel du code (router.py:981-1057)

**export-csv** (ligne 981) :
```python
if current_user.get("role") != "admin":
    raise HTTPException(403, "Accès réservé à l'administrateur")
```

**export-pdf** (ligne 1014) :
```python
if current_user.get("role") != "admin":
    raise HTTPException(403, "Accès réservé à l'administrateur")
```

Les deux routes sont strictement réservées au rôle `admin`. Aucun rôle `gestionnaire` n'est autorisé actuellement.

#### 3.12 Données personnelles présentes dans les exports

L'export CSV inclut : Date, Utilisateur (`user_name`), Rôle (`user_role`), Action, Entité, ID Entité, Détails (`new_values`). Ces données peuvent contenir des informations personnelles sur les utilisateurs et potentiellement sur les entités foncières concernées.

**Loi n° 2013-450 du 19 juin 2013** (protection des données personnelles en Côte d'Ivoire) s'applique. L'export du journal d'audit constitue un traitement de données personnelles qui doit être proportionné, limité aux destinataires autorisés, et faire l'objet d'une journalisation elle-même.

#### 3.13 Compatibilité avec le choix C (permissions)

Le choix initial B (admin + gestionnaire) est incompatible avec l'implémentation actuelle qui ne permet que l'admin. Le choix C (permissions déjà confirmées uniquement) signifierait : conserver l'admin existant, et préparer l'extension au gestionnaire comme **permission distincte** (`foncier.audit.export`), non activée tant qu'elle n'est pas approuvée.

**Ne pas attribuer le droit gestionnaire par simple héritage de `foncier:read`.** La lecture du journal d'audit (route GET `/foncier/audit`) n'implique pas le droit d'exporter l'intégralité du journal.

#### 3.14 Recommandation

**STATUT : PROPOSITION**

1. Conserver le droit administrateur existant (implémenté, testé)
2. Préparer l'extension au gestionnaire comme permission distincte `foncier.audit.export`, non activée par défaut
3. Ajouter une entrée d'audit sur chaque export lui-même (qui a exporté l'audit, quand, quels filtres)
4. Ajouter des tests dédiés pour les routes d'export audit (actuellement non couvertes)
5. Valider la conformité avec la Loi 2013-450 auprès du responsable juridique avant extension au gestionnaire

---

### DEC-SYNC-001 — Synchronisation hors ligne (Choix initial : C, fusion automatique guidée)

#### 3.15 État actuel du code (router.py:1246-1331)

La route `POST /foncier/sync/queue/{queue_item_id}/resolve` (ligne 1246) implémente trois résolutions :
- `server` : abandonne les modifications locales, garde l'état serveur
- `local` : applique le payload client sur le lot
- `merge` : applique des données fusionnées (`merged_data`)

Contrôles appliqués :
- Contrôle territorial (403 si pas d'accès au village du lot)
- Contrôle de version optimiste (409 si `expected_row_version` ne correspond pas)
- Validation par champ (422 via `_validate_lot_field`)
- Allowlist des champs autorisés (`_ALLOWED_LOT_FIELDS`)

**_ALLOWED_LOT_FIELDS** (router.py:1117) : 21 champs dont `numero_lot`, `reference`, `superficie`, `prix`, `statut`, `proprietaire_client_id`, `proprietaire_nom`, `proprietaire_prenom`, `gps_lat`, `gps_lng`, `gps_precision`, `gps_bornage`, `chef_village`, `arrete_prefectoral`, `arrete_date`, `publier_sur_vitrine`, `date_cession`, `prix_cession`, `notes`, `client_updated_at`, `last_modified_device_id`

Champs exclus (système) : `id`, `row_version`, `created_at`, `updated_at`, `deleted_at`, `deleted_by`

#### 3.16 Classification des champs par criticité

| Niveau | Champs | Règle de fusion |
|--------|--------|-----------------|
| Non critique (fusion auto) | `numero_lot`, `reference`, `superficie`, `prix`, `statut`, `notes`, `date_cession`, `prix_cession` | Fusion automatique acceptable (données descriptives) |
| Métadonnées (fusion conditionnelle) | `gps_lat`, `gps_lng`, `gps_precision`, `gps_bornage`, `chef_village`, `arrete_prefectoral`, `arrete_date` | Fusion conditionnelle — vérifier cohérence géographique et administrative |
| Critique (arbitrage humain) | `proprietaire_client_id`, `proprietaire_nom`, `proprietaire_prenom`, `publier_sur_vitrine` | Arbitrage humain requis — identité des détenteurs de droits, visibilité publique |
| Bloquant (jambe fusion auto) | Validations, révocations, délivrances d'attestation | Non concernées par ce scope (lots uniquement) |

#### 3.17 Recommandation

**STATUT : PROPOSITION**

1. Fusion automatique des données descriptives non critiques (superficie, prix, statut, notes)
2. Fusion conditionnelle des métadonnées (GPS, arrêté préfectoral, chef village) avec vérification de cohérence
3. Arbitrage humain obligatoire pour l'identité des détenteurs de droits (proprietaire_*)
4. Blocage de la fusion automatique des validations, révocations et délivrances (hors scope lots, mais principe à retenir)
5. Conserver le versionnement optimiste existant (row_version, 409)
6. Conserver les journaux de résolution (resolution, resolved_by, resolved_at déjà implémentés)
7. Planifier les tests PostgreSQL (actuellement SQLite uniquement)

---

### DEC-PERM-001 — Matrice de permissions rôle × fonction

#### 3.18 Reconstitution de la matrice réelle

| Rôle | Accès module "foncier" (frontend) | Opérations backend confirmées | Contrôle territorial |
|------|-----------------------------------|------------------------------|---------------------|
| admin | Oui (`*`) | Toutes, y compris validate/revoke sans UserVillageAccess | Non requis (global) |
| gerant | Oui | Lecture, création, modification | Requis (niveau village) |
| secretaire | Oui | Lecture, création, modification | Requis (niveau village) |
| gestionnaire | Oui | Lecture, création, modification, deliver | Requis (niveau gestionnaire) |
| ouvrier | Non | — | N/A |
| visiteur | Non | — | N/A |
| employe | Non | — | N/A |

**Permissions par opération (backend)** :

| Opération | Endpoint | Permission requise | Rôle minimum | Test sécurité |
|-----------|----------|-------------------|--------------|---------------|
| validate | POST /attestations/{id}/validate | `foncier.validate` | validateur | test_route_validate_requiert_permission_fonctionnelle |
| archive/scan | POST /attestations/{id}/scan | `foncier.archive` | agent | (via test_scan_requiert_niveau_agent_minimum) |
| deliver | POST /attestations/{id}/deliver | `foncier.deliver` | gestionnaire | test_route_deliver_requiert_permission_fonctionnelle |
| revoke | POST /attestations/{id}/revoke | `foncier.revoke` | validateur | test_admin_sans_acces_village_peut_revoquer |
| import CSV | POST /ilots/{id}/lots/import | — (auth + territorial) | agent | test_import_* |
| export CSV | POST /lots/export | — (auth + territorial) | lecteur | test_export_* |
| export audit CSV/PDF | POST /audit/export-csv, /audit/export-pdf | — (role == admin) | admin | (aucun test dédié) |
| generate-pdf | POST /attestations/{id}/generate-pdf | — (auth + territorial) | lecteur | (via test_foncier_pdf_priority2.py) |
| resolve sync | POST /sync/queue/{id}/resolve | — (auth + territorial) | agent | test_resolve_* |

#### 3.19 Contradictions identifiées

| Source | Affirmation | Réalité du code | Écart |
|--------|-------------|-----------------|-------|
| RAPPORT_PREPARATION_PRODUCTION.md | Matrice complète (read/create/update/export/configure/audit.*) encore OPEN | Fonctions read/create/update/implémentées et testées ; export/configure/audit.* partiellement impliquées | La matrice est plus avancée que déclaré |
| MODULE_STATUS.md | `foncier.validate/archive/deliver/revoke` appliqués au niveau service | Confirmé par les tests (24/24 test_foncier_security.py) | Conforme |
| LIVRABLE_FONCIER.md | `foncier.access.manage` réservé admin sur grant/revoke d'accès village | Confirmé (router.py:1072, 1086) | Conforme |
| Rapports | 7 routes en 501 HOLD | Toutes implémentées et appelables (Mission 02) | **Écart majeur : confinement nominal, non réel** |

#### 3.20 Recommandation

**STATUT : CONFIRMÉ pour les permissions existantes, PROPOSITION pour les extensions**

1. Confirmer les permissions actuellement implémentées (validate, archive, deliver, revoke)
2. Ajouter `foncier.import` et `foncier.export` réservés à admin, gerant, gestionnaire
3. Ajouter `foncier.audit.export` réservé à admin (extension gestionnaire en attente, voir DEC-AUDIT-001)
4. Ajouter `foncier.pdf.generate` réservé à admin, gerant, gestionnaire (une fois le modèle officiel validé, voir DEC-PDF-001)
5. Ne pas confondre accès en lecture (`foncier.read`) et autorisation d'exécuter une opération sensible

---

### DEC-ROLE-001 — Chef de village (Choix initial : confirmation du rôle de validateur)

#### 3.21 Confrontation au décret n° 2019-264

Le décret n° 2019-264 du 27 mars 2019 organise les CVGFR (Comités Villageois de Gestion du Foncier Rural) :

- Le chef de village est **président du CVGFR** (attribution institutionnelle)
- Le CVGFR délibère collectivement (quorum, règles de délibération à définir)
- Le CVGFR transmet les dossiers au CSPGFR (Comité Sous-Préfectoral)
- Le sous-préfet et le préfet ont des rôles distincts dans la chaîne de décision

**Le chef de village en tant que président du CVGFR n'est pas le CVGFR lui-même.** Son action applicative dans GNAMBA (rôle de validateur) ne doit pas être assimilée automatiquement à une délibération collective du CVGFR.

#### 3.22 Recommandation

**STATUT : PROPOSITION**

1. Le chef de village peut conserver un rôle de validateur applicatif dans GNAMBA
2. Son action ne doit pas être assimilée automatiquement à une délibération collective du CVGFR
3. GNAMBA devrait tracer séparément : la décision du comité, la date de délibération, le quorum, le résultat, les membres/signatures requis, l'identité du chef de village ayant enregistré la décision
4. Le fondement organisationnel et juridique de la révocation doit être examiné séparément — ne pas déduire un pouvoir de révocation officiel du seul rôle de validateur applicatif

---

## 4. Protection des données (Loi n° 2013-450)

### 4.1 Données personnelles traitées par le module Foncier

| Donnée | Finalité | Destinataires | Durée conservation | Sensibilité |
|--------|----------|---------------|-------------------|-------------|
| nom, prénom du propriétaire | Identification du détenteur de droits | Chef de village, validateur, gestionnaire | Durée de vie du lot + archivage | Élevée |
| CNI, date/lieu de naissance | Vérification d'identité | Chef de village, validateur | Durée de vie du lot | Très élevée |
| téléphone, email | Contact | Gestionnaire, chef de village | Durée de vie du lot | Élevée |
| photo, empreinte | Biométrique | Chef de village | Durée de vie du lot | Très élevée |
| GPS, bornage | Localisation de la parcelle | Tous rôles avec accès village | Durée de vie du lot | Moyenne |
| nom, rôle de l'utilisateur connecté | Audit | Admin | Durée de conservation des logs | Moyenne |

### 4.2 Points nécessitant une validation juridique

1. **Base légale du traitement** : le traitement des données personnelles des propriétaires fonciers doit reposer sur une base légale claire (mission d'intérêt public, exécution d'une tâche d'intérêt public, ou consentement)
2. **Durée de conservation** : doit être définie et documentée, avec archivage ou suppression après le délai requis
3. **Droits des personnes** : droit d'accès, de rectification, d'opposition doit être effectif
4. **Export d'audit** : l'export du journal d'audit contient des données personnelles (noms, rôles des utilisateurs) — réservée à l'admin, extension au gestionnaire sous condition
5. **Hébergement** : localisation des serveurs, éventuels transferts vers un pays tiers

**Ne pas conclure à la conformité juridique sur la seule base de tests techniques.** Les points ci-dessus nécessitent une validation par le responsable juridique ou le responsable du traitement.

---

## 5. Points nécessitant un avis juridique

Les points suivants ont été identifiés comme nécessitant un avis juridique formel du responsable juridique ou du responsable du traitement :

1. **DEC-PDF-001** : Aucun modèle officiel d'attestation coutumière n'a été validé (Arrêté n° 744/MINADER/CAB). La génération d'un document imitant un certificat foncier officiel sans modèle validé expose à un risque juridique.
2. **DEC-AUDIT-001** : L'export du journal d'audit contient des données personnelles (Loi n° 2013-450). L'extension au rôle gestionnaire nécessite une validation de proportionnalité.
3. **DEC-ROLE-001** : Le rôle de chef de village comme président du CVGFR (Décret n° 2019-264) est distinct du rôle de validateur applicatif dans GNAMBA. La révocation d'attestation ne doit pas être déduite du seul rôle applicatif.
4. **Protection des données** : Base légale, durée de conservation, droits des personnes concernant les données personnelles des propriétaires fonciers.

---

## 6. Conclusion

Aucune implémentation n'est autorisée par cette mission. Les recommandations ci-dessus sont soumises au maître d'ouvrage pour arbitrage final. Les six arbitrages ont été instruits avec identification des écarts entre rapports, code et tests, et les points nécessitant un avis juridique ont été explicitement listés.

**Rapport suivant** : `MATRICE-PERMISSIONS-FONCIER-M03.md` (matrice détaillée), `CONTRATS-TECHNIQUES-LEVEE-HOLD-M03.md` (contrats techniques), `REGISTRE-DECISIONS-FONCIER-M03-PROPOSITION.md` (registre des décisions).