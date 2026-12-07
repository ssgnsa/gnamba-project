# GNAMBA EGS — M03-M / LOT 1.D — Audit Response, OpenAPI frais et Orval

**Verdict : PASS pour Response/OpenAPI/Orval; finding OpenAPI Update transmis au LOT 1.E**  
**Date :** 2026-12-06  
**Référence :** `main-next` / `b7dee10a96a0a9dc5253b632a94a5b088e948761`  
**Dépendances :** LOT 1.A, 1.B et 1.C PASS; schéma cible Alembic `044_rename_lot_prix_catalogue`

## 1. État et périmètre

Les modifications locales antérieures ont été préservées. Avant LOT 1.D, `backend_openapi.json` et les sorties Orval n’étaient pas modifiés. Ce lot a modifié uniquement la déclaration Pydantic `LotResponse`, rafraîchi `backend_openapi.json` depuis FastAPI, régénéré les sorties via Orval et ajouté ce rapport. Aucun Create/Update, modèle ORM, routeur, migration ou consommateur TypeScript n’a été modifié dans ce lot. Les fichiers générés n’ont pas été édités à la main.

`.codex/context/server-context.json` est apparu comme modifié pendant la mission, après le relevé initial. Son diff contient un rafraîchissement d’état/horodatages de l’environnement; ce fichier n’a pas été touché par LOT 1.D et a été laissé intact.

L’index conserve les mêmes 15 rapports préexistants. Aucun commit, push, fetch, checkout ou stash n’a été effectué.

## 2. Audit Response FIRST — les trois divergences

Audit effectué avant la génération, sur `LotResponse.model_fields`, puis confirmé après correction dans le document OpenAPI frais.

| Champ | Avant correction Pydantic | Verdict avant | Après correction / OpenAPI frais | Verdict après |
|---|---|---|---|---|
| `code_barre` | Absent de `LotResponse` | Divergence réelle : NOT NULL en DB mais absent de la réponse | `string`, présent et `required` | Corrigé |
| `statut` | Hérité de `LotBase` avec default `"actif"`; `is_required() == False` | Divergence réelle : réponse permettait l’omission | `string` avec enum-pattern, présent dans `required` | Corrigé |
| `row_version` | `int`, `is_required() == True` | Aligné; pas une divergence | `integer`, présent dans `required` | Inchangé, toujours aligné |

Le renommage `prix` → `prix_catalogue` est aussi visible dans la Response; le champ reste nullable, comme la colonne DB. Les divergences `code_barre` et `statut` étaient donc réelles; `row_version` était un faux positif du LOT 0.5b §2.4.

Correction dans `backend/app/schemas/foncier.py`, limitée à `LotResponse` : ajout de `code_barre: str` et redéclaration de `statut: str = Field(..., pattern=...)`. `row_version` n’a pas été modifié.

## 3. Extraction OpenAPI frais et source Orval

Commande exécutée depuis `backend/` avec le venv projet : `app.openapi()` sérialisé vers `/tmp/openapi_fresh.json`. Le fichier temporaire est conservé. Le document indique OpenAPI 3.1.0, 182 chemins et 134 schémas. L’appel a émis l’avertissement FastAPI préexistant d’un Operation ID dupliqué pour le proxy Filebrowser.

La spécification a ensuite été synchronisée vers `backend_openapi.json`, entrée configurée dans `orval.config.ts`. La spécification précédente ne représentait que 153 chemins et 112 schémas; le rafraîchissement inclut donc aussi des opérations backend présentes dans l’application mais absentes de l’ancien artefact versionné.

Extrait du schéma Response frais :

```text
required: numero_lot, superficie, statut, id, ilot_id, reference,
          code_barre, row_version, created_at, updated_at
prix_catalogue: number | null
code_barre: string
statut: string (pattern actif|vendu|litige|reserve|annule|archive)
row_version: integer
```

## 4. Diff contractuel généré

Le diff des fichiers Orval ciblés est généré par Orval v8.23.0 :

```diff
// LotResponse
- prix?: number | null;
- statut?: string;
+ prix_catalogue?: number | null;
+ statut: string;
+ code_barre: string;
  row_version: number; // requis avant et après

// LotCreate / LotUpdate
- prix?: number | null;
+ prix_catalogue?: number | null;
- ilot_id?: string | null; // LotCreate
+ // ID parent absent du DTO Create

// LotissementCreate / IlotCreate
- village_id?: string | null;
- lotissement_id?: string | null;
+ // IDs parents absents des DTO Create
```

`src/api/generated/client.ts` et `src/types/api.generated.ts` ont été régénérés avec la commande configurée :

```text
npx --no-install orval --config ./orval.config.ts
Orval v8.23.0 — spec converted successfully
```

Orval a modifié le client, 45 fichiers de schéma générés suivis et en a créé 64 nouveaux sous `src/types/api.generated.ts/`. Ces changements hors Foncier résultent de l’écart entre l’ancienne spécification et les 182 routes actuelles; ils restent générés et n’ont pas été triés ou édités manuellement.

## 5. Finding résiduel — nullabilité Update non représentée dans OpenAPI

Les validateurs `@model_validator` de LOT 1.C rejettent correctement les `null` explicites à l’exécution tout en acceptant l’omission. Toutefois, le schéma JSON Pydantic ne déduit pas cette règle de présence depuis `model_fields_set`. En conséquence, Orval génère encore certains champs `LotUpdate` tels que `numero_lot`, `superficie` et `statut` comme `champ?: type | null`, alors que l’API rejette `null` pour ces champs.

Ce point n’a pas été modifié dans LOT 1.D, limité aux Responses. Il faut une décision/solution de contrat OpenAPI backend avant de prétendre que les DTO Create/Update décrivent parfaitement la nullabilité runtime. LOT 1.E doit éviter d’envoyer `null` pour ces champs; une correction de schéma OpenAPI côté backend devra être suivie séparément si l’on veut que les types générés l’interdisent statiquement.

## 6. Casseresses à traiter au LOT 1.E — aucune correction appliquée ici

`npm run typecheck` après génération rapporte **55 erreurs TypeScript dans 25 fichiers**, soit le même nombre total que le diagnostic M03-L initial. Ce contrôle n’établit pas à lui seul l’origine individuelle de chaque erreur; les changements TypeScript préexistants sont restés en place. Les consommateurs Foncier à traiter en priorité sont :

| Fichier(s) / erreur observée | Travail attendu au LOT 1.E |
|---|---|
| `src/components/foncier/FoncierLotForm.tsx` : projection contenant des valeurs nullable incompatibles avec `Partial<FoncierLot>` | Séparer DTO réponse/enrichi et payload d’écriture; normaliser uniquement à la frontière définie. |
| `src/components/foncier/parts/LotFormModal.tsx` : valeurs `string \| null` passées à des paramètres non-null, suppressions de propriétés obligatoires dans les types de formulaire | Construire un DTO write explicite; passer l’ID d’îlot par le chemin; retirer les propriétés de présentation avant construction du payload plutôt qu’avec `delete`. |
| `src/components/foncier/parts/LotissementFormModal.tsx` : `VillageRef.code` absent | Utiliser la projection Village prouvée par DTO ou corriger `VillageRef` selon le contrat réel. |
| `src/contexts/FoncierContext.tsx`, `src/hooks/useLots.ts`, `src/hooks/useAttestations.ts`, `src/data/foncier.repository.test.ts` | Réconcilier exports et méthodes repository, champs nullables et hiérarchie read/write. |
| `src/lib/dbClient.service.ts` : `VillageWithStats` absent de `src/types`; `src/pages/FoncierVillages.tsx` : `actif` et forme d’erreur incompatibles | Importer le DTO/projection généré approprié et aligner les payloads/retours Village. |
| Erreurs restantes non Foncier dans `App.tsx`, `VillageSelector.ts`, `Immobilier.tsx`, `SiteEditor.tsx`, Login/Public pages, composants UI, etc. | Les traiter dans les lots correspondants; elles ne sont pas corrigées dans LOT 1.D. |

Les champs générés `LotResponse` sont désormais corrects pour le trio audité. Les signatures générées des autres routes et opérations publiques ont changé avec l’actualisation de la spécification; LOT 1.E devra vérifier les imports et appels Foncier sans modifier les fichiers générés manuellement.

## 7. Validation et clôture

| Vérification | Résultat |
|---|---|
| Audit Pydantic avant correction | `code_barre` absent; `statut` non requis; `row_version` requis |
| Audit OpenAPI après correction | `code_barre`, `statut`, `row_version` tous présents et requis |
| OpenAPI frais | `/tmp/openapi_fresh.json` écrit; 182 paths / 134 schemas |
| Orval | Succès, v8.23.0 |
| Typecheck | 55 erreurs / 25 fichiers; non corrigées, transmises à LOT 1.E et aux lots concernés |
| Index Git | Inchangé, les 15 rapports préexistants restent les seules entrées indexées |

**LOT 1.D PASS pour le contrat Response et la régénération.** Les deux divergences Response réelles sont corrigées, `row_version` est confirmé aligné, et les consommateurs ne sont pas retouchés. Le finding de nullabilité Update restant est explicitement transmis pour traitement contrôlé.
