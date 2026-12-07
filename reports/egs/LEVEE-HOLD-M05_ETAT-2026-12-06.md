# EGS GNAMBA — État des HOLD après arbitrages M05

**Date :** 2026-12-06  
**Branche :** `main-next`  
**Objet :** exécution des arbitrages donnés par le maître d'ouvrage et état des conditions de levée des HOLD M04.  
**Périmètre :** corrections de code et de CI locales. Aucun commit, push, déploiement ou accès à la production n'a été effectué.

## 1. Décisions explicites du maître d'ouvrage

| Référence | Décision reçue | Portée |
|---|---|---|
| DEC-CSV-001 | Valider les champs métier proposés : numéro de lot, référence, superficie, prix, statut, îlot ; aucune donnée personnelle ou système. | Schéma CSV confirmé. |
| DEC-PDF-001 | Autoriser un brouillon interne avec avertissement visible. | Aucun PDF EGS ne doit se présenter comme attestation officielle ou certificat foncier. |
| DEC-AUDIT-001 | Export du journal réservé à l'administrateur. | Aucun export d'audit pour le gestionnaire. |
| DEC-PERM-001 | Import CSV au niveau gestionnaire et au-dessus ; export CSV à tout lecteur ayant accès territorial. | Contrôle de rôle et contrôle territorial séparés. |
| DEC-ROLE-001 | Le validateur village dans EGS est un rôle applicatif individuel, distinct d'une délibération du CVGFR. | L'action EGS ne doit pas être présentée comme une décision collective ou une reconnaissance juridique. |

Ces décisions sont enregistrées comme arbitrages du maître d'ouvrage au 6 décembre 2026. Elles ne remplacent pas les validations de l'autorité foncière ni l'avis juridique requis pour les fonctions officielles.

## 2. Corrections apportées

- CSV : permissions `foncier.import` et `foncier.export` distinctes, filtrage territorial conservé ; les routes import/export créent un événement d'audit contenant l'acteur, les filtres et le nombre de lignes, sans recopier le CSV.
- Export du journal : permission `foncier.audit.export` limitée à admin ; les exports CSV et PDF sont eux-mêmes journalisés.
- PDF : les gabarits backend et frontend portent un avertissement visible de brouillon, suppriment les affirmations d'attribution/d'effet officiel et précisent que le document ne vaut pas certificat foncier ni délibération du CVGFR. La génération est limitée à admin, gérant et gestionnaire avec contrôle territorial.
- Vérification publique : le résultat décrit le statut du registre EGS et précise qu'il ne valide ni une signature ni une valeur juridique.
- Workflow : le texte désigne une validation applicative. Le valideur est contrôlé au niveau exact `validateur` du village ; la confirmation UI rappelle que cela ne constitue pas une délibération du CVGFR.
- Synchronisation : résolution réservée aux rôles de gestion ; la file de conflits est filtrée par village et niveau territorial. Les superficies doivent être numériques, finies et positives. Une résolution `local` ou `merge` est une décision humaine explicitement enregistrée avec son auteur.
- Tests PostgreSQL : la fixture d'intégration conserve l'URL CI fournie, refuse toute base dont le nom ne finit pas par `_test`, et la CI prépare le schéma Alembic avant les tests. Le workflow CI inclut `main-next` comme branche de validation.
- Tests ajoutés : matrice d'autorisations, journalisation import/export CSV et journalisation des exports d'audit.

## 3. État condition par condition

| HOLD | Décision MO | Technique locale | Condition restante avant levée |
|---|---|---|---|
| DEC-CSV-001 | Confirmée | C10 implémenté ; contrôles et schéma présents. | Résultat des tests ciblés puis succès du workflow PostgreSQL sur `main-next` (C11). |
| DEC-PDF-001 | Brouillon interne confirmé | Avertissements, ACL et vérification publique mis à jour. | Revue visuelle du 7 décembre non concluante : le rendu reste HOLD jusqu'à correction et nouvelle revue. Le chemin **attestation officielle** reste HOLD jusqu'au modèle approuvé par l'autorité et à la validation juridique. |
| DEC-AUDIT-001 | Admin uniquement confirmé | A2 implémenté ; A3 tests ajoutés. | Résultat des tests et avis juridique A4 sur finalité/proportionnalité/rétention des données exportées. |
| DEC-SYNC-001 | Règle M04 conservée | Contrôles de superficie et périmètre territorial ; résolution attribuée à un acteur. | Succès du workflow PostgreSQL (S8) et revue du parcours de résolution explicite. |
| DEC-PERM-001 | CSV et export audit confirmés | RBAC serveur distinct ; PDF limité aux rôles gestionnaires. | Succès des tests ; autres permissions demeurent limitées par les contrôles déjà en place. |
| DEC-ROLE-001 | Rôle applicatif distinct confirmé | UI clarifiée ; contrôle par affectation exacte au village. | Avis juridique sur le fondement d'une révocation et séparation des pièces/décisions du CVGFR. Aucune délibération collective n'est enregistrée par le workflow actuel. |

## 4. Conditions qui ne peuvent pas être déclarées levées ici

1. **Avis juridique sur l'export d'audit (A4).** L'export contient des identifiants d'utilisateur et des détails d'activité. La [loi ivoirienne 2013-450 publiée par l'Autorité de protection](https://www.autoritedeprotection.ci/docs/Loi-2013-450.pdf) fournit le cadre de protection des données ; ce rapport n'en déduit aucune conclusion juridique sur la proportionnalité de l'export EGS. Le responsable juridique doit rendre son avis.
2. **Modèle officiel d'attestation.** Le brouillon interne choisi peut être utilisé après validation technique. Tout document revendiquant une valeur officielle demeure bloqué jusqu'à validation du modèle par l'autorité compétente.
3. **Rôle du CVGFR et révocation.** La validation applicative EGS ne vaut pas délibération du comité. Le fondement juridique de la révocation doit être confirmé avant toute présentation comme acte institutionnel.
4. **Preuve PostgreSQL CI.** La configuration est corrigée, mais seul un run CI réussi sur le commit candidat pourra prouver C11/S8. Aucun résultat GitHub n'a été consulté dans cette phase.
5. **Publication.** Le workflow de publication requiert toujours une exécution manuelle approuvée, ses gates de production et un arbre propre. Cette branche de travail contient des modifications non commitées et les rapports déjà staged ; elle ne peut donc pas encore être publiée.

## 5. Résultats de vérification locale

- `python -m compileall -q backend/app backend/alembic backend/tests` : réussi.
- `npm run typecheck` : échoue sur des erreurs TypeScript existantes dans plusieurs modules. Les erreurs concernent notamment la navigation, les formulaires fonciers, les types d'API, Immobilier et l'éditeur de site ; elles bloquent le build de production et doivent être résolues avant publication.
- `npm run lint` : réussi, 0 erreur et 48 avertissements existants. Le contrôle auparavant bloqué par deux échappements regex superflus est maintenant vert.
- Tests backend ciblés (sécurité API, CSV, sécurité foncière, résolution de conflits, readiness) : réussis. Le scénario PDF nécessitant `reportlab` est ignoré car cette dépendance n'est pas installée dans l'environnement local.
- Test isolé de résolution des conflits : réussi. Les contrôles territoriaux sont testés avec une hiérarchie village/lotissement/îlot réelle dans les fixtures.
- Tests PostgreSQL : non exécutés localement ; ils seront exécutés par le workflow CI corrigé.

## 5 bis. Vérifications additionnelles du 7 décembre 2026

- `npm run typecheck` : réussi.
- `npm run build` : réussi.
- `npm run lint` : réussi, 0 erreur et 23 avertissements.
- `npm run release:check` : réussi.
- Tests frontend ciblés (`PublicRealisations`, `PageHeader`, `StatusBadge`) : 18/18 réussis.
- Tests backend ciblés (readiness, sécurité API/Foncier, conflits de synchronisation, CSV) : réussis sur SQLite ; le test PDF qui requiert `reportlab` reste ignoré.
- `alembic heads` : une seule tête, `044_rename_lot_prix_catalogue`. Aucun upgrade PostgreSQL n'a été exécuté localement.
- Revue du PDF backend avec données synthétiques et WeasyPrint 70.0 : génération réussie, mais rendu sur deux pages A4. Le bandeau d'avertissement et le titre ne sont pas visuellement mis en évidence ; l'en-tête est empilé, le QR code et la signature sont repoussés sur une seconde page largement vide. Le corps conserve « devient attributaire » / « cédé par », en contradiction avec la phrase disant qu'aucune attribution n'est constatée. **Revue visuelle refusée ; correction du gabarit et nouvelle revue nécessaires.**
- Le rendu a été réalisé localement avec des valeurs de démonstration ; aucune donnée métier réelle n'a été utilisée.
- CI initiale `47891987459` sur `cbb36a4754f63e06dcc0bff5daaf0d18506724e6` : échec. La migration 032 attend le rôle PostgreSQL `postgres`, absent du service CI; le test de réinitialisation de mot de passe supposait une URL relative malgré la base API configurée. Les tests backend PostgreSQL et les jobs dépendants ont donc été ignorés.
- Correctifs préparés : création du rôle `postgres NOLOGIN` dans la base PostgreSQL éphémère CI; assertion frontend du chemin d'URL, indépendante de l'hôte configuré. Le test ciblé `ResetPasswordPage.test.tsx` passe (2/2). Le workflow complet PostgreSQL doit être relancé sur le commit correctif.

## 6. Verdict

**Pas encore de feu vert pour une production complète.** Les contrôles techniques ciblés sont verts localement, mais le rendu PDF brouillon échoue à la revue visuelle et au contrôle de cohérence rédactionnelle. La preuve PostgreSQL CI, l'avis juridique sur l'export d'audit, les validations juridiques/officielles, une nouvelle revue PDF après correction et un candidat propre dans le workflow de publication restent requis.
