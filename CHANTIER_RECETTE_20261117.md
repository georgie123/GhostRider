# Chantier — Recette du 17 novembre 2026

## Sommaire

- [Objectif et état](#objectif-et-état)
- [Navigation et accueil](#navigation-et-accueil)
- [Formulaire des sites](#formulaire-des-sites)
- [Messages et diagnostics](#messages-et-diagnostics)
- [Sélection et pagination des tableaux](#sélection-et-pagination-des-tableaux)
- [Nettoyages et protection](#nettoyages-et-protection)
- [Version et consignes](#version-et-consignes)
- [Documentation et fabrication](#documentation-et-fabrication)
- [Validation et clôture](#validation-et-clôture)
  - [Passages du README à actualiser manuellement](#passages-du-readme-à-actualiser-manuellement)
- [Bilan de livraison](#bilan-de-livraison)

## Objectif et état

Préparer la réalisation de la [recette du 17 novembre 2026](_recettes/2026-11-17/recette.ztxt), avec passage de GhostRider en **Version 1.2**. La [capture de la fenêtre de nettoyage](_recettes/2026-11-17/SurFenetre%20Nettoyage.png) sert de référence pour sa correction.

**État : réalisé, fabriqué et validé ; clôture le 18/11/2026.** La recette est intégrée aux sources et au nouvel exécutable Version 1.2.

La recette remplace plusieurs consignes antérieures : pagination portée jusqu'à 100 lignes, ajout d'une sixième page et version 1.2. Ces évolutions sont reportées dans `AGENTS.md`, avec les règles de confirmation, de sélection et d’encart avertissement. Le `README.md` reste réservé aux modifications manuelles de l'utilisateur.

## Navigation et accueil

- [x] Renommer la page **Configurations** en **Sites**, y compris les renvois visibles vers cette page, notamment dans la confirmation d'enregistrement de l'accueil.
- [x] Remplacer **Configurations enregistrées** par **Sites enregistrés**.
- [x] Retirer de cette liste la carte grisée **Configuration principale**, en conservant la configuration commune et son formulaire dans Accueil.
- [x] Remplacer le contenu de **Parcours** par le texte suivant, en mettant en gras les noms indiqués :

> Aucune analyse ne démarre à l'ouverture, les fichiers suspects et les commandes SSH proposées ne sont jamais exécutés automatiquement.
>
> 1. Préparer la zone fantôme et le répertoire de blanchiment (**Configuration principale**).
> 2. Enregistrer les sites et leurs copies locales dans **Sites**.
> 3. Sélectionner un site et lancer le **Scan**.
> 4. Blanchiments éventuels dans **Diagnostics**.
> 5. Suppressions éventuelles dans **Nettoyages**.

## Formulaire des sites

- [x] Rapprocher les libellés de leurs champs dans **Configuration du site sélectionné**.
- [x] Placer « Choisissez une copie existante dans la zone fantôme, distincte du répertoire de blanchiment. » sous **Dossier du site à analyser**, et non sous **Version**.
- [x] Descendre légèrement le bloc **Détails** et resserrer ses deux lignes de champs.
- [x] Préserver les champs, les valeurs enregistrées et les règles de configuration existantes.

## Messages et diagnostics

- [x] Ajouter une croix à droite de chaque confirmation verte affichée en haut de page pour permettre de la masquer ; conserver le retour en haut après enregistrement.
- [x] Au lancement d'un scan, afficher le nom du site en gras et sans guillemets doubles. Échapper correctement les noms contenant des caractères de balisage.
- [x] Dans Scan, Diagnostics et Nettoyages, remplacer **Aucun diagnostic ScanPur disponible.** par **Aucun diagnostic disponible.** et rapprocher ce texte du titre **Diagnostics disponibles**.
- [x] Dans Scan, afficher exactement : « Les rapports sont produits dans la zone fantôme ([Nom du site] - Diagnostics). » **Décision utilisateur : `[Nom du site]` reste un exemple littéral**, sans remplacement par le nom du site ou de son dossier.
- [x] Dans les encarts **Résultats** de Diagnostics et Nettoyages, afficher **Choisissez un site pour consulter son diagnostic.**, plus près de la liste déroulante.
- [x] Remplacer aussi **Choisissez un site pour consulter ses résultats.** par cette même formulation.
- [x] Remplacer **Répertoire des diagnostics** par **Répertoire du diagnostic** dans les libellés concernés.
- [x] Conserver **Résultats ScanPur** : la recette fournit le même libellé avant et après, sans changement demandé.
- [x] Dans Diagnostics et Nettoyages, sélectionner automatiquement le site lorsqu'un seul diagnostic est disponible, avec des sélections indépendantes. **Décision utilisateur : ajouter ce comportement aux deux pages.** Les sources examinées ne le réalisent pas actuellement.

Vérifier les cas zéro, un et plusieurs diagnostics, ainsi que l'actualisation et le retour sur la page. La sélection automatique dépend du nombre de diagnostics disponibles, et non du nombre de sites enregistrés.

## Sélection et pagination des tableaux

- [x] Dans tous les tableaux cochables, compléter le comptage avec le nombre total de lignes sélectionnées, y compris celles d'autres pages, selon le modèle **24 ligne(s) - 6 sélectionnée(s) pour ...**. Adapter la suite au contexte de l'action.
- [x] Actualiser ce nombre immédiatement après toute modification ou remise à zéro de la sélection.
- [x] Renommer **Tout cocher** en **Cocher toutes les cases visibles**.
- [x] Conserver la portée de ce bouton : uniquement la page visible du tableau concerné, sans effacer les sélections des autres pages ni agir sur les autres tableaux.
- [x] Ajouter dans la pagination de tous les tableaux les choix **10, 25, 50 et 100 lignes**, avec **10 lignes par défaut** et un maximum de **100 lignes**. **Décision utilisateur : règle générale pour tous les tableaux, sauf exception explicitement précisée.** Cette règle est déjà inscrite dans `AGENTS.md` ; sa réalisation dans l'interface reste à faire.
- [x] Préserver le tri global, l'association des cases aux fichiers et la sélection lors du changement de taille de page ; revenir à une page valide.
- [x] Conserver les actions à gauche et les contrôles de pagination à droite, avec des paginations indépendantes.
- [x] Préserver le traitement de toute la sélection par les actions et sa remise à zéro lors d'une actualisation, d'un changement de site et du début d'un scan.

## Nettoyages et protection

- [x] Inspecter la capture fournie puis corriger la disposition de la fenêtre de confirmation de production du script : alignement, espacements, récapitulatif et boutons.
- [x] Conserver dans Nettoyages la production de **ScanPur - Nettoyage.ztxt** depuis les fichiers cochés.
- [x] Retirer de cette action la production de **ScanPur - Htaccess.ztxt**.
- [x] Ajouter la page **Protection (en test)**, destinée à reprendre depuis le début la fonctionnalité de protection des `.htaccess`.
- [x] Ajouter en haut de cette page un **Encart avertissement**, titré **Grands principes**, suivant les caractéristiques désormais définies dans `AGENTS.md`. Ce type visuel est celui de « Qu’est-ce que la zone fantôme ? » dans Accueil et de « Grands principes » dans Nettoyages, reconnaissable à l'icône Avertissement. Expliquer que la fonctionnalité est en cours de préparation, que le bouton produit pour l'instant un fichier **ScanPur - Htaccess.ztxt** vide en remplaçant celui qui existe, et qu'aucune protection ni commande SSH n'est appliquée automatiquement.
- [x] Dans cette nouvelle page, proposer un choix de site et un bouton utilisable depuis l'interface, comme les autres actions, créant le fichier vide **ScanPur - Htaccess.ztxt** dans le dossier des résultats du site choisi. **Décision utilisateur : réaliser dès maintenant ce choix de site et ce bouton, avec un message de confirmation après réussite.** Signaler un éventuel échec de création.
- [x] Remplacer le fichier **ScanPur - Htaccess.ztxt** s'il existe déjà, même s'il contient du texte. **Décision utilisateur : remplacement autorisé par le bouton**, sans dialogue d'autorisation supplémentaire. Le message de confirmation indique la réussite de la création ou du remplacement ; aucune commande contenue dans un fichier n'est exécutée.

**Précision utilisateur :** il supprimera lui-même les répertoires « … - Diagnostics » une seule fois, maintenant, pour repartir de zéro. Il ne s'agit ni d'une suppression récurrente ni d'une tâche confiée à l'agent.
- [x] Examiner les générateurs et leurs appels avant de modifier cette fonction : distinguer l'action de l'interface, les sorties automatiques de ScanPur et le mode autonome.

**Décision technique appliquée :** le déplacement concerne les actions de l’interface. Nettoyages exclut et signale les `.htaccess` cochés ; Protection produit son fichier vide. Le moteur et les sorties du mode autonome restent inchangés. Aucun bloc SSH n’est exécuté. Un ancien fichier Htaccess est conservé jusqu’à son remplacement explicite par le bouton Protection.

## Version et consignes

- [x] Passer les affichages de version à **Version 1.2** et adapter les métadonnées de fabrication correspondantes.
- [x] Conserver **GhostRider**, **GhostRider.exe** et `%LOCALAPPDATA%\GhostRider\GhostRider.db`.
- [x] En bas du menu, sous la version, afficher un lien cliquable portant exactement le texte **site de l'auteur**, avec **la même police et la même taille que la mention Stockage des configurations située au-dessus de la version**. L'espacement vertical entre la version et ce lien doit être identique à celui entre Stockage des configurations et la version, mais vers le bas. Le lien ouvre **https://hg-map.fr/** dans le navigateur de l'utilisateur.
- [x] Mettre à jour `AGENTS.md` : confirmations vertes fermables, comptage des sélections et libellé **Cocher toutes les cases visibles**, explicitement demandés par la recette.
- [x] Mettre aussi ses règles en cohérence avec la limite de 100 lignes, la nouvelle page Protection et la version 1.2, sans modifier les consignes sans rapport.

## Documentation et fabrication

- [x] Actualiser les sections concernées de la [documentation technique](ressources/DOCUMENTATION_TECHNIQUE.md), son sommaire et ses liens ; y distinguer l'état des sources de celui du binaire livré.
- [x] Vérifier l'incidence sur le [mode autonome](ressources/MODE_AUTONOME.md) et ne modifier son guide que si son usage change ; conserver sa structure par scan et son sommaire.
- [x] Signaler à l'utilisateur les passages du `README.md` à actualiser manuellement, sans modifier ce fichier.
- [x] Pour toute modification de code embarqué sans nouvelle fabrication, renseigner l'annexe dédiée de la documentation technique : date, fichiers ou traitements, effet attendu et validations.
- [x] Ne pas déclencher de fabrication à la seule création de ce chantier. Si une fabrication est ensuite demandée, lire l'annexe des changements en attente, intégrer les entrées concernées et ne retirer que celles effectivement livrées et validées.

Les éléments de fabrication restent dans `interface/`. Les tests, captures, journaux et fichiers temporaires propres au travail de l'agent restent dans `_ia/_codex/`. Ce chantier reste à la racine conformément à la demande utilisateur.

## Validation et clôture

- [x] Contrôler les textes exacts, les noms en gras, les confirmations fermables et leur réapparition lors d'une nouvelle opération.
- [x] Vérifier les dispositions du formulaire, des tableaux et du dialogue de nettoyage sur des fenêtres étroites et larges et à plusieurs échelles d'affichage, sans débordement horizontal.
- [x] Vérifier les sélections avec pagination, tri, changement du nombre de lignes et page partielle, jusqu'à 100 lignes ; vérifier le comptage et le bouton des seules cases visibles.
- [x] Vérifier les diagnostics disponibles et leur sélection initiale pour zéro, un et plusieurs résultats, sans mélange entre sites ou pages.
- [x] Vérifier les fichiers produits séparément par Nettoyages et Protection, les erreurs et les productions partielles, sans exécuter les commandes proposées.
- [x] Vérifier la conservation de la base, des sources, des rapports et des comportements de blanchiment ; préserver l'exclusion mutuelle entre scan et copie.
- [x] Exécuter les contrôles pertinents et la suite existante depuis la racine :

```powershell
python -B -m unittest discover -s _ia/_codex -p "test_*.py" -v
```

- [x] Consigner les résultats, les décisions sur les points ouverts et les limites de validation dans ce chantier et les documents concernés.
- [x] Si un exécutable est fabriqué, valider la version 1.2 et son fonctionnement en fichier unique déplacé seul, avec création d'une base absente et préservation d'une base existante.
- [x] À la clôture, préciser séparément ce qui est réalisé dans les sources et ce qui est intégré dans l'exécutable disponible.

### Passages du README à actualiser manuellement

Le `README.md` n'est pas modifié par l'agent. Pour refléter la version 1.2, l'utilisateur pourra y adapter :

- le sommaire et la section Configurations, désormais Sites, ainsi que le retrait de la carte principale de Sites enregistrés ;
- le nouveau Parcours, les confirmations vertes fermables et le lien auteur sous la version ;
- les libellés et la sélection automatique de l'unique diagnostic dans Diagnostics et Nettoyages ;
- le comptage de toutes les sélections, Cocher toutes les cases visibles et les tailles de page 10/25/50/100, avec 10 par défaut ;
- Nettoyages, qui produit uniquement le fichier de quarantaine, et la nouvelle page Protection (en test), qui produit et remplace le fichier Htaccess vide avec confirmation de réussite.

## Bilan de livraison

- Exécutable : [GhostRider.exe](interface/dist/GhostRider.exe), Version **1.2**, métadonnées Windows **1.2.0.0**, fichier unique de **71,328,481 octets**.
- Sources et exécutable : recette intégralement intégrée ; aucune entrée de cette recette ne reste en attente de fabrication.
- Suite complète : **118 tests, 116 réussis et 2 ignorés** pour les privilèges de liens symboliques. [Journal](_ia/_codex/validation_recette_20261117.log).
- Contrôles ciblés : **33 réussis** ; les **six nouveaux tests** passent aussi sur les modules compilés du binaire. [Validation binaire](_ia/_codex/validation_binaire_20261117.log).
- Rendus : six pages aux largeurs 850 et 1600 pixels logiques, à 100 % et 150 %, sans débordement horizontal ; dialogue vérifié avec noms longs et erreur partielle. [Captures](_ia/_codex/recette_20261117/).
- Binaire déplacé seul, sans Python dans le PATH : scan du site choisi, exports, blanchiment puis nouveau scan, bases absentes, existantes et anciennes, version Windows et sources préservées. [Preuve](_ia/_codex/recette_executable_20261117/validation.json).
- Contrôle natif ciblé réussi après une première expiration d'autorisation : Diagnostics, sélection et comptage, indépendance avec Nettoyages, Protection et fermeture de sa confirmation, production de Nettoyages et disposition du bilan. La fenêtre de recette a été fermée. [Preuve native](_ia/_codex/recette_native_20261117/validation.json).
- [Ancien exécutable](interface/build/archives/GhostRider-avant-recette-20261117.exe) conservé ; [fabrication](_ia/_codex/fabrication_20261117.log) réussie après reprise de l'interruption du serveur.
- `AGENTS.md` et documentation technique actualisés. Mode autonome vérifié, sans changement d'usage nécessitant de modifier son guide. `README.md` laissé intact ; les passages à revoir sont listés ci-dessus.
- SHA-256 : `d0bcd8f39f3582a47100298eb3a0c37bdb2a5f5fd00db0bc1b106d59132de104`.

Validation achevée le **18/11/2026**, sur données isolées uniquement. Les parcours natifs contrôlés ne couvrent pas toutes les interactions possibles ; aucune commande SSH n'a été exécutée. Les anciens répertoires de diagnostics de l'utilisateur n'ont pas été supprimés par l'agent.
