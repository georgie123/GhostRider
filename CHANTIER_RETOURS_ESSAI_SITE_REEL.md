# Chantier des retours de l’essai sur un vrai site

Améliorations relevées le 29 décembre 2026, pendant un essai filmé de `GhostRider-Dev.exe` 1.7 sur un vrai site.

**État : validé par l’auteur le 29 décembre 2026, y compris les [points relevés dans la vidéo](#points-relevés-dans-la-vidéo). Toutes les
questions sont tranchées. Tout est développé, sauf les deux points qui attendent MetaWeb : la
[formule d’hébergement](#formule-dhébergement-absente) et la liste des [fichiers officiels à la racine](#un-fichier-pirate-non-signalé).
L’interface de développement est fabriquée depuis le 29 décembre 2026. L’auteur a validé son essai le même jour.**

## Sommaire

- [Remarques de l’auteur](#remarques-de-lauteur)
  - [Molette sur les listes déroulantes](#molette-sur-les-listes-déroulantes)
  - [Formule d’hébergement absente](#formule-dhébergement-absente)
  - [Avancement et temps restant](#avancement-et-temps-restant)
  - [Ce que l’on peut faire pendant un scan](#ce-que-lon-peut-faire-pendant-un-scan)
  - [Suite proposée à la fin d’un scan](#suite-proposée-à-la-fin-dun-scan)
  - [Diagnostics des fichiers et de la base séparés](#diagnostics-des-fichiers-et-de-la-base-séparés)
  - [Scan BDD en deux étapes](#scan-bdd-en-deux-étapes)
- [Points relevés dans la vidéo](#points-relevés-dans-la-vidéo)
  - [Le mauvais site est affiché après un scan](#le-mauvais-site-est-affiché-après-un-scan)
  - [Un fichier pirate non signalé](#un-fichier-pirate-non-signalé)
  - [Des milliers de fichiers presque identiques](#des-milliers-de-fichiers-presque-identiques)
  - [Un résultat incomplet présenté comme disponible](#un-résultat-incomplet-présenté-comme-disponible)
  - [Accès à la base saisis à la main](#accès-à-la-base-saisis-à-la-main)
- [Critères de recette](#critères-de-recette)

## Remarques de l’auteur

### Molette sur les listes déroulantes

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** quand la souris passe au-dessus d’une liste fermée pendant que l’on fait défiler la page, la molette change la valeur
de la liste. Outil et Version, l’un sous l’autre, peuvent changer presque en même temps, sans clic et sans que l’on s’en aperçoive.

Changer Outil vide aussi Version, et changer Hébergeur vide Formule : un seul cran de molette peut donc effacer un autre choix.

**Vu deux fois dans la vidéo :** Outil passe de Joomla! à Hugo, puis de Joomla! à Kirby, et Version est vidée. L’auteur a rétabli les
valeurs avant d’enregistrer.

**Cause :** c’est le comportement par défaut de Qt. Il était neutralisé, mais seulement pour le choix de la langue
(`ChoixLangue`, dans `interface/composants.py`). Toutes les autres listes étaient concernées.

**Correction :** déplacer cette protection dans `ListeDeroulante`, dont héritent toutes les listes de l’interface :

- liste fermée : la molette ne change jamais la valeur, même si la liste a le focus. Elle fait défiler la page ;
- liste ouverte par un clic : la molette fait défiler les propositions, sans en choisir une ;
- le clavier ne change pas : flèches, Entrée et Tabulation fonctionnent comme aujourd’hui.

La règle vaut pour toute l’interface, comme demandé par l’auteur, et figure maintenant dans les consignes locales. Listes concernées : bloc Détails de Sites, Outil des bases de données, choix du site et de la base, taille des pages
des tableaux. Les listes sont communes aux deux éditions : `GhostRider.exe` est aussi concerné.

### Formule d’hébergement absente

- [ ] En attente de MetaWeb.

**Constat :** la formule « Small » de l’hébergeur alwaysdata, encore utilisée, n’est pas proposée. La liste n’en contient que quatre : Free, Plus, Max Gold
et Max Dedicated, relevées le 19 novembre 2026.

**Cause :** les hébergeurs et leurs formules viennent d’un catalogue figé, embarqué dans l’exécutable. Une formule ancienne, renommée ou
récente n’y est pas, et la liste n’accepte pas de saisie libre.

**Correction :** ne pas compléter le catalogue à la main dans GhostRider. [MetaWeb](README.md#road-map), la base de référence développée
dans un projet séparé, doit fournir des formules complètes et à jour, y compris celles qui ne sont plus vendues mais encore utilisées.
La façon de lire MetaWeb sera décidée dans le [chantier du scan BDD par outil](CHANTIER_SCAN_BDD_PAR_OUTIL.md).

**En attendant :** laisser Formule vide. Ce champ est facultatif et ne change pas les scans.

### Avancement et temps restant

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** pendant un scan, rien n’indique combien de temps il reste. L’utilisateur ne peut pas s’organiser.

**Aujourd’hui :**

- Scan fichiers écrit de temps en temps dans le journal le nombre de fichiers analysés et la durée écoulée. Le total n’est pas connu :
  les fichiers sont découverts au fur et à mesure ;
- la recherche de contenus suspects affiche la table en cours, par exemple « Table 12 / 141 ». Ce n’est pas une bonne mesure du temps :
  une seule table peut contenir la plus grande partie des enregistrements.

**Ce que l’utilisateur verra :** une barre et une ligne de texte, au-dessus du journal, mises à jour pendant le scan. Exemples :

- « Préparation : 12 400 fichiers trouvés… »
- « 38 % · environ 45 minutes restantes »
- « 98 % · moins d’une minute restante »
- à la fin, la durée réelle : « Scan terminé en 52 minutes ».

**Calcul proposé :**

| Scan | Mesure du travail | Total |
| --- | --- | --- |
| Scan fichiers | Fichiers traités et leur taille | Comptage rapide des fichiers avant l’analyse, avec les mêmes répertoires exclus |
| Contenus suspects | Enregistrements lus dans les tables cochées | Nombre d’enregistrements déjà affiché dans « Tables de la base », parfois estimé |
| Liste des tables | Tables comptées | Nombre de tables |

- Le temps restant vient de la vitesse mesurée pendant le scan en cours. Il n’est affiché qu’après quelques secondes ; avant, écrire
  « Estimation en cours… ».
- Il est lissé et arrondi (à la minute, puis aux cinq minutes au-delà d’une demi-heure) pour ne pas sauter sans cesse.
- Le pourcentage ne recule jamais et n’atteint 100 % qu’à la fin réelle. Il compte aussi les étapes qui suivent l’analyse : recherche des
  doublons, qui relit le site, copies et classeurs.
- Si le total est inconnu ou très faux, afficher seulement le travail fait et la durée écoulée, plutôt qu’un temps inventé.

**Mesure de l’essai :** un site de 14 437 fichiers, soit 212 Mo, est compté en 1,2 seconde et analysé en 5 minutes 6 secondes. Un groupe
de 2 000 fichiers prend de 16 à 51 secondes : le nombre de fichiers ne suffit donc pas, leur taille compte aussi.

**Contraintes :**

- Le comptage préalable ne doit pas allonger sensiblement le scan. À mesurer sur un gros site.
- Le moteur reste commun à l’interface et au mode autonome : il annonce son avancement, l’interface l’affiche. Les résultats et les rapports
  ne changent pas.
- Textes en français et en anglais, y compris pour les lecteurs d’écran.

**Décisions de l’auteur, le 29 décembre 2026 :**

- Pas de durée annoncée avant le lancement : le temps restant pendant le scan suffit.
- Pas d’avancement sur l’icône de la barre des tâches de Windows : il est affiché seulement dans GhostRider.

### Ce que l’on peut faire pendant un scan

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** pendant un scan, rien ne dit si l’on peut changer de page, lancer l’autre scan ou utiliser le PC. L’utilisateur découvre
les boutons grisés un par un, sans explication.

**Fonctionnement actuel, relevé dans le code :**

| Pendant un scan de fichiers, un scan BDD ou une recherche de contenus suspects | Possible ? |
| --- | --- |
| Changer de page | Oui |
| Utiliser d’autres programmes | Oui |
| Lancer un autre scan, sur le même site ou un autre | Non |
| Blanchir, nettoyer, restaurer | Non |
| Ajouter ou modifier un site, une base, la zone fantôme | Non |
| Changer de site dans Diagnostics et Nettoyages, changer de langue | Non |
| Fermer GhostRider | Non, un message demande d’attendre |

Pendant un blanchiment, le menu est aussi bloqué : on ne peut pas changer de page.

**Décision de l’auteur, le 29 décembre 2026 :** dès qu’un scan est en cours, un encart orange prévient toujours l’utilisateur, quelles que
soient les actions bloquées. Cela vaut pour le scan de fichiers, la liste des tables et la recherche de contenus suspects.

**Ce que l’utilisateur verra :** l’encart est juste sous l’encart vert de confirmation. Il reste visible jusqu’à la fin du scan et n’a pas
de croix. Il reprend l’orange des encarts avertissement. Texte proposé :

> **Scan en cours : vous pouvez changer de page et utiliser votre PC.** Les autres scans, le blanchiment, les nettoyages et les
> modifications seront disponibles à la fin. Gardez GhostRider ouvert et votre PC allumé.

- L’encart apparaît aussi sur les autres pages, car c’est là que l’utilisateur trouve des boutons grisés. Il y nomme l’opération et le
  site, avec l’[avancement](#avancement-et-temps-restant).
- Il disparaît à la fin, quel que soit le résultat, et laisse la place au message de fin.
- Le texte vient de l’état réel de l’interface, pour ne jamais annoncer possible une action bloquée.
- Il est affiché en français et en anglais, et annoncé par les lecteurs d’écran.

**Autres décisions de l’auteur, le 29 décembre 2026 :**

- **Consulter les autres sites :** pendant un scan, on peut choisir un autre site dans Diagnostics et Nettoyages et lire ses résultats.
  Ceux du site en cours d’analyse restent masqués jusqu’à la fin.
- **Un seul scan à la fois.** Le blanchiment, les nettoyages et les modifications restent bloqués pendant un scan.
- **Arrêter un scan de fichiers :** ajouter un bouton « Arrêter le scan », avec une confirmation. Les résultats sont marqués « Incomplet »
  et ne sont jamais présentés comme un scan terminé.
- **Mise en veille :** empêcher la mise en veille automatique de Windows, seulement pendant un scan. L’écran peut s’éteindre, et
  l’utilisateur peut toujours mettre son PC en veille lui-même.

### Suite proposée à la fin d’un scan

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** à la fin d’un scan de fichiers réussi, le message renvoie seulement vers Diagnostics. Rien ne rappelle que la base de
données du site peut aussi être infectée.

**Ce que l’utilisateur verra**, seulement dans `dev`, où la page Scan BDD existe :

> Le scan est terminé. Gérez les fichiers suspects dans l’onglet **Diagnostics**, puis cherchez les contenus suspects de la base de
> données dans l’onglet **Scan BDD**.

- **Aucune base enregistrée pour ce site :** remplacer la seconde partie par « Pour vérifier aussi sa base de données, enregistrez ses
  accès dans l’onglet **Sites**. »
- **Un clic sur le nom d’un onglet** ouvre la page, avec le même site déjà choisi. Rien n’est lancé automatiquement.
- **`GhostRider.exe` :** le message actuel ne change pas tant que la page Scan BDD n’y existe pas.
- **Dans l’autre sens :** à la fin d’une recherche dans la base, proposer le scan de fichiers si ce site n’en a encore aucun.
- **Scan en erreur :** garder le message actuel, sans proposer de suite.

### Diagnostics des fichiers et de la base séparés

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** les résultats d’un même site sont à deux endroits. Ceux des fichiers sont dans Diagnostics, ceux de la base restent dans la
page Scan BDD. La page Diagnostics ne dit pas qu’elle ne montre que les fichiers : on peut croire la base saine, ou jamais analysée.

**Décision de l’auteur, le 29 décembre 2026 :** une seule page Diagnostics pour tous les résultats, sans onglets à l’intérieur. Les pages
de scan servent à lancer, Diagnostics sert à lire.

| Page | Contenu |
| --- | --- |
| Scan fichiers | Choix du site, lancement, avancement, journal. Inchangé |
| Scan BDD | Choix du site et de la base, « Tables de la base » avec ses cases, lancement, avancement, journal |
| Diagnostics | Un seul choix de site, un résumé, puis les résultats des fichiers et ceux de la base, l’un sous l’autre |

**Proposition pour la page Diagnostics, de haut en bas :**

1. **Résumé du site :** une ligne pour les fichiers et une pour la base, avec le nombre d’éléments suspects et la date du scan, ou « Pas
   encore analysé ». Un clic sur une ligne descend à la partie concernée, car la page sera longue.
2. **Fichiers :** les tableaux actuels, inchangés.
3. **Base de données :** « Code de la base » et « Contenus suspects », déplacés depuis Scan BDD, avec le choix de la base si le site en a
   plusieurs.

- **Partie non analysée :** une seule phrase et le nom de la page à ouvrir, sans tableau vide. Une recherche incomplète est signalée. Ne
  jamais laisser croire qu’une partie non analysée est saine.
- **Cartes « Diagnostics disponibles » :** une carte par site, avec une ligne pour les fichiers et une pour la base. Un site dont seule la
  base est analysée a aussi sa carte.
- **« Tables de la base » reste dans Scan BDD :** ses cases servent à préparer la recherche, ce n’est pas un résultat.
- **À la fin d’un scan :** le [message de fin](#suite-proposée-à-la-fin-dun-scan) ouvre Diagnostics sur la bonne partie.

**Ce qui ne change pas :** les classeurs Excel et leurs emplacements, ni la page Nettoyages, qui ne traite que les fichiers. Aucune écriture
dans la base. `GhostRider.exe`, sans Scan BDD, garde sa page Diagnostics actuelle.

**À adapter pendant le développement :** les consignes locales, qui réservent aujourd’hui Diagnostics aux fichiers, l’encart « Grands
principes », la documentation et le test de l’interface.

### Scan BDD en deux étapes

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** le scan BDD se fait en deux étapes, mais la page ne le dit pas.

- « Lancer le scan BDD » fait seulement la liste des tables. À la fin, « Le scan est terminé. 141 table(s) trouvée(s) » laisse croire que
  la base a été vérifiée, alors qu’aucun contenu suspect n’a encore été cherché.
- Le bouton de la vraie recherche, « Chercher les contenus suspects », est plus bas, sous le journal, dans le bloc des tables. Il peut être
  hors de l’écran.
- S’il manque le domaine du site, on ne l’apprend qu’en cliquant sur ce second bouton.

**Ce que l’utilisateur verra :** deux blocs numérotés, l’un sous l’autre, avec leur état.

| Bloc | Contenu | États |
| --- | --- | --- |
| **Étape 1 sur 2 : lister les tables** | Site, base, bouton « Lister les tables » | À faire, en cours, « 141 tables trouvées le 29/12 à 11 h 05 » |
| **Étape 2 sur 2 : chercher les contenus suspects** | Tables avec leurs cases, bouton « Chercher les contenus suspects » | En attente de l’étape 1, à faire, en cours, terminée, incomplète |

- **Le bouton rempli, le plus visible, est toujours celui de l’étape suivante.** Après l’étape 1, « Lister les tables » devient un bouton
  secondaire, « Actualiser la liste ».
- **Message après l’étape 1 :** « 141 tables trouvées. Aucun contenu suspect n’a encore été cherché : passez à l’étape 2. » La page descend
  jusqu’à l’étape 2.
- **Étape 2 facile :** toutes les tables restent cochées au départ. Le bloc indique « Vous pouvez garder toutes les tables cochées ».
- **Domaine du site absent :** le signaler dès le choix du site, avec un lien vers Sites, et non au moment de lancer l’étape 2.
- **Message après l’étape 2 :** nombre de contenus suspects et lien vers [Diagnostics](#diagnostics-des-fichiers-et-de-la-base-séparés).
- **Journal :** un seul, sous les deux étapes, pour ne plus les séparer.
- **Une liste déjà faite est réutilisée :** l’étape 1 est affichée comme terminée, avec sa date, et l’étape 2 est directement possible.

**Vocabulaire :** réserver « scan BDD » à l’ensemble des deux étapes. Dire « lister les tables », puis « chercher les contenus suspects ».

**Décision de l’auteur, le 29 décembre 2026 :** garder deux étapes séparées. Pas de bouton qui les enchaîne.

## Points relevés dans la vidéo

Ces points n’ont pas été signalés pendant l’essai. Ils viennent de la relecture de la vidéo et du journal du scan. Dans l’ordre
d’importance :

### Le mauvais site est affiché après un scan

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** après le scan du vrai site, Diagnostics et Nettoyages affichent encore le site de test, choisi automatiquement au démarrage.
L’auteur a ouvert Diagnostics trois fois, toujours sur le site de test. Les 2 983 fichiers suspects du vrai site n’ont jamais été affichés.
On peut ainsi juger, blanchir ou nettoyer le mauvais site.

**Proposition :** à la fin d’un scan, choisir le site qui vient d’être analysé dans Diagnostics et Nettoyages. Scan BDD le propose aussi, sauf
si un autre site y est déjà choisi. L’utilisateur peut toujours en changer. Afficher le nom du site en grand au-dessus des résultats.

**À adapter :** les consignes locales, qui demandent aujourd’hui des sélections indépendantes.

### Un fichier pirate non signalé

- [x] Gestionnaires de fichiers : développé et testé le 29 décembre 2026. Aucune fausse alerte sur trois outils sains, environ 42 000
  fichiers PHP.
- [ ] Fichier PHP inconnu à la racine : en attente de MetaWeb.

**Constat :** `naviindex.php`, à la racine du site, est l’interface d’un gestionnaire de fichiers pirate : envoi, modification et suppression
de fichiers. Il ne fait pas partie de Joomla. Le scan ne le signale pas, car il ne contient aucune des fonctions recherchées, comme `eval`.

**Proposition :**

- signaler un fichier PHP inconnu placé à la racine, dont le nom n’est pas prévu par l’outil. La liste des fichiers officiels
  viendra de MetaWeb, comme pour la [détection de l’outil](CHANTIER_DETECTION_OUTIL.md) ;
- sans attendre MetaWeb, reconnaître les gestionnaires de fichiers : une même page PHP qui liste des dossiers et propose d’envoyer, de
  modifier et de supprimer des fichiers ;
- essayer ces règles sur des sites sains, pour ne pas ajouter de fausses alertes.

### Des milliers de fichiers presque identiques

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** sur 2 983 fichiers suspects, plus de 2 900 sont dans `tmp`, avec un nom en chiffres et une extension PHP variable. Presque tous
contiennent le même code, qui dépose un autre fichier pirate à la racine. Les autres fichiers à examiner, une cinquantaine, sont noyés dans
la liste. Avec 100 lignes par page au maximum, il faut parcourir 30 pages et cocher chacune d’elles.

**Proposition :**

- regrouper les fichiers d’un même dossier qui ont les mêmes signes suspects, avec leur nombre : « `tmp` : 2 900 fichiers du même type ».
  Un groupe se déplie et se coche en une fois ;
- ajouter un filtre par dossier et par catégorie au-dessus du tableau ;
- vérifier que le script de nettoyage et l’envoi au blanchiment supportent plusieurs milliers de fichiers ;
- ne jamais cocher un groupe automatiquement : la décision reste humaine.

### Un résultat incomplet présenté comme disponible

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** pendant le scan, le site apparaît déjà dans « Diagnostics disponibles », avec « 1 fichier(s) de résultats ». L’analyse est
pourtant en cours.

**Proposition :** n’afficher la carte qu’à la fin du scan, ou y écrire « Scan en cours ». Après un scan interrompu, écrire « Incomplet ».

### Accès à la base saisis à la main

- [x] Développé et testé le 29 décembre 2026. Interface fabriquée et essai validé par l’auteur le même jour.

**Constat :** pour ajouter la base, l’auteur a quitté GhostRider et cherché les accès ailleurs pendant plus d’une minute. Or la copie locale du
site les contient déjà, dans `configuration.php` pour Joomla.

**Proposition :** un bouton « Lire les accès du site » dans la fenêtre d’ajout d’une base. Il remplit le nom de la base, le serveur,
l’utilisateur et le préfixe.

- Le fichier est lu comme du texte et jamais exécuté, car le site peut être piraté.
- Le mot de passe est rempli sans être affiché, puis chiffré par Windows comme aujourd’hui. Rien n’est enregistré sans l’accord de
  l’utilisateur.
- Le serveur peut être `localhost` ou une adresse interne : prévenir qu’il faut alors l’adresse externe donnée par l’hébergeur.
- Commencer par Joomla. L’emplacement et la forme du fichier des autres outils viendront de MetaWeb.

## Critères de recette

Les cases cochées sont vérifiées par les tests internes ou par une mesure. Les autres demandent l’exécutable et l’essai de l’auteur.

- [x] Sur chaque liste fermée, avec et sans focus, la molette ne change pas la valeur et fait défiler la page.
- [x] Un test interne parcourt toutes les listes de l’interface et échoue si l’une d’elles change à la molette ou n’utilise pas la
  classe commune.
- [x] Dans une liste ouverte, la molette fait défiler les propositions.
- [ ] Le choix au clic, au clavier et par la recherche fonctionne comme avant.
- [x] Le pourcentage avance sans reculer et n’atteint 100 % qu’à la fin, sur un petit et sur un gros site.
- [x] À mi-parcours d’un long scan, le temps restant annoncé est proche de la réalité. Écart accepté proposé : 25 %.
  Mesuré : 8 % sur un site sain et 7 % sur le site de l’essai.
- [ ] Un arrêt, une erreur ou une coupure retire l’estimation et ne laisse pas croire que le scan continue.
- [x] Pendant chaque scan, l’encart orange est présent sur toutes les pages, même si l’encart vert est fermé, et disparaît à la fin.
- [ ] Chaque action annoncée possible fonctionne, et chaque action annoncée bloquée est grisée.
- [x] Le message de fin propose Scan BDD ou l’enregistrement d’une base selon le site, et n’en parle pas dans `GhostRider.exe`.
- [x] Diagnostics montre les fichiers et la base du même site, et distingue « rien de suspect », « incomplet » et « pas encore analysé ».
- [x] Après la liste des tables, la page indique que rien n’a encore été cherché et amène à l’étape 2.
- [ ] Une personne qui ne connaît pas la page va jusqu’à la recherche sans aide.
- [x] Après un scan, Diagnostics et Nettoyages s’ouvrent sur le site analysé.
- [x] Un gestionnaire de fichiers pirate de test est signalé, sans nouvelle fausse alerte sur un Joomla sain.
- [ ] Une liste de 3 000 fichiers suspects se trie, se coche et se nettoie sans blocage.
- [x] Un scan de fichiers arrêté est marqué « Incomplet », et un nouveau scan peut être lancé aussitôt.
- [x] Pendant un scan, les résultats d’un autre site sont lisibles, mais aucune action n’y est possible.
- [ ] Le PC ne se met pas en veille seul pendant un scan, et le réglage habituel revient à la fin, même après un arrêt ou une erreur.
- [x] À règles de détection égales, les résultats du scan sont identiques avec et sans affichage de l’avancement.
- [x] Les tests internes réussissent pour les deux éditions.
