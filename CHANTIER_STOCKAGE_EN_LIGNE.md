# Chantier stockage en ligne des fichiers infectés et blanchis

**État au 27 décembre 2026 : à discuter, rien n’est développé. Les choix marqués « Proposition » ne sont pas validés.**

Répond à l’entrée prioritaire de la [road map](README.md#road-map) : « Réfléchir au stockage en ligne des fichiers infectés et
blanchis, pour pouvoir à long terme les récupérer et en ajouter depuis GhostRider. »

## Sommaire

- [Objectif](#objectif)
- [Décisions prises](#décisions-prises)
- [Point de départ](#point-de-départ)
  - [Fichiers blanchis](#fichiers-blanchis)
  - [Fichiers infectés](#fichiers-infectés)
  - [Un blanchiment peut en effacer un autre](#un-blanchiment-peut-en-effacer-un-autre)
- [Questions à trancher](#questions-à-trancher)
- [Principe proposé](#principe-proposé)
- [Registre des empreintes](#registre-des-empreintes)
- [Stockage des fichiers](#stockage-des-fichiers)
- [Verdicts](#verdicts)
- [Sécurité](#sécurité)
- [Données personnelles et secrets](#données-personnelles-et-secrets)
- [Dans l’interface](#dans-linterface)
- [Règles à respecter](#règles-à-respecter)
- [Étapes proposées](#étapes-proposées)
- [Contrôles](#contrôles)
- [Critères de recette](#critères-de-recette)

## Objectif

Conserver en ligne les fichiers infectés et blanchis déjà triés, pour :

- ne pas trier deux fois le même fichier, d’un site ou d’un poste à l’autre ;
- reconnaître un fichier infecté déjà rencontré, même s’il ne contient aucun motif suspect ;
- retrouver un fichier plus tard, pour l’étudier ou améliorer les motifs de recherche.

## Décisions prises

- [x] **Utilisateurs.** Décidé le 27 décembre 2026 : réservé à l’auteur pour commencer.

L’ouverture à d’autres utilisateurs serait un autre chantier. Elle demanderait un serveur intermédiaire, des comptes et une
validation des ajouts. Le format retenu ici ne doit pas l’empêcher.

## Point de départ

### Fichiers blanchis

- Le répertoire de blanchiment est commun à tous les sites. Les fichiers y sont copiés depuis Diagnostics, avec leur chemin
  d’origine.
- Les quatre scans lisent ce répertoire et n’en retiennent que les empreintes SHA-256. Le nom et l’emplacement des fichiers ne
  comptent pas.

**Conséquence :** pour partager un blanchiment, l’empreinte suffit. Il n’est pas nécessaire de télécharger le fichier.

### Fichiers infectés

- Les fichiers d’un nettoyage confirmé sont dans `_Quarantaine GhostRider`, par site et par lot. L’auteur les a cochés, puis a
  confirmé le nettoyage : c’est la source la plus sûre.
- Leur empreinte n’est pas enregistrée : la table `lots_nettoyage` garde seulement leur taille, leur date et leur identité sur
  le disque. Il faudra la calculer.
- Les `.htaccess` et les fichiers de configuration protégés ne vont jamais en quarantaine.
- Le scan écrit aussi `Scan fichiers - IOC.json`, avec l’empreinte de chaque fichier suspect. Ce sont des alertes, pas des
  infections confirmées : ne pas s’en servir comme verdict.

### Un blanchiment peut en effacer un autre

**Constat, reproduit le 27 décembre 2026 sur deux sites fictifs :** chaque site a son propre `index.php`, au même emplacement.
Blanchir celui du site B remplace celui du site A dans le répertoire commun. L’empreinte du site A n’y est plus : son fichier
redevient suspect au scan suivant.

**Cause :** `copier_selection`, dans `interface/blanchiment.py`, remplace la destination existante. La documentation technique
décrit ce remplacement, mais pas cette conséquence.

**Correction proposée :** ne rien copier si le contenu est identique ; sinon, numéroter le nouveau fichier, par exemple
`index (2).php`. Les commandes de blanchiment exportées dans Excel le font déjà. Les scans n’ont pas à changer, puisqu’ils
ignorent les noms.

À corriger en premier, même si la suite du chantier attend : le défaut existe déjà sans stockage en ligne.

## Questions à trancher

| N° | Question | Proposition |
| --- | --- | --- |
| 1 | Commencer par les empreintes ou par les fichiers ? | Par les [empreintes](#principe-proposé), qui rendent déjà le service principal |
| 2 | Où enregistrer les empreintes en ligne ? | Dans un schéma séparé de la future [base PostgreSQL de référence](README.md#road-map) |
| 3 | Où enregistrer les fichiers ? | Dans un [stockage objet privé](#stockage-des-fichiers) compatible S3 |
| 4 | Quels hébergeurs, dans quel pays et à quel coût ? | À comparer, conditions sur les fichiers malveillants comprises |
| 5 | Quels fichiers infectés envoyer ? | Seulement ceux en quarantaine confirmée |
| 6 | Garder le nom et le chemin des fichiers en ligne ? | Le nom seulement ; le chemin reste sur le poste |
| 7 | Signaler un fichier sans alerte dont l’empreinte est connue comme infectée ? | Oui, après mesure du [coût](#verdicts) |
| 8 | Que faire des fichiers blanchis et mis en quarantaine avant ce chantier ? | Les proposer à l’envoi, sans rien envoyer automatiquement |
| 9 | Réserver la fonction à GhostRider-Dev ? | Oui, comme les autres fonctions en test |

## Principe proposé

| Élément | Contenu | Emplacement |
| --- | --- | --- |
| Registre local | Empreintes et verdicts | Base SQLite de GhostRider |
| Registre en ligne | Les mêmes informations, sans donnée de site | PostgreSQL |
| Fichiers | Contenus chiffrés, un seul exemplaire par empreinte | Stockage objet privé |

- **GhostRider fonctionne sans connexion.** Le scan lit seulement le registre local. Il n’interroge jamais le serveur.
- **Synchronisation à la demande.** Un bouton récupère les nouveautés, un autre envoie la sélection.
- **Répertoire de blanchiment conservé.** Il garde son rôle actuel pour les quatre scans. Les empreintes reçues s’y ajoutent
  pour Scan fichiers seulement ; le mode autonome Joomla, LimeSurvey et OwnCloud ne change pas.

## Registre des empreintes

Proposition pour PostgreSQL. Le registre local reprend ces champs et y ajoute le site, le chemin et l’état d’envoi.

```sql
CREATE TABLE fichiers_connus (
sha256 CHAR(64) NOT NULL,
verdict TEXT NOT NULL CHECK (verdict IN ('infecte', 'blanchi')),
taille BIGINT NOT NULL,
nom TEXT,
outil TEXT,
version TEXT,
categories TEXT,
date_verdict TIMESTAMPTZ NOT NULL,
date_retrait TIMESTAMPTZ,
contenu_disponible BOOLEAN NOT NULL DEFAULT FALSE,
signature TEXT NOT NULL,
PRIMARY KEY (sha256, verdict)
) ;
```

- **Clé sur l’empreinte et le verdict :** un même fichier peut avoir les deux verdicts. Le conflit reste visible, au lieu que
  le dernier envoi efface l’autre.
- **Retrait daté :** une erreur de tri est marquée comme retirée, jamais supprimée, pour que l’autre poste l’apprenne.
- **Outil et version :** repris de la page Sites. Ils serviront aussi à la base de référence.

## Stockage des fichiers

| Solution | Avantages | Inconvénients |
| --- | --- | --- |
| A. Stockage objet privé, compatible S3 | Prévu pour de nombreux fichiers, changement d’hébergeur possible | Un service de plus à ouvrir et à payer |
| B. Dans PostgreSQL | Un seul service | Base et sauvegardes vite volumineuses |
| C. Dépôt GitHub privé | Déjà utilisé pour le projet | Pas prévu pour cet usage, risque de signalement, historique difficile à effacer |
| D. Hébergement web classique | Souvent déjà payé | Antivirus de l’hébergeur, risque de suspension, fichiers exécutables en cas d’erreur |

**Proposition : la solution A**, avec ces règles :

- fichier chiffré sur le poste **avant** l’envoi : l’hébergeur ne voit jamais de code malveillant en clair ;
- fichier nommé par son empreinte, sans extension d’origine ;
- accès public interdit, et anciennes versions conservées contre une suppression par erreur ;
- taille maximale par fichier, à fixer d’après les quarantaines existantes.

Lire les conditions de l’hébergeur avant de choisir : le chiffrement ne dispense pas de respecter ses règles.

## Verdicts

| Registre | Effet sur le scan |
| --- | --- |
| Blanchi seulement | Fichier écarté, comme aujourd’hui |
| Infecté seulement | Fichier signalé en alerte forte, « déjà rencontré » |
| Infecté et blanchi | Fichier gardé suspect, conflit affiché |
| Verdict retiré | Ignoré |

- **Le blanchiment est le plus sensible.** Une erreur masque un fichier malveillant sur tous les sites. Le rapport doit donc
  distinguer les fichiers écartés par le répertoire local de ceux écartés par une empreinte reçue.
- **Restauration :** remettre un fichier de la quarantaine à sa place peut signifier une erreur de tri. Proposer alors de
  retirer son verdict « infecté ».
- **Fichiers trop courants :** un fichier vide ou presque a la même empreinte partout. Fixer une taille minimale pour le
  verdict « infecté ».
- **Coût :** le scan calcule surtout l’empreinte des fichiers en alerte. Reconnaître un fichier infecté sans alerte demande
  celle de tous les fichiers. À mesurer au premier scan, puis avec le cache.
- **Limite :** un seul caractère changé donne une autre empreinte. Le registre complète les motifs, il ne les remplace pas.

## Sécurité

- **Aucun secret dans l’exécutable ni dans le dépôt.** L’auteur saisit ses accès dans l’interface. Ils sont chiffrés par
  Windows, avec `interface/secrets_windows.py`, comme les mots de passe de Scan BDD.
- **Comptes limités :** le compte PostgreSQL lit, ajoute et retire un verdict, sans supprimer de ligne ni changer la structure.
  La clé du stockage est limitée à ce seul espace.
- **Connexions chiffrées**, avec vérification du certificat du serveur.
- **Verdicts signés :** chaque ligne est signée avec une clé gardée sur le poste. Un accès en ligne volé ne permet alors pas
  de faire blanchir un fichier malveillant. Une ligne mal signée est ignorée et signalée.
- **Clé de chiffrement à sauvegarder :** Windows lie ses secrets à une session et à un poste. Sans copie de la clé, les fichiers
  en ligne sont perdus en cas de panne. Prévoir un export de secours, à conserver hors du poste, qui sert aussi à installer un
  second poste.
- **Méthode éprouvée :** utiliser une bibliothèque de chiffrement reconnue, jamais un procédé écrit pour GhostRider.
- **Fichiers reçus :** déchiffrer, vérifier l’empreinte, puis écrire dans un répertoire dédié de la zone fantôme. Ne jamais les
  ouvrir, les exécuter, ni les remettre dans la copie d’un site.

## Données personnelles et secrets

- **Fichiers de configuration :** `configuration.php` et ses équivalents contiennent des mots de passe. Interdire l’envoi des
  fichiers protégés déjà listés dans `modules/sp_scan.py`.
- **Copies de ces fichiers :** `configuration.php.bak` ou `config_old.php` ne sont pas dans cette liste. Avertir si le nom ou le
  contenu évoque un accès, et laisser le fichier décoché.
- **Site d’origine :** ni nom de site, ni domaine, ni hébergeur, ni chemin en ligne.
- **Journal :** il donne des nombres et des empreintes, jamais d’accès ni de contenu.

## Dans l’interface

- **Réglages :** un encart « Stockage en ligne » dans la page Zone fantôme, avec les accès, un bouton pour tester la connexion
  et l’export de la clé de secours.
- **Diagnostics :** après un blanchiment réussi, proposer l’envoi des empreintes.
- **Nettoyages :** depuis « Quarantaine locale », proposer l’envoi des fichiers infectés.
- **Confirmation :** nombre de fichiers, taille totale, et ce qui sera envoyé, empreintes seules ou contenus.
- **Bilan :** envoyés, déjà présents, refusés avec la raison, et conflits.

La road map prévoit de séparer Diagnostics et Blanchiment en deux pages. Si cette séparation est faite avant, l’envoi des
blanchis ira dans la page Blanchiment.

## Règles à respecter

- Rien n’est envoyé sans sélection ni confirmation.
- Rien n’est supprimé en ligne depuis GhostRider.
- Sans réglage ou sans connexion, GhostRider fonctionne exactement comme aujourd’hui.
- Un envoi interrompu peut être repris, sans doublon.
- Aucun changement dans les scans autonomes Joomla, LimeSurvey et OwnCloud.
- Tout nouveau texte est écrit en français et traduit en anglais dans la même modification.
- Les tests utilisent des fichiers fictifs et inoffensifs, jamais ceux d’un vrai site.

## Étapes proposées

- [x] Choisir les utilisateurs : l’auteur seul pour commencer.
- [ ] Répondre aux autres [questions](#questions-à-trancher).
- [ ] Corriger le [blanchiment qui en efface un autre](#un-blanchiment-peut-en-effacer-un-autre), avec un test sur deux sites.
- [ ] Créer le registre local, rempli depuis le blanchiment et la quarantaine, puis l’utiliser dans Scan fichiers.
- [ ] Comparer les hébergeurs et ouvrir les services.
- [ ] Ajouter les réglages, le test de connexion et la clé de secours.
- [ ] Recevoir puis envoyer les empreintes.
- [ ] Envoyer puis récupérer les fichiers chiffrés.
- [ ] Traduire les textes et mettre à jour la documentation et les consignes locales.
- [ ] Essayer avec l’auteur, puis retirer l’entrée de la road map.

Jusqu’au registre local compris, aucune étape ne demande de service en ligne.

## Contrôles

- **Collision :** deux sites, même chemin et contenus différents : les deux fichiers restent blanchis. Même contenu : une seule
  copie.
- **Verdicts :** chaque ligne du tableau [Verdicts](#verdicts), puis un retrait et une restauration.
- **Signature :** une ligne modifiée ou ajoutée en ligne sans la clé est ignorée et signalée.
- **Fichiers :** contenu identique après envoi et récupération ; contenu altéré, tronqué ou trop gros refusé.
- **Secrets :** fichier de configuration refusé, et recherche d’un accès fictif dans le journal, le registre et l’exécutable.
- **Incidents :** connexion coupée pendant l’envoi, accès refusé, certificat non valide et service arrêté.
- **Second poste :** installation avec la clé de secours, puis récupération des verdicts et d’un fichier.
- **Durée :** scan complet avec et sans la reconnaissance des fichiers infectés connus.

## Critères de recette

- Un fichier blanchi sur un site est écarté sur un autre poste après synchronisation, sans télécharger son contenu.
- Un fichier infecté déjà rencontré est signalé sur un autre site.
- Un fichier envoyé est récupéré à l’identique, et illisible pour l’hébergeur.
- Aucun nom de site, chemin ni mot de passe n’est présent en ligne.
- Sans connexion, le scan, le blanchiment et le nettoyage fonctionnent normalement.
- GhostRider et le mode autonome sont inchangés, hors correction du blanchiment.
