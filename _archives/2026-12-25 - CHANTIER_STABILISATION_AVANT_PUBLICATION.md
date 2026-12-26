# Stabilisation de GhostRider 1.5 avant publication publique

> **Chantier clôturé le 25 décembre 2026.** La release `v1.5` est publiée
> comme Latest et pointe sur `7ed6c65`. Le téléchargement anonyme, le SHA-256
> et les archives sources ont été vérifiés. Voir l’[étape 8](#8-publier-ghostrider-15-comme-version-latest-sur-github).

## Sommaire

- [Point de reprise](#point-de-reprise)
- [Objectif](#objectif)
- [Résultat attendu](#résultat-attendu)
- [Point de départ à revérifier](#point-de-départ-à-revérifier)
- [1. Préserver les travaux en cours](#1-préserver-les-travaux-en-cours)
- [2. Rechercher les secrets avant tout envoi](#2-rechercher-les-secrets-avant-tout-envoi)
- [3. Préparer une branche d’intégration](#3-préparer-une-branche-dintégration)
- [4. Passer les deux éditions à la version 1.5](#4-passer-les-deux-éditions-à-la-version-15)
- [5. Centraliser les deux profils de fabrication](#5-centraliser-les-deux-profils-de-fabrication)
- [6. Refabriquer et valider les deux interfaces 1.5](#6-refabriquer-et-valider-les-deux-interfaces-15)
- [7. Intégrer et arrêter le contenu de la version publique](#7-intégrer-et-arrêter-le-contenu-de-la-version-publique)
- [8. Publier GhostRider 1.5 comme version Latest sur GitHub](#8-publier-ghostrider-15-comme-version-latest-sur-github)
- [Critères d’arrêt et retour en arrière](#critères-darrêt-et-retour-en-arrière)
- [Fonctionnement après stabilisation](#fonctionnement-après-stabilisation)

## Point de reprise

**Les deux exécutables 1.5 ont été validés localement. La stable a été publiée
le 25 décembre 2026 à 13 h 56 UTC.**

| Élément | État |
|---|---|
| Branche de fabrication | `integration/stabilisation-1.5`, supprimée après la fusion |
| Commit des exécutables | `2def83d` pour les deux éditions |
| `GhostRider.exe` | SHA-256 `d192d77fd4495797583f5799c2da59396d18cf95ee78a3e1e4579259f5f27c15` |
| `GhostRider-Dev.exe` | SHA-256 `38d6fc4bb00314b3a95c942d150cfe3b4136758a821159770cf0164c6c46cb30` |
| Emplacement des copies validées | `interface/dist/` du répertoire principal |

Le répertoire de travail d’intégration a été retiré après sauvegarde de ses
fichiers locaux et vérification des copies des deux exécutables.

**Tests.** 278 tests par profil sur `eb468b5` : aucun échec, 4 ignorés en
`stable` et 2 en `dev` (liens symboliques sans privilège Windows, et pages
expérimentales absentes de la stable). Entre `eb468b5` et `2def83d`, seuls
`interface/fabriquer.ps1` et les captures changent. Les journaux
`suite_*_15_candidat.log` et `validation_*_15.log` sont conservés en local
avec le résultat de la validation des candidats.

**Anomalie intermittente à connaître.** Python s’est arrêté deux fois avec
une erreur (`0xC0000409` relevé une fois) à la fermeture de la suite, après
la réussite de tous les tests. La cause n’est pas identifiée. Les exécutables
se sont fermés normalement (code 0) dans tous les contrôles.

**Fabrication isolée.** Une première fabrication embarquait `libcrypto` et
`libssl` de MySQL, trouvés dans le `PATH`. Elle a été écartée.
`interface/fabriquer.ps1` restreint désormais le `PATH`, et les deux
exécutables ne contiennent plus de bibliothèque d’un autre logiciel.

**Licence.** La licence GPL v3 est enregistrée sur
`master` (`0274037`) et intégrée.

**Intégration et préparation de la release.**

- Le push des sources auditées a publié `master` à `5e4a4a7` et la branche
  d’intégration à `2c24b03`. `dev` était déjà à jour à `b59e205`. La simulation
  de fusion de ces deux premiers commits ne signale aucun conflit.
- La PR [nº 1](https://github.com/georgie123/GhostRider/pull/1) a été
  fusionnée avec un commit de fusion. `dev` a été alignée par avance rapide.
  Le scénario FileZilla et son guide ont été restaurés dans `dev` et vérifiés
  à l’octet près. Ils sont ignorés par Git.
- Le commit final `7ed6c65` diffère de `2def83d` uniquement dans `README.md`
  et `ressources/DOCUMENTATION_TECHNIQUE.md`. Le SHA-256 du binaire stable
  correspond au candidat validé. Gitleaks n’a signalé aucune fuite après la
  fusion. Le tag `v1.5` est disponible.
- Les archives publiques ZIP et tar.gz contiennent chacune les 66 fichiers de
  `7ed6c65`. L’exécutable public déplacé seul a démarré hors écran et créé sa
  base de test isolée. Son empreinte correspond à celle du candidat dont les
  cinq pages ont été vérifiées dans la recette native.

**Historique de l’intégration.** `586b53d` réunit `master` (`8576248`) et
`dev` (`b59e205`), `7405509` exclut les configurations actives des nouveaux
clones, `45d187d` ajoute les deux profils et `eb468b5` intègre la licence.
Les exécutables 1.4 du 13 décembre sont sauvegardés
en local. Le scénario FileZilla et
son guide restent réservés au poste de test et ignorés par Git ; leurs
sauvegardes sont locales.

**Audit.** Le dépôt est déjà public. Avant le push, Gitleaks n’a signalé aucune
fuite sur les 62 commits locaux et les deux arbres envoyés. Les cinq nouvelles
captures montrent des données de démonstration. L’essai FileZilla reste une recette séparée sur le poste de
test.

## Objectif

Réconcilier les historiques de `master` et `dev` et permettre à un même
commit de produire les deux éditions de GhostRider 1.5. Conserver `master`
pour les livraisons stables et `dev` pour les développements. Une future
pull request (PR) devra pouvoir intégrer une amélioration sans changer
l’identité Windows ni le menu de la version stable.

Avant de rendre le projet public, contrôler les sources, l’historique et les
fichiers distribués pour éviter toute divulgation de secrets. Refabriquer
les deux interfaces et publier **GhostRider 1.5** comme version stable
**Latest** dans GitHub Releases. Garder l’exécutable de développement en local.

## Résultat attendu

| Point à vérifier | Édition stable | Édition de développement |
|---|---|---|
| Branche de livraison habituelle | `master` | `dev` |
| Profil de fabrication proposé | `stable` | `dev` |
| Titre, nom Qt et identifiant Windows | GhostRider | GhostRider-Dev |
| Fichier dans `interface/dist/` | `GhostRider.exe` | `GhostRider-Dev.exe` |
| Menu | 5 pages | 7 pages |
| Version affichée | Version 1.5 | Version 1.5 |
| Version du fichier Windows | `1.5.0.0` | `1.5.0.0` |
| Diffusion de l’exécutable | GitHub Releases · Latest | Locale uniquement |

Les cinq pages communes sont **Zone fantôme**, **Sites**, **Scan**,
**Diagnostics** et **Nettoyages**. Seule l’édition de développement donne
accès à **Protection (en test)** et **Analyse BDD (en test)**. Conserver
leurs limitations actuelles. Le chantier ne prévoit aucune nouvelle analyse.

Les deux éditions doivent conserver la même base
`%LOCALAPPDATA%\GhostRider\GhostRider.db`, le même verrou `interface.lock`,
la même zone fantôme, le même répertoire de blanchiment et les mêmes
résultats. Garder un seul moteur ScanPur et son chargeur de configuration.
Préserver le lancement autonome sans argument des quatre scans.

## Point de départ à revérifier

La comparaison locale porte sur `master` à `b5371c7` et `dev` à `b59e205`.
Depuis l’ancêtre commun `1b2826d`, les branches comptent respectivement
14 et 12 commits propres. Seuls huit fichiers diffèrent entre leurs deux
derniers commits. Les moteurs d’analyse sont identiques.

**Risque principal.** Dans la simulation de fusion de `dev` vers `master`,
Git reprend automatiquement le nom et les métadonnées de GhostRider-Dev
tout en conservant le menu à cinq pages. Résoudre uniquement les conflits
signalés laisserait donc une version stable mal identifiée.

La simulation signale trois conflits documentaires. Elle exclut les
modifications locales de `master` dans `README.md`, `ressources/tests/README.md`
et `ressources/tests/test_interface_1.py`. Refaire la comparaison après
avoir préservé ces travaux et actualisé les références distantes.

## 1. Préserver les travaux en cours

- [x] Vérifier les deux répertoires de travail, leurs branches actives,
  les écarts avec `origin` et les éventuels changements non enregistrés.
- [x] Relire avec l’auteur ses modifications du README principal.
  Respecter les parties réservées à sa rédaction et conserver ses choix
  de présentation. Ne pas inclure les caches Python ni les fichiers locaux.
- [x] Comparer les deux versions du test d’interface. Préserver la gestion
  mono-écran déjà présente localement, les contrôles de destination
  FileZilla avant envoi et les améliorations propres à `dev`.
- [x] Enregistrer les travaux validés dans des commits distincts avant
  l’intégration. Consigner les identifiants des deux points de départ et
  conserver une copie des derniers exécutables validés.

## 2. Rechercher les secrets avant tout envoi

- [ ] Inventorier ce qui deviendra accessible au public. Inclure toutes
  les branches distantes, les tags, les anciens commits et fichiers supprimés,
  les PR, les issues, les journaux et artefacts d’automatisation ainsi que
  les anciennes releases et leurs pièces jointes. Vérifier aussi les
  modifications locales destinées au prochain envoi.
- [x] Utiliser un détecteur de secrets en local sur les fichiers et tout
  l’historique Git, avec masquage des valeurs dans les résultats. Rechercher
  notamment mots de passe, jetons, clés privées, clés d’API, cookies de
  session, chaînes de connexion et URL contenant des identifiants.
- [x] Vérifier que les configurations actives `configs/*_Config.py` restent
  locales et que les modèles suivis sont anonymisés. Contrôler aussi les
  bases SQLite, sauvegardes, rapports, scripts SSH et exports éventuels.
  Vérifier les fichiers déjà suivis même si une règle de `.gitignore` existe.
- [ ] Relire les exemples, les tests FileZilla et leur documentation.
  Examiner visuellement les captures et leurs métadonnées. Repérer les
  noms de comptes, chemins personnels, hôtes et données de sites réels
  à anonymiser. Préserver la possibilité de configurer les tests localement.
- [ ] En cas de secret exposé, suspendre toute diffusion, révoquer ou
  renouveler le secret concerné, puis traiter toutes les copies accessibles.
  Si l’historique doit être réécrit, faire valider séparément cette opération,
  coordonner les clones et reprendre la comparaison des branches avec les
  nouveaux identifiants. Suivre la [procédure GitHub de retrait de données sensibles](https://docs.github.com/fr/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
- [x] Conserver en local un bilan daté du périmètre, des alertes traitées
  et des contrôles restant à faire, sans reproduire les secrets. Relancer
  les contrôles après correction et avant chaque envoi. Toute alerte
  sensible non résolue bloque la publication.

## 3. Préparer une branche d’intégration

- [x] Créer une branche temporaire depuis le dernier `master` validé.
  Y fusionner `dev` en conservant les deux historiques. Laisser les deux
  branches de référence disponibles pendant la préparation.
- [x] Traiter les conflits un par un selon le tableau ci-dessous. Si
  d’autres conflits apparaissent, examiner chaque changement avant de
  poursuivre.

| Fichier | Résolution à rechercher |
|---|---|
| `README.md` | Choix validé le 25 décembre : conserver le texte de l’auteur, les captures centrées de 800 px, « Road map » et ses entrées (six depuis `8b08ec2`, avec l’interface multilingue). |
| `ressources/DOCUMENTATION_TECHNIQUE.md` | Réunir les recettes des deux éditions, conserver les validations et distinguer les changements encore en attente de fabrication. |
| `ressources/tests/README.md` | Conserver le guide avec le scénario sur le poste de test. Vérifier que les deux fichiers sont absents de l’arbre Git fusionné. |

- [x] Préserver les copies locales du scénario et du guide lors de la mise à
  niveau de `dev`. Rétablir ces deux fichiers depuis la sauvegarde si Git
  les retire du répertoire de travail. Contrôler aussi les fichiers de l’interface.
  Vérifier la différence complète avec `master` avant d’ouvrir la PR.

## 4. Passer les deux éditions à la version 1.5

- [x] Définir une seule version de GhostRider, commune aux deux profils.
  En dériver les formats d’affichage et de fabrication pour éviter les écarts.
- [x] Remplacer l’affichage actuel de `interface/fenetre.py` par **Version 1.5**.
  Dans les métadonnées Windows, obtenir `ProductVersion` égal à `1.5`,
  `FileVersion` égal à `1.5.0.0` et les deux valeurs numériques `filevers`
  et `prodvers` égales à `(1, 5, 0, 0)`.
- [ ] Recenser les mentions de version dans les deux branches, les scripts,
  les tests, les guides, les captures et les consignes locales
  de chaque répertoire de travail. Actualiser les références à la version
  courante, en respectant les parties du README réservées à l’auteur.
  Conserver ces consignes hors du suivi Git.
- [x] Préserver les références historiques à la 1.4 dans les anciennes
  recettes, les archives et les notes de version. Exclure du remplacement
  les versions des dépendances et des logiciels de la base de connaissances.
  Justifier chaque mention restante de GhostRider 1.4 dans les fichiers à publier.

## 5. Centraliser les deux profils de fabrication

- [x] Définir dans `interface/` une seule correspondance entre le profil,
  le nom de l’application et les pages accessibles. Utiliser la version
  commune définie à l’étape 4.
- [x] Ajouter à `interface/fabriquer.ps1` un paramètre explicite de profil
  en conservant le choix de l’interpréteur Python. Refuser toute valeur
  inconnue avant de lancer PyInstaller. Documenter aussi la sélection
  du profil pour les lancements depuis les sources dans les deux projets.
- [x] Faire utiliser ce profil à `interface/GhostRider.spec` pour nommer
  l’exécutable et préparer les métadonnées de `interface/version_windows.txt`.
  Isoler les fichiers intermédiaires par profil sous `interface/build/`.
  Une fabrication doit laisser intacts les sources suivies et l’autre exécutable.
- [x] Embarquer le profil dans chaque exécutable. Vérifier qu’il reste
  valable après déplacement ou renommage, sans dépôt Git, variable
  d’environnement ni fichier de configuration compagnon.
- [x] Alimenter `NOM_APPLICATION` dans `interface/__init__.py`, le nom Qt
  et l’identifiant Windows dans `interface/lanceur.py`, puis le titre et
  le menu dans `interface/fenetre.py` depuis cette définition commune.
  Vérifier la correspondance entre chaque bouton et sa page.
- [x] Maintenir les chemins de stockage et le verrou indépendants du profil.
  Ne modifier ni le schéma SQLite ni les configurations autonomes.

## 6. Refabriquer et valider les deux interfaces 1.5

- [x] Ajouter des tests internes couvrant les deux profils,
  le refus d’un profil inconnu, la version 1.5, les noms, les menus et le stockage commun.
  Lancer la suite de validation depuis la racine.

- [x] Consulter les [modifications en attente de fabrication](../ressources/DOCUMENTATION_TECHNIQUE.md#modifications-en-attente-de-fabrication)
  des deux branches. Documenter le nouveau mode de fabrication et les
  changements embarqués restant à livrer.
- [x] Refabriquer `interface/dist/GhostRider.exe` et
  `interface/dist/GhostRider-Dev.exe` depuis le même commit candidat,
  dans un environnement propre, sans réutiliser les exécutables 1.4.
  Contrôler les propriétés Windows, l’identifiant réellement transmis
  au lancement, le titre, la version et toutes les entrées de menu.
- [x] Déplacer chaque exécutable seul et le lancer sur des données de test
  isolées. Vérifier la création d’une base absente, la conservation d’une
  base existante et le refus explicite d’un schéma incompatible.
- [x] Ouvrir les éditions à tour de rôle sur la même base de test.
  Vérifier que le site et les résultats sont communs. Essayer aussi
  l’ouverture simultanée dans les deux sens et vérifier le refus de la
  seconde instance.
- [x] Vérifier le scan du site choisi, les exports, les diagnostics,
  le blanchiment et la production manuelle du script de nettoyage sans
  exécuter de commande SSH. Préserver les fichiers sources.
- [ ] Traiter le [scénario FileZilla](../ressources/tests/README.md) séparément.
  Il réalise des transferts distants et des mises à la corbeille.
  Réserver son exécution à un environnement de test dédié et autorisé.
- [x] Inspecter le contenu embarqué par PyInstaller dans les deux exécutables.
  Vérifier les ressources et modules inclus et rechercher les secrets,
  configurations actives et données personnelles jusque dans les fichiers
  extraits. Traiter toute anomalie selon l’étape 2 avant de refabriquer.
- [x] Consigner le commit candidat, les profils, les résultats, les éventuels
  tests ignorés et les empreintes SHA-256 des deux exécutables.

## 7. Intégrer et arrêter le contenu de la version publique

- [x] **À faire manuellement par l’auteur.** Ouvrir une PR de la branche
  d’intégration vers `master`. Joindre
  les résultats des deux profils et expliquer les résolutions retenues.
  Si une branche a évolué, réexaminer les écarts et refaire les contrôles
  concernés avant la fusion.
- [x] Fusionner avec un commit de fusion pour que les commits de `dev`
  restent dans l’ascendance de `master`. Éviter la fusion par écrasement
  (*squash*) pour cette réconciliation.
- [x] Dans le répertoire de travail de `dev`, avancer la branche jusqu’au
  nouveau `master` par avance rapide si possible. Si `dev` a reçu de nouveaux
  commits, les intégrer par une fusion contrôlée sans réécrire l’historique.
- [x] Comparer le commit final de `master` au candidat validé. En cas de
  différence affectant les exécutables, reprendre l’étape 6 pour les deux
  profils depuis le commit final. Associer chaque empreinte à sa fabrication.
- [x] Après validation, transférer uniquement les changements effectivement
  intégrés dans [l’historique des recettes livrées](../ressources/DOCUMENTATION_TECHNIQUE.md#historique-des-recettes-livrées).
  Distinguer les deux fabrications locales de la mise en ligne de la stable.
- [x] Renouveler le contrôle des secrets sur le contenu final, l’historique
  et les éléments GitHub qui deviendront publics. Vérifier qu’aucun résultat
  sensible de test ou d’audit ne figure dans la PR ni dans les notes de version.

## 8. Publier GhostRider 1.5 comme version Latest sur GitHub

- [x] Vérifier la convention des tags et les releases existantes. Utiliser
  le tag proposé `v1.5` sur le commit validé de `master` après avoir vérifié
  qu’il est disponible. Ne déplacer aucun tag déjà publié.
- [x] Préparer un brouillon **GhostRider 1.5** dans GitHub Releases.
  Présenter les nouveautés, les prérequis Windows, le démarrage et les
  limitations connues. Inscrire l’empreinte SHA-256 de la version stable
  dans les notes et joindre uniquement **GhostRider.exe** comme binaire.
- [x] Vérifier les archives sources ZIP et tar.gz correspondant au tag,
  les pièces jointes et les notes. Ne joindre ni `GhostRider-Dev.exe`,
  ni configuration locale, ni base utilisateur, ni journal de validation.
- [x] Après validation du périmètre public, rendre le dépôt public s’il
  est encore privé. Publier la release stable, sans la marquer comme
  préversion, et la désigner explicitement comme **Latest** selon la
  [procédure GitHub Releases](https://docs.github.com/fr/repositories/releasing-projects-on-github/managing-releases-in-a-repository).
- [x] Depuis une session non connectée, vérifier que `/releases/latest`
  affiche **GhostRider 1.5** et que `/releases/latest/download/GhostRider.exe`
  télécharge le bon fichier. Comparer son empreinte à celle du binaire
  validé avant de contrôler son lancement isolé, sa version et ses cinq pages.
- [x] Consigner la date, le commit, le tag, l’URL publique de la release
  et le résultat du contrôle de téléchargement. Vérifier les liens publics
  de téléchargement du projet avec l’auteur.

La [release publique v1.5](https://github.com/georgie123/GhostRider/releases/tag/v1.5)
est disponible depuis le 25 décembre 2026 à 13 h 56 UTC. Le [lien de téléchargement
Latest](https://github.com/georgie123/GhostRider/releases/latest/download/GhostRider.exe)
renvoie l’exécutable stable avec l’empreinte du point de reprise.

## Critères d’arrêt et retour en arrière

Suspendre la livraison en cas de secret suspect, de version ou d’empreinte
incorrecte, d’identité incorrecte, de page expérimentale
accessible en version stable, de perte de données, de verrou inopérant ou de
régression du scan. Avant fusion, corriger ou abandonner la branche
d’intégration. Après fusion, préparer une PR corrective ou une annulation
du commit de fusion et rétablir l’exécutable validé précédent si nécessaire.
Ne pas réinitialiser la base utilisateur ni réécrire l’historique partagé.

Si une anomalie est découverte après publication, interrompre la diffusion
du fichier concerné et rétablir la dernière version sûre comme **Latest**
si elle existe. En cas de fuite, appliquer immédiatement l’étape 2.
Publier la correction sous un nouveau numéro et un nouveau tag après validation.

## Fonctionnement après stabilisation

Développer sur `dev`, puis proposer les changements validés à `master`
par PR. Reporter les correctifs urgents de `master` vers `dev`. Vérifier
les deux profils à chaque évolution de l’identité ou de la navigation.
La visibilité des pages ne suffit pas à isoler une modification du moteur
commun. Examiner ces changements avant toute promotion vers la version stable.
