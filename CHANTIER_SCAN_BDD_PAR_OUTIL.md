# Chantier scan BDD par outil

**État au 28 décembre 2026 : en attente. L’auteur avance d’abord sur MetaWeb, dont ce chantier a besoin. Rien n’est développé, et
les choix marqués « Proposition » ne sont pas validés.**

## Sommaire

- [Objectif](#objectif)
- [Pourquoi attendre MetaWeb](#pourquoi-attendre-metaweb)
- [Ce que MetaWeb doit fournir](#ce-que-metaweb-doit-fournir)
  - [Comptes et droits](#comptes-et-droits)
  - [Journaux](#journaux)
  - [Règles de protection](#règles-de-protection)
- [Étape 2 : comptes à privilèges](#étape-2--comptes-à-privilèges)
- [Étape 3 : journaux](#étape-3--journaux)
- [Étape 4 : corrections proposées](#étape-4--corrections-proposées)
- [Étape 5 : blocage des tables sensibles](#étape-5--blocage-des-tables-sensibles)
- [Données personnelles et secrets](#données-personnelles-et-secrets)
- [Règles à respecter](#règles-à-respecter)
- [Questions à trancher](#questions-à-trancher)
- [Conditions pour commencer](#conditions-pour-commencer)

## Objectif

Compléter Scan BDD avec les contrôles qui dépendent de l’outil du site et de sa version. Les scripts autonomes en font déjà une
partie pour Joomla, LimeSurvey et OwnCloud.

| Étape | Contenu | État |
| --- | --- | --- |
| 1 | Code caché dans la base | Développé : [chantier séparé](PRÉ-ARCHIVAGE_CHANTIER_CODE_CACHE_BDD.md) |
| 2 | Comptes à privilèges | En attente de MetaWeb |
| 3 | Journaux | En attente de MetaWeb |
| 4 | Corrections proposées | En attente de MetaWeb |
| 5 | Blocage des tables sensibles | En attente de MetaWeb |

L’étape 1 ne dépend d’aucun outil : elle a été développée sans attendre MetaWeb.

Ce chantier fixe les besoins et les grands principes. Chaque étape sera détaillée, ou séparée dans son propre chantier, avant son
développement.

## Pourquoi attendre MetaWeb

[MetaWeb](README.md#road-map) est la base de référence des outils web, développée dans un projet séparé.

Aujourd’hui, les tables, les champs et les groupes à contrôler sont écrits dans les scripts autonomes et leurs trois configurations.
Les recopier dans l’interface poserait plusieurs problèmes :

- **Versions :** un champ peut manquer ou changer de nom. Les scripts échouent alors sur certaines requêtes.
- **Erreurs déjà relevées :** GhostRider appelle par exemple `account` une table d’OwnCloud nommée `accounts`.
- **Nouveaux outils :** chaque outil ajouté demanderait un nouveau script.
- **Doublons :** les mêmes règles existeraient dans GhostRider et dans MetaWeb.

Avec MetaWeb, GhostRider aurait une seule recherche, et les différences entre outils seraient des données.

## Ce que MetaWeb doit fournir

| Besoin | Étapes | Dans MetaWeb au 28 décembre 2026 |
| --- | --- | --- |
| Tables et champs de chaque version | 2 à 5 | Prévu. Deux versions de Joomla relevées, aucune de LimeSurvey ni d’OwnCloud |
| [Description des comptes et des droits](#comptes-et-droits) | 2 | **À ajouter** |
| [Description des journaux](#journaux) | 3 | **À ajouter** |
| Champs à surveiller et champs à ne pas vider | 4 | Présents pour Joomla, LimeSurvey et OwnCloud |
| Tables à bloquer | 5 | Présentes pour Joomla, LimeSurvey et OwnCloud |

Une version non relevée ne doit jamais être prise pour une version sans table. GhostRider vérifie toujours les tables et les champs
réellement présents dans la base du site.

### Comptes et droits

Pour chaque outil, et par branche si cela change :

- table des comptes, et champs de l’identifiant, du nom, de l’adresse électronique, de la date de création, de la dernière connexion et
  de la réinitialisation du mot de passe ;
- façon de reconnaître un compte désactivé ;
- façon de reconnaître un administrateur ;
- information absente : OwnCloud 10 n’enregistre par exemple pas la date de création d’un compte.

Les trois outils connus montrent que cette description ne tient pas en un seul champ :

| Outil | Administrateur | Compte désactivé |
| --- | --- | --- |
| Joomla | Appartenance à un groupe, par `user_usergroup_map` | `users.block = 1` |
| LimeSurvey | Permission globale `superadmin` dans `permissions` | Date `users.expires` dépassée |
| OwnCloud | Appartenance au groupe `admin`, par `group_user` | Réglage `enabled` à `false` dans `preferences` |

Pour Joomla, les scripts autonomes reconnaissent les groupes à leur nom, en français ou en anglais. Un groupe renommé leur échappe.
**Proposition :** partir du droit d’administration réellement donné au groupe, enregistré dans la base du site.

### Journaux

Pour chaque outil et chaque branche :

- table du journal et champs de la date, du compte, de l’adresse IP, de l’événement et de l’objet concerné ;
- événements utiles : connexion réussie, connexion refusée, compte créé ou modifié, extension installée, menu ou module modifié ;
- durée de conservation par défaut et réglage qui active le journal.

Joomla a un vrai journal d’actions, `action_logs`. LimeSurvey et OwnCloud n’enregistrent surtout que les tentatives refusées, selon leur
version. Un journal vide ou absent ne prouve donc rien.

### Règles de protection

Elles existent déjà dans MetaWeb, reprises des configurations autonomes :

- tables où bloquer l’ajout, la modification ou la suppression ;
- champs **à surveiller**, où chercher un contenu suspect ;
- champs **à ne pas vider**, car ils contiennent aussi de vrais réglages.

## Étape 2 : comptes à privilèges

**But :** repérer un compte administrateur ajouté ou modifié par un pirate.

- Lister les administrateurs : identifiant, groupes, date de création, dernière connexion, actif ou non.
- Mettre en avant les comptes créés récemment, jamais connectés, ou créés après une date choisie par l’utilisateur, par exemple celle du
  piratage.
- Lister les groupes qui donnent des droits d’administration.
- Signaler les comptes administrateurs partageant une même adresse électronique.

Un compte ancien ou inactif est seulement signalé. Contrairement aux scripts autonomes, aucune désactivation en série n’est proposée :
un compte inactif n’est pas forcément piraté.

## Étape 3 : journaux

**But :** comprendre ce qui s’est passé, et quand.

- Connexions réussies des administrateurs, avec leur date et leur adresse IP.
- Connexions refusées, regroupées par compte et par adresse IP.
- Actions sensibles : comptes, extensions, modèles, menus et modules.
- Période réellement couverte par le journal, avec sa première et sa dernière date.

Les journaux peuvent être volumineux. Reprendre la lecture par lots de Scan BDD, avec sa limite de 45 secondes, son arrêt et sa
couverture.

## Étape 4 : corrections proposées

**But :** aider à corriger les alertes, sans que GhostRider modifie la base.

- L’utilisateur coche des alertes dans « Contenus suspects », puis produit un fichier SQL.
- GhostRider n’exécute jamais ce fichier, comme pour le script SSH de Nettoyages.
- Chaque proposition commence par la requête qui affiche l’enregistrement concerné et par le rappel de faire une sauvegarde.
- **Champ à ne pas vider :** aucune modification n’est proposée, seulement la consultation.
- **Autre champ :** retirer le seul fragment suspect. Ne jamais proposer de vider le champ entier, ce que font les scripts autonomes.
- **Contenu codé ou en JSON :** retirer un fragment peut rendre la valeur illisible. Proposer seulement la consultation.
- **Valeur changée depuis la recherche :** la requête ne doit alors rien modifier. Prévoir cette vérification dans sa condition.

Cette étape demande de relire la valeur dans la base au moment de produire le fichier : l’extrait enregistré dans Excel est trop court
et peut être masqué.

## Étape 5 : blocage des tables sensibles

**But :** empêcher une nouvelle infection en bloquant les modifications des tables rarement modifiées, comme les menus, les modules et les
extensions.

- Produire un fichier SQL de blocage et un fichier SQL de déblocage, jamais exécutés par GhostRider.
- S’appuyer sur des déclencheurs, comme les scripts autonomes. Leur nom et leur contenu doivent rester reconnus par
  l’[étape 1](PRÉ-ARCHIVAGE_CHANTIER_CODE_CACHE_BDD.md#blocages-proposés-par-le-mode-autonome).
- Ne proposer que les tables présentes dans la base du site.
- Expliquer les conséquences : tant que le blocage est actif, l’administration du site ne peut plus modifier ces éléments, et une mise à
  jour de l’outil peut échouer.
- Prévoir PostgreSQL, où un déclencheur appelle une fonction.

**Proposition :** placer ce fichier dans la page Protection (en test), et non dans Scan BDD. Il protège, il ne recherche rien.

## Données personnelles et secrets

- **Comptes :** les identifiants et les adresses électroniques sont des données personnelles. Ne lire que ce qui est nécessaire et avertir
  l’utilisateur avant qu’il ne partage le fichier Excel.
- **Adresses IP :** elles sont aussi des données personnelles.
- **Mots de passe, jetons et sessions :** ils ne sont ni affichés ni enregistrés, même hachés. Les scripts autonomes exportent une partie
  des jetons et des sessions : cette fonction n’est pas reprise.
- **MetaWeb :** GhostRider y lit des règles. Il n’y envoie aucune donnée d’un site, ni son nom, ni la liste de ses comptes.
- **Journal du scan :** des nombres seulement.

## Règles à respecter

- Aucune écriture dans la base du site. Les fichiers SQL sont proposés, jamais exécutés.
- GhostRider continue de fonctionner sans MetaWeb. Ces contrôles sont alors indiqués comme non disponibles, jamais comme réussis.
- Outil ou version non renseignés, ou inconnus de MetaWeb : l’indiquer clairement, sans deviner.
- Les scripts autonomes restent inchangés.
- Scan BDD n’est plus en test depuis le 29 décembre 2026. Reste à décider si ces nouveaux contrôles, eux, le seront au début.

## Questions à trancher

- [ ] **Lecture de MetaWeb :** GhostRider lit-il un fichier produit depuis MetaWeb et livré avec l’exécutable, ou la base en ligne ?
  Proposition : le fichier, comme pour le catalogue actuel. Il ne demande ni accès, ni connexion.
- [ ] **Version de l’outil :** suffit-il d’utiliser celle de la page Sites, ou faut-il la reconnaître dans la base du site ? Proposition :
  utiliser celle de la page Sites et vérifier que les tables attendues existent.
- [ ] **Outil de la base :** une base peut avoir un autre outil que son site, mais aucune version n’est alors enregistrée. Faut-il ajouter ce
  champ ?
- [ ] **Premier outil :** Proposition : Joomla, le seul déjà relevé dans MetaWeb et le seul à avoir un vrai journal d’actions.
- [ ] **Affichage des étapes 2 et 3 :** dans la page Scan BDD, ou dans une page à part ? La page contient déjà plusieurs tableaux.

## Conditions pour commencer

- [ ] MetaWeb décrit les comptes et les droits d’au moins un outil, pour l’étape 2.
- [ ] MetaWeb décrit les journaux de cet outil, pour l’étape 3.
- [ ] Les structures des versions utilisées par les sites de l’auteur sont relevées.
- [ ] La façon dont GhostRider lit MetaWeb est décidée.
- [ ] Les questions ci-dessus sont tranchées, puis chaque étape est détaillée.

Les étapes 4 et 5 utilisent des règles déjà présentes dans MetaWeb. Elles pourraient donc commencer dès que la lecture de MetaWeb est
décidée.
