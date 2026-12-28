# Chantier htaccess Joomla

**État au 28 décembre 2026 : chantier validé par l’auteur, réalisé et contrôlé.**

Ce chantier corrige deux modèles de `.htaccess` proposés par le scan Joomla. Sur certains serveurs Apache 2.4, ils rendent le
site inaccessible (erreur 500).

## Sommaire

- [Constat](#constat)
  - [Origine de l’erreur](#origine-de-lerreur)
  - [Dossiers touchés](#dossiers-touchés)
  - [Essai sur Apache](#essai-sur-apache)
- [Correction réalisée](#correction-réalisée)
- [Limite connue](#limite-connue)
- [Portée](#portée)
- [Tâches](#tâches)
- [Contrôles](#contrôles)

## Constat

Relevé le 28 décembre 2026 dans `scans/ScanJoomla.py`, avant la correction. Le fichier était identique sur `master` et `dev`.

### Origine de l’erreur

Deux modèles interdisent l’accès avec l’ancienne syntaxe d’Apache 2.2, `Order Allow,Deny` et `Deny from all` :

| Modèle | Interdit |
| --- | --- |
| `GABARIT_HTACCESS_VERROUILLAGE` | Les scripts : `.php`, `.py`, `.sh`, etc. |
| `GABARIT_HTACCESS_ANTIFINGERPRINTING` | Les fichiers `.xml` et `.ini` |

Apache 2.4 ne comprend cette syntaxe que si son module `mod_access_compat` est chargé. Sinon, il répond par une erreur 500 pour
tous les fichiers du dossier et de ses sous-dossiers, pas seulement pour les fichiers interdits.

`GABARIT_HTACCESS_REFUS_TOTAL`, dans le même fichier, gère déjà les deux syntaxes. Les modèles des scans LimeSurvey et OwnCloud
aussi.

### Dossiers touchés

| Modèle | Dossiers |
| --- | --- |
| Verrouillage | Tous les dossiers à la racine du site, sauf `administrator` et `api` : `media`, `templates`, `images`, etc. |
| Verrouillage | Les zones inscriptibles à toute profondeur, comme `administrator/cache`, et les dossiers absents de la référence |
| Anti-fingerprinting | `administrator` et `api` |

Le modèle de verrouillage est aussi ajouté à la suite de certains `.htaccess` sains, et écrit par le script SSH dans les dossiers
qu’il découvre sur le serveur.

Sur un serveur concerné, le site perdrait donc ses images, ses styles et ses scripts, et son administration serait inaccessible.
Un `.htaccess` sain fourni par Joomla et conservé tel quel n’est pas touché.

### Essai sur Apache

Essai du 28 décembre 2026 sur Apache 2.4.58 pour Windows, dans une instance séparée, avec toutes les directives autorisées
(`AllowOverride All`). Le modèle corrigé est celui de la partie suivante.

| Modèle | `mod_access_compat` | Fichiers autorisés | Fichiers interdits |
| --- | --- | --- | --- |
| Actuel | Chargé | 200 | 403 |
| Actuel | Absent | **500** | **500** |
| Corrigé | Chargé | 200 | 403 |
| Corrigé | Absent | 200 | 403 |

Les résultats sont les mêmes pour les deux modèles. PHP n’était pas chargé dans cette instance.

## Correction réalisée

Dans les deux modèles, à l’intérieur de `<FilesMatch>`, les deux lignes `Order` et `Deny` sont remplacées par le bloc déjà employé pour
LimeSurvey et OwnCloud :

```apache
<IfModule mod_authz_core.c>
Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
</IfModule>
```

Les fichiers interdits restent les mêmes. Le reste des deux modèles ne change pas, ni le choix du modèle pour chaque dossier.

## Limite connue

Un hébergeur peut restreindre les directives autorisées dans un `.htaccess`. `Order` demande l’autorisation `Limit`, `Require`
demande `AuthConfig`. Un serveur qui autorise la première sans la seconde donnerait une erreur 500 avec le modèle corrigé, alors que
le modèle actuel y fonctionne si `mod_access_compat` est chargé. L’essai l’a confirmé.

`GABARIT_HTACCESS_REFUS_TOTAL` et les modèles de LimeSurvey et OwnCloud ont déjà cette limite. Ce chantier ne la traite pas.

## Portée

- Seul `SSH_2_HtaccessJoo.sh`, produit par le scan Joomla en mode autonome, est concerné. GhostRider n’exécute pas ce script.
- L’interface ne change pas : elle ne lance pas le scan Joomla et ne produit aucun `.htaccess`.
- Un script déjà produit garde les anciens modèles : relancer le scan Joomla avant de s’en servir.
- **Pour la future page Protection :** ne pas reprendre les anciens modèles tels quels.

## Tâches

- [x] Faire relire ce chantier par l’auteur.
- [x] Corriger les deux modèles dans `scans/ScanJoomla.py`.
- [x] Adapter le test interne qui compare les modèles de Joomla à leur ancienne version : il doit accepter ces deux changements
  seulement.
- [x] Ajouter un test interne sur les deux syntaxes, pour les trois scans Joomla, LimeSurvey et OwnCloud.
- [x] Mettre à jour `ressources/DOCUMENTATION_TECHNIQUE.md`, dans la partie sur les scripts générés.

## Contrôles

- [x] Les deux modèles contiennent les deux syntaxes, à l’intérieur de `<FilesMatch>`.
- [x] Le script Bash produit reste valide (`bash -n`), et les `.htaccess` qu’il contient sont ceux attendus.
- [x] L’essai sur Apache 2.4 est refait avec les modèles corrigés du code, avec et sans `mod_access_compat`.
- [x] Les tests internes réussissent pour les deux éditions : 395 par édition.
