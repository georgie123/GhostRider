# GhostRider — interface utilisateur

L'interface permet de configurer plusieurs sites et de lancer un scan de leurs fichiers. Elle propose cinq pages : **Accueil**, **Configurations**, **Scan**, **Diagnostics** et **Nettoyages**. La version apparaît en bas du menu.

## Sommaire

- [Démarrer](#démarrer)
- [Accueil : préparer les dossiers communs](#accueil--préparer-les-dossiers-communs)
- [Configurations : enregistrer les sites](#configurations--enregistrer-les-sites)
- [Scan : lancer un scan](#scan--lancer-un-scan)
- [Diagnostics : consulter les résultats](#diagnostics--consulter-les-résultats)
  - [Envoyer des fichiers au blanchiment](#envoyer-des-fichiers-au-blanchiment)
- [Nettoyages : produire les commandes SSH](#nettoyages--produire-les-commandes-ssh)
- [Retrouver les rapports et les paramètres](#retrouver-les-rapports-et-les-paramètres)
- [En cas de difficulté](#en-cas-de-difficulté)

## Démarrer

Ouvrir `GhostRider.exe`, disponible dans `interface/dist/`. Seul ce fichier est à copier : aucun dossier compagnon ni installation de Python n'est nécessaire. Le démarrage peut prendre quelques secondes. La fenêtre s'ouvre maximisée. La mention **Version 1.0** apparaît en bas du menu.

Les scans Joomla, LimeSurvey et OwnCloud sont disponibles uniquement en [mode autonome](README_AUTONOME.md).

La page **Nettoyages** permet de produire les blocs de commandes SSH à copier-coller ; aucun script SSH n’est exécuté par l’interface.

## Accueil : préparer les dossiers communs

Choisir une **zone fantôme** : un dossier de travail dédié contenant les copies des sites à analyser, hors synchronisation cloud.

L'encart **Parcours** présente les étapes. L'encart orange **Qu’est-ce que la zone fantôme ?** explique l'organisation des dossiers. Les dossiers communs se règlent dans **Configuration principale**. Le chemin de **Stockage des configurations** apparaît en bas du menu gauche, juste au-dessus de la version ; le survol permet de lire le chemin complet.

Choisir le **répertoire de blanchiment** dans cette zone, par exemple `_Fichiers blanchis`. Il est commun à tous les sites et n'est jamais vidé par l'interface. Les dossiers sélectionnés doivent déjà exister.

Cliquer sur **Enregistrer la configuration commune**. Une seule configuration commune est permise. Après l'enregistrement, la page remonte en haut pour afficher la confirmation ou l'erreur.

## Configurations : enregistrer les sites

Cliquer sur **Ajouter un site**, renseigner **Nom du site (personnalisable)** et choisir sa copie locale dans la zone fantôme, par exemple `_Mon site piraté`. Les champs **Hébergeur** (Siteground ou Alwaysdata) et **Accès SSH** (Oui ou Non) sont facultatifs. Ils restent non renseignés pour les sites existants jusqu'à leur modification. Ce sont des renseignements : **Accès SSH = Non** n'empêche pas la production des commandes. Cliquer sur **Enregistrer la configuration**.

Pour modifier un site, le sélectionner dans la liste, changer ses renseignements et enregistrer. La confirmation apparaît en haut de page.

La carte **Site sélectionné** occupe toute la largeur, au-dessus de **Configuration du site sélectionné**. Les champs du nom et du dossier sont empilés à gauche ; Hébergeur et Accès SSH sont à droite. La liste affiche le nom du site sans son identifiant interne.

Sous ces cartes, **Configurations enregistrées** présente la configuration principale et chaque site dans des encarts distincts. La carte principale est grisée ; cliquer sur la carte d’un site sélectionne ce site dans la liste et remplit ses champs de modification. Ils se disposent de gauche à droite, puis sur plusieurs lignes selon l'espace disponible. Ces informations sont actualisées après enregistrement.

Chaque site utilise les dossiers communs de l'accueil. Les dossiers des sites, des fichiers blanchis et des analyses doivent rester distincts et ne pas se chevaucher.

## Scan : lancer un scan

Sélectionner un site enregistré puis cliquer sur **Lancer le scan**. Les messages apparaissent pendant l'analyse en blanc dans une console à fond noir. Un seul scan est exécuté à la fois ; attendre sa fin avant d'en lancer un autre ou de fermer la fenêtre.

En bas de Scan, les cartes **Diagnostics disponibles** présentent les résultats existants et leur date. Cliquer sur une carte ouvre **Diagnostics**, sélectionne le site et charge ses tableaux. Les cartes sont actualisées à la fin du scan. Leur fonctionnement est décrit dans [Diagnostics](#diagnostics--consulter-les-résultats).

Pendant l'analyse, les enregistrements sont désactivés. Ne pas lancer un scan du même site simultanément en mode autonome. La page **Diagnostics** permet de consulter les résultats enregistrés.

Le début du scan vide la sélection **Blanchir** ; les résultats sont rechargés à sa fin. Scan et copie au blanchiment sont mutuellement exclusifs : attendre la fin de l'un avant de lancer l'autre.

## Diagnostics : consulter les résultats

Choisir un site dans la carte **Résultats**, dont la liste affiche initialement **Choisissez un site**. La mention **Répertoire des diagnostics** indique le dossier commun du site. La page consulte les deux classeurs de résultats du scan, dans cet ordre :

- **Gestion des fichiers suspects** : **Blanchir**, **Fichier suspect** et **Chemin destination blanchiment**, depuis le classeur de gestion des fichiers suspects. Seules les cases sont modifiables.
- **Rapport** : **Type**, **Catégorie** et **Chemin**, depuis le rapport Excel, en lecture seule.

Chaque tableau affiche au maximum **10 lignes par page**. Utiliser **Précédent** et **Suivant** pour parcourir les résultats. Le numéro de page et le total de lignes sont affichés sous chaque tableau. Cliquer sur un en-tête pour trier toutes les lignes de ce tableau, dans un sens ou dans l’autre ; le tri revient à la première page. À la sélection d’un site, l’ordre initial est celui du classeur Excel.

Survoler une cellule pour lire un chemin complet. Le nom du dossier local du site détermine la destination, même si son nom affiché est différent.

Les cartes **Diagnostics disponibles** présentent les résultats des scans des sites enregistrés, y compris le site courant, même sans sélection préalable dans « Résultats ». Cliquer sur une carte sélectionne le site et charge ses tableaux. Ces cartes ne lancent aucun scan. Les erreurs d’inventaire sont affichées à côté des résultats disponibles. Les résultats Joomla, LimeSurvey et OwnCloud se consultent en mode autonome.

La date du scan apparaît sur les cartes de Scan, Diagnostics et Nettoyages, ainsi que dans l’encart **Résultats** du site choisi. Elle est affichée sous la forme **14 nov 2026 à 9h36**, à partir de la date inscrite dans le rapport texte. Un blanchiment ou une production de commandes ne change pas cette date. Si le rapport est absent ou sa date illisible, la mention **Date du scan indisponible** apparaît.

Cliquer sur **Actualiser** pour relire les résultats, notamment après un scan ou la fermeture d’un classeur dans Excel. Revenir sur la page actualise aussi la consultation. Chaque tableau signale son propre classeur absent, vide, invalide ou inaccessible, sans masquer l’autre tableau ni les cartes. Le changement de site efface immédiatement les résultats du site précédent. Une actualisation conserve les choix de tri et remet les deux tableaux à leur première page.

### Envoyer des fichiers au blanchiment

Cocher **Blanchir**, puis **Envoyer au blanchiment**, sous Gestion à gauche. Les cases restent associées aux fichiers entre pages et tris ; l'envoi traite toute la sélection, y compris les pages non affichées. Actualiser ou changer de site efface la sélection. Sans sélection exploitable, l'envoi est désactivé. Les contrôles de pagination sont regroupés à droite sous chaque tableau.

La confirmation affiche exactement :

> Vous êtes sur le point de copier des fichiers suspects dans votre répertoire de blanchiment. Cette manœuvre n'est pas sensible en soi, mais il vous appartient de vérifier l'innocuité des fichiers à blanchir.

Choisir **Envoyer au blanchiment** ou **Annuler**. Fermer annule aussi, sans copie. Confirmer autorise le remplacement des destinations existantes sans second dialogue. La copie conserve l'arborescence attendue dans le blanchiment commun, sans déplacer ni modifier les sources ou le rapport. Les lignes des fichiers effectivement copiés sont retirées du classeur de gestion ; celles des copies échouées restent présentes. Les tableaux sont rechargés après l’opération. Si le classeur est verrouillé ou ne peut pas être enregistré, le bilan le précise séparément des copies réussies ; fermer Excel puis actualiser les résultats. Les caches sont conservés. Le bilan distingue réussites et échecs partiels. Les prochains scans prennent en compte le blanchiment ; aucun scan n'est lancé automatiquement après la copie.

## Nettoyages : produire les commandes SSH

Le bloc **Grands principes** rappelle qu'aucun nettoyage automatique n'est réalisé en production ou en zone fantôme. La page **Nettoyages** présente « Résultats », « Gestion des fichiers infectieux » et les cartes « Diagnostics disponibles ». Elle lit le même classeur de gestion que Diagnostics. La sélection, le tri et la pagination de dix lignes au maximum sont propres à cette page. Le titre « fichiers infectieux » ne change pas la qualification des fichiers par le scan.

Choisir un site, cocher les fichiers voulus et cliquer sur **Produire le script de nettoyage**. Toutes les cases cochées sont prises en compte, y compris celles des autres pages après tri. Sans sélection, le bouton est désactivé. Actualiser, changer de site ou commencer un scan efface la sélection. La production est indisponible pendant un scan ou une copie au blanchiment.

Deux fichiers texte `.ztxt` sont écrits dans le dossier des résultats du scan : un fichier de nettoyage (quarantaine des fichiers suspects) et un fichier de correction des `.htaccess` (sauvegarde puis correction hors racine). Ils remplacent les fichiers de même nom. Les fichiers protégés, les chemins non valides et le `.htaccess` racine sont exclus et signalés. Un bloc sans cible l'indique sans proposer d'opération ; si aucune cible n'est admissible, aucun fichier n'est produit. Les scripts `.sh` existants sont conservés. Les `.ztxt` sont produits uniquement par ce bouton, jamais automatiquement en fin de scan.

La fenêtre **Fichiers de commandes produits** présente les noms des fichiers créés, sans leurs chemins complets, dans un récapitulatif centré et espacé, puis **Aucune commande n'a été exécutée.** Cliquer sur **Ouvrir le dossier** pour retrouver ces fichiers ou **Fermer** pour fermer le bilan. Les erreurs et les productions partielles sont indiquées séparément. La génération ne modifie ni les sources ni les rapports ni les lignes du classeur.

L'utilisateur humain ouvre le fichier `.ztxt` voulu et colle son bloc complet dans un terminal SSH **Bash**, après s'être placé à la racine du site. Le serveur doit disposer des commandes usuelles et des droits nécessaires au déplacement des fichiers et à l'écriture dans le répertoire personnel. Aucun script auxiliaire ni installation de GhostRider ou Python sur le serveur n'est nécessaire. Le bloc présente la simulation, puis attend la saisie exacte **CONFIRMER** avant toute modification. Une réponse différente annule. Le nettoyage déplace les fichiers en quarantaine sous `$HOME`, avec un journal, sans suppression définitive ; la correction des `.htaccess` conserve une sauvegarde préalable.

GhostRider ne reçoit pas le résultat de l'exécution distante. Pour constater les changements, actualiser manuellement la copie locale du site puis lancer un nouveau scan.

## Retrouver les rapports et les paramètres

Les rapports sont produits dans la zone fantôme, dans un sous-répertoire de `nom du dossier du site - Diagnostics`. Le cache reste directement dans ce dossier de diagnostics. Les résultats déjà présents à la racine restent en place.

Le chemin du répertoire des résultats apparaît dès le lancement, sous le bouton **Lancer le scan** et l’état de l’analyse, juste au-dessus de **Journal complet**. Les deux chemins utilisent la même petite police que la mention du stockage des configurations.

Dans le dossier de résultats utilisé par la version lancée, les sorties portant un ancien nom sont conservées dans un sous-répertoire d'archives. Les dossiers d’analyse que vous avez renommés pour les conserver ne sont pas parcourus.

Une alerte **LIGNE LONGUE — À VÉRIFIER** est un indice de priorité faible, à relire ; elle ne suffit pas à qualifier une backdoor ni à proposer une quarantaine. Les copies et le classeur de gestion permettent cette relecture. Les commandes de nettoyage proposées ne sont jamais exécutées par l’interface.

La sortie complète de chaque exécution est conservée dans `%LOCALAPPDATA%\GhostRider\journaux\`. La console intégrée montre les 3 000 dernières lignes.

Les paramètres sont conservés dans `%LOCALAPPDATA%\GhostRider\GhostRider.db`, indépendamment de l'emplacement du `.exe`. L'interface crée cette base si elle est absente et conserve les données existantes. Déplacer le `.exe` ne déplace pas les paramètres.

## En cas de difficulté

Si l'enregistrement échoue, lire le message en haut de page et vérifier les dossiers sélectionnés. Si un scan échoue, consulter les messages d'exécution et le journal complet.

Si la base contient plusieurs configurations ou présente une structure incompatible, l'interface le signale sans supprimer ni fusionner les données. Si une autre instance est déjà ouverte, revenir à sa fenêtre ; si elle ne répond plus, la fermer dans le Gestionnaire des tâches.
