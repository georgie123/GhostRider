# Chantier divers

Petites corrections à faire dans une prochaine version et points à trancher, trop courts pour avoir leur propre chantier.

## Sommaire

- [Corrections à faire](#corrections-à-faire)
  - [« ? » seul à la ligne dans le dialogue de restauration](#---seul-à-la-ligne-dans-le-dialogue-de-restauration)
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
