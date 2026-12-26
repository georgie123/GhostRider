# Chantier divers

Petites corrections à faire dans une prochaine version et points à trancher, trop courts pour avoir leur propre chantier.

## Sommaire

- [Corrections à faire](#corrections-à-faire)
  - [« ? » seul à la ligne dans le dialogue de restauration](#---seul-à-la-ligne-dans-le-dialogue-de-restauration)
  - [Encart « Grands principes » et bouton grisé dans Analyse BDD](#encart--grands-principes--et-bouton-grisé-dans-analyse-bdd)
- [Points laissés à l’auteur sur les README](#points-laissés-à-lauteur-sur-les-readme)
- [Règles de travail](#règles-de-travail)

## Corrections à faire

### « ? » seul à la ligne dans le dialogue de restauration

- [ ] À corriger. Noté le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Où :** page Nettoyages, bloc « Quarantaine locale », bouton **Restaurer le fichier**.

**Constat :** dans « Remettre ce fichier à son emplacement d’origine dans la copie locale ? »,
le « ? » passe seul à la ligne suivante. L’anglais n’est pas concerné : il n’a pas d’espace avant le « ? ».

**Cause :** l’espace placée avant le « ? » est ordinaire et autorise le retour à la ligne.

**Correction proposée :** mettre une espace insécable avant le « ? », de la même façon :

- dans `interface/fenetre.py`, méthode `restaurer_nettoyage` ;
- dans la clé correspondante de `interface/ressources/langues/en.json`, sinon la traduction n’est plus trouvée.

Vérifier en même temps les autres textes français affichés avec une espace avant « ? », « ! », « : » ou « ; ».

**Contrôles :** tests internes des langues, puis affichage du dialogue en français et en anglais.

### Encart « Grands principes » et bouton grisé dans Analyse BDD

- [ ] À faire. Demandé le 26 décembre 2026, constaté dans GhostRider-Dev 1.6.

**Où :** page Analyse BDD (en test), présente uniquement dans GhostRider-Dev.

**Constat :** la page Protection (en test) comporte l’encart avertissement « Grands principes » et un bouton grisé,
« Produire le fichier de protection ». La page Analyse BDD (en test), elle aussi en préparation, n’a ni l’un ni l’autre.

**Correction proposée :** aligner Analyse BDD sur Protection, avec la même présentation :

- l’encart « Grands principes » en haut de la page, au-dessus du bloc « Site à analyser ». Texte à valider :
  « Cette fonctionnalité est en cours de préparation. L’analyse de la base de données est désactivée dans l’attente de
  sa réalisation. Aucune analyse ni modification de base de données n’est effectuée automatiquement. » ;
- un bouton grisé sous la liste des sites, avec l’infobulle « Fonctionnalité en cours de préparation. ». Libellé à
  valider : « Lancer l’analyse BDD ». Il reste toujours désactivé et ne lance aucun traitement.

Le titre du bloc, la liste des sites et la page Protection ne changent pas.

**À modifier :**

- `interface/fenetre.py` : méthode `_analyse_bdd`, en réutilisant `encart_avertissement`, et `actualiser_actions` pour
  garder le bouton désactivé ;
- `interface/ressources/langues/en.json` : traductions du texte de l’encart et du bouton ; le titre de l’encart et
  l’infobulle sont déjà traduits ;
- le test interne qui vérifie aujourd’hui l’absence de bouton dans cette page ;
- `ressources/DOCUMENTATION_TECHNIQUE.md` et les consignes locales, qui décrivent une page sans bouton.

**Contrôles :** tests internes, puis comparaison des deux pages en français et en anglais.

## Points laissés à l’auteur sur les README

Repris du [chantier multilingue](https://github.com/georgie123/GhostRider/blob/master/_archives/2026-12-26%20-%20CHANTIER_MULTILINGUE.md), clôturé le 26 décembre 2026.

- [ ] Vérifier que `README.md` décrit bien l’interface livrée. Écarts relevés : les titres « Accueil » et
  « Configurations » désignent les pages Zone fantôme et Sites ; la mention « Répertoire des diagnostics » est
  affichée « Répertoire du diagnostic » ; la sélection automatique du site, lorsqu’un seul diagnostic est
  disponible, n’est pas décrite.
- [ ] Relire `README_EN.md`.
- [ ] Choisir le README affiché en premier sur GitHub : le français, comme aujourd’hui, ou l’anglais.

## Règles de travail

- Les corrections de l’interface touchent l’exécutable : les regrouper avec la prochaine fabrication, sur `dev`.
- Cocher une correction une fois livrée et validée. Archiver ce fichier quand tout est coché.
