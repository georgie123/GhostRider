# <img src="interface/ressources/Fantome.svg" alt="Fantôme bleu de GhostRider" width="40" height="40" align="top"> &nbsp;GhostRider

**Français** · [English](README_EN.md)

GhostRider permet d'organiser le nettoyage, la surveillance et la protection de sites web.

Il fonctionne à partir de copies locales de vos sites web, en produisant des commandes de nettoyage et de protection à vérifier puis exécuter manuellement sur vos serveurs distants.
Aucune action automatique sur vos sites ou hébergements n'aura lieu.

GhostRider est totalement gratuit et open-source, distribué sous [licence GPL v3](LICENSE). 
Aucun abonnement à d'autres services tiers n'est proposé.
Une fois les copies locales de sites récupérées, le GhostRider peut fonctionner sans internet pour les analyser.

GhostRider ne remplace pas un anti-virus, il intervient <i>après</i> un piratage ou suspicion de piratage.
GhostRider ne remplace pas une IA, mais il va organiser l'analyse et économiser des tokens.

Un tri progressif des fichiers suspects/infectés/blanchis permettra de remonter les failles et origines des attaques, et GhostRider proposera une correction.

<p align="center">
  <a href="https://www.youtube.com/watch?v=xcC_SsI0SfU"><img src="ressources/images/video.png" alt="Voir sur YouTube la vidéo de démonstration de GhostRider" width="640"></a>
</p>

En vidéo : [le nettoyage complet d'un site Joomla piraté](https://www.youtube.com/watch?v=xcC_SsI0SfU) (2 min 45), ou [la version courte](https://www.youtube.com/shorts/uOWasUPTF10) (60 secondes).

## Sommaire

- [Démarrer](#démarrer)
- [Zone fantôme](#zone-fantôme)
- [Sites](#sites)
- [Scan fichiers](#scan-fichiers)
- [Diagnostics](#diagnostics)
  - [Consulter les résultats](#consulter-les-résultats)
  - [Envoyer des fichiers au blanchiment](#envoyer-des-fichiers-au-blanchiment)
- [Nettoyages](#nettoyages)
- [Retrouver les rapports et les paramètres](#retrouver-les-rapports-et-les-paramètres)
- [Code source et précautions](#Code-source-et-précautions)
- [Road map](#Road-map)
- [Licence](#licence)

## Démarrer

Télécharger [GhostRider.exe](https://github.com/georgie123/GhostRider/releases/latest/download/GhostRider.exe).

Seul ce fichier est nécessaire, à l'ouverture il crééra une base SQLite locale qui stockera vos configurations.

Lancez l'exécutable, votre anti-virus va probablement bloquer le GhostRider, insistez un peu.

Les captures de ce guide montrent la version principale de GhostRider avec un site de démonstration inspiré du dossier `_Site de test`.

## Zone fantôme

Choisir une *zone fantôme* : un dossier de travail dédié qui contiendra les copies des sites à analyser, hors synchronisation cloud et exclu de l'anti-virus.

Choisir le **Répertoire de blanchiment** dans cette zone, par exemple `_Fichiers blanchis`. Il est commun à tous les sites et n'est jamais vidé par l'interface. Les dossiers sélectionnés doivent déjà exister.

<p align="center">
  <a href="ressources/images/zone-fantome.png"><img src="ressources/images/zone-fantome.png" alt="Page Zone fantôme avec les dossiers de travail et de blanchiment" width="800"></a>
</p>

## Sites

Cliquer sur **Ajouter un site**, renseigner **Nom du site (personnalisable)** et choisir sa copie locale dans la zone fantôme, par exemple `_Site de test`. Ce sont les deux seuls champs obligatoires, présentés sur la même ligne.

Sous **Détails**, renseigner si nécessaire **Outil** et **Version** à gauche, puis **Hébergeur**, **Formule** et **Accès SSH** (Oui ou Non) à droite. Choisir l'outil avant sa version et l'hébergeur avant sa formule. La saisie dans une liste filtre ses propositions ; un champ vide indique **Non renseigné** ou **Non renseignée**. Ces champs sont facultatifs et décrivent le site : le scan lancé par l'interface reste ScanPur, et **Accès SSH = Non** n'empêche pas la production des commandes. Cliquer sur **Enregistrer la configuration**.

Chaque site utilise les dossiers communs de la *zone fantôme*.

<p align="center">
  <a href="ressources/images/sites.png"><img src="ressources/images/sites.png" alt="Page Sites avec le dossier et les détails du site de test" width="800"></a>
</p>

## Scan fichiers

Sélectionner un site enregistré puis lancer le scan. Un seul scan est exécuté à la fois, attendre sa fin avant d'en lancer un autre ou de fermer la fenêtre.

Le début du scan vide la sélection **Blanchir** ; les résultats sont rechargés à sa fin. Scan et copie au blanchiment sont mutuellement exclusifs : attendre la fin de l'un avant de lancer l'autre.

<p align="center">
  <a href="ressources/images/scan.png"><img src="ressources/images/scan.png" alt="Page Scan fichiers après l’analyse du site de test, avec le journal d’exécution" width="800"></a>
</p>

## Diagnostics

### Consulter les résultats

Choisir un site dans la carte **Résultats**. Si un seul site dispose de diagnostics, il est sélectionné automatiquement ; sinon, la liste affiche d'abord **Choisissez un site**. La mention **Répertoire du diagnostic** indique le dossier commun du site. La page consulte les deux classeurs de résultats du scan, dans cet ordre :

- **Gestion des fichiers suspects** : **Blanchir**, **Fichier suspect** et **Chemin destination blanchiment**, depuis le classeur de gestion des fichiers suspects. Seules les cases sont modifiables.
- **Rapport** : **Type**, **Catégorie** et **Chemin**, depuis le rapport Excel, en lecture seule.

Cliquer sur **Actualiser** pour relire les résultats, notamment après un scan ou la fermeture d’un classeur dans Excel. Revenir sur la page actualise aussi la consultation. Chaque tableau signale son propre classeur absent, vide, invalide ou inaccessible, sans masquer l’autre tableau ni les cartes. Le changement de site efface immédiatement les résultats du site précédent. Une actualisation conserve les choix de tri et remet les deux tableaux à leur première page.

### Envoyer des fichiers au blanchiment

Cocher **Blanchir**, puis **Envoyer au blanchiment**, sous Gestion à gauche. Les cases restent associées aux fichiers entre pages et tris ; l'envoi traite toute la sélection, y compris les pages non affichées. Actualiser ou changer de site efface la sélection. Sans sélection exploitable, l'envoi est désactivé. Les contrôles de pagination sont regroupés à droite sous chaque tableau.

<p align="center">
  <a href="ressources/images/diagnostics.png"><img src="ressources/images/diagnostics.png" alt="Page Diagnostics avec un fichier coché pour le blanchiment et le rapport de Scan fichiers" width="800"></a>
</p>

## Nettoyages

Choisir un site, cocher les fichiers voulus et cliquer sur **Produire le script de nettoyage**. Toutes les cases cochées sont prises en compte, y compris celles des autres pages après tri. Sans sélection, le bouton est désactivé. Actualiser, changer de site ou commencer un scan efface la sélection. La production est indisponible pendant un scan ou une copie au blanchiment.

<p align="center">
  <a href="ressources/images/nettoyages.png"><img src="ressources/images/nettoyages.png" alt="Page Nettoyages avec un fichier coché pour la production du script de nettoyage" width="800"></a>
</p>

Le bouton produit `Scan fichiers - Nettoyage.ztxt` dans le dossier des résultats. Les chemins non valides et les fichiers protégés, dont les `.htaccess`, sont exclus.

Ouvrir le fichier et exécuter son bloc dans un terminal SSH Bash à la racine du site distant. Le bloc présente une simulation et demande de saisir **CONFIRMER** avant de déplacer les fichiers dans la quarantaine distante. GhostRider conserve le lot associé au site.

Extrait du script produit pour deux fichiers. Les lignes `# […]` remplacent les parties non reproduites :

```bash
# SÉLECTION NETTOYAGES SCAN FICHIERS
# MISE EN QUARANTAINE : AUCUNE SUPPRESSION DIRECTE

CHEMIN_SITE="$PWD"
DOSSIER_QUARANTAINE="$HOME/Quarantaine Ghostrider $(date '+%Y-%m-%d - %H-%M-%S')"

ELEMENTS=(
    66dbb0975findex.php
    media/plg_editors_tinymce/js/btEFq.php
)

# […]

if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Tapez CONFIRMER pour déplacer ces éléments en quarantaine : " REPONSE < /dev/tty
    if [[ "$REPONSE" != "CONFIRMER" ]]; then
        echo "Annulé."
        exit 0
    fi

# […]

        if mv -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF" 2>/dev/null; then
            journaliser "[DÉPLACÉ EN QUARANTAINE] $CHEMIN_RELATIF"
```

De retour dans **Nettoyages**, choisir **Confirmer le nettoyage SSH** après avoir exécuté le bloc. GhostRider reprend la sélection d’origine et met en quarantaine les fichiers correspondants de la copie locale. Le dialogue précise le site, la copie locale et les fichiers concernés.

Pour exécuter le bloc plus tard, laisser le lot en attente. Il reste accessible après fermeture de GhostRider. Pour renoncer sans avoir exécuté le bloc, choisir **Annuler le lot**. Le nouveau script et le scan du même site redeviennent disponibles une fois le lot clos.

La liste **Quarantaine locale** donne accès aux fichiers déplacés. Sélectionner une ligne et choisir **Restaurer le fichier** pour le remettre à son emplacement d’origine. Si un fichier est déjà présent, GhostRider conserve les deux. Lancer **Scan fichiers** à la demande pour obtenir un nouveau diagnostic.

## Retrouver les rapports et les paramètres

Les rapports sont produits dans la zone fantôme, dans un sous-répertoire de `nom du dossier du site - Diagnostics`. Le cache reste directement dans ce dossier de diagnostics. Les résultats déjà présents à la racine restent en place.

Le chemin du répertoire des résultats apparaît dès le lancement, sous le bouton **Lancer le scan** et l’état de l’analyse, juste au-dessus de **Journal complet**. Les deux chemins utilisent la même petite police que la mention du stockage des configurations.

Dans le dossier de résultats utilisé par la version lancée, les sorties portant un ancien nom sont conservées dans un sous-répertoire d'archives. Les dossiers d’analyse que vous avez renommés pour les conserver ne sont pas parcourus.

Une alerte **LIGNE LONGUE — À VÉRIFIER** est un indice de priorité faible, à relire ; elle ne suffit pas à qualifier une backdoor ni à proposer une quarantaine. Les copies et le classeur de gestion permettent cette relecture. Les commandes de nettoyage proposées ne sont jamais exécutées par l’interface.

La sortie complète de chaque exécution est conservée dans `%LOCALAPPDATA%\GhostRider\journaux\`. La console intégrée montre les 3 000 dernières lignes.

Les paramètres sont conservés dans `%LOCALAPPDATA%\GhostRider\GhostRider.db`, indépendamment de l'emplacement du `.exe`. L'interface crée cette base si elle est absente et conserve les données existantes. Déplacer le `.exe` ne déplace pas les paramètres.

## Code source et précautions

L'intégralité du code est disponible, jusqu'à la fabrication de l'interface et l'usage d'un [mode autonome](ressources/MODE_AUTONOME.md).

Le [mode autonome](ressources/MODE_AUTONOME.md) est à manier avec précaution, son usage est surtout destiné à améliorer le scan principal en testant des scans personnalisés, mais il peut justement servir de base à la construction de votre propre scanner personnalisé.

Certaines fonctionnalités de l'interface et/ou du mode autonome sont encore en test (notamment la production de commandes SQL de nettoyage et de blocage de tables sensibles). Mais ce sera indiqué dans l'interface et tout comme le reste des fonctionnalités, aucune de ces commandes n'est automatiquement exécutée.


## Road map

En priorité :

- Réfléchir à la construction d'une base PostgreSQL de référence, hébergée en ligne : types de sites, structures, tables, configurations par défaut, etc.
- Réfléchir au stockage en ligne des fichiers infectés et blanchis, pour pouvoir à long terme les récupérer et en ajouter depuis GhostRider.

Ensuite :

- Clarifier les diagnostics en séparant les rapports des blanchiments (en 2 pages : "Diagnostics" pour le rapport et "Blanchiment" pour le blanchiment), et en regroupant/explicitant les soucis des fichiers suspects (détails déjà disponibles dans le rapport fichier, à interfacer proprement).
- Sécuriser le script SSH de nettoyage sur la base de fichiers témoins déterministes.
- Produire un script SSH de protection des répertoires et fichiers.
- Produire un script d'analyse BDD selon le type d'outil analysé.
- Chercher des fragments suspects dans les champs texte et JSON des bases de données, depuis la page Scan BDD.

## Licence

Copyright (C) 2026 georgie123

GhostRider est distribué sous [licence GNU GPL v3](LICENSE), sans aucune garantie.
