# Chantier — Skill d'actualisation des listes GhostRider

État : à réaliser. Document préparé le 21 novembre 2026. Ce chantier décrit la création d'un skill réutilisable ; il n'installe pas de skill et ne relance pas l'extraction ou la fabrication.

## Sommaire

- [Objectif et déclenchement](#objectif-et-déclenchement)
- [Structure du skill](#structure-du-skill)
- [Références à utiliser](#références-à-utiliser)
- [Procédure d'actualisation](#procédure-dactualisation)
- [Règles à préserver](#règles-à-préserver)
- [Validation du skill](#validation-du-skill)
- [Critères de clôture](#critères-de-clôture)

## Objectif et déclenchement

Créer le skill **`ghostrider-actualiser-listes`**, destiné à remettre à jour les quatre listes de la page **Sites → Détails** lorsqu'une nouvelle version de `Base des outils web et des hébergeurs.accdb` est fournie : Type d'outil, Version, Hébergeur et Formule.

Exemples de demandes qu'il devra prendre en charge : « Actualise les listes avec le nouveau fichier Access », « Compare cette base Access avec le référentiel intégré » ou « Mets à jour les listes et refabrique GhostRider ».

Le skill doit respecter la portée de chaque demande : une comparaison produit un bilan ; une actualisation modifie le référentiel ; une fabrication intègre les listes dans un nouvel exécutable lorsque cette étape est demandée ou déjà autorisée dans la session. Les autorisations données pour une livraison passée ne constituent pas une autorisation permanente pour toutes les futures opérations.

Le skill ne sert pas à modifier le contenu du fichier Access, enrichir ses données par recherche Internet ou changer les moteurs d'analyse.

## Structure du skill

- [ ] Créer un dossier `ghostrider-actualiser-listes` dans le répertoire de skills Codex effectif (`$CODEX_HOME/skills`, ou `~/.codex/skills` en l'absence de cette variable).
- [ ] Rédiger un `SKILL.md` court, en français, avec les champs YAML `name` et `description` précisant la source Access et les listes GhostRider concernées.
- [ ] Conserver la découverte automatique normale du skill ; aucune restriction à l'invocation explicite n'est demandée.
- [ ] Prévoir une invocation directe par `$ghostrider-actualiser-listes`.
- [ ] Réutiliser les outils du projet plutôt que copier l'extracteur ou le catalogue dans le skill.
- [ ] Ajouter un script ou une référence au skill uniquement si les essais montrent un besoin concret non couvert par le projet. Les éventuels fichiers Markdown porteront un nom en majuscules.

Le skill doit repérer la racine du projet dans le contexte de travail et vérifier ses fichiers caractéristiques. Il ne doit pas imposer le chemin personnel actuel du projet. Les règles détaillées du projet restent dans `AGENTS.md` et la documentation technique ; le skill y renvoie au lieu de les dupliquer.

## Références à utiliser

- [Documentation technique — Base de connaissance](./ressources/DOCUMENTATION_TECHNIQUE.md#base-de-connaissance) : fonctionnement et alimentation des listes.
- [Chantier livré](./_ia/_codex/archives/CHANTIER_RECETTE_20261120.md) : décisions utilisateur et validation initiale.
- [Extracteur Access](./interface/preparer_base_connaissance.ps1) : paramètres `-Source` et `-Destination`, lecture seule, contrôles et génération JSON.
- [Lecteur du référentiel](./interface/base_connaissance.py) : contrôles, indexation et tri.
- [Listes recherchables](./interface/listes_recherche.py), [formulaire](./interface/fenetre.py) et [stockage](./interface/stockage.py) : comportements à conserver.
- [Spécification de fabrication](./interface/GhostRider.spec) et [commande de fabrication](./interface/fabriquer.ps1).
- [Tests de la recette initiale](./_ia/_codex/test_recette_20261120.py) : exemples de validations fonctionnelles sur données isolées.

Les scripts et journaux datés sous `_ia/_codex/` sont des preuves historiques, pas des outils applicatifs à exécuter aveuglément à chaque mise à jour. En particulier, ne pas relancer les scripts de clôture d'une ancienne recette pour documenter une nouvelle livraison.

## Procédure d'actualisation

### Repérer et comparer

- [ ] Lire les consignes locales et le chapitre technique avant toute modification.
- [ ] Identifier la source fournie ; à défaut d'autre indication, chercher le fichier Access près de `%LOCALAPPDATA%\GhostRider\GhostRider.db`.
- [ ] Identifier le référentiel existant et son empreinte de source ; distinguer une évolution des données d'un simple changement des métadonnées d'extraction.
- [ ] Utiliser le pilote ACE OLE DB 16 pour la préparation uniquement. Vérifier les moyens disponibles avant de proposer une installation ou une modification d'environnement.
- [ ] Extraire d'abord un candidat sous `_ia/_codex/`, avec le paramètre `-Destination`, afin de conserver le référentiel actif pendant les vérifications.
- [ ] Vérifier le format, les tables, les colonnes, les identifiants, les noms, les doublons, les valeurs vides et les références entre parents et enfants.
- [ ] Produire un bilan des ajouts, retraits et modifications : outils, versions par outil, hébergeurs et formules par hébergeur. Comparer les noms et les associations, sans supposer que les identifiants Access restent identiques entre deux fichiers.
- [ ] Recompter les données de la nouvelle source. Les effectifs historiques 125 / 34 116 / 20 / 101 ne constituent pas des limites ni des valeurs attendues permanentes.

Si la source est absente ou incompatible, conserver le référentiel en place et expliquer précisément ce qui manque. Un retrait massif ou des associations manifestement incohérentes doivent être expliqués avant remplacement ; l'évolution normale des effectifs n'est pas à elle seule une anomalie. Un schéma Access différent demande une adaptation vérifiée de l'extracteur, sans interprétation silencieuse des champs.

### Intégrer les données validées

- [ ] Pour une demande d'actualisation, conserver une copie de l'ancien référentiel sous `_ia/_codex/`, puis remplacer `interface/ressources/base_connaissance.json` par le candidat validé.
- [ ] Si le contenu utile est inchangé, le signaler et éviter une fabrication motivée uniquement par une nouvelle date d'extraction.
- [ ] Vérifier le chargement du candidat et du référentiel intégré sans réutiliser les données d'un cache Python antérieur : nouveau processus ou cache explicitement vidé dans les essais.
- [ ] Mettre à jour les attentes des tests dépendant du relevé, sur la base des données effectivement extraites. Préserver les assertions sur les relations et les comportements ; ne pas rendre les tests artificiellement permissifs pour accepter une extraction erronée.
- [ ] Adapter les exemples de tests si un nom historique de la source a disparu ; conserver séparément les scénarios de préservation des anciennes valeurs.
- [ ] Actualiser la documentation technique et consigner l'état des sources dans l'annexe des modifications en attente de fabrication.

### Valider et éventuellement fabriquer

- [ ] Exécuter les contrôles pertinents des données, puis les tests du formulaire et de conservation des paramètres.
- [ ] Vérifier la recherche, les listes dépendantes, la remise à non renseigné, les choix historiques, l'enregistrement et le rechargement d'un site sur une base isolée.
- [ ] Exécuter la suite de régression selon la commande de `AGENTS.md`. Employer un environnement approprié existant ; un échec d'accès propre à l'agent ne prouve pas que le `.venv` utilisateur est défectueux.
- [ ] Si une fabrication est demandée ou déjà autorisée, lire toute l'annexe des changements en attente, conserver l'ancien exécutable et fabriquer avec les outils de `interface/`.
- [ ] Vérifier l'identité du JSON embarqué et du JSON validé, puis le démarrage et les listes de l'exécutable déplacé seul, sans Access ni fichier compagnon, sur des données isolées.
- [ ] Après fabrication réussie et validation, retirer uniquement les entrées de l'annexe réellement intégrées. Sans fabrication, conserver l'entrée et annoncer que le `.exe` existant contient encore les anciennes listes.
- [ ] Livrer un bilan avec les effectifs avant/après, les changements utiles, les contrôles et leurs limites, l'état du référentiel et celui de l'exécutable.

## Règles à préserver

- Référentiel statique dans `interface/ressources/base_connaissance.json`, embarqué dans le `.exe` unique ; aucune lecture Access ou connexion Internet à l'exécution.
- Choix des sites conservés dans `GhostRider.db` ; aucune copie des catalogues dans SQLite et aucune réécriture des sites pour les aligner automatiquement sur le nouveau référentiel.
- Relations outil → versions et hébergeur → formules conservées. Numéros de version traités comme texte, sans conversion décimale ni perte des builds.
- Ordre des versions conforme au lecteur actuel : date de publication décroissante, toutes branches confondues, puis numéro décroissant à date égale ; dates absentes à la fin.
- Saisie servant à rechercher une valeur existante, sans création libre ; valeurs non renseignées toujours possibles.
- Préservation des valeurs historiques enregistrées, même retirées du nouveau catalogue. Changer volontairement le parent remet Version ou Formule à non renseignée ; charger un site restaure ses choix.
- Graphie **OwnCloud** dans les libellés et les textes.
- `README.md` réservé à l'utilisateur. Aucune modification des scans ou de leurs règles dans une simple mise à jour des listes.

## Validation du skill

- [ ] Valider sa structure et ses métadonnées avec `quick_validate.py` du skill `skill-creator`.
- [ ] Vérifier le déclenchement sur une demande de mise à jour Access et son absence de déclenchement sur une simple modification d'un site.
- [ ] Essayer le parcours dans une copie isolée du projet avec une source inchangée, puis une source de test comportant des ajouts et retraits cohérents.
- [ ] Essayer une source invalide : doublon, relation orpheline ou champ requis absent ; vérifier que le référentiel actif et les données utilisateur sont conservés.
- [ ] Vérifier le bilan lorsque seules les sources sont actualisées, puis lorsque la fabrication est incluse dans la demande.
- [ ] Vérifier qu'une valeur déjà enregistrée reste consultable après disparition de sa proposition dans le catalogue.
- [ ] Conserver les preuves d'essai sous `_ia/_codex/` et corriger uniquement les difficultés effectivement observées.

## Critères de clôture

Le skill est installé, découvrable et validé. Il permet à un autre agent d'actualiser les quatre listes à partir d'une nouvelle source Access sans recréer la procédure, sans figer les effectifs du premier relevé et sans altérer les choix historiques des sites. Son bilan distingue explicitement une mise à jour des sources d'une livraison fabriquée et validée.
