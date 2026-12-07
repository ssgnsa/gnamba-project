# GNAMBA EGS — M03-M / LOT 0.5b
## Décisions schéma et plan backend

**Date :** 2026-12-06  
**Référence fournie par le mandat :** LOT 0.5a-v5 PASS, Alembic head `041_add_foncier_sync_queue`.  
**Statut de ce plan : HOLD documentaire.** Les décisions métier ci-dessous sont reprises comme validées et non négociables. Le dump annoncé existe dans `/tmp/egs_foncier_schema_v5.sql` (394 lignes) et confirme les éléments de schéma repris ici. Toutefois, le rapport partagé `reports/egs/M03-M_LOT0.5a_SCHEMA_REEL.md` présent dans le dépôt porte encore le titre et le verdict de la v3 BLOCKED. Le dump schema-only ne prouve ni `alembic_version.version_num`, ni tous les findings F1–F6. Ce décalage de pièce de référence est à régulariser avant l’exécution des corrections ; aucun fichier de code n’a été modifié dans ce lot.

## Sources et portée des preuves

- Le dump v5 consulté est un `pg_dump --schema-only` limité aux tables Foncier ; il contient 394 lignes et décrit PostgreSQL 16.15. Il permet de vérifier les colonnes et contraintes de ces tables, pas leur contenu ni le schéma de production.
- Dans ce dump, `foncier_villages.statut` et `superficie_totale` sont nullable (lignes 195–196) ; les colonnes `foncier_lots.limites_nord/sud/est/ouest` sont `TEXT` nullable (123–126), et les variantes numériques ainsi que `latitude`/`longitude` ne sont pas déclarées dans `foncier_lots`.
- `prix` et `prix_cession` sont deux colonnes `NUMERIC(12,2)` nullable dans `foncier_lots` (77, 99). `prix_catalogue` est absent. `statut` est `NOT NULL DEFAULT 'actif'` (78).
- La même preuve confirme NOT NULL pour les huit champs Famille A listés en section 1.1 et pour `code_barre` (159). Le dump permet de confirmer l’absence d’une colonne dans cette table ; il ne prouve pas l’absence de données sur d’autres environnements.
- Le mandat fournit `head=041` et les résumés F1–F6. Ils sont repris comme contexte fourni, mais ne sont pas tous vérifiables dans le dump limité aux quatre tables.

## Section 1 — Registre des décisions schéma

| Champ | Décision validée | Preuve empirique v5 | Migration corrective proposée | LOT cible |
|---|---|---|---|---|
| `foncier_villages.statut` | DROP | Présent, `VARCHAR`, nullable dans le dump (195) ; absent du modèle ORM courant, des schémas Pydantic et des DTO/types partagés examinés. | 042 provisoire : suppression de cette seule colonne. | Backend / migration |
| `foncier_villages.superficie_totale` | DROP | Présente, `DOUBLE PRECISION`, nullable (196) ; absente du contrat Village courant. | 042 provisoire : suppression avec `statut`. | Backend / migration |
| `foncier_lots.limites_nord/sud/est/ouest` | DROP de ces quatre colonnes de `foncier_lots` | Présentes comme `TEXT NULL` dans le dump (123–126) ; absentes du modèle `FoncierLot` et des schémas Lot. | 043 provisoire : suppression des quatre colonnes sur `foncier_lots` seulement. | Backend / migration |
| `foncier_lots.limite_*_lat` / `limite_*_lng` | ABSENTES de la table ; retirer les huit propriétés TS fantômes | Absentes du DDL des lots ; non déclarées comme colonnes par les migrations consultées. | Aucune migration DB ; retrait de type/modèle de formulaire en LOT 1. | Frontend LOT 1 |
| `foncier_lots.latitude` / `longitude` | ABSENTES de la table ; retirer ces alias TS | Absentes du DDL des lots ; les noms persistés/API sont `gps_lat` / `gps_lng`. | Aucune migration DB ; retirer les alias en LOT 1 ou mapper explicitement vers `gps_lat/gps_lng` si le besoin UI est confirmé. | Frontend LOT 1 |
| `foncier_lots.prix` | CONSERVER, renommer en `prix_catalogue` | `NUMERIC(12,2) NULL` (77) ; colonne cible absente du dump. | 044 provisoire : rename atomique `prix` → `prix_catalogue`, sans conversion de type. | Backend + contrat API + frontend |
| `foncier_lots.prix_cession` | CONSERVER distinct de `prix_catalogue` | `NUMERIC(12,2) NULL` (99), distinct de `prix`. | Pas de renommage ni fusion ; conserver dans 044. | Backend + contrat API + frontend |
| Famille A Village (5 champs) | ORM doit déclarer `nullable=False` | Les cinq colonnes sont NOT NULL dans le dump (186–190). | Pas de migration DDL nécessaire : la contrainte existe déjà. | ORM / tests backend |
| Famille A Lot (3 champs) | ORM doit déclarer `nullable=False` | `gps_bornage`, `publier_sur_vitrine`, `row_version` sont NOT NULL (93, 97, 101). | Pas de migration DDL nécessaire : la contrainte existe déjà. | ORM / tests backend |

### Section 1.1 — Champs Famille A

Rendre explicitement `nullable=False` dans SQLAlchemy, sans autre changement de champ :

| Modèle | Attributs ORM à expliciter | Preuve dump |
|---|---|---|
| `FoncierVillage` | `primary_color`, `secondary_color`, `layout_preference`, `config_jsonb`, `actif` | NOT NULL, avec defaults, lignes 186–190 |
| `FoncierLot` | `gps_bornage`, `publier_sur_vitrine`, `row_version` | NOT NULL, avec defaults, lignes 93, 97, 101 |

Ces colonnes sont déjà NOT NULL dans la base v5 : il n’y a donc pas lieu de créer une migration « N+4 » qui réapplique une contrainte identique. `code_barre` est également NOT NULL empiriquement, mais son modèle déclare déjà `nullable=False` ; il n’appartient pas à Famille A. Les colonnes confirmées NULL (`prix`, `prix_cession`, champs facultatifs propriétaire/administratifs et coordonnées GPS) ne requièrent aucune action de nullabilité ORM. Les contraintes réelles des bases de déploiement restent à contrôler contre la migration v5 avant application.

**Conflit résiduel non vérifié par la preuve locale :** dérive éventuelle entre le dump de test et chaque base existante. Aucun DDL de production/staging n’a été fourni ; aucune affirmation de conformité de ces bases ne doit être tirée du dump de test.

### Section 1.2 — Types TypeScript manuels plus stricts que l’API générée

Aligner les projections de lecture avec le DTO généré ; conserver des DTO d’écriture/formulaire séparés.

| Type partagé | Champ manuel plus strict | Contrat API généré actuel | Cible de typage |
|---|---|---|---|
| `FoncierVillage` | `region`, `departement`, `commune` | optionnels et nullables | `?: string \| null` |
| `FoncierLot` | `proprietaire_nom`, `proprietaire_prenom`, `proprietaire_naissance_date`, `proprietaire_naissance_lieu`, `proprietaire_cni_numero`, `proprietaire_cni_date`, `proprietaire_cni_lieu`, `proprietaire_profession`, `proprietaire_telephone` | optionnels et nullables dans `LotResponse` | `?: T \| null` selon le champ |
| `FoncierLot` | `chef_village`, `arrete_prefectoral`, `arrete_date` | optionnels et nullables | `?: T \| null` |
| `FoncierLot` | `date_cession`, `prix_cession`, `notes` | optionnels et nullables | `?: T \| null` |

`statut` mérite un ajustement du contrat Pydantic/DTO avant de relâcher le type manuel : la DB v5 le rend NOT NULL, alors que le DTO généré actuel le marque optionnel. Cible recommandée : réponse API requise et non nulle, plutôt que type de lecture affaibli. `code_barre` est NOT NULL dans la DB et requis dans le type manuel, mais absent de `LotResponse` généré : exposer ce champ dans le schéma de réponse et régénérer le DTO, ou documenter une projection API qui l’omet ; ne pas conclure qu’il est nullable. `row_version` est inversement requis dans le DTO réponse, mais optionnel/null dans le type manuel : l’aligner en LOT 1. `publier_sur_vitrine` est nullable dans le type manuel alors que le DTO response le rend seulement optionnel ; retirer `null` de la projection de réponse après vérification des réponses API.

### Section 1.3 — Champs legacy de `FoncierLot` sans colonne DB

Retirer de `FoncierLot` manuel les propriétés de coordonnées `latitude`, `longitude` et les huit composantes `limite_{nord,sud,est,ouest}_{lat,lng}` : aucune n’est une colonne de `foncier_lots` dans le dump v5. Ne pas inventer de correspondance automatique entre limites textuelles et coordonnées numériques.

Les champs `numero_ilot`, `ilot`, `nom_lotissement`, `village`, `quartier`, `commune`, `departement` et `region` sont des données de hiérarchie/projection, pas des colonnes démontrées de la table Lot. Créer en LOT 1 une projection frontend distincte `FoncierLotWithHierarchy` adossée à `LotResponse.hierarchy` et aux DTO de relations. `quartier` n’est pas démontré dans la relation hiérarchique générée : le laisser en HOLD jusqu’à ce qu’une vue/jointure/route réelle fournisse ce champ. Garder `village_id`/`lotissement_id` comme critères ou IDs de relation seulement si un endpoint les fournit ; ne pas les présenter comme colonnes de Lot.

**Limites d’attestation à préserver :** le modèle `FoncierAttestation`, `AttestationBase` et `AttestationUpdate` portent des limites textuelles. Le dump et la migration 015 ajoutent aussi des limites à `foncier_attestations`. La décision DROP vise exclusivement `foncier_lots`; elle ne s’étend pas aux attestations. Le dépôt contient également des références de formulaire aux limites numériques fantômes du lot : elles devront être retirées ou remappées vers un contrat confirmé en LOT 1, jamais enregistrées silencieusement dans les colonnes texte d’attestation.

## Section 2 — Plan de correction backend (ordre strict)

### 2.1 Migrations Alembic proposées — numéros provisoires

La tête fournie est `041`; les identifiants suivants sont provisoirement `042`–`044`, à confirmer après lecture de la topologie Alembic avant implémentation. Toutes les migrations doivent éviter `CASCADE`, vérifier les dépendances SQL (vues, fonctions, index) et échouer clairement si le schéma cible ne correspond pas.

| Révision provisoire | Up | Down | Non-régression attendue | Test associé |
|---|---|---|---|---|
| 042 — purge champs Village | Supprimer `foncier_villages.statut` et `superficie_totale` uniquement. Préflight de déploiement : compter les valeurs non NULL et vérifier objets dépendants ; sauvegarde préalable obligatoire si la base contient des valeurs. | Recréer `statut VARCHAR NULL` et `superficie_totale DOUBLE PRECISION NULL`. Les valeurs supprimées ne sont pas restaurées par le downgrade. | CRUD Village, hiérarchie, stats et sérialisation restent fonctionnels ; aucune requête ne référence ces deux colonnes. | Upgrade/downgrade/re-upgrade sur DB jetable ; introspection colonnes ; tests repository et endpoints Village. |
| 043 — purge limites de Lot | Supprimer `limites_nord/sud/est/ouest` de `foncier_lots` uniquement, après contrôle agrégé des non-NULL en préproduction et vérification des dépendances. Ne pas toucher `foncier_attestations`. | Recréer les quatre colonnes `TEXT NULL`. Les données supprimées ne sont pas récupérables par le downgrade. | Routes Lot, attestations liées, export PDF d’attestation et historique continuent à fonctionner ; aucune dépendance Lot ne cible ces colonnes. | Upgrade/downgrade/re-upgrade ; tests attestation vérifiant limites conservées ; tests Lot sans limites legacy. |
| 044 — renommage prix catalogue | Renommer `foncier_lots.prix` en `prix_catalogue`, garder `NUMERIC(12,2) NULL`; ne pas toucher `prix_cession`. Pas de copie/double colonne. | Renommer `prix_catalogue` en `prix`; le contenu et la nullabilité sont conservés. | Valeurs catalogue identiques avant/après ; `prix_cession` inchangé ; import/export CSV, recherche et métriques continuent avec le contrat décidé. | Migration sur fixtures avec valeurs et NULL ; assertions de conservation exactes ; tests CRUD, CSV et calculs commerciaux. |

**N+4 Famille A : migration DDL non retenue.** Les huit contraintes sont déjà NOT NULL dans le dump v5. Ajouter `ALTER COLUMN SET NOT NULL` serait redondant et créerait un downgrade qui affaiblit sans raison la contrainte. Faire l’alignement du mapping ORM seulement. Si une base cible diverge, l’écart doit d’abord être diagnostiqué comme dérive DB hors de cette migration planifiée.

**N+5 UUID : ne pas créer une migration en tête de la chaîne à 042.** Voir F1 en section 6 : le correctif retenu cible l’ordre d’exécution de 006 sur les installations vierges.

### 2.2 Modifications SQLAlchemy prévues

- `FoncierVillage`: déclarer `nullable=False` explicitement pour les cinq champs Famille A. Ne pas ajouter `statut` ni `superficie_totale` au modèle.
- `FoncierLot`: déclarer `nullable=False` pour `gps_bornage`, `publier_sur_vitrine` et `row_version`; renommer l’attribut persistant `prix` en `prix_catalogue` en conservant `Numeric(12, 2)` et la nullabilité actuelle.
- Ne pas ajouter les colonnes limites ou les alias `latitude`/`longitude` au modèle Lot. Ne pas supprimer les limites de `FoncierAttestation`.
- Adapter les points d’accès ORM/import/export qui utilisent `lot.prix`; ne modifier aucun autre attribut ORM sans constat et décision séparés.

### 2.3 Schémas Pydantic

- **Village Create/Update :** `primary_color` et `secondary_color` ne doivent pas accepter `null`; les valeurs peuvent être omises à la création en conservant les defaults. `layout_preference`, `config_jsonb`, `actif`, `nom` et `code` doivent aussi rejeter `null` lorsqu’ils sont fournis. Update doit distinguer omission (aucune modification) de null explicite (422). Les champs Village réellement nullable conservent omission + null.
- **Lot Create/Update :** renommer `prix` en `prix_catalogue`; garder `prix_cession` distinct et optionnel/null. `numero_lot`, `superficie`, `statut`, `gps_bornage` et `publier_sur_vitrine` ne doivent pas accepter null lorsqu’ils sont fournis ; les champs Update restent omissibles. Les données propriétaire, coordonnées GPS, dates, arrêté et notes restent omissibles/nullables conformément au stockage.
- **Champs supprimés :** ne pas introduire de Pydantic Lot pour `statut`/`superficie_totale` Village ou limites de `foncier_lots`; les premiers sont déjà absents des schémas courant et les secondes ne sont pas dans `LotBase`.
- **IDs parents :** les POST imbriqués sont `villages/{village_id}/lotissements`, `lotissements/{lotissement_id}/ilots` et `ilots/{ilot_id}/lots`. L’ID de chemin est la source d’autorité. Retirer le parent du DTO body ou le rendre strictement non-null et rejeter une valeur contradictoire ; le routeur ne doit pas laisser le body remplacer le chemin.
- Ajouter des tests séparant, pour chaque Update : champ omis accepté, null explicite rejeté pour les colonnes non nullables, null accepté pour les champs réellement nullable.

### 2.4 Régénération des DTO

- Outil/configuration : Orval (`orval.config.ts`, version 8.23.0), entrée OpenAPI versionnée `backend_openapi.json`, sorties `src/api/generated/client.ts` et `src/types/api.generated.ts`.
- Aucun script npm de codegen dédié n’a été trouvé. La commande à utiliser en LOT 1 après mise à jour contrôlée de la spécification est `npx orval --config ./orval.config.ts`.
- Rafraîchir `backend_openapi.json` depuis l’OpenAPI FastAPI de la version backend corrigée, examiner le diff de la spec, puis exécuter Orval et examiner séparément les deux sorties générées. La génération n’a pas été lancée dans ce lot.
- Ne pas éditer manuellement les DTO générés. Mettre à jour les consommateurs après validation que les schémas response exposent les champs requis (`code_barre`, `statut`) et que Create/Update expriment correctement l’omission et null.

### 2.5 Alignement frontend — LOT 1 uniquement

| Fichier | Changement attendu |
|---|---|
| `src/pages/FoncierVillages.tsx` | Utiliser le DTO Village/projection `VillageWithStats`; accepter les champs géographiques nullable ; supprimer toute dépendance aux deux colonnes Village retirées. |
| `src/components/foncier/FoncierLotForm.tsx` | Distinguer `prix_catalogue` de `prix_cession`; retirer `latitude`, `longitude` et les huit bornes numériques non contractuelles; déplacer les champs hiérarchiques vers `FoncierLotWithHierarchy`. |
| `src/components/foncier/parts/LotFormModal.tsx` | Même séparation lecture/formulaire; utiliser `gps_lat/gps_lng`; envoyer l’ID d’îlot via le chemin; ne pas inclure de parent contradictoire dans le body. |
| `src/components/foncier/parts/LotissementFormModal.tsx` | Garder une projection Village/lotissement explicite; création sous la route Village imbriquée, sans ID parent nullable/redondant dans le body. |
| `src/contexts/FoncierContext.tsx` | Construire les projections via DTO de réponse et relations, sans casts de hiérarchie non prouvés; séparer les payloads write des modèles enrichis read. |
| `src/hooks/useLots.ts` | Consommer un DTO Lot + `FoncierLotWithHierarchy`; adapter filtres/recherche aux noms de projection; ne pas dépendre des champs retirés; préserver distinction prix catalogue/cession. |
| `src/hooks/useAttestations.ts` | Utiliser la relation Lot pour la hiérarchie; garder les limites textuelles d’attestation dans leur DTO propre, sans les confondre avec les limites retirées du Lot. |
| `src/lib/dbClient.service.ts` | Définir DTO d’écriture explicites; transmettre les IDs parents uniquement par route; mapper `prix_catalogue`; ne pas caster une réponse partielle en `FoncierLot` enrichi. |

## Section 3 — Matrice de risque par migration

| Révision / changement | Risque de perte de données | Risque de casser un consommateur | Rollback testé ? | Dépendance / mesure préalable |
|---|---|---|---|---|
| 042 Village DROP | Moyen : les colonnes sont nullable, mais le dump ne contient aucune statistique de valeurs. Les données éventuelles seraient détruites. | Faible d’après l’absence du contrat ORM/DTO/TS ; vérifier SQL brut, vues et intégrations privées. | Non dans ce lot ; downgrade restaure uniquement les colonnes vides. | Sauvegarde restaurable et comptage non-NULL agrégé avant application; aucun `CASCADE`. |
| 043 Lot limites DROP | Moyen : dump schema-only, aucun compte de données. | Moyen : propriétés de formulaire TS existent, mais ce ne sont pas des colonnes/fields du contrat Lot backend; préserver le contrat Attestation. | Non dans ce lot ; downgrade ne restaure pas les valeurs. | Retirer/adapter le frontend en LOT 1 avant déploiement; compter les non-NULL, sauvegarder; ne toucher qu’à `foncier_lots`. |
| 044 prix → prix_catalogue | Faible perte intrinsèque (rename métadonnée, même type/nullabilité), élevé en incompatibilité au cutover. | Élevé : ORM, Pydantic, OpenAPI/DTO, CSV import/export et consommateurs actuels utilisent `prix`. | À tester sur DB jetable avec valeurs et NULL; downgrade inverse le nom, à tester. | Déploiement coordonné/maintenance ou stratégie de compatibilité d’API; refuser un déploiement roulant où ancien backend et nouvelle DB coexistent. |
| ORM Famille A, sans migration DB | Aucun changement de données. | Faible si defaults conservés; tests Create/Update doivent confirmer null rejeté. | Sans objet DDL; retour du mapping possible. | Réconcilier les DDL réels de chaque environnement; test ORM + Pydantic. |
| Correctif UUID dans 006 | Aucun changement de données; installation d’extension au bootstrap. | Faible pour base déjà migrée, mais privilège/packaging extension à confirmer sur nouvel hôte. | Ne pas supprimer l’extension au downgrade : elle peut être partagée et utilisée par des defaults. | Installer `uuid-ossp` avant première création UUID; exécuter les migrations vierges avec rôle DBA approuvé. |

## Section 4 — Séquence de validation backend

1. Réconcilier le rapport v5 PASS et son dump avec les artefacts actuels; confirmer le graphe de migrations avant d’attribuer les identifiants 042–044.
2. Sur une DB jetable respectant les gardes : provisionner la base cible et le rôle requis; installer `uuid-ossp`; créer/mettre à capacité la table Alembic via la procédure approuvée; lancer Alembic jusqu’à head. Ne jamais exécuter ce plan sur une base réelle sans sauvegarde et approbation séparée.
3. Tester migrations 042–044 par upgrade, assertions de colonnes/types/nullabilité, downgrade puis upgrade. Utiliser des fixtures avec valeurs, NULL et hiérarchie; vérifier que le rename conserve chaque montant et que `prix_cession` reste inchangé.
4. Pytest backend ciblés : schémas Foncier, repositories, endpoints CRUD; cas Update omission acceptée/null rejeté pour non-nullables; cas null accepté pour colonnes NULL; import/export CSV avant/après renommage; attestation/historique avec limites conservées.
5. Régénérer ou comparer OpenAPI/DTO sans éditer à la main; vérifier `prix_catalogue`, `prix_cession`, `code_barre`, `statut`, les champs parent et la nullabilité.
6. Typecheck Python : aucun script/configuration mypy ou pyright n’a été trouvé dans l’inventaire consulté; `pytest.ini` existe. Ajouter/exécuter le contrôle Python statique adopté par le projet seulement si l’équipe en choisit un. Le `npm run typecheck` existant est le contrôle TypeScript frontend, à lancer après LOT 1.
7. Contrôler la sauvegarde/restauration, le rôle propriétaire et le parcours nouvel hôte; démarrer LOT 1 frontend uniquement après PASS des migrations, tests backend et contrat OpenAPI.

## Section 5 — HOLD résiduels après LOT 0.5b

- **Pièce de référence v5 :** le dump local v5 confirme les faits structurels, mais le rapport au chemin annoncé est encore v3 BLOCKED. Le head `041` et les détails documentaires complets F1–F6 sont fournis par le mandat, non par le dump. Le propriétaire du dossier doit republier/synchroniser le rapport v5 avant de considérer la dépendance LOT 0.5a formellement close.
- **Données des bases de déploiement :** le dump est schema-only. Les nombres de valeurs non NULL pour Village dead columns, limites et prix ne sont pas prouvés pour staging/production. Avant les DROP, préflight agrégé, sauvegarde testée et décision d’intervention nécessaires.
- **Limites :** les modèles, schemas Pydantic et composants attestations utilisent encore `limites_nord/sud/est/ouest` sur `FoncierAttestation`; les tests d’attestation en dépendent. La suppression est strictement limitée à `foncier_lots`.
- **Renommage `prix` :** décision métier fournie et retenue, mais le champ est encore consommé par import/export CSV et par le contrat API. Le mode de transition pour clients/API existants doit être inclus dans la fenêtre de déploiement; aucun alias silencieux ou champ fusionné n’est présumé.
- **`quartier` et hiérarchie :** source de `quartier` non confirmée par le DTO hiérarchique; ne pas inventer de colonne, jointure ou valeur de remplacement.
- **Propriétés runtime :** views/triggers/fonctions d’environnements autres que le dump v5 non vérifiés; exiger une vérification de dépendances sans `CASCADE` avant chaque migration destructive.
- **Contrat de réponse Lot :** DTO generated omet `code_barre` malgré la colonne et le type manuel requis; DTO generated rend `statut` optionnel malgré NOT NULL en DB. Les schémas response doivent être explicitement corrigés avant la régénération.

## Section 6 — Décision sur F1, F2 et F5

### F1 — Extension `uuid-ossp`

**Choix : réécrire la migration 006 pour exécuter `CREATE EXTENSION IF NOT EXISTS "uuid-ossp"` au tout début de `upgrade()`, avant les tables/defaults qui appellent `uuid_generate_v4()`.** C’est l’endroit de la première dépendance observée et cela rend le parcours vierge autonome sans créer une révision 042 tardive qui ne pourrait pas aider une migration 006 en échec. Ne pas supprimer l’extension en downgrade : elle peut préexister ou être partagée. Prévoir test de création vierge avec extension absente puis déjà présente, sous le rôle DBA autorisé. La migration 006 réécrite ne sera exécutée que sur les installations vierges qui n’ont pas encore atteint cette révision; les bases déjà en head ne la rejoueront pas.

### F2 — Garde de migration 032

**Choix : garder la garde stricte telle quelle.** Elle limite l’opération aux bases `egs_test` et `egs_local`, et impose le rôle attendu pour chaque parcours. Ne pas la rendre configurable par variable d’environnement : cela réduirait la protection contre une migration lancée sur la mauvaise base. Documenter les noms de DB, le rôle et les privilèges requis; tests de garde pour base interdite, rôle manquant et cas autorisés.

### F5 — Procédure nouvel hôte / Phase 3

**Choix : documenter les prérequis dans `docs/PRODUCTION_DEPLOYMENT.md` (Phase 3) et compléter le parcours opérationnel référencé par `docs/industrialisation/DEPLOIEMENT_DOCKER_NOUVEL_HOTE.md`; aucune modification documentaire n’est faite dans ce lot.** Inscrire explicitement les étapes avant Alembic :

1. créer/valider la base de nom autorisé et le rôle/ownership requis (`egs_test_user` pour `egs_test`; parcours DBA `postgres` pour `egs_local`);
2. fournir `uuid-ossp` avant les migrations Foncier qui utilisent `uuid_generate_v4()`;
3. préparer `alembic_version` au type/capacité requis avec la commande explicite documentée, puis vérifier la cible et lancer le runner contrôlé avec backup restaurable et approbation.

La documentation doit séparer le bootstrap initial de l’upgrade courant, rappeler que `032` contrôle la base, et donner une procédure de vérification de `current`/`head`. Ne pas ajouter de secrets ni d’exemple pointant vers une base réelle.

### Findings F3, F4 et F6 à intégrer

- **F3 — Propriété mixte 001–031 / 032+ :** documenter les rôles propriétaires attendus par tranche et ne pas utiliser de `REASSIGN OWNED`/changement global de propriétaire. Vérifier droits/default privileges de chaque migration sur DB jetable.
- **F4 — 041 / T4 :** head fourni `041_add_foncier_sync_queue`; T4 est un test, pas une révision. Ne pas le présenter comme migration ni incrémenter la numérotation à partir d’un test.
- **F6 — huit champs TS fantômes :** les huit `limite_{nord,sud,est,ouest}_{lat,lng}` n’existent pas dans le Lot API/DDL et sortent du type `FoncierLot` en LOT 1. `latitude`/`longitude` sont deux alias supplémentaires absents du DDL; ne les conserver que si un mapping explicite vers `gps_lat/gps_lng` est décidé.

## Critère de sortie

**HOLD.** Le registre, le plan ordonné, les risques et la séquence de validation sont documentés; les décisions fournies sont conservées. Le blocage est la discordance d’artefact : la dépendance citée comme LOT 0.5a-v5 PASS n’est pas le rapport présent dans le dépôt, même si le dump v5 annoncé est disponible et confirme les colonnes décrites. Une fois la preuve v5 synchronisée et les préflights de données cibles définis, le plan peut être approuvé pour préparer LOT 1 et une mission de corrections backend distincte.
