# Chantier des corrections de la version 1.7

Cinq corrections relevées le 28 décembre 2026, pendant le test complet filmé de `GhostRider-Dev.exe` 1.7.

**État : validé par l’auteur le 28 décembre 2026, avec les propositions décrites. Les cinq
corrections sont intégrées à `GhostRider-Dev.exe` et validées par l’auteur. Restent les
[points repris des chantiers archivés](#points-repris-des-chantiers-archivés).**

## Sommaire

- [Résultat du test complet](#résultat-du-test-complet)
- [Corrections à faire](#corrections-à-faire)
  - [Adresses notées par Joomla](#adresses-notées-par-joomla)
  - [Filtres antispam pris pour du spam](#filtres-antispam-pris-pour-du-spam)
  - [Extraits coupés](#extraits-coupés)
  - [Scan BDD absent de Parcours](#scan-bdd-absent-de-parcours)
  - [Bouton rouge désactivé](#bouton-rouge-désactivé)
- [Décisions prises](#décisions-prises)
- [Points repris des chantiers archivés](#points-repris-des-chantiers-archivés)
- [Documents et tests à mettre à jour](#documents-et-tests-à-mettre-à-jour)
- [Critères de recette](#critères-de-recette)

## Résultat du test complet

Le test est allé jusqu’au bout, sans erreur :

- Scan fichiers : 5 fichiers suspects, dont 3 blanchis et 2 mis en quarantaine puis restaurés dans la copie locale ;
- Scan BDD : 141 tables listées, puis recherche dans tout leur contenu en 70 secondes environ. Une table compte à elle
  seule plus de 800 000 enregistrements ;
- les 13 contenus fictifs placés dans la base de test sont tous trouvés ;
- 45 autres contenus sont signalés, presque tous à tort.

## Corrections à faire

### Adresses notées par Joomla

- [x] Développé et testé le 28 décembre 2026. Intégré à `GhostRider-Dev.exe`, essayé et validé par l’auteur.

**Constat :** 41 des 45 autres alertes viennent de la table `j4_redirect_links`, dont 23 de force « Forte ». Elles passent
avant de vrais problèmes.

**Cause :** Joomla y note les adresses demandées par les visiteurs et introuvables sur le site. Les robots y laissent leurs
tentatives d’attaque. Dans les exemples regardés, le code signalé fait partie de l’adresse demandée : il montre une tentative,
pas une infection.

**Correction proposée :**

- dans une table dont le nom finit par `_redirect_links`, une alerte du champ `old_url` ou `referer` reçoit la force
  « Faible ». Ces deux champs sont remplis par les visiteurs ;
- le champ `new_url`, qui contient la destination choisie sur le site, garde la force normale ;
- l’alerte reste affichée et enregistrée, avec cette explication : « Adresse demandée par un visiteur et notée par Joomla.
  Il s’agit le plus souvent d’une tentative d’attaque, pas d’une infection. » ;
- l’explication s’affiche au survol de la force et figure dans une nouvelle colonne « Explication », à la fin de la feuille
  « Contenus suspects ».

**Points d’attention :**

- Au plus 500 alertes par table et par famille sont enregistrées. Compter à part les alertes affaiblies, sinon elles
  pourraient prendre la place d’une alerte du champ `new_url`.
- Un fichier Excel déjà produit, sans la colonne « Explication », doit rester lisible.
- La règle dépend du nom de la table et du champ, jamais du préfixe `j4_`.

**À modifier :** `interface/recherche_bdd.py` et `en.json`.

### Filtres antispam pris pour du spam

- [x] Développé et testé le 28 décembre 2026. Intégré à `GhostRider-Dev.exe`, essayé et validé par l’auteur.

**Constat :** 3 alertes « Forte » viennent de la table `j4_fabrik_elements`. Le contenu signalé est une liste de mots
interdits dans un formulaire, écrite sous la forme `.*crypto.*|.*bitcoin.*|…`. Le site est donc signalé parce qu’il se protège.

**Correction proposée :** ne pas tenir compte d’un mot de spam, ni de la signature « we have hacked », lorsqu’il est placé
dans une telle liste, entre `.*` et `.*` et séparé des autres par `|`. La règle vaut pour toutes les tables.

**Point d’attention :** seul le mot placé dans la liste est ignoré. Le même mot écrit ailleurs dans le même champ, ou tout
autre fragment suspect, reste signalé. Une liste de mots ne doit pas permettre de cacher une infection.

**À modifier :** `interface/fragments_bdd.py`.

La dernière alerte, dans `j4_overrider`, cite `$_REQUEST` dans un texte d’aide. Elle reste signalée : une seule alerte se
relit facilement.

### Extraits coupés

- [x] Développé et testé le 28 décembre 2026. Intégré à `GhostRider-Dev.exe`, essayé et validé par l’auteur.

**Constat :** dans le tableau « Contenus suspects », l’extrait est la dernière colonne. Il sort de l’écran : il faut défiler
vers la droite pour lire l’information la plus utile.

**Correction proposée :**

- la colonne « Extrait » occupe toute la largeur restante ;
- son texte va à la ligne, sur trois lignes au plus. Les lignes de ce tableau sont donc plus hautes ;
- le texte complet reste affiché au survol ;
- le défilement horizontal ne revient que si la fenêtre est trop étroite.

Le tableau « Tables de la base » et ceux des autres pages ne changent pas. L’extrait reste affiché comme du texte, jamais
interprété.

**À modifier :** `interface/tableaux.py` et `interface/fenetre.py`.

### Scan BDD absent de Parcours

- [x] Développé et testé le 28 décembre 2026. Intégré à `GhostRider-Dev.exe`, essayé et validé par l’auteur.

**Constat :** dans la page Zone fantôme, l’encart « Parcours » présente les étapes, mais pas Scan BDD.

**Correction proposée,** seulement dans GhostRider-Dev :

1. Préparer la zone fantôme et le répertoire de blanchiment (**Zone fantôme**).
2. Enregistrer les sites et leurs copies locales dans **Sites**.
3. Sélectionner un site et lancer le scan dans **Scan fichiers**.
4. Chercher les contenus suspects d’une base de données dans **Scan BDD (en test)**.
5. Blanchiments éventuels dans **Diagnostics**.
6. Suppressions éventuelles dans **Nettoyages**.

GhostRider garde son texte actuel, car sa page Scan BDD n’existe pas.

**À modifier :** `interface/fenetre.py` et `en.json`.

### Bouton rouge désactivé

- [x] Développé et testé le 28 décembre 2026. Intégré à `GhostRider-Dev.exe`, essayé et validé par l’auteur.

**Constat :** dans Nettoyages, le bouton « Produire le script de nettoyage » est désactivé quand aucun fichier n’est coché,
mais il reste rouge vif. Il semble cliquable et ne réagit pas.

**Cause :** le style prévoit volontairement le même rouge dans les deux cas.

**Correction proposée :** le griser quand il est désactivé, comme « Envoyer au blanchiment » dans Diagnostics. Il redevient
rouge dès qu’un fichier est coché. Son nom, son action et le script produit ne changent pas.

**À modifier :** `interface/fenetre.py`, style `nettoyer:disabled`. Le changement concerne GhostRider et GhostRider-Dev.

## Décisions prises

Le 28 décembre 2026 :

- Adresses notées par Joomla : elles restent signalées, avec la force « Faible » et une explication.
- Bouton rouge : il est grisé quand il est désactivé, dans les deux éditions. Le reste du bouton est inchangé.

## Points repris des chantiers archivés

Ces points restaient ouverts dans les deux chantiers archivés le 28 décembre 2026. Ils sont maintenant suivis ici.

Du chantier Scan BDD :

- [ ] Essayer les pages Sites et Scan BDD en anglais.
- [ ] Comparer la liste des tables de la base de test avec l’outil d’administration : version du serveur, nombre de tables et
  nombres d’enregistrements.
- [ ] Essayer une base du serveur PostgreSQL local de l’auteur.
- [ ] Contrôler le comptage des champs par type et des index sur MariaDB.

Du chantier divers :

- [ ] Refaire les dix captures des README avec `GhostRider.exe` 1.7, avant sa publication : cinq dans `ressources/images/` et
  cinq dans `ressources/images/en/`, avec les mêmes noms, la même largeur et sans donnée personnelle.
- [ ] Vérifier les yeux du fantôme sur la prochaine vidéo en portrait.

## Documents et tests à mettre à jour

- `ressources/DOCUMENTATION_TECHNIQUE.md` : règles de détection, colonne « Explication », affichage des extraits et annexe des
  modifications en attente de fabrication.
- `interface/ressources/langues/en.json` : nouveaux textes.
- Tests internes : un cas par correction, avec les cas à ne pas masquer cités dans les points d’attention.
- Script local de copie de la base de test : la force attendue de l’exemple placé dans `j4_redirect_links` devient « Faible ».
  L’exemple doit toujours être trouvé.

## Critères de recette

- Les 13 contenus fictifs sont toujours trouvés.
- Sur la base de test, les alertes de `old_url` sont toutes « Faible » et passent après les autres.
- Les 3 alertes de `j4_fabrik_elements` ont disparu.
- Un script ajouté dans `new_url`, ou à côté d’une liste de mots interdits, est signalé avec sa force normale.
- Un fichier Excel produit avant ces corrections s’affiche encore.
- L’extrait se lit sans défilement horizontal, en plein écran.
- « Parcours » présente Scan BDD dans GhostRider-Dev, et reste inchangé dans GhostRider.
- Les tests internes réussissent pour les deux éditions, en français et en anglais.
