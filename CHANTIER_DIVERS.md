# Chantier divers

Petites corrections à faire dans une prochaine version et points à trancher, trop courts pour avoir leur propre chantier.

## Sommaire

- [Corrections à faire](#corrections-à-faire)
  - [« ? » seul à la ligne dans le dialogue de restauration](#---seul-à-la-ligne-dans-le-dialogue-de-restauration)
  - [Encart « Grands principes » et bouton grisé dans Analyse BDD](#encart--grands-principes--et-bouton-grisé-dans-analyse-bdd)
  - [Renommer Scan et Analyse BDD, et déplacer Analyse BDD](#renommer-scan-et-analyse-bdd-et-déplacer-analyse-bdd)
  - [Passer en version 1.6.1](#passer-en-version-161)
  - [Refaire les captures des README](#refaire-les-captures-des-readme)
- [Points laissés à l’auteur sur les README](#points-laissés-à-lauteur-sur-les-readme)
- [Règles de travail](#règles-de-travail)

## Corrections à faire

### « ? » seul à la ligne dans le dialogue de restauration

- [ ] À corriger. Noté le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Où :** page Nettoyages, bloc « Quarantaine locale », bouton **Restaurer le fichier**.

**Constat :** dans « Remettre ce fichier à son emplacement d’origine dans la copie locale ? »,
le « ? » passe seul à la ligne suivante. L’anglais n’est pas concerné : il n’a pas d’espace avant le « ? ».

**Cause :** l’espace placée avant le « ? » est ordinaire et autorise le retour à la ligne.

**Correction proposée :** mettre une espace insécable avant le « ? », de la même façon :

- dans `interface/fenetre.py`, méthode `restaurer_nettoyage` ;
- dans la clé correspondante de `interface/ressources/langues/en.json`, sinon la traduction n’est plus trouvée.

Vérifier en même temps les autres textes français affichés avec une espace avant « ? », « ! », « : » ou « ; ».

**Contrôles :** tests internes des langues, puis affichage du dialogue en français et en anglais.

### Encart « Grands principes » et bouton grisé dans Analyse BDD

- [ ] À faire. Demandé le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Où :** page Analyse BDD (en test), présente uniquement dans GhostRider-Dev. Elle sera
[renommée « Scan BDD (en test) »](#renommer-scan-et-analyse-bdd-et-déplacer-analyse-bdd).

**Constat :** la page Protection (en test) comporte l’encart avertissement « Grands principes » et un bouton grisé,
« Produire le fichier de protection ». La page Analyse BDD (en test), elle aussi en préparation, n’a ni l’un ni l’autre.

**Correction proposée :** aligner Analyse BDD sur Protection, avec la même présentation :

- l’encart « Grands principes » en haut de la page, au-dessus du bloc « Site à analyser ». Texte validé :
  « Cette fonctionnalité est en cours de préparation. L’analyse de la base de données est désactivée dans l’attente de
  sa réalisation. Aucune analyse ni modification de base de données n’est effectuée automatiquement. » ;
- un bouton grisé sous la liste des sites, avec l’infobulle « Fonctionnalité en cours de préparation. ». Libellé
  validé : « Lancer le scan BDD ». Il reste toujours désactivé et ne lance aucun traitement.

Le titre du bloc, la liste des sites et la page Protection ne changent pas.

**À modifier :**

- `interface/fenetre.py` : méthode `_analyse_bdd`, en réutilisant `encart_avertissement`, et `actualiser_actions` pour
  garder le bouton désactivé ;
- `interface/ressources/langues/en.json` : traductions du texte de l’encart et du bouton ; le titre de l’encart et
  l’infobulle sont déjà traduits ;
- le test interne qui vérifie aujourd’hui l’absence de bouton dans cette page ;
- `ressources/DOCUMENTATION_TECHNIQUE.md` et les consignes locales, qui décrivent une page sans bouton.

**Contrôles :** tests internes, puis comparaison des deux pages en français et en anglais.

### Renommer Scan et Analyse BDD, et déplacer Analyse BDD

- [ ] À faire. Demandé le 26 décembre 2026.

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

### Passer en version 1.6.1

- [ ] À faire. Décidé le 26 décembre 2026 : ce sont de petites modifications, et la 1.6 est déjà publiée.

**Où :** `interface/__init__.py`, constante `VERSION`, affichée dans le menu et reprise dans les propriétés Windows.

**Point d’attention :** `VERSION_WINDOWS` ajoute toujours deux zéros. Avec 1.6.1, elle donnerait cinq nombres, alors que
Windows en attend quatre. La compléter jusqu’à quatre nombres : 1.6.1.0.

**À modifier :** `interface/__init__.py`, `ressources/DOCUMENTATION_TECHNIQUE.md` et les consignes locales, qui indiquent
la version 1.6. `ressources/tests/test_interface_1.py` lit déjà correctement un numéro comme 1.6.1.0.

**Contrôles :** version affichée dans le menu et propriétés Windows des deux exécutables.

### Refaire les captures des README

- [ ] À faire après la validation des corrections de l’interface. Demandé le 26 décembre 2026.

**Constat :** le menu est visible sur les dix captures, qui montrent toutes l’ancien nom « Scan ». Les cinq captures
françaises datent en plus de la version 1.5 et ne montrent pas la liste de choix de la langue.

**À refaire :**

- les cinq captures françaises, dans `ressources/images/` ;
- les cinq captures anglaises, dans `ressources/images/en/`.

Garder les mêmes noms de fichiers, la même largeur et le même site de démonstration, sans donnée personnelle. Les vidéos
publiées et leur vignette ne changent pas.

**Contrôles :** affichage des deux README, nom des pages et version visibles sur chaque capture.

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
