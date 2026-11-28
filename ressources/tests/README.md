# Tests utilisateur de GhostRider

## Sommaire

- [test_interface_1.py](#test_interface_1-py)
  - [Lancer le test](#lancer-le-test)
  - [Déroulement](#déroulement)
  - [Résultat attendu](#résultat-attendu)

## test_interface_1.py

Le script [test_interface_1.py](test_interface_1.py) prépare la zone fantôme locale et envoie le dossier `_Site de test` vers `/sites/_Site de test` sur la connexion FileZilla **Master Géomatique**.

### Lancer le test

Le test s’exécute dans une session Windows. Avec un seul écran, le script utilise cet écran pour FileZilla, l’Explorateur et GhostRider. Il réduit les fenêtres PyCharm visibles sans fermer les projets ni interrompre le script. Avec plusieurs écrans, il cherche un écran distinct de ceux de PyCharm et s’arrête si tous sont occupés.

Le script utilise FileZilla installé dans `C:\Program Files\FileZilla FTP Client\filezilla.exe`, la connexion enregistrée **Master Géomatique** et le dossier source `C:\Users\georg\_Zone fantôme\_Site de test`.

Depuis PowerShell, à la racine du projet, installer les dépendances lors de la première utilisation, puis lancer le test.

```powershell
python -m pip install pywinauto pywin32 termcolor
python -B ressources/tests/test_interface_1.py
```

### Déroulement

1. **Fermeture de GhostRider.** Si `GhostRider.exe` est ouvert, le script demande sa fermeture et attend que toutes ses instances soient fermées avant de poursuivre.
2. **Préparation des dossiers dans FileZilla.** FileZilla ouvre la connexion **Master Géomatique**. Le script propose de supprimer le dossier distant `/sites/_Site de test`, puis le dossier local `_Site de test - Diagnostics` dans la zone fantôme, si chacun existe. Chaque suppression concerne le dossier et son contenu. À l’invite rouge, revenir à la console. Si elle est dans PyCharm, rouvrir sa fenêtre depuis la barre des tâches ou avec Alt+Tab. Saisir exactement `CONFIRMER`. Sur un seul écran, le script réduit à nouveau PyCharm après la saisie, puis redonne le focus à la liste FileZilla concernée avant d’envoyer la demande de suppression. Valider ou annuler manuellement toute confirmation affichée par FileZilla.
3. **Envoi du site dans FileZilla.** Si le dossier local `_Site de test` est présent et que la file d’attente est vide, le script l’envoie vers `/sites`. En cas de collision, il applique le remplacement des fichiers à la file d’attente actuelle. Il tolère jusqu’à cinq transferts échoués et poursuit après la fin vérifiée de la file. Au-delà de cinq échecs, il s’arrête et laisse FileZilla ouvert.
4. **Mise à la corbeille des fichiers blanchis.** Une fois les manipulations FileZilla terminées, le script ouvre `C:\Users\georg\_Zone fantôme` au centre de l’écran choisi. La fenêtre occupe un quart de la zone de travail. Si `_Fichiers blanchis` existe, le script le sélectionne, attend deux secondes, entre dans le dossier, attend encore deux secondes et sélectionne son contenu. Après deux secondes, le script met lui-même tous les fichiers et sous-dossiers à la corbeille Windows. Cette opération est automatique. Il vérifie ensuite que `_Fichiers blanchis` est vide et actualise l’Explorateur avant de poursuivre. Un échec interrompt la suite et affiche une erreur.
5. **Lancement du scan dans GhostRider.** Après la suppression, le script attend deux secondes puis lance `interface/dist/GhostRider.exe`. Il place et maximise GhostRider sur le même écran que FileZilla et l’Explorateur. Il clique ensuite sur « Zone fantôme », attend deux secondes, clique sur « Enregistrer la zone fantôme », attend deux secondes, clique sur « Sites », attend deux secondes, puis clique sur « Enregistrer la configuration ». Après deux secondes, il clique sur « Scan », attend deux secondes, puis clique sur « Lancer le scan ».

6. **Surveillance du scan.** Le script vérifie la page Scan toutes les deux secondes et affiche un rappel d’attente toutes les trente secondes. Il confirme la réussite lorsque GhostRider 1.4 affiche « Le scan est terminé. Gérez les fichiers suspects dans l'onglet **Diagnostics**. » avec l’état « Scan terminé. ». Un échec du scan, la fermeture de GhostRider ou un démarrage non confirmé après une minute provoque un message d’erreur. Une fois le scan démarré, la surveillance se poursuit jusqu’à sa fin.

7. **Consultation du dossier des diagnostics.** Après la confirmation de fin réussie du scan, le script attend deux secondes, recentre l’Explorateur sur l’écran choisi et le remet au premier plan. Après deux secondes, il revient à `_Zone fantôme`, attend encore deux secondes et ouvre `_Site de test - Diagnostics` dans cette même fenêtre.
8. **Ouverture du dossier ScanPur.** Deux secondes après l’arrivée dans `_Site de test - Diagnostics`, le script ouvre son sous-dossier `ScanPur` dans la même fenêtre de l’Explorateur.
9. **Ouverture de la page Diagnostics.** Après deux secondes, le script revient à GhostRider et clique sur le menu « Diagnostics ».
10. **Contrôle des fichiers témoins.** Après deux secondes, le script lit la colonne « Fichier suspect » du tableau « Gestion des fichiers suspects » sur la page affichée et écrit chaque nom dans la console. Il affiche un message vert et poursuit si les cinq seules lignes correspondent à `66dbb0975findex.php`, `media/plg_editors_tinymce/js/btEFq.php`, `language/fr-FR/common_helper.php`, `templates/system/SurveyIndex.php` et `tmp/_statistics_view_scripts.php`. Si une ligne manque ou si une autre apparaît, il affiche un message rouge et arrête le script.
11. **Sélection pour blanchiment.** Après deux secondes, le script coche « Blanchir » pour `language/fr-FR/common_helper.php`, attend deux secondes, coche `templates/system/SurveyIndex.php`, attend deux secondes, puis coche `tmp/_statistics_view_scripts.php` et attend encore deux secondes. Après chaque clic, il vérifie que le nombre de lignes sélectionnées augmente.
12. **Envoi au blanchiment.** Le script vérifie le compteur et les cases des trois fichiers sélectionnés, puis active « Envoyer au blanchiment » par UI Automation, même si le bouton est hors de la zone affichée. Il attend le dialogue GhostRider jusqu’à 30 secondes et signale explicitement son absence. Quand le dialogue apparaît, le script attend deux secondes, revérifie les cases, puis confirme avec le bouton du même nom. Il attend le bilan « 3 fichier(s) envoyé(s) au blanchiment. Vous pouvez générer un script de nettoyage ciblé dans l'onglet **Nettoyages**. ». Il s’arrête si le bilan indique un autre nombre de copies ou signale un échec.
13. **Vérification des copies.** Le script remet au premier plan la fenêtre de l’Explorateur déjà utilisée et ouvre `C:\Users\georg\_Zone fantôme\_Fichiers blanchis`. Il vérifie la présence des trois fichiers à leurs chemins relatifs indiqués à l’étape 11. Un fichier absent provoque un message rouge et l’arrêt du script. Si les trois sont présents, il affiche un message vert, attend deux secondes, remet GhostRider au premier plan et attend encore deux secondes.

### Résultat attendu

La console suit le transfert FileZilla, puis la mise à la corbeille des fichiers blanchis et le scan GhostRider. À la fin réussie du scan, elle affiche « Le scan est terminé. Fin confirmée dans GhostRider. ». Le scénario se termine sur la page Diagnostics, après le message « Fin des manipulations automatisées. ».
