# Chantier divers

Petites corrections à faire dans une prochaine version et points à trancher, trop courts pour avoir leur propre chantier.

## Sommaire

- [Suite prévue](#suite-prévue)
- [Corrections à faire](#corrections-à-faire)
  - [« ? » seul à la ligne dans le dialogue de restauration](#---seul-à-la-ligne-dans-le-dialogue-de-restauration)
  - [Encart « Grands principes » et bouton de la page Scan BDD](#encart--grands-principes--et-bouton-de-la-page-scan-bdd)
  - [Renommer Scan et Analyse BDD, et déplacer Analyse BDD](#renommer-scan-et-analyse-bdd-et-déplacer-analyse-bdd)
  - [Remplacer le nom ScanPur par Scan fichiers](#remplacer-le-nom-scanpur-par-scan-fichiers)
  - [Passer en version 1.7](#passer-en-version-17)
  - [Refaire les captures des README](#refaire-les-captures-des-readme)
  - [Yeux du fantôme dans la vidéo en portrait](#yeux-du-fantôme-dans-la-vidéo-en-portrait)
- [Points laissés à l’auteur sur les README](#points-laissés-à-lauteur-sur-les-readme)
- [Règles de travail](#règles-de-travail)

## Suite prévue

Décidée par l’auteur le 27 décembre 2026 :

1. Refabriquer `GhostRider-Dev.exe` 1.7 : l’exécutable actuel est antérieur à la recherche de contenus suspects dans les
   bases de données.
2. Essayer en une fois les cinq corrections déjà intégrées et le scan BDD. Relancer d’abord Scan fichiers sur le site de
   test, car les anciens résultats « ScanPur » ne s’affichent plus.
3. Une fois l’essai validé et `GhostRider.exe` 1.7 fabriqué, [refaire les captures](#refaire-les-captures-des-readme), avant la
   publication.
4. Vérifier les [yeux du fantôme](#yeux-du-fantôme-dans-la-vidéo-en-portrait) sur la prochaine vidéo en portrait.

## Corrections à faire

### « ? » seul à la ligne dans le dialogue de restauration

- [ ] À corriger. Noté le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Avancement :** intégré à `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 après des tests internes sans échec. Reste à
l’essayer.

**Où :** page Nettoyages, bloc « Quarantaine locale », bouton **Restaurer le fichier**.

**Constat :** dans « Remettre ce fichier à son emplacement d’origine dans la copie locale ? »,
le « ? » passe seul à la ligne suivante. L’anglais n’est pas concerné : il n’a pas d’espace avant le « ? ».

**Cause :** l’espace placée avant le « ? » est ordinaire et autorise le retour à la ligne.

**Correction proposée :** mettre une espace insécable avant le « ? », de la même façon :

- dans `interface/fenetre.py`, méthode `restaurer_nettoyage` ;
- dans la clé correspondante de `interface/ressources/langues/en.json`, sinon la traduction n’est plus trouvée.

Vérifier en même temps les autres textes français affichés avec une espace avant « ? », « ! », « : » ou « ; ».

**Contrôles :** tests internes des langues, puis affichage du dialogue en français et en anglais.

### Encart « Grands principes » et bouton de la page Scan BDD

- [ ] À essayer. Demandé le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Avancement :** intégré à `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 après des tests internes sans échec. Reste à
l’essayer après la prochaine fabrication.

**Où :** page Scan BDD (en test), présente uniquement dans GhostRider-Dev. Elle s’appelait
[Analyse BDD (en test)](#renommer-scan-et-analyse-bdd-et-déplacer-analyse-bdd).

**Constat :** la page Protection (en test) comporte l’encart avertissement « Grands principes » et un bouton. La page Analyse
BDD (en test) n’avait ni l’un ni l’autre.

**Demande d’origine :** ajouter le même encart et un bouton grisé « Lancer le scan BDD », en attendant que la page fonctionne.

**Changement du 27 décembre 2026 :** le scan BDD fonctionne maintenant. La demande d’origine est donc adaptée :

- l’encart « Grands principes » reste en haut de la page, avec la même présentation que dans Protection. Son texte ne dit
  plus que la fonctionnalité est en préparation : il décrit le scan et la recherche de contenus suspects ;
- le bouton « Lancer le scan BDD » est actif dès qu’une base prête à être scannée est choisie.

Le fonctionnement du scan est décrit dans le [chantier Scan BDD](2026-12-28%20-%20CHANTIER_SCAN_BDD.md). La page Protection ne
change pas : son bouton reste grisé.

**Contrôles :** présentation de l’encart comparée à celle de Protection, puis bouton avec et sans base choisie, en français et
en anglais.

### Renommer Scan et Analyse BDD, et déplacer Analyse BDD

- [ ] À faire. Demandé le 26 décembre 2026.

**Avancement :** intégré à `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 après des tests internes sans échec. Reste à
l’essayer.
Les titres et les textes de `README.md` et de `README_EN.md` sont changés ; leurs
[captures](#refaire-les-captures-des-readme) restent à refaire.

**Où :** menu et titres des pages. « Scan » est commun à GhostRider et à GhostRider-Dev : son nouveau nom apparaîtra
dans les deux. Analyse BDD existe uniquement dans GhostRider-Dev.

**Changements demandés :**

- « Scan » devient « Scan fichiers » ;
- « Analyse BDD (en test) » devient « Scan BDD (en test) » ;
- Scan BDD (en test) passe juste sous Scan fichiers.

| Position | Menu actuel de GhostRider-Dev | Menu prévu |
| --- | --- | --- |
| 1 | Zone fantôme | Zone fantôme |
| 2 | Sites | Sites |
| 3 | Scan | **Scan fichiers** |
| 4 | Diagnostics | **Scan BDD (en test)** |
| 5 | Nettoyages | Diagnostics |
| 6 | Protection (en test) | Nettoyages |
| 7 | Analyse BDD (en test) | Protection (en test) |

Le menu de GhostRider garde ses cinq pages, dans le même ordre.

**Point d’attention :** `interface/fenetre.py` désigne les pages par leur numéro, par exemple `afficher(3)` pour
Diagnostics et `message(4, …)` pour Nettoyages. Avec Scan BDD en quatrième position, ces numéros seraient décalés dans
GhostRider-Dev, mais pas dans GhostRider. Désigner les pages par un nom plutôt que par un numéro, sinon des messages et
des changements de page iraient au mauvais endroit.

**À modifier :**

- `interface/__init__.py` : noms et ordre du menu ;
- `interface/fenetre.py` : titres, ordre de création des pages, numéros de pages, nom de la liste « Site de l’analyse
  BDD » pour les lecteurs d’écran, et textes qui citent l’onglet **Scan** (accueil et confirmation d’un site
  enregistré) ;
- `interface/ressources/langues/en.json` : ces mêmes textes. Traductions validées : « File scan » et
  « DB scan (testing) » ;
- `ressources/tests/test_interface_1.py`, qui ouvre la page par son nom « Scan », et les tests internes qui vérifient
  le menu ou utilisent les numéros de pages ;
- `ressources/DOCUMENTATION_TECHNIQUE.md`, `ressources/tests/FABRICATION_VIDEO.md` et les consignes locales ;
- `README.md`, par l’auteur, puis `README_EN.md` : titre « Scan » et sommaire. Les captures sont
  traitées [à part](#refaire-les-captures-des-readme).

**Contrôles :** tests internes pour les deux éditions, puis essai du menu, des messages et des passages d’une page à
l’autre, en français et en anglais.

### Remplacer le nom ScanPur par Scan fichiers

- [ ] À faire. Demandé le 27 décembre 2026, pendant l’essai de GhostRider-Dev 1.6.1.

**Avancement :** intégré à `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 après des tests internes sans échec. Reste à
l’essayer.
Dans le script de nettoyage, le nom du journal et la mention d’origine disent aussi « Scan fichiers » ; les commandes sont
identiques. Les anciens dossiers `ScanPur` restent intacts : relancer le scan du site de test pour le retrouver dans
Diagnostics et Nettoyages.

**Constat :** la page s’appelle maintenant « Scan fichiers », mais l’ancien nom « ScanPur » ou « Scan pur » reste visible dans
l’interface, les fichiers produits et la documentation. Il ne s’accorde plus non plus avec « Scan BDD ».

**Correction demandée :** remplacer ce nom par « Scan fichiers » partout où l’utilisateur le voit.

| Où | Aujourd’hui | Prévu |
| --- | --- | --- |
| Pages Diagnostics et Nettoyages | « Résultats ScanPur — cochez les fichiers… » | « Résultats de Scan fichiers — cochez les fichiers… » |
| Messages d’erreur sur les classeurs | « Classeur de gestion ScanPur absent. » | « Classeur de gestion de Scan fichiers absent. » |
| Dossier des résultats | `ScanPur` | `Scan fichiers` |
| Rapports | `ScanPur - Rapport Analyse.xlsx` et `.txt` | `Scan fichiers - Rapport Analyse.xlsx` et `.txt` |
| Onglet du classeur | `Scan pur` | `Scan fichiers` |
| Classeur de gestion | `_Fichiers Suspects Gestion ScanPur.xlsx` | `_Fichiers Suspects Gestion Scan fichiers.xlsx` |
| Dossiers des fichiers suspects | `… Arborescence - ScanPur`, `… Cumul - ScanPur` | `… Arborescence - Scan fichiers`, `… Cumul - Scan fichiers` |
| Fichiers IOC, archives et cache | `ScanPur - IOC.json`, etc. | `Scan fichiers - IOC.json`, etc. |
| Script de nettoyage | `ScanPur - Nettoyage.ztxt` | `Scan fichiers - Nettoyage.ztxt` |
| Titre dans ce script | « SÉLECTION NETTOYAGES SCANPUR » | « SÉLECTION NETTOYAGES SCAN FICHIERS » |

En anglais, l’interface dira « File scan ». Les fichiers et les dossiers gardent leur nom français.

**Points d’attention :**

- **Résultats existants.** Avec les nouveaux noms, les diagnostics déjà produits ne seront plus trouvés. Proposition : laisser
  les anciens dossiers intacts et relancer le scan des sites concernés.
- **Les deux éditions.** GhostRider 1.6 et GhostRider-Dev partagent la même zone fantôme. Jusqu’à la publication de la
  nouvelle version, chacune ne verra que ses propres résultats.
- **Espaces dans les noms.** « Scan fichiers » contient une espace, contrairement à « ScanPur ». Vérifier les chemins et les
  commandes du script SSH, et n’utiliser qu’un nom sans espace pour ses délimiteurs internes.
- **Lots de quarantaine en cours.** Vérifier qu’un nettoyage commencé avec l’ancien script peut encore être confirmé et
  restauré.
- Les scans Joomla, LimeSurvey et OwnCloud ne changent pas.

**Noms techniques conservés.** Décidé le 27 décembre 2026 : `scans/ScanPur.py`, qui sert aussi à lancer le mode autonome, les
modules `sp_…` et les noms dans le code ne changent pas. La commande de lancement reste donc la même.

Cette différence de noms doit être documentée, pour que personne ne la prenne pour un oubli :

- dans `ressources/DOCUMENTATION_TECHNIQUE.md`, au début de la partie sur ScanPur : « **Scan fichiers** est le nom affiché
  dans l’interface et dans les fichiers produits. **ScanPur** est son nom technique : programme `scans/ScanPur.py`, modules
  `sp_…` et noms dans le code. Il est conservé volontairement, pour ne pas changer la commande de lancement. » ;
- dans `ressources/MODE_AUTONOME.md`, avant la commande : préciser que `ScanPur.py` lance le même scan que la page Scan
  fichiers et produit les mêmes fichiers ;
- dans les consignes locales : utiliser « Scan fichiers » dans tout texte visible, et « ScanPur » seulement pour les noms
  techniques.

**À modifier :**

- `modules/sp_scan.py` : noms des sorties, onglet et textes du script ;
- `interface/analyses.py`, `blanchiment.py`, `commandes_ssh.py`, `quarantaine.py` et `fenetre.py`, puis `en.json` ;
- `ressources/tests/test_interface_1.py`, son guide et les tests internes ;
- `ressources/MODE_AUTONOME.md`, `ressources/DOCUMENTATION_TECHNIQUE.md` et les consignes locales, avec l’explication des noms
  techniques ci-dessus ;
- `README.md`, par l’auteur, puis `README_EN.md`.

**Contrôles :** explication des noms techniques présente dans les deux documents, recherche de « ScanPur » et « Scan pur »
dans les textes visibles, scan complet, blanchiment, production du
script, confirmation et restauration, en français et en anglais, puis un lancement en mode autonome.

### Passer en version 1.7

- [ ] À faire. Décidé le 27 décembre 2026, avec l’ajout du scan BDD et le nouveau nom des fichiers. La 1.6.1, prévue la
  veille, n’a jamais été publiée.

**Avancement :** intégré à `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 après des tests internes sans échec. Reste à
l’essayer.

**Où :** `interface/__init__.py`, constante `VERSION`, affichée dans le menu et reprise dans les propriétés Windows.

**Point d’attention :** `VERSION_WINDOWS` ajoute toujours deux zéros. Avec trois nombres, elle en donnerait cinq, alors que
Windows en attend quatre. Elle est maintenant complétée jusqu’à quatre nombres : 1.7.0.0.

**À modifier :** `interface/__init__.py`, `ressources/DOCUMENTATION_TECHNIQUE.md` et les consignes locales, qui indiquent
la version 1.6. `ressources/tests/test_interface_1.py` lit déjà correctement ce numéro.

**Contrôles :** version affichée dans le menu et propriétés Windows des deux exécutables.

### Refaire les captures des README

- [ ] À faire avant la publication de la 1.7, avec `GhostRider.exe` 1.7, une fois l’essai validé. Demandé le 26 décembre 2026,
  moment décidé le 27 décembre 2026.

**Constat :** le menu est visible sur les dix captures, qui montrent toutes l’ancien nom « Scan ». Les cinq captures
françaises datent en plus de la version 1.5 et ne montrent pas la liste de choix de la langue.

**À refaire :**

- les cinq captures françaises, dans `ressources/images/` ;
- les cinq captures anglaises, dans `ressources/images/en/`.

Garder les mêmes noms de fichiers, la même largeur et le même site de démonstration, sans donnée personnelle. Les vidéos
publiées et leur vignette ne changent pas.

**Contrôles :** affichage des deux README, nom des pages et version visibles sur chaque capture.

### Yeux du fantôme dans la vidéo en portrait

- [ ] À faire pour la prochaine vidéo. Demandé le 26 décembre 2026, position du regard validée sur une image d’essai.

**Avancement :** `portrait.py` et le guide sont modifiés le 26 décembre 2026. Reste à vérifier sur la prochaine vidéo.

**Constat :** dans les scènes de la vidéo en portrait, le fantôme est placé en bas de l’image. Ses pupilles sont coupées
par le bord et presque invisibles.

**Correction demandée :** remonter les pupilles en haut du blanc des yeux, comme si le fantôme regardait le texte affiché
au-dessus de lui.

**À modifier :** l’outil vidéo local `portrait.py`, fonction `fond`, pour les scènes seulement. Dessiner une variante de
`Fantome.svg` avec les pupilles en (24 ; 26,3) et (40 ; 26,3), au lieu de (26 ; 32) et (42 ; 32). Ne pas changer le titre et
la fin, où les yeux sont entiers, ni `Fantome.svg`, utilisé par l’interface. Indiquer ce choix dans
[FABRICATION_VIDEO.md](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md#version-en-portrait).

La vidéo déjà publiée ne change pas.

**Contrôles :** une image de scène, une image du titre et une image de la fin.

## Points laissés à l’auteur sur les README

Repris du [chantier multilingue](https://github.com/georgie123/GhostRider/blob/master/_archives/2026-12-26%20-%20CHANTIER_MULTILINGUE.md), clôturé le 26 décembre 2026.

- [x] Vérifier que `README.md` décrit bien l’interface livrée. Corrigé le 26 décembre 2026 : les titres « Accueil » et
  « Configurations » sont devenus « Zone fantôme » et « Sites » ; la mention « Répertoire du diagnostic » est reprise de
  l’interface ; la sélection automatique du site, lorsqu’un seul diagnostic est disponible, est décrite.
- [x] Relire `README_EN.md`. Relu le 26 décembre 2026 : libellés conformes à l’interface, deux phrases corrigées.
- [x] Choisir le README affiché en premier sur GitHub. Décidé le 26 décembre 2026 : le français, comme aujourd’hui.
  L’anglais reste accessible par le lien en haut de la page. À revoir si les rapports sont un jour traduits.

## Règles de travail

- Les corrections de l’interface touchent l’exécutable : les regrouper avec la prochaine fabrication, sur `dev`.
- Cocher une correction une fois livrée et validée. Archiver ce fichier quand tout est coché.
