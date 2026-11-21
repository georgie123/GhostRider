# Tests utilisateur de GhostRider

## Sommaire

- [test_interface_1.py](#test_interface_1-py)
  - [Lancer le test](#lancer-le-test)
  - [Déroulement](#déroulement)
  - [Résultat attendu](#résultat-attendu)

## test_interface_1.py

Le script [test_interface_1.py](test_interface_1.py) prépare la zone fantôme locale et envoie le dossier `_Site de test` vers `/sites/_Site de test` sur la connexion FileZilla **Master Géomatique**.

### Lancer le test

Le test s’exécute dans une session Windows avec un écran disponible pour FileZilla. Si PyCharm est ouvert, un écran doit être libre de ses fenêtres. Le script utilise FileZilla installé dans `C:\Program Files\FileZilla FTP Client\filezilla.exe`, la connexion enregistrée **Master Géomatique** et le dossier source `C:\Users\georg\_Zone fantôme\_Site de test`.

Depuis PowerShell, à la racine du projet, installer les dépendances lors de la première utilisation, puis lancer le test.

```powershell
python -m pip install pywinauto pywin32 termcolor
python -B ressources/tests/test_interface_1.py
```

### Déroulement

1. **Fermeture de GhostRider.** Si `GhostRider.exe` est ouvert, le script demande sa fermeture et attend que toutes ses instances soient fermées avant de poursuivre.
2. **Préparation des dossiers dans FileZilla.** FileZilla ouvre la connexion **Master Géomatique**. Le script propose de supprimer le dossier distant `/sites/_Site de test`, puis le dossier local `_Site de test - Diagnostics` dans la zone fantôme, si chacun existe. Chaque suppression concerne le dossier et son contenu. À chaque invite rouge « Tapez CONFIRMER pour continuer : », saisir exactement `CONFIRMER` pour autoriser cette suppression. Toute autre réponse arrête le script. Si FileZilla affiche son propre dialogue, le valider ou l’annuler manuellement.
3. **Envoi du site dans FileZilla.** Si le dossier local `_Site de test` est présent et que la file d’attente est vide, le script l’envoie vers `/sites`. En cas de collision, il applique le remplacement des fichiers à la file d’attente actuelle. Il tolère jusqu’à cinq transferts échoués et poursuit après la fin vérifiée de la file. Au-delà de cinq échecs, il s’arrête et laisse FileZilla ouvert.
4. **Suppression finale dans l’Explorateur Windows.** Une fois les manipulations FileZilla terminées, le script ouvre `C:\Users\georg\_Zone fantôme` au centre de l’écran choisi pour FileZilla. La fenêtre occupe un quart de la zone de travail. Si `_Fichiers blanchis` existe, le script le sélectionne, attend deux secondes, entre dans le dossier, attend encore deux secondes, sélectionne tout son contenu et envoie la commande Supprimer. Confirmer manuellement la mise à la corbeille dans l’Explorateur Windows. Le script attend la fin de la suppression.
5. **Lancement du scan dans GhostRider.** Après la suppression, le script attend deux secondes puis lance `interface/dist/GhostRider.exe`. Il attend l’ouverture de la fenêtre, clique sur « Zone fantôme », attend deux secondes, clique sur « Enregistrer la zone fantôme », attend deux secondes, clique sur « Sites », attend deux secondes, puis clique sur « Enregistrer la configuration ». Après deux secondes, il clique sur « Scan », attend deux secondes, puis clique sur « Lancer le scan ».

### Résultat attendu

La console affiche le nombre de fichiers en attente, réussis et échoués. Lorsque la file est vide, que tous les succès attendus sont comptabilisés et que les compteurs restent stables, le script ferme FileZilla et affiche « FileZilla fermé. ». En cas d’échec de transfert ou de résultat invérifiable, FileZilla reste ouvert pour consultation.
