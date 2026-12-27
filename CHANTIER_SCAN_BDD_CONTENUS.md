# Chantier scan BDD : recherche de fragments suspects

**État au 27 décembre 2026 : la recherche est développée et testée sur des données fictives. Il reste à fabriquer
GhostRider-Dev, puis à l’[essayer sur la base du site de test](#étapes-proposées).**

Suite du [chantier scan BDD](CHANTIER_SCAN_BDD.md), qui s’arrête à la liste des tables, des types de champs et des index.

## Sommaire

- [Objectif](#objectif)
- [Point de départ](#point-de-départ)
  - [Ce que le scan BDD sait déjà](#ce-que-le-scan-bdd-sait-déjà)
  - [Ce que font les analyseurs du mode autonome](#ce-que-font-les-analyseurs-du-mode-autonome)
  - [Ce que les motifs actuels détectent](#ce-que-les-motifs-actuels-détectent)
- [Décisions prises](#décisions-prises)
- [Réglages retenus pendant le développement](#réglages-retenus-pendant-le-développement)
- [Champs à inspecter](#champs-à-inspecter)
- [Où faire la recherche](#où-faire-la-recherche)
- [Lecture des tables](#lecture-des-tables)
- [Fragments à rechercher](#fragments-à-rechercher)
  - [Familles de fragments](#familles-de-fragments)
  - [Contenus codés](#contenus-codés)
  - [Limiter les fausses alertes](#limiter-les-fausses-alertes)
  - [Domaines d’un site](#domaines-dun-site)
- [Données personnelles et secrets](#données-personnelles-et-secrets)
- [Résultats](#résultats)
  - [Fichier Excel](#fichier-excel)
  - [Affichage dans l’interface](#affichage-dans-linterface)
  - [Couverture](#couverture)
- [Règles à respecter](#règles-à-respecter)
- [Étapes proposées](#étapes-proposées)
- [Contrôles](#contrôles)
- [Critères de recette](#critères-de-recette)

## Objectif

Lire le contenu des champs texte et JSON de la base, y chercher des fragments suspects, et indiquer précisément où ils se
trouvent : table, champ et enregistrement.

Le scan signale. Il ne corrige rien et ne modifie jamais la base. La production de requêtes de nettoyage serait un autre
chantier.

## Point de départ

### Ce que le scan BDD sait déjà

Il lit la description de la base et classe chaque champ dans une famille, dont **Texte** et **JSON**. Ce sont ces deux
familles qu’il faut maintenant inspecter.

Il manque une information : les requêtes actuelles comptent les champs par type, sans donner leur nom. Il faudra aussi lire,
pour chaque table, le nom des champs à inspecter et ceux de la clé primaire, qui permet de retrouver un enregistrement.

### Ce que font les analyseurs du mode autonome

L’analyseur Joomla lance une requête par motif et par champ, avec `REGEXP`, sur presque toutes les tables. Les deux autres
suivent le même principe.

- **Coût :** avec 13 motifs et 500 champs, cela fait 6 500 requêtes, et chacune parcourt toute la table.
- **Compatibilité :** chaque serveur a sa propre syntaxe d’expressions régulières. Des motifs ont été retirés ou simplifiés
  pour cette raison.
- **Périmètre :** ils ne connaissent pas PostgreSQL.

À reprendre comme idées : le test de l’hôte des scripts externes, le masquage des secrets et le bilan de couverture.

### Ce que les motifs actuels détectent

Le projet a deux listes : 13 motifs pour les bases, surtout des mots de spam, et 41 motifs forts pour le code PHP, utilisés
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

**Conséquence :** réutiliser les listes existantes ne suffit pas. Une base piratée contient surtout du HTML et du JavaScript
injectés dans des articles, des modules ou des réglages. Il faut une liste propre aux bases de données.

## Décisions prises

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

## Réglages retenus pendant le développement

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

## Champs à inspecter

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

## Où faire la recherche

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

## Lecture des tables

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
- **Arrêt :** la recherche peut être longue. Il faut un bouton pour l’arrêter en gardant les alertes déjà trouvées,
  présentées comme un résultat partiel. Le scan BDD actuel n’en a pas.

## Fragments à rechercher

### Familles de fragments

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

### Contenus codés

Un fragment peut être présent sans être visible tel quel :

- **JSON :** les barres obliques et les chevrons peuvent être codés, comme `<\/script>` ou `\u003cscript`. Décoder la valeur, puis
  inspecter chaque texte qu’elle contient. Le faire aussi pour les champs texte contenant du JSON, comme les réglages de
  Joomla.
- **JSON incorrect :** l’inspecter comme du texte simple, sans l’ignorer.
- **Codes HTML :** `&lt;script&gt;` s’affiche comme du texte et n’est en général pas exécuté. Il est signalé avec
  une force faible.
- **Base64 :** décoder les longues suites une seule fois, puis y chercher les fragments forts. À garder pour une seconde
  version, après mesure du coût et des fausses alertes.

### Limiter les fausses alertes

- **Scripts légitimes :** statistiques, vidéos, cartes et formulaires sont courants dans un article. Le domaine du site et
  une liste de domaines de confiance évitent de les signaler : voir [Domaines d’un site](#domaines-dun-site).
- **Articles techniques :** un site qui parle de programmation contient du code légitime. Le signaler, sans le présenter
  comme une infection certaine.
- **Mots de spam :** cette famille donnera le plus de fausses alertes. Un mot isolé ne prouve rien :
  il faut deux mots différents dans la même valeur, et ces alertes sont classées en dernier.
- **Vocabulaire de l’interface :** parler de « contenu suspect », jamais de « contenu infecté ».

### Domaines d’un site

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

## Données personnelles et secrets

Cette étape lit le vrai contenu de la base : noms, adresses, messages, mots de passe hachés, jetons de connexion. C’est le
principal changement par rapport à la liste des tables.

- **Aucun champ enregistré en entier :** seulement un extrait d’environ 150 caractères autour du fragment.
- **Secrets masqués :** les champs dont le nom évoque un mot de passe, un jeton ou une clé sont inspectés, mais leur extrait
  est remplacé par « [MASQUÉ] ». `modules/audit_bdd.py` le fait déjà pour le mode autonome : vérifier s’il peut être réutilisé
  tel quel.
- **Clé primaire :** elle peut être une adresse électronique. Prévoir de la masquer dans ce cas.
- **Partage du fichier Excel :** un extrait peut contenir un nom ou une adresse électronique. Prévenir l’utilisateur avant
  qu’il ne partage ce fichier.
- **Journal du scan :** il donne des nombres et des noms de tables, jamais de contenu.
- **Rien ne sort du poste :** les valeurs lues ne sont ni envoyées ailleurs, ni conservées après le scan.
- **Encart « Grands principes » :** il annonce la lecture du contenu, l’enregistrement des extraits et la précaution à prendre
  avant de partager le fichier.

## Résultats

### Fichier Excel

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

### Affichage dans l’interface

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

## Règles à respecter

- Aucune écriture dans la base : session en lecture seule et requêtes `SELECT` uniquement.
- Réservé à GhostRider-Dev, dans la page Scan BDD existante. Les deux champs de domaine sont dans la page Sites.
- Aucun changement dans les analyseurs du mode autonome ni dans le scan des fichiers.
- Aucun mot de passe, secret ni contenu de la base dans le journal.
- Tout nouveau texte est écrit en français et traduit en anglais dans la même modification.
- Un scan arrêté ou incomplet n’est jamais présenté comme complet.
- Les exemples de tests sont fictifs : ne pas utiliser le contenu d’un vrai site.

## Étapes proposées

- [x] Répondre aux dix questions de départ : voir [Décisions prises](#décisions-prises).
- [ ] Mesurer la lecture et le transfert sur la base du site de test.
- [x] Choisir la première liste de fragments, avec des exemples suspects et des exemples légitimes pour chacun.
- [x] Ajouter les deux champs de domaine à la page Sites.
- [x] Écrire la lecture par lots : noms des champs, clés, limites, reprise et arrêt.
- [x] Écrire la recherche : décodage du JSON, fragments, catégories, extraits et masquage.
- [x] Produire le fichier Excel et sa couverture.
- [x] Ajouter la recherche à la page Scan BDD, avec l’avancement et le bouton d’arrêt.
- [x] Traduire les textes et mettre à jour la documentation et les consignes locales.
- [x] Essayer sur des serveurs MySQL, MariaDB et PostgreSQL temporaires, avec des données fictives.
- [ ] Fabriquer GhostRider-Dev, puis l’essayer avec l’auteur sur la base du site de test.

## Contrôles

Ces contrôles ont réussi le 27 décembre 2026 sur MySQL 8.0, MariaDB 11.2 et PostgreSQL 16, avec des données fictives, sauf la
mesure de la mémoire. L’essai sur PostgreSQL a révélé un défaut, corrigé : les clés numériques étaient triées comme du texte, et
des enregistrements étaient oubliés.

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

## Critères de recette

- Un fragment placé par l’auteur dans la base du site de test est trouvé, avec la bonne table, le bon champ et le bon
  enregistrement.
- Les tables lues, partielles et non lues sont clairement indiquées.
- Les fausses alertes sur le site de test restent assez peu nombreuses pour être relues à la main.
- Aucun secret n’apparaît dans les résultats.
- La base n’est pas modifiée, et le site reste utilisable pendant la recherche.
- GhostRider et le mode autonome sont inchangés.
