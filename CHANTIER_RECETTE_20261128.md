# Chantier GhostRider — recette du 28 novembre 2026

Chantier préparé le 30 novembre 2026 pour la branche `dev`. État **réalisé, validé et livré localement le 8 décembre 2026**. [Recette mise à jour le 30 novembre](_recettes/2026-11-28/recette.ztxt).

## Travaux réalisés

### Texte de l’encart « Grands principes »

- [x] Dans la page **Nettoyages**, remplacer le texte de l’encart par le libellé exact ci-dessous. Conserver le titre et la présentation de l’encart avertissement. [Fenêtre de l’interface](interface/fenetre.py#L592).

> Aucun nettoyage automatique ni en production ni en zone fantôme n'aura lieu. Un script SSH de mise en quarantaine puis nettoyage sera produit, mais un utilisateur humain devra l'exécuter et le confirmer manuellement.

### Nom du dossier de quarantaine

- [x] Dans le générateur utilisé pour **ScanPur - Nettoyage.ztxt**, remplacer le nom `Quarantaine ScanPur AAAAMMJJ_HHMMSS` par `Quarantaine Ghostrider AAAA-MM-JJ - HH-MM-SS`, avec la casse de la recette. Le nom cité dans la recette correspond au dossier créé sous `$HOME`. L’horodatage est calculé par le script SSH. [Appel depuis l’interface](interface/commandes_ssh.py#L28) · [Générateur ScanPur](modules/sp_scan.py#L1535).
- [x] Vérifier dans le fichier généré que le journal et les fichiers mis en quarantaine utilisent le nouveau dossier, et que le bilan affiche ce même chemin. Le changement de nom porte sur le dossier de quarantaine des fichiers suspects. La sortie de l’interface reste `ScanPur - Nettoyage.ztxt` et le journal conserve son nom propre.

## Validation

- [x] Vérifier le libellé exact et le retour à la ligne de l’encart **Nettoyages** avec Qt hors écran à 850 px de largeur.
- [x] Générer le `.ztxt` à partir d’une sélection de test et vérifier dans le texte produit la casse `Ghostrider`, les espaces autour du tiret central et le format de la date et de l’heure. Exemple attendu pour le 30 novembre 2026 à 19 h 22 min 39 s, `Quarantaine Ghostrider 2026-11-30 - 19-22-39`.
- [x] Contrôler que la simulation, la confirmation manuelle et les protections du bloc SSH restent présentes. Le `.ztxt` a été généré et inspecté localement, sans exécution SSH.
- [x] Adapter le contrôle d’identité du générateur de la recette du 18 novembre pour accepter uniquement le nouveau nom. Les sept tests ciblés passent. La suite complète compte 262 réussites et deux tests ignorés faute de privilège Windows pour les liens symboliques. [Test](_ia/_codex/test_recette_20261118.py#L45) · [Journal](_ia/_codex/validation_nettoyages_20261128.log).

```powershell
python -B -m unittest discover -s _ia/_codex -p "test_*.py" -v
```

## Documentation et livraison

- [x] Actualiser la description de **Nettoyages** et consigner la livraison dans la documentation technique. [Historique des recettes livrées](ressources/DOCUMENTATION_TECHNIQUE.md#historique-des-recettes-livrées).
- [x] Fabriquer et livrer [GhostRider-Dev.exe](interface/dist/GhostRider-Dev.exe) en version 1.4. Le binaire déplacé seul a passé les contrôles de démarrage, de scan et d’exports sur données isolées. Les sept tests ciblés passent sur les modules compilés. La capture Qt hors écran confirme la lisibilité de l’encart. `bash -n` valide la syntaxe du bloc et de son enveloppe. [Rapport et empreinte SHA-256](_ia/_codex/recette_executable_20261128/validation.json) · [Capture](_ia/_codex/recette_executable_20261128/nettoyages.png).

La version de développement précédente est archivée sous `interface/build/archives/GhostRider-Dev-avant-recette-20261128.exe`.
