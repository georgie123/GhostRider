# GhostRider — documentation technique

Cette documentation présente l’organisation technique du projet et les principaux traitements des quatre moteurs. Elle est enrichie au fil des évolutions. Les procédures utilisateur se trouvent dans le [guide de l'interface](../README.md) et le [guide autonome](MODE_AUTONOME.md).

Les idées et développements futurs validés par l’utilisateur sont suivis dans la section [Road map](../README.md#road-map). Les entrées y sont retirées dès leur réalisation. Pour éviter les doublons, renvoyer à cette section depuis la documentation technique.

## Sommaire

- [ScanPur](#scanpur)
  - [Organisation du projet](#organisation-du-projet)
  - [Configuration et moteur communs aux deux modes](#configuration-et-moteur-communs-aux-deux-modes)
  - [Chaîne de traitement ScanPur](#chaîne-de-traitement-scanpur)
  - [Détection et décisions ScanPur](#détection-et-décisions-scanpur)
  - [Sources de l'interface et fabrication](#sources-de-linterface-et-fabrication)
  - [Langues de l’interface](#langues-de-linterface)
  - [Diagnostics et blanchiment](#diagnostics-et-blanchiment)
  - [Scan BDD de l’interface](#scan-bdd-de-linterface)
  - [Validation](#validation)
- [Joomla](#joomla)
  - [Comparaison des fichiers Joomla](#comparaison-des-fichiers-joomla)
  - [Socle technique BDD partagé](#socle-technique-bdd-partagé)
  - [Règles BDD configurables](#règles-bdd-configurables)
  - [Particularités Joomla](#particularités-joomla)
  - [Limites et validation SQL](#limites-et-validation-sql)
- [LimeSurvey](#limesurvey)
- [OwnCloud](#owncloud)
- [Base de connaissance](#base-de-connaissance)
  - [Outils web](#outils-web)
  - [Hébergeurs](#hébergeurs)
  - [Alimentation](#alimentation)
- [Annexes](#annexes)
  - [Organisation des sorties des scans](#organisation-des-sorties-des-scans)
  - [Qualification des alertes et copies](#qualification-des-alertes-et-copies)
  - [Chaîne comparative des scans CMS](#chaîne-comparative-des-scans-cms)
  - [Caches et blanchiment du moteur](#caches-et-blanchiment-du-moteur)
    - [Cache des empreintes du site analysé](#cache-des-empreintes-du-site-analysé)
    - [Index de la référence saine](#index-de-la-référence-saine)
    - [Blanchiment par contenu](#blanchiment-par-contenu)
  - [Sorties et scripts générés](#sorties-et-scripts-générés)
    - [Contrats des sorties](#contrats-des-sorties)
    - [Analyses complémentaires des CMS](#analyses-complémentaires-des-cms)
    - [Scripts SSH et décisions de nettoyage](#scripts-ssh-et-décisions-de-nettoyage)
  - [Erreurs, interruptions et limites](#erreurs-interruptions-et-limites)
  - [Modifications en attente de fabrication](#modifications-en-attente-de-fabrication)
  - [Historique des recettes livrées](#historique-des-recettes-livrées)

## ScanPur

**Scan fichiers** est le nom affiché dans l'interface et dans les fichiers produits. **ScanPur** est son nom technique : programme `scans/ScanPur.py`, modules `sp_…` et noms dans le code. Il est conservé volontairement, pour ne pas changer la commande de lancement. Le nom affiché vient de la constante `NOM_SCAN` de `modules/sp_scan.py`. Les entrées datées de ce document gardent les noms en usage à leur date.

### Organisation du projet

| Élément | Rôle |
|---|---|
| `scans/` | Points d'entrée des quatre scans de fichiers |
| `scans/BDD/` | Analyseurs MySQL/MariaDB Joomla, LimeSurvey et OwnCloud |
| `modules/` | Traitements partagés et modules ScanPur préfixés par `sp_` |
| `configs/` | Modèles anonymisés `*_Config_Modele.py` suivis par Git ; configurations actives `*_Config.py` locales et ignorées |
| `interface/` | Interface ScanPur, ressources, dépendances et fabrication du `.exe` unique |

### Configuration et moteur communs aux deux modes

`scans/ScanPur.py` charge le site avec `modules/sp_params.py` et lance `modules/sp_scan.py`. Le lancement sans argument conserve `ID_SITE` ; `--id-site` permet la sélection par l'interface. La lecture SQLite est identique dans les deux modes, en lecture seule, sans repli sur `configs/`.

La table `sites` fournit `id`, `site`, `repertoire_site_pirate` et `configuration_id`. L'interface y conserve aussi `type`, `version`, `hebergeur`, `formule` et `acces_ssh` (INTEGER nullable, 1 pour Oui et 0 pour Non). Les listes et le stockage des choix sont décrits dans [Base de connaissance](#base-de-connaissance). `Stockage.initialiser()` ajoute les colonnes manquantes après vérification du schéma et des associations existantes, dans une transaction, sans remplacer la base. Les nouveaux champs facultatifs restent NULL pour les sites existants jusqu'à leur modification. Ces renseignements ne changent pas les analyses et ne bloquent pas la génération SSH. La table `configuration` fournit `id`, `zone_fantome` et `repertoire_blanchis`. L'interface autorise un seul ensemble commun de paramètres de zone fantôme, conserve les autres champs existants des sites et refuse une base incompatible ou contenant plusieurs configurations. Elle crée ces deux tables si le fichier est absent. Aucune table d'historique n'est ajoutée.

L'interface lance le même module `scans.ScanPur` dans un processus séparé. Son mode enfant redirige les sorties vers un journal UTF-8, lu progressivement par la fenêtre. Un verrou empêche plusieurs instances de l'interface sur le même emplacement de données.

Les appels de génération des deux fichiers de nettoyage en fin de `modules/sp_scan.py` et les rappels d'exécution correspondants sont retirés dans les deux modes. La page Nettoyages conserve sa génération sur sélection explicite, sans modification de son gabarit. Les alertes sur les fichiers protégés et le `.htaccess` racine restent actives dans les deux modes.

Le lanceur transmet aussi l'origine d'exécution au moteur : `autonome` par défaut, `interface` via l'option `--origine` ajoutée par le processus enfant de l'interface. Le rapport `Scan fichiers - Rapport Analyse.txt` contient la ligne `Origine de l'exécution : mode autonome` ou `Origine de l'exécution : interface`. Cette indication est une métadonnée de lancement ; elle ne change ni la lecture SQLite ni les règles d'analyse. Elle est intégrée dans l'exécutable fabriqué le 27 octobre 2026.

Le moteur ScanPur n'a plus de sélection de profil `SYSTEME_CIBLE`. Son seuil de ligne longue est fixé à 800 caractères, comme auparavant pour le profil générique. La console et le rapport utilisent le nom du site chargé depuis SQLite. Ces changements sont intégrés dans l'exécutable du 27 octobre 2026. Les éventuelles évolutions ultérieures non fabriquées sont suivies dans l'[annexe des modifications en attente](#modifications-en-attente-de-fabrication).

### Chaîne de traitement ScanPur

Le traitement est porté par `modules/sp_scan.py`, fonction `analyser()`. Il ne compare pas le site à une distribution saine et ne déduit donc pas de statuts ajouté, modifié ou manquant par rapport à une référence.

1. `configurer()` résout les chemins à partir de la configuration SQLite, construit les destinations et fixe le nom du site et l'origine d'exécution. `validerRepertoires()` vérifie l'existence des entrées, leur appartenance à la zone fantôme et leur absence de chevauchement avec le dossier commun d'analyse. La destination est contrôlée avant nettoyage.
2. `nettoyerSortiesPrecedentes()` archive les anciens noms connus « Scan Pur » du dossier courant, supprime les sorties courantes connues et réinitialise l'état mémoire des copies et des statistiques. Le cache d'empreintes reste sur disque.
3. Le moteur charge le cache du site et calcule les SHA256 des fichiers du blanchiment commun. Les règles de ces deux mécanismes sont décrites dans l'[annexe dédiée](#caches-et-blanchiment-du-moteur).
4. Un parcours `os.walk` analyse le site. `REPERTOIRES_EXCLUS` est vide par défaut ; les exclusions éventuelles portent sur les noms de sous-dossiers. Le moteur construit les alertes de contenu et de nom, puis retire les fichiers dont l'empreinte correspond au blanchiment.
5. Chaque nouveau suspect alimente les données du rapport et un point de contrôle avec copie progressive. Un point de contrôle est aussi demandé tous les 2 000 fichiers rencontrés. Ces publications intermédiaires ne contiennent pas encore tous les résultats finaux.
6. Une seconde passe recherche les contenus identiques aux suspects à signal fort. Elle complète les alertes et copies ; le cache final est publié avec les seules entrées du nouveau dictionnaire.
7. Le moteur produit le classeur de gestion à partir des copies disponibles, les rapports finaux, les exports IOC, sans générer de script de nettoyage. Certains fichiers de sortie sont absents lorsqu'aucun résultat ne justifie leur création ; voir les [contrats des sorties](#contrats-des-sorties).

### Détection et décisions ScanPur

Les motifs de contenu viennent de `modules/motifs_recherche.py`. Les constantes et les exceptions propres à ScanPur restent dans `modules/sp_scan.py` ; elles ne sont pas des paramètres de la table SQLite. La présence d'un nom de CMS dans `CONFIG_SYSTEMES` conserve des protections communes, sans sélectionner un profil d'analyse.

| Contrôle | Comportement dans les sources |
|---|---|
| Fichiers de code | `.php`, `.phtml`, `.phar`, `.js`, `.html`, `.htm`, `.htaccess`, et fichiers sans extension avec shebang PHP sont traités comme du code. |
| Taille et signatures binaires | Les autres fichiers dépassant 300 000 octets sont écartés de l'analyse de contenu. Un fichier reconnu binaire par `estBinaireCoherentAvecExtension()` est également écarté. Ce filtrage n'est pas une validation de son innocuité. |
| Lecture et commentaires | Le contenu est lu en UTF-8 avec les erreurs de décodage ignorées. Les commentaires de bloc `/* … */` sont neutralisés en conservant les retours à la ligne ; ce traitement textuel n'est pas un parseur PHP ou JavaScript. |
| Motifs ordinaires | Les expressions régulières sont recherchées sur les lignes de 5 000 caractères au maximum. Les extraits restitués sont limités à 150 caractères. |
| Lignes longues | Au-delà de 800 caractères, signal faible sur les fichiers de code concernés, sauf `.js`, `.html`, `.htm`, chemins de bibliothèques reconnus et caches Joomla reconnus. |
| Obfuscation PHP longue | Au-delà de 5 000 caractères, `ObfuscationLongue()` recherche une combinaison `eval` et fonction de décodage/décompression, ou `goto` avec au moins 20 échappements hexadécimaux/octaux. Le résultat est classé BACKDOOR, indépendamment du simple signal de longueur. |
| Entropie | Hors bibliothèques, documentation et caches Joomla reconnus, un token encodé d'au moins 40 caractères et d'entropie au moins 5 bits/caractère produit CHAINE SUSPECTE. Un contexte immédiatement précédé de `base64,` est ignoré. |
| Nom et format | Une double extension suspecte produit BACKDOOR ; un nom aléatoire reconnu ou un PHP caché produit CHAINE SUSPECTE. Les balises PHP et signatures ZIP dans les fichiers non reconnus comme code font l'objet de contrôles dédiés. |
| Gestionnaire de fichiers | Un fichier `.php`, `.phtml` ou `.phar` qui contient du PHP, un formulaire d'envoi de fichier et au moins trois gestes parmi supprimer, modifier, renommer et parcourir produit BACKDOOR (`GestionnaireFichiers()` dans `modules/analyses_complementaires.py`). Aucune alerte sur les références saines Joomla 4.2.8, LimeSurvey 6.15.9 et OwnCloud 10.11, soit environ 42 000 fichiers PHP. |
| Dates | Dans un dossier avec au moins cinq dates de fichiers exploitables, un écart d'au moins 30 jours par rapport à la médiane basse produit CHAINE SUSPECTE. Les dates du système de fichiers restent des indices modifiables. |

Les fichiers de langue ou de traduction ne reçoivent pas les motifs BACKDOOR ordinaires dans cette recherche ; certains motifs de chaînes sont également exclus. Les feuilles de style et la documentation ne reçoivent pas la recherche ordinaire de chaînes. Ces exceptions réduisent le bruit sur certains contrôles sans constituer une exclusion générale du fichier de tous les traitements.

Pour ScanPur, la double extension exige au moins deux suffixes : un suffixe intermédiaire de code et un suffixe final hors code, sauf les finales `.map`, `.pubkey`, `.asc`, `.org`. Le nom aléatoire vise un fichier `.php` dont le nom sans extension contient six à neuf lettres, mélange majuscules et minuscules, ne contient aucune voyelle et présente au moins 40 % de transitions de casse. Le PHP caché est un `.php` dont le nom commence par un point. Ces critères précis sont des heuristiques du moteur, pas une reconnaissance générale de tous les noms malveillants.

Après conservation de la dernière occurrence par motif, les alertes sont fusionnées par ligne et catégorie. Tout fichier encore signalé après blanchiment est retenu pour relecture et copie. **Seules les catégories BACKDOOR et SPAM SEO constituent le signal fort de ScanPur** : elles amorcent la corrélation SHA256 si le fichier fait au moins 200 octets et alimentent la proposition de quarantaine. Une empreinte identique retrouvée ailleurs est ajoutée comme doublon suspect ; la longueur seule, l'entropie ou une date atypique n'amorcent pas cette propagation.

Les fichiers `configuration.php`, `application/config/config.php` et `config/config.php` restent analysables et consultables, mais sont exclus de la liste de quarantaine ScanPur. Les `.htaccess` suivent un script distinct ; celui de la racine est réservé à une vérification manuelle. La catégorie indique la règle déclenchée, sans preuve automatique d'infection ni exécution du contenu analysé.

### Sources de l'interface et fabrication

Le répertoire de travail est désormais `GhostRider`. Les sources et la fabrication calculent leurs chemins depuis leurs propres fichiers ; la base reste dans `%LOCALAPPDATA%\GhostRider\GhostRider.db`, indépendamment du répertoire du projet. La configuration locale PyCharm utilise déjà ce nouveau nom.

Après la copie du projet, les chemins des scripts d'activation et de `pyvenv.cfg` de `interface/.buildenv` ont été actualisés le 15 novembre 2026. Les raccourcis binaires copiés de cet environnement (`pip.exe`, `pyinstaller.exe`, outils Qt, etc.) conservent leur ancien chemin : utiliser explicitement `interface/.buildenv/Scripts/python.exe -m pip` et `interface/.buildenv/Scripts/python.exe -m PyInstaller`. Le script `fabriquer.ps1` utilise déjà cette dernière forme. Ne pas réutiliser les anciens fichiers de travail PyInstaller : le script de fabrication demande leur nettoyage avec `--clean`. Le fonctionnement local des environnements reste à vérifier sur le poste utilisateur.

La copie inspectée ne contient pas de répertoire `.git` et ne possède donc pas l'historique du dépôt d'origine. Les références aux anciens noms conservées dans les recettes, archives et rapports décrivent leur contexte historique. Le contrôle de présence de l'ancienne base dans `interface/stockage.py` protège contre deux bases concurrentes ; il ne désigne pas l'ancien répertoire de travail. Aucun code embarqué ni exécutable n'a été modifié lors de cette vérification.

Depuis la racine du projet, créer un environnement distinct du `.venv` existant :

```powershell
python -m venv interface/.buildenv
interface/.buildenv/Scripts/python.exe -m pip install -r interface/requirements.txt
interface/.buildenv/Scripts/python.exe -B interface/lanceur.py
```

Pour lancer les sources en mode développement, définir `$env:GHOSTRIDER_PROFIL = 'dev'` avant le lancement. Le profil `stable` est le choix par défaut. Les deux modes sont disponibles depuis chaque branche.

Pour fabriquer les deux exécutables depuis le même commit :

```powershell
./interface/fabriquer.ps1 -Profil stable -Python "$PWD/interface/.buildenv/Scripts/python.exe"
./interface/fabriquer.ps1 -Profil dev -Python "$PWD/interface/.buildenv/Scripts/python.exe"
```

PyInstaller utilise `interface/GhostRider.spec`. Le profil `stable` produit `interface/dist/GhostRider.exe` avec les six pages communes. Le profil `dev` produit `interface/dist/GhostRider-Dev.exe` avec les pages de `PAGES_EN_TEST` en plus, aujourd'hui Protection. Les pilotes `MySQLdb` et `psycopg2` sont embarqués dans toute édition qui contient Scan BDD. Le profil embarqué détermine l’identité Windows, le nom Qt et le menu même après déplacement ou renommage du fichier. Les intermédiaires sont séparés sous `interface/build/stable/` et `interface/build/dev/`.

Les deux versions peuvent être conservées dans le même dossier et s’utilisent à tour de rôle. Elles partagent la base indiquée ci-dessus, la zone fantôme, les diagnostics et le répertoire de blanchiment. Le verrou `interface.lock`, situé à côté de la base, empêche l’ouverture simultanée des deux interfaces.

Le style Qt et les illustrations fantômes reprennent les références et recettes du projet voisin `Gestion_Piratage`. Celui-ci n'est pas une dépendance d'exécution.

L'application porte le nom affiché « GhostRider », avec le concept de zone fantôme conservé et les données SQLite dans `%LOCALAPPDATA%\GhostRider\GhostRider.db`. Le changement du 11 novembre repart à vide conformément à la demande utilisateur ; aucune migration automatique de l’ancienne base n’est réalisée. La version courante des sources de `dev` est **1.6.1**, avec métadonnées Windows **1.6.1.0** dérivées de la version définie dans `interface/__init__.py`, complétée jusqu'à quatre nombres ; `master` reste en **1.6** jusqu'à la reprise de `dev`. La navigation comporte Zone fantôme, Sites, Scan fichiers, Scan BDD (en test), Diagnostics, Nettoyages et Protection (en test) ; l'édition stable n'affiche pas les deux pages en test. Le dictionnaire `PAGES` de `interface/__init__.py` donne l'identifiant, le titre et l'ordre de chaque page. `Fenetre` désigne toujours une page par son identifiant, jamais par son rang, qui change selon l'édition. Sous la version, le lien « Site de l'auteur » ouvre https://hg-map.fr/ via `QDesktopServices`, dans la même police de 11 px que le stockage au-dessus, avec un espacement symétrique autour de la version. Les bandes colorées de navigation et d'avertissement sont peintes dans un contour arrondi pour assurer leur raccord aux angles. Les icônes sont des SVG embarqués. Les listes utilisent un `QListView` avec une sélection sans rectangle de focus natif. `interface/composants.py` partage `ListeDeroulante` entre les pages et les sélecteurs de pagination. La fenêtre de liste possède une bordure continue de 1 px `#C8C8C8`, un fond blanc et des coins arrondis de 8 px ; les styles du champ de pagination sont limités à `QComboBox` pour ne pas masquer ses nombres. `CheminAbrege` présente le chemin sur une ligne, avec trois points au milieu selon sa largeur réelle, sous le libellé « Stockage de vos paramètres : ». L'infobulle conserve le chemin complet. Le schéma, les identifiants techniques et l'emplacement SQLite sont inchangés par les nouveaux libellés.

Dans Sites, `QBoxLayout` empile les cartes de sélection et d'édition sur toute la largeur. L'édition dispose le nom personnalisable et le dossier sur la même ligne, avec leurs libellés rapprochés et l'aide placée sous le dossier. Sous Détails, Outil et Version sont à gauche, Hébergeur, Formule et Accès SSH à droite. Seuls le nom et le dossier sont obligatoires. Les noms affichés dans les listes sont séparés des identifiants SQLite conservés dans `itemData`. Sites enregistrés présente les cartes des sites avec leurs détails enregistrés et renseignés (Outil, Version, Hébergeur, Formule, Accès SSH Oui ou Non). Les valeurs absentes et les valeurs techniques Inconnu/Inconnue sont omises, les valeurs historiques restent affichées en texte brut ; les paramètres de la zone fantôme restent dans la page Zone fantôme. Au premier chargement, Sites sélectionne le dernier site ajouté (identifiant maximal), indépendamment du tri alphabétique. Sans site, le formulaire reste vide. Un rechargement implicite conserve le site courant et les saisies non enregistrées ; Ajouter un site ouvre toujours un formulaire vide. Une sélection explicite, notamment après enregistrement, recharge le site demandé. Les cartes choisissent le site par identifiant dans la liste. La sélection est bloquée pendant un scan ou une copie. La grille les répartit de gauche à droite, avec une à quatre colonnes selon la largeur disponible (300 pixels par colonne). Ces rappels sont reconstruits après chargement ou sauvegarde, sans exploration du disque ni arborescence. Des points de coupure invisibles aux séparateurs permettent l'affichage des chemins longs ; les rappels donnent aussi les chemins complets en infobulle.

`interface/stockage.py` écrit Outil et Version dans les colonnes existantes `sites.type` et `sites.version`. Les absences utilisent les valeurs techniques historiques `Inconnu` et `Inconnue` ; l'interface affiche les indications décrites dans [Base de connaissance](#base-de-connaissance). Les valeurs historiques hors référentiel restent affichables et conservées pour leur site ; voir [Base de connaissance](#base-de-connaissance). Un appel à `enregistrer_site()` omettant ces deux arguments conserve les valeurs du site existant. Ces métadonnées ne sélectionnent aucun moteur CMS dans l'interface.

Pour les bases ayant l'ancienne contrainte SQLite limitant `hebergeur` à Siteground, Alwaysdata et éventuellement Infomaniak, l'initialisation reconstruit uniquement `sites` dans une transaction `BEGIN IMMEDIATE`, retire cette liste fermée puis restaure les colonnes, les lignes avec leurs identifiants, les index, les déclencheurs et la séquence d'autoincrémentation. La validation des choix demeure applicative. L'opération est idempotente. Une référence entrante vers `sites` lors de cette reconstruction ou une contrainte hébergeur personnalisée entraîne un refus explicite avec annulation de la transaction. Les champs facultatifs absents d'un ancien schéma sont ajoutés ; la base existante n'est pas réinitialisée. Les schémas incompatibles et configurations multiples restent signalés.

Les confirmations vertes utilisent `Confirmation`, un label avec un bouton de fermeture accessible à droite. Le masquer n'empêche pas l'affichage du message suivant ; le retour en haut est conservé et son rappel différé est lié à la durée de vie de la fenêtre. Les noms des pages Sites et Scan sont en gras dans les confirmations d'enregistrement. Le message de lancement du scan met aussi le nom du site en gras, sans guillemets, après échappement HTML ; les erreurs restent en texte brut.

`encart_avertissement()` partage le design des encarts « Qu’est-ce que la zone fantôme ? » (Zone fantôme) et « Grands principes » (Nettoyages et Protection). Il réutilise le SVG Avertissement de 28 px, le fond orange clair, la bordure arrondie et l'accent latéral existants. Ces caractéristiques sont communes à tous les encarts de ce type. Le parcours de Zone fantôme présente les cinq étapes de la recette ; le texte du dossier des rapports dans Scan conserve littéralement l'exemple `[Nom du site] - Diagnostics`.

### Langues de l’interface

L’interface est disponible en français, par défaut, et en anglais. La liste placée en bas du menu enregistre le choix dans `interface.json`, à côté de la base SQLite et hors d’elle ; il s’applique aussitôt et vaut pour les deux éditions. Une préférence absente, illisible ou inconnue donne le français.

- `interface/langues.py` fournit `t(texte, **valeurs)`. Le texte français du code sert de clé ; un texte absent du fichier de langue s’affiche en français. Tout nouveau texte affiché passe par `t()`, avec des emplacements nommés, et reçoit sa traduction dans `interface/ressources/langues/en.json`.
- Pour ajouter une langue, créer son fichier JSON et l’inscrire dans `LANGUES`.
- Les valeurs lues, comparées ou enregistrées ne sont jamais traduites : colonnes des classeurs, noms de fichiers et de dossiers, `Inconnu` et `Inconnue`, états des lots. `headerData` traduit seulement l’affichage des en-têtes.
- `changer_langue()` enregistre le choix, puis `reconstruire()` recrée le contenu de la fenêtre dans la nouvelle langue. La page, les sites choisis, les saisies non enregistrées, le tri, la pagination, les cases cochées, les messages et le journal affiché sont conservés ; les résultats sont relus. La liste est désactivée pendant un scan ou une copie au blanchiment.
- Un texte de suivi ou de confirmation à reproduire dans une autre langue est transmis à `message()` ou `suivre()` sous forme de fonction : `lambda: t('…')`. Un message d’erreur déjà rédigé garde sa langue.
- `lanceur.py` charge la langue avant toute fenêtre ; `traduire_qt()` charge les textes propres à Qt, au démarrage et à chaque changement. Les rapports, le journal du scan et les erreurs du moteur restent en français.
- `blocNettoyageAColler` reçoit de l’interface la fonction de traduction. Les textes du gabarit et le mot à saisir (`CONFIRMER` ou `CONFIRM`) sont traduits avant l’insertion des noms de fichiers. Une traduction qui ajoute un caractère actif en Bash est ignorée. Sans cette fonction, le mode autonome produit le script français inchangé. Un lot en attente conserve la langue de sa production.

### Diagnostics et blanchiment

`ModelePagine.basculer_page_visible()` coche la page affichée ou la décoche si toutes ses cases sont déjà cochées. L'action prend les identités de la page avant de mettre à jour la sélection et de retrier. Le compteur reste global au tableau. Cette bascule est commune à Diagnostics et Nettoyages.

`interface/analyses.py` lit indépendamment les deux classeurs ScanPur, sans sauvegarde ni évaluation de formule. Gestion des fichiers suspects précède Rapport. Les cartes présentent les diagnostics ScanPur de tous les sites enregistrés et portent leur nom. `inventorier_diagnostics()` travaille indépendamment du site sélectionné ; les erreurs de chemins sont rendues visibles sans masquer les autres sites. L’ancien parcours quittait le rafraîchissement avant de créer les cartes si aucun site n’était sélectionné. Ce défaut est reproduit par le scénario sans sélection ; il ne prouve pas la cause unique du défaut historique après suppression des anciennes données. Les résultats Joomla, LimeSurvey et OwnCloud restent hors de cette consultation. La page réunit aussi les [résultats de la base](#scan-bdd-de-linterface) du même site.

`regrouper_signes()` associe à chaque fichier ses catégories et ses signes, lus dans la colonne « Détail » du rapport. `ModelePagine` réunit alors sur une ligne au moins 10 fichiers d'un même dossier portant exactement les mêmes signes. Un groupe se déplie d'un clic ou avec Entrée et sa case coche tous ses fichiers ; elle reste intermédiaire s'ils ne sont pas tous cochés. Aucun groupe n'est coché d'office. Deux filtres, par premier dossier et par catégorie, sont placés au-dessus du tableau. Ils ne changent pas la sélection : les fichiers cochés mais masqués sont comptés à part. Essai sur 3 000 fichiers : page ouverte en 0,6 seconde, tri et case du groupe immédiats, script de nettoyage de 1 500 fichiers produit en 4 secondes et sa simulation Bash terminée en 3 secondes, blanchiment de 1 500 fichiers en 25 secondes, en arrière-plan.

`interface/tableaux.py` applique le tri global avant pagination indépendante. Chaque tableau propose **10, 25, 50 ou 100 lignes**, avec 10 par défaut. `ModelePagine.taille_page` remplace la limite fixe ; un changement de taille conserve le tri, les sélections et une page contenant le début de l'ancienne page. Les boutons de sélection collective sont placés au-dessus des tableaux cochables. Le comptage indique le total et le nombre sélectionné sur toutes les pages, avec le contexte de l'action. Les autres tableaux restent indépendants. Le bouton est désactivé à vide ou lorsque son tableau est bloqué pendant un scan ou une copie. Les contrôles sont regroupés à droite ; l'action reste à gauche et les contrôles passent sur la ligne suivante sur les fenêtres étroites. Les cases Blanchir suivent les fichiers entre pages et tris. Actualisation et changement de site vident la sélection. Chemins et Rapport restent non éditables.

Dans Diagnostics et Nettoyages, si aucune sélection n'existe et que l'inventaire contient exactement un diagnostic disponible, son site est sélectionné automatiquement, même si plusieurs sites sont enregistrés. À la fin d'un scan de fichiers, les deux pages choisissent le site analysé (`presenter_site()`). Si l'une est ouverte sur un autre site, le changement attend sa prochaine ouverture. Ensuite, les sélections des deux pages restent indépendantes. Le nom du site est affiché en grand au-dessus des résultats. Avec zéro ou plusieurs diagnostics, l'invite « Choisissez un site pour consulter son diagnostic. » est conservée ; les labels de chemin et date vides sont masqués pour la rapprocher de la liste. Le libellé devient « Répertoire du diagnostic ». Les trois inventaires partagent « Aucun diagnostic disponible. » dans un bloc à espacement réduit sous leur titre, sans emplacement vide pour des cartes absentes.

Au démarrage du processus ScanPur, `interface/fenetre.py` vide la sélection Blanchir et retire les anciennes lignes du site analysé ; le traitement de fin de scan recharge les résultats. Le lancement du scan et celui de la copie sont mutuellement exclusifs : aucun scan pendant une copie, aucun envoi au blanchiment pendant un scan, afin que les copies suspectes ne soient pas nettoyées pendant leur lecture.

**Pendant un scan.** `debuter_operation()` est commun au scan de fichiers, à la liste des tables et à la recherche de contenus suspects. Il affiche sur toutes les pages un encart orange (`EncartScan`) avec l'avancement, l'annonce aux lecteurs d'écran et empêche la mise en veille automatique de Windows (`interface/veille.py`). `terminer_operation()` rétablit l'état habituel, même après une erreur. Les résultats des autres sites restent lisibles dans Diagnostics et Nettoyages, cases bloquées (`verrouiller()`) ; ceux en cours de remplacement sont masqués. Un blanchiment bloque ces pages entièrement.

**Avancement.** Le moteur annonce ses étapes par `modules/sp_avancement.py`. Sans observateur, comme en mode autonome, il ne mesure rien et ses résultats sont identiques. Avant l'analyse, `mesurer()` additionne le coût estimé de chaque fichier, d'après son nom et sa taille : environ une seconde pour 9 000 fichiers. Le processus enfant écrit `[étape, fait, total]` dans un fichier `.avancement` à côté du journal, supprimé à la fin. `interface/avancement.py` en déduit le pourcentage, qui ne recule jamais, et le temps restant, d'après la vitesse moyenne et celle de la dernière minute. À mi-parcours, l'écart avec la durée réelle est de 8 % sur un Joomla sain et de 7 % sur un site piraté de 14 437 fichiers. Il peut être plus grand à d'autres moments.

**Arrêt.** « Arrêter le scan » demande une confirmation, puis crée un fichier `.arret` que le moteur lit entre deux fichiers. Le scan écrit ses rapports avec les fichiers déjà trouvés, sans chercher les doublons, et rend le code 3. Le fichier `_Scan incomplet`, créé au début de chaque scan dans son dossier de résultats, n'est retiré qu'à sa fin normale : après un arrêt, une erreur ou une coupure, les pages et les cartes indiquent « Incomplet ».

`interface/fenetre.py` présente la confirmation exacte du [guide](../README.md#envoyer-des-fichiers-au-blanchiment), puis transmet toute la sélection à `interface/blanchiment.py`. Fermer ou annuler ne copie rien. Les sources sont résolues dans les copies suspectes ScanPur, les destinations dans le blanchiment commun via la configuration partagée. Le traitement contrôle les racines, chevauchements et redirections par liens ou jonctions, sans exécuter les commandes du classeur.

La copie conserve l'arborescence relative et ne remplace jamais un fichier déjà blanchi. Le répertoire de blanchiment est commun à tous les sites : si la destination existe avec un autre contenu, `destination_libre()` numérote la nouvelle copie, par exemple `index (2).php`, comme les commandes exportées dans Excel. Si le même contenu y est déjà, sous ce nom ou un nom numéroté, aucun doublon n'est créé et le fichier est compté comme envoyé. La copie utilise un fichier temporaire puis `os.replace` pour éviter une destination tronquée lors d'un échec de copie. Les sources et le rapport restent inchangés. Après les copies, `retirer_lignes()` ouvre le classeur de gestion, retire seulement les lignes des copies réussies, conserve les colonnes et la présentation, puis publie un temporaire dans le même dossier avec `os.replace`. Un échec de mise à jour du classeur est signalé après les copies réussies, sans prétendre les annuler. Le bilan distingue réussites et erreurs, sans scan automatique. Les deux pages rechargent le même classeur.

La confirmation de fin de scan dirige vers **Diagnostics**. Elle propose ensuite **Scan BDD**, ou l'enregistrement d'une base dans **Sites** si le site n'en a aucune. Les pages citées sont des liens qui ouvrent la page sur le même site, sans rien lancer. Le bilan de blanchiment affiche le nombre de fichiers envoyés et dirige vers **Nettoyages**, puis détaille les erreurs éventuelles. Les noms d'onglet sont rendus en gras et les détails d'erreur sont échappés. Le scénario FileZilla conservé sur le poste de test vérifie ces libellés et la présence des trois fichiers témoins.

La page Nettoyages réutilise le constructeur de vue, le lecteur et le modèle paginé de Diagnostics, avec une sélection indépendante et sans Rapport. Son bloc Grands principes précède Résultats et Gestion des fichiers infectieux. Il indique que le script SSH de mise en quarantaine puis nettoyage doit être exécuté et confirmé manuellement. La colonne de destination du blanchiment est masquée dans Nettoyages et reste visible dans Diagnostics. Le bouton rouge Produire le script de nettoyage est activé uniquement avec une sélection, hors scan et copie ; désactivé, il est grisé. `interface/commandes_ssh.py` relit le même classeur pour contrôler la sélection courante, valide les chemins et les protections, puis produit uniquement **ScanPur - Nettoyage.ztxt**. Les `.htaccess` cochés sont exclus et signalés : leur protection est en cours de reprise. Les listes ne sont pas complétées par les alertes globales du moteur. Un ancien fichier Htaccess n'est pas supprimé par cette action.

La page **Protection (en test)** conserve l'encart avertissement Grands principes, une sélection indépendante de site et son bouton visible mais toujours désactivé. Son point d'entrée dans `Fenetre` ne produit rien, et `produire_protection()` retourne un bilan indisponible sans accès ni écriture sur disque, même lors d'un appel direct. Un fichier Htaccess existant reste intact. La page Scan BDD est décrite dans [Scan BDD de l’interface](#scan-bdd-de-linterface). Les analyses Joomla, LimeSurvey et OwnCloud restent autonomes.

Les générateurs `genererScriptSSH` et `genererScriptSSHHtaccess` acceptent `retourner_contenu=True` pour retourner leur gabarit sans écriture. `modules/sp_scan.py::blocNettoyageAColler` conserve l'enveloppe existante utilisée par Nettoyages : sous-shell Bash, simulation suivie du mode réel et lecture de la confirmation sur `/dev/tty`. Le script regroupe les fichiers suspects et `Journal Quarantaine ScanPur.txt` sous `$HOME/Quarantaine Ghostrider AAAA-MM-JJ - HH-MM-SS`. Il calcule la date et l'heure sur le serveur et affiche ce dossier dans le bilan SSH. Les blocs refusent les composants symboliques des chemins distants. Ils ne sont jamais exécutés par Python. Chaque `.ztxt` de l'interface est publié par remplacement atomique ; les erreurs par fichier sont rapportées dans le bilan final. Le générateur sait représenter une liste vide, mais Nettoyages n'écrit aucun fichier si toute sa sélection est inadmissible. Protection ne produit plus de fichier pendant cette phase de préparation. La production seule conserve les fichiers analysés et les classeurs.

La confirmation locale s’appuie sur la table SQLite additive `lots_nettoyage`. Elle conserve le site, les chemins d’origine, les fichiers et le bloc exact produit. Un seul lot peut rester ouvert par site. Le moteur autonome renouvelle les fichiers de sortie connus, mais le bloc demeure récupérable depuis Nettoyages. La confirmation déplace les fichiers du lot vers « _Quarantaine GhostRider », distinct des copies et des diagnostics. La restauration refuse d’écraser un fichier existant. Les rapports restent ceux du dernier scan, que l’utilisateur peut relancer à la demande.

Le dialogue final `BilanCommandes` utilise une disposition explicite de `QDialog`, avec noms seuls des productions réussies et texte aligné à gauche, marges de 24/20 px, espacement de 12 px et boutons regroupés en bas à droite. Les lignes du récapitulatif sont compactes, sans lignes vides forcées. Cette présentation suit le dialogue de blanchiment et constitue la règle commune pour les dialogues actuels et futurs. Il distingue les erreurs partielles et rappelle qu'aucune commande n'a été exécutée. Ouvrir le dossier utilise `QDesktopServices` avec une URL locale ; Fermer, Échap et la croix ne déclenchent aucune autre action. Le guide utilisateur `README.md`, réservé à l'utilisateur, doit être actualisé pour cette séparation des deux pages.

`interface/cartes.py` gère les clics et le clavier ; le délégué de `interface/tableaux.py` peint une case contrastée et son focus autour de la case, sans zone de texte vide. La console passe de 100 à 300 pixels logiques dès qu’elle contient un message, avec un fond noir et un texte blanc. Le stockage SQLite n’est indiqué qu’en bas de la navigation, au-dessus de la version, avec chemin abrégé sur une ligne sous le libellé et infobulle complète.

Le constructeur `creer_cartes_diagnostics()` de `interface/fenetre.py` partage les cartes entre Scan, Diagnostics et Nettoyages. L’inventaire reste celui de `inventorier_diagnostics()` ; un clic depuis Scan sélectionne le site dans Diagnostics, affiche cette page et remonte aux tableaux. Les cartes sont relues à l’entrée de Scan et en fin d’exécution ; elles sont désactivées pendant un blanchiment. Pendant un scan, seule celle du site analysé l'est, avec « scan en cours ». Une carte indique aussi l'état des bases analysées, même si les fichiers du site ne l'ont jamais été.

`lire_date_scan()` de `interface/analyses.py` lit uniquement la première ligne de `Scan fichiers - Rapport Analyse.txt` (lecture limitée à 256 caractères, UTF-8 avec prise en charge du BOM). Le préfixe attendu est `RAPPORT DE SCAN FICHIERS - `, suivi de `%Y-%m-%d %H:%M:%S`, tel que produit par `construireRapportCourant()`. L’affichage utilise une liste explicite des mois français, indépendante de la langue de Windows : `14 nov 2026 à 9h36`, sans secondes ni zéro initial au jour ou à l’heure. Cette information figure dans les cartes et dans Résultats. Un rapport absent, inaccessible, symbolique, mal encodé ou avec un en-tête invalide donne « Date du scan indisponible ». Aucun repli sur l’horodatage du système de fichiers n’est effectué : les copies de blanchiment et les commandes ultérieures ne changent pas la date affichée. Il s’agit de la date de génération du rapport courant par le moteur, pas d’un nouvel historique d’exécutions ; un rapport interrompu peut être partiel.

### Scan BDD de l’interface

Ce scan liste les tables d'une base sans tenir compte de l'outil du site. Il est indépendant de ScanPur et du [socle BDD des analyseurs autonomes](#socle-technique-bdd-partagé).

| Fichier | Rôle |
|---|---|
| `interface/bases_donnees.py` | Contenu de l'encart « Bases de données » de la page Sites, fenêtre d'une base, essai de connexion, demande du mot de passe |
| `interface/acces_site.py` | Accès à la base lus dans `configuration.php` de la copie locale d'un site Joomla, comme du texte, sans jamais l'exécuter |
| `interface/secrets_windows.py` | Chiffrement du mot de passe par Windows (DPAPI), appelé avec `ctypes` |
| `interface/scan_bdd.py` | Connexion, liste des tables, comptage, classeur et relecture |
| `interface/recherche_bdd.py` | Lecture du contenu par lots, couverture, classeur des contenus suspects et relecture |
| `interface/code_bdd.py` | Code enregistré dans la base : lecture, droits, signes suspects, feuilles du classeur et relecture |
| `interface/fragments_bdd.py` | Analyse d'une valeur : décodage, fragments, extrait et secrets masqués |
| `modules/motifs_recherche.py` | Motifs propres aux bases (`MOTIFS_BDD`, `MOTS_DE_SPAM_BDD`) et à leur code (`SIGNES_CODE_SQL`, `MOTIFS_CODE_SQL`), séparés des listes du mode autonome |
| `interface/fenetre.py` | Page Scan BDD et exécution en arrière-plan (`ScanBase`, `RechercheBase`) |

**Accès.** La table SQLite `bases_donnees` contient une ligne par base, rattachée à un site. Elle est créée si elle manque. `outil` reste vide tant que la base suit l'outil du site. `prefixe_tables` est enregistré, mais pas encore utilisé. Le mot de passe est chiffré pour la session Windows de l'utilisateur ; si le chiffrement échoue, rien n'est enregistré. Il n'est jamais réaffiché, ni transmis par un fichier, un journal ou la ligne de commande. S'il est absent ou illisible, l'interface le demande sans l'enregistrer. « Retirer » supprime les accès et conserve les fichiers Excel.

**Connexion.** Délai de 10 secondes. MySQL et MariaDB : `mysqlclient` ; PostgreSQL : `psycopg2`. La connexion est chiffrée si le serveur le permet, sinon elle ne l'est pas ; le message de « Tester la connexion » et le journal du scan indiquent lequel des deux cas s'applique, d'après la session réellement ouverte. Le certificat du serveur n'est pas vérifié. La session est ouverte en lecture seule quand le serveur l'accepte, et le scan n'envoie que des `SELECT` et ses réglages de session.

**Durée.** Chaque requête est limitée à 45 secondes par le serveur (`max_execution_time`, `max_statement_time` ou `statement_timeout`) et, pour MySQL et MariaDB, par un délai de lecture de 50 secondes. Un dépassement abandonne le scan et conserve le classeur précédent. Exception : un comptage trop long est remplacé par l'estimation du serveur, et le scan continue après une reconnexion si nécessaire.

**Champs et index.** La liste des tables vient de la description de la base, jamais de leur contenu. Chaque champ est compté dans une seule famille : Texte, JSON, Binaires, Entiers, Décimaux, Dates ou Autres. Les listes `TYPES_MYSQL` et `TYPES_POSTGRESQL` font la correspondance ; un type absent va dans Autres. Dans PostgreSQL, un tableau suit le type de ses éléments et un domaine son type d'origine. MariaDB enregistre un champ `JSON` en `longtext`, donc dans Texte. Un index compte une fois, quel que soit son nombre de champs : unique (clé primaire comprise), non unique ou spatial. Un index PostgreSQL est spatial s'il est de type `gist`, `spgist` ou `brin` et accepte un type géométrique ou géographique.

**Résultats.** `[Nom du site] - Diagnostics/Scan BDD/[nom de la base]/Scan BDD - Tables.xlsx`, écrit en une seule fois. La feuille « Scan » enregistre le type, le serveur, le port et le nom de la base, puis la date, le nombre de tables et la version annoncée par le serveur, par exemple « MariaDB 10.11.6 », aussi affichée dans le journal. Les quatre premières lignes identifient la base ; ajouter toute nouvelle information après les autres : une base de même nom sur un autre serveur reçoit un répertoire suivi de « - 2 ». L'utilisateur et le mot de passe n'y figurent pas. Les vues ne sont pas comptées. La feuille « Types de champs » donne le nombre de champs de chaque type exact, repris au survol dans l'interface. Un classeur produit avant ce détail (`COLONNES_ANTERIEURES`) reste lisible : les nouvelles cases sont vides et un message invite à relancer le scan. `VueLarge`, dans `interface/tableaux.py`, garde les noms de tables lisibles et fait défiler les colonnes si la fenêtre est trop étroite. L'interface relit ce classeur ; un scan de fichiers et un scan BDD ne peuvent pas être lancés en même temps.

**Recherche de contenus suspects.** Un second bouton lit le contenu des tables cochées. Seuls les champs Texte et JSON d'au moins 10 caractères sont lus.

- **Lecture.** Par lots de 500 enregistrements au plus, dans l'ordre de la clé primaire, sinon d'une clé unique sans champ vide possible. Chaque lot reprend après la dernière clé lue. Dans les requêtes, la table porte l'alias `lue` : sans lui, PostgreSQL trie la clé convertie en texte, et des enregistrements sont oubliés. Une valeur de plus de 100 000 caractères est lue à part, en morceaux d'un million recollés avant l'analyse. Une table sans clé utilisable est lue d'un seul tenant, en 45 secondes au plus, et ses alertes ne désignent pas l'enregistrement.
- **Incidents.** Un lot trop long est recommencé avec 50 enregistrements ; un second échec rend la table « Partielle ». Trois tables lentes de suite arrêtent la recherche. Une connexion coupée est rouverte une fois, puis la lecture reprend. L'arrêt demandé agit entre deux lectures.
- **Analyse.** `analyser()` décode le JSON, même imbriqué, et les codes HTML, puis applique les motifs. Avant une expression régulière, elle vérifie la présence des textes qu'elle exige. Les répétitions des motifs sont limitées : une valeur piégée ne peut pas bloquer la recherche. Le Base64 n'est pas décodé.
- **Filtres.** Un mot de spam, ou « we have hacked », écrit dans un filtre comme `.*crypto.*|.*bitcoin.*|` n'est pas signalé. Le même mot ailleurs dans la valeur et les autres fragments le restent.
- **Demandes des visiteurs.** Joomla note dans une table `…_redirect_links` les adresses demandées et introuvables. Une alerte de `old_url` ou `referer` y prend la force « Faible », avec une explication au survol de la force et dans le classeur. Elle est comptée à part dans le plafond de 500, pour ne pas prendre la place d'une alerte de `new_url`, dont la force est inchangée.
- **Domaines.** `sites.domaine` et `sites.domaines_confiance` évitent de signaler les scripts du site et ceux des domaines acceptés, sous-domaines compris. Ces colonnes sont ajoutées à une base existante. L'interface de `dev` exige le domaine ; SQLite ne l'exige pas, pour rester compatible avec l'édition stable.
- **Confidentialité.** Un extrait fait environ 150 caractères. Il est remplacé par `[MASQUÉ]` si le nom du champ, de la clé JSON ou du réglage évoque un secret. Une clé d'enregistrement contenant une adresse électronique est masquée aussi. Le journal ne contient que des noms de tables et des nombres.
- **Résultat.** `Scan BDD - Contenus suspects.xlsx`, à côté de `Scan BDD - Tables.xlsx`, avec les feuilles « Contenus suspects », « Couverture » et « Recherche ». Au plus 500 alertes par table et par famille sont enregistrées ; le nombre trouvé reste indiqué. Une recherche arrêtée avant toute lecture conserve le classeur précédent. Un classeur produit avant la colonne « Explication » reste lisible.
- **Affichage.** « Code de la base » et « Contenus suspects » sont dans **Diagnostics**, sous les résultats des fichiers, avec le choix de la base si le site en a plusieurs. Une ligne de résumé par partie distingue « pas encore analysée », « incomplet » et le nombre d'éléments suspects ; un clic y descend. Une partie jamais analysée affiche une phrase et un lien, sans tableau vide. Dans le tableau « Contenus suspects », l'extrait occupe la largeur restante, sur trois lignes au plus (`texte_long` dans `interface/tableaux.py`). Le texte complet s'affiche au survol. Le défilement horizontal ne revient que si la fenêtre est trop étroite.
- **Deux étapes.** La page Scan BDD présente « lister les tables », puis « chercher les contenus suspects ». Le bouton le plus visible est celui de l'étape suivante. Une liste déjà enregistrée est réutilisée. Sans domaine du site, la seconde étape est désactivée et un lien mène à la page Sites.

**Code de la base.** La recherche commence par le code enregistré dans la base, quelles que soient les tables cochées. Il est lu dans la description de la base, puis analysé dans GhostRider, jamais exécuté.

- **MySQL et MariaDB.** `INFORMATION_SCHEMA` donne les déclencheurs, événements, procédures, fonctions et vues. Un événement actif est signalé comme arrêté si le planificateur du serveur l'est.
- **PostgreSQL.** `pg_proc`, `pg_trigger`, `pg_event_trigger`, `pg_rewrite` et `pg_class`. Un déclencheur est analysé avec la fonction qu'il appelle, elle-même listée à part. Les agrégats sont écartés ; les fonctions et vues installées par une extension sont seulement comptées.
- **Signes.** Les fragments recherchés dans les tables, plus sept signes propres au SQL : écriture dans les comptes ou les droits, fichier du serveur, commande du système, accès à un autre serveur, langage sans restriction, requête construite pendant l'exécution et texte codé. Un déclencheur placé sur une table de comptes est aussi signalé s'il change la ligne en cours (`SET NEW.block = 0`), sauf une date de suivi.
- **Préparation.** `_formes()` retire les commentaires, sauf le contenu de `/*! … */`, que MySQL exécute. Si le code contient une barre oblique inverse, il est lu des deux façons possibles : sa signification dépend d'un réglage du serveur, et un pirate pourrait faire passer du code pour un commentaire. L'hexadécimal, `CHAR(…)` et `chr(…)` sont décodés une fois ; le Base64 est signalé sans être décodé.
- **Droits.** Sans le droit nécessaire, MySQL et MariaDB répondent « aucun déclencheur » sans erreur. `droits_mysql()` cherche donc `TRIGGER`, `EVENT`, `SHOW VIEW` et un droit sur les procédures. L'état est « Lu », « Partiel » ou « Non vérifié ». Les droits donnés par un rôle n'apparaissent pas dans ces tables : seul `EVENT` peut être confirmé autrement, car `SHOW EVENTS` est refusé sans lui. `SHOW GRANTS` n'est pas utilisé : sur MariaDB, il renvoie le mot de passe haché.
- **Confidentialité.** Un nom de secret, `IDENTIFIED`, une adresse contenant un mot de passe ou une fonction de chiffrement près de l'extrait suffit à le masquer. Le nom du créateur n'est ni affiché ni enregistré, seulement « Compte utilisé » ou « Autre compte ». Le journal ne reprend pas les messages du serveur, qui peuvent le citer.
- **Résultat.** Feuilles « Code de la base » et « Couverture du code », ajoutées à `Scan BDD - Contenus suspects.xlsx`, avec une commande de consultation que GhostRider n'exécute pas. Si la recherche s'arrête avant la première table, le code n'est enregistré que s'il n'y a pas de résultat précédent.
- **Limites.** Un texte découpé en plusieurs morceaux ou calculé par le code n'est pas reconstitué ; il reste visible dans le tableau. Les tâches de `pg_cron`, les fonctions externes de MySQL et les déclencheurs des autres bases ne sont pas lus.

**Serveurs essayés.** La lecture du code a été essayée avec MySQL 8.0, MariaDB 11.2 et PostgreSQL 16, avec cinq comptes de droits différents sur les deux premiers. Les procédures livrées dans `sys` ont servi d'exemples légitimes : sur 50 éléments de MySQL et 51 de MariaDB, seuls ceux qui construisent une requête ou écrivent un fichier sont signalés. La recherche a été essayée sous Windows avec MySQL 8.0, MariaDB 11.2 et PostgreSQL 16, sur des données fictives : clés simples, multiples, en texte et binaires, valeurs longues, coupures, lenteurs, droits manquants et arrêt. Pour la liste des tables : MariaDB 10.11 et PostgreSQL 16, hors Windows et avec des données fictives. Le chiffrement du mot de passe par Windows est vérifié par un test automatique sur le poste de l'auteur. Le comptage des champs par type et des index a été essayé sous Windows avec MySQL 8.0 et PostgreSQL 16, sur des données fictives ; la liste des tables a aussi fonctionné avec MariaDB 11.2.

### Validation

**22 novembre 2026 — GhostRider 1.4 livré.** `interface/dist/GhostRider.exe` embarque la sélection collective réversible, les nouveaux messages de Scan et de Diagnostics et les changements d’affichage de Nettoyages. La suite des sources compte 254 réussites et 2 tests ignorés faute de privilèges Windows pour les liens symboliques. Le binaire déplacé seul démarre, scanne et exporte ses résultats. Neuf contrôles réussissent sur les modules compilés, et trois captures ont été vérifiées.

**21 novembre 2026 — dernier site ajouté sélectionné au démarrage.** `interface/dist/GhostRider.exe` (version 1.3) intègre la sélection initiale du site de plus grand identifiant et la conservation des brouillons lors des rechargements implicites. Suite complète : 190 tests, 188 réussis et 2 ignorés pour les privilèges de liens symboliques. Exécutable seul : démarrage, scan, exports et préservation des données validés ; 21 tests ciblés réussis sur les modules compilés, avec deux captures contrôlées. Les interactions sont simulées par QTest, sans contrôle interactif natif Windows.

**21 novembre 2026 — Tabulation et détails des cartes Sites livrés.** `interface/dist/GhostRider.exe` (version 1.3) intègre la validation de la proposition surlignée avec TAB suivie du passage au champ suivant, ainsi que les détails renseignés des cartes Sites enregistrés. Sources : 169 tests, 167 réussis et 2 ignorés pour les privilèges de liens symboliques. L’exécutable déplacé seul valide démarrage, scan, exports et préservation des données ; les 17 tests ciblés passent sur ses modules compilés et 5 captures sont inspectées. Les interactions sont simulées par QTest ; aucun contrôle interactif natif Windows n’est revendiqué. La copie temporaire du binaire est supprimée.

**21 novembre 2026 — retrait des croix et indications des sous-listes livré.** `interface/dist/GhostRider.exe` (version 1.3) intègre le retrait des actions d’effacement, le libellé Outil et les indications de Version/Formule suivant leur parent validé. La suite complète compte 152 tests : 150 réussis et 2 ignorés pour les privilèges de liens symboliques. L’exécutable déplacé seul valide démarrage, scan intégré, exports et préservation des données ; les 12 tests des listes passent sur ses modules compilés. Quatre captures de ces modules sont vérifiées. Les interactions sont simulées par QTest ; aucun contrôle interactif natif Windows n’est revendiqué. La copie temporaire de validation est supprimée ; seul l’exécutable de `interface/dist/` est conservé.

**Recette du 20 novembre 2026 — réalisée et livrée le 21 novembre, Version 1.3.** Les listes figées et recherchables, les versions et formules dépendantes, le nouveau champ Formule et l'évolution transactionnelle des anciennes contraintes hébergeurs sont intégrés dans `interface/dist/GhostRider.exe`. Le référentiel contient 125 outils, 34 116 versions, 20 hébergeurs et 101 formules. La suite complète valide **131 tests : 129 réussis, 2 ignorés** pour les privilèges de liens symboliques. Les rendus de Sites et des listes sont contrôlés à 100 % et 150 %, aux largeurs 850 et 1600 pixels logiques, sans défilement horizontal.

Le fichier unique déplacé seul valide le scan, les exports, la génération manuelle inchangée, le blanchiment isolé puis un nouveau scan, les bases neuves, existantes et anciennes, ainsi que la migration réelle des contraintes hébergeurs. Le référentiel extrait du binaire est identique aux sources ; les sept tests de la nouvelle recette passent également sur les modules compilés extraits avec une ressource JSON isolée. Access et les sources ne sont pas nécessaires au démarrage de la livraison. Limite : démarrages réels hors écran et contrôles Qt ; interactions natives non automatisées. Aucune commande SSH n'a été exécutée et aucune donnée utilisateur n'a été employée pour les essais.

L'ancienne livraison est conservée dans `interface/build/archives/GhostRider-avant-recette-20261120.exe`.

**Recette du 18 novembre 2026 — version 1.3 livrée et validée le 18/11/2026.** `interface/dist/GhostRider.exe` intègre Zone fantôme, la septième page Analyse BDD (en test), les listes encadrées, le stockage abrégé sur deux lignes et les dialogues compacts alignés à gauche. Les deux productions automatiques de ScanPur sont retirées dans les deux modes. Protection est désactivée. Le bouton et le générateur manuel de Nettoyages restent inchangés : les empreintes de six fonctions sont conservées et le bloc produit est identique après neutralisation de sa date et de son UUID variables.

La suite complète passe **124 tests : 122 réussis et 2 ignorés** pour les privilèges de liens symboliques. Les six nouveaux tests passent aussi sur les modules compilés extraits du binaire, dont le moteur et le composant partagé. Ils couvrent le générateur conservé, Analyse BDD et sa sélection indépendante, Protection bloquée et Nettoyages actif, les textes et confirmations, le chemin abrégé, les listes et le menu à hauteur réduite. Les sept pages, six listes et les dialogues courts et longs avec erreur partielle ont été capturés à 100 %, 125 % et 150 %, aux largeurs 850 et 1600 pixels logiques, sans débordement horizontal ni chevauchement du menu. Les pixels de bord des listes ont été relevés sur les quatre côtés.

Le binaire déplacé seul, sans Python dans le PATH, valide l'absence des deux fichiers automatiques même avec signaux forts et `.htaccess` signalé, la production manuelle du nettoyage, le scan ciblé, trois exports Excel, le blanchiment suivi d'un second scan, les sources préservées, l'erreur sur site inconnu, le démarrage Qt, la création d'une base absente et la préservation ou évolution des bases existantes et anciennes. La version Windows **1.3.0.0** est vérifiée. Les contrôles natifs ciblés confirment le menu et les nouveaux libellés, la liste encadrée, les pages BDD et Protection, puis les dix cases visibles et la production de Nettoyages avec son bilan compact. Le bilan et la fenêtre isolée sont fermés ; la session technique de contrôle est réinitialisée. Aucune commande SSH n'est exécutée et aucune donnée utilisateur n'est utilisée.

Ancienne livraison : `interface/build/archives/GhostRider-avant-recette-20261118.exe`.

**Recette du 17 novembre 2026 — version 1.2 livrée, validation achevée le 18/11/2026.** Le nouvel `interface/dist/GhostRider.exe` intègre Sites, Protection (en test), les confirmations fermables, le nouveau Parcours et les textes, les dispositions corrigées, la pagination 10/25/50/100 et le comptage de toute la sélection, ainsi que le lien auteur sous la version. Nettoyages produit uniquement le fichier de quarantaine ; Protection crée et remplace son fichier Htaccess vide. Les moteurs d'analyse et le mode autonome restent inchangés.

La suite complète passe **118 tests : 116 réussis, 2 ignorés** pour les privilèges de création de liens symboliques. Les 33 contrôles ciblés passent aussi. Les six nouveaux tests couvrent pagination, tri et sélection, diagnostics disponibles, confirmations et échappement des noms, séparation des productions, remplacement et erreurs, ainsi que menu et dialogue. Les six passent également sur les modules compilés extraits du binaire. Les six pages ont été capturées et contrôlées à 100 % et 150 %, aux largeurs 850 et 1600 pixels logiques, sans débordement horizontal ; le formulaire est aligné et le dialogue est inspecté avec un nom long et une erreur partielle.

Le fichier unique déplacé seul, sans Python dans le PATH, valide le scan ciblé, les exports Excel, le blanchiment suivi d'un second scan, la conservation des sources et de la base, l'erreur sur site inconnu, le démarrage Qt, la création d'une base absente et l'évolution des anciens schémas et contraintes. Les métadonnées Windows **1.2.0.0** sont vérifiées. Le parcours dans la fenêtre native valide la sélection automatique, les dix cases visibles et le comptage, leur indépendance entre pages, la création de Protection et sa confirmation fermable, puis la production de Nettoyages et son bilan centré. La fenêtre isolée est fermée. Ces contrôles restent ciblés ; aucune commande SSH n'a été exécutée ni donnée utilisateur utilisée.

Ancienne livraison conservée dans `interface/build/archives/GhostRider-avant-recette-20261117.exe`.

**Recette du 16 novembre 2026 — version 1.1 livrée et validée.** `interface/dist/GhostRider.exe` intègre Tout cocher pour la seule page affichée de chaque tableau cochable, le formulaire Détails avec Type d'outil et Version, Infomaniak, les confirmations enrichies et les métadonnées Windows 1.1.0.0. La suite complète exécute **112 tests : 110 réussis, 2 ignorés** faute de privilège pour les liens symboliques. Les six tests ajoutés couvrent notamment le tri sur les cases, les pages partielles, l'indépendance des sélections, les valeurs historiques, la migration transactionnelle avec index, déclencheurs et séquence, ainsi que le refus d'un schéma personnalisé avec références entrantes. La disposition est contrôlée et capturée à 100 % et 150 %, aux largeurs 850 et 1600 pixels logiques, sans défilement horizontal de page.

Le fichier unique déplacé seul, sans Python dans le PATH, valide le scan du site choisi, les exports Excel, les commandes proposées, le blanchiment isolé suivi d'un second scan, la préservation des sources et de la base existante, le démarrage Qt hors écran, la création d'une base absente et l'évolution des anciens schémas. Le véritable démarrage du binaire étend aussi l'ancienne contrainte des hébergeurs en conservant les données d'un site OwnCloud, puis accepte Infomaniak. Les six tests de la recette passent sur les modules compilés `interface.stockage`, `interface.tableaux` et `interface.fenetre` extraits de l'exécutable. La version Windows est vérifiée. Ces contrôles ne certifient pas les interactions avec la fenêtre native ; aucune commande SSH n'a été exécutée et les essais utilisent des données isolées.

L'exécutable précédent est conservé sous `interface/build/archives/GhostRider-avant-recette-20261116.exe`. Le mode autonome et les moteurs d'analyse n'ont pas changé pour cette recette.

**Recette du 13 novembre 2026 livrée le 14 novembre.** `interface/dist/GhostRider.exe` intègre le stockage au bas du menu gauche, la console noire, les cartes de Scan avec navigation vers Diagnostics, la date issue du rapport texte au format « 14 nov 2026 à 9h36 » et le bilan centré avec noms seuls des commandes. La suite complète exécute **106 tests : 104 réussis, 2 ignorés** faute de privilège pour les liens symboliques. Les cinq nouveaux tests contrôlent notamment les douze mois français, les dates absentes ou invalides, leur stabilité après blanchiment et génération des commandes, la navigation, le renouvellement en fin de scan, les couleurs et les erreurs partielles. Deux anciens contrôles ont été adaptés au déplacement du stockage.

Les cinq pages sont capturées aux échelles 100 %, 125 % et 150 %, aux largeurs 1600 et 850 pixels logiques, sans débordement horizontal. Les rendus du menu, de la console, des cartes, des résultats et du dialogue, y compris un nom long et un échec partiel, ont été inspectés.

Le nouvel exécutable déplacé seul, sans Python dans le PATH, valide le scan du site choisi, les exports Excel, les seuils 800/801, le refus du site inconnu, le blanchiment isolé suivi d’un second scan, le démarrage Qt hors écran, la création et la préservation de base, ainsi que l’évolution additive de l’ancien schéma. Les cinq nouveaux tests passent également sur les modules compilés `interface.analyses` et `interface.fenetre` extraits du binaire ; la date du rapport produit par le vrai binaire est lisible par ce lecteur. Ces tests utilisent les dépendances Qt de l’environnement de fabrication et ne constituent pas une interaction avec sa fenêtre native. Le contrôle natif a été tenté sans aboutir, faute d'autorisation obtenue à temps ; aucune interaction native n’est certifiée. Aucune commande SSH ni donnée utilisateur n’a été utilisée pour les essais.

L’ancienne version est conservée sous `interface/build/archives/GhostRider-avant-recette-20261113.exe`. La première fabrication n’a pas pu remplacer l’exécutable alors ouvert ; la fabrication a été reprise dans `interface/build/livraison-recette-20261113/`, puis le binaire validé a été installé dans `interface/dist/`.

**Recette du 12 novembre 2026 livrée.** La nouvelle disposition de Configurations, les champs facultatifs par site, le bloc Grands principes, la sélection de Nettoyages et les deux sorties `.ztxt` sont intégrés dans `interface/dist/GhostRider.exe`. La suite complète exécute 101 tests : 99 réussis, 2 ignorés faute de privilège pour les liens symboliques. Les quatre tests ciblés valident l'évolution additive d'une ancienne base, les valeurs NULL, les choix par site, la sélection entre pages et tris, les protections et l'échappement, les erreurs partielles et le dialogue final. `bash -n` valide la syntaxe des deux blocs sans exécuter leurs commandes.

Le binaire déplacé seul, sans Python dans le PATH, valide les modules embarqués dont `interface.commandes_ssh`, le scan du site choisi, les trois exports Excel, l'erreur sur site inconnu, le blanchiment isolé puis un second scan, le démarrage Qt hors écran, la création d'une base absente et la préservation d'une base existante. Il valide aussi l'ajout des deux colonnes à une ancienne base synthétique sans altération des sites, ainsi que l'absence de `.ztxt` automatique en fin de scan. La recette attend le verrou du nouveau processus et la présence des colonnes pour contrôler son démarrage effectif. Les interactions des nouvelles fonctions sont validées sur les sources avec Qt hors écran ; les interactions de la fenêtre native du binaire ne sont pas automatisées. Aucun bloc SSH n'a été exécuté et aucune donnée utilisateur n'a servi aux tests. L'ancienne livraison est conservée dans `interface/build/archives/GhostRider-avant-recette-20261112.exe`.

**Recette du 11 novembre 2026 livrée.** Les cinq pages, les cartes cliquables et leur inventaire avant sélection, le nouveau chemin SQLite, les cases contrastées, la console compacte et le retrait des seules lignes des copies réussies sont intégrés dans `interface/dist/GhostRider.exe`. La suite complète valide 96 tests (94 réussis, 2 ignorés pour le privilège de liens symboliques) ; les 24 contrôles finaux passent après les derniers ajustements. Les cinq pages sont capturées à 100 %, 125 % et 150 %, aux largeurs 1600 et 850 pixels logiques, sans débordement horizontal. Les quatre scans et leurs reprises sont validés sur des données synthétiques sous le suffixe Diagnostics ; les règles de détection restent conservées.

Le binaire unique déplacé seul est validé sans Python dans le PATH : scan ciblé, exports, sources préservées, erreur sur site inconnu, blanchiment suivi d’un second scan contrôlé, démarrage Qt hors écran et création/préservation de la base. Les interactions des cinq pages sont vérifiées sur les sources avec Qt hors écran ; les interactions de la fenêtre native du binaire ne sont pas automatisées.

**Recette du 6 novembre 2026 livrée le 9 novembre 2026.** `interface/dist/GhostRider.exe` intègre les évolutions décrites dans [Diagnostics et blanchiment](#diagnostics-et-blanchiment), les textes et l’identité GhostRider / Version 1.0. La suite complète exécute 90 tests avec succès (88 réussis, 2 ignorés car la création de liens symboliques nécessite un privilège indisponible). Les tests de jonctions simulées passent. Les 47 tests ciblés, le dialogue réel Qt, les copies sur plusieurs pages et les captures à 100 % et 150 % valident la sélection, le remplacement atomique, les erreurs partielles et la réactivité.

L’annexe a été relue avant fabrication. Le binaire déplacé seul et sans Python dans le PATH valide les modules embarqués, le scan du site choisi, trois exports Excel, le site inconnu, les seuils 800/801, la préservation des sources et de la base existante, ainsi que la création d’une base absente. Un second scan binaire reconnaît le fichier de test copié au blanchiment. Aucun fichier ni blanchiment utilisateur réel n’a été utilisé. SHA-256 : `26e870f9ae3cc434913c172a856e62343d3f10627f1be47996c7f6d8bab16aa2`. L’ancien binaire est conservé sous `interface/build/archives/Zone fantôme-avant-recette-20261106.exe` ; `interface/dist/` contient uniquement GhostRider.exe.

Limite de cette livraison : le service de contrôle natif Windows est inaccessible (`native pipe`, erreur système 2). Les interactions sont validées sur les sources Qt ; le démarrage du Qt embarqué est validé hors écran. La fenêtre native du binaire n’a pas fait l’objet d’une recette interactive. Les récits ci-dessous concernent les livraisons historiques.

La recette initiale du 26 octobre 2026 a validé 49 tests, dont le parcours Qt d'enregistrement et d'exécution sur données synthétiques. Le `.exe`, déplacé seul avec Python retiré du `PATH` de recette, a lancé le site choisi, produit les exports Excel et signalé un identifiant inexistant. Son premier démarrage graphique sur un dossier de données vide a créé la base et les tables attendues.

Les captures des trois pages ont été vérifiées dans la recette Qt. Le contrôle interactif automatisé de la fenêtre du binaire n'a pas abouti, l'autorisation de l'outil ayant expiré. Aucun scan n'a été lancé sur les sites réels pour ces essais. Cette recette du binaire précède la simplification de `SYSTEME_CIBLE`.

Le chantier du 27 octobre 2026 a validé 52 tests, dont le parcours Qt d'enregistrement et d'exécution, le passage de deux colonnes à une colonne, les rappels des données enregistrées et l'affichage d'un site existant sans dossier renseigné. Les captures des trois pages ont été produites à 100 %, 125 % et 150 %, à largeurs 1600 et 850 pixels logiques, sans débordement horizontal. Le contrôle préalable de l'annexe n'a révélé aucune fonctionnalité de fond manquante dans les sources.

`interface/dist/Zone fantôme.exe`, fabriqué puis validé le 27 octobre 2026, intègre les deux changements de fond de l'annexe et les évolutions d'interface. La recette du binaire déplacé seul, avec Python retiré du `PATH`, valide le site désigné, le nom SQLite dans la console et le rapport, l'origine `interface`, les limites 800/801 caractères, les exports Excel, la conservation des entrées et l'erreur de site inconnu. Le démarrage du Qt embarqué hors écran valide la création de la base absente et la conservation à l'octet près d'une base configurée existante. Les essais n'ont utilisé que des données synthétiques.

Limite de cette recette : l'outil de contrôle Windows n'a pas pu se connecter à son service natif, y compris après réinitialisation. Les interactions de la fenêtre native du binaire n'ont donc pas été contrôlées ; le rendu et les parcours sont vérifiés sur les sources Qt, et le démarrage du Qt embarqué est vérifié hors écran.

La nouvelle recette utilisateur du 27 octobre 2026 est intégrée dans la livraison actuelle : raccord des bandes colorées aux arrondis, menu centré, version 1.0.0, textes et alignement de l'accueil, cartes enregistrées distinctes sans arborescence, proportions sélection/édition, listes modernisées et onglet Scan. La suite complète a validé 52 tests ; les 15 tests d'interface ont aussi été relancés avec succès après le dernier ajustement du rafraîchissement des cartes. Les trois pages et les listes ouvertes ont été capturées à 100 %, 125 % et 150 %, sans débordement horizontal aux largeurs 1600 et 850 pixels logiques.

Le binaire actuel a ensuite passé la recette déplacé seul avec Python retiré du `PATH` : scan du site choisi, trois exports Excel lisibles, nom du site, origine du rapport, seuil 800/801, conservation des fichiers et refus d'un site inconnu. Le Qt embarqué démarre hors écran, crée une base absente et préserve une base configurée existante à l'octet près. L'ancienne livraison est conservée dans `interface/build/archives/Zone fantôme-avant-recette-20261027.exe`. Le contrôle interactif Windows reste indisponible (même erreur de service natif) ; cette limite demeure pour la fenêtre native du nouveau binaire.

Les tests de validation sont conservés localement et ne font pas partie du dépôt.

La recette Qt requiert les dépendances de `interface/requirements.txt` et peut être lancée avec le Python de `interface/.buildenv`. Un script de validation local contrôle le binaire sur données synthétiques ; ne l'utiliser qu'après une fabrication que l'on souhaite valider.

**Recette du 28 octobre 2026 traitée et livrée.** Les trois pages affichent le stockage sous leur titre dans une police réduite et avec un espacement commun. Les deux bandeaux de l’accueil reprennent les textes demandés ; les actions affichent « Lancer le scan » et « Enregistrer la configuration ». Les libellés de champs sont rapprochés des champs et en italique, le titre des configurations enregistrées est grisé et abaissé. Le conteneur des listes ouvertes est sans cadre ni ombre native et découpé par un masque arrondi. Les noms courants des sorties sont uniformisés en ScanPur. Le moteur, le chargeur SQLite et le lanceur restent communs aux deux modes.

La suite complète valide **56 tests**, dont la sélection au clavier dans une liste ouverte et les scénarios de revue/quarantaine des quatre moteurs. Les captures des trois pages et listes ouvertes sont produites à 100 %, 125 % et 150 %, à largeurs 1600 et 850 pixels logiques, sans débordement horizontal ; leur rendu a été contrôlé.

La comparaison sur des copies isolées de `_Site de test`, de la référence Joomla 4.2.8 et du blanchiment commun aboutit aux **mêmes 7 fichiers à relire** pour ScanPur et ScanJoomla, contre respectivement 28 et 915 copies dans les analyses conservées du 27 octobre. Les 7 alertes restantes de ces analyses sont des indices de longueur à vérifier ; leur présence n’établit pas une infection. Les copies utilisateur et les deux anciens dossiers d’analyse n’ont pas été modifiés.

Le `.exe` unique a été fabriqué et validé le 28 octobre 2026, après lecture de l’annexe des changements en attente. Déplacé seul et sans Python dans le `PATH`, il valide le scan du site désigné, les trois exports Excel, le nom SQLite et l’origine `interface`, les seuils 800/801 et la catégorie faible sans quarantaine, ainsi que le refus d’un site inconnu. Le Qt embarqué hors écran crée une base absente et préserve une base existante à l’octet près. La précédente livraison est conservée dans `interface/build/archives/Zone fantôme-avant-recette-20261028.exe`.

Limite de la recette du 28 octobre : l'outil de contrôle Windows répond, mais l'autorisation de lancement pour contrôler la fenêtre native a expiré. Aucune fenêtre du nouveau binaire n’a été ouverte par cet essai. Le contrôle interactif de cette fenêtre n’est donc pas validé ; les parcours Qt, les captures, la sélection dans les listes et le démarrage du Qt embarqué hors écran le sont. L’empreinte de la base utilisateur est restée identique avant et après cet essai.

**Livraison du 30 octobre 2026.** La suite complète valide 64 tests : organisation et reprise des quatre scans, refus de jonctions réelles aux deux niveaux, lecture du classeur, changement de site, actualisation, cas absents/vides/invalides et refus d’accès simulé. La page Analyses affiche deux colonnes en lecture seule et les cartes Joomla, LimeSurvey et OwnCloud ; `interface/analyses.py` réutilise le chargeur SQLite commun et ouvre Excel avec `read_only=True`, sans sauvegarde ni évaluation de formule. Le modèle Qt fournit les chemins complets en infobulle. Captures vérifiées à 100 %, 125 % et 150 %, aux largeurs 1600 et 850 pixels logiques, sans débordement horizontal.

L’annexe des changements en attente a été relue avant fabrication. Le nouvel exécutable unique, déplacé seul avec Python retiré du `PATH`, valide le scan du site choisi, les trois exports Excel, les seuils 800/801, la priorité faible sans quarantaine, l’origine interface et le refus d’un site inconnu. Le Qt embarqué hors écran valide la création d’une base absente et la conservation à l’octet près d’une base existante. Les entrées sont préservées. L’ancienne livraison est conservée dans `interface/build/archives/Zone fantôme-avant-recette-20261030.exe`.

Limite du contrôle natif : le nouveau binaire a été ouvert avec une base synthétique distincte ; la capture n'a pas abouti, l'autorisation ayant expiré. Aucun contrôle interactif de cette fenêtre n’est donc certifié. Les tests Qt et les captures des sources, ainsi que le démarrage et les scans du binaire, sont validés. La fenêtre de recette a été fermée ; aucune base utilisateur réelle ni site réel n’a été utilisé.

**Livraison du 31 octobre 2026.** La page Analyses contient désormais les tableaux Rapport (Type, Catégorie, Chemin) et Gestion des fichiers suspects (Fichier suspect, Chemin destination blanchiment). `interface/analyses.py` lit les deux classeurs indépendamment en lecture seule ; une erreur de l’un ne masque pas l’autre. Le composant partagé `interface/tableaux.py` trie toutes les lignes avant pagination et limite chaque page à 10 lignes. L’ordre Excel est conservé au premier affichage et au changement de site ; le tri est conservé à l’actualisation, qui revient à la première page. Les textes de la recette sont intégrés.

La suite complète valide **67 tests**. Les 8 tests de consultation ont été relancés avec succès après le dernier ajustement du traitement des erreurs ; ils contrôlent aussi les textes exacts, les colonnes, les bornes 0/10/11 lignes, le tri global, les cellules vides et les doublons, la pagination indépendante et la conservation des fichiers. Les rendus des deux tableaux ont été contrôlés à 100 %, 125 % et 150 %, aux largeurs 1600 et 850 pixels logiques, sans débordement horizontal.

L’annexe des changements en attente a été relue avant fabrication. Le nouvel exécutable déplacé seul, sans Python dans le `PATH`, valide le scan du site choisi, les trois exports Excel, l’origine interface, les seuils 800/801, l’absence de quarantaine sur longueur seule et le refus d’un site inconnu. Le Qt embarqué hors écran initialise une base absente et préserve à l’octet près une base existante. Les sources analysées restent intactes. L’ancienne livraison est conservée dans `interface/build/archives/Zone fantôme-avant-recette-20261031.exe`.

Limite : les interactions de la fenêtre native du nouveau binaire ne sont pas certifiées ; le contrôle natif avait expiré lors de la recette précédente et n’a pas été réitéré. Les parcours et rendus Qt des sources ainsi que le démarrage du Qt embarqué sont validés sur données synthétiques uniquement.

## Joomla

Le scan de fichiers est `scans/ScanJoomla.py`. Il conserve son traitement propre et utilise `configs/ScanJoomla_Config.py`, partagé avec `scans/BDD/AnalyseBddJoomla.py`. Il n'utilise pas le moteur `sp_scan.py`.

### Comparaison des fichiers Joomla

`scans/ScanJoomla.py` suit la [chaîne comparative commune](#chaîne-comparative-des-scans-cms), avec les particularités suivantes :

- Les répertoires `images`, `cache`, `logs`, `tmp` de la racine et `cache`, `logs`, `tmp` sous `administrator` sortent de la comparaison. Cette exclusion n'est pas appliquée indistinctement à tous les dossiers homonymes du site.
- Les zones exclues sont examinées pour leur contenu suspect, sauf les zones `tmp` prévues pour vidage dans le script SSH. `cache` et `logs` ne sont pas vidés en bloc ; leurs fichiers signalés sont traités individuellement.
- `configuration.php` n'est pas considéré comme un ajout du seul fait de son absence dans la distribution saine. Il reste soumis à la recherche de contenu suspect et aux protections propres au nettoyage.
- Les fichiers de traduction bénéficient d'exceptions de motifs issues de `MOTIFS_EXCLUS_FICHIERS_LANGUE`. Les bibliothèques et les fichiers `.js`, `.html`, `.htm` sont exemptés du simple signal de longueur, sans désactiver toute détection.
- Les fichiers modifiés de la référence alimentent une liste de restauration. Les fichiers ajoutés avec alerte autre que longueur seule, les doublons retenus et les signaux forts hors comparaison alimentent les propositions de nettoyage individuelles. Un dossier absent de la référence reste une information à vérifier, sans quarantaine en bloc.

La standardisation des `.htaccess`, les permissions et les analyses complémentaires sont décrites dans l'[annexe des sorties](#sorties-et-scripts-générés). Les paragraphes suivants concernent l'analyse BDD, distincte de ce moteur de fichiers.

### Socle technique BDD partagé

Cette section vaut aussi pour LimeSurvey et OwnCloud. Les analyseurs utilisent `SQLAlchemy`, le pilote `MySQLdb` et une URL `mysql+mysqldb`, construite par `URL.create` pour traiter les caractères spéciaux des identifiants. Les dépendances déclarées sont `pandas`, `openpyxl`, `termcolor`, `tabulate`, `SQLAlchemy` et `mysqlclient` ; leur installation est décrite dans le [guide autonome](MODE_AUTONOME.md#préparer-les-analyses-bdd).

`modules/connexion_bdd.py` valide les paramètres, résout les chemins, prépare la connexion et le périmètre commun. `modules/audit_bdd.py` assure le masquage, la qualification des scripts externes et les exports d'audit avec couverture. Les motifs viennent de `modules/motifs_recherche.py` et l'export Excel sous-jacent de `modules/fonctions_generiques.py`.

L'adaptation a supprimé les dépendances à l'ancien lanceur, aux modules `_params` et à `_config`. Les règles métier sont dans les configurations, sans nouveau `regles_bdd.py`. Aucun projet voisin n'est requis à l'exécution.

Avant de toucher aux sorties, les analyseurs vérifient les paramètres, la destination, les règles de blocage, les dépendances, la connexion et la présence de la table `users` correspondant au préfixe. Ce dernier contrôle ne distingue pas deux bases de même schéma. Les nettoyages restent limités aux sorties de l'outil ; les noms `Rapport Analyse BDD - Joo/Ls/Oc.txt`, `SQL_0_…` et `Audit Comptes …` les distinguent des scans de fichiers.

La recherche générique prévalide les REGEXP sur le serveur. Les clés primaires sont découvertes, y compris composites ; sans clé primaire, une consultation est proposée plutôt qu'un `UPDATE` ciblé. Les audits examinent aussi les triggers, événements, routines et vues.

Les requêtes envoyées consultent les données et métadonnées. La connexion MySQL/MariaDB n'est toutefois pas verrouillée techniquement en lecture seule : ses capacités dépendent des droits du compte. Les corrections et blocages restent des fichiers SQL proposés, avec les précautions d'application du [guide autonome](MODE_AUTONOME.md#périmètre-et-résultats-bdd).

Les secrets reconnus sont masqués dans les restitutions, y compris les projections `__valeur` et les paramètres JSON. Le masquage ne modifie pas les données interrogées et ne garantit pas que tout secret arbitraire sera reconnu. Le domaine sert à qualifier les scripts externes Joomla ; les autres analyseurs le chargent sans l'exploiter de la même manière. Les accès ne sont pas récupérés automatiquement dans les fichiers PHP.

### Règles BDD configurables

| Paramètres | Utilisation |
|---|---|
| `DOMAINES_SCRIPTS_AUTORISES` | Domaines légitimes de scripts externes pour l'analyse HTML Joomla ; tuple vide par défaut |
| `BDD_TABLES_CHAMPS_SENSIBLES`, `BDD_MOTIFS_CHAMPS_SENSIBLES` | Recherches ciblées propres à l'application |
| `BDD_TABLES_FIGEES_TOTALEMENT`, `BDD_TABLES_FIGEES_INSERTION`, `BDD_TABLES_FIGEES_ECRITURE`, `BDD_TABLES_FIGEES_SUPPRESSION` | Règles des propositions de blocage par triggers |
| Variantes `_EXTRA` des listes de blocage | Tables à nom complet, sans ajout du préfixe du CMS |
| `BDD_COLONNES_CONFIGURATION_SENSIBLES`, `BDD_TABLES_EXCLUES` | Exceptions aux corrections proposées et au scan générique |
| `BDD_INACTIVITE_MOIS`, `BDD_LIMITE_JOURNAUX`, `BDD_LIMITE_JETONS` | Seuil d'inactivité et limites de certains audits et exports |
| `BDD_LONGUEUR_MAX_VALEUR_AFFICHEE`, `BDD_DELAI_CONNEXION` | Longueur des extraits et délai de connexion |
| `BDD_GROUPES_ADMIN` pour Joomla, `BDD_GROUPE_ADMIN` pour OwnCloud | Groupes privilégiés pris en compte |

Les listes `_EXTRA` emploient des noms de tables complets, sans ajout du préfixe du CMS. Les quatre niveaux de blocage et leurs variantes restent spécifiques à chaque configuration.

### Particularités Joomla

L'analyse ciblée porte sur les tables structurelles et de configuration, puis qualifie les scripts externes HTML. `params` et `attribs` bénéficient d'exceptions privilégiant la consultation au vidage proposé.

L'audit couvre les réinitialisations, connexions, comptes privilégiés et groupes, les journaux `action_logs`, les sessions privilégiées ainsi que les clés et jetons selon les tables présentes. La désactivation proposée utilise `users.block = 1`.

Les noms de groupes privilégiés viennent de `BDD_GROUPES_ADMIN` ; les groupes personnalisés peuvent nécessiter un réglage. Les tables propres à un site, hors Joomla, se déclarent dans les paramètres `BDD_TABLES_FIGEES_*_EXTRA` de sa configuration locale. L'anomalie de portée des variables locales dans les sessions privilégiées a été corrigée lors de l'adaptation.

### Limites et validation SQL

Les tests d'adaptation emploient les vrais analyseurs, générateurs SQL et exports sur un serveur SQL simulé. Ils contrôlent la centralisation des règles, la conservation des fonctions, l'absence de requêtes d'écriture envoyées, les erreurs avant nettoyage, le masquage, le périmètre et les lancements direct et par module.

Aucune connexion réelle n'a été ouverte pendant ce chantier. La validation du schéma et des droits réels reste à effectuer sur une base de test. Les contrôles ne certifient pas toutes les variantes Joomla, LimeSurvey et OwnCloud.

La recherche générique peut être coûteuse : nombreuses colonnes par motif et absence de limite globale de résultats. Les limites des journaux et de certains exports ne couvrent pas toute l'analyse. Des erreurs de requête sont signalées puis le traitement continue : consulter erreurs et couverture pour interpréter les résultats partiels.

Les droits de lecture et de visibilité des objets SQL conditionnent la couverture ; les droits d'appliquer des corrections ou de créer des triggers ne sont pas nécessaires à la génération des fichiers. La construction SQL et les REGEXP dépendent aussi du moteur, de sa version et de son mode SQL. Un autre moteur, un import de dump, un tunnel SSH ou des exigences TLS particulières demandent une préparation supplémentaire.

## LimeSurvey

Le moteur de fichiers `scans/ScanLimeSurvey.py` suit la [chaîne comparative commune](#chaîne-comparative-des-scans-cms). Le dossier `tmp` à la racine est exclu de la comparaison à la référence, puis parcouru par `scannerRepertoireExclu()` pour rechercher des alertes de contenu. `application/config/config.php` appartient aux fichiers protégés de la proposition de quarantaine.

`estCacheTwigCompileLimeSurvey()` reconnaît les fichiers PHP comportant ensemble `use Twig\Environment;`, `class __TwigTemplate_`, `function getSourceContext()` et `function checkSecurity()`. Cette reconnaissance neutralise seulement la règle de longueur : les recherches de motifs restent actives. Les `.htaccess` sont analysés avec `motifsHtaccess(domainSource)`, dont les règles ciblent l'exécution ou le détournement Apache, plutôt qu'avec les seuls motifs PHP génériques.

Les propositions individuelles de quarantaine regroupent les ajouts suspects, les signaux forts hors comparaison et les doublons, après exclusion de la longueur seule, du fichier protégé et des `.htaccess`. Les modifications par rapport à la référence alimentent la liste de restauration. Les scripts de standardisation et de permissions restent distincts de cette sélection : pour les `.htaccess`, la liste `REPERTOIRES_SANS_VERROU_HTACCESS` vaut `admin`, `assets`, `themes` ; les autres dossiers relèvent du gabarit de verrouillage selon les règles du générateur.

`scans/ScanLimeSurvey.py` et `scans/BDD/AnalyseBddLimeSurvey.py` utilisent `configs/ScanLimeSurvey_Config.py`. Le scan de fichiers conserve son moteur propre. L'analyse BDD réutilise le [socle partagé](#socle-technique-bdd-partagé), les [règles configurables](#règles-bdd-configurables) et les [limites SQL communes](#limites-et-validation-sql).

Les recherches ciblent les colonnes sensibles des utilisateurs, permissions et groupes. Les exceptions protègent notamment `attributes`, `permissions` et `settings`. Les audits couvrent l'activité, les modifications de fiche, les permissions superadmin, les groupes et les échecs de connexion. La désactivation proposée repose sur l'expiration du compte.

`modified` est utilisé comme approximation d'un changement de mot de passe. Certaines requêtes attendent des colonnes telles que `last_login`, `expires` et `read_p` ; leur présence dépend de la version analysée.

## OwnCloud

Le moteur de fichiers `scans/ScanOwnCloud.py` suit la [chaîne comparative commune](#chaîne-comparative-des-scans-cms). Il exclut le dossier racine `data` de la comparaison à la distribution saine, puis le parcourt avec `scannerRepertoireExclu()` : absence de référence pour les données utilisateur ne signifie donc pas absence de recherche de contenu suspect.

Dans cette passe, un fichier portant BACKDOOR et non protégé peut être retenu individuellement pour nettoyage ; les indices plus faibles restent consultables. Un sous-dossier utilisateur inconnu n'entraîne pas la quarantaine de son contenu entier. Les `.htaccess` avec une alerte autre que longueur seule rejoignent le traitement dédié. `config/config.php` reste protégé dans la sélection de quarantaine.

La logique d'ajouts suspects, de restauration des fichiers modifiés et de propagation SHA256 est celle décrite pour les scans comparatifs. Le moteur reconnaît notamment les segments `vendor` et `3rdparty` dans ses exceptions de bibliothèques. Pour la standardisation des `.htaccess`, `REPERTOIRES_SANS_VERROU_HTACCESS` reprend les répertoires officiels déclarés dans le moteur (`apps`, `core`, `ocs`, `ocs-provider`, `resources`, `themes`, `updater`, `settings`) ; `lib` et `3rdparty` ne figurent pas dans cette liste.

`scans/ScanOwnCloud.py` et `scans/BDD/AnalyseBddOwnCloud.py` utilisent `configs/ScanOwnCloud_Config.py`. Le scan de fichiers conserve son moteur propre. L'analyse BDD réutilise le [socle partagé](#socle-technique-bdd-partagé), les [règles configurables](#règles-bdd-configurables) et les [limites SQL communes](#limites-et-validation-sql).

Les recherches ciblent les préférences, noms affichés et comptes, selon les colonnes présentes. Les exceptions concernent notamment `configvalue`, `value`, `options` et `data`. Les audits couvrent l'activité web et les jetons, `authtoken`, le groupe `BDD_GROUPE_ADMIN`, les préférences de désactivation, les détails des administrateurs et les tentatives de force brute.

La désactivation proposée écrit dans `preferences` ; le script indique que `occ user:disable` est préférable. Les tables absentes sont ignorées lors de la génération des blocages.

L'activité des jetons est combinée aux connexions web, avec repli si `account` est absent. D'autres requêtes attendent encore des tables ou colonnes propres aux versions ciblées. L'anomalie de portée des variables locales dans la synthèse des échecs a été corrigée lors de l'adaptation.

## Base de connaissance

La page Sites utilise des listes figées dans `interface/ressources/base_connaissance.json`. Ce référentiel est embarqué par `interface/GhostRider.spec` avec les autres ressources dans le fichier unique `GhostRider.exe`. `interface/base_connaissance.py` le lit et l'indexe une seule fois par processus. Aucun accès à Access ni à Internet n'est nécessaire à l'exécution : supprimer le fichier Access après extraction ne gêne pas l'interface.

Les cinq listes du bloc Détails de Sites utilisent `interface/listes_recherche.py` : Outil, Version, Hébergeur, Formule et Accès SSH. Outil, Hébergeur et Accès SSH affichent « Non renseigné » lorsqu’ils sont vides. Version indique « Choisir un outil » si Outil est vide, sinon « Non renseignée ». Formule indique « Choisir un hébergeur » si Hébergeur est vide, sinon « Non renseignée ». Ces indications ne sont pas des propositions ni des valeurs enregistrées. Les listes ne comportent aucune action d’effacement, icône ou raccourci associé. Les valeurs techniques restent `Inconnu`, `Inconnue` ou `None`, et Accès SSH conserve `1`, `0` ou `None`.

Un clic dans le champ ou sur la flèche ouvre le même popup de `QCompleter`. Qt assure le filtrage par sous-chaîne insensible à la casse et la navigation entre les propositions. Le texte temporaire de recherche est indépendant de l’index validé : seule une sélection change la valeur enregistrable et actualise les versions ou formules dépendantes. Tabulation valide la proposition surlignée par le traitement standard d’Entrée du compléteur, ferme le popup puis déplace le focus une seule fois au champ suivant. Sans proposition active, elle conserve le choix précédent. Maj+Tabulation revient au champ précédent sans validation ; Échap et la sortie du champ abandonnent une recherche non validée. Une recherche sans correspondance affiche « Aucun résultat ». Les sélecteurs de sites et la pagination ne sont pas concernés.

Toutes les listes de l’interface héritent de `ListeDeroulante` (`interface/composants.py`). Liste fermée, la molette ne change jamais la valeur, même avec le focus, et fait défiler la page. Liste ouverte, elle fait défiler les propositions sans en choisir une. Le choix se fait par un clic ou au clavier.

Une valeur historique absente du référentiel est proposée uniquement pour le site qui la possède et peut être conservée. Charger un site restaure ses choix ; changer volontairement un parent remet son champ dépendant à « Non renseignée », même si l’ancienne valeur existe aussi dans la nouvelle liste.

### Outils web

L'extraction du 21 novembre 2026 contient **125 outils et 34 116 versions**. Outil reprend `outils.outil`, trié par nom ; Version utilise `outils_versions.version` avec `outils_versions.id_outil = outils.id`. Les numéros restent du texte, y compris les builds de LimeSurvey. Les versions sont triées par date de publication décroissante, toutes branches confondues, puis par composantes numériques décroissantes à date égale ; les dates absentes viennent à la fin, ordonnées par numéro. La graphie OwnCloud est normalisée pour les libellés.

Les choix sont enregistrés dans les colonnes existantes `sites.type` et `sites.version`. Les valeurs techniques non renseignées restent `Inconnu` et `Inconnue`. Les outils supplémentaires ne sélectionnent pas d'autres moteurs : l'interface lance toujours ScanPur.

### Hébergeurs

Le même relevé contient **20 hébergeurs et 101 formules**. Hébergeur reprend `hebergeurs.hebergeur` ; Formule, placé immédiatement dessous dans Détails, reprend `hebergeurs_formules.formule` avec `hebergeurs_formules.id_hebergeur = hebergeurs.id`. Les noms et les formules sont triés alphabétiquement. Les tarifs et autres caractéristiques de la source ne sont pas exposés par ces champs.

Les choix sont enregistrés comme textes dans `sites.hebergeur` et la nouvelle colonne nullable `sites.formule`, avec NULL pour non renseigné. Le catalogue n'est pas copié dans SQLite. Un appel existant à `enregistrer_site()` omettant Formule la conserve si l'hébergeur reste identique ; changer l'hébergeur sans fournir de formule la remet à NULL. Le stockage refuse une nouvelle formule incompatible avec son hébergeur et permet la conservation d'une association historique inchangée.

### Alimentation

`interface/preparer_base_connaissance.ps1` réalise une extraction volontaire en lecture seule avec le pilote Microsoft ACE OLE DB 16 installé sur la machine de préparation. Cette dépendance sert uniquement à l'extraction et n'est pas nécessaire sur la machine utilisant GhostRider. La source par défaut est `%LOCALAPPDATA%\GhostRider\Base des outils web et des hébergeurs.accdb` ; les paramètres `-Source` et `-Destination` permettent d'autres chemins.

```powershell
.\interface\preparer_base_connaissance.ps1
```

Le JSON contient les identifiants et relations, les noms, les versions, leurs branches et dates, ainsi que les métadonnées de provenance (nom et SHA-256 de la source, date UTC d'extraction et dates de relevé). Les descriptions générales des outils et hébergeurs sont conservées ; les détails tarifaires des formules et les liens de téléchargement des versions ne sont pas extraits. Les identifiants dupliqués, les relations orphelines, les valeurs dépendantes vides et les doublons par parent arrêtent l'extraction avant remplacement. Le lecteur Python vérifie également les noms, les identifiants et les relations au chargement.

Pour actualiser : fournir une nouvelle source Access, relancer l'extraction, comparer les effectifs et les valeurs, exécuter les validations puis fabriquer et valider un nouvel exécutable. Aucun rafraîchissement automatique ni lien dynamique n'existe entre les deux bases. Une actualisation des sources seule ne change pas les listes du `.exe` déjà distribué ; les modifications non intégrées sont consignées dans l'[annexe dédiée](#modifications-en-attente-de-fabrication).

## Annexes

### Organisation des sorties des scans

Les chemins sont adaptés dans les sources et dans l’exécutable du 30 octobre ; la cohabitation et les reprises ont été validées sur données synthétiques.

Les quatre scans de fichiers utilisent un dossier commun `ZONE_FANTOME / (nom du site local + ' - Diagnostics')`. Dans `modules/sp_scan.py`, `cheminRacineAnalyse` désigne ce dossier et `cheminAnalyse` son enfant `Scan fichiers`. Dans les trois moteurs CMS, `cheminRacineAnalyse` désigne le dossier commun et `cheminRacinePiratage` son enfant `Joomla`, `LimeSurvey` ou `OwnCloud`.

Toutes les sorties, y compris `_Pour IOC` et la liste des fichiers à restaurer, dépendent du sous-répertoire du moteur. Les caches gardent leurs noms et emplacements existants à la racine commune, avec les marqueurs de provenance des références saines. Leurs règles de validité et de recalcul restent inchangées. L’arborescence et la correspondance des noms sont présentées dans le [guide autonome](MODE_AUTONOME.md#organisation-des-résultats-et-des-caches).

`modules/chemins_analyses.py` vérifie le dossier commun et le sous-répertoire avant toute création ou nettoyage : parent attendu, absence de redirection par lien ou jonction et absence de fichier à la place d’un dossier. Les contrôles de non-chevauchement des entrées portent sur le dossier commun entier. Les anciens résultats à la racine ne sont ni déplacés ni nettoyés. L’archivage historique « Scan Pur » s’applique désormais au seul sous-répertoire ScanPur. Les analyses BDD suivent également ce renommage du dossier commun via `modules/connexion_bdd.py` ; leurs traitements SQL sont conservés.

### Qualification des alertes et copies

Depuis le chantier du 28 octobre 2026, `modules/qualification_alertes.py` fournit la catégorie `LIGNE LONGUE — À VÉRIFIER`, les priorités et la fusion des alertes. Les quatre moteurs conservent leurs formats de tuples et leurs règles propres. La fusion groupe par ligne **et catégorie** : un motif fort et une longueur seule sur la même ligne restent distingués. La priorité du fichier dépend de son motif le plus fort ; les catégories sont ordonnées BACKDOOR, SPAM SEO, CHAINE SUSPECTE, puis LIGNE LONGUE.

La longueur seule au-delà de 800 caractères reste consultable dans les rapports, copies et classeurs, sans cible SSH ni amorçage d’une corrélation SHA256. La détection distincte d’obfuscation PHP reste active. ScanPur exclut désormais aussi `.html` et `.htm` de la simple règle de longueur ; les exclusions des bibliothèques et caches sont conservées. Les scans avec référence gardent la restriction aux lignes ajoutées ou modifiées lorsque le diff est disponible.

Joomla, LimeSurvey et OwnCloud ne copient plus les répertoires entiers et ne les sélectionnent plus pour quarantaine sur le seul critère « absent de la référence + fichier signalé ». Les fonctions de copie, y compris aux points de contrôle, ne copient que les fichiers signalés. Le paramètre historique de répertoires est conservé pour compatibilité d’appel mais n’étend plus les copies. Dans les zones `data` OwnCloud, les fichiers suspects de sous-dossiers inconnus sont eux aussi retenus individuellement. Les vidages temporaires, la restauration des fichiers modifiés, les `.htaccess` et les permissions conservent leurs traitements distincts.

Depuis la version 1.7, les sorties portent le nom « Scan fichiers », dans le sous-répertoire `Scan fichiers`. Les sous-répertoires `ScanPur` et le cache des versions précédentes restent intacts, sans être recherchés : relancer le scan du site. Avant la préparation des nouvelles sorties, les noms historiques « Scan Pur » éventuellement présents dans le sous-répertoire courant sont déplacés sous `_Archives sorties Scan fichiers/<horodatage>`, sans perte de contenu. Les anciens résultats à la racine commune et les dossiers d’analyse renommés ne sont ni recherchés ni modifiés.

Les usages sont décrits dans la [lecture des résultats autonomes](MODE_AUTONOME.md#interpréter-les-alertes-et-copies-de-fichiers) et le [guide de l’interface](../README.md#retrouver-les-rapports-et-les-paramètres).

### Chaîne comparative des scans CMS

Cette annexe décrit les scans de fichiers Joomla, LimeSurvey et OwnCloud, indépendamment de leurs analyses SQL. Les moteurs sont propres à chaque CMS ; les utilitaires communs ne forment pas un moteur unique interchangeable.

1. **Préparation.** Les chemins sont résolus depuis la configuration autonome et la zone fantôme. Les entrées, leurs chevauchements et la destination sont contrôlés avant le renouvellement des sorties connues. Le site analysé et la référence doivent être distincts ; la référence doit contenir des fichiers exploitables.
2. **Indexation saine.** `indexerArborescence()` construit un dictionnaire chemin relatif → empreinte et un ensemble de répertoires, en appliquant les exclusions du CMS. L'index peut être réutilisé selon le [contrat de provenance](#index-de-la-référence-saine).
3. **Parcours de la copie.** Une empreinte est obtenue pour chaque fichier du périmètre comparé. Le blanchiment est vérifié avant qualification : un fichier blanchi reste compté dans l'inventaire, mais ne produit pas d'alerte comparative. Sans blanchiment, l'absence du chemin dans la référence signifie AJOUTÉ, une empreinte différente signifie MODIFIÉ, une empreinte identique écarte cette recherche de motifs comparative. Une référence déjà compromise constitue donc une limite de cette méthode.
4. **Analyse des différences.** Pour un fichier modifié, `lignesModifieesDiff()` utilise `difflib.SequenceMatcher(..., autojunk=False)` et retient les numéros de lignes ajoutées ou remplacées dans la copie analysée. Les contrôles de motifs concernés se limitent à ces lignes ; les contrôles du nom ou du format restent distincts. Si la lecture du diff échoue, `None` fait revenir à une recherche sans restriction de lignes. Les contenus sont lus en UTF-8 avec erreurs ignorées, sans exécution ni décodage dynamique du PHP.
5. **Qualification.** Les motifs et catégories alimentent rapports et copies de relecture. Un ajout ou une modification sans alerte n'est pas automatiquement une cible de nettoyage. Les lignes longues utilisent le seuil de 800 caractères ; la recherche ordinaire des motifs s'arrête à 5 000 caractères par ligne, avec un contrôle séparé d'obfuscation PHP longue. Les fichiers non reconnus comme code dépassant 5 000 000 octets ne subissent pas cette inspection de contenu ; les extensions de code ne sont pas exclues pour cette seule raison.
6. **Zones hors comparaison.** Les zones dynamiques suivent la passe spécifique du CMS, avec les exceptions précisées dans sa section. Elles peuvent produire des alertes sans statut ajouté/modifié fiable. Les copies ne s'étendent pas au dossier entier.
7. **Corrélation et bilan.** Les moteurs recherchent les doublons par SHA256 à partir des suspects retenus d'au moins 200 octets. Dans LimeSurvey et OwnCloud, les graines comprennent les ajouts/modifications avec alerte autre que longueur seule et les signaux forts hors comparaison : ce critère est plus large que le seul BACKDOOR/SPAM SEO de ScanPur. Joomla réunit également plusieurs ensembles de fichiers signalés avant de retirer la longueur seule. Les manquants sont calculés par différence des inventaires, puis les rapports, listes et scripts sont finalisés.

Les rapports complets distinguent les ajouts/modifications sans alerte et les manquants. Un taux de fichiers manquants supérieur au seuil de 5 % déclenche un avertissement sur l'adéquation de la référence ; il n'identifie pas à lui seul la bonne version du CMS. La « fenêtre de compromission » est calculée à partir des dates de modification des fichiers retenus par le moteur : c'est une restitution chronologique des métadonnées locales, pas une datation certaine de l'intrusion.

### Caches et blanchiment du moteur

#### Cache des empreintes du site analysé

Un cache mémorise des SHA256, pas des verdicts d'analyse. Les clés sont les chemins relatifs ; chaque moteur conserve son propre fichier à la racine commune d'analyse. Une alerte ne disparaît donc pas du seul fait qu'une empreinte est reprise du cache.

| Moteur | Conditions de réutilisation d'une empreinte |
|---|---|
| ScanPur, `calculerHachageFichierAvecCache()` | Entrée structurée et SHA256 hexadécimal valide ; version, chemin du site, taille, `mtime_ns`, `ctime_ns` et signature rapide identiques. |
| Joomla, LimeSurvey, OwnCloud, `EmpreinteEnCache()` | SHA256 valide ; identité locale compatible (version, racine, CMS, date de création si disponible et `ctime_ns`), taille, `mtime_ns` et signature rapide identiques. |

`SignatureRapide()` échantillonne le début, le milieu et la fin du fichier avec des blocs de 4 096 octets. Ce contrôle réduit les recalculs mais ne prouve pas l'identité de tous les octets : une modification délibérée hors échantillons peut échapper à la signature si les autres critères restent compatibles. Supprimer le cache impose le calcul complet des empreintes rencontrées à la prochaine exécution.

L'état du fichier est vérifié autour du calcul. L'utilitaire CMS refuse une entrée dont la taille ou `mtime_ns` change pendant la lecture ; ScanPur ne publie pas l'entrée si taille, `mtime_ns` ou `ctime_ns` change, mais peut encore rendre la valeur calculée à l'appelant. Ces contrôles ne fournissent pas un instantané transactionnel du site : analyser une copie stable reste nécessaire pour obtenir un ensemble cohérent.

Les caches pirates sont enregistrés via `EcrireJsonAtomique()` : écriture d'un temporaire dans le même dossier, puis remplacement de la destination. Des sauvegardes intermédiaires ont lieu tous les 5 000 appels comptabilisés ; elles peuvent fusionner ancien et nouveau dictionnaires. La publication finale utilise le nouveau seul, retirant les entrées non retenues pendant cette exécution. Une interruption avant cette publication peut donc laisser des entrées anciennes, qui restent soumises aux contrôles de validité lors de la relance. Les compteurs de reprise, recalcul et refus expliquent l'utilisation du cache, sans constituer une mesure de couverture des règles de détection.

#### Index de la référence saine

`PreparerCacheSain()` associe à l'index un fichier `.provenance.json` contenant une version, la racine résolue et un inventaire léger : nombre de fichiers, total d'octets et `mtime_ns` maximal. Cet inventaire refuse les liens et jonctions détectés. Un marqueur absent, invalide ou différent invalide l'index précédent.

Avant reconstruction, le marqueur est retiré ; `PublierCacheSain()` ne le republie que si l'inventaire final correspond à celui du début. À l'intérieur d'un index accepté, les moteurs reprennent une empreinte saine selon la taille et la date `mtime` enregistrées. Ce contrat est moins strict que celui du cache pirate : l'inventaire n'est pas une empreinte cryptographique de l'arborescence complète et ne garantit pas la détection d'une altération conservant les métadonnées utiles.

`FORCER_REINDEXATION_SAINE = True`, dans chacun des moteurs CMS, ignore les empreintes de l'index existant. L'index sain n'utilise pas partout la publication atomique des caches pirates ; l'absence de marqueur valide conduit à sa reconstruction lors de la relance.

#### Blanchiment par contenu

Les quatre moteurs calculent un ensemble de SHA256 à partir du contenu des fichiers présents dans le répertoire de blanchiment configuré. Le nom et le chemin relatif du fichier blanchi ne sont pas les critères de reconnaissance. Deux sites ou moteurs utilisant ce même répertoire bénéficient donc de la même reconnaissance pour des contenus strictement identiques ; des répertoires configurés différemment ne partagent pas cet ensemble automatiquement.

Dans ScanPur, la correspondance est vérifiée après construction des alertes du fichier ; dans la comparaison CMS, elle intervient avant l'attribution et l'analyse du statut. Les recherches de doublons et les analyses complémentaires tiennent également compte des empreintes blanchies. Un contenu modifié a normalement un autre SHA256 et ne reste pas blanchi du seul fait que son nom est conservé ; la limite de réutilisation des empreintes en cache décrite ci-dessus demeure applicable.

Le scan ne remplit pas ce répertoire par décision automatique. La copie depuis l'interface est un traitement distinct, décrit dans [Diagnostics et blanchiment](#diagnostics-et-blanchiment). Les commandes exportées dans les classeurs viennent de `commandeBlanchimentFichier()` et ne sont pas exécutées par le moteur ; en cas de collision, elles numérotent toujours la destination. La copie confirmée de l'interface fait de même, sauf si le même contenu est déjà blanchi : aucun doublon n'est alors créé.

### Sorties et scripts générés

#### Contrats des sorties

Les destinations sont décrites dans l'[organisation des sorties](#organisation-des-sorties-des-scans). Les noms CMS emploient les suffixes `Joo`, `Ls`, `Oc`. Chaque relance renouvelle les sorties connues de son moteur ; l'existence d'un fichier résiduel après erreur ne suffit pas à l'attribuer à une exécution terminée.

| Sortie | Contenu et condition de production |
|---|---|
| Rapport TXT ScanPur | Contexte, détails d'alertes, illisibles et bilan. Des versions intermédiaires précèdent le rapport final. |
| Rapports TXT CMS | Rapport réduit orienté alertes et rapport complet comprenant aussi les différences sans alerte, manquants, chronologie et statistiques. |
| Rapport Excel | Lignes de type, catégorie, chemin et détail. ScanPur ne le crée pas sans ligne de données ; les CMS vérifient la présence d'un résultat utile, incluant notamment illisibles et manquants, avant de le conserver. |
| Copies en arborescence | Copies des fichiers signalés, y compris des indices faibles, avec leurs chemins relatifs. C'est la représentation complète à privilégier pour identifier un fichier. |
| Copies « Cumul » | Même objectif de relecture, à plat. Des noms identiques peuvent s'écraser ; ScanPur produit `_DOUBLONS.txt` pour signaler ces collisions. Ce dossier ne remplace pas l'arborescence. |
| Classeur de gestion | Inventaire des fichiers effectivement présents dans les copies arborescentes, destination et commande de blanchiment. Il n'est pas créé sans fichier à gérer ; une copie échouée peut donc réduire cet inventaire par rapport aux alertes. |
| Liste à restaurer CMS | `Fichiers Modifiés À Restaurer.txt` recense les modifications par rapport à la référence. Le scan n'effectue pas lui-même la restauration. |
| IOC ScanPur | Sous `_Pour IOC`, exports Excel et JSON avec chemin, SHA256, catégories, date, taille et origine de détection ; une restitution de doublons complète ces données. Ces empreintes incluent des indices faibles et ne sont pas toutes des indicateurs malveillants confirmés. |
| Compléments CMS | JSON et Excel distincts sous `_Pour IOC`, avec indices, empreintes et erreurs de lecture éventuelles ; voir la section suivante. |
| Scripts SSH | Propositions de quarantaine, correction des `.htaccess` et, pour les CMS, permissions. Leur génération n'entraîne aucune connexion ni exécution distante. |

`exporterExcelMisEnForme()` centralise les exports : noms d'onglets nettoyés, limités à 31 caractères et rendus uniques, en-tête figée, filtres et largeur plafonnée. Les textes commençant par `=`, `+`, `-`, `@` sont préfixés pour éviter leur interprétation comme formules. Cette présentation concerne les fichiers Excel ; la pagination de l'interface est gérée séparément par `interface/tableaux.py`.

#### Analyses complémentaires des CMS

Les trois moteurs CMS appellent en fin de traitement `AnalyserComplements()` de `modules/analyses_complementaires.py`, activé par `ANALYSES_COMPLEMENTAIRES = True` dans les sources. ScanPur possède ses propres contrôles d'entropie, de dates et d'archives ; il n'appelle pas cette passe commune.

La passe commune parcourt les fichiers et lit leur en-tête ainsi qu'au maximum 300 000 octets de contenu. Elle recherche des signatures ZIP/GZIP sous une extension inattendue, des tokens d'au moins 160 caractères d'entropie au moins 4,5 bits/caractère dans les fichiers `.php`, `.phtml`, `.js` hors segments de bibliothèques/caches reconnus, et un écart d'au moins 30 jours à la médiane des dates d'un dossier comptant au moins cinq fichiers. Les seuils diffèrent donc de ceux du moteur ScanPur.

Un fichier est exporté s'il porte un de ces indices ou appartient à la liste de suspects transmise par le moteur, sauf correspondance avec le blanchiment. Les champs JSON sont `chemin`, `sha256`, `indices`, `origine`, `taille`, `modification` ; `erreurs` reçoit les échecs de lecture capturés. Les sorties sont nommées `Analyse complémentaire - <identifiant CMS>.json/.xlsx` et ne sont créées que s'il existe un résultat ou une erreur. Les identifiants techniques sont ceux des appels du code, en minuscules.

Cette passe ne modifie pas les listes de quarantaine déjà constituées. Une origine « complément sans décision de nettoyage » désigne précisément un indice additionnel, pas une nouvelle décision du moteur principal.

#### Scripts SSH et décisions de nettoyage

Les scripts Bash sont écrits localement. Le mode de simulation est celui par défaut ; l'application réelle des opérations nécessite `--executer` et la confirmation demandée par le script. Le scan Python ne lance pas ces scripts. Les opérations de quarantaine déplacent les cibles dans un dossier horodaté sous le répertoire personnel distant et journalisent leur traitement.

ScanPur ne génère plus `Scan fichiers - Nettoyage.ztxt` ni `ScanPur_NettoyageHtaccess.sh` en fin de scan, dans les deux modes. Le renouvellement des sorties connues reste inchangé. Le bouton de Nettoyages produit seul le `.ztxt` avec les cibles cochées admissibles. Le gabarit et le nom du dossier de quarantaine sont décrits dans [Diagnostics et blanchiment](#diagnostics-et-blanchiment). Le retrait des appels automatiques ne modifie ni les détections ni les exports. Protection est désactivée dans cette version ; sa future production sera définie séparément.

Les CMS dérivent leur chemin distant de `DOMAINE_SITE` sous `sites/`. La suite comporte `SSH_1_Nettoyage…`, `SSH_2_Htaccess…`, `SSH_3_Chmod…` :

- Le premier script traite les cibles individuelles retenues par le moteur ; Joomla y ajoute le vidage des zones temporaires prévues. Ce vidage est distinct de la règle interdisant de mettre un dossier en quarantaine au seul motif de son absence de la référence.
- Le deuxième standardise les `.htaccess` hors racine, avec sauvegarde préalable, selon des gabarits et listes de répertoires propres au CMS. Son périmètre dépasse les seuls fichiers ayant déclenché une alerte. Le `.htaccess` racine reste réservé à la comparaison manuelle.
- Le troisième propose le verrouillage des répertoires concernés en `555` et de leurs fichiers directs en `444`, avec des exceptions pour les zones dynamiques selon les listes du moteur. Il s'applique après les autres opérations ; il n'est pas une conséquence automatique de chaque alerte de fichier.

La standardisation CMS ne remplace pas systématiquement la configuration de l'éditeur par un gabarit : elle charge les `.htaccess` sains en octets et conserve ce contenu lorsque la règle le prévoit. Dans les zones inscriptibles, elle peut lui ajouter un verrouillage ; certains répertoires imposent un refus total prioritaire. Un répertoire absent de la référence reçoit une protection restrictive. Pour les autres, les listes de répertoires et les motifs de segments déterminent le gabarit. La génération tient compte de l'héritage Apache pour éviter les écritures redondantes et ne pas affaiblir un `.htaccess` sain hérité. Les règles de refus total et de protection des zones dynamiques restent propres à chaque CMS ; elles doivent être examinées dans `genererScriptSSHHtaccessStandard()` pour une modification de ces traitements.

Tous les modèles de refus d'accès contiennent les deux syntaxes d'Apache : `Require all denied` si `mod_authz_core` est chargé (2.4), sinon `Order` et `Deny` (2.2). Depuis le 28 décembre 2026, c'est aussi le cas des modèles de verrouillage et d'anti-fingerprinting de Joomla : auparavant, ils donnaient une erreur 500 sur un Apache 2.4 sans `mod_access_compat`. Un `SSH_2_HtaccessJoo.sh` plus ancien est à produire de nouveau. Limite : `Require` demande l'autorisation `AuthConfig` dans `AllowOverride` ; un serveur qui la refuse répond aussi par une erreur 500.

Les listes officielles et motifs de verrouillage sont définis dans les moteurs, pas découverts par une connexion au serveur. Les rappels de version PHP ou de structure présents dans les sources ne constituent pas une certification de compatibilité de toutes les versions des CMS.

### Erreurs, interruptions et limites

Les contrôles de chemins empêchent le nettoyage des entrées par chevauchement avec les sorties et refusent les redirections détectées aux destinations d'analyse. L'inventaire sain, les copies de blanchiment et les parcours ordinaires n'appliquent toutefois pas tous exactement les mêmes contrôles : la protection des destinations ne vaut pas garantie générale d'absence de tout lien suivi lors de chaque lecture.

Un échec de suppression d'une sortie connue est signalé et peut arrêter la préparation. `SupprimerSortie()` protège le blanchiment fourni et ses parents/descendants, retente certaines suppressions après adaptation des droits, puis rend un échec. Une succession de suppressions n'est pas transactionnelle : un arrêt en préparation peut survenir après suppression de certaines sorties précédentes.

Les moteurs peuvent continuer après des erreurs individuelles. Les CMS retentent certaines lectures d'empreinte avant de classer un fichier illisible. Plusieurs fonctions de lecture de contenu renvoient simplement une liste vide en cas d'échec ; certaines copies de suspects interceptent aussi les exceptions sans les répercuter dans un bilan complet. **L'absence d'alerte et une fin normale ne prouvent donc pas que chaque fichier a été lu, copié et exporté avec succès.** Un code de sortie nul n'est pas une attestation de couverture totale ; consulter les messages, les illisibles et les sorties effectivement produites. Les analyses BDD ont leurs propres limites de couverture dans [Limites et validation SQL](#limites-et-validation-sql).

Les points de contrôle et copies progressives réduisent la perte de résultats en cours de traitement. Ils ne forment pas un mécanisme de reprise à la dernière étape : après interruption, une nouvelle exécution recommence le parcours, renouvelle les sorties connues et réutilise seulement les caches encore valides. Une interruption avant finalisation peut laisser rapports partiels, copies incomplètes et absence des scripts ou IOC finaux. Les écritures atomiques des caches pirates et du blanchiment de l'interface ne rendent pas atomique l'ensemble d'une analyse.

Le verrou `QLockFile` du lanceur empêche plusieurs interfaces sur le même emplacement de données. Les états de l'interface rendent scan et blanchiment mutuellement exclusifs. Ces protections ne verrouillent pas globalement les lancements autonomes externes : deux exécutions du même moteur sur la même destination peuvent se gêner. Les dictionnaires et listes globaux des moteurs sont conçus pour le lancement courant dans un processus dédié, pas pour des analyses concurrentes dans un même interpréteur.

Les validations historiques ci-dessus attestent les scénarios testés sur données isolées ; elles ne couvrent pas toutes les versions de CMS, tous les systèmes de fichiers ni toutes les formes de code hostile. Les compléments techniques ajoutés ici décrivent les sources consultées le 11 novembre 2026 et ne constituent pas une nouvelle campagne de tests ni une nouvelle fabrication.

**15 novembre 2026 — fabrication et validation livrées.** `interface/dist/GhostRider.exe` intègre la sortie unique de mise en quarantaine `ScanPur - Nettoyage.ztxt` dans les deux modes, l'enveloppe Bash commune à `modules/sp_scan.py` et `interface/commandes_ssh.py`, ainsi que le retrait de l'ancien `.sh` au renouvellement des résultats. La correction des `.htaccess` reste inchangée. Validation des sources : 106 tests, 104 réussis et 2 ignorés pour les privilèges de liens symboliques, puis 3 contrôles ciblés réussis. Le binaire déplacé seul, sans Python dans le PATH, valide le scan du site choisi, le `.ztxt` et sa confirmation interactive, le retrait d'une ancienne sortie synthétique `.sh`, les exports Excel, la préservation des sources et de la base existante, le blanchiment isolé suivi d'un second scan, l'erreur sur site inconnu, le démarrage Qt hors écran, la création d'une base absente et l'évolution additive d'un ancien schéma. Aucune commande de nettoyage SSH n'a été exécutée. Les interactions de la fenêtre native du binaire ne sont pas automatisées.

### Modifications en attente de fabrication

**29 décembre 2026 — version 1.7.1, Scan BDD n'est plus « en test ». Les deux exécutables sont fabriqués depuis le commit `83e9e73`, commun à `dev` et `master`, et contrôlés. En attente de l'essai de l'utilisateur et du test complet de l'interface.** `GhostRider.exe` 1.7.1 contient aussi toutes les entrées ci-dessous, y compris celles notées « en attente de fabrication dans `GhostRider.exe` ». `master` est fusionnée en local et rien n'est publié. SHA-256 de `GhostRider.exe` : `05f4888a18f7f4af97caa4fc4353f9ee633aab00b936b73e9787798ea8b26cf1` ; de `GhostRider-Dev.exe` : `da74187b29c34a05c47602578163a9cf9c59f6f787517f9db71c33b3c894d656`. La page est validée par l'utilisateur. Protection reste en test.

- `interface/__init__.py`, `interface/fenetre.py` et `interface/ressources/langues/en.json` : la page s'appelle « Scan BDD », « DB scan » en anglais. Retirée de `PAGES_EN_TEST`, elle fait partie de `GhostRider.exe`, avec les bases de données et les domaines dans Sites et les résultats de la base dans Diagnostics. « Domaine du site » y est donc obligatoire.
- `interface/__init__.py` : version 1.7.1, et 1.7.1.0 dans les propriétés Windows.
- `interface/GhostRider.spec` : pilotes des bases embarqués dans toute édition qui contient Scan BDD.
- `ressources/tests/test_interface_1.py` : même contrôle de Scan BDD pour les deux éditions, avec le nouveau nom. Il ne reconnaît donc plus la sixième fabrication de `GhostRider-Dev.exe`.

Validation des sources : 458 tests pour chaque édition, sans échec. Lors d'un passage de l'édition stable, Python s'est arrêté anormalement à la fermeture d'un fichier dont les 4 tests avaient réussi, défaut intermittent déjà connu ; neuf nouveaux passages de ce fichier, puis un passage complet de l'édition stable, ont réussi.

Validation de chaque exécutable : version, profil et pilotes embarqués ; 122 tests avec les modules extraits de l'exécutable ; scan et exports de l'exécutable déplacé seul ; menu et changement de langue dans la fenêtre Windows.

**29 décembre 2026 — retours de l'essai sur un vrai site, intégrés à la sixième fabrication de `GhostRider-Dev.exe` 1.7, validée par l'utilisateur le même jour. En attente de fabrication dans `GhostRider.exe`.** SHA-256 : `26c1377135f9fbd2241d8dd08e89be963abeb743c90c98f0777f9792e8d053f3`.

- `modules/sp_avancement.py` (nouveau), `modules/sp_scan.py` et `scans/ScanPur.py` : avancement, arrêt demandé par l'interface et marque « Incomplet ».
- `modules/analyses_complementaires.py` et `modules/sp_scan.py` : [détection des gestionnaires de fichiers](#détection-et-décisions-scanpur). Un scan peut donc signaler des fichiers nouveaux.
- `interface/avancement.py` et `interface/veille.py` (nouveaux), `lanceur.py`, `composants.py` et `fenetre.py` : [encart orange, temps restant, arrêt et consultation des autres sites](#diagnostics-et-blanchiment) pendant un scan ; site analysé affiché à la fin.
- `interface/tableaux.py`, `analyses.py` et `blanchiment.py` : groupes, filtres et retrait plus rapide des lignes voisines du classeur de gestion.
- `interface/fenetre.py`, `scan_bdd.py`, `recherche_bdd.py` : page Diagnostics unique et [Scan BDD en deux étapes](#scan-bdd-de-linterface), pour `dev` seulement.
- `interface/acces_site.py` (nouveau) et `bases_donnees.py` : bouton « Lire les accès du site », pour `dev` seulement.
- `interface/ressources/langues/en.json` : traductions correspondantes.
- `ressources/tests/test_interface_1.py` : nouveaux libellés de Scan BDD et résultats lus dans Diagnostics. Il n'a pas encore été lancé en entier sur la sixième fabrication.

Validation des sources : 458 tests pour chaque édition, sans échec, dont 23 nouveaux. Scan d'un Joomla 4.2.8 avec et sans suivi de l'avancement : résultats identiques. Scan d'un site piraté : un seul fichier de plus signalé, le gestionnaire de fichiers attendu. Rendu des pages contrôlé en français sur des données fictives.

Validation de l'exécutable : version, profil et pilotes embarqués ; 142 tests avec les modules extraits de l'exécutable, dont 4 ignorés ; scan et exports de l'exécutable déplacé seul ; arrêt d'un scan en cours, marqué « Incomplet », puis second scan complet ; gestionnaire de fichiers fictif signalé ; menu et changement de langue dans la fenêtre Windows. Restent à essayer : la veille de Windows, les lecteurs d'écran et le test complet de l'interface.

**29 décembre 2026 — molette sur les listes déroulantes, intégrée à la sixième fabrication de `GhostRider-Dev.exe` 1.7, validée par l'utilisateur le même jour. En attente de fabrication dans `GhostRider.exe`.** Même exécutable que l'entrée précédente.

- `interface/composants.py` : la protection contre la molette, limitée jusque-là au choix de la langue, passe dans `ListeDeroulante`, classe de toutes les listes. La molette ne change plus la valeur d'une liste fermée et fait défiler la page. `ChoixLangue`, devenue inutile, est retirée.
- `interface/fenetre.py` : le choix de la langue utilise la classe commune.

Validation des sources : 435 tests pour chaque édition, sans échec, dont 6 nouveaux sur toutes les listes de la fenêtre et de l'ajout d'une base. Trois de ces tests échouent avec l'ancien code, comme attendu.

**28 décembre 2026 — code caché dans les bases, intégré à la cinquième fabrication de `GhostRider-Dev.exe` 1.7, le même jour. En attente de l'essai de l'utilisateur, puis de fabrication dans `GhostRider.exe`.** Sans effet visible dans `GhostRider.exe`, où la page Scan BDD n'existe pas. SHA-256 : `86c3c278e51c9b72ced66694be2226a64a902a8e5a3401c12af26a3b76465580`.

- `interface/code_bdd.py` (nouveau), `recherche_bdd.py`, `scan_bdd.py` et `modules/motifs_recherche.py` : [lecture du code de la base](#scan-bdd-de-linterface), signes propres au SQL, droits et couverture.
- `interface/fenetre.py` : tableau « Code de la base » et phrase ajoutée à « Grands principes » dans Scan BDD.
- `interface/ressources/langues/en.json` : traductions correspondantes.

Validation des sources : 429 tests pour chaque édition, sans échec ; essais sur MySQL 8.0, MariaDB 11.2 et PostgreSQL 16, sur des serveurs temporaires et des données fictives, bases identiques avant et après ; affichage contrôlé en français et en anglais, dans une grande et une petite fenêtre. Pendant la fabrication, les 429 tests ont été relancés pour chaque édition : Python s'est arrêté une fois anormalement à la fermeture d'un fichier dont les 5 tests avaient réussi, défaut intermittent déjà connu ; neuf nouveaux passages de ce fichier ont réussi.

Validation de l'exécutable : version, profil et pilotes embarqués ; 99 tests avec les modules extraits de l'exécutable, dont un ignoré ; scan et exports de l'exécutable déplacé seul ; menu et changement de langue dans la fenêtre Windows. La lecture du code n'a pas encore été essayée depuis l'exécutable sur une vraie base.

**28 décembre 2026 — corrections de la version 1.7, intégrées à la quatrième fabrication de `GhostRider-Dev.exe` 1.7, validée par l'utilisateur le même jour. En attente de fabrication dans `GhostRider.exe`.** Elles viennent du test complet filmé de la troisième fabrication, réussi le même jour. `GhostRider.exe` ne les contient pas. SHA-256 : `4640d3e7df6007c92b937dfd11336a7979660e162211e57871818505fd754b54`.

- `interface/recherche_bdd.py` : force « Faible » et explication pour les adresses notées par Joomla, colonne « Explication », lecture des classeurs antérieurs.
- `interface/fragments_bdd.py` : mots des filtres antispam ignorés.
- `interface/tableaux.py` et `fenetre.py` : extraits sur trois lignes au plus, sans défilement horizontal en plein écran.
- `interface/fenetre.py` : Scan BDD dans l'encart Parcours de `GhostRider-Dev`, et bouton « Produire le script de nettoyage » grisé quand il est désactivé, dans les deux éditions.
- `interface/ressources/langues/en.json` : traductions correspondantes.

Validation : 409 tests pour chaque édition, sans échec ; version, profil et pilotes embarqués ; 97 tests avec les modules extraits de l'exécutable, dont un ignoré ; scan et exports de l'exécutable déplacé seul ; menu et changement de langue dans la fenêtre Windows. Recherche rejouée avec l'exécutable sur la base de test : les 13 contenus fictifs sont trouvés, et les autres alertes passent de 45 à 42. L'essai de l'utilisateur est validé.

**27 décembre 2026 — version 1.7, `GhostRider-Dev.exe` fabriqué et validé le 28 décembre 2026. En attente de fabrication dans `GhostRider.exe`.** La version 1.6.1, fabriquée la veille et jamais publiée, y est reprise. `GhostRider.exe` reste en 1.6 et n'intègre pas ces modifications.

`GhostRider-Dev.exe` 1.7 a été fabriqué une troisième fois le 28 décembre 2026, avec tous les lots ci-dessous. SHA-256 : `446f3d6be0acb1f10df93f0a615cb5fa454b4bea38a35be9a8dde96d008f29ee`. Cet exécutable est remplacé par la quatrième fabrication. Validation : 392 tests pour chaque édition, sans échec ; version, profil et pilotes embarqués ; 97 tests avec les modules extraits de l'exécutable, dont trois ignorés ; scan, exports et évolution d'une ancienne base avec l'exécutable déplacé seul ; menu et changement de langue dans la fenêtre Windows. La version 1.6 lit et modifie toujours une base enrichie par la 1.7, sans perdre les domaines. Le test complet du 28 décembre a réussi, avec un blanchiment et la recherche de contenus suspects sur une grosse base. Reste à faire : l'essai sur une vraie base PostgreSQL.

**Premier lot : noms, page Sites et scan BDD.**

- `interface/__init__.py` et `interface/fenetre.py` : « Scan » devient « Scan fichiers », « Analyse BDD (en test) » devient « Scan BDD (en test) » et passe juste en dessous. Les pages sont désignées par un identifiant.
- `interface/fenetre.py` : encart Grands principes dans Scan BDD (en test).
- `interface/bases_donnees.py`, `secrets_windows.py` et `scan_bdd.py` (nouveaux), `fenetre.py`, `stockage.py`, `tableaux.py` et `composants.py` : [Scan BDD](#scan-bdd-de-linterface) fonctionnel et bases de données d'un site, dans l'édition `dev`. La table SQLite `bases_donnees` est ajoutée sans modifier les autres.
- `interface/GhostRider.spec` et `requirements.txt` : pilotes `mysqlclient` et `psycopg2-binary`, à installer dans l'environnement de fabrication et embarqués seulement dans `GhostRider-Dev.exe`.
- `interface/fenetre.py`, `analyses.py`, `blanchiment.py`, `commandes_ssh.py` et `stockage.py` : espace insécable avant « ? », « : » et « ; » dans les textes qui peuvent aller à la ligne. Le script SSH de nettoyage est inchangé.
- `interface/ressources/langues/en.json` : traductions correspondantes.
- `modules/sp_scan.py`, `modules/sp_params.py`, `scans/ScanPur.py`, `interface/analyses.py`, `blanchiment.py`, `commandes_ssh.py`, `quarantaine.py` et `fenetre.py` : le nom affiché « ScanPur » devient « Scan fichiers » dans l'interface, les dossiers, les fichiers produits et le script de nettoyage. Dans le script, seuls le titre, la mention d'origine et le nom du journal changent.
- `interface/fenetre.py` et `bases_donnees.py` : encart séparé pour les bases de données, sous la configuration du site, et « À compléter avant un scan BDD ».
- `interface/scan_bdd.py` : type et version du serveur dans le journal et le classeur.
- `interface/__init__.py` : version 1.7, et 1.7.0.0 dans les propriétés Windows.

Validation de la première fabrication : 336 tests pour chaque édition, sans échec. Exécutable : version et profil, pilotes des bases embarqués, 50 tests avec les modules extraits, scan et exports de l'exécutable déplacé seul, menu et changement de langue dans la fenêtre Windows. Un lot de nettoyage créé avec l'ancien script reste confirmable et restaurable.

**27 décembre 2026 — comptage des champs par type et des index.** Intégré à la seconde fabrication de `GhostRider-Dev.exe` 1.7.

- `interface/scan_bdd.py` : sept familles de champs et trois sortes d'index à la place de « Champs texte », feuille « Types de champs », lecture des classeurs antérieurs.
- `interface/tableaux.py` et `fenetre.py` : tableau de 15 colonnes avec défilement horizontal, détail des types au survol.
- `interface/ressources/langues/en.json` : traductions correspondantes.

Validation des sources : 340 tests pour chaque édition, sans échec, et essai sur des serveurs MySQL 8.0 et PostgreSQL 16 temporaires. Python s'est arrêté une fois anormalement à la fermeture d'un fichier de tests, défaut intermittent déjà connu.

**27 décembre 2026 — recherche de contenus suspects dans les bases.** Intégrée à la seconde fabrication de `GhostRider-Dev.exe` 1.7. `GhostRider.exe` n'affiche ni la recherche ni les domaines.

- `interface/recherche_bdd.py` et `fragments_bdd.py` (nouveaux), `modules/motifs_recherche.py` : [lecture par lots, analyse et classeur](#scan-bdd-de-linterface). Les listes de motifs existantes sont inchangées.
- `interface/scan_bdd.py` : fonctions du classeur partagées avec la recherche.
- `interface/stockage.py` : colonnes `domaine` et `domaines_confiance` de `sites`, ajoutées sans modifier les données.
- `interface/fenetre.py` et `tableaux.py` : domaines dans la page Sites ; cases à cocher, second bouton, arrêt et tableau « Contenus suspects » dans la page Scan BDD. Une infobulle contenant du HTML est affichée comme du texte.
- `interface/ressources/langues/en.json` : traductions correspondantes.

Validation des sources : 363 tests pour chaque édition. Ceux qui ont échoué au premier passage, à cause des nouvelles colonnes et d'une erreur d'infobulle, ont été corrigés puis relancés avec succès. Recherche essayée sur des serveurs MySQL 8.0, MariaDB 11.2 et PostgreSQL 16 temporaires.

**27 décembre 2026 — un blanchiment n'en efface plus un autre.** Intégré à la troisième fabrication de `GhostRider-Dev.exe` 1.7. Concerne aussi `GhostRider.exe`, pas encore refabriqué.

- `interface/blanchiment.py` : [copie numérotée](#diagnostics-et-blanchiment) si la destination contient déjà un autre fichier, sans doublon pour un contenu identique. Les textes de l'interface et les scans sont inchangés.

Validation des sources : 8 essais sous Linux avec des données fictives, dont trois sites avec le même chemin et des contenus différents, un contenu déjà blanchi, des noms sans extension, un lien refusé et un échec de copie. Tests internes réussis sous Windows, y compris avec le code extrait de l'exécutable. Reste un essai dans l'interface.

### Historique des recettes livrées

**26 décembre 2026 — publication stable de GhostRider 1.6.** La [release `v1.6`](https://github.com/georgie123/GhostRider/releases/tag/v1.6) a été publiée à 12 h 14 UTC comme dernière version. Le tag pointe sur `030d4db`, fusion de `dev` dans `master`. Le `GhostRider.exe` téléchargé anonymement est identique, octet par octet, à celui qui a réussi le test complet en français ; son SHA-256 est `d6bb1dc7d0b68d70c4659ed0171cc63f2e45e2305796bfee19b4c3f2767db838`. L’édition de développement reste distribuée localement.

**26 décembre 2026 — GhostRider 1.6 fabriqué, interface en français et en anglais.** Après la validation de `GhostRider-Dev.exe` 1.6 par l'utilisateur, `dev` a été repris dans `master` en local, en avance rapide, et `GhostRider.exe` provient du commit commun `8a1a7eb`. Les changements sont ceux de l'entrée suivante. Le test complet de l'interface en français a réussi le même jour sur cet exécutable, nettoyage SSH et contrôle du serveur compris. Le test complet en anglais, facultatif, n'a pas été exécuté.

- Validations des sources en profil `stable` : 310 tests exécutés. Les tests qui demandent les configurations locales ou le scénario utilisateur ont été rejoués dans leur environnement ; aucun échec ne subsiste, 4 tests sont ignorés.
- Validations de l'exécutable : version 1.6.0.0, profil, 302 textes anglais, absence de bibliothèques OpenSSL d'autres logiciels ; 24 tests des langues et de la quarantaine avec les modules extraits de l'exécutable ; exécutable déplacé seul pour le scan, les exports, le blanchiment et les bases absente ou existante ; menu de cinq pages, version, changement de langue et fermeture contrôlés dans la fenêtre Windows.
- Limites : aucun script SSH n'a été exécuté sur un serveur pendant ces contrôles.
- SHA-256 de GhostRider.exe · d6bb1dc7d0b68d70c4659ed0171cc63f2e45e2305796bfee19b4c3f2767db838.

**25 décembre 2026 — GhostRider-Dev 1.6 fabriqué, interface en français et en anglais.** `GhostRider-Dev.exe` provient des sources de `dev` enregistrées avec cette entrée : commit `18c24bf`, « Phantom zone » comme traduction anglaise de « Zone fantôme » (`506a40a`), puis changement de langue appliqué sans relancer l’interface. Il reste à tester par l'utilisateur avant la fusion avec `master`.

- Langues : `interface/langues.py` et `interface/ressources/langues/en.json` (nouveaux), modules de `interface/` qui affichent des textes et `modules/sp_scan.py` pour les textes facultativement traduits du script de nettoyage. Une liste « Français / English » figure en bas du menu et s’applique aussitôt ; en français, les autres textes et le script SSH sont inchangés. L’espace sous le nom de l’application se réduit lorsque la fenêtre est à sa hauteur minimale. Fonctionnement décrit dans [Langues de l’interface](#langues-de-linterface).
- Version : constante `VERSION` de `interface/__init__.py`, affichée dans le menu et reprise dans les propriétés Windows, 1.6.0.0.
- Validations des sources : textes d’un parcours complet et scripts français comparés à la version précédente ; script anglais exécuté dans Git Bash sur un dossier temporaire ; lot créé en français, confirmé en anglais, puis restauré en français ; sept pages contrôlées à 820 × 600 ; changement de langue dans les deux sens avec conservation de la page, des sites, des saisies, du tri, de la pagination, des cases cochées, des messages et du journal, et refus pendant un scan ou une copie.
- Validations de l’exécutable : profil, version, 302 textes anglais et traductions Qt française et anglaise embarqués ; 24 tests des langues et de la quarantaine avec les modules extraits de l’exécutable ; exécutable déplacé seul pour le scan, les exports, le blanchiment, la création d’une base absente et la conservation d’une base existante ; menu, version, changement de langue immédiat et fermeture contrôlés dans la fenêtre Windows en français et en anglais.
- Limites : aucun script SSH n’a été exécuté sur un serveur réel.
- SHA-256 de GhostRider-Dev.exe · 4b667c86da1a470bd2d8d9423aeb1c17f25439bf645ee4e49cf34247562de555.

**25 décembre 2026 — publication stable de GhostRider 1.5.** La [release `v1.5`](https://github.com/georgie123/GhostRider/releases/tag/v1.5) a été publiée à 13 h 56 UTC avec le label Latest. Le tag pointe sur `7ed6c65`, commit commun à `master` et `dev` après la fusion. Le téléchargement anonyme fournit `GhostRider.exe` en version Windows `1.5.0.0`, avec le SHA-256 `d192d77fd4495797583f5799c2da59396d18cf95ee78a3e1e4579259f5f27c15`, identique au candidat de la recette locale. Le binaire téléchargé a démarré hors écran et créé sa base SQLite dans un répertoire isolé. Les deux archives publiques correspondent à l’arbre du commit de livraison. L’édition de développement reste distribuée localement.

**25 décembre 2026 — GhostRider 1.5, deux éditions fabriquées et validées localement.** `GhostRider.exe` et `GhostRider-Dev.exe` proviennent du même commit `2def83d` de la branche `integration/stabilisation-1.5`. La version, le nom et le menu viennent d’une définition commune dans `interface/__init__.py`, et le profil est embarqué dans chaque exécutable. `interface/fabriquer.ps1` restreint `PATH` pendant la fabrication, pour ne pas embarquer les bibliothèques d’autres logiciels installés sur le poste. Les 278 tests ont été lancés pour chaque profil sur le commit `eb468b5`, dont le code embarqué est identique : aucun échec, 4 tests ignorés en `stable` et 2 en `dev`. Les contrôles des exécutables, déplacés seuls et renommés, couvrent les métadonnées, l’identifiant Windows, les menus de cinq et sept pages, les données partagées, le verrou dans les deux sens, la création d’une base absente, la conservation d’une base existante, le refus d’un schéma incompatible, le scan, les exports, le blanchiment et la production manuelle du script de nettoyage. Aucune commande SSH n’a été exécutée.

- SHA-256 de GhostRider.exe · d192d77fd4495797583f5799c2da59396d18cf95ee78a3e1e4579259f5f27c15.
- SHA-256 de GhostRider-Dev.exe · 38d6fc4bb00314b3a95c942d150cfe3b4136758a821159770cf0164c6c46cb30.

**13 décembre 2026 — Confirmation du nettoyage SSH, livrée sur master et dev.** Les exécutables GhostRider et GhostRider-Dev 1.4 intègrent le lot en attente par site, la quarantaine locale et la restauration. Les contrôles ont vérifié ces parcours sur des fichiers témoins avec les modules embarqués, ainsi que le démarrage hors écran, le scan et les exports du binaire autonome dans un dossier isolé. Aucune commande SSH n’a été exécutée.

- SHA-256 de GhostRider.exe · 0ccc48e20f4942e0e78e6b460607a32f34cac469d1a0ee5c8c7e1f51cadda9a7.
- SHA-256 de GhostRider-Dev.exe · a6d93451ca8423621f1b5e1c0595c0fc27f66d7c1bf73d15618f9b1cbc6aee1c.

**9 décembre 2026 — harmonisation de Nettoyages livrée sur les deux interfaces.** `GhostRider.exe` version 1.4 est fabriqué depuis `master`. La recette Windows compare les deux exécutables ouverts à tour de rôle sur la même base de test. L’encart « Grands principes » affiche le texte de la recette avec retour à la ligne. Les deux interfaces produisent le même `ScanPur - Nettoyage.ztxt` pour la même sélection, aux valeurs générées près. Le contrôle vérifie la simulation, la confirmation `CONFIRMER`, les protections de chemins, le répertoire `$HOME/Quarantaine Ghostrider AAAA-MM-JJ - HH-MM-SS` et la syntaxe Bash. Les deux identités Windows et les menus de cinq et sept pages sont validés. Le binaire principal déplacé seul passe également le scan d’un site isolé et les trois exports Excel. L’ancien `GhostRider.exe` est archivé dans `interface/build/archives/GhostRider-avant-harmonisation-nettoyages-20261209.exe`.

- L’empreinte SHA-256 de `GhostRider.exe` est `77512ef2fa25d6e020f42bf4aefd1839dcccf1f14902d734f0ad0e6eb59a1cd8`.
- L’empreinte SHA-256 de `GhostRider-Dev.exe` est `e28b08b4e9f97555127289d5ef775e9b2ab4a226813bc6c228bd7105baa31897`. Elle correspond à celle de la livraison du 8 décembre, réutilisée après validation.

**8 décembre 2026 — recette du 28 novembre livrée sur `dev`.** `interface/dist/GhostRider-Dev.exe` (version 1.4) intègre le texte de « Grands principes » dans Nettoyages et le nouveau nom de dossier de quarantaine des fichiers suspects. La suite complète compte 262 réussites et deux tests ignorés faute de privilège Windows pour les liens symboliques. Le binaire déplacé seul valide le démarrage hors écran, le scan sur données isolées, les trois exports Excel et la préservation des sources et de la base existante. Les sept tests ciblés passent avec les modules compilés, la capture Qt a été inspectée et `bash -n` valide le script sans exécution SSH. L’exécutable précédent est archivé dans `interface/build/archives/GhostRider-Dev-avant-recette-20261128.exe`.

**28 novembre 2026 — branches principale et développement livrées localement.** `master` et `dev` partent de `1b2826d`. Les exécutables version 1.4 sont disponibles dans `interface/dist/`. La recette Windows a vérifié les titres, noms affichés, métadonnées et identifiants Windows, les cinq entrées de la version principale et les sept entrées de la version de développement. Les deux exécutables lisent le même site, le même résultat ScanPur et les mêmes chemins depuis les données de test isolées. Le verrou commun a été vérifié dans les deux sens. Pour chaque branche, 261 tests réussissent et deux sont ignorés faute de privilège Windows pour créer des liens symboliques. Le binaire précédent est conservé dans `interface/build/archives/GhostRider-avant-branches-20261128.exe`.

La page **Analyses** de la recette du 30 octobre est livrée et validée.

Les trois entrées du 30 octobre (organisation des sorties, chemins et message de fin du scan, page Analyses) sont intégrées dans `interface/dist/Zone fantôme.exe`, fabriqué puis validé le 30 octobre 2026. Les évolutions Joomla, LimeSurvey et OwnCloud restent disponibles uniquement dans les sources autonomes, ces moteurs n’étant pas embarqués.

La recette du 31 octobre, archivée localement, est livrée et validée. Cette livraison ne comporte ni historique d’exécutions ni action de blanchiment.

La recette du 6 novembre 2026 est réalisée et livrée le 9 novembre. Aucun autre chantier n’est ajouté à cette occasion.

Les évolutions de la recette du 6 novembre et leurs corrections de sélection, de tri et de copie sont intégrées dans `interface/dist/GhostRider.exe`, fabriqué et validé le 9 novembre 2026 ; voir [Validation](#validation) pour les contrôles et leurs limites.

La recette du 11 novembre 2026 est réalisée et livrée. Le bouton Nettoyer était alors désactivé.

Les évolutions embarquées du chantier du 11 novembre sont intégrées et validées dans `interface/dist/GhostRider.exe`. Les moteurs CMS et le résolveur BDD utilisent le nouveau suffixe dans les sources autonomes ; ils ne sont pas embarqués dans l’interface ScanPur.

La recette du 12 novembre 2026 et le chantier configurations et nettoyages sont réalisés et livrés. Le bouton produit les deux fichiers de commandes depuis la sélection de Nettoyages, sans nettoyage automatique ni exécution SSH.

La recette du 12 novembre est intégrée et validée dans `interface/dist/GhostRider.exe` : `interface/fenetre.py`, `interface/stockage.py`, `interface/analyses.py`, `interface/commandes_ssh.py` et le retour optionnel de contenu des générateurs dans `modules/sp_scan.py`. Voir [Validation](#validation).

La recette du 13 novembre 2026 et son chantier sont réalisés et livrés le 14 novembre 2026. Aucune modification ne reste en attente de fabrication pour cette recette.

**15 novembre 2026 — renommage du fichier de fabrication validé.** `interface/fabriquer.ps1` utilise désormais `interface/GhostRider.spec`. La fabrication a réussi et le nouvel `interface/dist/GhostRider.exe` a passé la validation du binaire déplacé seul : scan ciblé, exports Excel, sortie unique de quarantaine `.ztxt`, retrait de l'ancien `.sh`, préservation des sources et des données existantes, blanchiment isolé suivi d'un second scan, démarrage Qt hors écran et création ou évolution additive des bases de test. Les interactions de la fenêtre native ne sont pas automatisées.

La recette du 16 novembre 2026 est réalisée et livrée en version 1.1.

La recette du 17 novembre 2026 est réalisée et livrée en version 1.2. Aucune modification ne reste en attente de fabrication pour cette recette.

La recette du 18 novembre 2026 est réalisée et livrée en version 1.3. Aucune modification de cette recette ne reste en attente de fabrication.

**21 novembre 2026 — listes du bloc Détails intégrées et validées.** `interface/dist/GhostRider.exe` (version 1.3) embarque les modifications de `interface/listes_recherche.py` et `interface/fenetre.py` décrites dans [Base de connaissance](#base-de-connaissance). Sources : 140 tests, 138 réussis et 2 ignorés pour les privilèges de liens symboliques. Binaire seul : démarrage, scan intégré, exports et préservation des données validés ; 9 tests d’interaction sur les modules compilés et 4 captures vérifiées. Le contrôle interactif Windows a expiré ; les interactions sont simulées par QTest. Le seul exécutable conservé est celui de `interface/dist/`.

La correction complémentaire des rappels SSH est intégrée dans `interface/dist/GhostRider.exe` et validée. Les deux tests des modes interface et autonome passent ; le binaire déplacé seul confirme l’absence des consignes SSH dans le journal interface. Les consignes autonomes, les scripts générés et les alertes restent conservés.

**27 novembre 2026 — Identifiant Windows `GhostRider` livré.** Dans `interface/dist/GhostRider.exe` (version 1.4), le lanceur transmet à Windows et à Qt le nom défini dans `interface/__init__.py`, que `interface/fenetre.py` utilise aussi pour le titre et le nom affiché. L’API Windows a confirmé la valeur `GhostRider` après l’appel du lanceur compilé dans un processus de test. L’exécutable déplacé seul a passé les contrôles de démarrage hors écran, de scan du site choisi, d’exports Excel et de préservation des données sur des bases isolées.
