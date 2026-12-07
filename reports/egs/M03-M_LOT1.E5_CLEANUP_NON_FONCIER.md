# GNAMBA EGS — M03-M / LOT 1.E.5 — Clôture des erreurs non-Foncier

**Verdict : PASS**  
**Date :** 2026-12-07  
**Référence :** `main-next` / `b7dee10a`  
**Baseline :** 22 erreurs TypeScript sur 13 fichiers, rapport LOT 1.E.v2.

## 1. État Git

L’arbre contenait déjà les modifications locales M05 et LOT 1.E.v2, ainsi que 15 rapports indexés. Ces changements préexistants ont été conservés. À la fin du lot, les mêmes 15 chemins restent indexés; aucun `git add` n’a été exécuté. Les fichiers de ce lot sont uniquement ceux listés en §2, plus le présent rapport. `git diff --check` est propre.

Branche et HEAD inchangés : `main-next` / `b7dee10a`. Aucun commit, push, fetch, checkout ou stash.

## 2. Catalogue des corrections

| Fichier | Erreur initiale | Correction |
|---|---|---|
| `src/components/filebrowser/FileBrowserIntegration.tsx` | TS6133 `error` inutilisé | Suppression de l’état d’erreur jamais affiché; le chemin de chargement conserve sa sortie anticipée dans le `catch` et son `finally`. |
| `src/components/public/PublicSocialWall.tsx` | TS6133 `buildFacebookPagePluginUrl` inutilisée | Suppression de la fonction morte; la normalisation Facebook reste utilisée par le composant. |
| `src/components/ui/ConfirmDialog.tsx` | TS6133 `useState` inutilisé | Retrait de l’import. |
| `src/components/ui/PageHeader.tsx` | TS2345 `boolean \| undefined` | Appel avec `action.disabled ?? false`; l’attribut `disabled` conserve sa sémantique native. |
| `src/components/ui/StatusBadge.tsx` | TS2305 / TS6133 `ClassNameIndex`, TS6133 `size` | Retrait de l’import inexistant et du prop `size`, qui n’affectait pas le rendu. |
| `src/components/ui/__tests__/PageHeader.test.tsx` | TS6133 `onClick` | Le test clique réellement sur « Créer » et vérifie l’appel avec `fireEvent` et `expect`. |
| `src/components/ui/__tests__/StatusBadge.test.tsx` | Ancien test du prop `sm` | Test du rendu par défaut et de ses classes de padding. |
| `src/pages/Immobilier.tsx` | TS6133 / TS2339 / TS2304 / TS7006 : mauvais accès `.data`, champ `tenant_id` absent et variable incohérente | Le cache déclaré `LeaseContract[]` est enrichi directement; aucun champ absent du contrat n’est ajouté. |
| `src/pages/Parametres.tsx` | TS6133 `ExternalLink`, `brandingStatus`, `logoCoverage` | Suppression après vérification : aucun usage ni test dépendant trouvé. |
| `src/pages/admin/SiteEditor.tsx` | TS2552 / TS2339 `Section` et `label` absents | Le filtrage porte sur le champ réel `type`; le libellé est fourni par `SECTION_TYPE_LABELS`. |
| `src/context/AuthContext.tsx` | TS2554 à l’appel Turnstile de LoginPage | L’interface `signIn` accepte le token optionnel; l’implémentation le transmettait déjà à `apiClient.auth.login`. Les contrôles Turnstile sont conservés. |
| `src/pages/public/PublicContact.tsx` | TS6133 `mapsDirectionsUrl`, `mapsSrc` | Après inspection du JSX, `mapsSrc` et le traitement d’embed n’avaient aucun consommateur rendu : calculs et état morts supprimés. Les URLs d’itinéraire déjà utilisées restent inchangées. |
| `src/pages/public/PublicRealisations.tsx` | TS7053 index par catégorie `string` | La catégorie API est normalisée à la frontière vers `btp \| immobilier \| foncier \| fournitures`; les valeurs inconnues retombent sur `btp`, puis l’indexation est typée. |
| `src/components/Sidebar.tsx`, `src/types/index.ts`, `src/App.tsx`, `src/context/AuthContext.tsx`, `src/components/Layout.tsx`, `src/lib/dashboardRouting.ts` | TS2353 et dépendances de la page Villages | Ajout de `villages` au type, au menu, au registre `dashboardPages`, aux titres, au chemin `/villages` et aux permissions des rôles qui ont déjà accès à Foncier. Aucun droit n’est ajouté aux autres rôles. |

Les 22 diagnostics du baseline sont résolus. `LoginPage.tsx` n’a pas nécessité de modification : son appel à trois arguments est maintenant cohérent avec l’interface corrigée.

## 3. Vérifications spécifiques

### StatusBadge

Recherche exhaustive des références `StatusBadge` sous `src/` : le composant concerné n’a aucun consommateur applicatif avec `size="sm"` ou `size="md"`; seul son test utilisait `size="sm"`. Les références de `src/components/ui/design-system/Badge.tsx` sont une autre implémentation, non concernée. Le test vérifie maintenant le rendu par défaut et les classes `px-2.5 py-1`.

### PageHeader

Le test conserve une assertion comportementale : clic du bouton « Créer » avec `fireEvent.click`, puis vérification que le callback mocké a été appelé.

### Navigation Villages et ACL

`dashboardPages.villages` pointe vers `FoncierVillagesPage`; `DASHBOARD_PAGE_PATHS` dans `App.tsx` et `dashboardRouting.ts` associent `/villages` à cette page. Le menu expose « Villages ». Les niveaux gérant, secrétaire et gestionnaire ont le module `villages`, aligné sur leur droit Foncier existant; admin garde l’accès global. Ouvrier, visiteur et employé n’obtiennent pas ce nouveau droit.

### Immobilier

`cachedContracts` est un tableau `LeaseContract[]`, issu de `readManualCache<LeaseContract>`. Le chemin de cache ne lit plus `.data` et n’accède plus à `tenant_id`, qui ne fait pas partie du contrat déclaré. Il enrichit directement les éléments avec les propriétés et locataires déjà présents dans les maps de référence.

### SiteEditor

`SECTION_TYPE_LABELS` se trouve déjà dans `src/pages/admin/SiteEditor.tsx`. `PageSectionOverride` expose `type`, `order` et `props`, pas `label`; le rendu sélectionne donc le libellé par `type` dans le mapping existant.

## 4. Validations

| Contrôle | Résultat |
|---|---|
| `npm run typecheck` | **PASS — 0 erreur**, code de sortie 0. Les trois dernières lignes ne contiennent que les notices npm de lancement de `typecheck` et `tsc`. |
| `npm run lint` | **PASS — 0 erreur, 23 warnings**, sous le baseline de 35. |
| `git diff --check` | **PASS** |
| Tests unitaires | Non exécutés dans ce lot; la validation demandée a porté sur typecheck et lint. |
| `build:verify` | Non exécuté, réservé au LOT 1.F. |

## 5. HOLD conservé

Le HOLD produit déjà documenté au LOT 1.E.v2 reste ouvert : le format et l’exposition des huit limites nord/sud/est/ouest ne sont pas définis. Aucun champ, type ou mapping Foncier n’a été modifié dans ce lot.

## Critère de sortie

**PASS.** Les 22 erreurs non-Foncier sont résolues, le typecheck global passe, le lint reste sous le plafond de warnings, les contrôles anti-bot et les permissions existantes sont conservés, et l’index Git est inchangé.
