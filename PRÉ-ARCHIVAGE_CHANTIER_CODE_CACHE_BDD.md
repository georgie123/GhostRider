# Chantier code caché dans la base

**État au 28 décembre 2026 : développé dans le code et testé, pas encore visible dans une interface fabriquée. Il reste deux
[étapes](#étapes) à faire avec l’auteur.**

## Sommaire

- [Objectif](#objectif)
- [Point de départ](#point-de-départ)
  - [Ce que fait le mode autonome](#ce-que-fait-le-mode-autonome)
  - [Ce que la recherche actuelle repère](#ce-que-la-recherche-actuelle-repère)
  - [Ce que voit un utilisateur sans tous les droits](#ce-que-voit-un-utilisateur-sans-tous-les-droits)
- [Décisions prises](#décisions-prises)
- [Code à lire](#code-à-lire)
  - [MySQL et MariaDB](#mysql-et-mariadb)
  - [PostgreSQL](#postgresql)
- [Signes à rechercher](#signes-à-rechercher)
  - [Fragments déjà connus](#fragments-déjà-connus)
  - [Signes propres au code SQL](#signes-propres-au-code-sql)
  - [Textes codés](#textes-codés)
  - [Blocages proposés par le mode autonome](#blocages-proposés-par-le-mode-autonome)
- [Droits et couverture](#droits-et-couverture)
- [Résultats](#résultats)
  - [Page Scan BDD](#page-scan-bdd)
  - [Fichier Excel](#fichier-excel)
- [Données personnelles et secrets](#données-personnelles-et-secrets)
- [Règles à respecter](#règles-à-respecter)
- [Étapes](#étapes)
- [Contrôles](#contrôles)
- [Critères de recette](#critères-de-recette)

## Objectif

Une base ne contient pas seulement des données. Elle peut aussi contenir du code, exécuté par le serveur sans passer par les
fichiers du site : déclencheurs, événements programmés, procédures, fonctions et vues.

Un pirate peut s’en servir pour réinfecter un site déjà nettoyé, ou pour recréer un compte administrateur. Scan BDD ne lit pas
ce code aujourd’hui. Ce chantier ajoute :

1. la liste de tout le code présent dans la base ;
2. la recherche de signes suspects dans ce code ;
3. l’indication de ce qui n’a pas pu être lu.

Le scan signale. Il ne corrige rien, ne supprime rien et ne propose aucune requête de suppression.

Le code n’est pas lié à un outil : la même recherche vaut pour toutes les bases. Les contrôles qui dépendent de
l’outil sont prévus dans un [chantier séparé](CHANTIER_SCAN_BDD_PAR_OUTIL.md).

## Point de départ

### Ce que fait le mode autonome

Les trois analyseurs de `scans/BDD/` cherchent leurs motifs dans les déclencheurs, événements, procédures, fonctions et vues.
Le résultat est écrit dans un fichier `SQL_0_AuditObjetsSql….sql`, à inspecter à la main.

À améliorer :

- seul le code contenant un motif connu est cité : les autres déclencheurs restent invisibles ;
- un manque de droits n’est pas signalé, et le rapport conclut à tort qu’aucun objet ne correspond ;
- PostgreSQL n’est pas pris en charge ;
- chaque motif demande une requête par type d’objet.

### Ce que la recherche actuelle repère

Essai du 28 décembre 2026 : la recherche de contenus suspects a été appliquée à des corps de déclencheurs fictifs.

| Action du déclencheur | Repéré |
| --- | --- |
| Ajouter `<script src="https://pirate.test/a.js">` à un article | Oui, « Script externe », force forte |
| Écrire un fichier PHP avec `INTO OUTFILE` | Oui, « Code PHP », force forte |
| Donner les droits d’administrateur à un compte | **Non** |
| Ajouter le même script, écrit en hexadécimal (`0x3c73…`) | **Non** |
| Ajouter le même script, écrit avec `CHAR(60,115,…)` | **Non** |
| Mettre à jour une date, sans danger | Non, ce qui est normal |

**Conséquence :** réutiliser la recherche actuelle ne suffit pas. Il faut des
[signes propres au code SQL](#signes-propres-au-code-sql), et surtout montrer tout le code trouvé, même sans signe suspect.

### Ce que voit un utilisateur sans tous les droits

Essai du 28 décembre 2026 sur MySQL 8.0, MariaDB 11.2 et PostgreSQL 16. La base contenait un déclencheur, un événement, une
procédure, une fonction et une vue, créés par un autre compte.

| Code | MySQL et MariaDB, droit de lecture seul | MySQL et MariaDB, tous les droits sur la base |
| --- | --- | --- |
| Déclencheur | **Invisible** | Lu |
| Événement | **Invisible** | Lu |
| Procédure, fonction | **Invisibles** | Nom visible, **code non lisible** |
| Vue | Nom visible, **code vide** | Lue |

Le serveur ne renvoie aucune erreur : il répond simplement « aucun déclencheur ». Sans contrôle des droits, GhostRider
annoncerait donc à tort une base saine.

Sur PostgreSQL, un simple lecteur voit tout le code, même celui d’un schéma auquel il n’a pas accès.

## Décisions prises

Le 28 décembre 2026 :

1. **Lecture :** le code est lu avec « Chercher les contenus suspects », avant les tables. Aucun nouveau bouton.
2. **Portée :** tout le code de la base est lu, quelles que soient les tables cochées. Un déclencheur peut agir sur une autre table.
3. **Affichage :** tout le code trouvé est affiché, même sans signe suspect, sauf les vues (décision 8). Le code signalé vient en
   premier.
4. **Emplacement :** un tableau « Code de la base », entre « Tables de la base » et « Contenus suspects ».
5. **Enregistrement :** deux nouvelles feuilles dans `Scan BDD - Contenus suspects.xlsx`.
6. **Code entier :** il n’est pas enregistré. Le fichier donne un extrait et la commande qui permet de consulter le code dans l’outil
   d’administration.
7. **Compte qui a créé le code :** seulement « Compte utilisé » ou « Autre compte », sans son nom. « Autre compte » n’est pas une
   alerte.
8. **Vues :** toutes sont analysées, mais seules les suspectes sont affichées. Les autres sont comptées.

## Code à lire

Les requêtes ci-dessous ont été essayées le 28 décembre 2026, sur des serveurs temporaires et des données fictives. Elles lisent
seulement la description de la base. Le code est ensuite analysé dans GhostRider, avec les mêmes règles sur tous les serveurs.

### MySQL et MariaDB

```sql
SELECT
TRIGGER_NAME,
ACTION_TIMING,
EVENT_MANIPULATION,
EVENT_OBJECT_TABLE,
ACTION_STATEMENT,
DEFINER,
CREATED
FROM INFORMATION_SCHEMA.TRIGGERS
WHERE TRIGGER_SCHEMA = :nom_base
ORDER BY TRIGGER_NAME ;
```

```sql
SELECT
EVENT_NAME,
STATUS,
EVENT_DEFINITION,
DEFINER,
CREATED,
LAST_ALTERED
FROM INFORMATION_SCHEMA.EVENTS
WHERE EVENT_SCHEMA = :nom_base
ORDER BY EVENT_NAME ;
```

```sql
SELECT
ROUTINE_NAME,
ROUTINE_TYPE,
ROUTINE_DEFINITION,
DEFINER,
CREATED,
LAST_ALTERED
FROM INFORMATION_SCHEMA.ROUTINES
WHERE ROUTINE_SCHEMA = :nom_base
ORDER BY ROUTINE_NAME ;
```

```sql
SELECT
TABLE_NAME,
VIEW_DEFINITION,
DEFINER
FROM INFORMATION_SCHEMA.VIEWS
WHERE TABLE_SCHEMA = :nom_base
ORDER BY TABLE_NAME ;
```

- **Date de création :** c’est un indice utile, à rapprocher de la date du piratage. Un transfert de la base vers un autre
  serveur peut toutefois la changer.
- **Événements programmés :** lire aussi `@@event_scheduler`. S’il est arrêté, un événement ne s’exécute pas, mais il reste
  signalé : le serveur peut être réglé autrement plus tard. MariaDB l’arrête par défaut, MySQL 8.0 le démarre.

### PostgreSQL

Un déclencheur PostgreSQL ne contient pas de code : il appelle une fonction. Il faut donc lire les deux et les associer.

| Code | Source | Remarque |
| --- | --- | --- |
| Fonctions et procédures | `pg_proc`, avec `pg_get_functiondef` | Le champ `prosrc` est vide pour une fonction écrite avec `BEGIN ATOMIC` |
| Déclencheurs | `pg_trigger`, avec `pg_get_triggerdef` | Écarter les déclencheurs internes, créés par les clés étrangères |
| Déclencheurs sur événement | `pg_event_trigger` | Réservés à un administrateur du serveur |
| Règles | `pg_rewrite`, avec `pg_get_ruledef` | Écarter `_RETURN`, qui représente une vue |
| Vues et vues matérialisées | `pg_class`, avec `pg_get_viewdef` | |

- **Schémas :** les mêmes que pour la liste des tables, sans ceux du système.
- **Extensions :** écarter les fonctions installées par une extension, sinon elles rempliraient le tableau. Donner leur nombre.
- **Agrégats :** `pg_get_functiondef` échoue pour eux. Les écarter de cette requête ; la fonction qu’ils appellent est lue.
- **Date de création :** PostgreSQL ne l’enregistre pas. Laisser la case vide.
- **Langage :** l’indiquer. Une fonction en `plpythonu`, `plperlu` ou `c` peut agir sur le serveur, hors de la base.
- **Tâches programmées :** elles dépendent d’une extension, comme `pg_cron`, et ne sont pas lues dans ce chantier.

## Signes à rechercher

### Fragments déjà connus

Appliquer la recherche actuelle, avec le domaine du site et les domaines de confiance : code PHP, scripts, cadres cachés,
redirections, spam et signatures. Les catégories et les forces ne changent pas.

### Signes propres au code SQL

| Signe | Exemples | Force |
| --- | --- | --- |
| Écriture dans les comptes ou les droits | `INSERT INTO …_user_usergroup_map`, `UPDATE …_users SET password` | Forte |
| Fichier du serveur | `INTO OUTFILE`, `INTO DUMPFILE`, `LOAD_FILE(`, `lo_export(`, `COPY … TO` un fichier | Forte |
| Commande du système | `sys_exec(`, `sys_eval(`, `COPY … PROGRAM` | Forte |
| Accès à un autre serveur | `dblink(`, `http_get(` | Moyenne |
| Langage sans restriction, sur PostgreSQL | `plpythonu`, `plpython3u`, `plperlu`, `c` | Moyenne |
| Requête construite pendant l’exécution | `PREPARE … FROM`, `EXECUTE format(` | Faible |
| Texte codé qui ne se décode pas | Longue suite hexadécimale ou `CHAR(…)` | Faible |

- **Tables de comptes et de droits :** les reconnaître à la fin de leur nom, sans tenir compte du préfixe ni de l’outil. Liste
  de départ : `users`, `user_usergroup_map`, `usergroups`, `usermeta`, `permissions`, `user_groups`, `user_in_groups`, `group_user`
  et `authtoken`.
- **Lecture ou écriture :** seule une écriture est signalée. Lire la table des comptes, par exemple dans une vue, est courant.
- **Ligne en cours :** un déclencheur placé sur une table de comptes est signalé s’il change la ligne en cours, par exemple avec
  `SET NEW.block = 0`. Une date de suivi, comme `modified`, est admise.
- **Écriture hors d’un déclencheur :** la même règle vaut pour les événements, les procédures et les fonctions.
- **Code légitime :** une boutique ou un forum peut mettre à jour ses comptes par un déclencheur. Le vocabulaire reste donc
  « code suspect », jamais « code infecté ».
- **Commentaires SQL :** les remplacer par un espace avant la recherche. `INSERT/**/INTO` doit être reconnu. Le contenu des
  commentaires exécutés par MySQL, comme `/*!50003 … */`, est au contraire conservé.
- **Une seule source :** ranger ces signes dans `modules/motifs_recherche.py`, dans une nouvelle liste. Ne pas changer les
  listes existantes, utilisées par les autres scans.

### Textes codés

Un texte écrit en hexadécimal ou avec `CHAR(…)` est décodé, puis soumis à la même recherche :

- `0x3c73…`, `x'3c73…'` et `UNHEX('3c73…')` pour MySQL et MariaDB ;
- `CHAR(60,115,…)` pour MySQL et MariaDB, et une suite de `chr(60) || chr(115)` pour PostgreSQL ;
- `decode('…', 'hex')` pour PostgreSQL.

Un seul décodage, sans calcul ni exécution. Le Base64 reste non décodé, comme dans la recherche actuelle : `FROM_BASE64(` et
`decode('…', 'base64')` sont signalés comme un texte codé, avec une force faible.

### Blocages proposés par le mode autonome

Les analyseurs autonomes proposent des déclencheurs nommés `bloquer_…`, qui empêchent volontairement de modifier une table. Ils
sont affichés avec la mention « Blocage volontaire », sans être signalés.

Reconnaître le nom **et** le code : le déclencheur doit seulement contenir `SIGNAL SQLSTATE '45000'` et son message. Un pirate
pourrait sinon nommer son déclencheur `bloquer_…` pour ne pas être vu.

## Droits et couverture

« Aucun déclencheur » n’a de sens que si l’on avait le droit de les voir. Pour chaque type de code, GhostRider indique :

| État | Signification |
| --- | --- |
| Lu | Le droit est présent, et tout le code trouvé a été lu |
| Partiel | Des noms sont visibles, mais une partie du code ne l’est pas |
| Non vérifié | Le droit manque ou n’est pas confirmé : du code peut exister sans être visible |

- **Droits à contrôler sur MySQL et MariaDB :** `TRIGGER` pour les déclencheurs, `EVENT` pour les événements et `SHOW VIEW` pour
  les vues. Les lire dans `INFORMATION_SCHEMA.SCHEMA_PRIVILEGES` et `USER_PRIVILEGES`.
- **Droits donnés table par table :** le droit `TRIGGER` peut porter sur une seule table. L’état est alors « Non vérifié » pour
  l’ensemble, même si des déclencheurs sont trouvés.
- **Procédures et fonctions :** l’essai montre que même un compte ayant tous les droits sur sa base ne lit pas le code créé par
  un autre compte. Leur absence n’est confirmée que si le compte a un droit sur les procédures de la base (`EXECUTE`,
  `CREATE ROUTINE` ou `ALTER ROUTINE`).
- **Droits donnés par un rôle :** l’essai montre qu’ils n’apparaissent pas dans ces deux tables, sur MySQL comme sur MariaDB,
  alors que le code est bien visible. Le code trouvé est affiché, mais l’état reste « Non vérifié ». Seul le droit
  `EVENT` peut être confirmé autrement : le serveur refuse `SHOW EVENTS` sans lui.
- **Ne pas utiliser `SHOW GRANTS` :** sur MariaDB, sa réponse contient le mot de passe haché du compte.
- **Message final :** il doit citer ce qui n’a pas été vérifié. Exemple : « Aucun code suspect trouvé. Les déclencheurs et les
  événements n’ont pas pu être vérifiés : votre utilisateur n’a pas le droit de les voir. »
- **Conseil affiché :** indiquer le droit manquant, à demander à l’hébergeur. GhostRider n’exécute aucune commande `GRANT`.
- **Requête refusée :** l’état devient « Non vérifié », et la recherche continue avec les tables.

## Résultats

### Page Scan BDD

Seulement dans GhostRider-Dev :

- **Encart « Grands principes » :** ajouter que la recherche lit aussi le code enregistré dans la base.
- **Tableau « Code de la base » :** Type, Nom, Table, Signes trouvés, Force, Créé le, Extrait. Paginé et trié comme les autres,
  avec l’extrait sur trois lignes, comme dans « Contenus suspects ».
- **Ordre :** forces forte, moyenne et faible, puis code sans signe suspect.
- **Ligne d’état au-dessus du tableau :** nombre d’objets trouvés, nombre signalé et types non vérifiés, puis les vues non affichées.
  Exemple : « 12 vue(s) sans signe suspect ».
- **Base sans code :** « Aucun code dans cette base. », seulement si tous les types ont pu être vérifiés et s’il n’y a aucune vue.
- **Bouton :** « Chercher les contenus suspects » garde son nom et reste désactivé sans table cochée.
- **Arrêt demandé :** le code est lu en premier, donc déjà enregistré si la recherche des tables est interrompue. Exception : avant la
  lecture de la première table, le résultat précédent, s’il existe, est conservé.
- **Extrait en texte simple :** jamais interprété comme du HTML, y compris au survol.

### Fichier Excel

Dans `Scan BDD - Contenus suspects.xlsx`, ajouter deux feuilles :

- **« Code de la base » :** Schéma, Type, Nom, Table, Déclenchement, Signes trouvés, Force, Fragments trouvés, Extrait, Longueur,
  Langage, Compte, Actif, Créé le, Modifié le, Commande de consultation.
- **« Couverture du code » :** Type, État, Nombre trouvé, Nombre lisible, Droit manquant.

Précisions :

- **Commande de consultation :** par exemple ``SHOW CREATE TRIGGER `nom` ;``. Sur PostgreSQL, elle utilise les fonctions
  `pg_get_…` citées plus haut. Elle affiche le code sans l’exécuter. GhostRider ne la lance pas.
- **Sécurité :** les noms et les extraits commençant par `=` restent du texte.
- **Fichier produit avant ce chantier :** il reste lisible. Le tableau « Code de la base » invite à relancer la recherche.
- **Feuilles existantes :** leur nom, leurs colonnes et leur contenu ne changent pas.

## Données personnelles et secrets

- **Extrait :** environ 150 caractères autour du premier signe trouvé, ou le début du code s’il n’y en a pas.
- **Secrets masqués :** un mot de passe ou un jeton écrit dans le code est remplacé par « [MASQUÉ] », avec les règles actuelles.
  Une fonction qui utilise `dblink` contient souvent un mot de passe : prévoir ce cas dans les tests.
- **Compte :** son nom et son serveur ne sont ni affichés ni enregistrés. Sur PostgreSQL, qui n’enregistre pas le créateur, comparer
  le propriétaire.
- **Journal :** des nombres et des types seulement, jamais de code.

## Règles à respecter

- Aucune écriture dans la base. Aucun code trouvé n’est exécuté, même pour l’analyser.
- Une requête à la fois, limitée à 45 secondes comme les autres.
- Aucun changement dans les analyseurs du mode autonome, le scan des fichiers ou GhostRider.
- Tout nouveau texte est écrit en français et traduit en anglais dans la même modification.
- Les exemples de tests sont fictifs, avec le domaine `pirate.test`.

## Étapes

- [x] Répondre aux huit questions de départ : voir [Décisions prises](#décisions-prises).
- [x] Lire le code sur MySQL, MariaDB et PostgreSQL, avec les droits et la couverture : nouveau module
  `interface/code_bdd.py`, appelé par `interface/recherche_bdd.py`.
- [x] Ajouter les signes propres au code SQL et le décodage des textes : `modules/motifs_recherche.py` et
  `interface/code_bdd.py`.
- [x] Ajouter les deux feuilles au fichier Excel et continuer à lire les anciens fichiers.
- [x] Ajouter le tableau à la page Scan BDD : `interface/fenetre.py`.
- [x] Traduire les textes : `interface/ressources/langues/en.json`.
- [x] Écrire les tests internes et essayer sur des serveurs temporaires.
- [x] Mettre à jour `ressources/DOCUMENTATION_TECHNIQUE.md`, y compris l’annexe des modifications en attente, et les consignes
  locales.
- [x] Prévoir deux déclencheurs fictifs dans la préparation de la base de test, les contrôler dans le test de l’interface et mettre à
  jour `ressources/tests/README.md`.
- [ ] Refaire la base de test, par l’auteur. Son compte doit avoir le droit de créer un déclencheur.
- [ ] Essayer la recherche dans l’interface, sur la base de test.

## Contrôles

Sur MySQL, MariaDB et PostgreSQL :

- **Signes :** chaque exemple suspect est trouvé, y compris codé ou coupé par un commentaire. Chaque exemple légitime est affiché
  sans être signalé.
- **Types :** déclencheur, événement, procédure, fonction et vue. Sur PostgreSQL, aussi règle, déclencheur sur événement, agrégat,
  extension et fonction écrite avec `BEGIN ATOMIC`.
- **Droits :** compte en lecture seule, compte ayant tous les droits sur la base, droit sur une seule table et droit donné par un
  rôle. Aucun de ces cas ne doit conclure à tort qu’il n’y a pas de code.
- **Blocages volontaires :** un vrai blocage n’est pas signalé. Un déclencheur `bloquer_…` contenant autre chose l’est.
- **Noms particuliers :** accents, espaces, guillemets et signe `%`.
- **Incidents :** requête refusée ou trop longue, coupure de la connexion, arrêt demandé.
- **Confidentialité :** mot de passe fictif absent du fichier Excel, de l’interface et du journal.
- **Lecture seule :** base identique avant et après la recherche.
- **Affichage :** français et anglais, plein écran et petite fenêtre, ancien fichier Excel, édition stable inchangée.

## Critères de recette

- Un déclencheur qui donne les droits d’administrateur est signalé avec une force forte.
- Un script caché en hexadécimal dans un déclencheur est trouvé.
- Tout déclencheur, événement, procédure ou fonction visible figure dans le tableau, même sans signe suspect.
- Une vue suspecte figure dans le tableau. Les autres vues sont comptées.
- Un droit manquant est annoncé clairement, avec le nom du droit à demander.
- La recherche dans les tables donne les mêmes résultats qu’avant.
- Aucun code n’est exécuté, et la base n’est pas modifiée.
- GhostRider et le mode autonome sont inchangés.
