# Vidéo en portrait pour téléphones et réseaux sociaux

**État au 26 décembre 2026 : à prévoir, rien n’est commencé.** Ne pas lancer ce chantier
sans la demande de l’utilisateur.

## Sommaire

- [Objectif](#objectif)
- [Pourquoi un montage à part](#pourquoi-un-montage-à-part)
- [Principe proposé](#principe-proposé)
  - [Mise en page](#mise-en-page)
  - [Histoire racontée](#histoire-racontée)
- [Confidentialité](#confidentialité)
- [Tâches](#tâches)
  - [1. Préalables](#1-préalables)
  - [2. Outils](#2-outils)
  - [3. Essai puis vidéo](#3-essai-puis-vidéo)
- [Critères de recette](#critères-de-recette)
- [Décisions à prendre](#décisions-à-prendre)

## Objectif

Produire, à partir du même test filmé, une seconde vidéo en portrait, courte et lisible
sur un téléphone, à publier sur les réseaux sociaux. La vidéo en paysage reste la
version complète. Sa méthode est décrite dans
[FABRICATION_VIDEO.md](../GhostRider/ressources/tests/FABRICATION_VIDEO.md), qui reste la référence pour
tout ce qui est commun : tournage, floutage, cartons et musique.

La vidéo est d’abord en français. L’anglais est reporté, comme pour la version en paysage.

## Pourquoi un montage à part

L’écran filmé mesure 2880 × 1704 pixels. Placé en entier dans une image de 1080 pixels de
large, il ne ferait que 639 pixels de haut et ses textes seraient trop petits pour être
lus. Tourner ou réduire la vidéo existante ne suffit donc pas : il faut **cadrer de près la
partie utile de chaque écran**.

Les images floutées actuelles sont enregistrées en 1440 × 852, une taille insuffisante pour
zoomer. Il faut repartir des captures d’origine. Conséquence :
**si les captures d’origine sont supprimées après la vidéo en paysage, la version portrait
demande un nouveau test filmé.**

## Principe proposé

- **Un seul test filmé** donne les deux vidéos. L’utilisateur n’intervient pas une fois de plus.
- **Format :** MP4 de 1080 × 1920 (9:16).
- **Durée :** 45 à 60 secondes, contre environ 3 minutes en paysage.
- **Nom :** `GhostRider - Test interface - Portrait.mp4`, dans `ressources/videos` de `GhostRider`.

### Mise en page

| Zone, de haut en bas | Contenu |
|---|---|
| Haut | Fantôme et nom GhostRider, en petit |
| Texte | Action en cours, en grand, sur deux lignes au plus |
| Milieu | Partie utile de l’écran, agrandie |
| Bas | Fond uni, sans information : les réseaux y affichent leurs boutons et leur légende |

- Reprendre les [textes d’action](../GhostRider/ressources/tests/FABRICATION_VIDEO.md#textes-daction) déjà
  validés. Ils sont indispensables ici : beaucoup de vidéos sont regardées sans le son.
- Cadrer sur une largeur d’environ 1350 pixels de l’écran d’origine, pour garder des textes
  lisibles. Un dialogue est toujours montré en entier.
- Remplacer le [défilement des pages](../GhostRider/ressources/tests/FABRICATION_VIDEO.md#défilement-des-pages)
  par un cadrage direct sur la partie utile.
- Garder le style des cartons : fond blanc, bleu de l’interface, fantôme géant. Les
  redessiner en hauteur, sans étirer ceux de la version en paysage.

### Histoire racontée

La version courte garde seulement ce qui fait comprendre l’utilité de GhostRider :

1. un site contient 5 fichiers suspects ;
2. GhostRider analyse sa copie locale ;
3. il affiche les 5 fichiers trouvés ;
4. 3 fichiers sains sont blanchis ;
5. un script de nettoyage est produit pour les 2 fichiers infectés ;
6. l’utilisateur l’exécute lui-même sur le serveur ;
7. les 2 fichiers ont disparu.

Ne pas montrer les suppressions et l’envoi dans FileZilla, les passages dans l’Explorateur
ni les enregistrements de Zone fantôme et de Sites.

## Confidentialité

Les [règles de confidentialité](../GhostRider/ressources/tests/FABRICATION_VIDEO.md#règles-de-confidentialité)
s’appliquent sans exception. Deux précautions s’ajoutent :

- **Un mot illisible en paysage peut devenir lisible une fois agrandi.** Contrôler de nouveau
  toutes les images à leur taille finale en portrait ; le contrôle de la version en paysage
  ne suffit pas.
- Une vidéo publiée peut être copiée et ne se retire plus vraiment. L’utilisateur la regarde
  en entier avant de la publier **lui-même**.

## Tâches

### 1. Préalables

- [ ] Livrer la vidéo en paysage en cours.
- [ ] Ajouter les textes d’action et le défilement à la version en paysage.
- [ ] Prendre les [décisions](#décisions-à-prendre) ci-dessous.
- [ ] Vérifier, au moment du chantier, la durée, le poids et les zones cachées acceptés par
  chaque réseau choisi. Ces règles changent.

### 2. Outils

Dans les outils vidéo, qui restent locaux :

- [ ] `flouter.ps1` : enregistrer aussi les images floutées en taille d’origine.
- [ ] Montage : choisir les images de l’histoire courte et le cadrage de chacune, à partir de
  la position des fenêtres notée dans `index.json`.
- [ ] `cartons.ps1` : ajouter un modèle en 1080 × 1920.
- [ ] `assembler.ps1` : accepter la taille 1080 × 1920.
- [ ] `musique.py` : vérifier que la musique convient à une durée d’une minute.

Conserver les commandes actuelles : la fabrication de la vidéo en paysage ne doit pas changer.

### 3. Essai puis vidéo

- [ ] Produire trois images fixes (Diagnostics, un dialogue, le terminal SSH) et les faire
  valider par l’utilisateur sur son téléphone **avant** de monter la vidéo.
- [ ] Fabriquer la vidéo, contrôler toutes les images, puis la livrer.
- [ ] Reporter la méthode dans `FABRICATION_VIDEO.md`, puis archiver ce chantier.

## Critères de recette

- La vidéo occupe tout l’écran d’un téléphone tenu droit.
- Les textes d’action et les noms des fichiers se lisent sans zoomer.
- L’histoire se comprend sans le son.
- Rien d’utile n’est caché par les boutons ou la légende des réseaux choisis.
- Aucun mot sensible n’est lisible à la taille finale.
- La vidéo en paysage est inchangée.

## Décisions à prendre

1. **Réseaux visés.** Ils fixent la durée et les zones à laisser vides.
2. **Durée.** Proposition : 45 à 60 secondes.
3. **Histoire courte.** Proposition : les 7 étapes ci-dessus, sans FileZilla, sauf si l’on
   veut y montrer la disparition des 2 fichiers.
4. **Captures d’origine.** Proposition : pour la prochaine vidéo en paysage, garder les
   captures non floutées sur le poste jusqu’à la livraison de la version portrait, puis les
   supprimer après accord.
5. **Fin de la vidéo.** Proposition : un carton avec le nom GhostRider et l’adresse où le
   trouver, à choisir par l’utilisateur.
