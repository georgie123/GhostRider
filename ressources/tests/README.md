# Tests utilisateur de GhostRider

## Sommaire

- [test_interface_1.py](#test_interface_1py)
  - [Configurer le test](#configurer-le-test)
  - [Fichiers témoins](#fichiers-témoins)
  - [Base de test pour Scan BDD](#base-de-test-pour-scan-bdd)
  - [Lancer le test](#lancer-le-test)
  - [Déroulement](#déroulement)
  - [Résultat attendu](#résultat-attendu)

## test_interface_1.py

> **Attention : ce test supprime et remplace des fichiers.** Il supprime le dossier distant `/sites/_Site de test`, le renvoie depuis la copie locale, supprime les diagnostics locaux du site de test et met à la corbeille les copies de test de `_Fichiers blanchis`. L’utiliser uniquement avec un serveur et une zone fantôme réservés aux essais.

Le script [test_interface_1.py](test_interface_1.py) est publié comme **exemple de méthode de test**. Il pilote FileZilla, l’Explorateur Windows et GhostRider pour dérouler un cas complet : envoi d’un site, scan, blanchiment, nettoyage, quarantaine et restauration. Il ne peut pas être lancé tel quel : il demande une configuration locale, un serveur de test avec accès SSH et des fichiers témoins qui ne sont pas fournis.

### Configurer le test

Copier [test_interface_1_Config_Modele.py](test_interface_1_Config_Modele.py) sous le nom `test_interface_1_Config.py`, dans le même dossier, puis renseigner :

| Valeur | Contenu |
| --- | --- |
| `SITE_FILEZILLA` | Nom exact du site de test dans le gestionnaire de sites de FileZilla |
| `ZONE_FANTOME` | Chemin absolu de la zone fantôme enregistrée dans GhostRider |
| `FILEZILLA` | Emplacement de FileZilla, s’il diffère de l’installation habituelle |
| `BASE_SCAN_BDD` | Facultatif, pour GhostRider-Dev : nom affiché de la base de test dans la page **Scan BDD** |

Cette copie est ignorée par Git et ne doit pas être publiée. Elle ne contient aucun mot de passe : FileZilla utilise la connexion enregistrée sur le poste. Le test s’arrête avant toute action si la configuration est absente, incomplète ou identique au modèle.

Le dossier distant `/sites/_Site de test` n’est volontairement pas configurable, pour qu’aucun autre dossier du serveur ne puisse être supprimé.

### Fichiers témoins

Le dossier `_Site de test` de la zone fantôme contient la copie d’un site et cinq fichiers témoins, que GhostRider doit signaler :

| Témoin | Rôle |
| --- | --- |
| `language/fr-FR/common_helper.php` | Faux positif, à blanchir |
| `templates/system/SurveyIndex.php` | Faux positif, à blanchir |
| `tmp/_statistics_view_scripts.php` | Faux positif, à blanchir |
| `66dbb0975findex.php` | Fichier infecté, à nettoyer |
| `media/plg_editors_tinymce/js/btEFq.php` | Fichier infecté, à nettoyer |

Ces fichiers ne sont pas fournis : les fichiers infectés déclencheraient les antivirus.

### Base de test pour Scan BDD

La page **Scan BDD** n’existe que dans GhostRider-Dev. Le test la contrôle seulement si `BASE_SCAN_BDD` est renseignée. Il lit la base sans jamais y écrire. Préparer d’abord :

- une base réservée aux essais, qui contient des contenus suspects fictifs et inoffensifs, et si possible des déclencheurs fictifs ;
- ses accès, avec le mot de passe, dans la page **Sites** de GhostRider-Dev ;
- le champ **Domaine du site**, dans la même page : sans lui, la recherche est refusée ;
- le fichier `contenus_suspects_attendus.json`, dans ce dossier, qui liste les contenus à retrouver. Il est ignoré par Git.

```json
[
 {"table": "articles", "champ": "texte", "enregistrement": "id = 35", "famille": "Code PHP"},
 {"code": "nom_du_declencheur", "signe": "Script externe"}
]
```

Les lignes `code` sont facultatives : elles désignent un déclencheur à retrouver dans « Code de la base ». Pour le créer et le relire, l’utilisateur de la base doit avoir le droit `TRIGGER`.

Le test vérifie ces éléments avant toute action et s’arrête s’il en manque un.

### Lancer le test

Le test s’exécute dans une session Windows. Sur un seul écran, le script réduit les fenêtres PyCharm au démarrage et utilise cet écran pour FileZilla, l’Explorateur et GhostRider. Avec plusieurs écrans, il choisit un écran libre de fenêtres PyCharm. Les écrans peuvent avoir des échelles d’affichage différentes : le script recentre la fenêtre si Windows la redimensionne.

FileZilla doit être en français : le script recherche ses champs par leur libellé. GhostRider peut être testé en français ou en anglais.

Depuis PowerShell, à la racine du projet, installer les dépendances lors de la première utilisation, puis lancer le test.

```powershell
python -m pip install pywinauto pywin32 termcolor
python -B ressources/tests/test_interface_1.py --langue fr
```

Pour tester GhostRider en anglais, remplacer `fr` par `en`. Sans l’option `--langue`, le test pose la question au départ. L’anglais demande un exécutable bilingue, en version 1.6 au minimum : le test lit les libellés anglais dans l’exécutable lui-même et s’arrête avant toute action s’ils sont absents. Les messages du test restent en français.

Le test règle la langue de GhostRider juste avant de l’ouvrir, puis remet aussitôt la langue que vous aviez choisie. La fenêtre ouverte reste dans la langue testée jusqu’à sa fermeture.

Le test vérifie les cinq fichiers témoins et la configuration du site avant d’agir. Il s’arrête aussi si `_Fichiers blanchis` contient autre chose que les trois témoins à blanchir, ou un fichier du même nom avec un autre contenu : déplacer ces éléments avant de relancer. Il affiche ensuite le site, les dossiers concernés, l’exécutable utilisé, sa version et la langue, puis attend que vous tapiez **OUI**. Toute autre réponse annule le test sans aucune action.

Le script prend toujours l’exécutable dans `interface/dist` du dossier `GhostRider`, où toutes les fabrications sont rangées. Lancé depuis `GhostRider`, il teste `GhostRider.exe` ; lancé depuis le dossier voisin `GhostRider-Dev`, il teste `GhostRider-Dev.exe`. Si l’exécutable attendu est absent, il s’arrête sans utiliser l’autre. Utiliser une fabrication qui inclut la confirmation du nettoyage SSH. Un lot déjà en attente doit être terminé ou annulé avant la relance de la recette.

### Déroulement

1. **Fermeture de GhostRider.** Le test demande la fermeture des instances de GhostRider et de GhostRider-Dev, puis attend leur arrêt.
2. **Préparation des dossiers dans FileZilla.** Le scénario attend que FileZilla confirme l’ouverture de `/sites` sur le site configuré. Il envoie ensuite les demandes de suppression du dossier distant `/sites/_Site de test` et du dossier local `_Site de test - Diagnostics` lorsqu’ils existent. Valider ou annuler les dialogues de suppression affichés par FileZilla. La suite attend la disparition du dossier concerné.
3. **Envoi du site dans FileZilla.** Si le dossier local `_Site de test` est présent et que la file d’attente est vide, le script vérifie à nouveau la destination `/sites` juste avant l’envoi. En cas de collision, il applique le remplacement des fichiers à la file d’attente actuelle. Il tolère jusqu’à cinq transferts échoués et poursuit après la fin vérifiée de la file. Au-delà de cinq échecs, il s’arrête et laisse FileZilla ouvert.
4. **Mise à la corbeille des fichiers blanchis.** Une fois les manipulations FileZilla terminées, le script ouvre la zone fantôme au centre de l’écran choisi. La fenêtre occupe un quart de la zone de travail. Si `_Fichiers blanchis` existe, le script le sélectionne, attend deux secondes, entre dans le dossier, attend encore deux secondes et sélectionne son contenu. Après deux secondes, le script met lui-même tous les fichiers et sous-dossiers à la corbeille Windows. Cette opération est automatique. Juste avant, il vérifie de nouveau que le dossier ne contient que les trois témoins du test ; sinon, il s’arrête, liste les autres éléments et ne met rien à la corbeille. Il vérifie ensuite que `_Fichiers blanchis` est vide et actualise l’Explorateur avant de poursuivre. Un échec interrompt la suite et affiche une erreur.
5. **Lancement du scan dans GhostRider.** Le script ouvre et place l’exécutable sélectionné sur l’écran réservé. Il enregistre la zone fantôme et la configuration du site de test, puis sélectionne ce site dans **Scan fichiers** et lance l’analyse.

6. **Surveillance du scan.** La console affiche un rappel toutes les trente secondes. Le scénario attend au plus une minute pour le démarrage, puis trente minutes pour la fin de l’analyse. En cas de dépassement, consulter l’étape indiquée et le journal affiché dans **Scan fichiers**.

7. **Consultation du dossier des diagnostics.** Après la confirmation de fin réussie du scan, le script attend deux secondes, recentre l’Explorateur sur l’écran choisi et le remet au premier plan. Après deux secondes, il revient à `_Zone fantôme`, attend encore deux secondes et ouvre `_Site de test - Diagnostics` dans cette même fenêtre.
8. **Ouverture du dossier Scan fichiers.** Deux secondes après l’arrivée dans `_Site de test - Diagnostics`, le script ouvre son sous-dossier `Scan fichiers` dans la même fenêtre de l’Explorateur.
9. **Ouverture de la page Diagnostics.** Après deux secondes, le script revient à GhostRider et clique sur le menu « Diagnostics ».
10. **Contrôle des fichiers témoins.** Après deux secondes, le script lit la colonne « Fichier suspect » du tableau « Gestion des fichiers suspects » sur la page affichée et écrit chaque nom dans la console. Il affiche un message vert et poursuit si les cinq seules lignes correspondent à `66dbb0975findex.php`, `media/plg_editors_tinymce/js/btEFq.php`, `language/fr-FR/common_helper.php`, `templates/system/SurveyIndex.php` et `tmp/_statistics_view_scripts.php`. Si une ligne manque ou si une autre apparaît, il affiche un message rouge et arrête le script.
11. **Sélection pour blanchiment.** Après deux secondes, le script coche « Blanchir » pour `language/fr-FR/common_helper.php`, attend deux secondes, coche `templates/system/SurveyIndex.php`, attend deux secondes, puis coche `tmp/_statistics_view_scripts.php` et attend encore deux secondes. Après chaque clic, il vérifie que le nombre de lignes sélectionnées augmente.
12. **Envoi au blanchiment.** Le scénario vérifie les trois cases, active le bouton par UI Automation et attend le dialogue GhostRider. Comme tous les dialogues de GhostRider ouverts par le test, il reste affiché au moins deux secondes avant la réponse. Le script revérifie les cases, confirme l’envoi puis attend le bilan. Une copie manquante ou une erreur interrompt le test.
13. **Vérification des copies.** Le script remet au premier plan la fenêtre de l’Explorateur déjà utilisée et ouvre le dossier `_Fichiers blanchis` de la zone fantôme. Il vérifie la présence des trois fichiers à leurs chemins relatifs indiqués à l’étape 11. Un fichier absent provoque un message rouge et l’arrêt du script. Si les trois sont présents, il affiche un message vert, attend deux secondes, remet GhostRider au premier plan et attend encore deux secondes.

14. **Production du script de nettoyage.** Dans **Nettoyages**, le scénario choisit le même site et vérifie que les deux témoins restants sont les seules cibles de `Scan fichiers - Nettoyage.ztxt`.
15. **Pause SSH manuelle.** La console affiche **TEST EN PAUSE — NETTOYAGE SSH MANUEL** et le chemin du fichier. Ouvrir un terminal SSH sur le site distant de test, exécuter le bloc, taper le mot demandé (`CONFIRMER` en français, `CONFIRM` en anglais) et vérifier son bilan. Revenir dans la console PyCharm et appuyer sur **Entrée** pour reprendre. Sur un seul écran, le script réduit de nouveau PyCharm et remet GhostRider au premier plan. **Ctrl+C** arrête le test et laisse le lot en attente.
16. **Contrôle du serveur.** Le script ouvre une nouvelle fenêtre FileZilla et lit les dossiers des cinq témoins dans `/sites/_Site de test`, sans rien modifier. Les deux témoins nettoyés doivent être absents et les trois fichiers blanchis présents. Pendant cette étape, ne toucher ni au clavier ni à la souris. Si tout est conforme, le script rouvre pendant deux secondes chacun des deux dossiers d’où les témoins nettoyés ont disparu, puis FileZilla se ferme et le test continue. Sinon, le test s’arrête avant la confirmation dans GhostRider, indique les fichiers en cause et laisse FileZilla ouvert. Le lot reste en attente : vérifier le bilan du script SSH, puis terminer ou annuler le lot avant de relancer le test. Un dossier illisible arrête aussi le test : il ne vaut pas preuve de nettoyage.
17. **Contrôle et restauration locale.** Le test confirme le lot dans GhostRider et vérifie que les deux témoins sont en quarantaine locale et que les trois fichiers blanchis sont intacts. Après deux secondes, il restaure les deux témoins via GhostRider pour préparer la prochaine recette.

18. **Scan BDD, avec GhostRider-Dev seulement.** Le script choisit le site et la base de test, liste les tables, puis cherche les contenus suspects dans toutes les tables. Il attend au plus 5 minutes pour la liste et 30 minutes pour la recherche. Il lit ensuite `Scan BDD - Contenus suspects.xlsx` et vérifie que chaque contenu attendu est signalé, au bon endroit et dans la bonne famille. Il ouvre **Diagnostics**, où sont affichés les résultats, et vérifie que le tableau correspond au classeur et que les déclencheurs attendus, s’il y en a, sont signalés dans la feuille « Code de la base ». Les autres contenus signalés sont seulement comptés : une base réelle peut en contenir. Un contenu manquant ou une recherche incomplète arrête le test. Cette étape vient en dernier : son échec ne remet pas en cause les précédentes.

### Résultat attendu

La console indique chaque étape jusqu’au message « Fin des manipulations automatisées. ». La recette se termine dans **Nettoyages**, ou dans **Diagnostics** si Scan BDD est testé, avec les fichiers témoins restaurés dans la copie locale. Les erreurs d’attente indiquent l’étape concernée.
