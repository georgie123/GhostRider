# Chantier référentiels de GhostRider

**État au 27 décembre 2026 : conception à discuter, rien n’est créé. Les choix marqués « Proposition » ne sont pas validés.**

Ce chantier conçoit une seule base PostgreSQL, `referentiels_ghostrider`, avec trois schémas :

- `outils_web` : les outils web et la structure de leurs bases. Première entrée prioritaire de la [road map](README.md#road-map) ;
- `fichiers_blanchis` : les fichiers blanchis, leur empreinte et leur provenance. Partie « fichiers blanchis » de la deuxième entrée ;
- `fichiers_infectes` : les fichiers infectés, leur empreinte, leur contenu chiffré et les alertes trouvées. Autre partie de la deuxième
  entrée.

Il réunit depuis le 27 décembre 2026 les anciens chantiers « base de référence » et « stockage des fichiers infectés ».

## Sommaire

- [Objectif](#objectif)
- [Point de départ](#point-de-départ)
- [Décisions prises](#décisions-prises)
- [Une base, trois schémas](#une-base-trois-schémas)
- [Stocker les structures par version](#stocker-les-structures-par-version)
  - [Le problème](#le-problème)
  - [Solutions comparées](#solutions-comparées)
  - [Principe retenu](#principe-retenu)
  - [Exemple](#exemple)
  - [Empreintes](#empreintes)
  - [Volume mesuré](#volume-mesuré)
  - [Plusieurs SGBD](#plusieurs-sgbd)
- [Tables du schéma `outils_web`](#tables-du-schéma-outils_web)
  - [Schéma](#schéma)
  - [Catalogue](#catalogue)
  - [Types de sites](#types-de-sites)
  - [Structures](#structures)
  - [Vue de lecture](#vue-de-lecture)
  - [Règles de protection](#règles-de-protection)
  - [Configurations par défaut](#configurations-par-défaut)
- [Relever les structures](#relever-les-structures)
- [Fichiers blanchis](#fichiers-blanchis)
  - [Fonctionnement actuel](#fonctionnement-actuel)
  - [Tables du schéma `fichiers_blanchis`](#tables-du-schéma-fichiers_blanchis)
  - [Provenance](#provenance)
  - [Contenu des fichiers](#contenu-des-fichiers)
  - [Chargement](#chargement)
  - [Retirer un fichier](#retirer-un-fichier)
- [Fichiers infectés](#fichiers-infectés)
  - [Fichiers concernés](#fichiers-concernés)
  - [Tables du schéma `fichiers_infectes`](#tables-du-schéma-fichiers_infectes)
  - [Pourquoi dans PostgreSQL](#pourquoi-dans-postgresql)
  - [Contenu chiffré](#contenu-chiffré)
  - [Taille maximale](#taille-maximale)
  - [Fichiers contenant des accès](#fichiers-contenant-des-accès)
  - [Envoi et récupération](#envoi-et-récupération)
  - [Fichier infecté et blanchi](#fichier-infecté-et-blanchi)
- [Hébergement](#hébergement)
- [Sécurité](#sécurité)
- [Questions à trancher](#questions-à-trancher)
- [Règles à respecter](#règles-à-respecter)
- [Points d’attention](#points-dattention)
  - [Fichier JSON de GhostRider](#fichier-json-de-ghostrider)
- [Étapes proposées](#étapes-proposées)
- [Contrôles](#contrôles)
- [Critères de recette](#critères-de-recette)

## Objectif

Concevoir une base qui réunit ce que GhostRider doit savoir reconnaître :

- les outils web : versions, tables, champs, index, règles de protection et configurations par défaut ;
- les fichiers blanchis, déjà vérifiés par l’auteur ;
- les fichiers infectés, déjà mis en quarantaine.

Elle doit pouvoir répondre à ces questions :

- quelles tables et quels champs contient telle version de tel outil ?
- qu’est-ce qui change entre deux versions ?
- quelles versions ont exactement cette structure ?
- ce fichier a-t-il été blanchi, quand, pourquoi, et de quel outil vient-il ?
- ce fichier a-t-il déjà été trouvé infecté, et quelles alertes l’avaient signalé ?

Le chantier porte uniquement sur la conception de la base. Les règles d’envoi, de
récupération et de sécurité sont décrites pour la suite, mais leur développement dans GhostRider n’en fait pas partie.

À long terme, garder les fichiers infectés doit permettre de les retrouver, de les étudier et d’améliorer les motifs de recherche.

## Point de départ

| Source existante | Contenu | Reprise |
| --- | --- | --- |
| `interface/ressources/base_connaissance.json` | 125 outils, 34 116 versions, 20 hébergeurs, 101 formules | Directe |
| Modèles Joomla, LimeSurvey et OwnCloud de `configs/` | 66 tables figées ou exclues, 23 champs sensibles | Directe |
| Structures des tables | Rien | À relever |
| Configurations par défaut | Rien | À relever |
| Répertoire de blanchiment du poste de l’auteur | Fichiers déjà blanchis, sans provenance ni motif | Chargement manuel, plus tard |
| Quarantaine confirmée du poste de l’auteur | Fichiers infectés, par site et par lot | Chargement manuel, plus tard |

Le catalogue compte 1 804 branches et 38 catégories d’outils. Certaines catégories se recoupent, comme « CMS », « CMS / blog »
et « CMS headless ».

## Décisions prises

- 27 décembre 2026 : stocker les structures par [définitions partagées](#principe-retenu), solution D. Une définition identique
  n’est enregistrée qu’une fois.
- 27 décembre 2026 : ajouter une [vue de lecture](#vue-de-lecture), pour consulter une version sans relier les tables à la main.
- 27 décembre 2026 : prévoir [plusieurs SGBD](#plusieurs-sgbd), car un même outil peut être installé sur des systèmes différents.
  Leur liste est ouverte, MySQL et MariaDB sont séparés, et les SGBD acceptés sont notés pour chaque branche.
- 27 décembre 2026 : dans `outils_web`, décrire seulement les bases de données. Les répertoires et les fichiers des outils n’en
  font pas partie.
- 27 décembre 2026 : commencer par Joomla uniquement, pour tester le modèle. Les autres outils restent au catalogue.
- 27 décembre 2026 : relever [les 181 versions de Joomla](#relever-les-structures) du catalogue, branches 2 à 6.
- 27 décembre 2026 : relever Joomla sur MySQL, MariaDB et PostgreSQL. Une version qui n’accepte pas un de ces SGBD est notée comme
  telle, sans relevé.
- 27 décembre 2026 : traiter une [extension](#catalogue) comme un outil rattaché à son outil parent, sans table séparée.
- 27 décembre 2026 : regrouper les 38 catégories en [12 types de sites](#types-de-sites), en gardant la catégorie d’origine.
- 27 décembre 2026 : PostgreSQL remplace la base Access comme source du catalogue. Après la reprise, le catalogue est modifié
  seulement dans PostgreSQL. La base Access est gardée en archive.
- 27 décembre 2026 : charger les [fichiers blanchis](#chargement) plus tard, manuellement. Aucune reprise automatique du répertoire de
  blanchiment.
- 27 décembre 2026 : charger aussi les [fichiers infectés](#fichiers-concernés) plus tard, manuellement, et seulement ceux dont la
  quarantaine a été confirmée.
- 27 décembre 2026 : garder le nom d’un fichier infecté et son [chemin dans l’outil](#tables-du-schéma-fichiers_infectes), relu avant
  l’ajout.
- 27 décembre 2026 : ne pas enregistrer le contenu d’un [fichier infecté contenant des accès](#fichiers-contenant-des-accès). Garder
  l’empreinte, le chemin et les alertes.
- 27 décembre 2026 : un [fichier à la fois infecté et blanchi](#fichier-infecté-et-blanchi) reste suspect jusqu’à la décision de
  l’auteur.
- 27 décembre 2026 : [retirer un fichier](#retirer-un-fichier) ajouté par erreur le marque comme retiré et efface son contenu, pour les
  fichiers blanchis comme pour les fichiers infectés.
- 27 décembre 2026 : limiter le contenu enregistré à [5 Mo par fichier](#taille-maximale).
- 27 décembre 2026 : héberger la base en ligne dès le départ, sans passer par une base locale.
- 27 décembre 2026 : choisir [alwaysdata](#hébergement) comme hébergeur. Aucun fichier infecté n’y est envoyé sans son accord écrit.
- 27 décembre 2026 : créer une seule base, `referentiels_ghostrider`, avec un schéma `outils_web` et un schéma `fichiers_blanchis`.
- 27 décembre 2026 : enregistrer en base les fichiers blanchis, avec leur empreinte, et leur provenance quand elle est connue.
- 27 décembre 2026 : pour un [fichier blanchi sensible](#contenu-des-fichiers), enregistrer seulement l’empreinte, jamais le contenu.
- 27 décembre 2026 : enregistrer aussi en base les fichiers infectés, avec leur contenu, dans un troisième schéma. Le contenu est
  dans un champ `bytea`, avec une [taille maximale par fichier](#taille-maximale).
- 27 décembre 2026 : réserver le stockage des fichiers infectés à l’auteur pour commencer. L’ouvrir à d’autres demanderait un serveur
  intermédiaire, des comptes et une validation des ajouts.
- 27 décembre 2026 : [chiffrer les fichiers infectés](#contenu-chiffré) sur le poste, avant l’envoi, avec une clé de secours conservée
  hors du poste.

## Une base, trois schémas

| Schéma | Contenu | Alimentation |
| --- | --- | --- |
| `outils_web` | Outils, versions, structures, règles, configurations | Relevés sur des installations officielles |
| `fichiers_blanchis` | Fichiers vérifiés, empreintes, provenances | Décisions de l’auteur |
| `fichiers_infectes` | Fichiers infectés, empreintes, contenus chiffrés, alertes | Quarantaines confirmées |

- **Une seule base :** un fichier peut être relié directement à une version du catalogue, et PostgreSQL vérifie ce lien.
  Il ne sait pas le faire entre deux bases.
- **Trois schémas :** les droits et les sauvegardes peuvent être différents, et chaque partie évolue sans gêner l’autre.
- **Lien à sens unique :** les deux schémas de fichiers utilisent `outils_web`, jamais l’inverse.
- **Blanchis et infectés séparés :** un compte peut lire les empreintes blanchies sans accéder au moindre fichier infecté.

## Stocker les structures par version

### Le problème

Recopier toutes les tables pour chaque version serait très lourd, alors que deux versions voisines ont presque toujours les
mêmes tables. Avec 60 tables de 10 champs, les 34 116 versions donneraient plus de 20 millions de lignes, presque toutes
identiques.

### Solutions comparées

| Solution | Avantage | Inconvénient |
| --- | --- | --- |
| A. Tout recopier pour chaque version | Très simple | Des millions de lignes répétées |
| B. Dire « de telle version à telle version » pour chaque champ | Peu de lignes | Faux quand plusieurs branches avancent en parallèle |
| C. Enregistrer seulement les changements d’une version à l’autre | Peu de lignes | Il faut rejouer tout l’historique pour lire une version |
| D. Partager les définitions identiques, comme le fait Git | Peu de lignes, lecture directe, toujours exact | Une empreinte à calculer pour chaque relevé |

**Pourquoi pas B :** pour 105 outils sur 125, l’ordre des numéros de version ne suit pas toujours l’ordre des dates. Un champ
ajouté le même jour en 4.4.7 et en 5.0.2 serait attribué à tort à la 5.0.0, sortie avant.

**Décision : la solution D.**

### Principe retenu

```text
Version  →  Structure  →  Tables  →  Définition (champs et index)
```

- **Une définition** décrit les champs et les index d’une table. Elle n’est stockée qu’une fois, même si cent versions
  l’utilisent.
- **Une structure** est une liste de tables, chacune avec sa définition. Elle est partagée par toutes les versions identiques.
- **Une version** pointe vers sa structure. Si rien n’a changé, une seule ligne suffit pour l’ajouter.

Comparer deux versions revient à comparer les numéros de leurs définitions, sans lire les champs.

### Exemple

Exemple fictif : la 5.0.1 ne change rien, la 5.1.0 ajoute un champ à `users`.

| Version | Structure |
| --- | --- |
| 5.0.0 | S1 |
| 5.0.1 | S1 |
| 5.1.0 | S2 |

| Structure | Table | Définition |
| --- | --- | --- |
| S1 | `content` | D1 |
| S1 | `users` | D2 |
| S2 | `content` | D1 |
| S2 | `users` | **D3** |

Seule D3 est nouvelle. Les champs de `content` ne sont enregistrés qu’une fois pour les trois versions.

### Empreintes

Une empreinte SHA-256 permet de savoir si une définition ou une structure existe déjà.

- **Définition :** calculée sur les champs, dans l’ordre, et sur les index triés par nom. Le nom de la table n’en fait pas partie.
- **Structure :** calculée sur la liste triée des noms de tables et des empreintes de leurs définitions.

Avant le calcul, écrire les informations toujours de la même façon : types en minuscules, sans largeur d’affichage des
entiers (`int(11)` devient `int`), et valeurs par défaut sous une forme unique. Retirer le préfixe du site du nom des tables **et du
nom des index** : dans PostgreSQL, il figure dans les deux. Sinon, deux tables identiques auraient deux empreintes.

Une définition n’est jamais modifiée. Un changement crée une nouvelle définition.

### Volume mesuré

Essai du 27 décembre 2026 sur PostgreSQL 16, avec le vrai catalogue et des **structures fictives** : 60 tables, 10 champs et
3 index par table, pour chacune des 34 116 versions. Hypothèses : 3 tables changent à chaque branche, et 1 table toutes les
5 versions.

| Mesure | Solution A, calculée | Solution D, mesurée |
| --- | --- | --- |
| Lignes de champs | 20 469 600 | 184 260 |
| Taille | plus de 2 Go pour les seuls champs (estimation) | 87 Mo pour toute la base |

Lire les 600 champs d’une version, ou trouver les tables différentes entre deux versions, prend moins d’une milliseconde.

Les vrais volumes dépendront des outils. Beaucoup n’ont pas de base de données, comme Bootstrap ou React. À remesurer après les
premiers relevés.

### Plusieurs SGBD

Un même outil peut être installé sur des systèmes différents : MySQL, MariaDB, PostgreSQL, et parfois SQLite, SQL Server ou Oracle.
Une version a donc **une structure par SGBD**.

| Cas | Dans la base |
| --- | --- |
| Nouveau SGBD | Une ligne de plus dans `sgbd`, sans changer les tables |
| SGBD accepté par une branche | Une ligne dans `branches_sgbd` |
| SGBD accepté, mais structure non relevée | Ligne dans `branches_sgbd`, rien dans `structures_versions` |
| SGBD non accepté | Aucune ligne dans `branches_sgbd`, si la branche a été vérifiée |

- **Par branche :** les SGBD acceptés changent au fil des versions. Joomla 3 acceptait SQL Server, plus Joomla 4. À vérifier sur la
  documentation officielle au moment du relevé.
- **MySQL et MariaDB séparés :** ils décrivent différemment une même table. MariaDB enregistre par exemple un champ `JSON` en
  `longtext`.
- **Définitions non partagées entre SGBD :** les types diffèrent vraiment, comme `tinyint` et `smallint`. Pour comparer deux SGBD,
  utiliser le nom des champs et leur famille.
- **Règles et configurations communes :** elles désignent les tables et les paramètres par leur nom, quel que soit le SGBD.
- **Volume :** il augmente à peu près avec le nombre de SGBD relevés par outil. La mesure ci-dessus porte sur un seul.

## Tables du schéma `outils_web`

Dix-huit tables.

### Schéma

![Schéma des dix-huit tables prévues et de leurs liens](ressources/images/maquettes/referentiels-outils-web.svg)

- **Clé :** champ en gras qui identifie la ligne, seul ou avec les autres champs « clé » de la table.
- **Lien :** champ qui renvoie vers une autre table.
- **Trait :** une ligne du côté de la barre correspond à plusieurs lignes du côté de la fourche. Par exemple, une définition
  peut servir à plusieurs structures.

Les hébergeurs sont indépendants des outils. Les règles de protection désignent les tables et les champs par leur nom, sans lien
avec les structures, car elles valent pour toutes les versions.

### Catalogue

| Table | Contenu | Unicité |
| --- | --- | --- |
| `types_sites` | Les 12 [types de sites](#types-de-sites) | Nom |
| `outils` | Outil, type de site, catégorie d’origine, langage, site officiel, présence d’une base de données, outil parent | Nom |
| `outils_branches` | Branches de chaque outil | Outil et branche |
| `outils_versions` | Version, branche, date de publication | Outil et version |
| `sgbd` | MySQL, MariaDB, PostgreSQL, etc. | Code |
| `branches_sgbd` | SGBD acceptés par chaque branche, origine et date du relevé | Outil, branche et SGBD |
| `hebergeurs` | Hébergeur, pays du siège, site officiel | Nom |
| `hebergeurs_formules` | Formules de chaque hébergeur | Hébergeur et formule |

**Outil parent :** une extension est un outil rattaché à un autre, avec ses propres versions et structures. Le cas existe déjà :
WooCommerce est une extension de WordPress. Les règles Joomla citent aussi des tables d’extensions, comme `fabrik_lists` et
`kunena_categories`.

Pour le test, créer la fiche de cinq extensions de Joomla et y rattacher leurs règles : Fabrik, SP Page Builder, Kunena, Akeeba Backup
et JCE. Relever leurs versions et leurs structures plus tard : certaines sont payantes ou n’ont pas toutes leurs archives en ligne.

### Types de sites

| Type de site | Outils | Catégories d’origine |
| --- | --- | --- |
| Frameworks web | 34 | Framework web, Micro-framework web, Plateforme low-code web, Générateur de site / framework web |
| CMS et blogs | 33 | CMS, CMS / blog, CMS headless, CMS sans base de données, CMS / PIM / DXP |
| Bibliothèques front-end | 10 | Framework front-end, Bibliothèque front-end, Éditeur web, Gestion des cookies |
| Générateurs de sites statiques | 9 | Générateur de site statique |
| Gestion et facturation | 9 | Gestion de projet, CRM, ERP / CRM, Facturation, Gestion d'adhérents, Gestion de parc / helpdesk, Dossier médical |
| E-commerce | 7 | E-commerce, E-commerce (extension WordPress) |
| Forums et réseaux sociaux | 6 | Forum, Réseau social |
| Fichiers et médias | 5 | Cloud / partage de fichiers, Galerie photo, Collections / patrimoine, Partage de texte |
| Wikis et documentation | 4 | Wiki, Wiki / documentation |
| Messagerie et marketing | 4 | Webmail, Lettres d'information, Marketing automation, Statistiques web |
| Formation et questionnaires | 3 | Plateforme d'apprentissage (LMS), Questionnaires en ligne |
| Administration | 1 | Administration de bases de données |

La catégorie d’origine reste dans `outils`, car elle est plus précise que le type. LimeSurvey est ainsi de type « Formation et
questionnaires », avec la catégorie « Questionnaires en ligne ».

### Structures

| Table | Contenu | Unicité |
| --- | --- | --- |
| `definitions` | SGBD et empreinte | SGBD et empreinte |
| `definitions_champs` | Position, nom, type, famille, valeur vide autorisée, valeur par défaut | Définition et nom du champ |
| `definitions_index` | Nom, type et champs de l’index, dans l’ordre | Définition et nom de l’index |
| `structures` | Outil, SGBD et empreinte | Outil, SGBD et empreinte |
| `structures_tables` | Tables d’une structure et leur définition | Structure et nom de la table |
| `structures_versions` | Structure de chaque version, origine et date du relevé, vérifiée ou déduite | Version et SGBD |

- **Familles de champs :** les sept du [scan BDD](PRÉ-ARCHIVAGE_CHANTIER_SCAN_BDD.md#compter-les-champs-par-type-et-les-index).
- **Types d’index :** primaire, unique, non unique ou spatial.
- **SGBD :** chaque structure et chaque définition appartient à un seul [SGBD](#plusieurs-sgbd).
- **Vérifiée ou déduite :** une structure relevée sur la version elle-même est vérifiée. Si elle est reprise d’une version voisine,
  elle est déduite, et cela doit se voir.
- **Version sans structure :** elle n’a pas été relevée. Ne jamais l’interpréter comme « aucune table ».

### Vue de lecture

La vue `v_structures` réunit les informations dispersées par le partage des définitions. Elle donne une ligne par champ : outil,
version, SGBD, table, position, champ, type, famille, valeur vide autorisée, valeur par défaut, vérifiée ou déduite.

Elle ne stocke rien et ne sert qu’à la lecture. Toujours la filtrer par outil et par version : sans filtre, elle déplie toutes les
versions, soit des millions de lignes.

### Règles de protection

| Table | Contenu | Unicité |
| --- | --- | --- |
| `regles_tables` | Ajout, modification et suppression figés, table exclue, motif | Outil et table |
| `regles_champs` | Champs sensibles, motif | Outil, table et champ |

Une table « figée totalement » dans les modèles actuels a les trois blocages. Les règles valent pour toutes les versions d’un outil.

### Configurations par défaut

| Table | Contenu | Unicité |
| --- | --- | --- |
| `parametres` | Nom, emplacement (fichier ou table), secret ou non, description | Outil, emplacement et nom |
| `parametres_valeurs` | Valeur par défaut, valeur conseillée, motif | Paramètre et branche |

Les valeurs sont données par branche, car elles changent rarement d’une version corrective à l’autre. À confirmer avec les
premiers relevés.

## Relever les structures

Pour chaque version, en local et sans aucun site réel :

1. Installer la version officielle sur une base vide, une fois par SGBD à relever.
2. Lire la description des tables, des champs et des index, sans lire leur contenu.
3. Retirer le préfixe et calculer les empreintes.
4. Si la structure est connue, y rattacher la version. Sinon, l’ajouter avec ses seules nouvelles définitions.

Utiliser toujours la même version de serveur pour un SGBD et la noter dans l’origine du relevé : la description d’une table peut
changer d’une version de serveur à l’autre.

Relever d’abord les 181 versions de Joomla :

| Branche | Versions | Dernière |
| --- | --- | --- |
| 2 | 7 | 2.5.28 |
| 3 | 89 | 3.10.12 |
| 4 | 42 | 4.4.14 |
| 5 | 32 | 5.4.10 |
| 6 | 11 | 6.2.0 |

Commencer par les branches 5 et 6, les plus simples à installer, puis remonter vers les anciennes.

**Anciennes versions, proposition :** les installer entièrement demanderait de vieux PHP. Exécuter plutôt les scripts SQL officiels
fournis dans l’archive de chaque version, qui créent les tables sans PHP. Vérifier sur au moins une version par branche que le
résultat est identique à celui d’une installation complète.

Toutes les versions de Joomla étant relevées, aucune structure n’est déduite. Pour les prochains outils, si la première et la
dernière version d’une branche ont la même structure, celles du milieu pourront être déduites en attendant leur relevé.

## Fichiers blanchis

### Fonctionnement actuel

Blanchir un fichier le copie dans un répertoire commun à tous les sites. Les scans calculent l’empreinte SHA-256 de ces copies et
écartent tout fichier au contenu identique, quels que soient son nom et son chemin.

Rien n’indique aujourd’hui d’où vient un fichier blanchi, ni pourquoi il l’a été.

### Tables du schéma `fichiers_blanchis`

Trois tables.

![Schéma des trois tables de fichiers blanchis et de leurs liens avec les outils](ressources/images/maquettes/referentiels-fichiers-blanchis.svg)

| Table | Contenu | Unicité |
| --- | --- | --- |
| `fichiers` | Empreinte SHA-256, taille, sensible ou non, date et motif du blanchiment, date et motif du retrait | Empreinte |
| `fichiers_contenus` | Contenu du fichier, à part pour garder des listes légères | Fichier |
| `fichiers_provenances` | Nom, chemin dans l’outil, outil, version, source et date du relevé | Fichier, outil, version et chemin |

Un même contenu n’est enregistré qu’une fois, même s’il est blanchi sur plusieurs sites ou sous plusieurs noms.

### Provenance

- **Inconnue au départ :** le fichier n’a alors aucune ligne dans `fichiers_provenances`. Elle s’ajoute plus tard, sans modifier le
  fichier.
- **Plusieurs provenances possibles :** un même fichier existe souvent dans plusieurs versions, ou dans plusieurs outils.
- **Outil connu, version inconnue :** la version reste vide.
- **Extension :** c’est un outil du catalogue, [rattaché à un outil parent](#catalogue).
- **Source :** où la provenance a été vérifiée, par exemple l’archive officielle d’une version. La retrouver dans une archive officielle
  confirme aussi que le blanchiment était justifié.
- **Site d’origine :** ne pas l’enregistrer. La provenance désigne l’outil, pas le site où le fichier a été trouvé.

### Contenu des fichiers

L’empreinte suffit aux scans. Garder aussi le contenu permet de relire une décision, de repasser les fichiers blanchis dans une
nouvelle liste de motifs et de rechercher leur provenance plus tard.

- **Fichiers sensibles :** ne jamais enregistrer le contenu d’un fichier de configuration ou d’un fichier contenant des accès, comme
  `configuration.php` ou `.env`. Garder seulement son empreinte. Le champ `sensible` le signale, pour que le contenu ne soit pas ajouté
  plus tard par erreur. En cas de doute, traiter le fichier comme sensible.
- **Fichier trop gros :** au-delà de la [taille maximale](#taille-maximale), garder seulement l’empreinte.

### Chargement

L’auteur charge les fichiers blanchis lui-même, plus tard. Le schéma est donc créé vide.

- Un fichier chargé sans provenance ni motif reste accepté : ces informations peuvent être ajoutées ensuite.
- Le répertoire de blanchiment actuel reste en place, et les scans continuent de s’en servir.

### Retirer un fichier

Un fichier blanchi par erreur est écarté sur **tous** les sites. C’est le risque principal de ce schéma.

- Retirer un fichier remplit la date et le motif du retrait, sans supprimer la ligne : l’historique reste lisible.
- Son contenu est effacé en même temps, dans la même opération. S’il est retiré par erreur, l’auteur peut le recharger.
- Le contenu effacé reste dans les sauvegardes déjà faites, jusqu’à leur remplacement.
- Un fichier retiré n’est plus considéré comme blanchi.
- Seul l’auteur ajoute ou retire des fichiers. Un accès en lecture ne permet aucune modification.

## Fichiers infectés

### Fichiers concernés

L’auteur charge les fichiers lui-même, plus tard. Le schéma est donc créé vide.

- **Quarantaine confirmée :** les fichiers sont dans `_Quarantaine GhostRider`, par site et par lot. L’auteur les a cochés, puis a
  confirmé le nettoyage : c’est la source la plus sûre.
- **Fichiers suspects d’un scan :** ce sont seulement des alertes. Ils ne sont pas tous infectés, et ne sont donc pas enregistrés.
- **Fichier restauré depuis la quarantaine :** il n’était peut-être pas infecté.
- **Fichiers protégés :** les `.htaccess` et les fichiers de configuration protégés ne vont jamais en quarantaine.

### Tables du schéma `fichiers_infectes`

Quatre tables, sur le même modèle que les fichiers blanchis.

![Schéma des quatre tables de fichiers infectés et de leurs liens avec les outils](ressources/images/maquettes/referentiels-fichiers-infectes.svg)

| Table | Contenu | Unicité |
| --- | --- | --- |
| `fichiers` | Empreinte SHA-256, taille, sensible ou non, date d’ajout, date et motif du retrait | Empreinte |
| `fichiers_contenus` | Contenu chiffré et référence de la clé utilisée, jamais la clé | Fichier |
| `fichiers_alertes` | Catégorie et motif qui ont signalé le fichier | Fichier, catégorie et motif |
| `fichiers_provenances` | Nom du fichier, chemin dans l’outil, outil et version du site touché, date du constat | Fichier, chemin, outil et version |

- **Empreinte :** calculée sur le fichier d’origine, avant chiffrement. C’est elle que les scans comparent.
- **Alertes :** elles montrent quels motifs repèrent vraiment des fichiers infectés, et lesquels manquent.
- **Provenance :** ni site, ni domaine, ni hébergeur.
- **Chemin :** à partir de la racine du site, par exemple `images/banners/.cache.php`. Il montre où les fichiers infectés se cachent, ce
  qui servira au futur script de protection. Jamais de chemin complet du poste ou du serveur.
- **Relecture du chemin :** un dossier peut porter le nom d’un client. Le script de chargement affiche donc le chemin avant l’ajout, et
  l’auteur peut le modifier ou l’effacer. Le nom seul est alors gardé.
- **Retrait :** un fichier ajouté par erreur, par exemple restauré depuis la quarantaine, est [marqué comme retiré](#retirer-un-fichier) et
  son contenu chiffré est effacé. L’empreinte, le chemin et les alertes restent.

### Pourquoi dans PostgreSQL

| Solution | Avantages | Inconvénients |
| --- | --- | --- |
| A. Stockage objet privé, compatible S3 | Prévu pour de nombreux fichiers, changement d’hébergeur possible | Un service de plus à ouvrir et à payer |
| B. Dans PostgreSQL | Un seul service | Base et sauvegardes vite volumineuses |
| C. Dépôt GitHub privé | Déjà utilisé pour le projet | Pas prévu pour cet usage, risque de signalement, historique difficile à effacer |
| D. Hébergement web classique | Souvent déjà payé | Antivirus de l’hébergeur, risque de suspension, fichiers exécutables en cas d’erreur |

**Solution retenue : B, PostgreSQL.** L’auteur est seul à l’utiliser, et les fichiers infectés sont le plus souvent de petits
scripts : volume à vérifier dans les quarantaines existantes. S’il devenait trop grand, les contenus pourraient passer dans un
stockage objet, en gardant les empreintes en base.

### Contenu chiffré

- **Chiffré sur le poste, avant l’envoi :** la base et ses sauvegardes ne contiennent jamais de code malveillant lisible. Sinon,
  l’antivirus du serveur pourrait bloquer ou supprimer des fichiers de PostgreSQL et abîmer toute la base.
- **Compressé avant d’être chiffré :** un contenu chiffré ne se compresse presque plus.
- **Table séparée :** consulter les empreintes et les alertes ne lit jamais les contenus.
- **Sauvegardes :** elles grossissent avec les contenus. Prévoir de sauvegarder ce schéma à part.

- **Clé de secours :** Windows lie ses secrets à une session et à un poste. Sans copie de la clé, les contenus sont perdus en cas de
  panne. Conserver une clé de secours hors du poste. Les empreintes et les alertes restent lisibles sans elle.
- **Méthode éprouvée :** utiliser une bibliothèque de chiffrement reconnue, jamais un procédé écrit pour GhostRider.

### Taille maximale

5 Mo par fichier, soit 5 000 000 octets, pour les fichiers blanchis comme pour les fichiers infectés. C’est la limite déjà utilisée par les
scans Joomla, LimeSurvey et OwnCloud pour les fichiers sans extension de code.

- **Mesure :** sur le fichier d’origine, avant compression et chiffrement.
- **Au-delà :** le contenu est refusé et le bilan l’indique. L’empreinte reste enregistrée, donc le fichier reste reconnu.

### Fichiers contenant des accès

Une copie comme `configuration.php.bak` peut contenir des mots de passe. Même chiffré, son contenu n’est jamais enregistré, comme pour
un fichier blanchi sensible.

- **Enregistré :** l’empreinte, le chemin et les alertes, avec le champ `sensible` à vrai.
- **Contrôle :** le script de chargement avertit si le nom ou le contenu évoque un accès. L’auteur confirme si le fichier est sensible.
  En cas de doute, le traiter comme sensible.
- **Sur le site :** changer les mots de passe trouvés dans un fichier infecté, car le pirate a pu les lire.

### Envoi et récupération

**Pour commencer :** un script Python lancé à la main. Il calcule l’empreinte, fait relire le chemin, chiffre le contenu et l’ajoute à la base, ce que pgAdmin
ne sait pas faire. Il sert aussi aux fichiers blanchis, sans le chiffrement.

**Plus tard, depuis GhostRider :**

- **Envoi :** depuis « Quarantaine locale », dans la page Nettoyages, sur sélection et après confirmation. Le message donne le
  nombre de fichiers et leur taille totale.
- **Envoi interrompu :** il peut être repris, sans doublon.
- **Récupération :** déchiffrer, vérifier l’empreinte, puis écrire dans un répertoire dédié de la zone fantôme.
- **Après récupération :** ne jamais ouvrir ni exécuter le fichier, ni le remettre dans la copie d’un site.

### Fichier infecté et blanchi

La même empreinte peut se retrouver dans les deux schémas, après une erreur de tri.

- **Règle :** l’ajout est accepté, et le fichier reste suspect tant que l’auteur n’a pas tranché. Une erreur de blanchiment serait bien plus grave,
  car elle masquerait le fichier sur tous les sites.
- **Vue `v_conflits` :** elle liste les empreintes actives dans les deux schémas. Elle doit rester vide.
- **Résolution :** retirer le fichier de l’un des deux schémas, avec un motif.

## Hébergement

La base est hébergée chez alwaysdata, société française. Informations relevées le 27 décembre 2026 par une recherche limitée à son site, sans
ouvrir les pages : à relire avant de souscrire.

| Sujet | Information relevée | Source |
| --- | --- | --- |
| Prix | Offre Plus, pack Small : 6 € HT par mois, ou 5 € HT avec paiement annuel | [Tarifs](https://help.alwaysdata.com/fr/docs/admin-facturation/facturation/prix-cloud-public/) |
| Espace | 50 Go, fichiers, e-mails et bases compris. Pack suivant : 100 Go | [Tarifs](https://help.alwaysdata.com/fr/docs/admin-facturation/facturation/prix-cloud-public/) |
| PostgreSQL | Versions 16, 17 et 18, 50 connexions simultanées par utilisateur | [PostgreSQL](https://help.alwaysdata.com/fr/docs/hebergement-web/bases-de-donnees/postgresql/) |
| Accès | Ouvert depuis Internet. Il ne peut être fermé que dans l’offre Max. Connexion SSL possible | [PostgreSQL](https://help.alwaysdata.com/fr/docs/hebergement-web/bases-de-donnees/postgresql/) |
| Sauvegardes | Quotidiennes, dans un autre centre de données, gardées de 7 à 30 jours selon le pack | [Offres](https://www.alwaysdata.com/fr/offers/) |
| Conditions | Interdisent de favoriser la diffusion de virus et permettent une suspension sans préavis en cas de danger pour la sécurité | [Contrat](https://www.alwaysdata.com/fr/contrat/36/) |

- **Fichiers infectés :** aucun texte trouvé ne parle de leur stockage chiffré à des fins d’analyse. Demander un accord écrit avant tout
  envoi. En attendant, le schéma `fichiers_infectes` reste vide. Les deux autres schémas ne sont pas bloqués.
- **Si alwaysdata refuse :** garder en ligne l’empreinte et les alertes, sans le contenu.
- **Suspension :** elle couperait l’accès à toute la base. Garder aussi une sauvegarde régulière hors d’alwaysdata.
- **À vérifier à l’ouverture du compte :** certificat du serveur contrôlable, droits séparés par schéma pour plusieurs utilisateurs, durée des
  sauvegardes du pack, et nom de la base, qui semble devoir commencer par le nom du compte.

## Sécurité

- **Aucun secret dans l’exécutable ni dans le dépôt.** L’auteur saisit ses accès dans l’interface. Ils sont chiffrés par
  Windows, comme les mots de passe de Scan BDD.
- **Connexion chiffrée**, avec vérification du certificat du serveur.
- **Comptes limités :** chaque compte accède seulement aux schémas et aux tables nécessaires.
- **Mots de passe longs et uniques :** le serveur est joignable depuis Internet.
- **Hébergeur :** le chiffrement ne dispense pas de respecter ses [conditions](#hébergement).

## Questions à trancher

| N° | Sujet | Question | Proposition |
| --- | --- | --- | --- |
| 1 | Infectés | alwaysdata accepte-t-il le stockage de fichiers infectés chiffrés ? | Poser la question à son support et garder sa réponse écrite |

## Règles à respecter

- Aucune donnée de la base d’un site réel, aucun compte, aucun mot de passe et aucun nom de site. Seuls les fichiers
  blanchis et infectés viennent de sites réels, sans leur site d’origine.
- Aucun accès à la base dans le dépôt, qui est public.
- Noms des tables et des champs en français et en minuscules.
- Une information déduite ou non relevée n’est jamais présentée comme vérifiée.
- Chaque relevé garde son origine et sa date.
- Aucun fichier infecté lisible dans la base ou ses sauvegardes, et aucune clé de chiffrement à côté des contenus.
- Rien n’est envoyé sans sélection ni confirmation.
- Rien n’est supprimé en ligne depuis GhostRider.
- Sans réglage ou sans connexion, GhostRider fonctionne exactement comme aujourd’hui.

## Points d’attention

- **Numéros de version :** ils ont 66 formes différentes, par exemple `7.10.0+261109` pour LimeSurvey. Les garder en texte et ne pas
  les trier comme du texte : `5.10` passerait avant `5.9`.
- **Dates absentes :** 87 versions n’ont pas de date de publication.
- **Identifiants repris du catalogue :** après l’import, faire repartir la numérotation automatique après le plus grand
  identifiant. Sinon, le premier ajout est refusé.
- **Tables créées à l’usage :** LimeSurvey crée des tables pour chaque questionnaire. Elles ne figurent pas dans une installation
  neuve et ne sont pas suspectes pour autant. Prévoir de décrire ces noms variables.
- **Site mis à jour :** ses tables peuvent différer de celles d’une installation neuve de la même version. À essayer avant de
  conclure qu’une différence est anormale.
- **Scan BDD :** l’utilisateur y choisit « MySQL / MariaDB » en un seul type. Pour comparer avec `outils_web`, utiliser le
  serveur réellement reconnu à la connexion.
- **Anciens scripts SQL :** un serveur récent peut les refuser, par exemple pour une date par défaut `0000-00-00`. Régler la session pour les
  accepter, et noter ce réglage dans l’origine du relevé.
- **SGBD incohérent :** une structure peut être relevée pour un SGBD absent de `branches_sgbd`. Le signaler et compléter le relevé.
- **Blanchiments perdus :** jusqu’à la version 1.7 en préparation, blanchir un fichier dans l’interface remplaçait celui d’un autre site
  qui avait le même chemin. Le répertoire actuel est donc peut-être incomplet. Le code est corrigé depuis le 27 décembre 2026, mais les
  fichiers déjà remplacés ne sont pas récupérés : leurs sites les signaleront de nouveau au prochain scan.
- **Fichiers trop courants :** un fichier vide ou presque a la même empreinte partout. Fixer une taille minimale pour enregistrer un
  fichier infecté.
- **Limite des empreintes :** un seul caractère changé donne une autre empreinte. La base complète les motifs, elle ne les remplace pas.

Les premières réflexions sur les effets dans le scan et la signature des verdicts restent lisibles dans la
[première version du chantier de stockage](https://github.com/georgie123/GhostRider/blob/acc051799c8de1d1cbc8a662b442db768197cf62/CHANTIER_STOCKAGE_EN_LIGNE.md).

### Fichier JSON de GhostRider

GhostRider continue de lire `interface/ressources/base_connaissance.json`. Ce fichier sera produit depuis PostgreSQL, avec le même
format et les mêmes identifiants, à la place de l’extraction Access faite par `interface/preparer_base_connaissance.ps1`.

Les extensions, les 12 types de sites et les structures n’y figurent pas : les ajouter changerait les listes de la page Sites.

## Étapes proposées

- [ ] Répondre aux [questions](#questions-à-trancher).
- [ ] Ouvrir le compte alwaysdata et faire les [vérifications prévues](#hébergement).
- [ ] Relever à la main deux versions de Joomla pour vérifier le modèle.
- [ ] Fixer la façon d’écrire les informations avant le calcul des empreintes.
- [ ] Écrire le script SQL de création, avec la vue de lecture.
- [ ] Reprendre le catalogue et les règles existantes, en rattachant les règles des extensions à leur propre fiche.
- [ ] Produire le fichier JSON depuis PostgreSQL et retirer l’extraction Access, une fois les deux résultats comparés.
- [ ] Écrire l’outil de relevé.
- [ ] Relever les branches 5 et 6 de Joomla, puis les branches 4, 3 et 2.
- [ ] Remesurer le volume avec de vraies structures.
- [ ] Relever les configurations par défaut.
- [ ] Écrire le script de chargement des fichiers blanchis et infectés.
- [ ] Essayer le chiffrement, l’ajout et la récupération avec un fichier inoffensif.
- [ ] Charger les fichiers blanchis et infectés, manuellement et plus tard. Pour les infectés, seulement après l’accord d’alwaysdata.
- [ ] Mettre à jour la documentation technique.

## Contrôles

- **Catalogue :** mêmes nombres que dans le fichier JSON, et chacun des 125 outils a un type de site.
- **Fichier JSON :** produit depuis PostgreSQL juste après la reprise, il contient les mêmes données que celui tiré d’Access.
- **Empreintes :** deux relevés de la même version donnent la même empreinte ; un seul champ modifié en donne une autre.
- **Partage :** ajouter une version sans changement ne crée ni structure ni définition.
- **SGBD :** un même outil installé sur deux SGBD a deux structures distinctes pour la même version.
- **Relecture :** la structure relue par la vue est identique à celle de l’installation.
- **Cohérence :** la base refuse une structure rattachée à la version d’un autre outil ou à un autre SGBD.
- **Fichiers blanchis :** un même contenu ajouté deux fois donne une seule ligne, et l’empreinte recalculée depuis le contenu enregistré
  est identique.
- **Taille :** un fichier de 5 000 000 octets est enregistré avec son contenu, un fichier d’un octet de plus avec sa seule empreinte.
- **Fichier sensible :** la base refuse d’enregistrer son contenu, qu’il soit blanchi ou infecté.
- **Provenance :** la base refuse un outil ou une version absents du catalogue, et une version qui appartient à un autre outil.
- **Fichiers infectés :** avec un fichier inoffensif, le contenu récupéré et déchiffré a la même empreinte que l’original, et la base
  ne contient aucun passage lisible du fichier.
- **Chemin :** un chemin complet du poste ou du serveur est refusé, et un chemin effacé pendant la relecture n’est pas enregistré.
- **Retrait :** le fichier garde sa ligne et son motif, n’a plus de contenu et n’est plus pris en compte.
- **Conflit :** une empreinte ajoutée dans les deux schémas apparaît dans `v_conflits`, puis en disparaît après un retrait.

## Critères de recette

- Les questions de l’[objectif](#objectif) ont une réponse exacte pour les versions relevées.
- Un SGBD non accepté ne se confond pas avec un SGBD non relevé.
- Les versions vérifiées, déduites et non relevées sont clairement distinguées.
- Aucune définition n’est enregistrée deux fois.
- Un fichier retiré n’apparaît plus parmi les fichiers blanchis, mais son historique reste visible.
- Un fichier sans provenance connue est clairement signalé.
- Aucun compte, mot de passe ni nom de site n’est enregistré.
