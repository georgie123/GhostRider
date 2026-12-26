# Interface multilingue de GhostRider

**État au 25 décembre 2026 : l’interface et le script SSH de nettoyage sont traduits et testés
dans les sources de `dev`.** Les textes anglais sont validés par l’auteur. `README_EN.md` et ses
captures sont rédigés, et `README.md` renvoie vers la version anglaise. `GhostRider-Dev.exe` 1.6 est validé par l’auteur le 26 décembre 2026, `dev` est repris dans `master` en local et `GhostRider.exe` 1.6 est fabriqué. Le test complet en français a réussi sur `GhostRider.exe` ; celui en anglais est facultatif. Restent la publication et le nettoyage du chantier. Le chantier est
réalisé et testé dans `GhostRider-Dev`, sur l’édition de développement (`dev`), avant
toute reprise dans `master`. Ses maquettes restent locales : elles ne s’affichent pas sur GitHub. L’entrée de la road map du README est retirée depuis le 26 décembre 2026.

## Sommaire

- [Périmètre validé](#périmètre-validé)
- [Mesure des textes](#mesure-des-textes)
- [Textes français servant de clés](#textes-français-servant-de-clés)
- [Autres points à traiter](#autres-points-à-traiter)
- [Solution proposée](#solution-proposée)
- [Scripts SSH et SQL](#scripts-ssh-et-sql)
- [README en anglais](#readme-en-anglais)
- [Tâches](#tâches)
- [Modifications par fichier](#modifications-par-fichier)
- [Critères de recette](#critères-de-recette)
- [Décisions](#décisions)

## Périmètre validé

| Inclus | Exclu, reste en français |
|---|---|
| Interface graphique, en français (par défaut) et en anglais | Rapports, classeurs Excel et journal du scan |
| Choix de la langue dans le menu, appliqué aussitôt (demande de l’auteur du 25 décembre 2026) | Moteur ScanPur et ses messages, hors script de nettoyage |
| README en anglais, avec ses captures | `ressources/MODE_AUTONOME.md` et `ressources/DOCUMENTATION_TECHNIQUE.md` |
| Structure permettant d’ajouter d’autres langues | Scans autonomes Joomla, LimeSurvey et OwnCloud |
| Instructions, commentaires, messages et questions des scripts SSH et SQL produits par l’interface | Commandes de ces scripts, noms des fichiers et dossiers, y compris sur le serveur |
| Retour au français pour un texte non traduit | Scripts SSH et SQL produits par le mode autonome |

Conséquence acceptée : une interface en anglais affiche encore en français les
catégories du rapport, les messages du scan et les erreurs venant du moteur.

## Mesure des textes

Relevé par analyse syntaxique du code de `master` (`8b08ec2`). Il ignore les
commentaires, la documentation interne et la plupart des chaînes techniques.
Le tri est automatique : prendre ces nombres comme des ordres de grandeur.

| Partie | Textes relevés | Mots | Dans le périmètre |
|---|---:|---:|---|
| `interface/` | 332, dont 268 distincts | 1 630 (textes distincts) | Oui |
| `modules/sp_scan.py` et `sp_params.py` | 212 | 1 640 | Non |
| Scans Joomla, LimeSurvey et OwnCloud | 797 | 8 160 | Non |
| Analyses BDD (`scans/BDD/`) | 730 | 3 600 | Non |

Une trentaine des 268 textes distincts de l’interface sont techniques (noms de fichiers,
SQL, valeurs enregistrées). Il reste **environ 240 textes à traduire**.

| Fichier de l’interface | Textes relevés | Contenu principal |
|---|---:|---|
| `fenetre.py` | 197 | Pages, boutons, dialogues, confirmations |
| `stockage.py` | 41 | Erreurs de saisie et de base SQLite |
| `analyses.py` | 27 | États des classeurs, date du scan |
| `tableaux.py` | 19 | Pagination, cases à cocher |
| `quarantaine.py` | 17 | Erreurs sur les lots et la quarantaine |
| `blanchiment.py` | 12 | Erreurs de copie |
| `commandes_ssh.py` | 9 | Erreurs de production du script |
| `lanceur.py` | 4 | Interface déjà ouverte, base indisponible |
| `base_connaissance.py` | 3 | Erreurs internes du référentiel |
| `listes_recherche.py` | 2 | Aucun résultat, valeur historique |
| `composants.py` | 1 | Chemin de stockage |

Un second relevé, sur la version 1.5 avant sa fusion (`eb468b5`), compte également
268 textes distincts. Les noms des pages y sont déplacés dans
`interface/__init__.py`. La version 1.5 est depuis fusionnée dans `dev` (`7ed6c65`).

Relevé refait au début du chantier sur `63dd82b`, avec un filtre un peu plus large :
352 textes, dont 284 distincts. L’ordre de grandeur ne change pas. Les textes servant de clés,
listés ci-dessous, sont toujours présents. Les outils de relevé et de comparaison
restent locaux.

## Textes français servant de clés

Ces textes sont comparés, relus ou enregistrés par le code. Les traduire à la
source provoquerait une panne ou une perte de compatibilité avec les données
existantes. Traduire uniquement leur affichage.

### Résultats du scan

| Texte | Emplacement | Effet d’une traduction à la source |
|---|---|---|
| `Fichier suspect`, `Chemin destination blanchiment` | `COLONNES` dans [analyses.py](interface/analyses.py), écrit par `sp_scan.py` | Classeur de gestion refusé à la lecture et à la mise à jour après copie |
| `Type`, `Catégorie`, `Chemin` | `COLONNES_RAPPORT` dans [analyses.py](interface/analyses.py), écrit par `sp_scan.py` | Rapport refusé à la lecture |
| `Chemin destination blanchiment` | `_creer_vue_resultats` dans [fenetre.py](interface/fenetre.py) | Colonne à masquer introuvable, page Nettoyages en erreur |
| `RAPPORT DE SCANPUR - ` | `lire_date_scan` dans [analyses.py](interface/analyses.py) | Date du scan indisponible |

### Fichiers et dossiers

| Texte | Emplacement | Effet d’une traduction à la source |
|---|---|---|
| ` - Diagnostics` | `analyses.py`, `stockage.py`, `sp_scan.py` | Résultats existants introuvables |
| `ScanPur - Rapport Analyse`, `_Fichiers Suspects Gestion ScanPur.xlsx` | `analyses.py`, `sp_scan.py` | Rapports introuvables |
| `_Fichiers Suspects Arborescence - ScanPur` | `blanchiment.py`, `sp_scan.py` | Copie au blanchiment impossible |
| `ScanPur - Nettoyage.ztxt` | `quarantaine.py`, `sp_scan.py` | Nom du script différent de celui documenté |
| `_Quarantaine GhostRider`, `Site ` suivi de l’identifiant | `quarantaine.py` | Fichiers déjà en quarantaine introuvables |

### Base SQLite

| Texte | Emplacement | Effet d’une traduction à la source |
|---|---|---|
| `Inconnu`, `Inconnue` | `stockage.py`, `fenetre.py` | Valeurs par défaut affichées comme de vrais choix |
| `attente`, `application`, `confirme`, `annule` | `stockage.py`, `quarantaine.py`, `fenetre.py` | Lots de nettoyage refusés ou perdus de vue |
| `Une seule zone fantôme est permise.` | Déclencheur SQL créé par `stockage.py` | Sans effet sur les bases existantes : le message y est déjà enregistré |

### Libellés comparés dans l’interface

**Corrigé.** `produire_scripts` comparait le texte du bouton choisi à `Ouvrir le dossier`.
Traduit, ce bouton n’aurait plus rien ouvert, sans message d’erreur. `BilanCommandes` compare
désormais le bouton lui-même, dans `ouverture_demandee`.

### Script SSH

`blocNettoyageAColler` dans [sp_scan.py](modules/sp_scan.py) adapte le script
en recherchant des phrases françaises exactes, puis demande de saisir
`CONFIRMER`. Traduire ces phrases sans revoir leur recherche laisserait dans le
script des consignes inadaptées ou la question sans lecture du terminal. Voir
[Scripts SSH et SQL](#scripts-ssh-et-sql).

## Autres points à traiter

- **Phrases assemblées.** Les phrases découpées ou contenant un morceau de
  français variable, comme `Cocher` ou `Décocher`, sont désormais entières, avec
  des emplacements nommés. Restent un libellé ou une phrase simplement suivis
  ou précédés d’une valeur : les convertir en les passant par `t()`, à l’étape 4.
- **Pluriels.** Les textes utilisent « fichier(s) ». Conserver ce principe
  en anglais (`file(s)`) évite de gérer les règles de pluriel.
- **Balises.** Certaines confirmations contiennent `<b>` et citent un nom de
  page. La traduction doit garder les balises et le nom affiché dans le menu.
- **Dates.** `lire_date_scan` utilise des mois français et le format
  « 14h05 ». Prévoir les mois et le format de chaque langue.
- **Accessibilité.** Traduire aussi les infobulles et les noms lus par les
  lecteurs d’écran (`setAccessibleName`).
- **Largeurs.** La colonne des cases à cocher est fixée à 85 px
  et le menu à 235 px. Contrôler aussi les boutons et la fenêtre à sa taille
  minimale, 820 × 600.
- **Textes de Qt et de Windows.** Aucune traduction Qt n’est chargée
  actuellement. Le choix d’un dossier et les erreurs de Windows suivent la
  langue du système. Les textes propres à Qt demandent son fichier de langue.
- **Erreurs du moteur.** `verifier_scan` affiche des erreurs de `sp_params.py`
  et `sp_scan.py`. Elles restent en français dans le périmètre actuel.
- **Base de connaissance.** Les noms d’outils, d’hébergeurs et de formules
  sont des données enregistrées. Ne pas les traduire.

## Solution proposée

**Textes.** Une fonction `t()` dans un nouveau module `interface/langues.py`
reçoit le texte français et renvoie sa traduction. Le français reste dans le
code et sert de clé. Un texte absent du fichier de langue s’affiche donc en
français. Exemple :

```python
t('{nombre} fichier(s) déplacé(s) dans la quarantaine locale.', nombre=3)
```

**Fichiers de langue.** Un fichier JSON par langue, par exemple
`interface/ressources/langues/en.json`. Le répertoire `ressources` est déjà
embarqué en entier dans l’exécutable. Le français n’a pas besoin de fichier.

**Préférence.** Un fichier `interface.json` dans `%LOCALAPPDATA%\GhostRider\`,
hors de la base SQLite. Les deux éditions partagent ce choix. Un fichier
absent, illisible ou contenant une langue inconnue donne le français.

**Chargement.** `lanceur.py` charge la langue avant de créer la moindre
fenêtre, y compris le message « Interface déjà ouverte ». Le processus qui
exécute le scan n’est pas concerné.

**En-têtes des tableaux.** `COLONNES` et `COLONNES_RAPPORT` restent en
français. Seule la méthode `headerData` de `tableaux.py` traduit l’affichage.
La lecture, la mise à jour des classeurs et la colonne masquée ne changent pas.

**Sélecteur.** Une liste « Français / English » en bas du menu. Le choix
s’applique aussitôt : le contenu de la fenêtre est recréé, sans perdre la page, les sélections,
les saisies ni le journal. La liste est désactivée pendant un scan ou une copie.

### Aperçu de l’interface en anglais

Ces images sont les maquettes préparées avant la traduction de
GhostRider. Les textes suivent le [vocabulaire validé](#décisions).
Le nom du site et les chemins sont des données : ils ne sont pas traduits.

**Zone fantôme, avec le choix de la langue en bas du menu :**

<p align="center">
  <img src="ressources/images/chantier-multilingue/apercu-interface-ghost-zone-en.png" alt="Maquette de la page Zone fantôme en anglais, avec la liste English en bas du menu" width="800">
</p>

**Nettoyages :**

<p align="center">
  <img src="ressources/images/chantier-multilingue/apercu-interface-cleanups-en.png" alt="Maquette de la page Nettoyages en anglais, avec un fichier coché" width="800">
</p>

## Scripts SSH et SQL

Le script s’exécute sur le vrai serveur : l’utilisateur doit comprendre ce qu’il
valide. Les textes qui lui sont destinés suivent la langue de l’interface.

**Script SSH de nettoyage.** Une quarantaine de lignes sont concernées :

| Élément | Français | Anglais proposé |
|---|---|---|
| Question finale | Tapez CONFIRMER pour déplacer ces éléments en quarantaine : | Type CONFIRM to move these items to quarantine: |
| Mot à saisir | `CONFIRMER` | `CONFIRM` |
| Simulation | SERA DÉPLACÉ EN QUARANTAINE | WILL BE MOVED TO QUARANTINE |
| Échec | ÉCHEC | FAILED |
| Autres textes | Instructions, commentaires, résumé | À traduire dans `en.json` |

- **Même script, autres textes.** Les commandes, contrôles et chemins restent
  identiques. Le dossier `Quarantaine Ghostrider` et son journal gardent leur
  nom sur le serveur. Les lignes du journal suivent la langue du script.
- **Où traduire.** `blocNettoyageAColler` reçoit de l’interface une fonction de
  traduction facultative. Sans elle, le moteur produit le texte français
  actuel : le mode autonome ne change pas et le moteur ne dépend pas de
  l’interface.
- **Quand traduire.** Traduire le gabarit avant d’y insérer la liste des
  fichiers. Une traduction du script terminé pourrait modifier un nom de
  fichier contenant l’une des phrases recherchées.
- **Mot de confirmation.** Traduire ensemble la question et la comparaison
  avec la réponse. Une différence rendrait la confirmation impossible.
- **Caractères Bash.** Une traduction ne doit pas ajouter de guillemet, `$`,
  accent grave, barre oblique inverse ou retour à la ligne. L’apostrophe est
  interdite dans les textes placés entre apostrophes.
- **Lots en attente.** Le script est enregistré dans la base à sa production.
  Il garde donc sa langue d’origine si l’utilisateur change ensuite de langue.

**Scripts SQL.** L’interface n’en produit pas encore : la page Analyse BDD est en
test. Lorsqu’elle en produira, leurs commentaires et messages suivront la même
règle. Ne jamais traduire les requêtes, les noms de tables ou de champs ni les
valeurs. Une traduction placée dans un commentaire `--` tient sur une seule
ligne ; dans un commentaire `/* */`, elle ne contient pas `*/`.

## README en anglais

**Format proposé : un fichier par langue.** `README.md` reste la version
française, affichée par défaut sur GitHub. Un nouveau fichier `README_EN.md`,
à la racine, contient la version anglaise. Réunir les deux langues dans un seul
fichier doublerait sa longueur et compliquerait son sommaire.

- **Passage d’une langue à l’autre.** Ajouter la ligne « Français · English »
  sous le titre des deux fichiers.
- **Volume.** Le README actuel compte environ 1 500 mots et cinq captures
  d’écran.
- **Captures.** Faites dans `ressources/images/en/` avec `capturer_readme_en.py`, un outil local, depuis
  l’édition principale et à la même échelle que les françaises, qui sont conservées. Le site de
  démonstration est le même, avec des noms anglais (`_Test site`, `_Phantom zone`).
- **Vocabulaire.** Employer exactement les libellés de `en.json` pour les
  pages et les boutons.
- **Éléments restés en français.** Signaler que les rapports et le journal du
  scan sont en français. Indiquer « in French » à côté des liens vers la
  documentation non traduite.
- **Road map.** Renvoyer à celle de `README.md`, qui reste la référence unique,
  sans la recopier.
- **Écarts avec le README français.** Le paragraphe des détails d’un site est corrigé dans
  `README.md` avec l’accord de l’auteur. Restent à sa main : les titres « Accueil » et
  « Configurations », qui désignent les pages Zone fantôme et Sites, la mention « Répertoire des
  diagnostics » (affichée « Répertoire du diagnostic ») et la sélection automatique du site
  lorsqu’un seul diagnostic est disponible.
- **Publication.** `README_EN.md` annonce le choix de la langue : ne le reprendre dans `master`
  qu’avec l’exécutable qui le contient.
- **Mises à jour.** Toute modification de fond du README français doit être
  reportée dans la version anglaise.

### Aperçu sur GitHub

Ces images sont des maquettes, et non des captures de GitHub. Les textes anglais
sont provisoires et suivent le [vocabulaire validé](#décisions).

**`README.md`, affiché à l’accueil du dépôt :**

<p align="center">
  <img src="ressources/images/chantier-multilingue/apercu-readme-fr.png" alt="Maquette du début du README français, avec le lien English sous le titre" width="800">
</p>

**`README_EN.md`, ouvert par le lien « English » :**

<p align="center">
  <img src="ressources/images/chantier-multilingue/apercu-readme-en.png" alt="Maquette du début du README anglais, avec le lien Français sous le titre" width="800">
</p>

## Tâches

### 1. Préparer

- [x] Attendre la fin du chantier de stabilisation 1.5 et partir de `dev` à jour.
  Fait le 25 décembre 2026 : `dev` et `master` sont au même commit, `7ed6c65`.
- [x] Refaire le relevé des textes et vérifier les tableaux de clés.
- [x] Valider le [vocabulaire anglais](#décisions) avec l’auteur.
- [x] Lancer la suite de tests et conserver son résultat comme référence.
  290 tests en profil `dev`, avec `interface/.buildenv` du répertoire principal.
  Les 13 erreurs sont les mêmes avant et après l’étape 2. Deux venaient de fichiers
  témoins manquants, ajoutés depuis. Les 11 autres demandent les configurations
  locales `configs/*_Config.py`, absentes de `GhostRider-Dev`.

### 2. Supprimer les dépendances aux libellés

- [x] Remplacer la comparaison avec `Ouvrir le dossier` par celle du bouton.
- [x] Transformer les phrases assemblées en phrases entières.
- [x] Vérifier que l’interface française est inchangée. Les textes d’un parcours
  complet et le script SSH sont identiques avant et après. Cette étape peut être
  livrée seule.

### 3. Installer le mécanisme

- [x] Créer `interface/langues.py` : lecture des langues, fonction `t()`,
  lecture et enregistrement de la préférence.
- [x] Charger la langue dans `lanceur.py`.
- [x] Ajouter le sélecteur dans le menu.
- [x] Charger la traduction des textes de Qt.
- [x] Appliquer le changement de langue sans relancer l’interface.
- [x] Vérifier sa présence dans l’exécutable, à la fabrication.

### 4. Faire passer les textes par `t()`

- [x] `tableaux.py`, `listes_recherche.py` et `composants.py`.
- [x] `fenetre.py`, page par page, puis ses dialogues.
- [x] `analyses.py`, dont la date du scan.
- [x] `stockage.py`, `blanchiment.py`, `quarantaine.py`, `commandes_ssh.py`
  et `lanceur.py`.
- [x] Traduire l’affichage au moment où il est construit. Une constante de
  module comme `TEXTE_CONFIRMATION` serait sinon évaluée trop tôt.

### 5. Traduire

- [x] Rédiger `en.json`.
- [x] Traduire les textes du script SSH, mot de confirmation compris, selon les
  règles de la section [Scripts SSH et SQL](#scripts-ssh-et-sql).
- [x] Faire relire les textes sensibles : blanchiment, confirmation du
  nettoyage SSH, annulation d’un lot et restauration. Validés par l’auteur le 25 décembre 2026.
- [ ] Vérifier avec l’auteur que le README français décrit bien l’interface
  livrée. Voir les écarts relevés dans [README en anglais](#readme-en-anglais).
- [x] Rédiger `README_EN.md` une fois `en.json` validé.
- [x] Produire les cinq captures en anglais.
- [x] Ajouter « Français · English » sous le titre de `README.md`, avec l’accord de l’auteur.

### 6. Tester

Tests internes dans `test_langues.py`. Le script anglais est exécuté dans Git Bash sur un
dossier temporaire, avec un fichier de réponse à la place du terminal ; il n’a pas été essayé
sur un vrai serveur. Les captures de contrôle sont rendues hors écran. La suite de 310 tests
compte les 11 erreurs de la référence, dues aux configurations locales absentes, et 23 erreurs des
tests du scénario utilisateur `test_interface_1.py`, sans rapport avec les langues.

- [x] Ajouter un test interne contrôlant que chaque texte passé à
  `t()` existe dans `en.json`, sans entrée inutilisée, avec les mêmes
  emplacements et les mêmes balises.
- [x] Tester une préférence absente, illisible et inconnue.
- [x] En anglais, tester sur des résultats existants la lecture des
  classeurs, le blanchiment, la production du script et la quarantaine.
- [x] Comparer les scripts SSH français et anglais produits pour les mêmes
  fichiers : seuls les textes et le mot de confirmation diffèrent.
- [x] Vérifier que le script français est identique à celui d’avant le
  chantier, hors date et identifiant générés, dans l’interface et en mode
  autonome.
- [x] Exécuter le script anglais sur un dossier de test local : simulation,
  refus, confirmation avec `CONFIRM`, noms avec espaces et apostrophes, fichier
  dont le nom contient une phrase du script.
- [x] Produire un lot en français, passer en anglais, puis rouvrir et confirmer
  ce lot.
- [x] Isoler la préférence dans les tests existants, en la lisant à côté de la base du test : 19 fichiers de
  tests internes et `ressources/tests/test_interface_1.py` contiennent des
  libellés français. Le scénario utilisateur doit s’exécuter en français.
- [x] Changer de langue dans les deux sens sans relancer l’interface ni perdre les sélections,
  les saisies, les messages et le journal.
- [x] Contrôler visuellement les sept pages de GhostRider-Dev dans les deux
  langues.
- [x] Contrôler l’affichage des deux README sur GitHub : sommaires, liens et
  captures.
- [x] Faire valider les tests sur `dev` par l’auteur avant la reprise dans
  `master`.

### 7. Documenter et livrer

- [x] Mettre à jour `ressources/DOCUMENTATION_TECHNIQUE.md`, dont l’annexe des
  modifications en attente de fabrication. `ressources/tests/README.md` ne change pas :
  aucun scénario utilisateur n’est modifié.
- [x] Ajouter dans les consignes locales, dans les deux répertoires, l’obligation de passer tout nouveau texte de
  l’interface par `t()` et de tenir les deux README en cohérence.
  Adapter aussi la règle demandant un script de nettoyage à l’identique : elle
  s’applique désormais au français et aux commandes.
- [x] Fabriquer `GhostRider-Dev.exe` 1.6, avec l’accord de l’auteur. Contrôles réussis.
- [x] Fabriquer `GhostRider.exe` après la validation du test de `dev` et la fusion avec `master`.
- [x] Retirer l’entrée de la road map du README.
- [ ] Supprimer les maquettes de `ressources/images/chantier-multilingue/`.
- [ ] Retirer des consignes locales, dans les deux répertoires, la règle
  imposant de mettre à jour ce chantier.

## Modifications par fichier

| Fichier | Modification |
|---|---|
| `interface/langues.py` | **Nouveau.** Fonction `t()`, langues disponibles et préférence |
| `interface/ressources/langues/en.json` | **Nouveau.** Traductions anglaises |
| `interface/lanceur.py` | Charger la langue au démarrage, traduire les deux messages |
| `interface/fenetre.py` | Textes par `t()`, sélecteur, changement immédiat, `TEXTE_CONFIRMATION` traduit à l’affichage |
| `interface/tableaux.py` | En-têtes traduits dans `headerData`, largeur de la colonne des cases, conservation du tri, des pages et des cases |
| `interface/analyses.py` | Messages et date traduits ; colonnes, noms de fichiers et en-tête du rapport inchangés |
| `interface/stockage.py` | Erreurs traduites ; schéma, déclencheur et valeurs enregistrées inchangés |
| `interface/quarantaine.py` | Erreurs traduites ; noms de dossiers et états des lots inchangés |
| `interface/blanchiment.py` | Erreurs traduites ; noms de fichiers inchangés |
| `interface/commandes_ssh.py` | Erreurs traduites ; transmettre la traduction à `blocNettoyageAColler` |
| `modules/sp_scan.py` | Traduction facultative dans `blocNettoyageAColler` et `genererScriptSSH` ; résultat français inchangé |
| `interface/listes_recherche.py`, `composants.py` | Infobulles traduites ; textes de Qt et liste de langue insensible à la molette dans `composants.py` |
| `interface/base_connaissance.py` | Aucune modification nécessaire : erreurs internes |
| `interface/__init__.py` | Aucune : les noms de pages de la 1.5 restent en français et sont traduits dans le menu. Ce fichier est aussi exécuté par la fabrication |
| `interface/GhostRider.spec` | Aucune prévue, sauf si la traduction de Qt manque dans l’exécutable |
| `README_EN.md` | **Nouveau.** Version anglaise du README |
| `README.md` | Lien vers la version anglaise, avec l’accord de l’auteur |
| `ressources/images/en/` | **Nouveau.** Cinq captures de l’interface en anglais |
| Autres fichiers de `modules/`, `scans/` et `configs/` | Aucune |

## Critères de recette

- En français, l’interface affiche les mêmes textes qu’avant le chantier.
- En anglais, seuls les éléments exclus du périmètre restent en français.
- Un site, un diagnostic ou un lot créé dans une langue s’utilise dans l’autre.
- Le script de nettoyage exécute les mêmes commandes dans les deux langues.
  Seuls changent ses textes et le mot de confirmation.
- Le mode autonome produit les mêmes scripts qu’avant le chantier.
- La base SQLite n’est pas modifiée par le choix de la langue.
- Aucun texte n’est tronqué à la taille minimale de la fenêtre.
- L’exécutable reste un fichier unique et fonctionne sans fichier compagnon.
- Les deux README décrivent les mêmes fonctions et renvoient l’un à l’autre.

## Décisions

**Vocabulaire anglais.** Validé par l’auteur le 25 décembre 2026 :

| Français | Anglais |
|---|---|
| Zone fantôme | Phantom zone (nom anglais de la prison de Superman, choisi le 25 décembre 2026 à la place de « Ghost zone ») |
| Blanchir / blanchiment | Whitelist / whitelisting |
| Nettoyages | Cleanups |
| Lot de nettoyage | Cleanup batch |
| Quarantaine locale | Local quarantine |
| Fichiers infectieux | Infected files |

**Relecture anglaise.** L’auteur a validé les textes de l’interface et du script SSH. `README_EN.md`
reste à relire.

**README affiché par défaut, à décider.** Garder le français, comme proposé, ou présenter
l’anglais en premier aux visiteurs de GitHub.
