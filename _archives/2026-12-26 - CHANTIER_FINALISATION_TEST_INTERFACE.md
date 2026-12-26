# Finalisation du test d’interface

> **Chantier clôturé le 26 décembre 2026, à la demande de l’auteur.** Le test complet en français a
> réussi sur `GhostRider.exe` 1.6, la vidéo est validée et la version 1.6 est publiée. Les tâches non
> cochées n’ont pas été réalisées et ne sont plus prévues. Le reste du document décrit l’état du
> chantier avant sa clôture.

**État au 25 décembre 2026 : le test complet a réussi d’une seule traite sur `dev`,
contrôle du serveur, quarantaine et restauration compris.**

Cet essai a duré environ six minutes, pause SSH comprise, sur un seul écran, avec `GhostRider-Dev.exe` en
version 1.5 fabriqué avant l’interface bilingue. **Décision de l’auteur : les prochains
tests complets se font sur `master`, après la fusion de `dev`**, avec `GhostRider.exe`
1.6, en français. Le test en anglais est facultatif. Depuis le 25 décembre au soir, le script
lit une configuration locale et attend `OUI` avant d’agir.

Le même soir, à la demande de l’auteur, un essai filmé en français avec
`GhostRider-Dev.exe` 1.6 a réussi du premier coup, contrôle du serveur compris.
Il ne remplace pas les tests prévus sur `master`.

## Sommaire

- [Objectif](#objectif)
- [État du test](#état-du-test)
- [Ce que le test ne vérifie pas](#ce-que-le-test-ne-vérifie-pas)
- [Tâches](#tâches)
- [Critères de recette](#critères-de-recette)
- [Décisions à prendre](#décisions-à-prendre)

## Objectif

Mener `ressources/tests/test_interface_1.py` du premier envoi FileZilla jusqu’à
la preuve que le site distant et la copie locale sont propres, puis remettre le
jeu de test en état. La publication du test sur Git est traitée dans
[son propre chantier](2026-12-26%20-%20CHANTIER_PUBLICATION_TEST_INTERFACE.md).

## État du test

| Étape | Écrite | Exécutée en réel le 25 décembre |
|---|---|---|
| Suppression distante et envoi FileZilla | Oui | Oui |
| Mise à la corbeille de `_Fichiers blanchis` | Oui | Oui |
| Placement de GhostRider, enregistrements, scan | Oui | Oui, après correction |
| Diagnostics, blanchiment et contrôle des copies | Oui | Oui |
| Choix du site et des deux témoins dans Nettoyages | Oui | Oui |
| Production du script de nettoyage | Oui | Oui |
| Pause SSH et exécution du script sur le serveur | Oui, manuelle | Oui, déclarée par l’utilisateur ; serveur non contrôlé |
| Contrôle du serveur après la pause SSH | Oui | Non, validé en simulation seulement |
| Quarantaine locale et contrôle des empreintes | Oui | Oui |
| Restauration des deux témoins | Oui | Oui, après correction, étape rejouée seule |

Quatre défauts ont été corrigés le 25 décembre :

- placement de GhostRider entre deux écrans d’échelles différentes ;
- choix d’un site dans une liste ;
- perte de la référence à la fenêtre de l’Explorateur pendant le scan ;
- sélection d’un fichier en quarantaine situé hors de la partie visible de la page.

**Défaut intermittent non résolu.** Une fois, FileZilla est entré dans
`_Site de test` entre la sélection et l’envoi. Le garde-fou a arrêté le test,
mais le dossier distant était déjà supprimé. Une frappe ou un clic pendant
l’étape est possible, sans certitude.

## Ce que le test ne vérifie pas

- **Le contenu des fichiers sur le serveur.** Le contrôle après la pause SSH porte
  sur la présence ou l’absence des cinq témoins, pas sur leur contenu.
- **La disparition des alertes.** Aucun second scan ne confirme que les fichiers
  nettoyés et blanchis ne sont plus signalés.
- **L’annulation d’un lot** et la reprise après une interruption. Un lot laissé
  en attente bloque l’exécution suivante.
- **Les deux éditions à la fois.** Les exécutables sont tous pris dans
  `GhostRider/interface/dist`. Le test lancé depuis `GhostRider` vérifie
  `GhostRider.exe`, celui de `GhostRider-Dev` vérifie `GhostRider-Dev.exe`.

## Tâches

### 1. Valider l’existant

- [x] Exécuter le test complet d’une seule traite, pause SSH et restauration comprises.
- [ ] Corriger les défauts rencontrés, avec un test de non-régression pour chacun.

### 2. Vérifier le nettoyage du serveur

- [x] Après la pause SSH, rouvrir FileZilla en lecture seule sur
  `/sites/_Site de test`. Vérifier que les deux témoins nettoyés sont absents et
  que les trois fichiers blanchis sont présents.
- [x] Arrêter le test **avant** la confirmation dans GhostRider si le serveur
  n’est pas dans l’état attendu.
- [ ] Exécuter ce contrôle en réel, avec un serveur nettoyé puis avec un serveur
  non nettoyé.

### 3. Prouver que le site est propre

- [ ] Après la quarantaine locale, relancer un scan depuis GhostRider.
- [ ] Vérifier qu’aucun des cinq témoins n’est encore signalé : deux sont en
  quarantaine, trois sont reconnus comme blanchis.
- [ ] Restaurer ensuite les deux témoins, comme aujourd’hui.

### 4. Couvrir l’annulation

- [ ] Produire un lot, l’annuler dans GhostRider, puis vérifier que les fichiers
  n’ont pas bougé et qu’un nouveau lot peut être produit.

### 5. Fiabiliser le déroulement

- [x] Choisir la langue de GhostRider avec `--langue fr` ou `--langue en`.
- [ ] Si le panneau local de FileZilla a changé avant l’envoi, rouvrir la zone
  fantôme et refaire la sélection une fois, puis revérifier avant d’envoyer.
- [ ] Permettre de reprendre à une étape choisie, avec les mêmes contrôles
  préalables, pour ne pas supprimer et renvoyer le site à chaque essai.
- [x] Choisir l’exécutable selon le projet d’où le test est lancé, sans repli sur
  l’autre.
- [ ] Terminer par un bilan : étapes réussies, durée, état du serveur et de la
  copie locale. En cas d’échec, indiquer ce qui reste à remettre en état.

### 6. Documenter

- [ ] Mettre à jour le guide `ressources/tests/README.md`.
- [x] Reporter les corrections du 25 décembre dans `GhostRider-Dev`.
- [ ] D’ici la fusion, ne modifier que la copie de `GhostRider-Dev`.

### 7. Fusionner, puis tester sur `master`

Dans cet ordre :

- [x] Enregistrer sur `dev` le choix de langue du test et son README.
- [x] Fusionner `dev` dans `master`. Les anciennes copies locales du script et du
  README, ignorées par Git dans `GhostRider/ressources/tests`, seront remplacées.
- [x] Copier `test_interface_1_Config.py` dans `GhostRider/ressources/tests` et
  vérifier que Git l’ignore. La fusion ne le transporte pas.
- [x] Fabriquer `GhostRider.exe` 1.6 et remplacer « Version 1.5 sur `master` » dans
  les consignes locales.
- [x] Faire viser `GhostRider` par le guide vidéo, `controler.py` et les tests
  internes, qui visent `GhostRider-Dev`.
- [x] Faire suivre `FABRICATION_VIDEO.md` par Git, après la livraison de la vidéo en cours.
- [x] Exécuter le test complet en français sur `GhostRider.exe` 1.6 : réussi le 26 décembre 2026.
  Le test en anglais est facultatif, par décision de l’auteur.
- [x] Faire la vidéo en français : validée par l’auteur le 26 décembre 2026. La vidéo en anglais est reportée.
- [x] Publier la release 1.6 : en ligne depuis le 26 décembre 2026.

## Critères de recette

- Deux exécutions complètes de suite réussissent, sans intervention autre que
  les confirmations FileZilla et la pause SSH.
- Si le script SSH n’est pas exécuté, le test échoue avec un message clair.
- Le second scan ne signale aucun des cinq témoins.
- À la fin, la copie locale contient ses 234 fichiers et aucun lot n’est en attente.

## Décisions à prendre

1. **Nettoyage SSH.** Proposition : le garder manuel. GhostRider n’exécute aucune
   commande SSH, et la confirmation `CONFIRMER` reste ainsi entre vos mains.
2. **État final du serveur.** Après le test, les deux témoins restent absents du
   serveur. Proposition : ne pas les renvoyer, car l’exécution suivante
   remplace tout le dossier.
