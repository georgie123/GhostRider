# Publication du test d’interface sur Git

> **Chantier clôturé le 26 décembre 2026.** Le test est publié sur `dev` et `master`, et le
> test complet a réussi avec `GhostRider.exe` 1.6. Les améliorations du déroulement sont suivies
> dans la [finalisation du test](https://github.com/georgie123/GhostRider/blob/dev/CHANTIER_FINALISATION_TEST_INTERFACE.md).

## Sommaire

- [Objectif](#objectif)
- [Constat](#constat)
- [Risque principal](#risque-principal)
- [Solution proposée](#solution-proposée)
- [Tâches](#tâches)
- [Critères de recette](#critères-de-recette)
- [Décisions prises](#décisions-prises)

## Objectif

Publier `ressources/tests/test_interface_1.py` et `ressources/tests/README.md`
sans donnée personnelle, **pour montrer la méthode de test**. Une autre personne
doit pouvoir comprendre le déroulement et les contrôles.

Permettre à d’autres de lancer le test n’est pas un objectif de ce chantier : il
demande FileZilla en français, un serveur FTP avec accès SSH et des fichiers
témoins non fournis. Quelqu’un peut malgré tout essayer : le test doit alors
s’arrêter sans rien supprimer.

## Constat

État relevé avant les travaux du 25 décembre. Le script ne contient **aucun mot de passe, jeton ni clé**. FileZilla se
connecte avec un site enregistré sur le poste. Il reste des données personnelles.

| Donnée | Emplacement | Traitement |
|---|---|---|
| Nom du site enregistré dans FileZilla | Constante `SITE`, six messages écrits en dur, dont un dans le contrôle du serveur, guide | Configuration locale |
| Chemin du profil Windows | Constante `REPERTOIRE_LOCAL`, guide | Configuration locale |
| Dossier distant `/sites` | Constante `REPERTOIRE_DISTANT`, contrôles, messages, guide | Aucun : ce nom n’a rien de personnel et reste fixe |
| Identifiant et serveur FTP | Absents du code, mais **affichés dans la console** : le titre de la fenêtre FileZilla est recopié par `placer_fenetre_sur_ecran` | Afficher seulement « FileZilla » |
| Identifiant et serveur FTP | Fenêtre FileZilla visible sur une vidéo ou une capture du test | Masquer ou ne pas publier |

L’identifiant et le serveur FTP n’apparaissent dans aucun commit.

## Risque principal

Le test supprime un dossier distant, envoie des fichiers et vide un dossier
local. Aujourd’hui, les noms écrits en dur servent aussi de garde-fous : les
contrôles refusent toute autre cible. Rendre ces valeurs configurables sans
précaution permettrait de viser un vrai site par erreur.

Le contenu de `_Fichiers blanchis` est mis à la corbeille sans confirmation. Depuis
le 25 décembre, le test refuse de le faire si le dossier contient autre chose que
les trois témoins.
Ce dossier est commun à tous les sites. Dès qu’un vrai site est ajouté dans
GhostRider, chez l’auteur comme chez un autre utilisateur, il peut contenir des
fichiers à conserver.

## Solution proposée

Reprendre la convention des scans : un modèle anonymisé suivi par Git et une
configuration active ignorée. Placer les deux dans `ressources/tests/`, car
`configs/` est réservé au mode autonome.

| Fichier | Suivi par Git | Contenu |
|---|---|---|
| `test_interface_1_Config_Modele.py` | Oui | Valeurs fictives et commentaires |
| `test_interface_1_Config.py` | **Non** | Valeurs du poste de test |

Deux valeurs sont à renseigner : le site FileZilla et la zone fantôme. Le chemin
de FileZilla garde sa valeur par défaut et peut être remplacé.

Garder dans le code, **non configurables**, le dossier distant `/sites` et les
noms `_Site de test`, `_Site de test - Diagnostics` et `_Fichiers blanchis`. Seul
`/sites/_Site de test` peut ainsi être supprimé ou remplacé sur le serveur.

## Tâches

### 1. Sortir les données personnelles

- [x] Créer le modèle et la configuration active. Ajouter cette dernière à
  `ressources/tests/.gitignore` **avant** d’y inscrire les valeurs.
- [x] Charger la configuration au lancement du test, et non à l’import, pour que
  les tests internes fonctionnent sans elle.
- [x] Remplacer le nom du site écrit en dur dans les messages par la valeur
  configurée, y compris dans le contrôle du serveur après la pause SSH.
- [x] Remplacer le titre complet de FileZilla par « FileZilla » dans la console.

### 2. Renforcer les garde-fous

- [x] Au départ, puis juste avant la mise à la corbeille, vérifier que
  `_Fichiers blanchis` ne contient que les trois témoins du test. Sinon, arrêter et
  lister les autres fichiers, sans rien déplacer.
- [x] Arrêter le test avant toute action si la configuration est absente,
  incomplète ou encore égale au modèle.
- [x] Afficher au départ le site, le dossier distant et la zone fantôme, puis
  demander une confirmation unique avant de fermer GhostRider et d’ouvrir FileZilla.
- [x] Conserver les contrôles actuels, qui refusent toute cible autre que
  `/sites/_Site de test`.

### 3. Adapter le guide

- [x] Remplacer le nom du site et les chemins personnels par des valeurs génériques.
- [x] Annoncer dès le début que le test supprime et remplace des fichiers, et
  qu’il est publié comme exemple.
- [x] Décrire le rôle des cinq témoins et préciser qu’ils ne sont pas fournis.
- [x] Présenter en quelques lignes la configuration locale et les prérequis, dont
  FileZilla en français.

### 4. Vérifier, puis publier

- [x] Couvrir les nouveaux refus dans les tests internes, qui restent locaux.
- [x] Rechercher dans les fichiers à publier le nom du site FileZilla, le nom
  du profil Windows, l’identifiant et le serveur FTP. Aucun résultat n’est attendu.
  Recherche faite le 25 décembre ; à refaire juste avant l’enregistrement dans Git.
- [x] Rejouer le test complet avec la configuration locale.
- [x] Ignorer `ressources/videos/` dans `.gitignore`.
- [x] Retirer `/test_interface_1.py` et `/README.md` de
  `ressources/tests/.gitignore`.
- [x] Relire la différence, puis enregistrer dans Git : publié sur `dev` le
  25 décembre 2026, commit `ce8f537`.
- [x] À la fusion de `dev`, reprendre la même version dans `master` et y
  rejouer le test avec `GhostRider.exe`.

## Critères de recette

- Sans configuration locale, le test s’arrête sans ouvrir FileZilla ni fermer GhostRider.
- Aucune donnée personnelle dans les fichiers suivis ni dans la console, hors
  chemins et nom de site choisis par la personne qui lance le test.
- Un fichier étranger au test dans `_Fichiers blanchis` bloque la mise à la corbeille.
- Aucun fichier témoin n’est suivi par Git.
- Le test complet réussit sur le poste de l’auteur, avec un ou plusieurs écrans.
- `git status` ne propose jamais la configuration active.

## Décisions prises

Décisions de l’auteur du 25 décembre 2026 :

1. **But de la publication.** Montrer la méthode de test, sans chercher à la rendre
   utilisable partout.
2. **Fichiers témoins.** Ne pas les publier, même inactifs, pour éviter les alertes
   antivirus et un signalement du dépôt. Décrire seulement leur rôle.
3. **`_Fichiers blanchis`.** Refuser de vider ce dossier s’il contient autre chose
   que les trois témoins.
4. **Dossier distant.** Garder `/sites` fixe. Seuls le site FileZilla et la zone
   fantôme passent dans la configuration locale.
