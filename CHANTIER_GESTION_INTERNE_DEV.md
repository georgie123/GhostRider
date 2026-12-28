# Chantier de gestion interne : travailler depuis dev

**État au 28 décembre 2026 : validé par l’auteur, à réaliser après la publication de la 1.7. Rien n’est déplacé.**

Les sessions de travail sont ouvertes dans `GhostRider`, donc affichées sur `master`, alors que tout le développement se fait
dans `GhostRider-Dev`, sur `dev`. Ce chantier prévoit de les rattacher à `GhostRider-Dev`, avec leurs notes de travail et leurs
réglages. Il ne touche ni au programme ni à l’interface.

## Sommaire

- [Objectif](#objectif)
- [Constat](#constat)
- [Organisation proposée](#organisation-proposée)
- [Décisions prises](#décisions-prises)
- [Tâches](#tâches)
  - [Préparer](#préparer)
  - [Essayer avec une seule session](#essayer-avec-une-seule-session)
  - [Déplacer le reste](#déplacer-le-reste)
  - [Terminer](#terminer)
- [Contrôles](#contrôles)
- [Retour en arrière](#retour-en-arrière)

## Objectif

- Afficher `dev` pour les sessions de travail, puisque c’est la branche modifiée.
- Réduire le risque de modifier `master` par erreur.
- Ne perdre ni notes ni historique des sessions.

## Constat

Relevé le 28 décembre 2026.

| Élément | Situation | Conséquence |
| --- | --- | --- |
| Sessions de travail | Cinq sessions actives, toutes ouvertes dans `GhostRider` | À déplacer une par une |
| Historique des sessions | Rangé par répertoire de travail, environ 350 Mo avec les fichiers associés | Doit suivre chaque session |
| Notes de travail | Quatre notes et leur index. Selon la documentation de l’outil, elles sont communes à tous les répertoires d’un même dépôt Git | Sans doute rien à déplacer : à vérifier |
| Autorisations locales | Présentes seulement dans `GhostRider` | À reprendre dans `GhostRider-Dev` |
| Consignes locales | Identiques dans les deux répertoires | Rien à déplacer |
| Outils locaux | Déjà dans `GhostRider-Dev` seulement | Rien à déplacer |
| Environnements Python, exécutables, vidéos et sauvegardes | Dans `GhostRider` | Y restent, mais doivent rester accessibles depuis `GhostRider-Dev` |

`GhostRider` et `GhostRider-Dev` sont deux répertoires de travail du même dépôt Git.

## Organisation proposée

- `GhostRider-Dev` devient le répertoire d’ouverture de toutes les sessions, y compris celles qui préparent une publication.
- `GhostRider` sert uniquement aux fusions locales, à la fabrication de l’édition stable et au rangement des exécutables, des
  vidéos et des sauvegardes.
- Le cycle de développement et de publication ne change pas.

## Décisions prises

Décidé par l’auteur le 28 décembre 2026.

- [x] **Sessions concernées.** Déplacer les cinq sessions, et archiver au lieu de déplacer celles qui sont terminées.
- [x] **Session d’essai.** Commencer par la moins utilisée.
- [x] **Moment.** Après la publication de la 1.7, pour ne pas perturber le cycle en cours.
- [x] **Sauvegarde.** Une copie datée des notes et de l’historique dans `_old`, ignoré par Git, gardée jusqu’à la publication
  suivante. Elle est sur le même disque : elle protège d’une erreur, pas d’une panne.

## Tâches

### Préparer

- [x] Faire trancher les points ci-dessus par l’auteur.
- [ ] Attendre la publication de la 1.7.
- [ ] Attendre qu’aucune session ne soit en train de travailler et que les deux répertoires n’aient aucune modification en
  attente.
- [ ] Faire la sauvegarde datée, puis vérifier qu’elle se relit à l’identique.
- [ ] Relever la liste des sessions : titre, répertoire et date de dernière activité.
- [ ] Ouvrir une session neuve dans `GhostRider-Dev` et vérifier si elle retrouve les notes, sans rien copier.
- [ ] Seulement si elle ne les retrouve pas, chercher comment utiliser un emplacement commun. Éviter deux copies, qui
  divergeraient.
- [ ] Reprendre dans `GhostRider-Dev` les autorisations locales encore utiles, après accord de l’auteur, et vérifier que Git
  les ignore.

### Essayer avec une seule session

- [ ] Déplacer la session d’essai avec la fonction prévue par l’outil, jamais en déplaçant ses fichiers à la main.
- [ ] Passer les [contrôles](#contrôles) sur cette session.
- [ ] La faire essayer par l’auteur, sur l’ordinateur et sur le téléphone.
- [ ] S’arrêter là si un seul contrôle échoue.

### Déplacer le reste

- [ ] Déplacer les autres sessions une par une, en contrôlant chacune avant la suivante.
- [ ] Archiver les sessions terminées, après accord de l’auteur.

### Terminer

- [ ] Ajouter aux consignes locales la règle d’ouverture dans `GhostRider-Dev`, dans tous leurs exemplaires.
- [ ] Corriger les notes de travail qui citent encore l’ancien répertoire d’ouverture.
- [ ] Vérifier que les outils locaux et le guide de la vidéo fonctionnent depuis `GhostRider-Dev`.
- [ ] Supprimer la sauvegarde au moment décidé, après accord de l’auteur.

## Contrôles

| Contrôle | Résultat attendu |
| --- | --- |
| Branche affichée | `dev`, sur l’ordinateur et sur le téléphone |
| Historique | Premiers et derniers messages présents, titre conservé |
| Notes de travail | Toutes lues, en un seul exemplaire |
| Consignes locales | Lues au démarrage |
| Accès à `GhostRider` | Lecture des exécutables et des vidéos, lancement de l’environnement de fabrication |
| Tests internes | Lancés pour les deux éditions, sans échec |
| Git | Aucun fichier nouveau ou modifié dans les deux répertoires |

## Retour en arrière

- Remettre la session dans `GhostRider` avec la même fonction.
- Si l’historique ou les notes sont incomplets, les reprendre depuis la sauvegarde, sans écraser ce qui a été ajouté depuis.
- Ne rien supprimer dans l’ancien emplacement avant la réussite de tous les contrôles.
