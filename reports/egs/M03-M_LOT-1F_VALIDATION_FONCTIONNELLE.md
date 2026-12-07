# GNAMBA EGS — M03-M / LOT 1.F — Validation fonctionnelle et build

**Verdict : HOLD**  
**Date :** 2026-12-07  
**Branche / HEAD :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`

Le contrôle statique, les tests disponibles et le build passent. L’acceptation fonctionnelle reste en HOLD pour deux constats : une catégorie inconnue est présentée comme BTP, et le contrôle territorial individuel n’est pas appliqué aux endpoints CRUD et de lecture Villages.

## 1. État Git et périmètre LOT 1.E.5

| Mesure | Avant contrôles | Après contrôles (avant ce rapport) |
|---|---:|---:|
| Branche / HEAD | `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761` | Identiques |
| Fichiers suivis modifiés dans le worktree | 172 | 172 |
| Diff worktree | 34 746 insertions / 4 034 suppressions | Identique |
| Chemins indexés préexistants | 15 | Les mêmes 15 chemins |
| Diff index | 3 147 insertions | Identique |
| `git diff --check` | Propre | Propre |

Le worktree était déjà fortement modifié avant LOT 1.F. La comparaison complète des sorties `git status --short`, `git diff --stat` et `git diff --cached --stat` avant/après les contrôles n’a montré aucun changement. Après création de ce livrable, le seul nouvel état attendu est son chemin non suivi; les contrôles n’ont modifié ni code, ni configuration, ni index. Aucun commit, push, fetch, checkout ou stash.

Fichiers attribués au LOT 1.E.5 d’après son rapport : `src/App.tsx`, `src/components/Sidebar.tsx`, `src/types/index.ts` (union Page uniquement pour ce lot), `src/components/Layout.tsx`, `src/lib/dashboardRouting.ts`, `src/context/AuthContext.tsx`, `src/components/filebrowser/FileBrowserIntegration.tsx`, `src/components/public/PublicSocialWall.tsx`, `src/components/ui/ConfirmDialog.tsx`, `src/components/ui/PageHeader.tsx`, `src/components/ui/StatusBadge.tsx`, leurs deux tests UI, `src/pages/Immobilier.tsx`, `src/pages/Parametres.tsx`, `src/pages/admin/SiteEditor.tsx`, `src/pages/public/PublicContact.tsx` et `src/pages/public/PublicRealisations.tsx`. Des modifications Foncier et DTO générés présentes dans le worktree sont préexistantes à ce lot et n’ont pas été touchées pendant cette validation.

Le build a régénéré `dist/`, qui n’est pas suivi par Git. `scripts/write-version.mjs` peut écrire `VERSION.json` à la racine; le contrôle a utilisé `EGS_WRITE_ROOT_VERSION=false`. Aucun fichier suivi n’a été modifié.

## 2. Contrôle statique

| Commande | Résultat |
|---|---|
| `npm run typecheck` | **PASS**, code de sortie 0, aucune erreur TypeScript. Conforme au LOT 1.E.5. |
| `npm run lint` | **PASS**, 0 erreur et 23 warnings. Conforme au LOT 1.E.5 et sous la limite de 35. |
| `git diff --check` | **PASS**, aucune erreur de whitespace. |

## 3. Tests ciblés Vitest

Le script disponible est `npm run test:run` (`vitest run`); les chemins ci-dessous ont été confirmés présents avant exécution. Résultat : **6 fichiers passés, 35 tests passés**.

| Fichier exécuté | Résultat |
|---|---:|
| `src/components/ui/__tests__/PageHeader.test.tsx` | 3 tests PASS |
| `src/components/ui/__tests__/StatusBadge.test.tsx` | 14 tests PASS |
| `src/test/filebrowserSecurityRegression.test.ts` | 5 tests PASS |
| `src/lib/__tests__/dashboardRouting.test.ts` | 5 tests PASS |
| `src/pages/FoncierVillages.test.ts` | 3 tests PASS |
| `src/pages/FoncierVillages.test.tsx` | 5 tests PASS |

Aucun test dédié n’a été trouvé pour le cache Immobilier, SiteEditor/overrides, AuthContext/LoginPage/Turnstile ou PublicRealisations. La suite Vitest configurée inclut `src/**/*.{test,spec}.{ts,tsx}`; le spec Playwright Immobilier existant sous `tests/playwright/` n’appartient pas à cette suite et n’a pas été lancé. Les comportements de ces modules sont donc validés par contrôle statique/build uniquement, pas par test fonctionnel dédié.

## 4. Arbitrage StatusBadge

La recherche des références sous `src/` trouve le composant `src/components/ui/StatusBadge.tsx` et son test, sans consommateur applicatif. Aucun `size="sm"` ou `size="md"` ne lui est transmis. `src/components/ui/design-system/Badge.tsx` exporte un composant distinct également nommé `StatusBadge`; il n’utilise pas l’interface du composant audité.

Le test modifié vérifie le rendu par défaut et les classes `px-2.5 py-1`; il passe. Aucune dépendance publique au prop `size` n’a été trouvée. La suppression est sans impact pour les usages actuels recensés.

## 5. Fallback PublicRealisations — HOLD

À la frontière API, `normalizeRealisation` transforme une catégorie inconnue en `"btp"`. Le rendu utilise ensuite cette valeur pour la couleur, l’icône et le libellé (`r.category.toUpperCase()`). Une valeur API inconnue apparaît donc explicitement comme **BTP**. Cela ne satisfait pas le critère de neutralité et peut présenter à tort une réalisation comme chantier BTP.

**Correction proposée, non appliquée :** conserver une union qui inclut une catégorie neutre `autre` (ou un état d’affichage neutre équivalent), utiliser un style/icône neutres et afficher « Autre » plutôt que « BTP » pour toute valeur inconnue. Ajouter un test de normalisation/rendu d’une catégorie inconnue avant clôture du HOLD.

## 6. Navigation Villages, ACL et contrôle territorial — HOLD

### Navigation frontend

- Le type `Page` inclut `villages`.
- `dashboardPages.villages` pointe vers `FoncierVillagesPage`.
- `/villages` est déclaré dans `DASHBOARD_PAGE_PATHS` de `App.tsx` et de `src/lib/dashboardRouting.ts`.
- Le menu Sidebar expose « Villages ».
- La résolution de navigation appelle `resolveDashboardTarget`, qui vérifie `hasAccess`; une URL directe d’un rôle refusé est remplacée par une page autorisée.
- Le test `dashboardRouting.test.ts` passe, mais ne contient pas d’assertion spécifique sur `/villages`; le composant et le registre ont été vérifiés statiquement.

### Matrice des rôles

| Rôle/niveau effectif | Frontend Foncier avant E5 | Frontend Villages après E5 | Backend lecture `/api/v1/foncier/*` | Résultat direct sans menu |
|---|---:|---:|---:|---|
| admin | Oui | Oui (`*`) | Autorisée | L’authentification et l’autorisation de rôle restent requises |
| gérant / `gerant` | Oui | Oui | Autorisée par `_MODULE_READ_ROLES` | Accès API si authentifié |
| secrétaire / `secretaire` | Oui | Oui | Autorisée par `_MODULE_READ_ROLES` | Accès API si authentifié |
| gestionnaire | Oui | Oui | Autorisée par `_MODULE_READ_ROLES` | Accès API si authentifié |
| ouvrier | Non | Non | Refusée par `require_permission("foncier", "read")` | 403 attendu |
| visiteur | Non | Non | Refusée par `require_permission("foncier", "read")` | 403 attendu |
| employé | Non | Non | Refusée par `require_permission("foncier", "read")` | 403 attendu |

Le rôle `villages` n’est pas une permission backend distincte : les endpoints appartiennent au routeur Foncier, qui exige `foncier.read`. Les rôles auxquels LOT 1.E.5 a ajouté l’entrée Villages sont les mêmes que ceux ayant déjà Foncier. Les appels directs de rôles sans Foncier sont statiquement bloqués par la dépendance de route, même si l’entrée de menu est absente. Aucun appel API réel n’a été tenté dans cette mission.

### Contrôle territorial des données Villages — écart confirmé

Le code expose `UserVillageAccess` et `FoncierService.check_access`, utilisés dans certaines opérations (notamment CSV, attestations et statistiques). En revanche, les routes suivantes ne consultent pas l’accès territorial individuel :

- `GET /villages`, `GET /villages/with-stats`, `GET /villages/{id}` et `GET /villages/{id}/with-stats`;
- `POST /villages`, `PATCH /villages/{id}` et `DELETE /villages/{id}`.

Ces handlers s’appuient sur le seul contrôle global `foncier.read` du routeur; ils n’exigent pas `user_id`/`current_user` pour filtrer ou appeler `check_access`. `VillageService.search`, `get_all_with_stats`, `get_with_stats`, `create`, `update` et `delete` n’ajoutent pas ce contrôle. Ainsi, un utilisateur autorisé au module Foncier mais affecté à un sous-ensemble de villages peut lire ou modifier des villages hors de son périmètre via un appel direct. Les rôles non-Foncier restent bloqués, mais le contrôle territorial annoncé n’est pas assuré par ces handlers.

Le rapport de permissions M04 affirme un contrôle territorial sur la lecture des villages; cette affirmation n’est pas corroborée par les handlers actuels. **Correction proposée, non appliquée :** arbitrer explicitement le niveau d’accès métier des opérations Village, puis appliquer le scope `UserVillageAccess` dans les lectures et mutations concernées et ajouter des tests API démontrant les réponses hors périmètre (403/404 selon politique). L’accès global admin doit suivre la dérogation existante. Cette vérification de sécurité constitue un HOLD avant acceptation fonctionnelle Villages.

## 7. Build de vérification

Commande exécutée : `EGS_WRITE_ROOT_VERSION=false npm run build:verify`.

Résultat : **PASS**, code de sortie 0.

- Typecheck intégré au script : réussi.
- `vite build` : réussi, 1 945 modules transformés et bundle `FoncierVillages` produit.
- `validate:frontend --strict` : réussi, assets d’entrée JS/CSS hachés confirmés.
- Avertissement informatif : base Browserslist `caniuse-lite` âgée de neuf mois. Aucun échec associé.

## 8. HOLD résiduels et verdict

1. **PublicRealisations :** catégorie inconnue rendue comme BTP; fallback neutre et test à ajouter.
2. **Villages :** absence de filtrage/validation territorial pour les endpoints CRUD et plusieurs lectures malgré les affectations `UserVillageAccess`; audit et tests API requis.
3. **Couverture de tests :** pas de tests dédiés cache Immobilier, SiteEditor, Auth/Turnstile ou PublicRealisations; validation limitée au contrôle statique et au build.
4. **HOLD produit antérieur :** format et exposition des huit limites Foncier toujours non décidés (LOT 1.E.v2).

**Verdict global : HOLD.** Les validations techniques exigées passent et aucun fichier suivi ni chemin indexé n’a été modifié par les contrôles. L’acceptation fonctionnelle reste suspendue aux deux écarts de comportement/sécurité ci-dessus et à la couverture ciblée encore absente.
