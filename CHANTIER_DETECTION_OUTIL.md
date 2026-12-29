# Chantier détection de l’outil et de la version

**État au 29 décembre 2026 : validé par l’auteur, avec les propositions décrites. En attente du référentiel de MetaWeb. Rien n’est
développé.**

## Sommaire

- [Objectif](#objectif)
- [Point de départ](#point-de-départ)
- [Ce que l’utilisateur verra](#ce-que-lutilisateur-verra)
  - [Selon les champs renseignés](#selon-les-champs-renseignés)
  - [Résultat et niveau de confiance](#résultat-et-niveau-de-confiance)
- [Méthode](#méthode)
  - [1. Trouver les outils possibles](#1-trouver-les-outils-possibles)
  - [2. Lire la version annoncée](#2-lire-la-version-annoncée)
  - [3. Vérifier avec les fichiers officiels](#3-vérifier-avec-les-fichiers-officiels)
- [Le référentiel idéal](#le-référentiel-idéal)
  - [Principes](#principes)
  - [Règles de reconnaissance](#règles-de-reconnaissance)
  - [Lecture de la version](#lecture-de-la-version)
  - [Empreintes officielles](#empreintes-officielles)
  - [Exemple](#exemple)
  - [Demandes à l’API](#demandes-à-lapi)
  - [Ce que MetaWeb a déjà](#ce-que-metaweb-a-déjà)
  - [Par quels outils commencer](#par-quels-outils-commencer)
- [Accès au référentiel](#accès-au-référentiel)
- [Sécurité et données du site](#sécurité-et-données-du-site)
- [Limites](#limites)
- [Décisions prises](#décisions-prises)
- [Étapes](#étapes)
- [Contrôles](#contrôles)

## Objectif

Aider l’utilisateur à remplir les champs Outil et Version de la page Sites, à partir de la copie locale du site :

- **Outil inconnu :** proposer l’outil et sa version.
- **Outil déjà choisi :** proposer seulement la version.

Les règles de détection viennent d’un référentiel, [MetaWeb](README.md#road-map), et non du code de GhostRider. Ajouter un outil ne
demande alors aucun développement.

GhostRider propose, l’utilisateur décide : aucun champ n’est rempli ni enregistré sans son accord.

## Point de départ

Relevé le 29 décembre 2026.

| Élément | Aujourd’hui |
| --- | --- |
| Champs Outil et Version | Choisis à la main dans deux listes, 125 outils et 34 116 versions |
| Catalogue | Fichier embarqué dans l’exécutable. Il contient des noms et des numéros, rien sur les fichiers des outils |
| Copie du site | Son répertoire est enregistré avec le site |
| Accès à Internet | Aucun : GhostRider fonctionne entièrement sur le poste |
| Scans autonomes | Joomla et LimeSurvey lisent la version de la **référence saine**, pas celle du site. Chaque règle est écrite dans le code |

Connaître l’outil et la version servira surtout au [scan BDD par outil](CHANTIER_SCAN_BDD_PAR_OUTIL.md) et au choix de la bonne
référence saine. Le scan de fichiers actuel n’en a pas besoin et ne change pas.

## Ce que l’utilisateur verra

**Proposition :** un bouton dans le bloc Détails de la page Sites, sous Version. La détection ne part jamais seule.

1. L’utilisateur choisit le répertoire du site, puis clique sur le bouton.
2. GhostRider lit quelques fichiers de la copie, sans bloquer la fenêtre. La détection peut être arrêtée.
3. Le résultat s’affiche sous les champs, avec ses preuves.
4. « Utiliser ces valeurs » remplit les champs. L’enregistrement reste fait par « Enregistrer la configuration ».

### Selon les champs renseignés

| Outil | Version | Bouton | Action |
| --- | --- | --- | --- |
| Vide | Vide | Détecter l’outil et la version | Cherche parmi tous les outils du référentiel |
| Choisi | Vide | Détecter la version | Cherche la version de cet outil seulement |
| Choisi | Choisie | Vérifier la version | Compare, et signale une différence sans rien changer |

Si l’outil choisi ne correspond pas aux fichiers, GhostRider le dit et propose de chercher parmi tous les outils. Il ne remplace
jamais le choix de l’utilisateur.

Sans répertoire de site, le bouton est désactivé et une infobulle explique pourquoi.

### Résultat et niveau de confiance

| Niveau | Condition |
| --- | --- |
| **Confirmée** | La version annoncée et les fichiers officiels donnent la même version |
| **Probable** | Une seule des deux preuves est disponible |
| **À vérifier** | Les deux preuves se contredisent, ou plusieurs outils ou versions restent possibles |
| **Non détectée** | Aucune preuve suffisante |

Le résultat montre toujours ses preuves, par exemple « version lue dans `wp-includes/version.php` » ou « 11 fichiers officiels sur 12
retrouvés ».

- **Plusieurs versions possibles :** les afficher, sans en choisir une.
- **Version lue mais absente du catalogue :** l’afficher telle quelle et dire qu’elle n’y figure pas. Ne jamais proposer la version la
  plus proche à sa place.
- **« Non détectée »** veut dire que GhostRider ne sait pas. Ne jamais écrire que le site n’utilise aucun outil.

## Méthode

Tout se passe sur le poste, en lecture seule, dans la copie du site.

### 1. Trouver les outils possibles

Chercher les fichiers et dossiers caractéristiques décrits par le référentiel.

- **Emplacement :** l’outil peut être dans un sous-dossier, comme `www` ou `blog`. Chercher à la racine, puis à une profondeur limitée.
  **Proposition :** deux niveaux.
- **Plusieurs outils :** un site peut contenir un CMS et un forum. Les afficher tous, avec leur dossier, et laisser l’utilisateur choisir.
- **Extensions :** WooCommerce fonctionne dans WordPress. L’outil proposé est WordPress. L’extension est seulement citée.
- **Anciennes copies :** un dossier de sauvegarde peut contenir une autre version. Afficher les emplacements évite de les confondre.

### 2. Lire la version annoncée

La plupart des outils écrivent leur version dans un fichier. GhostRider le lit **comme du texte et ne l’exécute jamais**.

Cette preuve est rapide, mais elle ne suffit pas : sur un site piraté, ce fichier peut être modifié, remplacé ou resté d’une mise à
jour incomplète.

### 3. Vérifier avec les fichiers officiels

Comparer l’empreinte SHA-256 de quelques fichiers à celles des versions officielles. Un pirate peut changer un numéro, mais pas donner à
un fichier modifié l’empreinte d’origine.

- **Quelques fichiers bien choisis suffisent :** ceux qui changent souvent d’une version à l’autre.
- **Un fichier différent n’est pas une preuve d’infection :** il compte seulement comme non retrouvé. La recherche de fichiers modifiés
  reste le rôle des scans.
- **Fins de ligne :** un transfert FTP en mode texte les change, et donc l’empreinte. Comparer aussi une empreinte calculée après avoir
  remplacé `CRLF` par `LF`.
- **Site mis à jour en partie :** des fichiers de deux versions sont mélangés. Le résultat est alors « À vérifier », avec les deux
  versions.

## Le référentiel idéal

Cette partie décrit ce que MetaWeb devrait fournir à GhostRider pour cette détection. Elle fixe les besoins, pas l’organisation interne
de MetaWeb.

### Principes

- **Des données, jamais du code :** ni script, ni expression régulière libre. GhostRider connaît quelques façons de lire un fichier, et le
  référentiel indique laquelle employer.
- **Les identifiants du catalogue :** mêmes `id_outil` et `id_version` que les listes Outil et Version. Une version détectée peut ainsi être
  choisie directement.
- **Inconnu n’est pas absent :** un outil sans règle est « non relevé ». GhostRider doit pouvoir dire « cet outil n’est pas encore
  reconnu », au lieu de « non détecté ».
- **Une origine pour chaque information :** source, date du relevé et fiabilité (`constatée`, `documentée` ou `déduite`), comme ailleurs
  dans MetaWeb.
- **Des relevés faits sur les archives officielles :** jamais sur le site d’un utilisateur.
- **Petit :** les règles de tous les outils sont légères. Les empreintes, plus lourdes, sont demandées outil par outil.

### Règles de reconnaissance

Une ou plusieurs règles par outil, éventuellement limitées à certaines branches.

| Information | Rôle |
| --- | --- |
| `presents` | Fichiers ou dossiers qui doivent tous exister |
| `absents` | Fichiers ou dossiers qui excluent l’outil |
| `textes` | Texte précis à trouver, ou à ne pas trouver, dans un fichier donné |
| `branche_debut`, `branche_fin` | Branches concernées. Vide si la règle vaut toujours |
| `a_distinguer_de` | Outils proches, à écarter avant de conclure |

Les outils proches sont le vrai risque d’erreur. Deux cas vérifiés dans les sources officielles :

- **OwnCloud et Nextcloud** ont le même fichier `version.php`, avec les mêmes noms de variables. Seule la valeur de `$vendor` les
  distingue.
- **ClassicPress** vient de WordPress et garde `wp-includes/version.php`. Sa version 2.2.0 annonce aussi `$wp_version = '6.2.6'` : sans
  règle d’exclusion, GhostRider conclurait à WordPress 6.2.6. Seule la présence de `$cp_version` l’évite.

Le référentiel doit donc aussi connaître les outils proches absents du catalogue, comme ClassicPress, au moins pour les écarter.

### Lecture de la version

| Information | Rôle |
| --- | --- |
| `fichier` | Chemin à partir de la racine de l’outil |
| `lecture` | Façon de lire, dans une liste fermée : variable PHP, constante PHP, élément de tableau PHP, balise XML ou clé JSON |
| `noms` | Un ou plusieurs noms à lire, dans l’ordre |
| `assemblage` | Façon de former le numéro, si plusieurs valeurs sont nécessaires |
| `branche_debut`, `branche_fin` | Branches concernées, car l’emplacement change avec le temps |
| `ordre` | Fichier à essayer d’abord, s’il y en a plusieurs |

Emplacements vérifiés le 29 décembre 2026 dans les sources officielles :

| Outil | Fichier | À lire | Versions vérifiées |
| --- | --- | --- | --- |
| Joomla | `administrator/manifests/files/joomla.xml` | Balise `version` | 2.5.28 à 5.4.4 |
| Joomla | `libraries/src/Version.php` | `MAJOR_VERSION`, `MINOR_VERSION`, `PATCH_VERSION` | 3.8.0 à 5.4.4 |
| Joomla | `libraries/cms/version/version.php` | `RELEASE`, `DEV_LEVEL` | 2.5.28 à 3.7.5 |
| WordPress | `wp-includes/version.php` | `$wp_version` | 6.6 |
| OwnCloud | `version.php` | `$OC_VersionString`, avec `$vendor` à `owncloud` | 10.15.0 |
| Nextcloud | `version.php` | `$OC_VersionString`, avec `$vendor` à `nextcloud` | 28.0.0 |
| LimeSurvey | `application/config/version.php` | `versionnumber` et `buildnumber` | 7.16.1, code en développement |
| Drupal | `lib/Drupal.php`, dans le dossier du noyau | Constante `VERSION` | 10.3.0 |
| phpBB | `includes/constants.php` | Constante `PHPBB_VERSION` | 3.3.12 |

Joomla montre l’intérêt des branches : son fichier PHP a changé de place entre 3.7 et 3.8. Son fichier XML est resté au même endroit
dans les huit versions vérifiées.

**Numéro lu et numéro du catalogue :** ils peuvent s’écrire différemment, surtout pour LimeSurvey, dont le catalogue contient des versions
avec leur date. Le référentiel doit donner la correspondance. GhostRider ne la devine pas.

### Empreintes officielles

| Information | Rôle |
| --- | --- |
| `fichier` | Chemin à partir de la racine de l’outil |
| `empreinte`, `taille` | SHA-256 et taille du fichier officiel |
| `empreinte_lf` | SHA-256 après remplacement de `CRLF` par `LF` |
| `versions` | Toutes les versions officielles où ce fichier est identique |

- **Choisir peu de fichiers :** assez pour séparer les versions, soit 10 à 30 par outil. À titre d’ordre de grandeur, 20 fichiers pour les
  34 116 versions du catalogue feraient déjà plus de 680 000 relevés, avant regroupement des fichiers identiques.
- **Choisir des fichiers stables sur un site réel :** pas de configuration, de cache, de fichier personnalisable, ni de fichier retiré après
  l’installation.
- **Regrouper :** une empreinte porte la liste de ses versions, au lieu d’être répétée pour chacune.
- **Versions impossibles à séparer :** le relevé doit le dire. GhostRider affichera alors les deux.
- **Ne pas confondre avec les fichiers blanchis :** ceux-ci sont jugés sains un par un. Ici, l’empreinte prouve seulement qu’un fichier vient
  d’une version officielle.

### Exemple

Exemple fictif de structure. Les identifiants et l’empreinte sont inventés.

```json
{
  "id_outil": 1,
  "outil": "Exemple",
  "regles": [
    {
      "presents": ["wp-includes/version.php", "wp-admin"],
      "absents": [],
      "textes": [
        {"fichier": "wp-includes/version.php", "texte": "$cp_version", "attendu": false}
      ],
      "branche_debut": null,
      "branche_fin": null
    }
  ],
  "lectures_version": [
    {
      "ordre": 1,
      "fichier": "wp-includes/version.php",
      "lecture": "variable_php",
      "noms": ["wp_version"],
      "assemblage": "{wp_version}"
    }
  ],
  "fiabilite": "constatée",
  "source": "archive officielle",
  "date_releve": "2026-12-29"
}
```

```json
{
  "id_outil": 1,
  "fichiers": [
    {
      "fichier": "wp-includes/functions.php",
      "empreinte": "0000…",
      "empreinte_lf": "0000…",
      "taille": 12345,
      "versions": [101, 102]
    }
  ]
}
```

### Demandes à l’API

| Demande | Contenu | Moment |
| --- | --- | --- |
| `GET /v1/detection` | Règles et lectures de version de tous les outils relevés | Lors d’une actualisation |
| `GET /v1/outils/{id}/empreintes-officielles` | Empreintes d’un seul outil | Quand cet outil est possible ou choisi |

Les noms sont à fixer dans MetaWeb. Reprendre les règles déjà prévues pour son API : lecture seule, clé, `ETag` pour ne pas recharger pour
rien, `null` pour une information inconnue, et nouveaux champs ignorés par une application plus ancienne.

**À ajouter à `GET /v1/outils` :** la valeur `detection` dans `disponible`, pour savoir quels outils sont reconnus.

### Ce que MetaWeb a déjà

| Besoin | Dans MetaWeb au 29 décembre 2026 |
| --- | --- |
| Outils, versions, branches et identifiants | Présents, dans `GET /v1/catalogue` |
| Lien entre une extension et son outil | Présent |
| API en lecture seule | Écrite et essayée, pas encore en ligne |
| Règles de reconnaissance | **À ajouter** |
| Lecture de la version | **À ajouter** |
| Empreintes officielles | **À ajouter.** Les fichiers blanchis ont une provenance, mais ils sont trop peu nombreux pour cet usage |

MetaWeb prévoit aujourd’hui de ne décrire que les dossiers modifiables des outils, pas leurs autres fichiers. Ce besoin est donc nouveau et
demandera un chantier dans MetaWeb.

### Par quels outils commencer

**Proposition :**

1. Joomla, LimeSurvey et OwnCloud, déjà connus de GhostRider.
2. WordPress et Nextcloud, très répandus, et utiles pour essayer les outils proches.
3. Les autres outils, selon les besoins. Les règles seules suffisent au début : les empreintes peuvent venir ensuite.

Les frameworks et les bibliothèques du catalogue, comme Express, ne sont pas prioritaires : ils font partie d’un site sans en être l’outil
principal.

## Accès au référentiel

GhostRider n’utilise pas Internet aujourd’hui. La connexion à l’API servira à d’autres fonctions : elle mérite son propre chantier.

**Proposition :** la détection lit un fichier local, quelle que soit sa provenance.

- Un premier fichier est embarqué dans l’exécutable, comme le catalogue actuel. La détection fonctionne donc sans Internet.
- Le chantier de connexion à l’API permettra ensuite de l’actualiser.
- Si l’actualisation échoue, GhostRider garde les dernières données et affiche leur date. Il ne les remplace jamais par une liste vide.

**Clé de l’API :** une clé placée dans un exécutable distribué à tous n’est plus secrète. À traiter dans le chantier de connexion.

## Sécurité et données du site

- **Aucune donnée du site n’est envoyée :** ni nom, ni domaine, ni liste de fichiers, ni empreinte. Demander les empreintes d’un outil révèle
  seulement au serveur que cet outil est recherché.
- **Aucun fichier du site n’est exécuté ni modifié.**
- **Liens et jonctions :** ne pas les suivre, pour ne jamais lire hors de la copie du site.
- **Taille limitée :** ne pas lire un fichier de version anormalement gros.
- **Contenu non fiable :** la version lue vient d’un site peut-être piraté. N’accepter qu’un numéro court, avec des caractères autorisés, et
  l’afficher comme du texte simple.
- **Référentiel vérifié à la lecture :** format connu, chemins relatifs sans `..`, tailles limitées. Un référentiel incorrect est refusé en
  entier.

## Limites

- Un site fait sur mesure n’a pas d’outil à reconnaître.
- Un pirate peut supprimer ou modifier les fichiers utilisés. Le résultat le montre, mais ne peut pas toujours conclure.
- La version concerne l’outil principal. Les versions des extensions ne sont pas cherchées dans ce chantier.
- La version détectée est celle des fichiers. Celle de la base de données peut être différente après une mise à jour incomplète.
- Une version confirmée ne veut pas dire que le site est sain.

## Décisions prises

Propositions validées le 29 décembre 2026.

| Question | Décision |
| --- | --- |
| Où placer la détection ? | Page Sites, bloc Détails, avec un bouton |
| La lancer seule après le choix du répertoire ? | Non, seulement sur demande |
| Dans quelle édition ? | `dev` d’abord, avec la mention « en test » |
| Remplir les champs directement ? | Non, seulement après « Utiliser ces valeurs » |
| Garder la preuve et la date de détection avec le site ? | Pas au début : les afficher suffit |
| Commencer sans les empreintes ? | Oui. Le meilleur niveau possible est alors « Probable » |
| Combien de fichiers officiels faut-il retrouver pour confirmer ? | À fixer pendant les essais, sur des sites réels et modifiés |
| Chercher aussi les extensions ? | Plus tard, dans un autre chantier |

## Étapes

**Dans MetaWeb, avant tout développement ici :**

- [ ] Faire valider le [référentiel idéal](#le-référentiel-idéal) et l’adapter à MetaWeb.
- [ ] Relever les règles et les lectures de version des premiers outils.
- [ ] Fournir un premier fichier de détection.

**Dans GhostRider :**

- [x] Trancher les questions : voir les [décisions prises](#décisions-prises).
- [ ] Lire et vérifier le fichier de détection.
- [ ] Écrire la détection, séparée de l’interface.
- [ ] Ajouter le bouton, le résultat et ses preuves, en français et en anglais.
- [ ] Ajouter la comparaison des empreintes, quand elles seront disponibles.
- [ ] Mettre à jour la documentation technique et la [road map](README.md#road-map).

## Contrôles

- [ ] Chaque version relevée, essayée sur son archive officielle, est retrouvée. Aucune autre version n’est annoncée comme confirmée.
- [ ] OwnCloud et Nextcloud, puis WordPress et ClassicPress, ne sont jamais confondus.
- [ ] Un numéro de version modifié à la main donne « À vérifier ».
- [ ] Une copie avec d’autres fins de ligne est reconnue.
- [ ] Un site mélangeant deux versions, un site dans un sous-dossier et un site avec deux outils donnent le résultat prévu.
- [ ] Un site sur mesure et un répertoire vide donnent « Non détectée », sans erreur.
- [ ] Un fichier trop gros, un lien vers l’extérieur et un contenu piégé dans le fichier de version sont sans effet.
- [ ] Un référentiel absent ou incorrect n’empêche ni l’ouverture de GhostRider, ni le choix manuel.
- [ ] Rien n’est écrit dans la copie du site, et rien n’est enregistré sans l’action de l’utilisateur.
- [ ] Les tests internes réussissent pour les deux éditions.
