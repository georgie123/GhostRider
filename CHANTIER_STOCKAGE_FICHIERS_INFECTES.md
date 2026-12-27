# Chantier stockage des fichiers infectés

**État au 27 décembre 2026 : réflexion en cours, rien n’est développé. Les choix marqués « Proposition » ne sont pas validés.**

Porte sur la partie « fichiers infectés » de cette entrée de la [road map](README.md#road-map) : « Réfléchir au stockage en ligne
des fichiers infectés et blanchis, pour pouvoir à long terme les récupérer et en ajouter depuis GhostRider. »

## Sommaire

- [Objectif](#objectif)
- [Hors de ce chantier](#hors-de-ce-chantier)
- [Décisions prises](#décisions-prises)
- [Point de départ](#point-de-départ)
- [Questions à trancher](#questions-à-trancher)
- [Où stocker les fichiers](#où-stocker-les-fichiers)
- [Forme des fichiers en ligne](#forme-des-fichiers-en-ligne)
- [Envoi et récupération](#envoi-et-récupération)
- [Sécurité](#sécurité)
- [Données personnelles et secrets](#données-personnelles-et-secrets)
- [Règles à respecter](#règles-à-respecter)

## Objectif

Conserver en ligne le contenu des fichiers infectés, pour les retrouver plus tard, les étudier et améliorer les motifs de
recherche.

## Hors de ce chantier

- **Empreintes et verdicts en base :** traités dans une autre discussion. Ici, l’empreinte SHA-256 sert seulement à nommer
  les fichiers et à vérifier leur contenu.
- **Fichiers blanchis :** le scan n’a besoin que de leur empreinte. Leur stockage n’est pas étudié ici.
- **Base de référence des outils web :** première entrée prioritaire de la road map, traitée à part.

Les réflexions déjà écrites sur les empreintes, les verdicts et les fichiers blanchis, dont le défaut qui fait qu’un blanchiment
peut en effacer un autre, restent lisibles dans la
[première version de ce chantier](https://github.com/georgie123/GhostRider/blob/acc051799c8de1d1cbc8a662b442db768197cf62/CHANTIER_STOCKAGE_EN_LIGNE.md).

## Décisions prises

- 27 décembre 2026 : réserver ce stockage à l’auteur pour commencer. L’ouvrir à d’autres demanderait un serveur intermédiaire,
  des comptes et une validation des ajouts.
- 27 décembre 2026 : enregistrer les empreintes en base, et traiter ce sujet séparément.
- 27 décembre 2026 : stocker aussi le contenu des fichiers infectés dans PostgreSQL, dans un champ `bytea`, avec une taille
  maximale par fichier. La suite de la réflexion rejoint la discussion sur la base PostgreSQL.

## Point de départ

- Les fichiers d’un nettoyage confirmé sont dans `_Quarantaine GhostRider`, par site et par lot. L’auteur les a cochés, puis a
  confirmé le nettoyage : c’est la source la plus sûre.
- Les `.htaccess` et les fichiers de configuration protégés ne vont jamais en quarantaine.
- Les fichiers suspects d’un scan sont seulement des alertes. Ils ne sont pas tous infectés.
- Un fichier restauré depuis la quarantaine n’était peut-être pas infecté.

## Questions à trancher

| N° | Question | Proposition |
| --- | --- | --- |
| 1 | Quelle taille maximale par fichier ? | À fixer d’après les quarantaines existantes |
| 2 | Quel hébergeur PostgreSQL, dans quel pays et à quel coût ? | À comparer : espace inclus, sauvegardes et conditions sur les fichiers malveillants |
| 3 | Quels fichiers envoyer ? | Seulement ceux en quarantaine confirmée |
| 4 | Chiffrer les fichiers avant l’envoi ? | Oui, avec une [clé de secours](#sécurité) |
| 5 | Garder le nom d’origine en ligne ? | Oui, le nom seul ; ni site ni chemin |
| 6 | Que faire des fichiers déjà en quarantaine ? | Les proposer à l’envoi, sans rien envoyer automatiquement |
| 7 | Comment retirer un fichier envoyé par erreur ? | Hors de GhostRider, directement dans la base |

## Où stocker les fichiers

| Solution | Avantages | Inconvénients |
| --- | --- | --- |
| A. Stockage objet privé, compatible S3 | Prévu pour de nombreux fichiers, changement d’hébergeur possible | Un service de plus à ouvrir et à payer |
| B. Dans PostgreSQL | Un seul service | Base et sauvegardes vite volumineuses |
| C. Dépôt GitHub privé | Déjà utilisé pour le projet | Pas prévu pour cet usage, risque de signalement, historique difficile à effacer |
| D. Hébergement web classique | Souvent déjà payé | Antivirus de l’hébergeur, risque de suspension, fichiers exécutables en cas d’erreur |

**Solution retenue : B, PostgreSQL.** L’auteur est seul à l’utiliser, et les fichiers infectés sont le plus souvent de petits
scripts : volume à vérifier dans les quarantaines existantes. S’il devenait trop grand, les contenus pourraient passer dans un
stockage objet, en gardant les empreintes en base.

Lire les conditions de l’hébergeur avant de choisir : le chiffrement ne dispense pas de respecter ses règles.

## Forme des fichiers en ligne

- **Chiffrés sur le poste, avant l’envoi :** l’hébergeur ne voit jamais de code malveillant en clair.
- **Identifiés par leur empreinte :** un même fichier trouvé sur plusieurs sites n’est stocké qu’une fois.
- **Contenu dans une table à part :** consulter les empreintes et les noms ne lit pas les contenus.
- **Taille maximale :** un fichier plus gros est refusé, et le bilan l’indique. Son empreinte reste enregistrée.

## Envoi et récupération

- **Envoi :** depuis « Quarantaine locale », dans la page Nettoyages, sur sélection et après confirmation. Le message donne le
  nombre de fichiers et leur taille totale.
- **Envoi interrompu :** il peut être repris, sans doublon.
- **Récupération :** déchiffrer, vérifier l’empreinte, puis écrire dans un répertoire dédié de la zone fantôme.
- **Après récupération :** ne jamais ouvrir ni exécuter le fichier, ni le remettre dans la copie d’un site.

## Sécurité

- **Aucun secret dans l’exécutable ni dans le dépôt.** L’auteur saisit ses accès dans l’interface. Ils sont chiffrés par
  Windows, comme les mots de passe de Scan BDD.
- **Connexion chiffrée**, avec vérification du certificat du serveur, et compte limité aux tables nécessaires.
- **Clé de chiffrement à sauvegarder :** Windows lie ses secrets à une session et à un poste. Sans copie de la clé, les fichiers
  en ligne sont perdus en cas de panne. Prévoir une clé de secours, conservée hors du poste.
- **Méthode éprouvée :** utiliser une bibliothèque de chiffrement reconnue, jamais un procédé écrit pour GhostRider.

## Données personnelles et secrets

- **Accès dans un fichier infecté :** une copie comme `configuration.php.bak` peut contenir des mots de passe. Avertir si le nom
  ou le contenu évoque un accès, et laisser le fichier décoché.
- **Site d’origine :** ni nom de site, ni domaine, ni hébergeur, ni chemin en ligne.

## Règles à respecter

- Rien n’est envoyé sans sélection ni confirmation.
- Rien n’est supprimé en ligne depuis GhostRider.
- Sans réglage ou sans connexion, GhostRider fonctionne exactement comme aujourd’hui.
