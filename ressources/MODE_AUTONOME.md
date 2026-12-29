# GhostRider — mode autonome

Ce guide présente l'utilisation des quatre scans depuis les sources. Utiliser le Python de l'environnement installé et exécuter les commandes ci-dessous depuis la racine du projet. Pour utiliser le fichier `.exe`, consulter le [guide de l'interface](../README.md). La [documentation technique](DOCUMENTATION_TECHNIQUE.md) décrit les modules et la fabrication.

## Sommaire

- [ScanPur](#scanpur)
  - [Configuration SQLite](#configuration-sqlite)
  - [Lancement de ScanPur](#lancement-de-scanpur)
- [Joomla](#joomla)
  - [Préparer les scans de fichiers](#préparer-les-scans-de-fichiers)
  - [Lancer le scan Joomla](#lancer-le-scan-joomla)
  - [Préparer les analyses BDD](#préparer-les-analyses-bdd)
  - [Périmètre et résultats BDD](#périmètre-et-résultats-bdd)
  - [Lancer l'analyse BDD Joomla](#lancer-lanalyse-bdd-joomla)
- [LimeSurvey](#limesurvey)
- [OwnCloud](#owncloud)
- [Organisation des résultats et des caches](#organisation-des-résultats-et-des-caches)
- [Interpréter les alertes et copies de fichiers](#interpréter-les-alertes-et-copies-de-fichiers)

## ScanPur

### Configuration SQLite

ScanPur utilise la base `%LOCALAPPDATA%\GhostRider\GhostRider.db`, commune avec l'interface. Il n'utilise pas `configs/`.

La base doit exister et contenir le site choisi, son dossier à analyser et son association aux paramètres de la zone fantôme et du répertoire de blanchiment. L'[interface](../README.md) permet de les enregistrer et de créer la base si elle est absente. ScanPur autonome lit ces paramètres sans modifier la base.

La zone fantôme, le dossier du site et celui des fichiers blanchis doivent exister. Les deux derniers doivent être dans la zone, séparés et non imbriqués avec la sortie d'analyse. Aucune référence saine n'est nécessaire.

### Lancement de ScanPur

`ScanPur.py` lance le même scan que la page **Scan fichiers** de l'interface et produit les mêmes fichiers. **ScanPur** est son nom technique, conservé pour ne pas changer la commande de lancement.

Sans argument, il utilise la valeur `ID_SITE` définie dans `scans/ScanPur.py` :

```powershell
python -B scans/ScanPur.py
```

Pour choisir explicitement le site, utiliser son identifiant SQLite :

```powershell
python -B scans/ScanPur.py --id-site 2
```

Les rapports sont produits dans `ZONE_FANTOME / (nom du dossier du site + " - Diagnostics") / Scan fichiers`. Le rapport TXT indique `Origine de l'exécution : mode autonome` pour ces lancements. Ne pas lancer une autre analyse de ce site en parallèle depuis l'interface.

Les sorties sont nommées **Scan fichiers**, par exemple `Scan fichiers - Rapport Analyse.txt`. Les dossiers `ScanPur` produits avant la version 1.7 restent intacts, mais ne sont plus consultés : relancer le scan pour retrouver le site dans l'interface. Les dossiers d’analyse renommés par l’utilisateur restent intacts.

ScanPur ne produit plus automatiquement `Scan fichiers - Nettoyage.ztxt` ni `ScanPur_NettoyageHtaccess.sh`, même en présence de signaux forts ou de `.htaccess` signalés. Les diagnostics, copies de suspects, rapports, classeurs et exports IOC restent disponibles. Les anciennes sorties connues sont renouvelées selon les règles habituelles du scan.

Pour produire `Scan fichiers - Nettoyage.ztxt`, utiliser le bouton **Produire le script de nettoyage** de l'interface, après sélection des fichiers. Vérifier la simulation dans un terminal SSH Bash à la racine du site, puis saisir exactement `CONFIRMER` pour déplacer les cibles dans `$HOME/Quarantaine Ghostrider AAAA-MM-JJ - HH-MM-SS`. GhostRider produit le fichier de commandes pour l'utilisateur. Dans GhostRider-Dev, le bouton de Protection est désactivé et la page Scan BDD (en test) liste les tables d'une base et y cherche des contenus suspects. Les analyses BDD décrites ci-dessous se lancent en mode autonome.

## Joomla

### Préparer les scans de fichiers

Les scans Joomla, LimeSurvey et OwnCloud sont réservés au mode autonome. Chacun utilise son propre fichier dans `configs/` ; le scan de fichiers et l'analyse BDD d'une même application partagent ce fichier.

Le dépôt fournit uniquement des modèles anonymisés suffixés par `_Modele`. Copier le modèle voulu dans le même dossier et retirer ce suffixe pour obtenir la configuration active :

| Modèle fourni | Configuration à créer |
|---|---|
| `ScanJoomla_Config_Modele.py` | `ScanJoomla_Config.py` |
| `ScanLimeSurvey_Config_Modele.py` | `ScanLimeSurvey_Config.py` |
| `ScanOwnCloud_Config_Modele.py` | `ScanOwnCloud_Config.py` |

Les configurations actives sont ignorées par Git et restent locales. Conserver les modèles anonymisés pour les prochaines installations.

Renseigner `ZONE_FANTOME`, `REPERTOIRE_SITE_PIRATE`, `REPERTOIRE_SITE_SAIN`, `REPERTOIRE_BLANCHIS` et `DOMAINE_SITE`. Une zone relative est résolue depuis le dossier contenant la configuration ; les autres chemins sont résolus sous cette zone. Le domaine s'écrit sans protocole ni chemin.

La copie du site et la référence saine doivent exister. La référence doit être extraite et contenir des fichiers exploitables ; une archive seule ou un dossier enveloppe seul n'est pas une référence prête à analyser. Séparer la référence, la copie du site, les fichiers blanchis et les sorties.

Les résultats rejoignent un sous-répertoire par scan dans `nom du dossier du site + " - Diagnostics"` ; voir l’[organisation commune](#organisation-des-résultats-et-des-caches). Les paramètres `BDD_*` sont inutilisés par les scans de fichiers. Ne pas renseigner d'accès réels dans les modèles suivis par Git.

### Lancer le scan Joomla

Renseigner `configs/ScanJoomla_Config.py`, puis lancer :

```powershell
python -B scans/ScanJoomla.py
```

### Préparer les analyses BDD

Ces réglages sont communs aux trois analyseurs BDD. Ils interrogent un serveur **MySQL/MariaDB**, sans lire de dump `.sql` ni comparer à une base saine. Leur environnement Python doit disposer de `pandas`, `openpyxl`, `termcolor`, `tabulate`, `SQLAlchemy` et `mysqlclient`. La procédure d'installation sera réorganisée ultérieurement.

Dans la configuration de l'application, renseigner :

```python
BDD_HOTE = ""
BDD_PORT = 3306
BDD_UTILISATEUR = ""
BDD_NOM = ""
BDD_MOT_DE_PASSE = ""
BDD_PREFIXE_TABLES = ""
```

Le serveur SQL `BDD_HOTE` est distinct du domaine web. Le préfixe est celui de l'installation et peut être vide si les tables n'ont aucun préfixe. Un mot de passe vide est accepté si le serveur le permet. Le port doit être compris entre 1 et 65535 ; nom de base et préfixe n'acceptent que lettres ASCII, chiffres et underscores, avec un nom de base non vide.

Le répertoire de travail doit exister. L'analyse BDD ne lit pas les fichiers du site et n'exige pas de copie locale, de référence saine ou de répertoire de blanchiment existant. Les réglages de chemins restent utiles pour nommer la destination commune avec le scan de fichiers.

### Périmètre et résultats BDD

`BDD_LIMITER_AU_PREFIXE = False` recherche dans toute la base sélectionnée, y compris les tables d'autres applications si elles partagent cette base. La valeur `True` limite la recherche générique aux tables portant `BDD_PREFIXE_TABLES` ; un préfixe vide correspond à toutes les tables. Les requêtes métier et règles de blocage explicites gardent leur propre périmètre.

Les rapports TXT, exports Excel, audits de comptes et propositions SQL rejoignent le dossier d'analyse du site. Les exports Excel comportent un onglet de couverture ; consulter également les erreurs de lecture dans le rapport TXT. Une fin normale ne prouve pas que toutes les sections ont pu être analysées.

**Les fichiers SQL générés ne sont jamais exécutés automatiquement.** Certaines corrections vident un champ entier et certains blocages proposent de supprimer des triggers `bloquer_*` avant leur recréation. Relire chaque proposition avant application. Les limites et les règles sont décrites dans la [documentation BDD](DOCUMENTATION_TECHNIQUE.md#socle-technique-bdd-partagé).

### Lancer l'analyse BDD Joomla

Avec `configs/ScanJoomla_Config.py` renseigné :

```powershell
python -B scans/BDD/AnalyseBddJoomla.py
```

Le lancement par module fonctionne aussi, par exemple `python -B -m scans.BDD.AnalyseBddJoomla`. Le lancement direct par chemin absolu fonctionne depuis un autre répertoire.

Adapter `DOMAINES_SCRIPTS_AUTORISES` aux scripts externes légitimes et `BDD_GROUPES_ADMIN` aux groupes privilégiés du site. Les paramètres `BDD_TABLES_FIGEES_*_EXTRA`, vides dans le modèle, permettent d'ajouter les tables propres à votre site avec leur nom complet.

## LimeSurvey

Renseigner `configs/ScanLimeSurvey_Config.py` selon les [prérequis communs des scans de fichiers](#préparer-les-scans-de-fichiers), puis lancer :

```powershell
python -B scans/ScanLimeSurvey.py
```

Pour analyser la base, compléter les [paramètres BDD communs](#préparer-les-analyses-bdd) dans ce même fichier, puis lancer :

```powershell
python -B scans/BDD/AnalyseBddLimeSurvey.py
```

Le [périmètre et les précautions de lecture des résultats BDD](#périmètre-et-résultats-bdd) sont communs. Les particularités de version sont indiquées dans la [documentation LimeSurvey](DOCUMENTATION_TECHNIQUE.md#limesurvey).

## OwnCloud

Renseigner `configs/ScanOwnCloud_Config.py` selon les [prérequis communs des scans de fichiers](#préparer-les-scans-de-fichiers), puis lancer :

```powershell
python -B scans/ScanOwnCloud.py
```

Pour analyser la base, compléter les [paramètres BDD communs](#préparer-les-analyses-bdd) dans ce même fichier et adapter `BDD_GROUPE_ADMIN`, puis lancer :

```powershell
python -B scans/BDD/AnalyseBddOwnCloud.py
```

Le [périmètre et les précautions de lecture des résultats BDD](#périmètre-et-résultats-bdd) sont communs. Les particularités des comptes et des jetons sont indiquées dans la [documentation OwnCloud](DOCUMENTATION_TECHNIQUE.md#owncloud).

## Organisation des résultats et des caches

Les quatre scans de fichiers peuvent analyser successivement la même copie locale. Ils partagent le dossier `nom du dossier du site - Diagnostics`, avec les caches à la racine et les résultats séparés :

```text
nom du dossier du site - Diagnostics/
├── _Cache Index Site Piraté - Scan fichiers.json
├── _Cache Index Site Piraté Joo.json
├── _Cache Index Site Sain Joo.json
├── _Cache Index Site Piraté Ls.json
├── _Cache Index Site Sain Ls.json
├── _Cache Index Site Piraté Oc.json
├── _Cache Index Site Sain Oc.json
├── Scan fichiers/
├── Joomla/
├── LimeSurvey/
└── OwnCloud/
```

Chaque sous-répertoire contient les rapports, copies de fichiers suspects et sorties IOC de son scan, ainsi que les scripts proposés lorsque ce moteur en produit. ScanPur ne produit plus de scripts en fin de scan ; son fichier de nettoyage est produit uniquement par le bouton de l’interface. Il est créé au lancement de ce scan. Les caches `Joo`, `Ls` et `Oc` désignent respectivement Joomla, LimeSurvey et OwnCloud ; leurs noms existants sont conservés pour réutiliser les index. Les caches des références saines ont aussi un fichier associé `.provenance.json` à la racine : le conserver avec l’index.

Une relance renouvelle uniquement les sorties connues de son scan dans son sous-répertoire. Les autres scans et les anciens résultats à la racine restent en place ; aucune migration ni vidange globale n’est effectuée. Éviter les lancements simultanés d’un même scan sur une même copie. Les analyses BDD suivent aussi le suffixe commun ` - Diagnostics` ; leurs traitements et leur organisation interne restent conservés.

## Interpréter les alertes et copies de fichiers

Cette section concerne les quatre scans de fichiers. Une alerte **LIGNE LONGUE — À VÉRIFIER** indique seulement une ligne dépassant 800 caractères dans les fichiers concernés par cette règle. Sa priorité est faible ; elle ne déclenche à elle seule ni proposition de quarantaine ni propagation par doublon SHA256. Les autres motifs du même fichier gardent leur qualification propre. Les fichiers signalés restent copiés pour relecture et figurent dans les rapports et classeurs.

Pour Joomla, LimeSurvey et OwnCloud, un répertoire absent de la référence saine peut être une extension ou un ajout légitime. Il est signalé comme **absent de la référence, à vérifier** lorsqu’il contient un fichier signalé ; seuls les fichiers portant une alerte sont copiés. Cette absence ne propose plus la copie ni la quarantaine du répertoire entier, y compris dans les zones exclues de la comparaison.

Les traitements distincts de restauration des fichiers modifiés, de vidage des répertoires temporaires, de standardisation des `.htaccess` et de permissions restent applicables selon le scan. Les scripts sont des propositions à relire, jamais exécutées automatiquement. Voir les [règles techniques communes](DOCUMENTATION_TECHNIQUE.md#qualification-des-alertes-et-copies).
