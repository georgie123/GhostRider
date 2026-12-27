# Chantier divers gestion interne

**État au 27 décembre 2026 : chantier réalisé. Le nouveau répertoire est en service et les deux anciennes copies sont
supprimées, après accord de l’auteur. Il reste un répertoire temporaire à retirer à la main dans `GhostRider`, car Windows en
refuse l’accès.**

Ce chantier porte sur le répertoire local des tests internes et des outils de travail. Il n’est pas suivi par Git et ne
fait pas partie du programme.

## Sommaire

- [Questions posées](#questions-posées)
- [Constat](#constat)
  - [Ce qui est nécessaire](#ce-qui-est-nécessaire)
  - [Ce qui est inutile](#ce-qui-est-inutile)
  - [Deux copies qui divergent](#deux-copies-qui-divergent)
  - [Aucune sauvegarde](#aucune-sauvegarde)
- [Organisation proposée](#organisation-proposée)
- [Décisions prises](#décisions-prises)
- [Tâches](#tâches)
- [Contrôles](#contrôles)

## Questions posées

| Question | Réponse courte |
| --- | --- |
| Ce répertoire est-il nécessaire ? | Oui, mais pour une petite partie seulement : tests internes et quelques outils |
| Est-il bien organisé pour les outils qui s’en servent ? | Utilisable, mais à simplifier : tout est au même niveau, sans mode d’emploi |
| Reste-t-il des choses inutiles ? | Oui, presque tout le volume : environ 1,2 Go |

## Constat

Relevé le 26 décembre 2026, avant le rangement.

| Répertoire de travail | Taille | Fichiers |
| --- | --- | --- |
| `GhostRider` | environ 1,2 Go | près de 20 000 |
| `GhostRider-Dev` | 7,4 Mo | 190 |

Le programme et sa fabrication n’en dépendent pas : aucun fichier suivi par Git n’y fait référence.

### Ce qui est nécessaire

- **Les tests internes**, lancés avant chaque fabrication : 30 fichiers dans `GhostRider-Dev`, et 4 autres présents
  seulement dans `GhostRider`.
- **Les références comparées par ces tests** : trois anciens scans, les analyseurs BDD d’avant leur chantier et un relevé
  du script de nettoyage. Leurs noms font penser à de vieilles sauvegardes, mais les supprimer casserait des tests.
- **Les outils du cycle de publication** : séparation des branches, fabrication de l’édition de développement,
  contrôle des exécutables, captures des README, relevé des textes à traduire et ouverture de l’interface sur un autre
  écran.
- **Le journal de référence de la suite stable** : la fabrication s’en sert pour distinguer les erreurs déjà connues des
  nouvelles.
- **Le suivi des incidents du test complet**, utile pour comprendre les corrections du scénario.

L’ensemble représente quelques mégaoctets.

### Ce qui est inutile

| Contenu | Taille approximative | Remarque |
| --- | --- | --- |
| Contrôles de la version 1.5 | 586 Mo | Dont quatre anciens exécutables GhostRider, soit 290 Mo |
| Copies ayant servi à une comparaison en octobre | 231 Mo | Comparaison terminée |
| Recette de l’harmonisation des nettoyages | 181 Mo | Chantier livré |
| Recettes d’exécutables des anciennes versions | 90 Mo | Refaites à chaque fabrication |
| Captures des anciennes recettes | 40 Mo | Certaines sont recréées par les tests |
| Bibliothèques Python copiées | 29 Mo | Aucun outil actuel ne les utilise |
| Journaux, scripts à usage unique et dossiers temporaires | quelques Mo | Plus de 100 fichiers d’anciennes recettes |

Dans `GhostRider-Dev`, les quatre recettes d’exécutables de la 1.6 et les journaux de la version multilingue sont aussi
à supprimer.

### Deux copies qui divergent

Chaque répertoire de travail a sa propre copie des tests, modifiée séparément. Sur les 27 fichiers communs, 18 sont
différents :

- 14 sont plus récents dans `GhostRider-Dev` ;
- 4, qui portent sur le test complet, sont plus récents dans `GhostRider`.

Avec les 4 fichiers présents seulement dans `GhostRider`, soit 24 tests, **aucune des deux copies ne lance tous les tests
à jour**. C’est le point le plus important à corriger.

### Aucune sauvegarde

Ce répertoire n’est ni suivi par Git ni publié. Une suppression par erreur ou une panne du disque ferait perdre tous les
tests internes.

## Organisation proposée

Garder une seule copie, dans `GhostRider-Dev`, là où se fait le développement. Ne plus en avoir dans `GhostRider`.

| Sous-répertoire | Contenu | Durée de vie |
| --- | --- | --- |
| `tests` | Tests internes | Permanent |
| `references` | Fichiers comparés par les tests | Permanent |
| `outils` | Outils réutilisables, sans date dans leur nom | Permanent |
| `notes` | Suivi des incidents et anciens chantiers à garder | Permanent |
| `temporaire` | Captures, journaux, recettes d’exécutables, essais | Vidé après chaque publication |

- Nommer le répertoire `_outils_locaux`, un nom neutre qui ne dépend d’aucun outil particulier, et supprimer le niveau
  intermédiaire : les cinq sous-répertoires sont placés directement dedans.
- Ajouter un mode d’emploi court : rôle de chaque sous-répertoire, liste des outils, commande des tests.
- Faire écrire les captures et les journaux des tests dans `temporaire`.
- Ne plus y copier d’exécutable : l’historique Git et les publications suffisent.

## Décisions prises

- [x] **Sauvegarde.** Décidé le 27 décembre 2026 : une archive datée, sans `temporaire`, faite après chaque publication.
- [x] **Emplacement de l’archive.** Décidé le 27 décembre 2026 : répertoire `_old`, à la racine de `GhostRider`, ignoré par
  Git. Il est sur le même disque que le projet : il protège d’une suppression par erreur, pas d’une panne du disque.
- [x] **Anciens chantiers.** Décidé le 27 décembre 2026 : garder dans `notes` la vingtaine de chantiers d’avant la 1.5, très
  légers.
- [x] **Essais de logo et de bannière.** Décidé le 27 décembre 2026 : les déplacer hors de ce répertoire s’ils servent
  encore. En attendant l’emplacement choisi par l’auteur, ils sont conservés dans `notes`.
- [x] **Nom du répertoire.** Décidé le 27 décembre 2026 : `_outils_locaux`, à la racine de `GhostRider-Dev`.
- [x] **Journal de référence de la suite stable.** Il n’est plus nécessaire : la fabrication utilise le lanceur de tests, qui
  réussit sans erreur connue.
- [x] **Fabrication.** Aucune fabrication d’interface dans ce chantier, selon les consignes locales.
- [x] **Contrôles de la version 1.5.** Décidé le 27 décembre 2026 : garder seulement le bilan écrit, dans `notes`.

## Tâches

Réalisées le 27 décembre 2026.

- [x] Faire trancher les points ci-dessus par l’auteur.
- [x] Faire une archive des éléments à garder juste avant le rangement, puis vérifier qu’elle se relit : 388 fichiers relus à
  l’identique.
- [x] Ajouter aux outils un script qui crée l’archive datée, et l’appeler à la fin du cycle de publication : `archiver.py`.
- [x] Réunir les tests des deux copies dans `GhostRider-Dev`, en gardant la version la plus récente et en vérifiant
  chaque différence.
- [x] Refaire la liste des fichiers inutiles : la préparation de la 1.7 en a ajouté dans `GhostRider-Dev`.
- [x] Faire ignorer `_outils_locaux` par Git avant de le créer, pour ne jamais le publier.
- [x] Créer les sous-répertoires, déplacer les fichiers et adapter leurs chemins, y compris dans les tests et les outils.
- [x] Mettre à jour les consignes locales : emplacements, commande des tests, règle de nettoyage après publication.
- [x] Présenter à l’auteur la liste exacte des suppressions, puis supprimer après son accord.
- [x] Supprimer la copie de `GhostRider`, après réussite des contrôles : environ 1,2 Go libérés.

## Contrôles

| Contrôle | Résultat le 27 décembre 2026 |
| --- | --- |
| Tests avant le rangement | 363 par édition, tous réussis |
| Tests après le rangement | 392 par édition, tous réussis. Aucun ancien test perdu |
| Tests corrigés | Un test présent seulement dans `GhostRider` cherchait encore l’ancien nom « Scan ». Deux tests du blanchiment attendaient encore le remplacement d’un fichier déjà blanchi, abandonné le même jour |
| Tests après les suppressions | 392 par édition, tous réussis. Deux fichiers de tests interrompus par leur délai, ordinateur surchargé, ont été relancés avec succès |
| Séparation des branches | Réussie dans une copie isolée, avant et après une fusion simulée, sans rien pousser |
| Contrôle d’un exécutable | Contenu, tests et scan réussis avec `GhostRider-Dev.exe` 1.7. Contrôle de la fenêtre non lancé |
| Répertoire absent du dépôt public | Vérifié : ignoré par Git dans les deux répertoires de travail |

L’outil de fabrication est adapté, mais sera essayé à la prochaine fabrication.
