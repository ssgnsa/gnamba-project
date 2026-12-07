# GNAMBA EGS — M03-M / LOT 1.E — Alignement TS Foncier + F6

**Verdict : PASS**  
**Date :** 2026-12-07  
**Référence :** `main-next` / `b7dee10a`  
**Dépendance :** LOT 1.D.5 PASS

## 1. Rappel v1 et périmètre v2

La v1 a été **BLOCKED** parce qu’elle demandait un `FoncierLot` pur sans autoriser tous ses consommateurs Foncier enrichis. La v2 a ajouté les composants racine `FoncierContainer`, `FoncierLotList`, `FoncierVillageManager`, les hooks `useFoncierData`, `useFoncierLogic`, `useFoncierLotOperations`, `useFoncierSync` et `src/lib/dbClient.service.test.ts`. Le type pur et ses projections ont ainsi pu être alignés sans toucher aux fichiers interdits.

## 2. État Git avant / après

L’arbre de travail était déjà modifié avant le LOT 1.E.v2, notamment dans le backend, `src/api/client.ts`, `src/api/foncier/index.ts`, plusieurs composants Foncier, `useFoncierState.ts`, `Foncier.tsx`, les DTO Orval et `src/api/generated/client.ts`. Les modifications préexistantes ont été préservées. Les sorties Orval et les autres fichiers générés n’ont pas été modifiés par ce lot.

Les changements LOT 1.E.v2 sont limités au périmètre Foncier autorisé et au présent rapport. Le rapport v1 BLOCKED a été remplacé par cette version v2. Aucun fichier interdit n’a été édité.

| Vérification | Avant | Après |
|---|---:|---:|
| Erreurs TypeScript globales | 55 / 25 fichiers | 22 / 13 fichiers |
| Lignes d’erreur dans le filtre Foncier v2 | 33 | 0 |
| Chemins déjà indexés | 15 | 15, identiques |

Aucun `git add`, commit, push, fetch, checkout ou stash. L’index n’a pas été modifié.

## 3. Catalogue des corrections

| # | Correction attendue | Statut | Résultat |
|---:|---|---|---|
| 1 | F6 : supprimer les 10 champs fantômes de `FoncierLot` | **Fait / HOLD limites** | Les 10 propriétés ont été retirées. Les coordonnées générales passent par `gps_lat/gps_lng`. Les 8 limites restent un HOLD produit, détaillé en §6. |
| 2 | Géographie village nullable | **Fait** | `FoncierVillage` suit `VillageResponse`; `region`, `departement`, `commune` sont optionnels et nullable. |
| 3 | Nullabilité propriétaire / transaction | **Fait** | `FoncierLot` est basé sur `LotResponse`, dont les propriétés nullable sont conservées (`proprietaire_*`, dates, prix, notes, etc.). |
| 4 | Séparer lot et projection hiérarchique | **Fait** | Ajout de `FoncierLotWithHierarchy`; les hooks, listes et consommateurs qui utilisent la hiérarchie sont typés avec cette projection. |
| 5 | `FoncierIlot.numero` | **Fait** | `FoncierIlot` suit `IlotResponse`; le contexte projette `numero` et `IlotFormModal` l’utilise. |
| 6 | Lotissement nullable et champs DTO | **Fait** | `FoncierLotissement` suit `LotissementResponse`, incluant `code?: string | null`, description, superficie, nombre de lots et arrêté. |
| 7 | `prix` vers `prix_catalogue` | **Fait** | Les types d’écriture utilisent `LotCreate` / `LotUpdate`; le payload API envoie `prix_catalogue`. Aucun consommateur Foncier ne lit une propriété `.prix` de lot. |
| 8 | Export du type `VillageSelectorProps` | **Fait** | Le type est exporté depuis le composant `.tsx` et le ré-export `.ts` compile. |
| 9 | `VillageRef.code` | **Fait** | Le contexte mappe explicitement `code` depuis le DTO village. |
| 10 | Dernière attestation | **Fait** | Le hook appelle `getLatestAttestationForLot` avec sa signature réelle. |
| 11 | `exclude_lot_id` | **Fait** | Le hook utilise `string | undefined`, aligné sur le repository. |
| 12 | `VillageWithStats` | **Fait** | Le service et le contexte importent le type généré depuis `api.generated.ts`. |
| 13 | Erreurs repository dans `FoncierVillages` | **Fait** | `RepoResult.error` est affiché comme chaîne. |
| 14 | Update village `actif` | **Fait** | `updateVillage` accepte le DTO généré `VillageUpdate`, qui expose `actif`. |
| 15 | Mocks Vitest | **Fait** | Le test repository utilise `vi.mocked(apiClient.method)` et un `LotResponse` typé à la place du cast `as any`. |

## 4. F6 : coordonnées et limites

Les dix champs retirés de `FoncierLot` sont :

- `latitude`, `longitude`;
- `limite_nord_lat`, `limite_nord_lng`;
- `limite_sud_lat`, `limite_sud_lng`;
- `limite_est_lat`, `limite_est_lng`;
- `limite_ouest_lat`, `limite_ouest_lng`.

Les deux valeurs générales restent des noms d’entrée locaux aux formulaires. `FoncierContainer` et `useFoncierState.openEdit` initialisent ces champs depuis `gps_lat/gps_lng`; `FoncierLotForm` et `LotFormModal` les convertissent en nombres et envoient `gps_lat/gps_lng` au repository. Aucune propriété latitude/longitude fantôme n’est lue depuis le DTO.

Les huit limites ne sont plus lues sur les lots, ne sont pas envoyées dans le payload et ne sont pas mappées vers les colonnes texte supprimées. Les noms de champs restent dans le schéma de validation local non modifié et dans l’état dormant des formulaires; aucune entrée UI active ne les expose.

## 5. Type hiérarchique et contrats

`FoncierLot` est `Omit<LotResponse, "hierarchy" | "proprietaire_client" | "attestations">`. Le type conserve les champs propres au DTO, notamment `code_barre`, `statut`, `row_version`, `prix_catalogue` et les nullabilités Response.

`FoncierLotWithHierarchy` ajoute les projections optionnelles `numero_ilot`, `nom_lotissement`, `village`, `quartier`, `commune`, `departement`, `region`, `village_id`, `lotissement_id`, `ilot` et `total_count` (métadonnée de liste). Il est utilisé dans la recherche API/repository, `useLots`, `useFoncierData`, `useFoncierLogic`, `useFoncierLotOperations`, `useFoncierSync`, `useFoncierState`, `FoncierContainer`, `FoncierLotList`, `LotTable`, les modales d’attestation et les consommateurs de lots en cache.

`FoncierLotWrite` distingue l’écriture DTO des projections de lecture : champs d’écriture issus de `LotCreate`, plus les noms hiérarchiques nécessaires à la résolution existante de l’îlot. `dbClient.service.ts` construit explicitement les payloads Create et Update depuis les champs générés; les champs de hiérarchie et les coordonnées limites ne sont pas envoyés comme attributs Lot.

## 6. HOLD produit — huit limites

**Question à trancher avant un mini-lot post-1.F : faut-il exposer dans l’interface les limites nord, sud, est et ouest d’un lot ?** Si oui, définir leur format métier et un contrat backend/API supporté avant toute implémentation. La migration 043 a supprimé les colonnes texte résiduelles; aucun mapping ni format n’a été inventé ici.

## 7. Diff ciblé des changements majeurs

- `src/types/index.ts` : types Lot/Village/Lotissement/Îlot alignés sur DTO générés; retrait des dix propriétés F6; ajout de `FoncierLotWithHierarchy` et `FoncierLotWrite`.
- `src/api/client.ts`, `src/api/foncier/index.ts`, `src/lib/dbClient.service.ts` : méthodes Foncier typées avec Create/Update/Response; adaptation du payload `prix_catalogue`; import généré de `VillageWithStats`; construction explicite des payloads.
- `src/contexts/FoncierContext.tsx` : `VillageRef.code`, mapping sans `any` pour les DTO village, lotissement et îlot; îlot projeté avec `numero`.
- Hooks Foncier : types enrichis pour les consommateurs de hiérarchie, méthode d’attestation réelle et exclusion doublon `string | undefined`.
- Composants et pages : coordonnées formulaire reliées à `gps_lat/gps_lng`; usage `numero` d’îlot; `VillageSelectorProps` exporté; erreurs de repository affichées comme chaînes; suppression de variable Foncier morte.
- `src/data/foncier.repository.test.ts` : mocks Vitest typés avec `vi.mocked` et payloads sans cast permissif.

## 8. Typecheck final

| Mesure | Baseline v2 | Après v2 |
|---|---:|---:|
| TypeScript global | 55 erreurs / 25 fichiers | 22 erreurs / 13 fichiers |
| Erreurs du filtre Foncier | 33 | **0** |
| Erreurs supprimées | — | 33 Foncier |

Les 22 erreurs restantes sont toutes dans le baseline (`residual_are_baseline=true`) et concernent exclusivement des chemins hors lot. La commande globale reste non verte tant que ces erreurs séparées ne sont pas corrigées.

### Erreurs hors Foncier restantes

| Fichier:ligne | Code | Résumé |
|---|---|---|
| `src/App.tsx:132` | TS2353 | Entrée `villages` absente de `Record<Page, PageComponent>` (LOT 3). |
| `src/components/filebrowser/FileBrowserIntegration.tsx:28` | TS6133 | Variable `error` inutilisée. |
| `src/components/public/PublicSocialWall.tsx:125` | TS6133 | `buildFacebookPagePluginUrl` inutilisée. |
| `src/components/ui/ConfirmDialog.tsx:7` | TS6133 | `useState` inutilisé. |
| `src/components/ui/PageHeader.tsx:37` | TS2345 | `boolean | undefined` passé comme `boolean`. |
| `src/components/ui/StatusBadge.tsx:6` | TS2305, TS6133 | Import `ClassNameIndex` inexistant et inutilisé. |
| `src/components/ui/StatusBadge.tsx:46` | TS6133 | `size` inutilisé. |
| `src/components/ui/__tests__/PageHeader.test.tsx:16` | TS6133 | `onClick` inutilisé. |
| `src/pages/Immobilier.tsx:183` | TS6133, TS2339 | `normalized` inutilisé; `data` absent de `LeaseContract[]`. |
| `src/pages/Immobilier.tsx:189` | TS2304, TS7006 | `normalizedContracts` absent; `contract` implicitement `any`. |
| `src/pages/Parametres.tsx:35` | TS6133 | `ExternalLink` inutilisé. |
| `src/pages/Parametres.tsx:515` | TS6133 | `brandingStatus` inutilisé. |
| `src/pages/Parametres.tsx:522` | TS6133 | `logoCoverage` inutilisé. |
| `src/pages/admin/SiteEditor.tsx:526` | TS2552, TS2339 | `Section` absent; `label` absent de `PageSectionOverride`. |
| `src/pages/public/LoginPage.tsx:166` | TS2554 | Appel avec trois arguments alors que deux sont attendus. |
| `src/pages/public/PublicContact.tsx:136` | TS6133 | `mapsDirectionsUrl` inutilisée. |
| `src/pages/public/PublicContact.tsx:174` | TS6133 | `mapsSrc` inutilisée. |
| `src/pages/public/PublicRealisations.tsx:144` | TS7053 | Indexation par `string` sans index signature. |

Ces lignes regroupent les 22 erreurs (plusieurs erreurs peuvent partager une ligne). Elles restent hors périmètre LOT 1.E.v2.

## 9. Lint et tests

| Validation | Résultat |
|---|---|
| Typecheck Foncier filtré | **PASS — 0 erreur** |
| Typecheck global | **22 erreurs restantes**, toutes baseline/hors périmètre; seuil ≤25 respecté |
| `npm run lint` | **PASS — 0 erreur, 35 warnings** |
| Tests Vitest | Non exécutés dans cette passe; les fichiers de test concernés ont été contrôlés par TypeScript. |
| `build:verify` | Non exécuté (LOT 1.F). |

## Critère de sortie

**PASS.** Aucun typecheck Foncier ne subsiste, le total global est 22 (≤25), les erreurs restantes sont non-Foncier et préexistantes, le lint passe. Le HOLD produit sur les 8 limites est explicite et sans mapping inventé.
