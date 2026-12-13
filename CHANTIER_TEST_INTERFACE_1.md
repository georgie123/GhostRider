# Chantier — test de l’interface et nettoyage de bout en bout

**Chantier commun à `master` et `dev`.** L’objectif est de disposer d’une recette de base que l’utilisateur lance lui-même depuis PyCharm, après une modification de GhostRider ou à tout autre moment. Le lancement reste à sa demande. [Scénario actuel](ressources/tests/README.md) · [Script de test](ressources/tests/test_interface_1.py).

## Ce que couvre déjà la recette

Le scénario prépare le site de test avec FileZilla, lance ScanPur depuis l’interface, vérifie les cinq fichiers témoins dans Diagnostics et contrôle les trois copies au blanchiment. Cette séquence valide déjà la détection et le parcours de blanchiment. Elle s’arrête après la vérification des copies, avant le passage dans Nettoyages. [Fin du scénario actuel](ressources/tests/test_interface_1.py#L1205).

Pour faciliter les vérifications courantes, proposer un parcours de base avec une copie locale de référence et un parcours complet qui ajoute FileZilla et l’essai du nettoyage à distance. Le premier peut vérifier l’ouverture, le scan, les résultats et le blanchiment. Le second contrôle aussi la préparation du site distant et son état après nettoyage.

## Retirer les saisies de la console

- Les deux saisies `CONFIRMER` précèdent les demandes de suppression du dossier distant `/sites/_Site de test` sur la connexion de test et du dossier local `_Site de test - Diagnostics`. Leur retrait permettrait d’envoyer ces demandes sans revenir dans PyCharm.
- Conserver l’annonce de chaque cible, les contrôles du panneau et du dossier sélectionné juste avant l’action, ainsi que l’attente de la disparition du dossier avant de poursuivre. FileZilla conserve ses dialogues et l’utilisateur décide lorsqu’ils s’affichent. Si FileZilla n’affiche aucun dialogue, sa suppression peut démarrer dès que le script lui transmet la demande. [Suppression distante](ressources/tests/test_interface_1.py#L776) · [Suppression locale](ressources/tests/test_interface_1.py#L920).

## Choisir les validations à conserver

| Étape | Comportement actuel | Piste pour la recette |
| --- | --- | --- |
| Suppression dans FileZilla | L’utilisateur répond aux deux invites de la console, puis accepte ou annule les dialogues affichés par FileZilla. | Retirer les saisies de la console en premier. Garder la décision humaine dans FileZilla lorsqu’un dialogue s’affiche. Distinguer une annulation détectée d’un délai dépassé. |
| Remplacement pendant le transfert | Le test choisit déjà le remplacement limité à la file d’attente en cours et valide le dialogue. | Conserver ce parcours et les contrôles du dialogue. |
| Envoi au blanchiment | Le test clique déjà sur le bouton de confirmation après avoir revérifié les trois cases, puis attend le bilan. | Conserver le clic dans la vraie interface et le contrôle du résultat. |
| Application du nettoyage en SSH | Le scénario s’arrête avant Nettoyages. Le bloc produit présente une simulation, puis demande une confirmation. | Automatiser d’abord la préparation et la vérification du résultat, avec confirmation finale par l’utilisateur. Discuter ensuite de l’intérêt d’automatiser cette confirmation dans une recette dédiée au site de test. |

Les confirmations automatisées doivent passer par les mêmes contrôles et les mêmes dialogues que lors d’une utilisation manuelle. L’intérêt est de tester le comportement réel de GhostRider.

## Prolonger la recette jusqu’au nettoyage

1. Après le blanchiment, ouvrir **Nettoyages** pour le même site et vérifier les lignes restantes. Les copies réussies retirent leurs lignes du classeur partagé. Pour tester la quarantaine des cinq fichiers témoins, prévoir un passage distinct avec un jeu de départ restauré. [Mise à jour du classeur](interface/blanchiment.py#L86).
2. Cocher uniquement les témoins attendus pour le nettoyage, produire `ScanPur - Nettoyage.ztxt` et vérifier qu’il vient de l’exécution courante et contient exactement la sélection prévue. [Production du script](interface/commandes_ssh.py#L31).
3. Faire un premier essai sur le site réservé au test, avec simulation et confirmation manuelle du bloc de nettoyage. Le scénario `test_interface_1.py` pourrait ensuite accompagner l’exécution sur ce même site de test et reprendre au bilan. Vérifier la connexion, la racine du site et le résultat de la simulation avant toute application. L’interface GhostRider continue de produire le fichier localement.
4. Vérifier que les fichiers visés ont quitté le site et sont présents en quarantaine, que les témoins sains sont intacts et que le bilan signale les échecs éventuels. Récupérer une nouvelle copie du site nettoyé pour vérifier par ScanPur que les alertes ciblées ont disparu.

## Points à améliorer dans les délais et le diagnostic

- **FileZilla.** Plusieurs délais, de la recherche de la fenêtre à sa fermeture après transfert, remontent le même message. Indiquer l’étape précise, l’état observé et le temps écoulé. Pour le transfert, distinguer la limite totale de douze heures d’une absence de progression. Tenir compte des dialogues qui attendent une action humaine. [Bloc FileZilla](ressources/tests/test_interface_1.py#L1020) · [Suivi du transfert](ressources/tests/test_interface_1.py#L702).
- **Scan.** Le démarrage est borné à une minute, mais la fin peut être attendue indéfiniment une fois le scan démarré. Prévoir un délai de fin adapté au jeu de test et afficher le dernier état visible ainsi que le journal à consulter. [Surveillance du scan](ressources/tests/test_interface_1.py#L99).
- **Interface lente.** Remplacer progressivement les pauses fixes qui supposent qu’une fenêtre ou une liste est prête par des attentes bornées sur l’état attendu. Conserver les vérifications de placement et de focus utiles à l’automatisation.
- **Exécutable testé.** Contrôler sa présence et son identité au début de la recette, avant les opérations FileZilla. Le scénario vise actuellement `GhostRider.exe`, y compris quand il est lancé depuis le dossier `dev`. Préciser quel exécutable doit être testé et l’afficher au démarrage pour éviter de valider une fabrication antérieure. [Chemin actuel de l’exécutable](ressources/tests/test_interface_1.py#L41).

Pour valider les évolutions, prévoir des cas de fenêtre lente, de transfert bloqué, de scan qui ne se termine pas et de cible différente de celle attendue. Chaque échec doit indiquer l’étape en cause et interrompre la suite du scénario.
