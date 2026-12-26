# Vidéo en portrait pour téléphones et réseaux sociaux

> **Chantier clôturé le 26 décembre 2026.** La vidéo en portrait est livrée et validée. Le même tournage a donné
> une nouvelle version en paysage, qui remplace la précédente. La méthode est décrite dans
> [FABRICATION_VIDEO.md](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md#version-en-portrait).

## Sommaire

- [Objectif](#objectif)
- [Pourquoi un montage à part](#pourquoi-un-montage-à-part)
- [Principe proposé](#principe-proposé)
  - [Mise en page](#mise-en-page)
  - [Règles de LinkedIn et de Facebook](#règles-de-linkedin-et-de-facebook)
  - [Histoire racontée](#histoire-racontée)
- [Confidentialité](#confidentialité)
- [Tâches](#tâches)
  - [1. Préalables](#1-préalables)
  - [2. Outils](#2-outils)
  - [3. Essai puis vidéo](#3-essai-puis-vidéo)
- [Critères de recette](#critères-de-recette)
- [Décisions](#décisions)

## Objectif

Produire, à partir du même test filmé, une seconde vidéo en portrait, courte et lisible
sur un téléphone, à publier sur **LinkedIn et Facebook**. La vidéo en paysage reste la
version complète. Sa méthode est décrite dans
[FABRICATION_VIDEO.md](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md), qui reste la référence pour
tout ce qui est commun : tournage, floutage, cartons et musique.

La vidéo est d’abord en français. L’anglais est reporté, comme pour la version en paysage.

## Pourquoi un montage à part

L’écran filmé mesure 2880 × 1704 pixels. Placé en entier dans une image de 1080 pixels de
large, il ne ferait que 639 pixels de haut et ses textes seraient trop petits pour être
lus. Tourner ou réduire la vidéo existante ne suffit donc pas : il faut **cadrer de près la
partie utile de chaque écran**.

Les images floutées actuelles sont enregistrées en 1440 × 852, une taille insuffisante pour
zoomer. Il faut repartir des captures d’origine. Celles de la vidéo en paysage validée ont été
supprimées après sa livraison : **la version portrait demande un nouveau test filmé.**

## Principe proposé

- **Un nouveau test filmé**, une seule fois. Il peut aussi donner une nouvelle version en paysage,
  avec les textes d’action et le défilement. L’actuelle est conservée jusqu’à la décision de l’utilisateur.
- **Format :** MP4 de 1080 × 1920 (9:16).
- **Durée :** 45 à 60 secondes, contre 2 min 40 s en paysage.
- **Nom :** `GhostRider - Test interface - Portrait.mp4`, dans `ressources/videos` de `GhostRider`.

### Mise en page

| Zone, de haut en bas | Contenu |
|---|---|
| Haut | Fantôme et nom GhostRider, en petit |
| Texte | Action en cours, en grand, sur deux lignes au plus |
| Milieu | Partie utile de l’écran, agrandie |
| Bas | Fantôme géant, en simple décor : Facebook y affiche ses boutons et sa légende |

Le texte et la partie utile tiennent dans une zone de 950 × 980 pixels environ, placée à 270 pixels du
haut. L’image peut se prolonger plus bas, mais sans rien d’indispensable.

Mise en page validée par l’utilisateur le 26 décembre 2026, sur trois images d’essai :

- fond blanc, bande bleue de 18 pixels en haut, marges de 65 pixels à gauche et à droite ;
- fantôme et nom GhostRider à 270 pixels du haut, puis le texte d’action en Segoe UI Semibold, 76 pixels
  au plus, réduit si nécessaire pour tenir sur deux lignes ;
- partie utile sur 950 pixels de large, dans un cadre à coins arrondis, à partir de 600 pixels du haut ;
- Diagnostics : la liste des fichiers seule, sans la colonne des chemins ;
- dialogue : la fenêtre seule, en entier ;
- terminal SSH : seulement les lignes de la mise en quarantaine et du bilan, sans les chemins du compte.

- Reprendre les [textes d’action](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md#textes-daction) déjà
  validés. Ils sont indispensables ici : beaucoup de vidéos sont regardées sans le son.
- Cadrer sur une largeur de 1000 à 1450 pixels environ de l’écran d’origine, selon le contenu, pour
  garder des textes lisibles. Un dialogue est toujours montré en entier.
- Remplacer le [défilement des pages](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md#défilement-des-pages)
  par un cadrage direct sur la partie utile.
- Garder le style des cartons : fond blanc, bleu de l’interface, fantôme géant. Les
  redessiner en hauteur, sans étirer ceux de la version en paysage.

### Règles de LinkedIn et de Facebook

Relevées le 26 décembre 2026, à revérifier avant la publication.

| Point | LinkedIn | Facebook (Reels) | Choix pour la vidéo |
|---|---|---|---|
| Format | De 1:2,4 à 2,4:1 | 9:16, 1080 × 1920 | 1080 × 1920 |
| Durée | De 3 secondes à 10 minutes au moins | 90 secondes au plus selon plusieurs guides, non confirmé par Facebook | 45 à 60 secondes |
| Images par seconde | De 10 à 60 | Non relevé | 30 |
| Poids | De 75 Ko à 5 Go | 4 Go selon des guides | Très en dessous |
| Zones à laisser vides | Non publiées dans les pages consultées | 14 % en haut, 35 % en bas, 6 % de chaque côté, conseillés pour les publicités | Celles de Facebook |

La même vidéo sert aux deux réseaux. Sources : [aide de LinkedIn](https://www.linkedin.com/help/linkedin/answer/a548372)
et [recommandations de Meta](https://www.facebook.com/business/ads-guide/update/image/instagram-reels).

### Histoire racontée

La version courte garde seulement ce qui fait comprendre l’utilité de GhostRider :

1. un carton d’ouverture annonce un site infecté, sans donner de nombre ;
2. GhostRider analyse sa copie locale ;
3. il affiche les 5 fichiers trouvés ;
4. 3 fichiers sains sont blanchis ;
5. un script de nettoyage est produit pour les 2 fichiers infectés ;
6. l’utilisateur l’exécute lui-même sur le serveur ;
7. FileZilla montre pendant quelques secondes que les 2 fichiers ont disparu du serveur.

Ne pas montrer les autres passages dans FileZilla, dont les suppressions et l’envoi, ni les passages
dans l’Explorateur, ni les enregistrements de Zone fantôme et de Sites.

## Confidentialité

Les [règles de confidentialité](https://github.com/georgie123/GhostRider/blob/dev/ressources/tests/FABRICATION_VIDEO.md#règles-de-confidentialité)
s’appliquent sans exception. Deux précautions s’ajoutent :

- **Un mot illisible en paysage peut devenir lisible une fois agrandi.** Contrôler de nouveau
  toutes les images à leur taille finale en portrait ; le contrôle de la version en paysage
  ne suffit pas.
- Une vidéo publiée peut être copiée et ne se retire plus vraiment. L’utilisateur la regarde
  en entier avant de la publier **lui-même**.

## Tâches

### 1. Préalables

- [x] Livrer la vidéo en paysage en cours.
- [x] Ajouter les textes d’action et le défilement aux outils. La vidéo en paysage validée a été
  montée avant et ne les contient pas.
- [x] Choisir les réseaux et relever [leurs règles](#règles-de-linkedin-et-de-facebook).
- [x] Prendre les [décisions](#décisions).
- À la charge de l’utilisateur : revérifier les règles des deux réseaux juste avant la publication.

### 2. Outils

Dans les outils vidéo, qui restent locaux :

- [x] `flouter.ps1` et `terminal.py` : enregistrer aussi les images en 2880 × 1704.
- [x] `portrait.py`, nouvel outil : choisir les images et leur cadrage, composer chaque image et les
  cartons en 1080 × 1920, puis calculer le montage. `cartons.ps1` reste réservé au paysage.
- [x] `assembler.ps1` : option `-Portrait`, en 1080 × 1920 et 30 images par seconde.
- [x] `relire.ps1` et `masquer.py` : accepter toutes les tailles d’image.
- [x] `musique.py` : essayé sans changement sur une vidéo de 55 secondes.

Essai du 26 décembre 2026, avec les images de la vidéo en paysage actuelle : toute la chaîne fonctionne,
et les commandes du paysage donnent les mêmes images qu’avant, sauf le carton de fin, qui porte les liens.
L’option de floutage en grande taille a ensuite été confirmée sur les captures du nouveau test filmé. Une erreur
de `flouter.ps1`, sur une fenêtre cachée derrière FileZilla en plein écran, a été corrigée à cette occasion.

Conserver les commandes actuelles : la fabrication de la vidéo en paysage ne doit pas changer.

### 3. Essai puis vidéo

- [x] Produire trois images fixes (Diagnostics, un dialogue, le terminal SSH) à partir de la vidéo en
  paysage actuelle, et faire valider la [mise en page](#mise-en-page) par l’utilisateur.
- [x] Monter un essai complet de 55 secondes à partir de la vidéo en paysage actuelle : rythme, histoire,
  cadrages, ouverture et fin validés par l’utilisateur le 26 décembre 2026.
- [x] Filmer de nouveau le test, à la demande de l’utilisateur, et garder les captures d’origine.
- [x] Fabriquer la vidéo, contrôler les images, puis la livrer : 55 secondes, 27 Mo, validée le 26 décembre 2026.
- [x] Reporter la méthode dans `FABRICATION_VIDEO.md`.
- [x] Monter une nouvelle version en paysage avec les mêmes captures, puis remplacer la précédente après accord.
- [x] Archiver ce chantier.

## Critères de recette

- La vidéo occupe tout l’écran d’un téléphone tenu droit.
- Les textes d’action et les noms des fichiers se lisent sans zoomer.
- L’histoire se comprend sans le son.
- Rien d’utile n’est caché par les boutons ou la légende des réseaux choisis.
- Aucun mot sensible n’est lisible à la taille finale.
- La fabrication de la vidéo en paysage est inchangée.

## Décisions

Prises le 26 décembre 2026 : la vidéo est destinée à **LinkedIn et Facebook**, et la
[mise en page](#mise-en-page) est validée. Les deux versions se terminent par les adresses
https://github.com/georgie123/GhostRider et https://hg-map.fr/. Le texte du terminal reste
« Met les 2 fichiers infectés en quarantaine sur le serveur », dans les deux versions. La durée, de 45 à 60 secondes, et
l’histoire en 7 étapes sont validées avec l’essai.

1. **Version en paysage.** Remplacée le 26 décembre 2026 par une nouvelle version de 2 min 32 s, avec textes
   d’action, défilement et adresses de fin.
2. **Captures d’origine.** Elles ne sont supprimées qu’avec l’accord de l’utilisateur.
