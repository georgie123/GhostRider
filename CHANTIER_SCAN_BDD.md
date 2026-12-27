# Chantier scan BDD

**État au 27 décembre 2026 : remarques du premier essai corrigées et `GhostRider-Dev.exe` 1.7 fabriqué. Restent l’essai
de l’interface, la comparaison des nombres de la base du site de test, l’essai sur PostgreSQL et le
[comptage des champs par type et des index](#compter-les-champs-par-type-et-les-index), écrit depuis et pas encore fabriqué.**

## Sommaire

- [Objectif](#objectif)
- [Point de départ](#point-de-départ)
  - [La page existante](#la-page-existante)
  - [Les analyseurs du mode autonome](#les-analyseurs-du-mode-autonome)
  - [Ce qui manque](#ce-qui-manque)
- [Décisions prises](#décisions-prises)
- [Informations de connexion](#informations-de-connexion)
  - [Champs](#champs)
  - [Nouvelle table](#nouvelle-table)
  - [Mot de passe](#mot-de-passe)
  - [Tester la connexion](#tester-la-connexion)
  - [Points d’attention](#points-dattention)
- [Durée maximale d’une requête](#durée-maximale-dune-requête)
- [Liste des tables](#liste-des-tables)
  - [Informations relevées](#informations-relevées)
  - [Fichier Excel](#fichier-excel)
  - [Affichage dans l’interface](#affichage-dans-linterface)
- [Maquettes](#maquettes)
  - [Page Sites](#page-sites)
  - [Fenêtre d’une base](#fenêtre-dune-base)
  - [Messages d’échec](#messages-déchec)
  - [Page Scan BDD](#page-scan-bdd)
  - [Résultats du scan](#résultats-du-scan)
- [Règles à respecter](#règles-à-respecter)
- [Tâches](#tâches)
- [Remarques de l’essai](#remarques-de-lessai)
  - [Encart séparé pour les bases de données](#encart-séparé-pour-les-bases-de-données)
  - [Préciser « scan BDD » dans les champs à compléter](#préciser--scan-bdd--dans-les-champs-à-compléter)
  - [Indiquer le type et la version du serveur](#indiquer-le-type-et-la-version-du-serveur)
  - [Compter les champs par type et les index](#compter-les-champs-par-type-et-les-index)
- [Essais sur de vraies bases](#essais-sur-de-vraies-bases)
- [Critères de recette](#critères-de-recette)

## Objectif

Rendre fonctionnelle la page Scan BDD de GhostRider-Dev, avec un nouveau scan qui ne tient pas compte de l’outil du site
et ne modifie jamais la base. Il se connecte, liste toutes les tables dans un fichier Excel et les affiche dans
l’interface.

Le chantier s’arrête là. La recherche de contenus suspects dans les tables et les corrections n’en font pas partie. La
recherche fait l’objet d’un [chantier séparé](CHANTIER_SCAN_BDD_CONTENUS.md), à discuter.

## Point de départ

### La page existante

La page est déjà dans le menu de GhostRider-Dev, sous le nom « Analyse BDD (en test) ». Elle contient seulement la liste
des sites. Le [chantier divers](CHANTIER_DIVERS.md#corrections-à-faire) prévoit de la renommer « Scan BDD (en test) », de
la placer sous Scan fichiers et d’y ajouter l’encart « Grands principes » et le bouton grisé « Lancer le scan BDD ».

Le présent chantier commence après ces corrections et rend ce bouton actif.

### Les analyseurs du mode autonome

Trois analyseurs existent dans `scans/BDD/`, chacun lié à un outil : Joomla, LimeSurvey et OwnCloud. Le nouveau scan
repart de zéro : il ne les utilise pas. Ils restent disponibles en mode autonome, sans changement.

### Ce qui manque

- L’interface n’enregistre aucun accès à une base de données pour un site.
- Les bibliothèques de connexion à MySQL, MariaDB et PostgreSQL ne sont pas embarquées dans l’exécutable.

## Décisions prises

- 26 décembre 2026 : réservé à GhostRider-Dev. GhostRider garde ses cinq pages.
- 26 décembre 2026 : utiliser la page déjà présente dans le menu, sans en créer une autre.
- 26 décembre 2026 : se connecter directement à la base de données de l’utilisateur.
  L’analyse d’un fichier `.sql` exporté n’est pas retenue.
- 26 décembre 2026 : enregistrer les accès dans la configuration du site, page Sites. Aucun champ n’est obligatoire.
- 26 décembre 2026 : un site peut avoir plusieurs bases de données. Les accès sont donc stockés dans une nouvelle table.
- 26 décembre 2026 : enregistrer le mot de passe de façon sécurisée, [chiffré par Windows](#mot-de-passe).
- 26 décembre 2026 : par défaut, une base est liée à l’outil choisi pour le site.
- 26 décembre 2026 : ajouter un bouton [« Tester la connexion »](#tester-la-connexion) pour chaque base.
- 26 décembre 2026 : scanner une base à la fois. On choisit le site, puis la base dans une seconde liste.
- 26 décembre 2026 : abandonner le scan si une requête dure [plus de 45 secondes](#durée-maximale-dune-requête),
  sauf si elle compte les enregistrements d’une table : le nombre estimé est alors affiché et le scan continue.
- 26 décembre 2026 : afficher les résultats dans la page Scan BDD, sous le journal.
- 26 décembre 2026 : construire un nouveau scan à partir de zéro, sans tenir compte de l’outil. Il doit
  [lister les tables](#liste-des-tables) dans un fichier Excel et dans l’interface.
- 26 décembre 2026 : pour chaque table, donner dans Excel et dans l’interface le nombre d’enregistrements, le nombre de
  champs et le nombre de champs susceptibles de contenir du texte.
- 26 décembre 2026 : arrêter le chantier à la liste des tables.
- 26 décembre 2026 : essayer MySQL et PostgreSQL avec l’auteur, sur de vraies bases, après la fabrication de
  `GhostRider-Dev.exe` : la base du site de test et le serveur PostgreSQL local.
- 26 décembre 2026 : « Retirer » supprime seulement les accès à une base, après confirmation. Les résultats restent.
- 26 décembre 2026 : demander le type de base et prévoir PostgreSQL, en plus de MySQL et MariaDB, dès ce chantier.

## Informations de connexion

### Champs

Dans la configuration du site, un bloc « Bases de données » permet d’ajouter, de modifier et de retirer une ou plusieurs
bases. Il s’affiche uniquement dans GhostRider-Dev, car la page Sites est commune aux deux versions.

| Champ | Remarque |
| --- | --- |
| Nom affiché | Pour distinguer les bases d’un même site |
| Outil | Par défaut, celui du site ; simple information, non utilisée par le scan |
| Type de base | « MySQL / MariaDB » par défaut, ou « PostgreSQL » |
| Serveur | Distinct du domaine du site |
| Port | 3306 par défaut, 5432 pour PostgreSQL ; suit le type tant que l’utilisateur ne l’a pas changé |
| Nom de la base | |
| Utilisateur | |
| Mot de passe | [Chiffré](#mot-de-passe) avant l’enregistrement |
| Préfixe des tables | Enregistré pour la suite ; la liste des tables n’en tient pas compte |

Aucun champ n’est obligatoire pour enregistrer. En revanche, un scan a besoin au moins du serveur, du nom de la base et
de l’utilisateur : s’il en manque un, la page Scan BDD indique lequel et le scan ne démarre pas.

Le bouton « Retirer » demande une confirmation, puis supprime les accès enregistrés, mot de passe compris. La base de
données elle-même n’est pas touchée, et les fichiers Excel déjà produits restent dans le dossier du site. Le dialogue le
précise.

### Nouvelle table

Une ligne par base, rattachée à un site. Proposition :

```sql
CREATE TABLE IF NOT EXISTS bases_donnees (
id INTEGER PRIMARY KEY AUTOINCREMENT,
site_id INTEGER NOT NULL REFERENCES sites(id),
nom_affiche TEXT,
outil TEXT,
type_base TEXT NOT NULL DEFAULT 'mysql' CHECK (type_base IN ('mysql', 'postgresql')),
serveur TEXT,
port INTEGER,
nom_base TEXT,
utilisateur TEXT,
mot_de_passe_chiffre BLOB,
prefixe_tables TEXT
);
```

La base SQLite est commune à GhostRider et à GhostRider-Dev. Une table à part laisse la table `sites` inchangée, et
GhostRider l’ignore.

GhostRider distingue seul MySQL et MariaDB, d’après la version annoncée par le serveur : un seul choix suffit pour les deux.

Le champ `outil` reste vide tant que la base suit l’outil du site : si l’outil du site change, la base suit. Il n’est
rempli que si l’utilisateur choisit un autre outil pour cette base.

### Mot de passe

Le chiffrer avec la protection de données intégrée à Windows (DPAPI, `CryptProtectData`) avant de l’écrire dans SQLite :

- la clé est gérée par Windows et liée à la session de l’utilisateur ; GhostRider n’en stocke aucune ;
- une copie de la base SQLite, sur un autre PC ou dans une autre session, ne permet pas de lire le mot de passe ;
- `ctypes` suffit pour l’appeler, sans nouvelle dépendance à embarquer.

Règles d’utilisation :

- le champ est masqué, et le mot de passe enregistré n’est jamais réaffiché : on peut seulement le remplacer ou l’effacer ;
- il est déchiffré au moment de la connexion, puis transmis au scan sans passer par la ligne de commande, un
  fichier ou un journal ;
- si le champ est vide, GhostRider le demande au lancement du scan, sans l’enregistrer ;
- si le déchiffrement échoue, par exemple après un changement de PC, GhostRider demande de le saisir de nouveau.

Limite : un programme malveillant lancé dans la même session Windows pourrait aussi le déchiffrer.

### Tester la connexion

Le bouton « Tester la connexion » se trouve à côté de chaque base, dans la configuration du site. Il essaie les valeurs
affichées, même si elles ne sont pas encore enregistrées, et ne fait qu’ouvrir puis fermer la connexion : aucune table
n’est lue.

- Il est désactivé tant que le serveur, le nom de la base ou l’utilisateur manque.
- L’interface reste utilisable pendant l’essai, limité à 10 secondes.
- Un message vert confirme la réussite et indique si la connexion est chiffrée. Le journal du scan l’indique aussi.
- En cas d’échec, le message distingue si possible : serveur introuvable, connexion refusée ou sans réponse (hébergeur
  qui bloque les accès extérieurs), identifiant ou mot de passe refusé, base inconnue.
- Le mot de passe n’apparaît jamais dans le message, ni dans un journal.

### Points d’attention

- **Choix de la base :** la seconde liste propose les bases du site choisi. S’il n’en a qu’une, elle est sélectionnée
  automatiquement. S’il n’en a aucune, la page invite à en ajouter une dans Sites.
- **Résultats :** prévoir un sous-répertoire par base, sinon le scan d’une base effacerait les résultats d’une autre.
- **Accès distant :** beaucoup d’hébergeurs refusent les connexions depuis l’extérieur, ou demandent d’autoriser
  l’adresse IP de l’utilisateur. Le bouton « Tester la connexion » doit l’expliquer clairement.
- **Connexion chiffrée :** la demander d’abord ; si le serveur ne la propose pas, se connecter sans.
- **Lecture seule :** ouvrir la session en lecture seule, si le serveur l’accepte. Ne pas demander à l’utilisateur un
  compte particulier.
- **Nom de la base :** accepter les tirets, que certains hébergeurs utilisent.

## Durée maximale d’une requête

Si une requête dépasse 45 secondes, tout le scan s’arrête : les requêtes suivantes ne sont pas lancées. Cette limite vaut
pour chaque requête, pas pour la durée totale du scan.

**Exception :** si le comptage des enregistrements d’une table dépasse 45 secondes, seul ce comptage est arrêté. Le nombre
estimé par le serveur le remplace, précédé de « ≈ » dans l’interface, et le scan passe à la table suivante.
Rouvrir la connexion si l’arrêt l’a coupée.

- **Arrêt côté serveur :** demander la limite au serveur à l’ouverture de la connexion, avec `max_execution_time` pour MySQL
  (45000 millisecondes), `max_statement_time` pour MariaDB (45 secondes) ou `statement_timeout` pour PostgreSQL (45000
  millisecondes). La requête ne continue ainsi pas à charger le
  serveur du site.
- **Arrêt côté GhostRider :** prévoir aussi un délai de lecture dans la connexion, pour les serveurs qui ne connaissent pas
  ces réglages.
- **Encart « Grands principes » :** l’annoncer à l’utilisateur. Texte : « Le scan lit votre base de données sans jamais la
  modifier. Il est abandonné si une requête dure plus de 45 secondes. »
- **Message :** « Scan abandonné : une requête a duré plus de 45 secondes. »
- **Résultats :** ne jamais présenter un scan abandonné comme un scan terminé.

## Liste des tables

### Informations relevées

Trois requêtes lisent la description des tables, de leurs champs par type et de leurs index. PostgreSQL en demande une
quatrième, pour retrouver le type d’origine des tableaux de valeurs et des domaines.

Pour MySQL et MariaDB :

```sql
SELECT
TABLE_NAME,
TABLE_TYPE,
TABLE_ROWS AS nombre_estime,
DATA_LENGTH + INDEX_LENGTH AS taille,
ENGINE,
CREATE_TIME,
UPDATE_TIME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = :nom_base
ORDER BY TABLE_NAME ;
```

```sql
SELECT
TABLE_NAME,
DATA_TYPE,
COUNT(*) AS nombre
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = :nom_base
GROUP BY TABLE_NAME, DATA_TYPE ;
```

```sql
SELECT DISTINCT
TABLE_NAME,
INDEX_NAME,
NON_UNIQUE = 0 AS est_unique,
INDEX_TYPE = 'SPATIAL' AS est_spatial
FROM INFORMATION_SCHEMA.STATISTICS
WHERE TABLE_SCHEMA = :nom_base ;
```

Pour PostgreSQL :

```sql
SELECT
c.oid AS cle,
n.nspname AS schema_table,
c.relname AS nom_table,
c.relkind AS type_table,
CAST(c.reltuples AS BIGINT) AS nombre_estime,
pg_total_relation_size(c.oid) AS taille,
has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT') AS lecture_autorisee
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p', 'f', 'v', 'm')
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
ORDER BY n.nspname, c.relname ;
```

```sql
SELECT
a.attrelid AS cle,
a.atttypid AS type_champ,
pg_catalog.format_type(a.atttypid, NULL) AS nom_type,
COUNT(*) AS nombre
FROM pg_catalog.pg_attribute a
JOIN pg_catalog.pg_class c
ON c.oid = a.attrelid
WHERE a.attnum > 0
AND NOT a.attisdropped
AND c.relkind IN ('r', 'p', 'f', 'v', 'm')
GROUP BY a.attrelid, a.atttypid ;
```

```sql
SELECT
oid AS cle,
typname AS nom,
typcategory AS categorie,
CASE WHEN typtype = 'd' THEN typbasetype WHEN typcategory = 'A' THEN typelem ELSE 0 END AS type_contenu
FROM pg_catalog.pg_type
WHERE typtype <> 'c'
ORDER BY oid ;
```

```sql
SELECT
i.indrelid AS cle,
i.indexrelid AS cle_index,
i.indisunique AS est_unique,
m.amname IN ('gist', 'spgist', 'brin') AND EXISTS (
SELECT 1
FROM pg_catalog.pg_opclass o
JOIN pg_catalog.pg_type t
ON t.oid = o.opcintype
WHERE o.oid = ANY (i.indclass)
AND (t.typcategory = 'G' OR t.typname IN ('geometry', 'geography'))
) AS est_spatial
FROM pg_catalog.pg_index i
JOIN pg_catalog.pg_class c
ON c.oid = i.indexrelid
JOIN pg_catalog.pg_am m
ON m.oid = c.relam ;
```

La limite de durée et la lecture seule ont été essayées le 26 décembre 2026 sur PostgreSQL 16 et MariaDB 10.11, avec des
tables fictives. Les requêtes ci-dessus ont été essayées le 27 décembre 2026 sur MySQL 8.0 et PostgreSQL 16, aussi avec des
tables fictives. Elles restent à essayer sur MariaDB.

Particularités de PostgreSQL :

- **Schémas :** lister ceux de l’utilisateur, sans ceux du système. Afficher `schema.table` hors du schéma `public`.
- **Droits :** une table peut être visible sans être lisible. La lister, sans compter ses enregistrements.
- **Estimation absente :** une valeur de -1 signifie que le serveur n’a pas d’estimation. Laisser alors la case vide.
- **Dates et moteur :** PostgreSQL ne les fournit pas. Laisser ces cases vides.

Pour tous les types de bases :

- **Tables :** toutes celles que l’utilisateur peut voir, quel que soit leur préfixe ou leur outil, ainsi que les vues.
- **Enregistrements :** nombre exact, avec un `SELECT COUNT(*)` par table. Le nombre donné par la description de la base
  n’est souvent qu’une estimation. Il n’est repris que si le comptage dépasse
  [45 secondes](#durée-maximale-dune-requête).
  Ne pas compter les vues, dont le calcul peut être très long : laisser la case vide.
- **Champs :** nombre total de champs de la table.
- **Champs par type et index :** sept familles de champs et trois sortes d’index, décrites dans
  [Compter les champs par type et les index](#compter-les-champs-par-type-et-les-index).
- **Modifiée le :** date parfois absente, selon le serveur : laisser la case vide.

### Fichier Excel

- **Nom :** `Scan BDD - Tables.xlsx`.
- **Emplacement :** `[Nom du site] - Diagnostics`, puis `Scan BDD`, puis un répertoire au nom de la base. Les distinguer si deux
  bases d’un même site portent le même nom.
- **Colonnes :** Schéma (PostgreSQL), Table, Type, Enregistrements, Comptage (exact ou estimé), Champs, Texte, JSON,
  Binaires, Entiers, Décimaux, Dates, Autres, Index uniques, Index non uniques, Index spatiaux, Taille, Moteur, Créée le,
  Modifiée le.
- **Onglet « Types de champs » :** une ligne par table et par type exact.
- **Présentation :** noms de colonnes en gras, centrés, sur fond gris ; ligne des noms figée ; tables triées par nom ; autres
  cellules sans couleur, sans quadrillage stylisé et sans style de bordure.

### Affichage dans l’interface

Un bloc « Tables de la base » s’affiche sous le journal, dans la page Scan BDD. La page Diagnostics ne change pas.

- **Tableau en lecture seule**, paginé et trié comme les autres : Table, Enregistrements, Champs, les sept familles de
  champs, les trois sortes d’index, Taille, Modifiée le. Le détail des types s’affiche au survol du nombre de champs.
- **Même source :** le tableau relit le fichier Excel du dernier scan de la base choisie, et affiche sa date.
- **Bouton « Ouvrir le dossier des résultats »** pour accéder au fichier Excel.
- **Base sans table visible :** afficher « Aucune table visible dans cette base. »

## Maquettes

Ces dessins montrent le résultat attendu, avec le menu et la version prévus par le [chantier divers](CHANTIER_DIVERS.md).
Les noms, les adresses et les tables sont fictifs.

### Page Sites

Le bloc « Bases de données » s’ajoute sous les détails du site, uniquement dans GhostRider-Dev.

![Page Sites avec deux bases de données enregistrées](ressources/images/maquettes/scan-bdd-1-sites.svg)

### Fenêtre d’une base

Elle s’ouvre avec « Ajouter une base » ou « Modifier ». Ici, le test de connexion a réussi.

![Fenêtre de modification d’une base de données](ressources/images/maquettes/scan-bdd-2-base.svg)

### Messages d’échec

![Messages affichés quand la connexion échoue](ressources/images/maquettes/scan-bdd-3-messages.svg)

### Page Scan BDD

![Page Scan BDD prête à lancer un scan](ressources/images/maquettes/scan-bdd-4-page.svg)

### Résultats du scan

La même page, une fois le scan terminé. L’encart « Grands principes » reste en haut de la page ; il n’est pas redessiné ici.

![Page Scan BDD avec la liste des tables](ressources/images/maquettes/scan-bdd-5-tables.svg)

## Règles à respecter

- Aucune modification de la base : le scan n’envoie que des lectures.
- Aucun mot de passe ni donnée personnelle dans les rapports, les journaux ou les fichiers suivis par Git.
- Écrire le nouveau scan sans modifier les analyseurs du mode autonome.
- Tout nouveau texte est écrit en français et traduit en anglais dans la même modification.
- Adapter les consignes locales et la documentation, qui réservent aujourd’hui l’interface à ScanPur et décrivent une page
  sans traitement.

## Tâches

Avancement au 27 décembre 2026 : les tâches de développement sont terminées et intégrées à `GhostRider-Dev.exe` 1.7. Elles seront cochées une fois l’interface validée.

- [x] Vérifier que l’hébergeur du site de test accepte les connexions extérieures à sa base, et autoriser l’adresse IP du
  poste si besoin. Connexion réussie le 27 décembre 2026, confirmée par l’auteur.
- [ ] Terminer les corrections de l’interface du [chantier divers](CHANTIER_DIVERS.md).
- [ ] Créer la table `bases_donnees` et le chiffrement du mot de passe.
- [ ] Ajouter le bloc « Bases de données » et la fenêtre d’une base dans la page Sites de GhostRider-Dev.
- [ ] Ajouter « Tester la connexion » et ses messages.
- [ ] Écrire le nouveau scan : connexion en lecture seule, limite de 45 secondes, liste des tables et fichier Excel.
- [ ] Rendre la page Scan BDD fonctionnelle : choix de la base, bouton, journal et tableau des tables.
- [ ] Traduire les textes, embarquer les bibliothèques de connexion et mettre à jour la documentation.
- [ ] Après la fabrication de `GhostRider-Dev.exe`, essayer avec l’auteur le scan sur de vraies bases MySQL et PostgreSQL.

## Remarques de l’essai

Relevées par l’auteur pendant l’essai de `GhostRider-Dev.exe` 1.6.1, le 27 décembre 2026.

### Encart séparé pour les bases de données

- [ ] À corriger.

**Avancement :** corrigé dans `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026. Reste à l’essayer.

**Où :** page Sites de GhostRider-Dev.

**Constat :** le bloc « Bases de données » se trouve dans l’encart « Configuration du site sélectionné », entre les détails
du site et le bouton « Enregistrer la configuration ». Ce bouton semble donc enregistrer aussi les bases.

**Correction demandée :** donner à « Bases de données » son propre encart blanc, comme « Site sélectionné ». Ordre de la
page :

1. « Site sélectionné » ;
2. « Configuration du site sélectionné », terminé par « Enregistrer la configuration » ;
3. « Bases de données », avec son texte d’aide, ses bases et « Ajouter une base » ;
4. « Sites enregistrés ».

Cette correction remplace la position montrée dans la [maquette de la page Sites](#page-sites).

**À modifier :** `interface/fenetre.py`, méthode `_sites` : placer `bloc_bases` dans sa propre carte et masquer la carte
entière dans GhostRider, pour ne pas y laisser un encart vide.

**Contrôles :** page Sites sans base et avec plusieurs bases, en français et en anglais, puis page inchangée dans
GhostRider.

### Préciser « scan BDD » dans les champs à compléter

- [ ] À corriger.

**Avancement :** corrigé dans `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026. Reste à l’essayer.

**Où :** page Sites de GhostRider-Dev, bloc « Bases de données », sous le nom d’une base incomplète.

**Constat :** le texte « À compléter avant un scan : Serveur, Nom de la base, Utilisateur » ne dit pas de quel scan il
s’agit. Ces champs ne servent pas à Scan fichiers.

**Correction demandée :** « À compléter avant un scan BDD : … ». La liste des champs manquants ne change pas.

**À modifier :**

- `interface/bases_donnees.py`, en gardant l’espace insécable avant « : » ;
- la clé correspondante de `interface/ressources/langues/en.json`. Traduction proposée : « To complete before a DB scan: … ».

**Contrôles :** tests internes des langues, puis affichage d’une base incomplète en français et en anglais.

### Indiquer le type et la version du serveur

- [ ] À corriger.

**Avancement :** corrigé dans `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026. Reste à l’essayer.

**Où :** page Scan BDD de GhostRider-Dev, journal du scan et fichier `Scan BDD - Tables.xlsx`.

**Constat :** « MySQL / MariaDB » est un seul choix, et GhostRider reconnaît ensuite le serveur d’après la version annoncée.
Cette information n’apparaît nulle part. On ne sait donc pas quel serveur a réellement été essayé, alors que les
[critères de recette](#critères-de-recette) demandent de le documenter.

**Correction demandée :** afficher le type et la version du serveur, MySQL, MariaDB ou PostgreSQL :

- dans le journal, juste après la connexion. Texte proposé : « Serveur : MariaDB 10.11.6 » ;
- dans l’onglet « Scan » du fichier Excel, sur une nouvelle ligne « Version du serveur ».

**À modifier :**

- `interface/scan_bdd.py` : conserver la version déjà lue par `ConnexionMysql.preparer`, la lire aussi pour PostgreSQL, puis
  la transmettre au journal et à `exporter` ;
- `interface/ressources/langues/en.json` : traduction du message du journal ;
- `ressources/DOCUMENTATION_TECHNIQUE.md` : contenu de l’onglet « Scan ».

**Point d’attention :** `_lire_origine` lit les lignes 2 à 5 de l’onglet « Scan » pour reconnaître la base. Ajouter la nouvelle
ligne après elles, sinon les résultats existants ne seraient plus retrouvés.

**Contrôles :** journal en français et en anglais, fichier Excel pour MySQL ou MariaDB et pour PostgreSQL, puis lecture d’un
fichier produit avant cette correction.

### Compter les champs par type et les index

- [ ] À réaliser. Présentation validée par l’auteur le 27 décembre 2026.

**Avancement :** code écrit le 27 décembre 2026 et essayé sur de vrais serveurs MySQL 8.0 et PostgreSQL 16, avec des tables
fictives. `GhostRider-Dev.exe` ne l’intègre pas encore. Restent la fabrication, l’essai de l’interface et l’essai sur MariaDB.
Le tableau tient en entier sur un écran de 1920 pixels de large ; en dessous, il défile horizontalement.

**Où :** page Scan BDD de GhostRider-Dev, tableau « Tables de la base », et fichier `Scan BDD - Tables.xlsx`.

**Constat :** « Champs texte » additionne des types très différents : textes courts, textes longs, JSON et binaires. Le nombre
affiché ne dit pas lesquels, et un écart ne peut pas être expliqué, comme pour `j4_users`. Les nombres, les dates et les
index ne sont pas comptés.

**Demande de l’auteur :** un comptage plus précis des types de champs, avec les champs numériques décimaux et non décimaux,
les champs de date, et les index uniques, non uniques et spatiaux.

**Champs :** une colonne par famille, à la place de « Champs texte ». Chaque champ est compté dans une seule famille.

| Colonne | MySQL et MariaDB | PostgreSQL |
| --- | --- | --- |
| Texte | `char`, `varchar`, `tinytext`, `text`, `mediumtext`, `longtext` | types texte, `xml` |
| JSON | `json` | `json`, `jsonb` |
| Binaires | `binary`, `varbinary`, `tinyblob`, `blob`, `mediumblob`, `longblob` | `bytea` |
| Entiers | `tinyint`, `smallint`, `mediumint`, `int`, `bigint` | `smallint`, `integer`, `bigint` |
| Décimaux | `decimal`, `float`, `double` | `numeric`, `real`, `double precision`, `money` |
| Dates | `date`, `datetime`, `timestamp`, `time`, `year` | `date`, `timestamp`, `time`, avec ou sans fuseau, `interval` |
| Autres | `enum`, `set`, `bit`, types spatiaux et tout autre type | `boolean`, listes de valeurs, types spatiaux et tout autre type |

Dans PostgreSQL, un tableau de valeurs suit la famille de ses éléments. Un type inconnu va dans « Autres », jamais ignoré.

**Index :** trois colonnes. Chaque index est compté une seule fois, même s’il porte sur plusieurs champs.

| Colonne | Contenu |
| --- | --- |
| Index uniques | index qui interdisent les doublons, clé primaire comprise |
| Index non uniques | tous les autres index, dont ceux de recherche en texte intégral (`FULLTEXT`), sauf les index spatiaux |
| Index spatiaux | MySQL et MariaDB : type `SPATIAL`. PostgreSQL : index `gist`, `spgist` ou `brin` sur un champ géométrique ou géographique |

**Tableau de l’interface :** Table, Enregistrements, Champs, Texte, JSON, Binaires, Entiers, Décimaux, Dates, Autres,
Index uniques, Index non uniques, Index spatiaux, Taille, Modifiée le. Au survol du nombre de champs, afficher le détail
exact. Exemple : « varchar : 8, int : 4, datetime : 3, text : 2 ».

**Fichier Excel :**

- onglet « Tables » : remplacer « Champs texte » par les sept familles, puis ajouter les trois colonnes d’index ;
- nouvel onglet « Types de champs », une ligne par table et par type : Schéma, Table, Type de champ, Famille, Nombre.

**À modifier :**

- `interface/scan_bdd.py` : lire le nombre de champs par table et par type, ainsi que les index, dans la description de la
  base ; en déduire les familles et les totaux, puis adapter `exporter` et `lire_resultats` ;
- `interface/fenetre.py` : colonnes du tableau et détail au survol ;
- `interface/ressources/langues/en.json` : nouveaux noms de colonnes et texte du survol, retrait de « Champs texte » ;
- `ressources/DOCUMENTATION_TECHNIQUE.md` et les parties [Informations relevées](#informations-relevées),
  [Fichier Excel](#fichier-excel) et [Affichage dans l’interface](#affichage-dans-linterface) de ce chantier.

**Points d’attention :**

- **Largeur du tableau :** il passe de 6 à 15 colonnes. Garder les noms de tables lisibles et permettre le défilement
  horizontal dans une petite fenêtre.
- **MariaDB :** un champ créé en `JSON` y est enregistré en `longtext`. Il sera donc compté dans Texte, et non dans JSON.
- **Oui ou non :** MySQL et MariaDB enregistrent ces champs en `tinyint`, donc dans Entiers. PostgreSQL a un type `boolean`,
  compté dans Autres.
- **Index de plusieurs champs :** MySQL et MariaDB les décrivent avec une ligne par champ. Compter les noms d’index
  distincts, et non les lignes.
- **PostgreSQL :** un index `gist` n’est pas toujours spatial. Vérifier le type du champ indexé.
- **Résultats existants :** `lire_resultats` refuse un fichier dont les colonnes ont changé. Continuer à lire les fichiers
  produits avant cette modification, avec les nouvelles cases vides, et inviter à relancer le scan pour obtenir le détail.
- **Lecture seule :** le comptage porte sur la description des tables, jamais sur leur contenu.

**Contrôles :**

- pour chaque table, la somme des sept familles donne le nombre de champs, comme la somme de l’onglet « Types de champs » ;
- pour chaque table, la somme des trois colonnes d’index donne le nombre d’index vu dans l’outil d’administration ;
- essayer une table avec un index de plusieurs champs, un index `FULLTEXT` et un index spatial, et une table sans index ;
- essayer MySQL ou MariaDB et PostgreSQL, un ancien fichier Excel, puis l’affichage en français et en anglais, en plein
  écran et dans une petite fenêtre.

## Essais sur de vraies bases

**27 décembre 2026 — base du site de test, type « MySQL / MariaDB ».** Premier scan réel, terminé et enregistré dans le
fichier Excel.

| Table | Enregistrements | Comptage | Champs | Champs texte | Taille |
| --- | --- | --- | --- | --- | --- |
| `j4_content` | 131 | exact | 30 | 13 | 640 Ko |
| `j4_users` | 555 | exact | 17 | 10 | 272 Ko |

Le fichier est à l’emplacement prévu, avec les colonnes prévues. Il ne contient ni utilisateur ni mot de passe.

Reste à vérifier dans l’outil d’administration de la base :

- [ ] Type et version du serveur, avec `SELECT VERSION()` : les comparer à la ligne « Serveur » du journal.
- [ ] Liste des tables : confirmer que la base n’en contient que deux, et que l’utilisateur a bien accès à toutes.
- [ ] Nombres d’enregistrements, avec un `SELECT COUNT(*)` par table.
- [ ] Champs texte de `j4_users` : 10 relevés, alors que 9 étaient attendus pour Joomla 4, nombre à confirmer lui aussi.
  Le [comptage par type](#compter-les-champs-par-type-et-les-index) aidera à expliquer l’écart.

L’essai sur PostgreSQL reste à faire.

## Critères de recette

- Un site accepte plusieurs bases, et tous les champs peuvent rester vides.
- Le mot de passe n’est lisible ni dans la base SQLite, ni dans un journal, ni dans le fichier Excel.
- Chaque échec de connexion affiche un message compréhensible, sans bloquer l’interface.
- Le fichier Excel et le tableau de l’interface donnent les mêmes tables, les mêmes nombres d’enregistrements et de champs
  que l’outil d’administration de la base.
- Le scan réussit sur la base du site de test, sans jamais écrire ses accès dans un fichier suivi par Git.
- Le code prévoit MySQL, MariaDB et PostgreSQL. Indiquer dans la documentation ceux qui ont réellement été essayés.
- Une requête de plus de 45 secondes arrête le scan, avec un message clair. Si c’est un comptage, le nombre estimé est
  affiché avec « ≈ » et le scan continue.
- Aucune écriture n’est envoyée à la base.
- Retirer une base supprime ses accès de la base SQLite et conserve les fichiers Excel.
- GhostRider est inchangé et ouvre toujours la base SQLite commune.
