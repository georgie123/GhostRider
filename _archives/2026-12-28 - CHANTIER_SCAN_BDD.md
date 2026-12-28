# Chantier scan BDD

**État au 27 décembre 2026 : la liste des tables et la recherche de contenus suspects sont développées, mais pas encore
validées. Il reste à fabriquer `GhostRider-Dev.exe`, puis à l’essayer sur de vraies bases : voir
[Reste à faire](#reste-à-faire).**

## Sommaire

- [Objectif](#objectif)
- [Avancement](#avancement)
  - [Reste à faire](#reste-à-faire)
  - [Développé](#développé)
- [Point de départ](#point-de-départ)
  - [Les analyseurs du mode autonome](#les-analyseurs-du-mode-autonome)
  - [Ce que les motifs existants détectaient](#ce-que-les-motifs-existants-détectaient)
- [Décisions prises](#décisions-prises)
  - [Décisions sur les accès et la liste des tables](#décisions-sur-les-accès-et-la-liste-des-tables)
  - [Décisions sur la recherche](#décisions-sur-la-recherche)
  - [Réglages retenus pendant le développement](#réglages-retenus-pendant-le-développement)
- [Informations de connexion](#informations-de-connexion)
  - [Champs](#champs)
  - [Nouvelle table](#nouvelle-table)
  - [Mot de passe](#mot-de-passe)
  - [Tester la connexion](#tester-la-connexion)
  - [Points d’attention](#points-dattention)
- [Liste des tables](#liste-des-tables)
  - [Durée maximale d’une requête](#durée-maximale-dune-requête)
  - [Informations relevées](#informations-relevées)
  - [Compter les champs par type et les index](#compter-les-champs-par-type-et-les-index)
  - [Fichier Excel des tables](#fichier-excel-des-tables)
  - [Tableau des tables](#tableau-des-tables)
- [Recherche des contenus suspects](#recherche-des-contenus-suspects)
  - [Champs à inspecter](#champs-à-inspecter)
  - [Où faire la recherche](#où-faire-la-recherche)
  - [Lecture des tables](#lecture-des-tables)
  - [Fragments à rechercher](#fragments-à-rechercher)
  - [Données personnelles et secrets](#données-personnelles-et-secrets)
  - [Fichier Excel des contenus suspects](#fichier-excel-des-contenus-suspects)
  - [Tableau des contenus suspects](#tableau-des-contenus-suspects)
  - [Couverture](#couverture)
- [Maquettes](#maquettes)
  - [Maquette de la page Sites](#maquette-de-la-page-sites)
  - [Maquette de la fenêtre d’une base](#maquette-de-la-fenêtre-dune-base)
  - [Maquette des messages d’échec](#maquette-des-messages-déchec)
  - [Maquette de la page Scan BDD](#maquette-de-la-page-scan-bdd)
  - [Maquette des résultats](#maquette-des-résultats)
- [Règles à respecter](#règles-à-respecter)
- [Contrôles de la recherche](#contrôles-de-la-recherche)
- [Essais sur de vraies bases](#essais-sur-de-vraies-bases)
- [Critères de recette](#critères-de-recette)

## Objectif

Rendre fonctionnelle la page Scan BDD de GhostRider-Dev, sans tenir compte de l’outil du site et sans jamais modifier la
base. Le scan se fait en deux étapes, avec un bouton pour chacune :

1. [lister les tables](#liste-des-tables), avec leurs nombres d’enregistrements, de champs par type et d’index ;
2. [chercher les contenus suspects](#recherche-des-contenus-suspects) dans les champs texte et JSON des tables cochées, et
   indiquer où ils se trouvent : table, champ et enregistrement.

Le scan signale. Il ne corrige rien : la production de requêtes de nettoyage serait un autre chantier.

## Avancement

Une case cochée signifie « développé et testé avec des données fictives ». L’essai par l’auteur figure dans
[Reste à faire](#reste-à-faire).

### Reste à faire

- [ ] Fabriquer `GhostRider-Dev.exe` avec le comptage des champs et la recherche de contenus suspects.
- [ ] Essayer l’interface avec l’auteur : pages Sites et Scan BDD, en français et en anglais.
- [ ] Renseigner le « Domaine du site » du site de test, puis chercher les contenus suspects dans sa base. Mesurer la durée,
  la mémoire utilisée et le nombre de fausses alertes.
- [ ] Comparer la liste des tables de cette base avec l’outil d’administration :
  - type et version du serveur, avec `SELECT VERSION()` ;
  - nombre de tables : confirmer que la base n’en contient que deux, et que l’utilisateur a bien accès à toutes ;
  - nombres d’enregistrements, avec un `SELECT COUNT(*)` par table ;
  - champs texte de `j4_users` : 10 relevés, alors que 9 étaient attendus pour Joomla 4, nombre à confirmer lui aussi. Le
    [comptage par type](#compter-les-champs-par-type-et-les-index) aidera à expliquer l’écart.
- [ ] Essayer une base du serveur PostgreSQL local de l’auteur.
- [ ] Contrôler le comptage des champs par type et des index sur MariaDB.

### Développé

Dans `GhostRider-Dev.exe` 1.7, fabriqué le 27 décembre 2026 :

- [x] Table `bases_donnees`, mot de passe chiffré et fenêtre d’une base dans la page Sites.
- [x] « Tester la connexion » et ses messages. L’hébergeur du site de test accepte la connexion, confirmée par l’auteur.
- [x] Scan en lecture seule, limite de 45 secondes, liste des tables et fichier Excel.
- [x] Page Scan BDD : choix de la base, bouton, journal et tableau des tables.
- [x] Textes traduits, bibliothèques de connexion embarquées et documentation mise à jour.
- [x] Remarques de l’essai de la version 1.6.1 : encart séparé pour « Bases de données », « scan BDD » précisé dans les champs
  à compléter, type et version du serveur indiqués.

Écrit depuis, pas encore dans l’exécutable :

- [x] Comptage des champs par type et des index.
- [x] « Domaine du site » et « Domaines de confiance » dans la page Sites.
- [x] Recherche de contenus suspects : lecture par lots, fragments, extraits, masquage, fichier Excel et couverture.
- [x] Cases à cocher des tables, avancement de la recherche et bouton d’arrêt.

## Point de départ

Avant ce chantier, la page contenait seulement la liste des sites. L’interface n’enregistrait aucun accès à une base, et les
bibliothèques de connexion n’étaient pas embarquées dans l’exécutable.

### Les analyseurs du mode autonome

Trois analyseurs existent dans `scans/BDD/`, chacun lié à un outil : Joomla, LimeSurvey et OwnCloud. Le nouveau scan repart
de zéro : il ne les utilise pas. Ils restent disponibles en mode autonome, sans changement.

L’analyseur Joomla lance une requête par motif et par champ, avec `REGEXP`, sur presque toutes les tables. Les deux autres
suivent le même principe.

- **Coût :** avec 13 motifs et 500 champs, cela fait 6 500 requêtes, et chacune parcourt toute la table.
- **Compatibilité :** chaque serveur a sa propre syntaxe d’expressions régulières. Des motifs ont été retirés ou simplifiés
  pour cette raison.
- **Périmètre :** ils ne connaissent pas PostgreSQL.

À reprendre comme idées : le test de l’hôte des scripts externes, le masquage des secrets et le bilan de couverture.

### Ce que les motifs existants détectaient

Le projet avait deux listes : 13 motifs pour les bases, surtout des mots de spam, et 41 motifs forts pour le code PHP, utilisés
seulement sur les fichiers. Essai du 27 décembre 2026, avec les deux listes réunies, sur des exemples fictifs :

| Contenu placé dans un champ | Détecté |
| --- | --- |
| `eval(base64_decode(…))` | Oui, mais seulement par la liste des fichiers |
| `<script src="https://exemple.test/a.js">` | Non |
| `<iframe>` rendu invisible | Non |
| `<img onerror=…>` | Non |
| Lien `javascript:` | Non |
| JavaScript codé, avec `atob(…)` | Non |
| Lien de spam caché hors de l’écran | Non |
| Simple balise `<?php` | Non |

**Conséquence :** réutiliser les listes existantes ne suffisait pas. Une base piratée contient surtout du HTML et du JavaScript
injectés dans des articles, des modules ou des réglages. Une liste propre aux bases de données a donc été ajoutée.

## Décisions prises

### Décisions sur les accès et la liste des tables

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
- 26 décembre 2026 : arrêter le chantier à la liste des tables. Décision complétée le 27 décembre 2026 par la
  [recherche de contenus suspects](#recherche-des-contenus-suspects).
- 26 décembre 2026 : essayer MySQL et PostgreSQL avec l’auteur, sur de vraies bases, après la fabrication de
  `GhostRider-Dev.exe` : la base du site de test et le serveur PostgreSQL local.
- 26 décembre 2026 : « Retirer » supprime seulement les accès à une base, après confirmation. Les résultats restent.
- 26 décembre 2026 : demander le type de base et prévoir PostgreSQL, en plus de MySQL et MariaDB, dès ce chantier.

### Décisions sur la recherche

- 27 décembre 2026 (question 1) : chercher les fragments [dans GhostRider](#où-faire-la-recherche), après une seule lecture de
  chaque table.
- 27 décembre 2026 (question 2) : toutes les tables sont cochées au départ dans « Tables de la base ». L’utilisateur peut en
  décocher, et les tables décochées sont indiquées dans la [couverture](#couverture).
- 27 décembre 2026 (question 3) : lancer la recherche par un second bouton, « Chercher les contenus suspects », une fois les
  tables listées. « Lancer le scan BDD » continue de lister les tables seulement.
- 27 décembre 2026 (question 4) : ne pas inspecter les champs binaires au départ. Indiquer leur nombre pour chaque table dans
  la [couverture](#couverture).
- 27 décembre 2026 (question 5) : si une table est trop lente, garder ses alertes, la marquer « Partielle » et passer à la
  suivante. Si trois tables de suite sont trop lentes, arrêter la recherche et garder les résultats obtenus. La liste des
  tables garde sa règle actuelle : abandon si une requête dure plus de 45 secondes.
- 27 décembre 2026 (question 6) : lire toutes les valeurs en entier, sans limite de longueur. Les plus longues sont lues par
  [morceaux](#lecture-des-tables).
- 27 décembre 2026 (question 7) : chercher les neuf [familles de fragments](#familles-de-fragments) dès la première version.
  Les alertes faibles, comme les mots de spam, sont classées après les autres.
- 27 décembre 2026 (question 8) : ajouter deux champs dans la page Sites, « Domaine du site », obligatoire, et « Domaines de
  confiance », facultatif. Voir [Domaines d’un site](#domaines-dun-site).
- 27 décembre 2026 (question 9) : montrer un extrait d’environ 150 caractères autour du fragment, avec les
  [secrets masqués](#données-personnelles-et-secrets).
- 27 décembre 2026 (question 10) : ne pas tenir compte de l’outil du site au départ. La même recherche s’applique à toutes les
  bases. Des règles propres à un outil pourront venir en complément.

### Réglages retenus pendant le développement

Ces choix ont été faits en développant. Ils restent modifiables après l’essai sur la base du site de test.

| Réglage | Choix |
| --- | --- |
| Champs trop courts | Moins de 10 caractères : ignorés, et cités dans la couverture |
| Catégorie du HTML et du JavaScript | Nouvelle catégorie `SCRIPT SUSPECT` |
| Mots de spam | Au moins deux mots différents dans la même valeur |
| Code HTML affiché comme du texte | Signalé avec une force faible |
| Script écrit directement dans un contenu | Famille ajoutée, « Script intégré », de force moyenne |
| Cadre externe visible | Non signalé : les vidéos et les cartes en utilisent |
| Base64 | Non décodé dans cette version |
| Nombre maximal d’alertes | 500 par table et par famille, avec le nombre total trouvé |
| Valeurs lues à part | À partir de 100 000 caractères, pour garder des lots légers |

## Informations de connexion

### Champs

Dans la page Sites, un encart « Bases de données » permet d’ajouter, de modifier et de retirer une ou plusieurs bases. Il est
séparé de la configuration du site et placé entre « Configuration du site sélectionné » et « Sites enregistrés ». Il
s’affiche uniquement dans GhostRider-Dev, car la page Sites est commune aux deux versions.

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
de l’utilisateur : s’il en manque un, la page Scan BDD indique lequel et le scan ne démarre pas. La page Sites affiche alors
« À compléter avant un scan BDD : … » sous le nom de la base.

Le bouton « Retirer » demande une confirmation, puis supprime les accès enregistrés, mot de passe compris. La base de
données elle-même n’est pas touchée, et les fichiers Excel déjà produits restent dans le dossier du site. Le dialogue le
précise.

### Nouvelle table

Une ligne par base, rattachée à un site :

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

La base SQLite est commune à GhostRider et à GhostRider-Dev. Les accès sont dans une table à part, que
GhostRider ignore.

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

Le bouton « Tester la connexion » se trouve à côté de chaque base, dans la page Sites. Il essaie les valeurs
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

## Liste des tables

### Durée maximale d’une requête

Si une requête dépasse 45 secondes, tout le scan s’arrête : les requêtes suivantes ne sont pas lancées. Cette limite vaut
pour chaque requête, pas pour la durée totale du scan.

**Exception :** si le comptage des enregistrements d’une table dépasse 45 secondes, seul ce comptage est arrêté. Le nombre
estimé par le serveur le remplace, précédé de « ≈ » dans l’interface, et le scan passe à la table suivante.
Rouvrir la connexion si l’arrêt l’a coupée.

- **Arrêt côté serveur :** demander la limite au serveur à l’ouverture de la connexion, avec `max_execution_time` pour MySQL
  (45000 millisecondes), `max_statement_time` pour MariaDB (45 secondes) ou `statement_timeout` pour PostgreSQL (45000
  millisecondes). La requête ne continue ainsi pas à charger le serveur du site.
- **Arrêt côté GhostRider :** prévoir aussi un délai de lecture dans la connexion, pour les serveurs qui ne connaissent pas
  ces réglages.
- **Encart « Grands principes » :** l’annoncer à l’utilisateur. Texte : « Le scan lit votre base de données sans jamais la
  modifier. Il est abandonné si une requête dure plus de 45 secondes. »
- **Message :** « Scan abandonné : une requête a duré plus de 45 secondes. »
- **Résultats :** ne jamais présenter un scan abandonné comme un scan terminé.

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
tables fictives. La liste des tables a aussi fonctionné sur MariaDB 11.2 ; le comptage par type et les
index restent à y contrôler.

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

### Compter les champs par type et les index

Présentation demandée et validée par l’auteur le 27 décembre 2026, à la place d’un seul nombre de « champs texte », trop peu
précis.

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

Particularités :

- **MariaDB :** un champ créé en `JSON` y est enregistré en `longtext`. Il sera donc compté dans Texte, et non dans JSON.
- **Oui ou non :** MySQL et MariaDB enregistrent ces champs en `tinyint`, donc dans Entiers. PostgreSQL a un type `boolean`,
  compté dans Autres.
- **Index de plusieurs champs :** MySQL et MariaDB les décrivent avec une ligne par champ. Compter les noms d’index
  distincts, et non les lignes.
- **PostgreSQL :** un index `gist` n’est pas toujours spatial. Vérifier le type du champ indexé.

Contrôles à refaire sur une vraie base :

- pour chaque table, la somme des sept familles donne le nombre de champs, comme la somme de l’onglet « Types de champs » ;
- pour chaque table, la somme des trois colonnes d’index donne le nombre d’index vu dans l’outil d’administration ;
- essayer une table avec un index de plusieurs champs, un index `FULLTEXT` et un index spatial, et une table sans index ;
- essayer MySQL ou MariaDB et PostgreSQL, un ancien fichier Excel, puis l’affichage en français et en anglais, en plein
  écran et dans une petite fenêtre.

### Fichier Excel des tables

- **Nom :** `Scan BDD - Tables.xlsx`.
- **Emplacement :** `[Nom du site] - Diagnostics`, puis `Scan BDD`, puis un répertoire au nom de la base. Les distinguer si deux
  bases d’un même site portent le même nom.
- **Colonnes :** Schéma (PostgreSQL), Table, Type, Enregistrements, Comptage (exact ou estimé), Champs, Texte, JSON,
  Binaires, Entiers, Décimaux, Dates, Autres, Index uniques, Index non uniques, Index spatiaux, Taille, Moteur, Créée le,
  Modifiée le.
- **Onglet « Types de champs » :** une ligne par table et par type exact : Schéma, Table, Type de champ, Famille, Nombre.
- **Onglet « Scan » :** base scannée, date, nombre de tables, type et version du serveur, par exemple « MariaDB 10.11.6 ».
  La version est aussi affichée dans le journal.
- **Présentation :** noms de colonnes en gras, centrés, sur fond gris ; ligne des noms figée ; tables triées par nom ; autres
  cellules sans couleur, sans quadrillage stylisé et sans style de bordure.

### Tableau des tables

Un bloc « Tables de la base » s’affiche sous le journal, dans la page Scan BDD. La page Diagnostics ne change pas.

- **Tableau en lecture seule**, paginé et trié comme les autres : Table, Enregistrements, Champs, les sept familles de
  champs, les trois sortes d’index, Taille, Modifiée le. Le détail des types s’affiche au survol du nombre de champs.
- **Même source :** le tableau relit le fichier Excel du dernier scan de la base choisie, et affiche sa date.
- **Bouton « Ouvrir le dossier des résultats »** pour accéder au fichier Excel.
- **Largeur :** le tableau tient en entier sur un écran de 1920 pixels de large ; en dessous, il défile horizontalement.
- **Anciens fichiers :** un fichier produit avant le comptage par type reste lisible, avec les nouvelles cases vides et une
  invitation à relancer le scan.
- **Base sans table visible :** afficher « Aucune table visible dans cette base. »

## Recherche des contenus suspects

### Champs à inspecter

- **Famille Texte :** `char`, `varchar` et tous les types `text`. Sur PostgreSQL, aussi `xml`, les tableaux de textes et les
  domaines fondés sur du texte.
- **Famille JSON :** `json`, et `jsonb` sur PostgreSQL. MariaDB enregistre un champ `JSON` en `longtext` : il est donc inspecté
  avec la famille Texte.
- **Champs binaires :** non inspectés dans la première version, mais signalés dans la [couverture](#couverture). Certains outils
  y rangent du texte : les inspecter reste possible plus tard.
- **Champs trop courts :** un champ de quelques caractères ne peut pas contenir de fragment utile. Ceux de moins
  de 10 caractères sont ignorés.
- **Vues :** à ignorer. Leur contenu vient de tables déjà lues, et leur calcul peut être long. Leur définition peut en
  revanche cacher quelque chose, comme les déclencheurs et les procédures : sujet à garder pour une autre étape.
- **Tables volumineuses et peu utiles :** journaux, caches, sessions et index de recherche. Ne pas les exclure d’office :
  du code malveillant peut s’y trouver. Les laisser décocher par l’utilisateur.
- **Droits :** une table visible mais illisible est signalée dans la couverture.

### Où faire la recherche

| Solution | Avantages | Inconvénients |
| --- | --- | --- |
| A. Sur le serveur, avec ses expressions régulières | Peu de données transférées | Une syntaxe par serveur, beaucoup de requêtes, charge le site |
| B. Dans GhostRider, après lecture des champs | Une seule lecture par table, mêmes résultats sur tous les serveurs, contenus codés décodables | Tout le texte est transféré |
| C. Tri simple sur le serveur avec `LIKE`, puis contrôle dans GhostRider | Moins de transfert | Ne voit pas les contenus codés, chaque ligne est quand même lue par le serveur |

**Décision du 27 décembre 2026 : la solution B.** Chaque enregistrement est lu une fois, avec tous ses
champs texte et JSON, puis comparé à tous les fragments. Le serveur du site ne fait que lire.

**Durée mesurée :** le 27 décembre 2026, les 54 motifs actuels ont parcouru environ 1,2 million de caractères par seconde sur
le poste de l’auteur. Une base de 100 millions de caractères demanderait donc moins d’une minute et demie de calcul, sans
compter le transfert, qui dépend de la connexion. La recherche développée reste à mesurer sur la base du site de test.

La solution C pourrait servir de mode rapide plus tard, pour une très grosse table.

### Lecture des tables

- **Par lots, dans l’ordre de la clé primaire :** chaque requête reprend après le dernier enregistrement lu. Elle reste
  courte, et le scan peut continuer après une coupure. Exemple pour une clé simple :

```sql
SELECT id, title, introtext
FROM j4_content
WHERE id > :dernier_id
ORDER BY id
LIMIT 500 ;
```

- **Clé sur plusieurs champs :** même principe, en comparant tous les champs de la clé. Écrire la condition sous la forme
  `a >= :a AND (a > :a OR b > :b)` : avec `(a, b) > (:a, :b)`, MySQL risque de relire toute la table à chaque lot.
- **Table sans clé primaire :** utiliser une clé unique dont aucun champ n’est vide, sinon une seule lecture continue. Dans ce
  dernier cas, la table ne peut pas être reprise après 45 secondes, et le résultat ne peut pas désigner l’enregistrement :
  l’indiquer.
- **Taille des lots :** 500 enregistrements au plus. Commencer par 50 si un champ peut être très long, puis passer à 500 si le
  premier lot est léger, pour ne pas remplir la mémoire.
- **Valeurs très longues :** les lire en entier, sans les mettre dans un lot. Au-delà de 100 000 caractères, le lot donne
  seulement leur longueur ; GhostRider les demande ensuite une par une, en morceaux d’un million de caractères, puis les
  recolle avant la recherche. Un fragment à cheval sur deux morceaux est ainsi trouvé, et le JSON reste décodable. Cette
  méthode évite aussi la taille maximale d’un échange avec MySQL et MariaDB (`max_allowed_packet`). La limite de 45 secondes
  s’applique à chaque morceau.
- **Lot de plus de 45 secondes :** le recommencer avec dix fois moins d’enregistrements. Si ce petit lot dépasse aussi la
  limite, la table est trop lente : la marquer « Partielle » et passer à la suivante.
- **Trois tables trop lentes de suite :** arrêter la recherche en gardant les résultats obtenus.
- **Serveur ménagé :** une seule requête à la fois, et une limite de durée par requête.
- **Base en activité :** des enregistrements peuvent changer pendant le scan. Le résultat correspond au moment de la lecture.
- **Arrêt :** la recherche peut être longue. Un bouton permet de l’arrêter en gardant les alertes déjà trouvées,
  présentées comme un résultat partiel.

### Fragments à rechercher

#### Familles de fragments

| N° | Famille | Exemples | Force |
| --- | --- | --- | --- |
| 1 | Code PHP | `<?php`, `eval(`, `base64_decode(`, `$_POST[` | Forte |
| 2 | Script externe | `<script src=…>` vers un domaine inconnu | Forte |
| 3 | Script codé | `eval(atob(…))`, `String.fromCharCode(…)`, longues suites `\x..` | Forte |
| 4 | Cadre caché | `<iframe>` ou `<object>` invisible, ou de taille nulle | Forte |
| 5 | Action dans une balise | `onerror=`, `onload=`, lien `javascript:` | Moyenne |
| 6 | Redirection | `<meta http-equiv="refresh">`, `window.location` vers un autre domaine | Moyenne |
| 7 | Contenu caché | Texte ou liens placés hors de l’écran ou en taille nulle | Moyenne |
| 8 | Vocabulaire de spam | Casino, médicaments, crédits, et les 13 motifs actuels | Faible |
| 9 | Signatures connues | Noms de portes dérobées et de domaines déjà rencontrés | Forte |
| 10 | Script intégré | `<script>` écrit directement dans le contenu | Moyenne |

- **Une seule source :** ranger ces motifs dans `modules/motifs_recherche.py`, à côté des autres, dans une liste propre aux
  bases. Ne pas changer les listes existantes : elles servent au mode autonome et au scan des fichiers.
- **Motifs PHP existants :** en reprendre une partie. Ceux qui visent des fichiers, comme `wp-[a-z]+\.php` ou les directives
  de `.htaccess`, sont à évaluer un par un.
- **Catégories :** garder `BACKDOOR`, `SPAM SEO` et `CHAINE SUSPECTE`, déjà utilisées pour les fichiers, et ajouter
  `SCRIPT SUSPECT` pour le HTML et le JavaScript.

#### Contenus codés

Un fragment peut être présent sans être visible tel quel :

- **JSON :** les barres obliques et les chevrons peuvent être codés, comme `<\/script>` ou `\u003cscript`. Décoder la valeur, puis
  inspecter chaque texte qu’elle contient. Le faire aussi pour les champs texte contenant du JSON, comme les réglages de
  Joomla.
- **JSON incorrect :** l’inspecter comme du texte simple, sans l’ignorer.
- **Codes HTML :** `&lt;script&gt;` s’affiche comme du texte et n’est en général pas exécuté. Il est signalé avec
  une force faible.
- **Base64 :** décoder les longues suites une seule fois, puis y chercher les fragments forts. À garder pour une seconde
  version, après mesure du coût et des fausses alertes.

#### Limiter les fausses alertes

- **Scripts légitimes :** statistiques, vidéos, cartes et formulaires sont courants dans un article. Le domaine du site et
  une liste de domaines de confiance évitent de les signaler : voir [Domaines d’un site](#domaines-dun-site).
- **Articles techniques :** un site qui parle de programmation contient du code légitime. Le signaler, sans le présenter
  comme une infection certaine.
- **Mots de spam :** cette famille donnera le plus de fausses alertes. Un mot isolé ne prouve rien :
  il faut deux mots différents dans la même valeur, et ces alertes sont classées en dernier.
- **Vocabulaire de l’interface :** parler de « contenu suspect », jamais de « contenu infecté ».

#### Domaines d’un site

Deux champs sont ajoutés dans la configuration d’un site :

| Champ | Saisie | Utilisation |
| --- | --- | --- |
| Domaine du site | Obligatoire, un seul domaine | Reconnaître les scripts et les liens du site lui-même |
| Domaines de confiance | Facultatif, plusieurs domaines | Ne pas signaler leurs scripts comme externes |

- **Saisie tolérante :** accepter une adresse copiée du navigateur et n’en garder que le domaine, sans `www.`.
- **Sous-domaines :** ceux du site et des domaines de confiance sont acceptés aussi. `exemple.test.pirate.test` n’est pas un
  sous-domaine de `exemple.test`.
- **Sites déjà enregistrés :** ils n’ont pas de domaine. Ils restent utilisables pour le reste, mais le domaine est demandé au
  prochain enregistrement du site, et la recherche ne démarre pas sans lui.
- **Base SQLite commune :** GhostRider 1.6 ne connaît pas ces champs. Les ajouter sans modifier les données existantes ni
  empêcher cette version d’enregistrer un site. L’obligation est donc contrôlée par l’interface, pas par SQLite.
- **Limite :** un domaine de confiance peut lui-même être détourné, surtout s’il permet de charger d’autres scripts. Seule
  l’alerte « script externe » est retirée : le contenu reste soumis aux autres recherches.

### Données personnelles et secrets

La recherche lit le vrai contenu de la base : noms, adresses, messages, mots de passe hachés, jetons de connexion. C’est le
principal changement par rapport à la liste des tables.

- **Aucun champ enregistré en entier :** seulement un extrait d’environ 150 caractères autour du fragment.
- **Secrets masqués :** les champs dont le nom évoque un mot de passe, un jeton ou une clé sont inspectés, mais leur extrait
  est remplacé par « [MASQUÉ] ». Les règles de `modules/audit_bdd.py`, déjà utilisées en mode autonome, sont
  reprises.
- **Clé primaire :** elle peut être une adresse électronique. Elle est masquée dans ce cas.
- **Partage du fichier Excel :** un extrait peut contenir un nom ou une adresse électronique. Prévenir l’utilisateur avant
  qu’il ne partage ce fichier.
- **Journal du scan :** il donne des nombres et des noms de tables, jamais de contenu.
- **Rien ne sort du poste :** les valeurs lues ne sont ni envoyées ailleurs, ni conservées après le scan.
- **Encart « Grands principes » :** il annonce la lecture du contenu, l’enregistrement des extraits et la précaution à prendre
  avant de partager le fichier.

### Fichier Excel des contenus suspects

- **Nom :** `Scan BDD - Contenus suspects.xlsx`, dans le même répertoire que `Scan BDD - Tables.xlsx`. Un fichier séparé
  évite d’effacer un résultat en relançant l’autre scan.
- **Onglet « Contenus suspects » :** Schéma, Table, Champ, Type de champ, Enregistrement, Famille, Catégorie, Force, Fragments
  trouvés, Extrait, Longueur.
- **Onglet « Couverture » :** voir [Couverture](#couverture).
- **Une ligne par champ et par enregistrement :** regrouper les fragments trouvés dans la même valeur.
- **Sécurité :** un extrait commençant par `=` reste du texte, comme les noms de tables aujourd’hui. Aucun lien n’est
  cliquable.
- **Limites d’Excel :** environ un million de lignes par onglet. Au plus 500 alertes sont enregistrées par table et par
  famille, avec le nombre total trouvé.

### Tableau des contenus suspects

- **Dans la page Scan BDD**, un second tableau « Contenus suspects » sous « Tables de la base », paginé et trié comme les
  autres : Table, Champ, Enregistrement, Famille, Force, Extrait. Les alertes fortes viennent en premier.
- **Tableau « Tables de la base » :** y ajouter des cases à cocher, toutes cochées au départ, et le texte « … ligne(s) - …
  sélectionnée(s) pour la recherche ».
- **Extrait en texte simple :** le contenu ne doit jamais être interprété comme du HTML, y compris au survol.
- **Bouton « Chercher les contenus suspects » :** sous « Tables de la base », désactivé tant qu’aucune table n’est listée ou
  cochée.
- **Avancement :** nom de la table, enregistrements lus et alertes trouvées.

### Couverture

« Aucun contenu suspect » n’a de sens que si l’on sait ce qui a été lu. Pour chaque table : champs inspectés, champs ignorés
et raison, enregistrements lus sur le total, et état.

| État | Signification |
| --- | --- |
| Complète | Tous les enregistrements ont été lus |
| Partielle | Limite de durée atteinte, ou arrêt demandé |
| Non lue | Droit manquant, erreur, recherche arrêtée avant elle ou table décochée |
| Sans objet | Vue, table sans champ texte ni JSON, ou table PostgreSQL lue par ses partitions |

Le message final doit le dire aussi : « Aucun contenu suspect trouvé dans les 72 tables lues. 3 tables n’ont pas été lues en
entier. »

## Maquettes

Ces dessins montrent la liste des tables telle qu’elle était prévue, avant l’essai et la recherche, avec le menu et
la version prévus par le [chantier divers](2026-12-28%20-%20CHANTIER_DIVERS.md). Les noms, les adresses et les tables sont fictifs.

### Maquette de la page Sites

Depuis l’essai, « Bases de données » a son [propre encart](#champs), sous la configuration du site.

![Page Sites avec deux bases de données enregistrées](../ressources/images/maquettes/scan-bdd-1-sites.svg)

### Maquette de la fenêtre d’une base

Elle s’ouvre avec « Ajouter une base » ou « Modifier ». Ici, le test de connexion a réussi.

![Fenêtre de modification d’une base de données](../ressources/images/maquettes/scan-bdd-2-base.svg)

### Maquette des messages d’échec

![Messages affichés quand la connexion échoue](../ressources/images/maquettes/scan-bdd-3-messages.svg)

### Maquette de la page Scan BDD

![Page Scan BDD prête à lancer un scan](../ressources/images/maquettes/scan-bdd-4-page.svg)

### Maquette des résultats

La même page, une fois le scan terminé. L’encart « Grands principes » reste en haut de la page ; il n’est pas redessiné ici.

![Page Scan BDD avec la liste des tables](../ressources/images/maquettes/scan-bdd-5-tables.svg)

## Règles à respecter

- Aucune écriture dans la base : session en lecture seule et requêtes de lecture uniquement.
- Réservé à GhostRider-Dev : page Scan BDD, encart « Bases de données » et champs de domaine de la page Sites.
- Aucun changement dans les analyseurs du mode autonome ni dans le scan des fichiers.
- Aucun mot de passe, secret ni contenu de la base dans les journaux ou les fichiers suivis par Git.
- Un scan arrêté ou incomplet n’est jamais présenté comme complet.
- Tout nouveau texte est écrit en français et traduit en anglais dans la même modification.
- Les exemples de tests sont fictifs : ne pas utiliser le contenu d’un vrai site.

## Contrôles de la recherche

Les contrôles de la recherche ont réussi le 27 décembre 2026 sur MySQL 8.0, MariaDB 11.2 et PostgreSQL 16, avec
des données fictives, sauf la mesure de la mémoire. L’essai sur PostgreSQL a révélé un défaut, corrigé : les clés numériques
étaient triées comme du texte, et des enregistrements étaient oubliés.

- **Fragments :** chaque exemple suspect est trouvé, y compris codé dans du JSON, et chaque exemple légitime est ignoré ou
  classé avec la force prévue.
- **Serveurs :** mêmes résultats sur MySQL, MariaDB et PostgreSQL avec les mêmes données fictives.
- **Clés :** clé simple, clé sur plusieurs champs, clé en texte, table sans clé et table vide. Aucun enregistrement oublié
  ni lu deux fois.
- **Valeurs :** vides, très longues, JSON incorrect, accents et caractères non valides.
- **Incidents :** coupure de la connexion, table trop lente, droit manquant et arrêt demandé.
- **Confidentialité :** recherche d’un mot de passe et d’un jeton fictifs dans le journal, le fichier Excel et l’interface.
- **Lecture seule :** contenu de la base identique avant et après le scan.
- **Durée et mémoire :** mesure sur une grosse table fictive, avec une interface qui reste utilisable.

## Essais sur de vraies bases

**27 décembre 2026 — base du site de test, type « MySQL / MariaDB ».** Premier scan réel, terminé et enregistré dans le
fichier Excel. « Champs texte » additionnait alors les textes, le JSON et les binaires.

| Table | Enregistrements | Comptage | Champs | Champs texte | Taille |
| --- | --- | --- | --- | --- | --- |
| `j4_content` | 131 | exact | 30 | 13 | 640 Ko |
| `j4_users` | 555 | exact | 17 | 10 | 272 Ko |

Le fichier est à l’emplacement prévu, avec les colonnes prévues. Il ne contient ni utilisateur ni mot de passe.

Les essais suivants figurent dans [Reste à faire](#reste-à-faire).

## Critères de recette

Accès et liste des tables :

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
- Le mode autonome et GhostRider sont inchangés, et GhostRider ouvre toujours la base SQLite commune.

Recherche de contenus suspects :

- Un fragment placé par l’auteur dans la base du site de test est trouvé, avec la bonne table, le bon champ et le bon
  enregistrement.
- Les tables lues, partielles et non lues sont clairement indiquées.
- Les fausses alertes sur le site de test restent assez peu nombreuses pour être relues à la main.
- Aucun secret n’apparaît dans les résultats.
- Le site reste utilisable pendant la recherche.
