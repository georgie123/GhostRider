# Chantier divers

Petites corrections à faire dans une prochaine version, trop courtes pour avoir leur propre chantier.

## Sommaire

- [Corrections à faire](#corrections-à-faire)
  - [« ? » seul à la ligne dans le dialogue de restauration](#---seul-à-la-ligne-dans-le-dialogue-de-restauration)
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

## Règles de travail

- Ces corrections touchent l’exécutable : les regrouper avec la prochaine fabrication, sur `dev`.
- Cocher une correction une fois livrée et validée. Archiver ce fichier quand tout est coché.
