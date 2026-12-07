# GNAMBA EGS — M03-M / LOT 0
## Audit préalable de nullabilité Foncier

**Date :** 2026-12-06  
**Référence :** branche main-next, HEAD b7dee10a96a0a9dc5253b632a94a5b088e948761  
**Verdict : HOLD — tableau source code établi ; plusieurs écarts ORM/migrations/API et absence de preuve de la base cible empêchent une décision définitive sur certains champs.**  
**Périmètre d’exécution :** lecture des sources et migrations locales uniquement. Aucune requête de base, aucun appel API et aucun contenu de secret n’a été consulté. Aucun code n’a été modifié. Ce rapport est le seul fichier créé par cette mission.

## 1. Méthode et légende

La nullabilité n’est pas déduite du formulaire. Les sources examinées sont les modèles SQLAlchemy, les schémas Pydantic, les migrations Alembic et les DTO générés consommés par le frontend.

- **DB NOT NULL / DB NULL** : contrainte explicite observée dans la migration 006 ou dans une migration ultérieure identifiée.
- **Modèle nullable implicite** : Column SQLAlchemy sans nullable=False ni nullable=True ; SQLAlchemy traite alors le champ non-PK comme nullable. Une valeur default ne prouve pas NOT NULL.
- **Req** : présent et non-null dans la requête Create.
- **Opt** : peut être omis, null non permis par le type.
- **Opt+null** : peut être omis et null est accepté.
- **Path** : la clé parent vient du chemin de l’endpoint imbriqué.
- **Resp req / resp opt+null** : contrat du DTO de réponse.
- **—** : champ absent de cette couche, ce qui ne prouve pas qu’une colonne n’existe pas.
- **Aligné / écart / ambigu** : alignement de nullabilité et de présence dans les couches comparées. Un champ absent de l’API n’est pas considéré aligné avec un champ persisté.

Les DTO sous src/types/api.generated sont les DTO Orval importés directement par FoncierVillages.tsx et VillageFormModal.tsx ; src/api/generated/client.ts les importe également. Les appels métier Foncier observés passent surtout par src/api/foncier/index.ts et src/lib/dbClient.service.ts, qui reposent sur les types manuels du barrel src/types/index.ts. Le client généré n’a pas de consommateur runtime identifié par recherche textuelle dans src.

## 2. Tableau principal

### 2.1 Village

Sources : backend/app/models/foncier.py, backend/app/schemas/foncier.py, migration 006_foncier_tables.py ; DTO générés VillageCreate, VillageUpdate, VillageResponse et VillageWithStats.

| Champ | Modèle backend | Nullable backend (source) | Schéma API Create | Schéma API Update | DTO généré | Type TS partagé | Consommateur frontend | Verdict | Justification |
|---|---|---|---|---|---|---|---|---|---|
| id | PK, UUIDAsText | DB NOT NULL, migration 006 | — | — | Resp req string | FoncierVillage: string | FoncierVillages, contexte, sélecteur | aligné | Identifiant auto-généré, réponse requise. |
| nom | String(255) | DB NOT NULL, migration 006 | Req | Opt+null | Create req; Update opt+null; Response req | string | FoncierVillages, VillageRef | ambigu | La nullabilité de stockage est non-null ; Update accepte pourtant null, qui ne peut être écrit sans erreur DB. |
| code | String(10) | DB NOT NULL, migration 006 | Req | Opt+null | Create req; Update opt+null; Response req | string | options et affichage lotissement | ambigu | Même contradiction Update que nom. VillageRef n’expose pas code dans sa projection actuelle. |
| region | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis dans FoncierVillage ; opt+null dans VillageRef/generated type | FoncierVillages, hiérarchie | écart | Le type partagé manuel interdit une absence/nullité autorisée par backend et DTO. |
| departement | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis dans FoncierVillage ; opt+null dans VillageRef/generated type | FoncierVillages, hiérarchie | écart | Le type partagé manuel ne représente pas la nullabilité API. |
| commune | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis dans FoncierVillage ; opt+null dans VillageRef/generated type | FoncierVillages, hiérarchie | écart | Même écart que region et departement. |
| chef_nom | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierVillage ; opt+null dans VillageRef/context private type | LotFormModal, FoncierContext | écart | Le contexte ne transporte ce champ que dans une projection locale ; le type partagé d’entité est incomplet. |
| chef_telephone | String(50) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierVillage et VillageRef | formulaires village/lot indirectement | écart | Contrat API plus riche que le type partagé. |
| chef_email | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierVillage et VillageRef | pas de consommateur identifié | écart | Type partagé incomplet. |
| arrete_prefectoral | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierVillage ; opt+null dans VillageRef/context private type | LotFormModal, FoncierContext | écart | Présent dans la projection locale mais pas le type d’entité partagé. |
| arrete_date | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string ISO | absent de FoncierVillage ; opt+null string dans VillageRef/context | LotFormModal, FoncierContext | écart | Nullable cohérent dans le DTO généré ; type partagé principal incomplet. |
| lieu_signature | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent des types partagés et VillageRef | pas de consommateur identifié | écart | Champ backend/API non couvert par le type manuel. |
| nom_signataire | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent des types partagés et VillageRef | pas de consommateur identifié | écart | Champ backend/API non couvert par le type manuel. |
| logo_media_id | UUIDAsText | DB NULL, migration 006 | — | — | absent | absent | — | ambigu | Colonne et propriété ORM présentes mais non exposées par VillageBase/Response ; aucun DTO n’indique si l’accès est volontairement retiré ou oublié. |
| primary_color | String(7), default | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | Optional[str] avec défaut ; annotation accepte null | Opt+null | Create opt sans null ; Update opt+null | absent de FoncierVillage ; présent optionnel dans type privé/generated VillageWithStats | settings village | ambigu | Le modèle ORM, migration, Pydantic Create et DTO généré ne donnent pas la même règle. Une valeur par défaut ne tranche pas la nullabilité SQL. |
| secondary_color | String(7), default | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | Optional[str] avec défaut ; annotation accepte null | Opt+null | Create opt sans null ; Update opt+null | absent du FoncierVillage manuel ; présent dans type privé/generated | settings village | ambigu | Même conflit que primary_color. |
| layout_preference | String(50), default | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | Req avec défaut, non-null | Opt+null | Create opt non-null ; Update opt+null | absent du FoncierVillage manuel et du contexte privé | configuration village | ambigu | La migration impose NOT NULL, tandis que le modèle ORM ne l’impose pas et Update accepte null. |
| config_jsonb | JSON, default dict | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | Dict avec défaut, non-null | Optional[Dict], null accepté | Create opt sans null ; Update opt+null | absent du FoncierVillage manuel ; type privé permet null | configuration village | ambigu | Même divergence ORM/migration ; Update accepte une valeur interdite par la migration. |
| actif | Boolean, default True | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | bool avec défaut, non-null | Opt+null | Create opt non-null ; Update opt+null | absent de FoncierVillage ; opt bool dans VillageWithStats | FoncierVillages activation/désactivation | ambigu | La migration fixe NOT NULL ; modèle et DTO Update permettent null. |
| created_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | absent de FoncierVillage ; présent dans DTO généré | listes village | écart | Réponse API l’expose, type partagé manuel l’omet. |
| updated_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | absent de FoncierVillage ; présent dans DTO généré | listes village | écart | Même omission du type partagé. |
| created_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent de FoncierVillage | administration/audit | écart | Champ réponse nullable absent du type partagé. |
| updated_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent de FoncierVillage | administration/audit | écart | Même omission du type partagé. |
| statut | absent du modèle actuel | migration 006 crée la colonne nullable | — | — | absent | absent | — | ambigu | Colonne historique créée par migration mais non représentée par modèle, Pydantic, DTO ou frontend ; aucune migration de suppression trouvée lors de la recherche. |
| superficie_totale | absent du modèle actuel | migration 006 crée la colonne nullable | — | — | absent | absent | — | ambigu | Même divergence migration-only que statut. |

### 2.2 Lotissement

Sources : modèle FoncierLotissement, schémas Lotissement*, migration 006. Les endpoints de création sont imbriqués sous un village.

| Champ | Modèle backend | Nullable backend (source) | Schéma API Create | Schéma API Update | DTO généré | Type TS partagé | Consommateur frontend | Verdict | Justification |
|---|---|---|---|---|---|---|---|---|---|
| id | PK | DB NOT NULL, migration 006 | — | — | Resp req string | string | contexte, formulaires | aligné | Identifiant de réponse. |
| village_id | FK | DB NOT NULL, migration 006 | Opt+null dans body ; chemin village_id utilisé par POST imbriqué | — | Create opt+null | string requis | contexte, LotissementFormModal | ambigu | Le parent est fourni par le chemin. Le DTO de corps autorise en parallèle null ou un autre ID ; le service reçoit l’ID de chemin comme parent. Contrat de corps redondant. |
| nom | String(255) | DB NOT NULL, migration 006 | Req | Opt+null | Create req; Update opt+null; Response req | string | formulaires lotissement | ambigu | Update null est accepté alors que la colonne est non-null. |
| code | String(20) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis dans FoncierLotissement | LotissementFormModal | écart | Type partagé interdit null/omission supportés par l’API et l’ORM. |
| description | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierLotissement | édition lotissement | écart | Champ API non présent dans le type partagé. |
| superficie_totale | Numeric(12,2) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierLotissement | formulaire/configuration | écart | Champ API non présent dans le type partagé. |
| nombre_lots_prevus | Integer | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierLotissement | formulaire lotissement | écart | Champ API non présent dans le type partagé. |
| arrete_lotissement | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent de FoncierLotissement | formulaire/configuration | écart | Champ API non présent dans le type partagé. |
| arrete_date | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string ISO | absent de FoncierLotissement | formulaire/configuration | écart | Champ API non présent dans le type partagé. |
| created_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | string requis | contexte/listes | aligné | Nullabilité cohérente. |
| updated_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | string requis | contexte/listes | aligné | Nullabilité cohérente. |
| created_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent | administration | écart | Champ de réponse nullable absent du type partagé. |
| updated_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent | administration | écart | Même omission. |
| village (relation) | relation ORM, pas colonne directe | non applicable | — | — | absent du DTO standard | opt string dans FoncierLotissement | affichage | ambigu | Relation calculée/hydratée distincte de la colonne village_id ; ce champ TS ne définit pas une colonne persistée. |

### 2.3 Îlot

Sources : modèle FoncierIlot, schémas Ilot*, migration 006. Le parent est fourni par le chemin des endpoints imbriqués.

| Champ | Modèle backend | Nullable backend (source) | Schéma API Create | Schéma API Update | DTO généré | Type TS partagé | Consommateur frontend | Verdict | Justification |
|---|---|---|---|---|---|---|---|---|---|
| id | PK | DB NOT NULL, migration 006 | — | — | Resp req string | string | contexte/formulaires | aligné | Identifiant de réponse. |
| lotissement_id | FK | DB NOT NULL, migration 006 | Opt+null dans body ; chemin lotissement_id utilisé par POST imbriqué | — | Create opt+null | string requis | contexte, IlotFormModal | ambigu | Parent fourni par le chemin ; l’ID de body nullable est redondant et potentiellement contradictoire. |
| numero | String(50) | DB NOT NULL, migration 006 | Req | Opt+null | Create req; Update opt+null; Response req | absent ; le type partagé expose nom et code | listes/formulaires îlot | écart | Le champ métier backend est numero, alors que FoncierIlot n’expose pas ce nom. Update null est également incompatible avec NOT NULL. |
| description | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent | formulaire îlot | écart | Champ API non présent dans le type partagé. |
| superficie_totale | Numeric(10,2) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent | formulaire/configuration | écart | Champ API non présent dans le type partagé. |
| created_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | string requis | contexte/listes | aligné | Nullabilité cohérente. |
| updated_at | DateTime | DB NOT NULL, migration 006 | — | — | Resp req string | string requis | contexte/listes | aligné | Nullabilité cohérente. |
| created_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent | administration | écart | Champ réponse absent du type partagé. |
| updated_by | UUIDAsText | DB NULL, migration 006 | — | — | Resp opt+null string | absent | administration | écart | Même omission. |
| nom | aucun champ modèle/schema | aucune preuve backend | — | — | — | string requis | FoncierContext mappe numero vers nom | écart | Projection d’interface renommée ; ne doit pas être confondue avec une colonne API. |
| code | aucun champ modèle/schema Ilot | aucune preuve backend | — | — | — | string requis dans FoncierIlot | pas de consommateur API confirmé | écart | Le type partagé déclare un code d’îlot absent du modèle et du contrat Ilot. |

### 2.4 Lot

Sources : modèle FoncierLot, schémas Lot*, migration 006 et migrations 015/026. La création se fait sous /ilots/{ilot_id}/lots ; l’ID de l’îlot provient du chemin.

| Champ | Modèle backend | Nullable backend (source) | Schéma API Create | Schéma API Update | DTO généré | Type TS partagé | Consommateur frontend | Verdict | Justification |
|---|---|---|---|---|---|---|---|---|---|
| id | PK | DB NOT NULL, migration 006 | — | — | Response req string | string requis | tous consommateurs de lots | aligné | Auto-généré. |
| ilot_id | FK | DB NOT NULL, migration 006 | Opt+null dans body ; chemin ilot_id utilisé par POST imbriqué | — | Create opt+null ; Response req | opt+null dans FoncierLot | LotFormModal, useLots | ambigu | Parent obligatoire en base et dans la réponse, mais nullable/optionnel dans les contrats Create et TS. Le chemin est la source effective côté route. |
| numero_lot | String(50) | DB NOT NULL, migration 006 | Req | Opt+null | Create req ; Update opt+null | string requis | formulaires, tableaux | ambigu | Les requêtes Update autorisent explicitement null pour une colonne non-null. |
| reference | String(100), unique | DB NOT NULL, migration 006 | —, générée par LotService.create | — | Response req | string requis | listes, attestations | aligné | Non saisie dans Create ; le service génère la référence et l’affecte avant persistance. |
| code_barre | String(64), unique | DB NOT NULL, migration 026 impose NOT NULL après backfill | —, généré par LotService.create à partir de reference si non fourni | — | absent de LotResponse généré | string requis | lots/étiquettes | écart | Modèle et base exigent le champ ; DTO de réponse l’omet alors que le type manuel le rend obligatoire. |
| superficie | Numeric(10,2) | DB NOT NULL, migration 006 | Req | Opt+null | Create req ; Update opt+null | number requis | FoncierLotForm, LotFormModal | ambigu | Update nullable côté API ne peut être stocké si null arrive sur la colonne non-null. |
| prix | Numeric(12,2) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | absent ; type manuel a prix_cession | FoncierLotForm et repository | écart | Deux concepts distincts côté backend (prix et prix_cession) ; ne pas fusionner sans décision métier. |
| statut | String(20), non-null, défaut actif | DB NOT NULL, migration 006 | Opt, non-null | Opt+null | Create opt non-null ; Update opt+null ; réponse opt non-null | union sans archive, non-null | listes/édition | écart | Update null est incompatible avec DB ; le domaine SQL/API autorise aussi archive, absent de l’union TS. |
| proprietaire_client_id | FK vers parties | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | opt+null | formulaires de lot | aligné | Nullabilité cohérente. |
| proprietaire_nom | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | attestations/formulaire | écart | Le type manuel exige une donnée que stockage et API autorisent à omettre/nul. |
| proprietaire_prenom | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | attestations/formulaire | écart | Même divergence. |
| proprietaire_naissance_date | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string | string requis | attestations/formulaire | écart | Même divergence, avec représentation date ISO côté API. |
| proprietaire_naissance_lieu | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | attestations/formulaire | écart | Même divergence. |
| proprietaire_cni_numero | String(50) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | attestations/formulaire | écart | Même divergence. |
| proprietaire_cni_date | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string | string requis | attestations/formulaire | écart | Même divergence. |
| proprietaire_cni_lieu | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | attestations/formulaire | écart | Même divergence. |
| proprietaire_profession | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | formulaire/attestation | écart | Même divergence. |
| proprietaire_telephone | String(50) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | formulaire/attestation | écart | Même divergence. |
| proprietaire_email | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | formulaire/attestation | écart | Même divergence. |
| gps_lat | Numeric(9,6) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | opt+null number | formulaire/carte | aligné | Nullabilité cohérente. |
| gps_lng | Numeric(9,6) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | opt+null number | formulaire/carte | aligné | Nullabilité cohérente. |
| gps_precision | Numeric(5,2) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | opt+null number | formulaire/carte | aligné | Nullabilité cohérente. |
| gps_bornage | JSON, default dict | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | Opt, non-null, défaut dict | Opt+null dans Pydantic ; généré opt sans null | opt ; generated update ne matérialise pas null | absent du FoncierLot manuel | formulaires/cartographie | ambigu | Migration interdit null, modèle ne l’impose pas ; Update Pydantic accepte null. DTO généré n’est pas entièrement conforme à cette annotation. |
| chef_village | String(255) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | lot/formulaire | écart | Le type partagé exige une valeur absente/non requise côté API. |
| arrete_prefectoral | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | lot/formulaire | écart | Même divergence. |
| arrete_date | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string | string requis | lot/formulaire | écart | Même divergence. |
| publier_sur_vitrine | Boolean, défaut False | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | bool avec défaut, non-null | Opt+null | Create opt non-null ; Update opt+null ; Response opt non-null | opt+null | gestion publication | ambigu | Le modèle ORM n’indique pas nullable=False ; migration le fait ; Pydantic Update accepte null. |
| date_cession | Date | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null string | string requis | lot/transaction | écart | Le type manuel impose une date que DB/API autorisent à omettre/nul. |
| prix_cession | Numeric(12,2) | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | number requis | lot/transaction | écart | Type manuel plus strict que le stockage/API. |
| notes | Text | DB NULL, migration 006 | Opt+null | Opt+null | Opt+null | string requis | lot/formulaire | écart | Type manuel plus strict que le stockage/API. |
| row_version | Integer, default 1 | conflit : modèle nullable implicite ; migration 006 DB NOT NULL | — | — | Response req number | opt+null number | sync / concurrence | ambigu | Migration et DTO réponse non-null ; type partagé autorise absence et null ; déclaration ORM n’explicite pas NOT NULL. |
| created_at | DateTime | DB NOT NULL, migration 006 | — | — | Response req string | string requis | lots | aligné | Cohérent. |
| updated_at | DateTime | DB NOT NULL, migration 006 | — | — | Response req string | string requis | lots | aligné | Cohérent. |
| deleted_at | DateTime | DB NULL, migration 006 | — | — | Response opt+null string | opt+null | archivage | aligné | Cohérent. |
| deleted_by | UUIDAsText | DB NULL, migration 006 | — | — | Response opt+null string | opt+null | archivage/audit | aligné | Cohérent. |
| deleted_reason | Text | DB NULL, migration 006 | — | — | Response opt+null | opt+null | archivage | aligné | Cohérent. |
| client_updated_at | DateTime | DB NULL, migration 006 | — | — | Response opt+null | opt+null | synchronisation | aligné | Cohérent. |
| last_modified_device_id | String(100) | DB NULL, migration 006 | — | — | Response opt+null | opt+null | synchronisation | aligné | Cohérent. |
| retention_until | DateTime | DB NULL, migration 006 | — | — | Response opt+null | opt+null | rétention | aligné | Cohérent. |
| created_by | UUIDAsText | DB NULL, migration 006 | — | — | Response opt+null | absent du type manuel | audit | écart | Le DTO réponse contient un champ nullable absent du type partagé. |
| updated_by | UUIDAsText | DB NULL, migration 006 | — | — | Response opt+null | absent du type manuel | audit | écart | Même omission. |
| numero_ilot | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Peut être une valeur dérivée de la relation Ilot ; ne pas la traiter comme colonne de lot. |
| nom_lotissement | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Devrait venir de hierarchy/lotissement si cette relation est fournie. |
| village | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Valeur de hiérarchie, non propriété du modèle de lot observé. |
| quartier | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | FoncierLotForm et formulaire | ambigu | Erreur TS liée à ce champ ; aucune preuve de persistance dans foncier_lots. Le champ homonyme de vitrine_lots n’est pas une preuve pour Lot. |
| commune | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Champ de Village ou de vue enrichie, pas du DTO Lot observé. |
| departement | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Même observation. |
| region | aucun champ FoncierLot / schema Lot | aucune preuve de colonne dans migrations consultées | — | — | — | string requis | formulaire/table lot | ambigu | Même observation. |
| village_id | aucun champ FoncierLot | aucune preuve de colonne dans le modèle Lot ; l’ID appartient à Village | — | — | absent du Lot DTO | opt+null | filtres/forme | ambigu | Peut être un champ de filtre/hiérarchie ; aucun support dans LotCreate/Update/Response. |
| lotissement_id | aucun champ FoncierLot | aucune preuve de colonne dans le modèle Lot | — | — | absent du Lot DTO | opt+null | filtres/forme | ambigu | Même observation ; l’îlot porte le lotissement_id. |
| ilot | aucun champ FoncierLot | aucune preuve de colonne, le modèle Ilot utilise numero | — | — | absent du Lot DTO | opt+null | formulaire/table | ambigu | Alias d’affichage éventuel, pas un champ de persistance prouvé. |
| latitude / longitude | modèle utilise gps_lat/gps_lng | colonnes historiques correspondant aux noms gps_lat/gps_lng DB NULL | — | — | DTO utilise gps_lat/gps_lng | opt+null | formulaires/carte | écart | Noms TS legacy différents des champs API canoniques. |
| limite_nord_lat/lng, limite_sud_lat/lng, limite_est_lat/lng, limite_ouest_lat/lng | modèle Lot ne déclare pas ces propriétés ; migration 015 ajoute des champs limites_* en texte | migration 015 : colonnes texte nullable aux noms limites_nord/sud/est/ouest ; aucune preuve pour les colonnes *_lat/lng | — | — | absent du Lot DTO | opt+null number | formulaire/cartographie | ambigu | Noms et types TS ne correspondent pas aux colonnes texte migrées. Une migration/contrat API source est nécessaire avant toute décision de nullabilité. |
| total_count | pas une colonne du modèle Lot | non applicable | — | — | absent du LotResponse | opt number | pagination | ambigu | Métadonnée de liste éventuelle, pas propriété d’entité. |

## 3. Champs en écart ou ambigus et cible proposée

1. **Village region/departement/commune** : preuve modèle et migration = nullable ; DTO généré le confirme ; FoncierVillage manuel les rend obligatoires. Cible proposée : type TS nullable/optionnel aligné sur le DTO généré, après vérification qu’aucun consommateur ne suppose une chaîne toujours présente. Frontend doit bouger ; backend ne doit pas être durci sans besoin métier.
2. **Village nom/code en Update** : stockage NOT NULL, mais Pydantic et DTO Update acceptent explicitement null. Cible proposée : DTO Update non-null lorsqu’une valeur est fournie (optionnel, mais non nullable) et régénérer les types. Backend/API en premier, puis DTO frontend.
3. **Village primary_color, secondary_color, layout_preference, config_jsonb, actif** : conflit entre nullabilité implicite du modèle et contraintes NOT NULL en migration ; certaines annotations Update acceptent null. Cible : confirmer le DDL cible ; ensuite rendre l’ORM explicite et rejeter null côté Update si la migration est la vérité. Backend/API en premier, DTO généré ensuite.
4. **Village logo_media_id, created/updated timestamps et auteurs** : champs du modèle/réponse manquants du FoncierVillage partagé ; logo_media_id absent du schéma API. Cible : décider si chaque champ appartient au contrat API consommé ; aligner d’abord schéma/response, puis génération et type partagé.
5. **Village statut et superficie_totale** : présents dans la migration initiale mais absents du modèle actuel et de l’API. Cible : établir par DDL cible si ce sont des colonnes historiques conservées ; ne pas les réintroduire dans TS avant cette preuve.
6. **Lotissement code et champs de description/configuration** : backend/API autorisent null et plusieurs champs, type partagé exige code et omet le reste. Cible : aligner FoncierLotissement sur le DTO de réponse, sans convertir null en chaîne vide.
7. **IDs parents de création hiérarchique** : lotissement_id, village_id et ilot_id sont NOT NULL en base et viennent du chemin HTTP, alors que certains DTO Create acceptent null dans le body. Cible : rendre le chemin source unique ; supprimer le parent du DTO de corps ou le rendre absent/non nullable conformément au contrat retenu. Backend/API en premier, puis DTO généré.
8. **Ilot.numero et type partagé Ilot** : le modèle/API expose numero ; le type partagé expose nom/code. Cible : vérifier les consommateurs puis aligner le type/projection sur le nom de champ API existant. Le backend ne doit pas être changé pour satisfaire l’alias UI.
9. **Lot.numero_lot, superficie, statut en Update** : non-null en DB mais Pydantic/DTO Update acceptent null. Cible : Update doit distinguer omission et null, refuser null pour ces colonnes. Backend/API d’abord, codegen ensuite.
10. **Lot prix / prix_cession** : le backend expose deux montants, tous deux nullable ; le type manuel n’expose que prix_cession et l’exige. Cible : garder deux champs distincts et utiliser le DTO API pour les appels. Arbitrage métier nécessaire sur l’usage de chacun, pas sur sa nullabilité DB constatée.
11. **Propriétaire, chef, arrêté, date de cession, prix de cession et notes du Lot** : backend/migrations/API permettent null ; le type manuel les exige. Cible : type TS reflétant le DTO de réponse, puis validation d’affichage/édition aux consommateurs. Frontend en premier ; aucun changement backend justifié par les seules erreurs TS.
12. **Lot gps_bornage / publier_sur_vitrine / row_version** : migrations les rendent NOT NULL, modèle SQLAlchemy n’explicite pas toujours nullable=False, Update accepte parfois null et le type manuel expose des formes différentes. Cible : confirmer DDL actuel ; rendre ORM/Pydantic/généré cohérents avec celui-ci. Backend en premier.
13. **Lot code_barre et champs created_by/updated_by** : modèle/base contiennent ces valeurs ; LotResponse DTO généré les omet (code_barre) ou type manuel les omet (auteurs). Cible : décider leur exposition API ; corriger response schema puis codegen/type partagé.
14. **Champs legacy de FoncierLot** : village/quartier/commune/region/noms hiérarchiques/latitude/limites n’ont pas de contrat Lot courant démontré. Cible : utiliser une projection de hiérarchie explicite ou un DTO de lecture dédié si le produit a besoin de ces valeurs ; DTO d’écriture Lot séparé, limité aux champs réellement acceptés. Ne pas élargir le modèle de persistance au seul motif que le formulaire les contient.
15. **VillageRef / VillageWithStats** : VillageRef est une projection de formulaire et omet code alors que LotissementFormModal le lit ; le type VillageWithStats privé diffère du DTO généré public. Cible : dériver les projections explicitement du DTO généré ou les déclarer comme projections minimales avec mapping complet. Frontend uniquement après validation du champ code.
16. **Lotissement/Ilot auteurs** : les colonnes existent et sont nullables, mais les types partagés les omettent. Cible : aligner les types seulement si ces données sont consommées ; autrement conserver les projections minimales documentées.

### Projections TypeScript observées

- FoncierVillage (barrel src/types/index.ts) ne contient que id, nom, code, region, departement et commune. Ses trois champs géographiques sont non-null TS alors que modèle, migration, Pydantic et DTO sont nullables.
- VillageRef (type privé de FoncierContext) est une projection de sélection : id et nom, puis des informations de chef/arrêté/localisation optionnelles et nullables. Le mapping ne copie pas code, bien que LotissementFormModal tente de l’afficher.
- VillageWithStats existe à la fois comme DTO généré importé par FoncierVillages et VillageFormModal, et comme interface privée plus étroite dans FoncierContext. La version générée inclut actif, created_at, updated_at, auteurs et stats ; la version privée ne les inclut pas, ajoute logo_url et omet plusieurs champs de contact/signature. Le type privé ne doit pas être confondu avec la réponse complète.
- FoncierLot manuel mélange colonnes persistées, noms legacy et données de hiérarchie. FoncierLotForm inclut notamment des champs optionnels-nullables qui ne sont pas dans LotCreate, dont quartier ; l’API Lot actuelle accepte le parent ilot_id via le chemin et renvoie une hiérarchie séparée. Il faut un DTO de formulaire et des DTO API distincts plutôt qu’élargir le modèle de persistance.
- FoncierLotissement et FoncierIlot manuels sont incomplets : le premier rend code non-null alors que le backend le rend nullable ; le second expose nom/code au lieu du champ backend numero.

## 4. Contrats backend non conclusifs et preuves requises

- **DDL de la base cible** : aucune connexion ou requête n’a été effectuée. Le dépôt contient des migrations, mais elles ne prouvent pas l’état d’une base réellement déployée ni l’absence de dérive. Preuve requise : export schema-only ou résultats contrôlés de information_schema/pg_catalog pour foncier_villages, foncier_lotissements, foncier_ilots et foncier_lots, fourni par l’administrateur DB.
- **Contraintes runtime après la chaîne Alembic** : migration 006 est initiale ; 026 ajoute code_barre conditionnellement, 038 est une réparation ciblée et 041 concerne la sync. Plusieurs migrations utilisent IF NOT EXISTS. Preuve requise : révision Alembic appliquée et DDL effectif de l’environnement concerné.
- **Conflit ORM/migration des colonnes à défaut** : modèle SQLAlchemy laisse certaines colonnes nullable par défaut du mapping, alors que migration 006 les déclare NOT NULL : villages primary_color, secondary_color, layout_preference, config_jsonb, actif ; lot gps_bornage, publier_sur_vitrine et row_version. Preuve requise : DDL runtime et, ensuite, décision explicite de source de vérité.
- **Colonnes Village statut/superficie_totale** : migration 006 les crée nullable ; aucun modèle/schema courant correspondant ni migration de suppression n’a été identifié. Preuve requise : DDL runtime et décision de maintien/suppression par le propriétaire du modèle.
- **Champs géographiques legacy du Lot** : migration 015 ajoute limites_nord/sud/est/ouest sous forme texte, tandis que le TS déclare des composantes *_lat/*_lng numériques ; modèle et DTO courant utilisent gps_lat/gps_lng et gps_bornage. Preuve requise : contrat API historique/documentation de migration ou DDL des versions effectivement déployées.
- **FoncierLot.quartier/village/commune/region** : ils ne sont pas dans le modèle FoncierLot ni les schémas/DTO Lot inspectés. La migration 027 citant quartier et village vise vitrine_lots, pas foncier_lots. Preuve requise : preuve d’un autre endpoint ou d’une vue SQL effectivement consommée si ces champs sont censés être persistés sur un Lot.
- **Relation parent dans les DTO Create** : les IDs parent sont nullable dans les DTO, mais les routes sont imbriquées et utilisent les IDs du chemin. Preuve requise : documentation de contrat API acceptée ; sinon la route source suffit pour conclure que le body n’est pas l’autorité.
- **Source des DTO générés** : les fichiers affichent Orval/OpenAPI 0.2.0 ; aucune génération ni appel serveur n’a été exécuté. Les différences observées avec Pydantic doivent être vérifiées contre la spécification OpenAPI qui a servi au codegen. Preuve requise : document OpenAPI versionné ou snapshot généré de la version correspondante.

## 5. Ordre de correction recommandé

1. **HOLD avant LOT 1** : obtenir le DDL schema-only de la base cible ou confirmer formellement que les migrations Alembic sont l’unique source de vérité.
2. **Backend d’abord** : résoudre explicitement les divergences modèle/migration pour les champs NOT NULL avec défaut ; préciser les règles de null dans les schémas Update et les IDs parents des endpoints imbriqués.
3. **API/codegen ensuite** : régénérer les DTO à partir de la spécification OpenAPI issue des schémas corrigés ; ne pas modifier à la main les types générés.
4. **Frontend ensuite** : aligner FoncierVillage/FoncierLot/FoncierLotissement/FoncierIlot sur les DTO canoniques ; conserver des projections distinctes pour les formulaires et la hiérarchie ; séparer DTO de lecture et DTO d’écriture.
5. **Validation LOT 1** : tests de contrat sur null/omission pour chaque DTO Create/Update, tests de sérialisation des réponses et typecheck complet. Vérifier aussi les migrations sur une base de test après validation de ce rapport.

## 6. Critères de sortie

- **PASS** : tableau source complet pour les champs métier et techniques exposés ; modèles, migrations, Pydantic et DTO mis en correspondance.
- **HOLD** : état de la base cible et divergences ORM/migration non confirmés ; le LOT 1 ne doit pas élargir les types TS de nullabilité avant cette confirmation.
- **BLOCKED** : aucun blocage d’accès rencontré pour l’audit du dépôt. La conclusion de nullabilité runtime reste en HOLD car l’inspection DB était interdite et aucune preuve externe n’a été fournie.

