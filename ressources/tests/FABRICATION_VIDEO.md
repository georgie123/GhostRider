# Fabrication de la vidéo du test d’interface

**Quand une vidéo de [test_interface_1.py](test_interface_1.py) est demandée, dérouler cette procédure en entier et livrer la vidéo.** Ne pas se limiter à expliquer la méthode. S’arrêter seulement aux [moments qui demandent l’utilisateur](#quand-solliciter-lutilisateur) et dans les [cas d’arrêt](#cas-darrêt).

## Sommaire

- [Résultat à livrer](#résultat-à-livrer)
- [Langue de la vidéo](#langue-de-la-vidéo)
- [Quand solliciter l’utilisateur](#quand-solliciter-lutilisateur)
  - [Comment le prévenir](#comment-le-prévenir)
- [Prérequis](#prérequis)
- [Choix de présentation](#choix-de-présentation)
  - [Textes d’action](#textes-daction)
  - [Défilement des pages](#défilement-des-pages)
- [Règles de confidentialité](#règles-de-confidentialité)
- [Procédure](#procédure)
  - [1. Contrôler le poste](#1-contrôler-le-poste)
  - [2. Prévenir et obtenir le départ](#2-prévenir-et-obtenir-le-départ)
  - [3. Filmer le test](#3-filmer-le-test)
  - [4. Flouter](#4-flouter)
  - [5. Trier et contrôler les images](#5-trier-et-contrôler-les-images)
  - [6. Monter la vidéo](#6-monter-la-vidéo)
  - [7. Contrôler et livrer](#7-contrôler-et-livrer)
  - [8. Nettoyer après validation](#8-nettoyer-après-validation)
- [Vidéo provisoire](#vidéo-provisoire)
- [Version en portrait](#version-en-portrait)
- [Cas d’arrêt](#cas-darrêt)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Adapter les outils](#adapter-les-outils)

## Résultat à livrer

Un fichier MP4 dans `ressources/videos` de `GhostRider`, qui remplit toutes ces conditions :

- le test est montré dans l’ordre, de l’ouverture de GhostRider jusqu’à la mise en quarantaine locale des deux fichiers, puis dans Scan BDD si l’édition filmée a cette page. La préparation du test et la restauration finale ne sont pas montrées ;
- aucun mot sensible n’est lisible, et les fenêtres restent reconnaissables ;
- la vidéo est un enchaînement de captures fixes, avec un [texte d’action](#textes-daction) en bas et une musique d’ambiance discrète : environ 2 min 30, 15 Mo, 1440 × 912 ;
- elle a été contrôlée image par image avant la livraison.

Une version courte en portrait, pour LinkedIn et Facebook, se fabrique à partir du même tournage : voir [Version en portrait](#version-en-portrait). Ne pas la fabriquer tant que l’utilisateur ne la demande pas.

## Langue de la vidéo

**Faire uniquement la vidéo en français.** La vidéo en anglais est reportée : ne pas la fabriquer ni la proposer tant que l’utilisateur ne la demande pas. Le test complet en anglais est facultatif lui aussi : il ne conditionne pas une publication.

Une vidéo montre GhostRider dans une seule langue. Les outils acceptent déjà les deux :

| Langue | Valeur de `$l` | Vidéo de `master` | Vidéo de `dev` |
| --- | --- | --- | --- |
| Français | `fr` | `GhostRider - Test interface.mp4` | `GhostRider-Dev - Test interface.mp4` |
| Anglais | `en` | `GhostRider - Interface test.mp4` | `GhostRider-Dev - Interface test.mp4` |

**Le nom de la vidéo commence toujours par celui de l’édition filmée**, `GhostRider` ou `GhostRider-Dev`. La vidéo à montrer au public est celle de `master`. Filmer `dev` seulement si l’utilisateur le demande.

- Si l’utilisateur ne précise pas la langue, faire la vidéo en français.
- Pour une future vidéo en anglais, GhostRider et les cartons sont en anglais. FileZilla et Windows restent en français, ce que le carton de titre indique.
- L’anglais demande un exécutable bilingue, en version 1.6 au minimum. `controler.py` le vérifie.
- Le test remet lui-même la langue choisie par l’utilisateur dans GhostRider. La fenêtre déjà ouverte à la fin du test reste dans la langue filmée jusqu’à sa fermeture.

## Quand solliciter l’utilisateur

Le test ne peut pas être mené sans lui. Annoncer ces moments **dès le départ**, puis signaler chacun d’eux au moment où il arrive :

| Moment | Ce que l’utilisateur doit faire | Où |
| --- | --- | --- |
| Avant le lancement | Donner son accord, puis ne plus toucher au clavier ni à la souris | Fenêtre de suivi |
| Départ du test | Relire le site et les dossiers affichés, puis taper **OUI** et appuyer sur **Entrée** | Console du test |
| Suppressions dans FileZilla | Valider les dialogues de suppression, du dossier distant puis du dossier local, s’ils apparaissent | Écran filmé |
| Nettoyage SSH | Exécuter le script de nettoyage sur le serveur de test (taper `CONFIRMER`, ou `CONFIRM` en anglais), vérifier son bilan, joindre une capture d’écran du terminal dans la fenêtre de suivi, puis appuyer sur **Entrée** | Terminal SSH, puis console du test |
| Vidéo livrée | La regarder en entier et dire si elle convient | `ressources/videos` |
| Nettoyage final | Accepter la suppression des captures non floutées | Fenêtre de suivi |

### Comment le prévenir

1. **Vérifier que la fenêtre où il doit lire ou répondre est visible**, à chaque sollicitation :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "ressources\outils_video\visible.py"
   ```

   La fenêtre de suivi est celle où l’utilisateur reçoit les messages et répond. Si la console du test est dans un autre programme, le contrôler aussi, par exemple avec `--programme pycharm64.exe`.

2. Agir selon la réponse :

   | Réponse | Action |
   | --- | --- |
   | `VISIBLE` | Continuer |
   | `NON VISIBLE`, fenêtre réduite ou recouverte | Relancer avec `--montrer`, qui la remet au-dessus sans prendre le clavier |
   | `NON VISIBLE`, sur l’écran filmé | Avant le lancement, demander de la déplacer sur un autre écran. Pendant le test, ne pas la déplacer : elle apparaîtrait dans la vidéo |
   | `Fenêtre introuvable` | Ne pas lancer le test tant que l’utilisateur n’a pas un endroit visible où répondre |

3. Si la console du test est un onglet de terminal, **afficher cet onglet** : une fenêtre visible peut contenir un onglet caché.
4. Écrire un message court qui commence par **« Action nécessaire »** et précise quoi faire, où, et comment signaler que c’est fait.
5. Attendre sa réponse ou la reprise du test. Ne jamais valider un dialogue ni appuyer sur Entrée à sa place, et ne jamais supposer que c’est fait.

## Prérequis

- **Écran filmé :** `DISPLAY1`, en 2880 × 1800 avec une échelle de 200 %, libre de toute autre fenêtre.
- **Deuxième écran obligatoire :** il reçoit la fenêtre de suivi, PyCharm, la console du test et le navigateur. Le test seul fonctionne avec un écran, mais pas le tournage : ces fenêtres seraient filmées ou recouvertes. S’il n’y a qu’un écran, demander à l’utilisateur d’en brancher un deuxième et ne pas filmer avant.
- **Test :** les conditions de la partie « Lancer le test » du README des tests.
- **Scan BDD, si l’édition filmée a cette page :** les conditions de la partie « Base de test pour Scan BDD » du README des tests. `controler.py` affiche le nom de la base et le nombre de contenus attendus.
- **Premier passage :** filmer de préférence un test déjà réussi dans la même langue, avec le même exécutable. Avec l’accord de l’utilisateur, on peut filmer dès le premier passage pour lui éviter un test de plus. Dans ce cas, le prévenir qu’un échec oblige à refaire la prise, et ne garder la vidéo que si le test réussit jusqu’au bout.
- **Windows :** Windows 11, Windows PowerShell 5.1 (`powershell.exe`) et la reconnaissance de texte en français. Aucun logiciel vidéo à installer.
- **Alimentation :** poste branché sur le secteur, du tournage jusqu’à la fin du floutage.
- **Notifications :** « Ne pas déranger » activé pendant le tournage.
- **Arborescence de l’Explorateur :** les dossiers personnels épinglés ou récents sont repliés, désépinglés ou ajoutés à la liste des mots à flouter.

Les outils sont dans `ressources/outils_video/` de `GhostRider`, un dossier local ignoré par Git : leurs listes contiennent les mots à masquer. Ils ne sont pas fournis avec le dépôt.

| Fichier | Rôle |
| --- | --- |
| `controler.py` | Vérifie les deux écrans, l’alimentation, les témoins et les outils, sans rien modifier |
| `visible.py` | Vérifie que la fenêtre où l’utilisateur doit répondre est visible |
| `filmer.py` | Lance `test_interface_1.py` sans le modifier, en imposant `DISPLAY1`, quelle que soit la place de PyCharm sur les autres écrans |
| `etapes.py` | Contient les textes d’action, date chaque étape du test dans `etapes.json` et fait défiler les pages de GhostRider |
| `capture.py` | Capture `DISPLAY1` à chaque changement, environ une fois par seconde, et dès qu’une fenêtre ou un dialogue apparaît |
| `commun.ps1` | Liste des mots sensibles et lecture du texte |
| `reduire.py` | Réduit les captures sans les flouter, pour une [vidéo provisoire](#vidéo-provisoire) seulement |
| `flouter.ps1` | Écarte les images de transition, masque les fenêtres étrangères et floute les mots sensibles ; retire les deux lignes internes des listes |
| `relire.ps1` | Cherche les mots sensibles et les lignes internes restants |
| `planche.ps1` | Réunit plusieurs images numérotées pour le contrôle visuel |
| `terminal.py` | Prépare les cinq images du nettoyage SSH à partir d’une capture du terminal |
| `raisons.py` | Photographie le Rapport de GhostRider et le classeur Excel, hors des écrans, et surligne les raisons |
| `portrait.py` | Compose les images, les cartons et le montage de la version en portrait |
| `masquer.py` | Masque à la main une zone oubliée d’une image floutée |
| `cartons.ps1` | Crée les cartons de titre, de nettoyage SSH, de contrôle sur le serveur, de scan de la base et de fin |
| `monter.py` | Écarte la préparation du test, puis calcule l’ordre, la durée et le texte de chaque image |
| `musique.py` | Compose la musique d’ambiance, à la durée exacte de la vidéo |
| `assembler.ps1` | Dessine le bandeau de texte sous chaque image et produit le MP4, avec la musique |

## Choix de présentation

- **Ne flouter que les mots nécessaires**, jamais une fenêtre, un volet ou une console en entier.
- FileZilla doit être reconnaissable : menus, barre d’outils, journal, colonnes et dossiers du test restent visibles.
- Dans l’Explorateur, la barre d’adresse et l’arborescence de gauche restent visibles, sauf les mots sensibles.
- La console du scan reste lisible.
- FileZilla et GhostRider sont toujours montrés en plein écran. Une autre fenêtre du test visible seule, comme l’Explorateur, est centrée. `flouter.ps1` applique ces deux règles.
- **Deux lignes internes de la zone fantôme n’apparaissent jamais :** un dossier et une archive, nommés dans `commun.ps1` (`$ligneDossier` et `$ligneArchive`). `flouter.ps1` les retire des listes de FileZilla et de l’Explorateur, remonte les lignes suivantes et efface le total affiché sous la liste. Seules les images changent : ne jamais déplacer, masquer ni supprimer ces éléments sur le poste.
- **Tout ce qui apparaît doit pouvoir être lu.** `monter.py` affiche chaque dialogue au moins 5 secondes et chaque menu ou liste au moins 2 secondes.
- **Le nettoyage SSH est montré** et annoncé par un carton « Nettoyage SSH » sans autre texte. Ne pas écrire « Pause » ni « étape non filmée ». Il est tiré d’une capture d’écran du terminal de l’hébergeur, après l’exécution réelle : seul le terminal est montré, jamais la page du navigateur.
- **La raison de l’infection est montrée** juste après « 5 fichiers suspects trouvés », en paysage comme en portrait : le tableau Rapport, avec les lignes `BACKDOOR` surlignées en jaune, puis le classeur Excel, avec les anomalies surlignées. Ces deux images viennent de `raisons.py`, pas de la capture du test.
- **Après le nettoyage SSH, la vidéo retourne dans FileZilla** pour constater la disparition des deux fichiers. Un carton « Contrôle sur le serveur » l’annonce et chacun des deux dossiers reste 4 secondes à l’écran.
- **La vidéo s’adresse à un futur utilisateur.** Dans la vraie vie, son site est déjà en ligne, avec des fichiers infectés. Ne pas montrer ce qui sert seulement à préparer le test : la suppression et l’envoi du site dans FileZilla, puis le vidage de `_Fichiers blanchis`. La vidéo commence donc à l’ouverture de GhostRider. `monter.py` écarte ces images lui-même. De même, le nettoyage s’arrête sur « 2 fichier(s) déplacé(s) dans la quarantaine locale », avant le dialogue « Restaurer le fichier » : `monter.py` écarte aussi cette restauration.
- **Scan BDD est montré après le nettoyage des fichiers**, si l’édition filmée a cette page. Un carton « Scan de la base de données » l’annonce. La vidéo montre le choix de la base, la liste des tables, puis la recherche et les contenus suspects.
- La musique d’ambiance est celle de `musique.py`, choisie par l’utilisateur : la même dans les deux langues, à faible volume. Elle est entièrement synthétisée, donc sans licence ni auteur à citer. Ne pas la remplacer par un morceau existant sans vérifier sa licence.
- Dans un chemin, seul le nom d’utilisateur est masqué : `C:\Users\█████\_Zone fantôme`.
- Les cartons sont dans la langue de la vidéo. Ils ont un fond blanc, des bandeaux et un titre bleus. Sur tous les cartons, le fantôme GhostRider est géant, coupé par le bord droit : un seul de ses yeux est visible. Le texte est à gauche. Ne pas utiliser de fond gris uni.
- Le carton de fin affiche les adresses https://github.com/georgie123/GhostRider et https://hg-map.fr/, en paysage comme en portrait.
- Le carton de titre affiche seulement « GhostRider », la version et la date. Ne pas y écrire « Test d’interface ».

### Textes d’action

Un texte court décrit en permanence l’action en cours, en bas de la vidéo :

- **Emplacement :** un bandeau de 60 pixels ajouté **sous** l’image, qui ne cache donc rien. La vidéo passe de 1440 × 852 à 1440 × 912. Ne pas poser le texte sur la capture : il cacherait la file de FileZilla ou le bas du menu de GhostRider.
- **Style :** fond au bleu des cartons, texte blanc sur une seule ligne, aligné à gauche, assez grand pour être lu sur un petit écran.
- **Rédaction :** 60 caractères au plus, sans point final. **Décrire, jamais à l’impératif**, y compris dans les titres et les descriptions publiés avec la vidéo. Trois formes conviennent, selon la plus courte et la plus claire : l’infinitif (« Vérifier… »), un nom (« Vérification de… ») ou l’indicatif avec un sujet (« GhostRider vérifie… »). Ne jamais écrire « Vérifie… » ou « Affiche… » sans sujet : le texte se lit alors comme un ordre. Écrire pour un futur utilisateur : dire ce qui se passe et pourquoi, pas quel bouton est cliqué.
- **Confidentialité :** aucun chemin complet, nom de connexion, serveur ou nom de personne.
- **Rythme :** le texte change avec l’action, jamais au milieu d’un dialogue, et reste au moins 2 secondes. Il reste affiché pendant les attentes accélérées.
- **Cartons :** ils occupent toute la hauteur, sans bandeau.
- **Fabrication :** `filmer.py` note l’heure de chaque étape dans `etapes.json`. `monter.py` en déduit le texte de chaque image et `assembler.ps1` le dessine. Rien n’est à saisir à la main. Pour corriger un texte, modifier `TEXTES` dans `etapes.py`, puis refaire le montage.

Textes à utiliser, dans l’ordre de la vidéo :

| Action montrée | Texte |
| --- | --- |
| GhostRider, Zone fantôme | Vérification de l’emplacement de la zone fantôme |
| GhostRider, Sites | Vérification de la configuration du site |
| GhostRider, Scan | Analyse de la copie locale du site |
| Explorateur, Diagnostics et Scan fichiers | Résultats produits par l’analyse |
| GhostRider, Diagnostics | 5 fichiers suspects trouvés |
| Tableau Rapport, lignes surlignées | Pourquoi ces fichiers sont suspects |
| Classeur Excel, anomalies surlignées | Un fichier Excel détaille chaque anomalie |
| GhostRider, cases et dialogue de blanchiment | Blanchiment de 3 fichiers reconnus comme sains |
| Explorateur, copies blanchies | Les 3 fichiers blanchis sont bien présents |
| GhostRider, Nettoyages | Préparation du script de nettoyage des 2 fichiers infectés |
| Terminal SSH | Met les 2 fichiers infectés en quarantaine sur le serveur |
| FileZilla, contrôle du serveur | Les 2 fichiers ont disparu du serveur |
| GhostRider, confirmation du nettoyage | GhostRider met aussi leur copie locale en quarantaine |
| GhostRider, Scan BDD, liste des tables | Liste des tables de la base, lue sans rien modifier |
| GhostRider, Scan BDD, recherche | Recherche de contenus suspects dans toute la base |
| GhostRider, Scan BDD, résultats | Chaque contenu suspect est situé, avec un extrait |

### Défilement des pages

`filmer.py` le fait pendant le tournage, sans modifier `test_interface_1.py`. La console indique, pour chaque page, le nombre de pas ou « entière à l’écran ».

Quand une page de GhostRider dépasse l’écran, sa barre de défilement est visible à droite. Toute la page est alors montrée au spectateur :

- **Mouvement :** descendre lentement jusqu’en bas, s’y arrêter 2 secondes, puis revenir en haut.
- **Vitesse :** avancer par petits pas, avec une pause d’au moins 1,5 seconde à chaque pas. `capture.py` prend environ une image par seconde : un défilement continu serait saccadé ou perdu. Deux pas successifs gardent une partie commune, pour que l’œil suive.
- **Moment :** une seule fois par page, quand son contenu est complet, donc après le choix du site dans Sites, Diagnostics et Nettoyages, à la fin de la recherche dans Scan BDD, et avant de cocher des cases ou d’ouvrir un dialogue.
- **Limites :** seulement la barre de la page de GhostRider. Ne pas faire défiler les listes intérieures, le journal du scan, FileZilla ni l’Explorateur. Si la page tient dans l’écran, ne rien faire.
- **Sécurité :** ne déplacer que la barre, sans clic ni molette, qui pourrait changer la valeur d’une liste. Vérifier que la page est revenue en haut avant de laisser le test continuer.
- **Montage :** `monter.py` garde ces images à leur vitesse réelle. Le [texte d’action](#textes-daction) de la page reste affiché pendant tout le défilement.

## Règles de confidentialité

Mots à flouter dans toutes les images, où qu’ils apparaissent :

- le nom d’utilisateur Windows et les noms propres, y compris dans le nom d’un appareil ;
- le nom de la connexion FileZilla et celui du site réel ;
- l’identifiant et le serveur FTP, son adresse IP, l’hébergeur et les noms de domaine ;
- dans le terminal SSH, l’invite `utilisateur@serveur` et le chemin du compte d’hébergement, surtout le long code qui identifie ce compte ;
- les dossiers distants qui portent le nom d’un autre site ;
- les dossiers personnels de l’arborescence de l’Explorateur ;
- dans Sites et Scan BDD : le serveur, l’utilisateur et le nom réel de la base, et le domaine du site ;
- dans la colonne « Extrait » de Scan BDD : tout nom, initiales, adresse ou message d’une vraie personne. La base de test est copiée d’un vrai site et la reconnaissance de texte ne connaît pas ces mots : **lire chaque extrait en taille réelle** et masquer avec `masquer.py`. Laisser lisible le code suspect.

Une fenêtre étrangère au test est remplacée par un fond uni.

Les captures brutes contiennent ces informations. Elles restent dans un dossier temporaire, hors du projet. Ne jamais placer une version non floutée dans `ressources/videos`, ni recopier un mot sensible dans ce guide.

## Procédure

Les outils `ressources/outils_video/` et les vidéos `ressources/videos` sont rangés uniquement dans `GhostRider`, quelle que soit la branche filmée. Par défaut, les outils lancent le test de `GhostRider`, avec `GhostRider.exe`. Pour filmer `dev`, donner à `$e` la valeur `GhostRider-Dev`.

Lancer toutes les commandes depuis la racine de `GhostRider`, dans Windows PowerShell 5.1. Définir ces variables au début de **chaque** console, avec `$e` égal à `GhostRider` pour `master` ou `GhostRider-Dev` pour `dev`, et `$l` égal à `fr` ou `en` :

```powershell
$e = "GhostRider"; $l = "fr"; $v = "$env:LOCALAPPDATA\Temp\$e-video-$l"; $o = "$PWD\ressources\outils_video"; $env:GHOSTRIDER_RECETTE_SOURCE = (Resolve-Path "..\$e").Path
```

### 1. Contrôler le poste

```powershell
& .\.venv\Scripts\python.exe -X utf8 -B "$o\controler.py" --langue $l
```

Continuer seulement si la dernière ligne est `PRÊT` et si l’exécutable affiché est `$e.exe`. Contrôler ensuite la [visibilité de la fenêtre de suivi](#comment-le-prévenir).

Préparer des dossiers vides :

```powershell
New-Item -ItemType Directory -Force "$v\brut", "$v\flou" | Out-Null; Get-ChildItem "$v\brut", "$v\flou"
```

S’ils contiennent déjà des images, elles viennent d’une vidéo précédente. Choisir un autre dossier `$v` plutôt que de les supprimer sans accord.

### 2. Prévenir et obtenir le départ

Envoyer un seul message qui annonce :

- que le test va prendre la main sur `DISPLAY1`, remplacer le dossier du site de test sur le serveur et vider `_Fichiers blanchis` dans la corbeille ;
- les [moments où son aide sera nécessaire](#quand-solliciter-lutilisateur) ;
- qu’il ne faut toucher ni au clavier ni à la souris pendant les étapes automatiques.

Attendre son accord avant de lancer quoi que ce soit.

### 3. Filmer le test

1. Lancer la capture en arrière-plan. Elle s’arrête seule après la durée indiquée, en secondes :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "$o\capture.py" "$v\brut" 3400
   ```

2. Lancer le test dans une console **visible par l’utilisateur**, où il pourra appuyer sur Entrée :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "$o\filmer.py" --langue $l --etapes "$v\brut\etapes.json"
   ```

   Lancer la capture avant le test, et `etapes.json` à côté des captures : `monter.py` rapproche leurs heures. Le test affiche les dossiers concernés et attend `OUI`. Vérifier que la console est visible, puis demander à l’utilisateur de répondre lui-même.

3. Suivre la console et signaler chaque moment qui demande l’utilisateur.

4. Lorsque la console affiche **TEST EN PAUSE — NETTOYAGE SSH MANUEL**, contrôler la visibilité, puis demander à l’utilisateur, dans cet ordre :

   1. laisser la page SSH de l’hébergeur sur son écran habituel, **hors de `DISPLAY1`** ;
   2. se placer dans le site de test avec `cd ~/sites/"_Site de test"` : le script agit sur le dossier courant ;
   3. coller le bloc, lire la simulation, taper le mot de confirmation et vérifier le bilan ;
   4. **faire une capture d’écran du rectangle noir du terminal**, de la fin du bloc collé jusqu’à l’invite finale, et la joindre dans la fenêtre de suivi ;
   5. appuyer sur Entrée dans la console du test.

   Cette capture suffit : `terminal.py` masque le chemin du compte et l’identifiant, puis recrée l’affichage progressif en cinq images. Elle contient des informations sensibles : ne pas la ranger dans le projet. Noter le numéro de la dernière image au début de l’étape, puis à la reprise :

   ```powershell
   (Get-ChildItem "$v\brut" -Filter "????.png" | Select-Object -Last 1).BaseName
   ```

5. Après « Fin des manipulations automatisées. », attendre trois secondes puis arrêter la capture :

   ```powershell
   New-Item -ItemType File "$v\brut\STOP" | Out-Null
   ```

6. Dire à l’utilisateur qu’il peut reprendre son poste.

Après le nettoyage SSH, le test rouvre FileZilla pour contrôler le serveur. Prévenir l’utilisateur, avant qu’il appuie sur Entrée, de ne plus toucher au clavier ni à la souris. Garder ces images dans la vidéo : à la fin du contrôle, FileZilla montre pendant deux secondes chacun des deux dossiers d’où les fichiers infectés ont disparu, la racine du site puis `media/plg_editors_tinymce/js`.

### 4. Flouter

Vérifier que les mots à masquer figurent au début de `commun.ps1` : `$motsEntiers` pour les mots masqués en entier, `$parties` pour le nom d’utilisateur dans un chemin et `$dossiers` pour les dossiers personnels.

```powershell
0..3 | ForEach-Object { Start-Process powershell.exe -PassThru -NoNewWindow -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$o\flouter.ps1`" -Source `"$v\brut`" -Sortie `"$v\flou`" -Debut $_ -Pas 4" } | Wait-Process
```

Compter environ 10 secondes par image et par processus, soit 10 minutes pour 200 images : lancer ce traitement en arrière-plan. Les images où FileZilla ou GhostRider n’est pas encore en plein écran et celles où l’aperçu du bureau est apparu sont signalées `TRANSITION` et ne sont pas gardées. Vérifier ensuite que le nombre d’images floutées, ajouté à celui des transitions, est égal au nombre d’images brutes, et corriger toute image marquée `A CORRIGER`.

### 5. Trier et contrôler les images

1. Entre les deux numéros du nettoyage SSH, retirer toutes les images : la capture du terminal les remplace. Retirer ensuite les images de transition, vides ou inutiles, et celles où FileZilla montre la racine du serveur : elles révèlent les noms des autres dossiers. Les images de la préparation du test peuvent rester : `monter.py` les écarte. Conserver les originaux dans `$v\brut`.

2. Relire automatiquement les images. Seul le nombre d’images relues doit apparaître ; toute autre ligne désigne une image à corriger :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\relire.ps1" -Source "$v\flou" -Sortie "$v\relecture"
   ```

3. Produire des planches d’une dizaine d’images et **les regarder toutes** :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\planche.ps1" -Dir "$v\flou" -Out "$v\planche_1.png" -De 0 -A 11
   ```

4. Ouvrir en taille réelle au moins une image de chaque page et **chaque image comportant un dialogue**. La relecture automatique peut manquer un texte à moitié recouvert, comme la fin d’un nom de domaine ou la première lettre du nom d’utilisateur au bord d’un dialogue. Le cas s’est présenté au-dessus du dialogue « Confirmer le nettoyage SSH » : corriger l’image avec `masquer.py`. Elle ne lit pas non plus l’adresse IP du serveur : regarder chaque image où le journal de FileZilla affiche « Connexion à ». Regarder aussi **toutes** les images du terminal SSH.

5. Si un mot est oublié, compléter la liste dans `commun.ps1` et flouter de nouveau toutes les images.

### 6. Monter la vidéo

1. Créer les cartons. Reprendre la version affichée en bas à gauche de GhostRider dans les captures :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\cartons.ps1" -Dir "$v\flou" -Version "1.7.1" -Langue $l
   ```

   Indiquer dans `-Version` la version affichée par l’exécutable filmé. `c1.png` est le titre, `c2.png` le nettoyage SSH, `c4.png` le contrôle sur le serveur, `c5.png` le scan de la base et `c3.png` la fin. Si une étape a été rejouée après une correction, le préciser avec `-Fin "…"`. Pour annoncer d’autres étapes, ajouter une ligne par carton dans `cartons.ps1`.

2. Préparer les deux images qui montrent la raison de l’infection, tant que les résultats du test sont encore dans la zone fantôme. Ajouter `--grand "$v\grand"` si le portrait est prévu :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "$o\raisons.py" --flou "$v\flou"
   ```

   L’outil ouvre GhostRider et Excel hors des écrans, avec des copies de la base et du rapport. Il ne garde que les tableaux, sans nom d’utilisateur ni compte Office. S’il signale que le tableau n’est pas à sa place, revoir les mesures au début du fichier. Regarder `raisons.png` et `excel.png` en taille réelle : chaque surlignage doit couvrir la bonne raison.

3. Calculer le montage. `t1` à `t5` sont les images du terminal créées par `terminal.py` dans `$v\flou`, avec leur durée en secondes. Remplacer `0203` par la première image de FileZilla après le nettoyage, `0207` et `0209` par les images des deux dossiers d’où les fichiers ont disparu, `0150` par la première image du blanchiment et `0215` par la dernière image où le message de quarantaine est visible sans dialogue :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "$o\monter.py" --index "$v\brut\index.json" --images "$v\flou" --sortie "$v\montage.json" --carton raisons:0150:5 --carton excel:0150:8 --carton c2:0203:3 --carton t1:0203:2 --carton t2:0203:6 --carton t3:0203:3 --carton t4:0203:1.5 --carton t5:0203:6 --carton c4:0203 --tenir 0207:4 --tenir 0209:4 --jusque 0215
   ```

   Pour une vidéo avec Scan BDD, retirer `--jusque`, puis ajouter `--carton c5:0230`, où `0230` est la première image de cette page. Ajouter `--accelerer` pour ramener la recherche, d’environ une minute, à quelques secondes : garder à vitesse normale son début et son résultat. Garder les résultats lisibles avec `--tenir`.

   `monter.py` indique combien d’images de préparation sont écartées et par quelle image la vidéo commence. Il signale par `ATTENTION` tout texte d’action qui n’apparaît sur aucune image : chercher alors l’image manquante avant de continuer.

   Pour raccourcir une longue attente, repérer sur les planches sa première et sa dernière image, puis ajouter à la commande `--accelerer 0090:0140:4`, qui la ramène à 4 secondes. Garder à vitesse normale les confirmations et le résultat de chaque étape. **Ne pas accélérer le scan de GhostRider ni un défilement.**

   Contrôler dans `montage.json` les images utiles qui durent moins d’une seconde, par exemple les fichiers infectés cochés dans Nettoyages, et les allonger avec `--tenir`.

   Hors accélération, les images suivent le rythme réel du test, entre 0,5 et 3,5 secondes. Les dialogues durent au moins 5 secondes et les menus 2 secondes. La durée visée (`--duree`) est dépassée si ces minimums l’exigent. Le titre et la fin durent 3 secondes, les autres cartons 4 secondes.

4. Composer la musique, après chaque nouveau calcul du montage. Elle demande `numpy`, présent dans l’environnement de fabrication :

   ```powershell
   & .\interface\.buildenv\Scripts\python.exe -X utf8 -B "$o\musique.py" --montage "$v\montage.json" --sortie "$v\musique.wav"
   ```

5. Assembler :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\assembler.ps1" -Images "$v\flou" -Index "$v\montage.json" -Video "$v\video.mp4" -Musique "$v\musique.wav"
   ```

   Le message `resultat : None` signifie que l’assemblage a réussi. La ligne doit aussi indiquer `avec musique`. Régler le volume avec `-Volume`, 0,6 par défaut (écrire `0.6`).

### 7. Contrôler et livrer

1. Regarder des images extraites du MP4, au moins une toutes les trois secondes : ordre des étapes, texte d’action accordé à l’image, netteté, floutage et cartons. Vérifier aussi que le MP4 contient une piste audio.

2. Ranger la vidéo. Si le fichier existe déjà, ne pas le remplacer sans accord et ajouter la date au nom :

   ```powershell
   $f = "ressources\videos\$e - " + @{ fr = "Test interface.mp4"; en = "Interface test.mp4" }[$l]; if (Test-Path $f) { $f = $f -replace "\.mp4$", " - $(Get-Date -Format yyyy-MM-dd).mp4" }; if (Test-Path $f) { "Existe déjà : $f" } else { Copy-Item "$v\video.mp4" $f; $f }
   ```

3. Donner à l’utilisateur le lien, la durée, le poids, les étapes montrées et les limites éventuelles. Lui demander de la regarder en entier.

Dans `GhostRider`, Git ignore `ressources/videos` : la vidéo reste sur le poste et n’apparaît pas parmi les fichiers à enregistrer. Ce n’est pas le cas dans `GhostRider-Dev` : ne pas y ranger de vidéo.

### 8. Nettoyer après validation

Garder les captures brutes tant que l’utilisateur n’a pas **regardé et validé** la vidéo : sans elles, un floutage ne peut pas être corrigé sans refilmer le test.

Après son accord, vérifier le contenu du dossier, puis supprimer les captures :

```powershell
Remove-Item -Recurse "$v\brut"
```

## Vidéo provisoire

Elle sert à repérer des corrections avant la vidéo finale, par exemple pour une nouvelle page de `dev`. Elle montre tout, y compris la préparation du test, **sans floutage** ni musique. Elle est donc prête quelques minutes après le test.

**Elle est réservée à l’utilisateur.** Elle reste dans `$v`, le dossier temporaire : ne jamais la ranger dans `ressources/videos`, l’envoyer ni la publier. `reduire.py` refuse d’écrire ailleurs.

1. Suivre la [procédure](#procédure) jusqu’à la fin de l’étape [3. Filmer le test](#3-filmer-le-test). La capture d’écran du terminal SSH n’est pas utile.

2. Réduire les images et créer les cartons :

   ```powershell
   & .\interface\.buildenv\Scripts\python.exe -X utf8 -B "$o\reduire.py" "$v\brut" "$v\brouillon"
   ```

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\cartons.ps1" -Dir "$v\brouillon" -Version "1.7.1" -Langue $l
   ```

3. Monter, puis assembler. Ajouter au besoin `--accelerer` pour les longs transferts :

   ```powershell
   & .\.venv\Scripts\python.exe -X utf8 -B "$o\monter.py" --index "$v\brut\index.json" --images "$v\brouillon" --sortie "$v\brouillon.json" --tout --duree 240
   ```

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\assembler.ps1" -Images "$v\brouillon" -Index "$v\brouillon.json" -Video "$v\provisoire.mp4"
   ```

   Les messages `ATTENTION` sur les raisons et le classeur Excel sont normaux : ces images ne sont pas préparées.

4. Regarder soi-même les images de chaque page, puis donner à l’utilisateur l’emplacement de la vidéo et la liste des défauts repérés : texte coupé, message peu clair, attente sans explication, élément mal aligné.

5. Après les corrections, refaire le tournage complet pour la vidéo finale. Si rien n’est à corriger, reprendre à l’étape [4. Flouter](#4-flouter) avec les mêmes captures, sauf si une fenêtre personnelle les a recouvertes. La capture du terminal SSH devient alors nécessaire.

## Version en portrait

Elle dure de 45 à 60 secondes, en 1080 × 1920 et 30 images par seconde. Sa mise en page et son histoire sont décrites dans [son chantier archivé](https://github.com/georgie123/GhostRider/blob/master/_archives/2026-12-26%20-%20CHANTIER_VIDEO_PORTRAIT.md). Elle demande les captures d’origine : la prévoir **avant** de les supprimer.

Dans les scènes, le fantôme placé en bas de l’image lève les yeux vers le texte : `portrait.py` remonte ses pupilles, sinon coupées par le bord. Le titre et la fin gardent le fantôme habituel.

1. À l’étape [Flouter](#4-flouter), ajouter ``-Grand `"$v\grand`"`` aux arguments de `flouter.ps1`. Chaque image floutée est alors gardée aussi en 2880 × 1704. Donner de même `$v\grand` en troisième argument à `terminal.py`. Une image corrigée avec `masquer.py` doit l’être aussi dans `$v\grand`, avec des coordonnées doublées.

   Pour gagner du temps si seul le portrait est monté, ne flouter que les images de l’étape `zone` à la fin, sans la pause SSH : les copier dans un autre dossier avec un `index.json` réduit à ces images. Tenir compte de toute erreur affichée : une image en erreur n’est pas enregistrée.

2. Choisir les images de chaque étape sur les planches, puis composer le portrait. Une scène s’écrit `ETAPE:IMAGE:CADRAGE:SECONDES` ; `0123-0140` désigne une suite d’images. Les numéros ci-dessous sont à remplacer :

   ```powershell
   & .\interface\.buildenv\Scripts\python.exe -X utf8 -B "$o\portrait.py" --index "$v\brut\index.json" --images "$v\grand" --sortie "$v\portrait" --scene scan:0060:lancer:2.5 --scene scan:0062-0075:console:4.5 --scene diagnostics:0080:fichiers:4 --scene raisons:r1:raisons:4.5 --scene excel:x1:excel:6.5 --scene blanchiment:0082-0088:fichiers:3 --scene blanchiment:0090:dialogue:5 --scene script:0110:infectes:4 --scene script:0115:dialogue:4 --scene ssh:t3:ssh:3 --scene ssh:t4:ssh:1.5 --scene ssh:t5:ssh:4.5 --scene serveur:0207:serveur:3.5 --scene serveur:0209:serveur:3.5
   ```

   `r1` et `x1` sont créées par `raisons.py`, avec `--grand`. Ces durées donnent 60 secondes, titre et fin compris : si une scène est allongée, en raccourcir une autre.

   Choisir avec soin trois images :

   - début du scan : prendre une image où le journal est déjà rempli ;
   - `serveur`, première image : la racine du site de test, avec une adresse et une liste de fichiers qui correspondent. Pendant un changement de dossier, FileZilla affiche déjà la nouvelle adresse avec l’ancienne liste ;
   - `serveur`, seconde image : `media/plg_editors_tinymce/js`.

   Les cadrages sont mesurés dans `CADRAGES`. Si une page a défilé ou a changé, donner directement `X,Y,LARGEUR,HAUTEUR` en pixels de l’écran d’origine. Le script refuse un dossier de sortie qui contient déjà des images.

3. Relire `$v\portrait` avec `relire.ps1`, puis **regarder chaque image en taille réelle** : un mot illisible en paysage peut le devenir une fois agrandi. Seules les deux adresses de `fin.png` doivent être signalées.

4. Composer la musique avec `musique.py`, lancé par `interface\.buildenv` : `--montage "$v\portrait\montage.json" --sortie "$v\portrait.wav"`, puis assembler :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$o\assembler.ps1" -Images "$v\portrait" -Index "$v\portrait\montage.json" -Video "$v\portrait.mp4" -Musique "$v\portrait.wav" -Portrait
   ```

5. Contrôler le MP4 comme la version en paysage, puis le ranger sous le nom `GhostRider - Test interface - Portrait.mp4`, sans remplacer un fichier existant.

## Cas d’arrêt

| Situation | Conduite |
| --- | --- |
| `controler.py` affiche `NON PRÊT` | Corriger ou signaler la cause, ne pas filmer |
| La fenêtre de suivi ou la console du test n’est pas visible | La montrer, ou demander à l’utilisateur de la déplacer avant le lancement |
| Le test échoue | Arrêter la capture, garder les images, donner le message d’erreur et l’étape. Ne pas livrer une vidéo incomplète sans le dire |
| Le nettoyage SSH n’est pas fait | Laisser le test en pause ; surveiller la durée maximale de la capture |
| Un mot sensible reste lisible | Ne pas livrer : corriger la liste et flouter de nouveau |

## Difficultés rencontrées

| Constat | Solution retenue |
| --- | --- |
| L’enregistrement avec VLC débordait de l’écran choisi et donnait un fichier vide | Captures fixes d’un seul écran |
| Les écrans ont des tailles et des échelles différentes | Capture en pixels réels de `DISPLAY1` |
| Le flou de zones entières rendait FileZilla, l’Explorateur et la console méconnaissables | Floutage limité aux mots sensibles |
| Une seule lecture automatique oublie certains mots, surtout dans la console | Lecture à trois échelles, en couleurs normales et inversées, puis relecture après floutage |
| Un chemin à moitié caché derrière un dialogue est resté lisible sans être détecté | Contrôle en taille réelle des images avec dialogue |
| FileZilla s’ouvre dans une petite fenêtre décentrée avant d’être agrandi | Images de transition écartées par `flouter.ps1` |
| L’aperçu du bureau s’est affiché pendant une capture, alors que GhostRider était noté en plein écran | `flouter.ps1` vérifie que la barre de titre est unie et écarte l’image sinon |
| Pendant l’ouverture ou la réduction d’une fenêtre, l’arrière-plan peut apparaître | Suppression des images de transition |
| Filmer le terminal du navigateur demandait trop de manipulations, et la reconnaissance de texte ne lisait pas l’invite | Capture d’écran du terminal après l’exécution, avec masquage à des positions mesurées |
| Une fenêtre personnelle passe sur l’écran filmé pendant le nettoyage SSH | Le navigateur reste hors de `DISPLAY1` ; les autres fenêtres sont masquées |
| Un traitement de floutage s’est arrêté sur une image de transition, et les images suivantes de sa série manquaient | Compter les images floutées, puis relancer `flouter.ps1` avec `-Debut` égal au numéro manquant et `-Pas 1000` ; supprimer le fichier `_t*.png` laissé, qui n’est pas flouté |
| Un dialogue passait trop vite pour être lu | Pause de deux secondes dans le test, capture dès son apparition et durée minimale au montage |
| Les captures brutes ont été supprimées avant la fin du visionnage, alors que le flou était à revoir | Suppression seulement après validation de la vidéo |
| Les cartons sur fond gris étaient trop sobres | Fond blanc, bleu de l’interface et fantôme GhostRider géant |

## Adapter les outils

En cas de changement de poste, d’écran ou d’interface, vérifier :

- `controler.py` et `visible.py` : le nom et la taille de l’écran filmé, et le programme de la fenêtre de suivi ;
- `capture.py` : le nom `DISPLAY1`, les programmes de terminal, le titre de la page SSH et les titres des fenêtres de l’Explorateur autorisées ;
- `commun.ps1` : les listes `$motsEntiers`, `$parties` et `$dossiers`, les deux lignes internes et la hauteur des lignes (`$hauteurs`) ;
- `terminal.py` : la hauteur des lignes, la largeur des caractères et le rang des lignes à masquer ;
- `monter.py` : les durées minimales `DIALOGUE`, `MENU`, `ETAPE` et `PASSAGE` ;
- `flouter.ps1` : la taille 2880 × 1704, soit l’écran sans la barre des tâches, et la zone contrôlée dans la barre de titre ;
- `etapes.py` : les fonctions du test et les libellés de GhostRider utilisés pour dater les étapes, et la vitesse du défilement ;
- `relire.ps1` et `assembler.ps1` : la taille des images, 1440 × 852 ;
- `reduire.py` : la taille des captures, 2880 × 1800 ;
- `raisons.py` : les parties gardées, les passages surlignés et la position du tableau Rapport ;
- `portrait.py` : les parties utiles des écrans (`CADRAGES`), les textes d’ouverture et de fin et la mise en page ;
- `cartons.ps1` et `assembler.ps1` : la taille finale, 1440 × 912 avec le bandeau.

Après une modification, essayer sur une image de FileZilla, une de l’Explorateur, une de la console et une page de GhostRider avant de traiter une capture complète. Mettre ce guide à jour lorsque la méthode ou les outils changent.
