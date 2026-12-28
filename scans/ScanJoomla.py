"""Analyse Joomla complète, configurée uniquement par ScanJoomla_Config.py."""
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import base64
import difflib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import shlex
import time
from datetime import datetime
try:
    from termcolor import colored
except ImportError:
    def colored(texte, *args, **kwargs):
        return texte
import pandas as pd
from modules.chemins_analyses import valider_destination
from modules.qualification_alertes import CATEGORIE_LIGNE_LONGUE, priorite_categorie, fusionner_alertes
from modules.fonctions_generiques import commandeBlanchimentFichier, motifsHtaccess, exporterExcelMisEnForme
from modules.motifs_recherche import backdoorsSuspects, chainesSuspects, MOTIFS_EXCLUS_FICHIERS_LANGUE

# CHEMINS
from configs import ScanJoomla_Config as configuration
from configs.ScanJoomla_Config import ZONE_FANTOME, REPERTOIRE_SITE_PIRATE, REPERTOIRE_BLANCHIS, REPERTOIRE_SITE_SAIN, DOMAINE_SITE


def resoudreRepertoire(valeur, base):
    chemin = Path(valeur).expanduser()
    return (chemin if chemin.is_absolute() else base / chemin).resolve()


cheminTravail = resoudreRepertoire(ZONE_FANTOME, Path(configuration.__file__).resolve().parent)
cheminPirate = resoudreRepertoire(REPERTOIRE_SITE_PIRATE, cheminTravail)
cheminSain = resoudreRepertoire(REPERTOIRE_SITE_SAIN, cheminTravail)
cheminDossierBlanchis = resoudreRepertoire(REPERTOIRE_BLANCHIS, cheminTravail)
cheminRacineAnalyse = cheminTravail / (cheminPirate.name + ' - Diagnostics')
cheminRacinePiratage = cheminRacineAnalyse / 'Joomla'

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
# Supprimer le fichier de cache pour imposer un recalcul complet après une nouvelle capture.
# Toutes les analyses complémentaires sont conservées, sans configuration externe.
ANALYSES_COMPLEMENTAIRES = True
from modules.maintenance import EmpreinteEnCache, PreparerCacheSain, PublierCacheSain, SupprimerSortie, HachageFichier, SignatureRapide, EcrireJsonAtomique
from modules.analyses_complementaires import ObfuscationLongue, AnalyserComplements

# CHEMIN DU RAPPORT GÉNÉRÉ (TEXTE ET EXCEL) : NE CONTIENT QUE LES ÉLÉMENTS SUSPECTS (AJOUTÉS/MODIFIÉS AVEC ALERTE),
# PAS LES SIMPLES AJOUTÉ/MODIFIÉ SANS MOTIF - VOIR cheminRapportComplet POUR LA VERSION EXHAUSTIVE
cheminRapport = cheminRacinePiratage / 'Rapport Analyse - Joo.txt'
cheminRapportExcel = cheminRacinePiratage / 'Rapport Fichiers - Joo.xlsx'

# CHEMIN DU RAPPORT COMPLET (TEXTE UNIQUEMENT) : VERSION EXHAUSTIVE INCLUANT AUSSI LES SIMPLES AJOUTÉ/MODIFIÉ SANS
# MOTIF SUSPECT, POUR UNE CONSULTATION APPROFONDIE ULTÉRIEURE SI BESOIN - JAMAIS AFFICHÉE EN CONSOLE (TROP VOLUMINEUX)
cheminRapportComplet = cheminRacinePiratage / 'Rapport Analyse Complet - Joo.txt'

# DOSSIER OÙ CHAQUE FICHIER SUSPECT (AVEC ALERTE) EST COPIÉ (PAS DÉPLACÉ, L'ORIGINAL RESTE SUR LE SITE PIRATE JUSQU'AU
# NETTOYAGE SSH), EN CONSERVANT SON CHEMIN RELATIF, POUR CONSULTATION VISUELLE DIRECTE SANS NAVIGUER DANS L'ARBORESCENCE
# COMPLÈTE DU SITE. RECRÉÉ VIDE À CHAQUE EXÉCUTION (LA COPIE REFLÈTE TOUJOURS L'ÉTAT DE LA DERNIÈRE ANALYSE)
cheminDossierSuspectsArborescence = cheminRacinePiratage / '_Fichiers Suspects Arborescence - Joo'

# MÊMES FICHIERS QUE cheminDossierSuspectsArborescence, MAIS À PLAT (SANS SOUS-DOSSIERS, SEUL LE NOM DE FICHIER EST
# CONSERVÉ) : UTILE POUR UNE VÉRIFICATION EN MASSE DE LEUR LÉGITIMITÉ SANS REMONTER L'ARBORESCENCE D'ORIGINE. SI DEUX
# FICHIERS SUSPECTS DE CHEMINS DIFFÉRENTS PARTAGENT LE MÊME NOM, LE PLUS RÉCEMMENT COPIÉ ÉCRASE LE PRÉCÉDENT DANS CE
# DOSSIER (SANS CONSÉQUENCE : cheminDossierSuspectsArborescence RESTE LA RÉFÉRENCE COMPLÈTE ET SANS PERTE). RECRÉÉ VIDE
# À CHAQUE EXÉCUTION COMME cheminDossierSuspectsArborescence
cheminDossierSuspectsCumul = cheminRacinePiratage / '_Fichiers Suspects Cumul - Joo'
cheminGestionFichiersSuspects = cheminRacinePiratage / '_Fichiers Suspects Gestion - Joo.xlsx'

# DOSSIER DE "BLANCHIMENT" MANUEL : APRÈS RELECTURE DES FICHIERS DANS cheminDossierSuspectsArborescence OU
# cheminDossierSuspectsCumul, DÉPLACEZ-Y CEUX CONFIRMÉS LÉGITIMES (EX. BIBLIOTHÈQUE VENDOR CONNUE) - À LA PROCHAINE
# EXÉCUTION, TOUT FICHIER DONT L'EMPREINTE SHA256 CORRESPOND EXACTEMENT À UN FICHIER PRÉSENT ICI (À N'IMPORTE QUEL
# EMPLACEMENT DANS CE DOSSIER - ARBORESCENCE D'ORIGINE RESPECTÉE OU DÉPOSÉ DIRECTEMENT À LA RACINE, PEU IMPORTE : LE
# BLANCHIMENT SE FAIT PAR CONTENU, JAMAIS PAR CHEMIN NI PAR NOM) EST EXCLU DE TOUTES LES ALERTES, DES DEUX RAPPORTS ET
# DU SCRIPT SSH DE NETTOYAGE - VOIR chargerEmpreintesBlanchies(). CRÉÉ VIDE S'IL N'EXISTE PAS ENCORE, JAMAIS VIDÉ NI
# MODIFIÉ AUTOMATIQUEMENT PAR LE SCRIPT (CONTRAIREMENT AUX DEUX DOSSIERS DE FICHIERS SUSPECTS CI-DESSUS)
# EMPLACEMENT VOLONTAIREMENT HORS DE cheminRacinePiratage (.parent, PAS UN SOUS-DOSSIER) : À CÔTÉ DU DOSSIER DU SITE
# PIRATÉ LUI-MÊME (EX. .../Piratages/_Fichiers blanchis, À CÔTÉ DE .../Piratages/Piratage Joomla), PAS DEDANS
# LE CHEMIN EXPLICITE DE BLANCHIMENT VIENT DU MODULE DE PARAMÈTRES.

# CHEMIN DE LA LISTE DES FICHIERS MODIFIÉS À RESTAURER DEPUIS LA VERSION SAINE (JAMAIS SUPPRIMÉS AUTOMATIQUEMENT)
cheminListeARestaurer = cheminRacinePiratage / 'Fichiers Modifiés À Restaurer.txt'

# CHEMIN DU CACHE D'EMPREINTES DU SITE SAIN (ACCÉLÈRE LES EXÉCUTIONS SUIVANTES, LA RÉFÉRENCE NE CHANGE PAS)
cheminCacheSain = cheminRacineAnalyse / '_Cache Index Site Sain Joo.json'

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
# TANT QUE LE CONTENU DE cheminPirate NE CHANGE PAS, LE CACHE EST NEUTRE (MÊMES RÉSULTATS, PLUS VITE). LA RÉUTILISATION
# D'UN SHA256 EXIGE TAILLE + MTIME EN NANOSECONDES + SIGNATURE RAPIDE SUR LE DÉBUT/MILIEU/FIN DU FICHIER IDENTIQUES :
# CELA RÉDUIT FORTEMENT LE RISQUE DE TIMESTOMPING PAR RAPPORT À TAILLE+MTIME SEUL, SANS ÊTRE UNE GARANTIE ABSOLUE CONTRE
# UNE MODIFICATION DÉLIBÉRÉE LIMITÉE À UNE ZONE NON ÉCHANTILLONNÉE. APRÈS CHAQUE NOUVELLE CAPTURE DU SITE, REMETTRE
# SUPPRIMER LE CACHE POUR IMPOSER UN RECALCUL COMPLET.
cheminCachePirate = cheminRacineAnalyse / '_Cache Index Site Piraté Joo.json'

# CHEMIN DU SCRIPT SSH UNIQUE GÉNÉRÉ (TOUS LES ÉLÉMENTS DÉTECTÉS EN UNE SEULE FOIS, Y COMPRIS LES SUSPECTS HORS COMPARAISON),
# À UPLOADER ET EXÉCUTER SUR INFOMANIAK. TOUJOURS EN SIMULATION PAR DÉFAUT, APPLICATION RÉELLE UNIQUEMENT AVEC --executer
# PUIS CONFIRMATION EXPLICITE (TAPER CONFIRMER). PRÉFIXE _1_ : PREMIER SCRIPT À EXÉCUTER DE LA SUITE DES 3
cheminScriptSSH = cheminRacinePiratage / 'SSH_1_NettoyageJoo.sh'

# CHEMIN DU SCRIPT SSH DÉDIÉ À LA STANDARDISATION COMPLÈTE DES .htaccess DU SITE (SAUF CELUI DE LA RACINE, JAMAIS TOUCHÉ) :
# SUPPRIME TOUS LES .htaccess EXISTANTS (SAUVEGARDÉS AU PRÉALABLE) PUIS EN RECRÉE UN DANS CHAQUE RÉPERTOIRE SELON DEUX
# GABARITS FIXES, REMPLAÇANT LA CORRECTION AU CAS PAR CAS DES SEULS .htaccess DÉTECTÉS SUSPECTS PAR UNE STANDARDISATION
# SYSTÉMATIQUE DE TOUT LE SITE - VOIR genererScriptSSHHtaccessStandard(). PRÉFIXE _2_ : DEUXIÈME SCRIPT DE LA SUITE
cheminScriptSSHHtaccess = cheminRacinePiratage / 'SSH_2_HtaccessJoo.sh'

# CHEMIN DU SCRIPT SSH DÉDIÉ À LA RESTRICTION DES DROITS CHMOD SUR TOUT LE SITE (DÉFENSE EN PROFONDEUR EN COMPLÉMENT DES
# .htaccess) : RÉPERTOIRES DE LA STRUCTURE OFFICIELLE (SAUF CONTENU CACHE/UPLOAD/RUNTIME) ET TOUT RÉPERTOIRE HORS
# STRUCTURE CONNUE PASSENT EN 555, LEURS FICHIERS DIRECTS EN 444 - VOIR genererScriptSSHChmod(). PRÉFIXE _3_ : DERNIER
# SCRIPT DE LA SUITE, À EXÉCUTER APRÈS LES DEUX PREMIERS POUR VERROUILLER LE SITE UNE FOIS LE NETTOYAGE TERMINÉ
cheminScriptSSHChmod = cheminRacinePiratage / 'SSH_3_ChmodJoo.sh'

# Chemin serveur dérivé du domaine configuré, sans fichier d'accès ni connexion.
domainSource = DOMAINE_SITE
CHEMIN_SITE_DISTANT = 'sites/' + domainSource

# EXTENSIONS DE FICHIERS CONSIDÉRÉES COMME DU CODE (TOUJOURS INSPECTÉES QUELLE QUE SOIT LEUR TAILLE)
extensionsAInspecter = {'.php', '.phtml', '.phar', '.js', '.html', '.htm'}

# EXTENSIONS DE FEUILLES DE STYLE : LA CATÉGORIE chainesSuspects (HEURISTIQUES SOUVENT COURTES, EX. FRAGMENTS DE NOM DE
# DOMAINE) Y GÉNÈRE BEAUCOUP DE FAUX POSITIFS SUR DE SIMPLES SÉLECTEURS CSS (EX. ".top-part") ; backdoorsSuspects (CONSTRUITS
# SUR DES APPELS DE FONCTION D'EXÉCUTION) RESTE APPLIQUÉ PARTOUT, UN WEBSHELL DÉGUISÉ EN .css N'ÉTANT PAS À EXCLURE
EXTENSIONS_FEUILLES_DE_STYLE = {'.css', '.scss', '.sass', '.less'}

# RÉPERTOIRES DE CONTENU DYNAMIQUE EXCLUS DE LA COMPARAISON
# (RUNTIME OU CONTENU UTILISATEUR : VIDES DANS LE ZIP NEUF MAIS REMPLIS SUR UN SITE VIVANT)
# APPLIQUÉ À LA RACINE DU SITE ET À LA RACINE DU DOSSIER administrator (PAS AU-DELÀ, POUR NE PAS EXCLURE
# PAR MÉGARDE UN DOSSIER D'EXTENSION QUI PORTERAIT UN NOM IDENTIQUE AILLEURS DANS L'ARBORESCENCE)
REPERTOIRES_EXCLUS_RACINE = {'images', 'cache', 'logs', 'tmp'}
REPERTOIRES_EXCLUS_ADMINISTRATOR = {'cache', 'logs', 'tmp'}

# PARMI CES RÉPERTOIRES EXCLUS, SEUL 'tmp' EST INTÉGRALEMENT VIDÉ (SUPPRESSION RÉELLE DE TOUT SON CONTENU) SANS SCAN
# INDIVIDUEL : CONTENU TEMPORAIRE SANS AUCUNE VALEUR. 'cache' ET 'logs' N'EN FONT PLUS PARTIE SUR DEMANDE : NI L'UN NI
# L'AUTRE N'EST JAMAIS SUPPRIMÉ/DÉPLACÉ EN BLOC EN TANT QUE RÉPERTOIRE (LOGS PEUT AVOIR UNE VALEUR D'ENQUÊTE, CACHE
# N'A PAS BESOIN D'UN VIDAGE AVEUGLE) : ILS SUIVENT LE MÊME CHEMIN QUE 'images' - SCAN DE CONTENU CLASSIQUE VIA
# scannerRepertoireExclu, SEULS LES FICHIERS INDIVIDUELS SUSPECTS SONT PROPOSÉS AU NETTOYAGE, UN PAR UN. CETTE RÈGLE
# S'APPLIQUE AUSSI À TOUT DOSSIER 'cache'/'logs' IMBRIQUÉ AILLEURS DANS L'ARBORESCENCE (PAS SEULEMENT À LA RACINE) -
# VOIR contientSegmentProtege()
REPERTOIRES_A_VIDER = {'tmp'}

# NOMS DE SEGMENT DE CHEMIN NE DEVANT JAMAIS FAIRE L'OBJET D'UNE SUPPRESSION/DÉPLACEMENT DE RÉPERTOIRE EN BLOC, À
# QUELQUE PROFONDEUR QUE CE SOIT - VOIR contientSegmentProtege()
SEGMENTS_REPERTOIRE_PROTEGES = {'cache', 'logs'}

# FICHIERS RACINE ATTENDUS UNIQUEMENT SUR LE SITE INSTALLÉ (ABSENTS DU ZIP NEUF, JAMAIS INSTALLÉ)
# NON SIGNALÉS COMME "AJOUTÉ" MAIS TOUJOURS SCANNÉS POUR DU CODE SUSPECT
FICHIERS_EXCLUS_RACINE = {'configuration.php'}


# TAILLE MAXIMALE (EN OCTETS) AU-DELÀ DE LAQUELLE UN FICHIER SANS EXTENSION DE CODE N'EST PAS LU EN TEXTE (PERFORMANCE)
TAILLE_MAX_SCAN_OCTETS = 5000000

# LONGUEUR DE LIGNE AU-DELÀ DE LAQUELLE UNE LIGNE EST SIGNALÉE COMME POSSIBLEMENT OBFUSQUÉE
SEUIL_LONGUEUR_LIGNE_SUSPECTE = 800

# LONGUEUR DE LIGNE AU-DELÀ DE LAQUELLE ON N'EXÉCUTE PLUS LA RECHERCHE DES MOTIFS DE FONCTIONS (eval, system, etc.)
# UN VRAI CODE MALVEILLANT N'A PAS BESOIN D'ÊTRE NOYÉ DANS UN BLOB DE PLUSIEURS DIZAINES DE MILLIERS DE CARACTÈRES
# POUR FONCTIONNER : AU-DELÀ DE CE SEUIL, C'EST QUASI TOUJOURS UN FAUX POSITIF SUR UNE DONNÉE LÉGITIME (JSON, JS MINIFIÉ...)
LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS = 5000

# NOMBRE MAXIMUM D'ÉLÉMENTS AFFICHÉS DANS LA SECTION "SUSPECTS PRIORITAIRES" EN TÊTE DU RAPPORT
LIMITE_SUSPECTS_PRIORITAIRES = 40
FREQUENCE_COPIE_SUSPECTS = 500
FREQUENCE_SAUVEGARDE_CACHE_PIRATE = 5000
TAILLE_BLOC_EMPREINTE_RAPIDE = 4096

# SEUIL DE FICHIERS MANQUANTS (EN PROPORTION DE LA RÉFÉRENCE) DÉCLENCHANT UN AVERTISSEMENT DE VERSION INCOMPATIBLE
SEUIL_RATIO_FICHIERS_MANQUANTS = 0.05

# VERSION PHP MAXIMALE RECOMMANDÉE PAR BRANCHE JOOMLA (MAJEUR.MINEUR), UTILISÉE UNIQUEMENT SI LA VERSION EXACTE DE LA
# RÉFÉRENCE SAINE EST DÉTECTÉE AUTOMATIQUEMENT (VOIR detecterVersionJoomla). CETTE INFORMATION N'EST PAS DÉDUCTIBLE DES
# FICHIERS DU SITE : C'EST UN FAIT EXTERNE PUBLIÉ PAR LE PROJET JOOMLA, À VÉRIFIER PÉRIODIQUEMENT SUR
# https://manual.joomla.org/docs/get-started/technical-requirements/ (DERNIÈRE VÉRIFICATION : AOÛT 2026)
TABLE_PHP_MAX_RECOMMANDE_PAR_BRANCHE = {'3.9': '7.4', '3.10': '8.0', '4.0': '8.1', '4.1': '8.1', '4.2': '8.1', '4.3': '8.2', '4.4': '8.2', '5.0': '8.1', '5.1': '8.3', '5.2': '8.3'}

# BALISES D'OUVERTURE PHP RECHERCHÉES DANS LES FICHIERS SANS EXTENSION DE CODE (WEBSHELL CAMOUFLÉ EN IMAGE, ETC.)
BALISES_PHP = [r'<\?php', r'<\?=']
# ÉTIQUETTES DE CATÉGORIE ATTRIBUÉES À CHAQUE MOTIF DÉTECTÉ (backdoorsSuspects, LIGNE OBFUSQUÉE, BALISE PHP CACHÉE : 'BACKDOOR' ;
# chainesSuspects : 'CHAINE SUSPECTE'), UTILISÉES POUR FAIRE REMONTER LES SIGNAUX FORTS EN TÊTE DU RAPPORT ET DU CLASSEUR EXCEL
CATEGORIE_BACKDOOR = 'BACKDOOR'
CATEGORIE_CHAINE_SUSPECTE = 'CHAINE SUSPECTE'

# GABARIT DU SCRIPT BASH GÉNÉRÉ POUR LE NETTOYAGE VIA SSH SUR INFOMANIAK
GABARIT_SCRIPT_SSH = '''#!/bin/bash
# SCRIPT GÉNÉRÉ AUTOMATIQUEMENT LE __DATE_GENERATION__ PAR AnalyserPiratageJoomla.py
# __TITRE_LOT__
# MISE EN QUARANTAINE DES ÉLÉMENTS NON-SOUHAITABLES DÉTECTÉS SUR LE SITE JOOMLA PIRATE
# USAGE (SIMULATION, SANS RISQUE) : ./__NOM_SCRIPT__
# USAGE (APPLICATION RÉELLE)      : ./__NOM_SCRIPT__ --executer
set -uo pipefail
# CHEMIN DU SITE, RELATIF AU HOME SSH
CHEMIN_SITE="__CHEMIN_SITE__"
# DOSSIER DE QUARANTAINE HORODATÉ, CRÉÉ DANS LE HOME (HORS DU SITE SERVI)
DOSSIER_QUARANTAINE="$HOME/Quarantaine Piratage Joomla $(date +%Y%m%d_%H%M%S)"
# FICHIER JOURNAL DE CE LOT (CRÉÉ UNIQUEMENT EN MODE EXÉCUTION RÉELLE), NOTE AUSSI LES ÉCHECS
JOURNAL="$DOSSIER_QUARANTAINE/__NOM_JOURNAL__"
# LISTE DES ÉLÉMENTS DE CE LOT, RELATIFS À LA RACINE DU SITE (GÉNÉRÉE AUTOMATIQUEMENT)
ELEMENTS=(
__ELEMENTS__
)
# RÉPERTOIRES CACHE/LOGS/TMP DÉTECTÉS SUR LE SITE : LEUR CONTENU EST VIDÉ (SUPPRESSION RÉELLE, PAS DE QUARANTAINE),
# LE DOSSIER LUI-MÊME EST CONSERVÉ. JAMAIS 'images' (CONTENU UTILISATEUR RÉEL, NON CONCERNÉ)
REPERTOIRES_A_VIDER=(
__REPERTOIRES_A_VIDER__
)
MODE_EXECUTION="non"
if [[ "${1:-}" == "--executer" ]]; then
    MODE_EXECUTION="oui"
fi
journaliser() {
    echo "$1"
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        echo "$1" >> "$JOURNAL"
    fi
}
cd "$CHEMIN_SITE" || { echo "ERREUR : impossible d'accéder à $CHEMIN_SITE"; exit 1; }
echo "=== __TITRE_LOT__ ==="
echo "=== MODE : $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'SUPPRESSION RÉELLE' || echo 'SIMULATION (aucune modification)') ==="
echo "Site : $(pwd)"
echo "${#ELEMENTS[@]} élément(s) à traiter :"
for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do
    echo "  - $CHEMIN_RELATIF"
done
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Tapez CONFIRMER pour déplacer ces éléments en quarantaine : " REPONSE
    if [[ "$REPONSE" != "CONFIRMER" ]]; then
        echo "Annulé."
        exit 0
    fi
    mkdir -p "$DOSSIER_QUARANTAINE"
    { echo "QUARANTAINE - $(date '+%Y-%m-%d %H:%M:%S')"; echo "Site : $(pwd)"; echo ""; } > "$JOURNAL"
fi
COMPTEUR_TRAITES=0
COMPTEUR_IGNORES=0
COMPTEUR_ERREURS=0
COMPTEUR_VIDES=0
ELEMENTS_BLOQUES=()
for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do
    # PROTECTION CONTRE LES CHEMINS ABSOLUS OU SORTANT DU SITE
    if [[ "$CHEMIN_RELATIF" == /* || "$CHEMIN_RELATIF" == *".."* ]]; then
        journaliser "[IGNORÉ - CHEMIN NON AUTORISÉ] $CHEMIN_RELATIF"
        COMPTEUR_IGNORES=$((COMPTEUR_IGNORES + 1))
        continue
    fi
    # -e SEUL NE DETECTE PAS UN LIEN SYMBOLIQUE CASSE, D'OU LE -L EN COMPLEMENT
    if [[ ! -e "$CHEMIN_RELATIF" && ! -L "$CHEMIN_RELATIF" ]]; then
        journaliser "[IGNORÉ - INTROUVABLE] $CHEMIN_RELATIF"
        COMPTEUR_IGNORES=$((COMPTEUR_IGNORES + 1))
        continue
    fi
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        mkdir -p "$DOSSIER_QUARANTAINE/$(dirname "$CHEMIN_RELATIF")"
        # OUVRE SYSTÉMATIQUEMENT LES DROITS DU RÉPERTOIRE PARENT ET DE LA CIBLE ELLE-MÊME AVANT TOUTE TENTATIVE (PAS
        # SEULEMENT APRÈS UN PREMIER ÉCHEC) : ÉVITE TOUT BLOCAGE SI UN RÉPERTOIRE A ÉTÉ VERROUILLÉ EN 555 PAR
        # _3_StandardiserChmod (mv ÉCHOUE FAUTE D'ÉCRITURE SUR LE PARENT, PAS SUR LA CIBLE ELLE-MÊME). LES DROITS
        # SERONT DE TOUTE FAÇON REVERROUILLÉS EN RELANÇANT _3_StandardiserChmod APRÈS CE NETTOYAGE, PAS BESOIN DE LES
        # RESTAURER ICI - CE QUI PERMET AUX SCRIPTS DE S'ENCHAÎNER OU DE SE RELANCER SANS JAMAIS SE BLOQUER MUTUELLEMENT
        chmod 755 -- "$(dirname "$CHEMIN_RELATIF")" 2>/dev/null
        chmod -R u+rwX -- "$CHEMIN_RELATIF" 2>/dev/null
        if mv -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF" 2>/dev/null; then
            journaliser "[DÉPLACÉ EN QUARANTAINE] $CHEMIN_RELATIF"
            COMPTEUR_TRAITES=$((COMPTEUR_TRAITES + 1))
        else
            journaliser "[ÉCHEC - DÉPLACEMENT IMPOSSIBLE MÊME APRÈS OUVERTURE DES DROITS] $CHEMIN_RELATIF"
            COMPTEUR_ERREURS=$((COMPTEUR_ERREURS + 1))
            ELEMENTS_BLOQUES+=("$CHEMIN_RELATIF")
        fi
    else
        echo "[SERA DÉPLACÉ EN QUARANTAINE] $CHEMIN_RELATIF"
        COMPTEUR_TRAITES=$((COMPTEUR_TRAITES + 1))
    fi
done
for REP_A_VIDER in "${REPERTOIRES_A_VIDER[@]}"; do
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        if [[ -d "$REP_A_VIDER" ]]; then
            NB_AVANT=$(find "$REP_A_VIDER" -mindepth 1 2>/dev/null | wc -l)
            chmod -R u+rwX -- "$REP_A_VIDER" 2>/dev/null
            find "$REP_A_VIDER" -mindepth 1 -delete 2>/dev/null
            journaliser "[VIDÉ] $REP_A_VIDER ($NB_AVANT élément(s) supprimé(s) définitivement, dossier conservé)"
            COMPTEUR_VIDES=$((COMPTEUR_VIDES + 1))
        else
            journaliser "[IGNORÉ - INTROUVABLE POUR VIDAGE] $REP_A_VIDER"
        fi
    else
        echo "[SERA VIDÉ (contenu supprimé définitivement, dossier conservé)] $REP_A_VIDER"
    fi
done
echo "=== RÉSUMÉ ==="
echo "Éléments déplacés en quarantaine : $COMPTEUR_TRAITES"
echo "Répertoires cache/logs/tmp vidés : $COMPTEUR_VIDES"
echo "Éléments ignorés : $COMPTEUR_IGNORES"
echo "Erreurs : $COMPTEUR_ERREURS"
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    echo "Quarantaine : $DOSSIER_QUARANTAINE"
    echo "Journal : $JOURNAL"
else
    echo "Aucune modification effectuée. Relancez avec --executer pour appliquer."
fi
if [[ ${#ELEMENTS_BLOQUES[@]} -gt 0 ]]; then
    echo ""
    echo "=== ALERTE : ${#ELEMENTS_BLOQUES[@]} ÉLÉMENT(S) TOUJOURS BLOQUÉ(S) MALGRÉ L'OUVERTURE AUTOMATIQUE DES DROITS ==="
    echo "La mise en quarantaine a échoué même après ouverture des droits du parent et de la cible. Si vous êtes certain(e) qu'il s'agit bien d'éléments malveillants, vous pouvez forcer leur suppression manuellement en SSH, un par un, avec :"
    for CHEMIN_RELATIF in "${ELEMENTS_BLOQUES[@]}"; do
        printf '  chmod 755 -- %q\n' "$(dirname "$CHEMIN_RELATIF")"
        printf '  chmod -R u+rwX -- %q\n' "$CHEMIN_RELATIF"
        printf '  rm -rf -- %q\n' "$CHEMIN_RELATIF"
    done
fi
'''

# RÉPERTOIRES CONSIDÉRÉS COMME LA STRUCTURE OFFICIELLE JOOMLA AU 1ER NIVEAU DE LA RACINE : UN RÉPERTOIRE RACINE HORS DE
# CETTE LISTE (EX. UN DOSSIER PLANQUÉ PAR L'ATTAQUANT) REÇOIT LE VERROUILLAGE TOTAL, MÊME SANS MOTIF DE NOM PARTICULIER
REPERTOIRES_OFFICIELS_JOOMLA = ['administrator', 'api', 'cache', 'cli', 'components', 'images', 'includes', 'language', 'layouts', 'libraries', 'log', 'media', 'modules', 'plugins', 'templates', 'tmp', 'vendor']

# NOMS DE SEGMENT DE CHEMIN (À TOUTE PROFONDEUR) DÉCLENCHANT LE VERROUILLAGE TOTAL, MÊME SOUS UN RÉPERTOIRE OFFICIEL
# (EX. UN CACHE/UPLOAD PROPRE À UNE EXTENSION TIERCE DANS components/com_xxx/cache)
MOTIFS_VERROUILLAGE_JOOMLA = ['images', 'media', 'cache', 'tmp', 'log', 'logs', 'uploads', 'upload', 'attachments', 'backup', 'backups']

# FICHIERS DE PREMIER NIVEAU À LA RACINE CONSIDÉRÉS COMME OFFICIELS JOOMLA : UN FICHIER RACINE HORS DE CETTE LISTE EST
# QUAND MÊME PROTÉGÉ (444) PAR PRUDENCE, MAIS SIGNALÉ COMME ATTENTION DANS LE JOURNAL DE genererScriptSSHChmod()
FICHIERS_OFFICIELS_RACINE_JOOMLA = ['index.php', 'htaccess.txt', 'robots.txt.dist', 'web.config.txt', 'configuration.php-dist', 'LICENSE.txt', 'README.txt']

# GABARIT "VERROUILLAGE TOTAL" : DÉSACTIVE LE MOTEUR PHP, BLOQUE L'EXÉCUTION DE TOUTE EXTENSION DE SCRIPT ET LE LISTING/
# LES SYMLINKS - POUR LES RÉPERTOIRES DE CACHE/UPLOAD/RUNTIME ET TOUT RÉPERTOIRE RACINE HORS STRUCTURE JOOMLA CONNUE
GABARIT_HTACCESS_VERROUILLAGE = '''# INTERDIRE L'EXECUTION DE SCRIPTS DANS CE REPERTOIRE
# PROTECTION CONTRE LES WEBSHELLS DEPOSES VIA UNE FAILLE D'UPLOAD

<IfModule mod_php7.c>
php_flag engine off
</IfModule>

<IfModule mod_php8.c>
php_flag engine off
</IfModule>

<FilesMatch "\\.(php|php3|php4|php5|php7|php8|phtml|pl|py|jsp|asp|aspx|sh|cgi|exe)$">
<IfModule mod_authz_core.c>
Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
</IfModule>
</FilesMatch>

# DESACTIVER LE LISTING DE REPERTOIRE ET LES SYMLINKS

Options -Indexes -ExecCGI -FollowSymLinks
'''

# GABARIT "ANTI-FINGERPRINTING" : BLOQUE L'ACCÈS AUX FICHIERS DE CONFIGURATION/MÉTADONNÉES ET LE LISTING - POUR TOUT
# AUTRE RÉPERTOIRE DE LA STRUCTURE JOOMLA OFFICIELLE (PAS DE MOTIF DE VERROUILLAGE, DOSSIER RACINE CONNU)
GABARIT_HTACCESS_ANTIFINGERPRINTING = '''# BLOCAGE DU FINGERPRINTING SUR LES FICHIERS DE CONFIGURATION ET METADONNEES

<FilesMatch "\\.(xml|ini)$">
<IfModule mod_authz_core.c>
Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
</IfModule>
</FilesMatch>

# DESACTIVER LE LISTING DE REPERTOIRE

Options -Indexes
'''

GABARIT_SCRIPT_HTACCESS = '''#!/bin/bash
# SCRIPT GÉNÉRÉ AUTOMATIQUEMENT LE __DATE_GENERATION__ PAR AnalyserFichiersJoomla.py
# STANDARDISATION COMPLÈTE DE TOUS LES .htaccess DU SITE, SAUF CELUI DE LA RACINE (JAMAIS TOUCHÉ, VOIR ALERTE .HTACCESS
# RACINE DÉDIÉE - IL PORTE LES RÈGLES DE RÉÉCRITURE JOOMLA, LE REMPLACER RENDRAIT LE SITE INACCESSIBLE)
# TOUS LES AUTRES .htaccess EXISTANTS SONT SAUVEGARDÉS PUIS SUPPRIMÉS, ET UN NOUVEAU EST RECRÉÉ DANS CHAQUE RÉPERTOIRE :
# - VERROUILLAGE TOTAL (DÉSACTIVE PHP + BLOQUE L'EXÉCUTION DE SCRIPT + LISTING/SYMLINKS) POUR LES RÉPERTOIRES DE CACHE/
#   UPLOAD/RUNTIME (À TOUTE PROFONDEUR) ET POUR TOUT RÉPERTOIRE RACINE HORS STRUCTURE JOOMLA CONNUE
# - ANTI-FINGERPRINTING (BLOQUE .xml/.ini + DÉSACTIVE LE LISTING) PARTOUT AILLEURS DANS LA STRUCTURE OFFICIELLE
# REMPLACE LA CORRECTION AU CAS PAR CAS DES SEULS .htaccess DÉTECTÉS SUSPECTS PAR UNE STANDARDISATION SYSTÉMATIQUE
# USAGE (SIMULATION, SANS RISQUE) : ./__NOM_SCRIPT__
# USAGE (APPLICATION RÉELLE)      : ./__NOM_SCRIPT__ --executer
set -uo pipefail
# CHEMIN DU SITE, RELATIF AU HOME SSH
CHEMIN_SITE="__CHEMIN_SITE__"
# DOSSIER DE SAUVEGARDE DES .htaccess EXISTANTS AVANT SUPPRESSION, HORODATÉ, CRÉÉ DANS LE HOME (HORS DU SITE SERVI)
DOSSIER_SAUVEGARDE="$HOME/Sauvegarde Htaccess Standard Joo $(date +%Y%m%d_%H%M%S)"
# FICHIER JOURNAL (CRÉÉ UNIQUEMENT EN MODE EXÉCUTION RÉELLE)
JOURNAL="$DOSSIER_SAUVEGARDE/__NOM_JOURNAL__"
# CONTENU BASE64 DU .htaccess A ECRIRE, PAR CHEMIN RELATIF. LA DECISION EST PRISE COTE PYTHON, QUI DISPOSE DES DEUX
# ARBORESCENCES (SAINE ET PIRATEE) : VOIR genererScriptSSHHtaccessStandard() ET LES 5 ORIGINES POSSIBLES
declare -A CONTENU=(__CONTENUS__)
declare -A ORIGINE=(__ORIGINES__)
# TOUS LES REPERTOIRES VUS LORS DE L'ANALYSE : CE QUI N'EST PAS DEDANS EST APPARU DEPUIS LE TELECHARGEMENT DU SITE
declare -A CONNU=(__CONNUS__)
ORDRE=(__ORDRE__)
VERROU_B64="__VERROU_B64__"
MODE_EXECUTION="non"
if [[ "${1:-}" == "--executer" ]]; then
    MODE_EXECUTION="oui"
fi
journaliser() {
    echo "$1"
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        echo "$1" >> "$JOURNAL"
    fi
}
cd "$CHEMIN_SITE" || { echo "ERREUR : impossible d'accéder à $CHEMIN_SITE"; exit 1; }
RACINE="$(pwd)"
echo "=== STANDARDISATION DES .htaccess (__TITRE_LOT__) ==="
echo "=== MODE : $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'APPLICATION RÉELLE' || echo 'SIMULATION (aucune modification)') ==="
echo "Site : $RACINE"
mapfile -t HTACCESS_EXISTANTS < <(find "$RACINE" -mindepth 2 -type f -name ".htaccess")
mapfile -t TOUS_REPERTOIRES < <(find "$RACINE" -mindepth 1 -type d)
echo "${#HTACCESS_EXISTANTS[@]} .htaccess existant(s) hors racine seront sauvegardés puis supprimés"
echo "${#TOUS_REPERTOIRES[@]} répertoire(s) recevront un nouveau .htaccess standard"
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Tapez CONFIRMER pour sauvegarder puis supprimer tous les .htaccess existants (hors racine) et les recréer selon le gabarit standard : " REPONSE
    if [[ "$REPONSE" != "CONFIRMER" ]]; then
        echo "Annulé."
        exit 0
    fi
    mkdir -p "$DOSSIER_SAUVEGARDE"
    { echo "STANDARDISATION .htaccess - $(date '+%Y-%m-%d %H:%M:%S')"; echo "Site : $RACINE"; echo ""; } > "$JOURNAL"
fi
COMPTEUR_SUPPRIMES=0
COMPTEUR_ECHECS_SAUVEGARDE=0
for FICHIER in "${HTACCESS_EXISTANTS[@]}"; do
    CHEMIN_RELATIF="${FICHIER#$RACINE/}"
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        mkdir -p "$DOSSIER_SAUVEGARDE/$(dirname "$CHEMIN_RELATIF")"
        if cp -- "$FICHIER" "$DOSSIER_SAUVEGARDE/$CHEMIN_RELATIF" 2>/dev/null; then
            rm -f -- "$FICHIER"
            journaliser "[SUPPRIMÉ - ORIGINAL SAUVEGARDÉ] $CHEMIN_RELATIF"
            COMPTEUR_SUPPRIMES=$((COMPTEUR_SUPPRIMES + 1))
        else
            journaliser "[ÉCHEC SAUVEGARDE - FICHIER NON SUPPRIMÉ PAR PRÉCAUTION] $CHEMIN_RELATIF"
            COMPTEUR_ECHECS_SAUVEGARDE=$((COMPTEUR_ECHECS_SAUVEGARDE + 1))
        fi
    else
        echo "[SERA SUPPRIMÉ - ORIGINAL SERA SAUVEGARDÉ] $CHEMIN_RELATIF"
        COMPTEUR_SUPPRIMES=$((COMPTEUR_SUPPRIMES + 1))
    fi
done
COMPTEUR_CREES=0
COMPTEUR_INCONNUS=0
EXEMPLE_CREE=""
for CHEMIN_RELATIF in "${ORDRE[@]}"; do
    DOSSIER="$RACINE/$CHEMIN_RELATIF"
    [[ -d "$DOSSIER" ]] || continue
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        printf '%s' "${CONTENU[$CHEMIN_RELATIF]}" | base64 -d > "$DOSSIER/.htaccess"
        journaliser "[CRÉÉ - ${ORIGINE[$CHEMIN_RELATIF]}] $CHEMIN_RELATIF/.htaccess"
    else
        echo "[${ORIGINE[$CHEMIN_RELATIF]}] $CHEMIN_RELATIF"
    fi
    COMPTEUR_CREES=$((COMPTEUR_CREES + 1))
    EXEMPLE_CREE="$CHEMIN_RELATIF"
done
# FILET DE SECURITE : TOUT REPERTOIRE APPARU DEPUIS L'ANALYSE EST VERROUILLE, SAUF S'IL HERITE DEJA D'UN ANCETRE TRAITE
while read -r DOSSIER; do
    CHEMIN_RELATIF="${DOSSIER#$RACINE/}"
    [[ -n "${CONNU[$CHEMIN_RELATIF]:-}" ]] && continue
    [[ -n "${CONTENU[$CHEMIN_RELATIF]:-}" ]] && continue
    PARENT="$CHEMIN_RELATIF"; COUVERT=0
    while [[ "$PARENT" == */* ]]; do
        PARENT="${PARENT%/*}"
        if [[ -n "${CONTENU[$PARENT]:-}" ]]; then COUVERT=1; break; fi
    done
    [[ "$COUVERT" -eq 1 ]] && continue
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        printf '%s' "$VERROU_B64" | base64 -d > "$DOSSIER/.htaccess"
        journaliser "[CRÉÉ - APPARU DEPUIS L'ANALYSE, VERROUILLAGE TOTAL] $CHEMIN_RELATIF/.htaccess"
    else
        echo "[APPARU DEPUIS L ANALYSE -> VERROU] $CHEMIN_RELATIF"
    fi
    COMPTEUR_INCONNUS=$((COMPTEUR_INCONNUS + 1))
done < <(find "$RACINE" -mindepth 1 -type d)
echo "=== RÉSUMÉ ==="
echo "Htaccess existants supprimés (hors racine) : $COMPTEUR_SUPPRIMES"
if [[ $COMPTEUR_ECHECS_SAUVEGARDE -gt 0 ]]; then
    echo "Échecs de sauvegarde (fichiers non supprimés par précaution) : $COMPTEUR_ECHECS_SAUVEGARDE"
fi
echo "Htaccess $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'créés' || echo 'qui seraient créés') selon la décision de l'analyse : $COMPTEUR_CREES"
echo "Exemple : $EXEMPLE_CREE"
echo "Htaccess de verrouillage posés sur des répertoires apparus depuis l'analyse : $COMPTEUR_INCONNUS"
echo "Un .htaccess étant hérité par les sous-répertoires, il n'en est écrit un que là où la règle diffère du parent"
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    echo "Sauvegarde des originaux : $DOSSIER_SAUVEGARDE"
    echo "Journal : $JOURNAL"
else
    echo "Aucune modification effectuée. Relancez avec --executer pour appliquer."
fi
'''

def detecterVersionJoomla(racineSaine):
    # DÉTECTE LA VERSION EXACTE (MAJEUR, MINEUR, CORRECTIF) DE LA RÉFÉRENCE SAINE DEPUIS libraries/src/Version.php
    # RENVOIE None SI LE FICHIER EST ABSENT OU SI LE FORMAT N'EST PAS RECONNU (STRUCTURE JOOMLA 3.X OU EXOTIQUE)
    cheminVersion = racineSaine / 'libraries' / 'src' / 'Version.php'
    if not cheminVersion.exists():
        return None
    try:
        contenu = cheminVersion.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return None
    majeur = re.search(r'MAJOR_VERSION\s*=\s*(\d+)', contenu)
    mineur = re.search(r'MINOR_VERSION\s*=\s*(\d+)', contenu)
    correctif = re.search(r'PATCH_VERSION\s*=\s*(\d+)', contenu)
    if not (majeur and mineur and correctif):
        return None
    return majeur.group(1) + '.' + mineur.group(1) + '.' + correctif.group(1)

def detecterPhpMinimumRequis(racineSaine):
    # LIT LA CONTRAINTE PHP MINIMALE DÉCLARÉE DANS composer.json DE LA RÉFÉRENCE SAINE
    # CONTRAIREMENT À LA VERSION MAXIMALE RECOMMANDÉE, C'EST UN FAIT OBJECTIF PRÉSENT DANS LE CODE SOURCE, PAS UNE ESTIMATION
    cheminComposer = racineSaine / 'composer.json'
    if not cheminComposer.exists():
        return None
    try:
        donnees = json.loads(cheminComposer.read_text(encoding='utf-8'))
    except Exception:
        return None
    contrainte = donnees.get('require', {}).get('php')
    if not contrainte:
        return None
    versions = re.findall(r'\d+\.\d+(?:\.\d+)?', contrainte)
    return versions[0] if versions else None

def empreinteFichier(chemin):
    return HachageFichier(chemin)


def chargerEmpreintesBlanchies(cheminDossierBlanchis):
    # PARCOURT RÉCURSIVEMENT cheminDossierBlanchis ET RENVOIE L'ENSEMBLE DES EMPREINTES SHA256 DE TOUS LES FICHIERS QUI S'Y
    # TROUVENT, QUEL QUE SOIT LEUR EMPLACEMENT DANS CE DOSSIER (BLANCHIMENT PAR CONTENU, PAS PAR CHEMIN : ROBUSTE À UN
    # DÉPLACEMENT/RENOMMAGE PAR L'UTILISATEUR ENTRE CES DOSSIERS ET cheminDossierBlanchis)
    cheminDossierBlanchis.mkdir(parents=True, exist_ok=True)
    empreintes = set()
    for chemin in cheminDossierBlanchis.rglob('*'):
        if chemin.is_file():
            try:
                empreintes.add(empreinteFichier(chemin))
            except Exception:
                pass
    return empreintes

# REFUS TOTAL D'ACCÈS HTTP, TOUS FICHIERS CONFONDUS. LE GABARIT DE VERROUILLAGE NE SUFFIT PAS POUR LES JOURNAUX : IL
# N'INTERDIT QUE LES EXTENSIONS EXÉCUTABLES, DONC UN .log RESTERAIT TÉLÉCHARGEABLE PAR QUICONQUE DEVINE SON CHEMIN -
# OR UN JOURNAL JOOMLA EXPOSE DES CHEMINS ABSOLUS, DES REQUÊTES ET PARFOIS DES IDENTIFIANTS
GABARIT_HTACCESS_REFUS_TOTAL = '''# REFUSER TOUT ACCES HTTP DIRECT A CE REPERTOIRE
<IfModule mod_authz_core.c>
Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
Satisfy All
</IfModule>
<IfModule mod_autoindex.c>
IndexIgnore *
</IfModule>
Options -Indexes -ExecCGI -FollowSymLinks
'''

# SEULS RÉPERTOIRES RACINE RECEVANT LE GABARIT ANTI-FINGERPRINTING (QUI LAISSE PHP S'EXÉCUTER) : CE SONT LES DEUX SEULS
# POINTS D'ENTRÉE PHP APPELÉS DIRECTEMENT PAR URL SOUS JOOMLA 4 (/administrator/index.php ET /api/index.php). TOUT LE
# RESTE DE LA STRUCTURE EST DU CODE CHARGÉ EN INTERNE PAR require/include ET REÇOIT LE VERROUILLAGE TOTAL : media/,
# templates/ ET images/ CONTINUENT DE SERVIR LEURS CSS/JS/IMAGES, LE VERROU NE BLOQUANT QUE LES EXTENSIONS EXÉCUTABLES
REPERTOIRES_SANS_VERROU_HTACCESS = ['administrator', 'api']

# RÉPERTOIRES NE DEVANT JAMAIS ÊTRE SERVIS EN HTTP, QUEL QUE SOIT LE TYPE DE FICHIER. VOLONTAIREMENT LIMITÉ AUX JOURNAUX :
# cache/ ET tmp/ NE SONT PAS INCLUS CAR CERTAINES EXTENSIONS Y GÉNÈRENT DES VIGNETTES OU DES RESSOURCES RÉELLEMENT
# SERVIES - UN REFUS TOTAL Y CASSERAIT L'AFFICHAGE
REPERTOIRES_REFUS_TOTAL_HTACCESS = {'logs', 'administrator/logs'}


def copierFichiersSuspects(cheminPirate, cheminDossierArborescence, cheminDossierCumul, fichiersSuspects, repertoiresSuspects, etatCopie):
    # COPIE (PAS DE DÉPLACEMENT : L'ORIGINAL RESTE SUR LE SITE PIRATE) CHAQUE FICHIER/RÉPERTOIRE SUSPECT DANS DEUX
    # DOSSIERS EN PARALLÈLE : cheminDossierArborescence (CHEMIN RELATIF AU SITE CONSERVÉ) ET cheminDossierCumul (À PLAT,
    # SEUL LE NOM DE FICHIER EST CONSERVÉ - UN NOM EN DOUBLE ÉCRASE LE PRÉCÉDENT, SANS CONSÉQUENCE PUISQUE
    # cheminDossierArborescence RESTE LA RÉFÉRENCE COMPLÈTE)
    # APPELABLE PLUSIEURS FOIS DE SUITE (POINTS DE CONTRÔLE EN COURS D'ANALYSE, VOIR pointDeControle()) SANS PERDRE CE
    # QUI A DÉJÀ ÉTÉ COPIÉ LORS D'UN APPEL PRÉCÉDENT : etatCopie (DICT PARTAGÉ, CRÉÉ UNE SEULE FOIS PAR analyser() ET
    # RÉUTILISÉ À CHAQUE APPEL) RETIENT CE QUI A DÉJÀ ÉTÉ TRAITÉ (dejaCopies/dejaCopiesRepertoires) ET L'HISTORIQUE DES
    # NOMS EN DOUBLE (occurrencesParNom, ACCUMULÉ SUR TOUTE LA DURÉE DE L'ANALYSE, PAS RÉINITIALISÉ À CHAQUE APPEL) : LES
    # DEUX DOSSIERS NE SONT DONC PLUS VIDÉS ICI (DÉJÀ FAIT UNE SEULE FOIS EN DÉBUT DE analyser(), VOIR PLUS HAUT)
    # LES ÉCHECS DE COPIE INDIVIDUELS (PERMISSIONS...) SONT IGNORÉS EN SILENCE : CETTE COPIE EST UN CONFORT DE RELECTURE,
    # PAS UNE ÉTAPE CRITIQUE DE L'ANALYSE (L'ORIGINAL SUR LE SITE PIRATE FAIT TOUJOURS FOI)
    # CHAQUE ÉCRASEMENT PAR NOM IDENTIQUE DANS cheminDossierCumul EST TRACÉ (occurrencesParNom) : DEUX FICHIERS DE MÊME
    # NOM MAIS DE CONTENU DIFFÉRENT (EX. autoload_real.php GÉNÉRÉ PAR DEUX INSTALLATIONS COMPOSER DISTINCTES, CHACUNE AVEC
    # SON PROPRE HASH DE CLASSE UNIQUE) PEUVENT SE RETROUVER ÉCRASÉS L'UN PAR L'AUTRE ICI SANS QUE ÇA SE VOIE - UN
    # BLANCHIMENT BASÉ SUR LE SEUL SURVIVANT PASSERAIT ALORS À CÔTÉ DES AUTRES OCCURRENCES, DIFFÉRENTES PAR CONTENU. VOIR
    # _DOUBLONS.txt, RÉÉCRIT (PAS AJOUTÉ) À CHAQUE APPEL POUR TOUJOURS REFLÉTER L'ÉTAT COMPLET, DEPUIS LE DÉBUT DE L'ANALYSE
    dejaCopies = etatCopie.setdefault('dejaCopies', set())
    occurrencesParNom = etatCopie.setdefault('occurrencesParNom', {})
    compteur = 0

    def copierDansCumul(fichierSource, cheminRelatifOrigine):
        cheminDossierCumul.mkdir(parents=True, exist_ok=True)
        occurrencesParNom.setdefault(fichierSource.name, []).append(cheminRelatifOrigine)
        shutil.copy2(fichierSource, cheminDossierCumul / fichierSource.name)

    for relatif in fichiersSuspects:
        if relatif in dejaCopies:
            continue
        source = cheminPirate / relatif
        if not source.is_file():
            continue
        try:
            destinationArbo = cheminDossierArborescence / relatif
            destinationArbo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destinationArbo)
            copierDansCumul(source, relatif)
            dejaCopies.add(relatif)
            compteur += 1
        except Exception:
            pass

    doublons = {nom: chemins for nom, chemins in occurrencesParNom.items() if len(chemins) > 1}
    if doublons:
        lignes = [
            '=== FICHIERS EN DOUBLON DANS CE DOSSIER (même nom de fichier, contenu potentiellement différent) ===',
            "Pour chaque nom ci-dessous, seul le DERNIER chemin listé est réellement présent ici (les précédents ont",
            'été écrasés) : retrouvez chacun individuellement dans ' + cheminDossierArborescence.name + '.',
            '',
        ]
        for nom in sorted(doublons):
            chemins = doublons[nom]
            lignes.append(nom + ' (' + str(len(chemins)) + ' occurrences) :')
            for indice, chemin in enumerate(chemins):
                suffixe = '  <- PRÉSENT ACTUELLEMENT DANS CE DOSSIER' if indice == len(chemins) - 1 else ''
                lignes.append('  - ' + chemin + suffixe)
            lignes.append('')
        (cheminDossierCumul / '_DOUBLONS.txt').write_text('\n'.join(lignes), encoding='utf-8')

    return compteur

def ecrireRapportsPartiels(cheminRapport, cheminRapportComplet, lignesEntete, lignesCorps, indicesModifiesSansAlerte):
    # POINT DE CONTRÔLE : ÉCRIT L'ÉTAT ACTUEL (PARTIEL, L'ANALYSE N'EST PAS FORCÉMENT TERMINÉE) DES DEUX RAPPORTS TEXTE
    # SUR DISQUE, EN ÉCRASANT LEUR CONTENU PRÉCÉDENT (PAS EN AJOUTANT) - TOUJOURS COHÉRENT CAR TOUJOURS UNE RÉÉCRITURE
    # COMPLÈTE DE CE QUI EST CONNU JUSQU'ICI, JAMAIS UN AJOUT PARTIEL RISQUANT DE DÉSYNCHRONISER LES DEUX FICHIERS.
    # PERMET DE LIRE LE RAPPORT PENDANT QUE L'ANALYSE SE POURSUIT (RÉPERTOIRES EXCLUS, SOUVENT LA
    # PHASE LA PLUS LONGUE SUR UN GROS ARBRE VENDOR). LA SECTION FINALE (RÉSUMÉ, RAPPELS...) N'APPARAÎT QU'À L'ÉCRITURE
    # DÉFINITIVE EN FIN DE analyser(), INCHANGÉE PAR AILLEURS - CE POINT DE CONTRÔLE NE LA REMPLACE PAS, IL LA PRÉCÈDE
    lignesCorpsSuspect = [ligne for i, ligne in enumerate(lignesCorps) if i not in indicesModifiesSansAlerte]
    try:
        cheminRapport.write_text('\n'.join(lignesEntete + lignesCorpsSuspect), encoding='utf-8')
    except Exception:
        pass
    try:
        cheminRapportComplet.write_text('\n'.join(lignesEntete + lignesCorps), encoding='utf-8')
    except Exception:
        pass

def pointDeControle(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, etatCopie, cheminRapport, cheminRapportComplet, lignesEntete, lignesCorps, indicesModifiesSansAlerte, fichiersAjoutes, fichiersModifiesSuspects, fichiersSuspectsAQuarantainer, fichiersHtaccessACorriger, fichiersAlertesPourRevue):
    # RASSEMBLE TOUT CE QUI EST CONNU COMME SUSPECT JUSQU'ICI (MÊME SI L'ANALYSE N'EST PAS TERMINÉE) ET MET À JOUR LES
    # DEUX RAPPORTS + LES DEUX DOSSIERS DE FICHIERS SUSPECTS EN CONSÉQUENCE - APPELÉ APRÈS LA BOUCLE PRINCIPALE PUIS APRÈS
    # CHAQUE RÉPERTOIRE EXCLU SCANNÉ (VOIR analyser()). fichiersAjoutes EST UTILISÉ TEL QUEL (PAS LE
    # fichiersRetenus FILTRÉ PAR RÉPERTOIRE CLANDESTIN/PROTECTION cache-logs, CALCULÉ SEULEMENT EN FIN D'ANALYSE) : UN
    # FICHIER DÉJÀ COPIÉ ICI INDIVIDUELLEMENT PUIS FINALEMENT COUVERT PAR UNE QUARANTAINE DE RÉPERTOIRE ENTIER EN FIN
    # D'ANALYSE N'EST PAS UN PROBLÈME, C'EST UNE REDONDANCE SANS CONSÉQUENCE (LE FICHIER MÉRITE D'ÊTRE VU DANS LES DEUX CAS)
    # Les copies intermédiaires et finales restent limitées aux fichiers signalés.
    fichiersACopierSoFar = sorted(set(fichiersAjoutes) | set(fichiersModifiesSuspects) | set(fichiersSuspectsAQuarantainer) | set(fichiersHtaccessACorriger) | set(fichiersAlertesPourRevue))
    copierFichiersSuspects(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, fichiersACopierSoFar, [], etatCopie)
    ecrireRapportsPartiels(cheminRapport, cheminRapportComplet, lignesEntete, lignesCorps, indicesModifiesSansAlerte)

# TAILLE MINIMALE (OCTETS) POUR QU'UN FICHIER PARTICIPE À LA CORRÉLATION PAR EMPREINTE (VOIR detecterFichiersDupliquesSuspects)
# EN-DESSOUS, TROP DE FICHIERS TRIVIAUX LÉGITIMES PARTAGENT LA MÊME EMPREINTE PAR PUR HASARD (EX. index.html VIDE/QUASI
# VIDE, PLACÉ PAR MILLIERS DANS CHAQUE DOSSIER JOOMLA POUR BLOQUER LE LISTING DE RÉPERTOIRE)
TAILLE_MIN_CORRELATION_DUPLICATA = 200

def detecterFichiersDupliquesSuspects(fichiersPirates, fichiersSuspectsConfirmes, racineSite):
    # RECHERCHE DES FICHIERS AU CONTENU STRICTEMENT IDENTIQUE (MÊME EMPREINTE SHA256) À UN FICHIER DÉJÀ CONFIRMÉ SUSPECT
    # AILLEURS SUR LE SITE : UN ATTAQUANT RÉUTILISE SOUVENT LA MÊME CHARGE UTILE SOUS PLUSIEURS NOMS/EMPLACEMENTS (CAS RÉEL
    # CONFIRMÉ : LAhoHaHedE.php ET JlxEfjB.php OCTET POUR OCTET IDENTIQUES ; codemirrrr.php ET admin-fields-modai.min.js,
    # IDEM). CETTE CORRÉLATION PAR EMPREINTE DÉTECTE CES COPIES MÊME SI ELLES SE TROUVENT DANS UN EMPLACEMENT NON COUVERT
    # PAR LA RECHERCHE DE MOTIFS OU SI LEUR CONTENU A ÉCHAPPÉ AUX MOTIFS TEXTUELS
    empreintesSuspectes = set()
    for relatif in fichiersSuspectsConfirmes:
        empreinte = fichiersPirates.get(relatif)
        if not empreinte or empreinte == 'ILLISIBLE':
            continue
        try:
            if (racineSite / relatif).stat().st_size < TAILLE_MIN_CORRELATION_DUPLICATA:
                continue
        except Exception:
            continue
        empreintesSuspectes.add(empreinte)
    if not empreintesSuspectes:
        return []
    return sorted(relatif for relatif, empreinte in fichiersPirates.items() if empreinte in empreintesSuspectes and relatif not in fichiersSuspectsConfirmes)

def formaterDuree(secondes):
    # FORMATE UNE DUREE EN SECONDES DE FAÇON LISIBLE (Xmin Ys OU Xs)
    if secondes < 60:
        return f'{secondes:.1f}s'
    minutes, reste = divmod(int(secondes), 60)
    return str(minutes) + 'min ' + str(reste) + 's'

def chargerCacheEmpreintes(cheminCache):
    # CHARGE LE CACHE D'EMPREINTES DEPUIS LE DISQUE, RENVOIE UN DICTIONNAIRE VIDE SI ABSENT OU ILLISIBLE
    if not cheminCache.exists():
        return {}
    try:
        cache = json.loads(cheminCache.read_text(encoding='utf-8'))
        return cache if isinstance(cache, dict) else {}
    except Exception:
        return {}

def enregistrerCacheEmpreintes(cheminCache, cache):
    EcrireJsonAtomique(cheminCache, cache)


# CALCULE UNE PETITE SIGNATURE DÉBUT/MILIEU/FIN POUR VALIDER QU'UN FICHIER N'A PAS CHANGÉ AVANT DE RÉUTILISER SON SHA256
def empreinteRapideFichier(chemin, taille):
    return SignatureRapide(chemin, taille, TAILLE_BLOC_EMPREINTE_RAPIDE)


# CACHE D'EMPREINTES DU SITE PIRATÉ (IDENTITÉ ET VALIDITÉ REQUISES), ALIMENTÉ PAR LES DEUX PARCOURS DU SITE : LA BOUCLE PRINCIPALE
# DE COMPARAISON ET LE SCAN DES RÉPERTOIRES EXCLUS/RÉPERTOIRES EXCLUS. LES CLÉS ÉTANT DES CHEMINS RELATIFS À LA
# RACINE DU SITE DANS LES DEUX CAS, LES DEUX PARCOURS PARTAGENT SANS CONFLIT LE MÊME ESPACE DE NOMS
cachePirateCharge = {}
cachePirateNouveau = {}
statistiquesCachePirate = {'rencontres': 0, 'reprises': 0, 'recalculees': 0, 'sauvegardes': 0}

# NOMBRE DE TENTATIVES ET PAUSE ENTRE CHACUNE POUR LA LECTURE D'UN FICHIER DU SITE PIRATÉ : UN ÉCHEC PEUT ÊTRE
# TRANSITOIRE PLUTÔT QU'UN VRAI FICHIER ILLISIBLE - CAS RÉEL CONFIRMÉ, [Errno 22] Invalid argument SUR DE NOMBREUX
# FICHIERS D'UN MÊME SOUS-DOSSIER, SYMPTÔME CLASSIQUE D'UN FICHIER "À LA DEMANDE" SOUS OneDrive (Fichiers à la demande)
# PAS ENCORE TÉLÉCHARGÉ LOCALEMENT AU MOMENT DE LA LECTURE - UNE COURTE PAUSE LAISSE SOUVENT LE TEMPS À WINDOWS DE
# FINALISER LE TÉLÉCHARGEMENT AVANT D'ABANDONNER ET DE MARQUER LE FICHIER COMME RÉELLEMENT ILLISIBLE
NB_TENTATIVES_LECTURE_FICHIER = 3
DELAI_ENTRE_TENTATIVES_LECTURE_FICHIER = 0.3

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
# RAPIDE DÉBUT/MILIEU/FIN SONT IDENTIQUES - LE SHA256 COMPLET RESTE LA VALEUR DE RÉFÉRENCE POUR LA COMPARAISON
# APPELÉE UNIQUEMENT VIA empreinteFichierPirateAvecRetentative CI-DESSOUS, JAMAIS DIRECTEMENT
# REPREND LES EMPREINTES SI LA PROVENANCE LOCALE ET LES CONTRÔLES DU FICHIER CORRESPONDENT.
def empreinteFichierPirate(chemin, relatif):
    valeur = EmpreinteEnCache(chemin, relatif, cheminPirate, 'joomla', empreinteFichier, empreinteRapideFichier, cachePirateCharge, cachePirateNouveau, statistiquesCachePirate, 'empreinte')
    if statistiquesCachePirate['rencontres'] % FREQUENCE_SAUVEGARDE_CACHE_PIRATE == 0:
        try:
            cacheProvisoire = dict(cachePirateCharge)
            cacheProvisoire.update(cachePirateNouveau)
            enregistrerCacheEmpreintes(cheminCachePirate, cacheProvisoire)
            statistiquesCachePirate['sauvegardes'] += 1
        except OSError:
            statistiquesCachePirate.setdefault('refus', {})['publication_impossible'] = statistiquesCachePirate.get('refus', {}).get('publication_impossible', 0) + 1
    return valeur

def empreinteFichierPirateAvecRetentative(chemin, relatif):
    for tentative in range(NB_TENTATIVES_LECTURE_FICHIER):
        try:
            return empreinteFichierPirate(chemin, relatif)
        except Exception as erreur:
            derniereErreur = erreur
            if tentative < NB_TENTATIVES_LECTURE_FICHIER - 1:
                time.sleep(DELAI_ENTRE_TENTATIVES_LECTURE_FICHIER)
    raise derniereErreur

def indexerArborescence(racine, libelle, cheminCache=None, forcer=False):
    contratCacheSain = PreparerCacheSain(cheminCache, racine)
    # RENVOIE (FICHIERS {RELATIF: EMPREINTE}, RÉPERTOIRES {RELATIF}, DURÉE)
    # UTILISE UN CACHE D'EMPREINTES OPTIONNEL (TAILLE + DATE DE MODIFICATION) POUR ÉVITER DE RE-HACHER UNE RÉFÉRENCE INCHANGÉE
    fichiers, repertoires = {}, set()
    ancienCache = chargerCacheEmpreintes(cheminCache) if cheminCache and not forcer else {}
    nouveauCache = {}
    compteur = 0
    debut = time.perf_counter()
    for dossierCourant, sousDossiers, nomsFichiers in os.walk(racine):
        cheminDossier = Path(dossierCourant)
        if cheminDossier == racine:
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS_RACINE]
        elif cheminDossier == racine / 'administrator':
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS_ADMINISTRATOR]
        for nom in sousDossiers:
            compteur += 1
            if compteur % 2000 == 0:
                print('... ' + libelle + ' : ' + str(compteur) + ' éléments indexés (' + formaterDuree(time.perf_counter() - debut) + ' écoulées)')
            repertoires.add((cheminDossier / nom).relative_to(racine).as_posix())
        for nom in nomsFichiers:
            compteur += 1
            if compteur % 2000 == 0:
                print('... ' + libelle + ' : ' + str(compteur) + ' éléments indexés (' + formaterDuree(time.perf_counter() - debut) + ' écoulées)')
            chemin = cheminDossier / nom
            relatif = chemin.relative_to(racine).as_posix()
            try:
                stat = chemin.stat()
            except Exception:
                stat = None
            entreeAncienne = ancienCache.get(relatif) if stat else None
            if stat and entreeAncienne and entreeAncienne.get('taille') == stat.st_size and entreeAncienne.get('mtime') == stat.st_mtime:
                empreinte = entreeAncienne['empreinte']
            else:
                try:
                    empreinte = empreinteFichier(chemin)
                except Exception as erreur:
                    empreinte = 'ERREUR_LECTURE : ' + str(erreur)
            fichiers[relatif] = empreinte
            if cheminCache and stat and not str(empreinte).startswith('ERREUR_LECTURE'):
                nouveauCache[relatif] = {'taille': stat.st_size, 'mtime': stat.st_mtime, 'empreinte': empreinte}
    if cheminCache:
        enregistrerCacheEmpreintes(cheminCache, nouveauCache)
    PublierCacheSain(contratCacheSain, racine)
    duree = formaterDuree(time.perf_counter() - debut)
    print(libelle + ' : indexation terminée (' + str(compteur) + ' éléments, ' + str(len(fichiers)) + ' fichiers, ' + str(len(repertoires)) + ' répertoires) en ' + duree + '.')
    return fichiers, repertoires, duree

def lignesModifieesDiff(cheminPirate, cheminSainFichier):
    # RENVOIE L'ENSEMBLE DES NUMÉROS DE LIGNE AJOUTÉS OU REMPLACÉS DANS LE FICHIER PIRATE PAR RAPPORT AU FICHIER SAIN
    # RENVOIE None SI LA COMPARAISON EST IMPOSSIBLE (FICHIER SAIN ABSENT OU ILLISIBLE) : LE FILTRAGE PAR DIFF EST ALORS IGNORÉ
    try:
        lignesPirate = cheminPirate.read_text(encoding='utf-8', errors='ignore').splitlines()
        lignesSaines = cheminSainFichier.read_text(encoding='utf-8', errors='ignore').splitlines()
    except Exception:
        return None
    comparateur = difflib.SequenceMatcher(None, lignesSaines, lignesPirate, autojunk=False)
    numerosLignes = set()
    for balise, _, _, debutPirate, finPirate in comparateur.get_opcodes():
        if balise in ('replace', 'insert'):
            numerosLignes.update(range(debutPirate + 1, finPirate + 1))
    return numerosLignes

def estFichierLangueOuTraduction(relatif):
    # DÉTECTE UN FICHIER DE LANGUE/TRADUCTION JOOMLA (EX. language/fr-FR/xxx.ini, administrator/language/en-GB/xxx.ini,
    # components/com_kunena/language/en-GB/xxx.ini) : .ini SOUS UN DOSSIER language/, QUEL QUE SOIT LE CODE DE LOCALE
    segments = relatif.lower().split('/')
    return relatif.lower().endswith('.ini') and 'language' in segments

def estDossierLanguePotentiellementLegitime(relatif):
    # DÉTECTE UN DOSSIER DE LOCALE JOOMLA (EX. language/fr-FR, administrator/language/es-ES, components/com_kunena/
    # language/pt-BR) : DERNIER SEGMENT AU FORMAT xx-XX (CODE LANGUE-PAYS), SOUS UN DOSSIER language/. ABSENT DE LA
    # RÉFÉRENCE NUE (SOUVENT TÉLÉCHARGÉE EN ANGLAIS SEUL), UN TEL DOSSIER EST TRÈS SOUVENT UN VRAI PACK DE TRADUCTION AVEC
    # DES CENTAINES DE FICHIERS LÉGITIMES - MÊME S'IL CONTIENT UN FICHIER SUSPECT (BACKDOOR CACHÉE DEDANS POUR SE FONDRE
    # DANS LA MASSE), IL NE DOIT JAMAIS ÊTRE MIS EN QUARANTAINE EN BLOC COMME UN VRAI RÉPERTOIRE CLANDESTIN : SEUL(S) LE(S)
    # FICHIER(S) SUSPECT(S) QU'IL CONTIENT DOIVENT ÊTRE PROPOSÉS AU NETTOYAGE, VOIR analyser() PLUS BAS
    segments = relatif.lower().split('/')
    dernierSegment = relatif.rsplit('/', 1)[-1]
    return bool(re.match(r'^[a-z]{2,3}-[a-zA-Z]{2,3}$', dernierSegment)) and 'language' in segments[:-1]

def estCheminVendor(relatif):
    # DÉTECTE UN FICHIER SOUS UN DOSSIER vendor/ (BIBLIOTHÈQUE TIERCE INSTALLÉE PAR COMPOSER, EX. libraries/vendor/...)
    # CE CODE N'EST JAMAIS ÉCRIT PAR LE PROJET LUI-MÊME : IL CONTIENT SOUVENT DES LIGNES TRÈS LONGUES PARFAITEMENT
    # LÉGITIMES (GROS REGEX EN UNE LIGNE, CERTIFICATS/CLÉS EN BASE64 EMBARQUÉS - EX. composer/ca-bundle), SANS RAPPORT
    # AVEC UNE OBFUSCATION MALVEILLANTE
    return 'vendor' in relatif.lower().split('/')

def possedeShebangPhp(chemin):
    # DÉTECTE UN SCRIPT EXÉCUTABLE PHP SANS EXTENSION DE CODE (CONVENTION COMPOSER STANDARD POUR LES OUTILS EN LIGNE DE
    # COMMANDE DES BIBLIOTHÈQUES TIERCES, EX. vendor/defuse/php-encryption/bin/generate-defuse-key) : PREMIÈRE LIGNE
    # '#!/usr/bin/env php' OU '#!/usr/bin/php'. SANS CE CRITÈRE, LA BALISE <?php QUI SUIT EST SIGNALÉE À TORT COMME
    # "BALISE PHP CACHÉE DANS UN FICHIER SANS EXTENSION DE CODE" ALORS QU'IL S'AGIT D'UN VRAI SCRIPT PHP LÉGITIME
    try:
        with chemin.open('r', encoding='utf-8', errors='ignore') as f:
            premiereLigne = f.readline()
    except Exception:
        return False
    return premiereLigne.startswith('#!') and 'php' in premiereLigne.lower()

# SIGNATURES BINAIRES (MAGIC BYTES) DES FORMATS COURANTS SUR UN SITE JOOMLA : PERMET DE CONFIRMER QU'UN FICHIER SANS
# EXTENSION DE CODE EST BIEN UN VRAI FICHIER DE SON TYPE AVANT D'Y CHERCHER UNE BALISE PHP CACHÉE (VOIR
# estBinaireCoherentAvecExtension CI-DESSOUS)
SIGNATURES_BINAIRES = {'.jpg': [b'\xff\xd8\xff'], '.jpeg': [b'\xff\xd8\xff'], '.png': [b'\x89PNG\r\n\x1a\n'], '.gif': [b'GIF87a', b'GIF89a'], '.pdf': [b'%PDF-'], '.zip': [b'PK\x03\x04', b'PK\x05\x06'], '.docx': [b'PK\x03\x04'], '.xlsx': [b'PK\x03\x04'], '.pptx': [b'PK\x03\x04'], '.jar': [b'PK\x03\x04'], '.gz': [b'\x1f\x8b'], '.ico': [b'\x00\x00\x01\x00'], '.bmp': [b'BM'], '.webp': [b'RIFF'], '.woff': [b'wOFF'], '.woff2': [b'wOF2'], '.ttf': [b'\x00\x01\x00\x00', b'true'], '.otf': [b'OTTO'], '.mp3': [b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'], '.mp4': [b'\x00\x00\x00'], '.doc': [b'\xd0\xcf\x11\xe0'], '.xls': [b'\xd0\xcf\x11\xe0'], '.ppt': [b'\xd0\xcf\x11\xe0'], '.shp': [b'\x00\x00\x27\x0a'], '.shx': [b'\x00\x00\x27\x0a']}

def estBinaireCoherentAvecExtension(chemin):
    # CONFIRME QU'UN FICHIER SANS EXTENSION DE CODE EST UN VRAI BINAIRE D'UN FORMAT CONNU (EN-TÊTE/MAGIC BYTES), AUQUEL CAS
    # LA RECHERCHE DE BALISE PHP CACHÉE EST INUTILE ET DANGEREUSE : DU CONTENU BINAIRE COMPRESSÉ (FLUX PDF, DONNÉES
    # PNG/JPEG...), DÉCODÉ EN UTF-8 AVEC LES ERREURS IGNORÉES, PRODUIT DU CHARABIA OÙ LA SÉQUENCE DE 3 CARACTÈRES '<?='
    # APPARAÎT PRESQUE TOUJOURS PAR PUR HASARD DANS UN FICHIER DE PLUSIEURS CENTAINES DE KO (CAS RÉEL CONFIRMÉ)
    # LA VÉRIFICATION SE FAIT CONTRE TOUTES LES SIGNATURES CONNUES, PAS SEULEMENT CELLE DE L'EXTENSION DÉCLARÉE : UN
    # FICHIER .jpeg DONT LE CONTENU RÉEL EST DU PNG (EXTENSION RENOMMÉE SANS RECONVERSION, CAS RÉEL CONFIRMÉ SUR DES
    # IMAGES JOOMLA LÉGITIMES) RESTE AINSI RECONNU COMME UN VRAI BINAIRE, PAS COMME UN WEBSHELL DÉGUISÉ. SEUL UN CONTENU
    # QUI NE MATCHE AUCUNE SIGNATURE BINAIRE CONNUE (EX. TEXTE BRUT <?php eval(...) RENOMMÉ .jpg) NE PASSE PAS CETTE
    # VÉRIFICATION : LA RECHERCHE DE BALISE PHP CACHÉE RESTE ALORS PLEINEMENT ACTIVE, JUSTEMENT LE CAS QU'ON VEUT DÉTECTER
    try:
        with chemin.open('rb') as f:
            entete = f.read(16)
    except Exception:
        return False
    if entete.startswith(b'RIFF') and entete[8:12] == b'WEBP':
        return True
    return any(entete.startswith(signature) for signatures in SIGNATURES_BINAIRES.values() for signature in signatures)

# NOMS DE FICHIERS DE DOCUMENTATION OPEN-SOURCE STANDARD, COMMUNS À TOUTE BIBLIOTHÈQUE TIERCE SOUS vendor/ - VOIR
# estFichierDocumentation CI-DESSOUS
NOMS_FICHIERS_DOCUMENTATION = {'readme', 'changelog', 'license', 'licence', 'install', 'installing', 'upgrading', 'upgrade', 'contributing', 'authors', 'notice', 'copying', 'history', 'todo', 'news', 'security', 'code_of_conduct'}

# EXTENSIONS DE PROSE GÉNÉRIQUES : UN FICHIER DE DOCUMENTATION VENDOR N'A PAS TOUJOURS UN NOM STANDARD (EX. CHAQUE
# DIRECTIVE DE CONFIGURATION HTMLPurifier A SON PROPRE FICHIER .txt, EX. Filter.ExtractStyleBlocks.txt). .bat AJOUTÉ POUR
# LA MÊME RAISON (CAS RÉEL CONFIRMÉ : PEAR Text_Highlighter generate.bat, UN LANCEUR WINDOWS "POLYGLOTTE" CONTENANT AUSSI
# LE VRAI SCRIPT PHP GÉNÉRATEUR - PRATIQUE PEAR HISTORIQUE) : JAMAIS EXÉCUTÉ COMME PHP PAR LE SERVEUR QUEL QUE SOIT SON
# CONTENU, MÊME PROTECTION VIA balisePhpEnDebutDeFichier - VOIR estFichierDocumentation CI-DESSOUS
EXTENSIONS_DOCUMENTATION = {'.txt', '.md', '.rst', '.adoc', '.bat'}

# FICHIERS DE CONFIGURATION PHP CS FIXER : PHP LÉGITIME MALGRÉ L'ABSENCE D'EXTENSION .php
NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES = {'.php_cs', '.php_cs.dist'}

def estFichierDocumentation(chemin):
    # DÉTECTE UN FICHIER DE DOCUMENTATION : NOM STANDARD (README, CHANGELOG, LICENSE, INSTALL...) OU EXTENSION DE PROSE
    # GÉNÉRIQUE (.txt, .md, .rst...) - CES FICHIERS CONTIENNENT SOUVENT UN EXTRAIT DE CODE D'EXEMPLE POUR L'UTILISATEUR,
    # Y COMPRIS UNE VRAIE BALISE <?php LÉGITIME (CAS RÉELS CONFIRMÉS : libraries/vendor/joomla/string/src/phputf8/README ;
    # vendor/.../HTMLPurifier/ConfigSchema/schema/Filter.ExtractStyleBlocks.txt) - JAMAIS SERVI NI EXÉCUTÉ PAR LE SERVEUR
    # QUEL QUE SOIT SON CONTENU. LA PROTECTION RESTE ENTIÈRE VIA balisePhpEnDebutDeFichier : SI LA BALISE EST DÈS LA
    # 1ÈRE LIGNE, LA DÉTECTION S'APPLIQUE QUAND MÊME
    return chemin.stem.lower() in NOMS_FICHIERS_DOCUMENTATION or chemin.suffix.lower() in EXTENSIONS_DOCUMENTATION

def analyserContenuFichier(chemin, extensionCode, signalerLignesLongues=True, lignesAConsiderer=None, motifsChainesExclus=None, estFichierLangue=False):
    # RECHERCHE DES MOTIFS SUSPECTS (CHAQUE RÉSULTAT ÉTIQUETÉ AVEC SA CATÉGORIE), DES LIGNES ANORMALEMENT LONGUES
    # (CODE POSSIBLEMENT OBFUSQUÉ) ET, HORS EXTENSION DE CODE ATTENDUE, D'UNE BALISE PHP CACHÉE DANS UN FICHIER "NON-CODE"
    # LES TABULATIONS INTERNES DE L'EXTRAIT AFFICHÉ (.replace('\t', ' ') APRÈS .strip()) SONT REMPLACÉES PAR UN ESPACE :
    # .strip() NE RETIRE QUE CELLES EN DÉBUT/FIN DE LIGNE, PAS CELLES AU MILIEU (COURANTES DANS DU CODE INDENTÉ), QUI
    # DÉSALIGNENT SINON L'AFFICHAGE CONSOLE ET LES RAPPORTS - LA RECHERCHE DE MOTIF ELLE-MÊME RESTE FAITE SUR ligne BRUTE,
    # SEUL L'EXTRAIT AFFICHÉ EST NETTOYÉ
    # SI lignesAConsiderer EST FOURNI (FICHIER MODIFIÉ, VIA lignesModifieesDiff), LES MOTIFS backdoorsSuspects/chainesSuspects
    # NE SONT RECHERCHÉS QUE DANS CES LIGNES : ÉVITE LES FAUX POSITIFS SUR DU CODE VENDOR INCHANGÉ PAR LE PIRATAGE
    # UN FICHIER DE LANGUE/TRADUCTION (estFichierLangue) N'EST JAMAIS EXÉCUTÉ COMME DU PHP (SIMPLE PARSING INI) : LES MOTIFS
    # backdoorsSuspects (eval(, system(, exec(...) N'Y ONT AUCUN SENS ET SONT UNE SOURCE DE FAUX POSITIFS EN PROSE ANGLAISE
    # (EX. "prevent system (Windows) backup" DANS UN LIBELLÉ AKEEBA BACKUP) : ILS SONT DONC ENTIÈREMENT IGNORÉS LÀ. LA
    # BALISE PHP CACHÉE (SIGNE D'UN FICHIER RENOMMÉ EN .ini POUR SE FAIRE PASSER POUR UNE TRADUCTION) RESTE RECHERCHÉE
    resultats = []
    try:
        contenu = chemin.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return resultats
    # UN FICHIER NON-CODE CONFIRMÉ BINAIRE (MAGIC BYTES COHÉRENTS AVEC UN FORMAT CONNU) EST EXCLU DE LA RECHERCHE DE
    # MOTIFS. UN FICHIER DE CODE (.php/.phtml/.phar...) N'EST EN REVANCHE JAMAIS EXCLU SUR LA SEULE BASE DE SON EN-TÊTE :
    # UN WEBSHELL PEUT COMMENCER VOLONTAIREMENT PAR GIF89a OU UNE AUTRE FAUSSE SIGNATURE AVANT SON CODE PHP. DÉCODÉ EN
    # UTF-8 AVEC LES ERREURS
    # IGNORÉES, SON CONTENU BINAIRE PRODUIT DU CHARABIA OÙ DES MOTS COURTS COMME 'bitcoin'/'shipping' PEUVENT APPARAÎTRE
    # PAR PUR HASARD - MAIS SURTOUT, DES POLICES D'ICÔNES LÉGITIMES (EX. Font Awesome fa-brands-400.ttf/fa-solid-900.ttf)
    # CONTIENNENT RÉELLEMENT CES MOTS EN CLAIR DANS LEUR TABLE DE GLYPHES (VRAIS NOMS D'ICÔNES "bitcoin", "shipping-fast"),
    # SANS AUCUN RAPPORT AVEC DU SPAM (CAS RÉEL CONFIRMÉ). CE CONTENU N'EST DE TOUTE FAÇON JAMAIS SERVI COMME TEXTE VISIBLE
    estConfirmeBinaire = not extensionCode and estBinaireCoherentAvecExtension(chemin)
    estFeuilleDeStyle = chemin.suffix.lower() in EXTENSIONS_FEUILLES_DE_STYLE
    # UN FICHIER DE DOCUMENTATION STANDARD (README, CHANGELOG, CODE_OF_CONDUCT...) N'EST JAMAIS SERVI COMME PAGE VISIBLE
    # PAR JOOMLA : LA RECHERCHE chainesSuspects (SPAM/CONTENU INJECTÉ VISIBLE PAR UN VISITEUR) N'Y A DONC AUCUN SENS ET EST
    # UNE SOURCE RÉCURRENTE DE FAUX POSITIFS EN PROSE ANGLAISE STANDARD (EX. "sex characteristics" DANS UN CODE_OF_CONDUCT.md
    # Contributor Covenant, "shipping" DANS UN CHANGELOG.md) - backdoorsSuspects, LUI, RESTE PLEINEMENT ACTIF (VOIR PLUS BAS)
    estDocumentation = estFichierDocumentation(chemin)
    motifsChainesExclus = motifsChainesExclus or set()
    # SUPPRESSION DES BLOCS DE COMMENTAIRE /* ... */ (PHP ET JS) AVANT LA RECHERCHE DE MOTIFS PAR LIGNE : DU CODE
    # EFFECTIVEMENT COMMENTÉ (JAMAIS EXÉCUTÉ) NE DOIT PAS DÉCLENCHER D'ALERTE COMME S'IL ÉTAIT ACTIF - CAS RÉEL CONFIRMÉ :
    # exec($convert) DANS UN BLOC /* */ DE Imageim.php (FABRIK), SIGNALÉ À TORT EN CATÉGORIE BACKDOOR ALORS QUE CE CODE
    # N'EST JAMAIS EXÉCUTÉ. CHAQUE BLOC EST REMPLACÉ PAR AUTANT DE SAUTS DE LIGNE QU'IL EN CONTENAIT, POUR QUE LES
    # NUMÉROS DE LIGNE RESTENT ALIGNÉS SUR LE FICHIER D'ORIGINE (IMPORTANT POUR lignesAConsiderer, BASÉ SUR CES NUMÉROS,
    # ET POUR L'AFFICHAGE DU BON NUMÉRO DE LIGNE DANS LES ALERTES). APPROCHE SIMPLE PAR REGEX, PAS UN VRAI PARSEUR : NE
    # GÈRE PAS UN /* LITTÉRAL DANS UNE CHAÎNE DE CARACTÈRES (CAS TRÈS RARE EN PRATIQUE, ACCEPTÉ COMME LIMITE CONNUE)
    contenuPourMotifs = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), contenu, flags=re.DOTALL) if not estConfirmeBinaire else contenu
    for numeroLigne, ligne in enumerate(contenuPourMotifs.splitlines(), start=1):
        if estConfirmeBinaire:
            break
        ligneAConsiderer = lignesAConsiderer is None or numeroLigne in lignesAConsiderer
        if len(ligne) <= LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS and ligneAConsiderer:
            # UN .htaccess NE S'EXÉCUTE PAS : IL CONFIGURE APACHE. LUI APPLIQUER LES MOTIFS PRÉVUS POUR DU PHP PRODUIT UN
            # BRUIT MASSIF (VOIR MOTIFS_HTACCESS_OFFENSIFS DANS motifs_recherche.py) ET SIGNALE COMME MALVEILLANTS DES FICHIERS QUI
            # BLOQUENT L'EXÉCUTION - EXACTEMENT CE QUE FONT NOS PROPRES GABARITS. ON N'Y CHERCHE QUE CE QUI EXÉCUTE OU DÉTOURNE
            if chemin.name == '.htaccess':
                for motif in motifsHtaccess(domainSource):
                    if re.search(motif, ligne, re.IGNORECASE):
                        resultats.append((numeroLigne, motif, ligne.strip().replace('\t', ' ')[:150], CATEGORIE_BACKDOOR))
            else:
                if not estFichierLangue:
                    for motif in backdoorsSuspects:
                        if re.search(motif, ligne, re.IGNORECASE):
                            resultats.append((numeroLigne, motif, ligne.strip().replace('\t', ' ')[:150], CATEGORIE_BACKDOOR))
                if not estFeuilleDeStyle and not estDocumentation:
                    for motif in chainesSuspects:
                        if motif in motifsChainesExclus:
                            continue
                        if re.search(motif, ligne, re.IGNORECASE):
                            resultats.append((numeroLigne, motif, ligne.strip().replace('\t', ' ')[:150], CATEGORIE_CHAINE_SUSPECTE))
        # UNE LIGNE PHP TROP LONGUE POUR LE SCAN COMPLET DES REGEX N'EST PAS IGNORÉE : UN SCAN LÉGER CHERCHE DES
        # COMBINAISONS D'OBFUSCATION À SIGNAL FORT. CELA COUVRE LES DROPPERS QUI METTENT TOUT LE CODE SUR UNE SEULE LIGNE
        # DE PLUSIEURS CENTAINES DE MILLIERS DE CARACTÈRES, SANS APPLIQUER LES DIZAINES DE REGEX COÛTEUSES À CETTE LIGNE.
        # LE SIGNAL EST INDÉPENDANT DE signalerLignesLongues : IL RESTE DONC ACTIF DANS LES RÉPERTOIRES EXCLUS ET
        # RÉPERTOIRES HORS COMPARAISON, Y COMPRIS vendor/, MAIS EXIGE UNE COMBINAISON FORTE ET PAS LA SEULE LONGUEUR.
        if extensionCode and chemin.suffix.lower() == '.php' and len(ligne) > LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS and ligneAConsiderer:
            ligneMinuscule = ligne.lower()
            nombreHexa = len(re.findall(r'\\x[0-9a-f]{2}', ligne, re.IGNORECASE))
            nombreOctal = len(re.findall(r'\\[0-7]{3}', ligne))
            executionDecodee = ('eval' in ligneMinuscule and any(mot in ligneMinuscule for mot in ('base64_decode', 'gzinflate', 'gzuncompress', 'gzdecode', 'str_rot13')))
            flotGotoEncode = 'goto ' in ligneMinuscule and (nombreHexa >= 20 or nombreOctal >= 20)
            if executionDecodee or flotGotoEncode:
                detailsObfuscation = []
                if executionDecodee:
                    detailsObfuscation.append('eval + décodage')
                if flotGotoEncode:
                    detailsObfuscation.append('goto + ' + str(nombreHexa + nombreOctal) + ' échappements encodés')
                resultats.append((numeroLigne, 'PHP FORTEMENT OBFUSQUÉ SUR LIGNE TRÈS LONGUE (' + ', '.join(detailsObfuscation) + ')', ligne.strip().replace('\t', ' ')[:150], CATEGORIE_BACKDOOR))
        # LIGNE TRÈS LONGUE : RESPECTE AUSSI lignesAConsiderer QUAND DISPONIBLE (FICHIER MODIFIÉ). SANS CELA, UN FICHIER
        # CORE JOOMLA LÉGITIME MAIS CLASSÉ MODIFIÉ POUR UNE RAISON SANS RAPPORT (EX. TEXTE DE LOCALE DIFFÉRENT SELON LA
        # VERSION JOOMLA) VOIT SES LONGUES LIGNES INCHANGÉES (JS/JSON MINIFIÉ DU CŒUR, EX. templates/system/*.html,
        # media/plg_editors_tinymce/.../source.html) RESIGNALÉES À CHAQUE FOIS ALORS QU'ELLES SONT IDENTIQUES À LA
        # RÉFÉRENCE (CAS RÉEL CONFIRMÉ). UNE LIGNE RÉELLEMENT NOUVELLE/MODIFIÉE RESTE DÉTECTÉE NORMALEMENT
        if signalerLignesLongues and len(ligne) > SEUIL_LONGUEUR_LIGNE_SUSPECTE and ligneAConsiderer:
            resultats.append((numeroLigne, 'LIGNE TRÈS LONGUE (' + str(len(ligne)) + ' caractères)', ligne.strip().replace('\t', ' ')[:150], CATEGORIE_LIGNE_LONGUE))
    # BALISE PHP CACHÉE : IGNORÉE SI LE FICHIER EST UN VRAI BINAIRE COHÉRENT AVEC SON EXTENSION (VOIR
    # estBinaireCoherentAvecExtension) - SINON, SUR UN GROS .pdf/.png/.jpg SAIN, LE CONTENU BINAIRE DÉCODÉ EN UTF-8 AVEC
    # LES ERREURS IGNORÉES FAIT PRESQUE TOUJOURS APPARAÎTRE '<?=' PAR PUR HASARD (CAS RÉEL CONFIRMÉ). IGNORÉE AUSSI SI LE
    # FICHIER EST UNE DOCUMENTATION STANDARD (README, CHANGELOG...) CONTENANT UN EXTRAIT DE CODE D'EXEMPLE EN PROSE (CAS
    # RÉEL CONFIRMÉ) - MAIS SEULEMENT SI LA BALISE N'EST PAS EN TOUT DÉBUT DE FICHIER : UN BACKDOOR ENTIÈREMENT RENOMMÉ
    # "README" (SANS AUCUNE PROSE, JUSTE LE CODE DÈS LA PREMIÈRE LIGNE) RESTE DÉTECTÉ MALGRÉ SON NOM DE DOCUMENTATION
    balisePhpEnDebutDeFichier = contenu.lstrip()[:10].lower().startswith(('<?php', '<?='))
    ignorerBalisePhp = estConfirmeBinaire or (estDocumentation and not balisePhpEnDebutDeFichier)
    if not extensionCode and not ignorerBalisePhp:
        for balise in BALISES_PHP:
            if re.search(balise, contenu, re.IGNORECASE):
                resultats.insert(0, (0, 'BALISE PHP DANS FICHIER SANS EXTENSION DE CODE', chemin.name, CATEGORIE_BACKDOOR))
                break
    return resultats

def neGarderQueDerniereOccurrenceParMotif(resultats):
    # SI UN MÊME MOTIF EST DÉTECTÉ PLUSIEURS FOIS DANS LE MÊME FICHIER (LIGNES DIFFÉRENTES), NE GARDE QUE LA DERNIÈRE
    # OCCURRENCE : ÉVITE DE NOYER LA CONSOLE/LE RAPPORT DE DIZAINES DE LIGNES QUASI IDENTIQUES SUR UN GROS FICHIER VENDOR
    # (EX. assert( RÉPÉTÉ DES DIZAINES DE FOIS DANS UNE BIBLIOTHÈQUE TIERCE, OU eval( RÉPÉTÉ DANS UN GROS .js MINIFIÉ)
    derniereParMotif = {}
    for resultat in resultats:
        derniereParMotif[resultat[1]] = resultat
    return sorted(derniereParMotif.values(), key=lambda r: r[0])

def fusionnerAlertesMemeLigne(resultats):
    return fusionner_alertes(resultats, 3)


def possedeExtensionDoubleSuspecte(chemin):
    # LES FICHIERS *.js.LICENSE.txt/*.css.LICENSE.txt GÉNÉRÉS PAR LES BUNDLERS SONT DES LICENCES, PAS DU CODE MASQUÉ
    if re.search(r'\.(?:js|css)\.LICENSE\.txt$', chemin.name, re.IGNORECASE):
        return False
    # DÉTECTE UNE EXTENSION À RISQUE MASQUÉE DERRIÈRE UNE EXTENSION D'APPARENCE INOFFENSIVE (EX. photo.php.jpg, wper.php.png)
    # UN .map EN EXTENSION FINALE EST TOUJOURS ÉCARTÉ : C'EST LE FORMAT SOURCE MAP STANDARD (JSON, EX. {"version":3,...})
    # GÉNÉRÉ PAR TOUT MINIFICATEUR JS (webpack, uglify, terser...) POUR fichier.js.map/fichier.css.map - JAMAIS EXÉCUTÉ PAR
    # LE SERVEUR (SIMPLE MÉTADONNÉE CONSOMMÉE PAR LES OUTILS DE DÉVELOPPEUR DU NAVIGATEUR), DONC AUCUN RISQUE QUELLE QUE
    # SOIT L'EXTENSION QUI LE PRÉCÈDE (CAS RÉELS CONFIRMÉS : jwplayer-min.js.map, fileelement.js.map, ETC.)
    # .pubkey ET .asc SONT ÉGALEMENT ÉCARTÉS : CLÉ CRYPTOGRAPHIQUE PUBLIQUE ET SA FORME ASCII-ARMORED (SIGNATURE PGP),
    # JAMAIS DU CODE EXÉCUTABLE QUELLE QUE SOIT L'EXTENSION QUI LES PRÉCÈDE (CAS RÉEL CONFIRMÉ : random_compat.phar.pubkey
    # ET random_compat.phar.pubkey.asc, LIVRÉS PAR paragonie/random_compat POUR VÉRIFIER LA SIGNATURE DE SON PROPRE .phar)
    # .org EST AUSSI ÉCARTÉ : CONVENTION CONNUE DE FABRIK POUR SES COPIES DE SAUVEGARDE DE TEMPLATE AVANT PERSONNALISATION
    # (fichier.php.org, JAMAIS SERVI/EXÉCUTÉ TEL QUEL PAR LE SERVEUR - CAS RÉEL CONFIRMÉ : fabrik-element-timer-form.php.org)
    # LA BALISE PHP CACHÉE DANS UN FICHIER "NON-CODE" RESTE DE TOUTE FAÇON RECHERCHÉE SÉPARÉMENT (VOIR PLUS BAS) : UN VRAI
    # BACKDOOR RENOMMÉ EN .xxx.org RESTERAIT DONC DÉTECTÉ PAR CETTE AUTRE VOIE, CE RETRAIT NE SUPPRIME QU'UNE REDONDANCE
    EXTENSIONS_FINALES_ECARTEES = {'.map', '.pubkey', '.asc', '.org'}
    suffixes = [s.lower() for s in chemin.suffixes]
    if len(suffixes) < 2 or suffixes[-1] in EXTENSIONS_FINALES_ECARTEES:
        return False
    return any(s in extensionsAInspecter for s in suffixes[:-1]) and suffixes[-1] not in extensionsAInspecter

def possedeNomAleatoireSuspect(chemin):
    # DÉTECTE UN NOM DE FICHIER .php COURT (5 À 10 CARACTÈRES), COMPOSÉ UNIQUEMENT DE LETTRES À CASSE MIXTE, SANS AUCUNE
    # VOYELLE ET AVEC BEAUCOUP DE TRANSITIONS DE CASSE : SIGNATURE TYPIQUE D'UN NOM DE FICHIER GÉNÉRÉ ALÉATOIREMENT PAR UN
    # OUTIL DE DROPPER (CAS RÉELS CONFIRMÉS : gxPVmKZ.php, jHSvDbG.php, TOUS DEUX SANS AUCUNE VOYELLE). L'ABSENCE TOTALE DE
    # VOYELLE EST LE CRITÈRE-CLÉ : UN IDENTIFIANT COMPOSÉ COURT LÉGITIME (EX. MyClass, DoLogin, GetInfo, IsValid) A LE MÊME
    # RATIO DE TRANSITIONS DE CASSE QU'UN NOM ALÉATOIRE (TESTÉ ET CONFIRMÉ), MAIS CONTIENT PRESQUE TOUJOURS AU MOINS UNE
    # VOYELLE PUISQU'IL EST CONSTRUIT À PARTIR DE VRAIS MOTS - CE QUI N'EST PRESQUE JAMAIS LE CAS D'UNE CHAÎNE ALÉATOIRE
    # LIMITE CONNUE : UN CAS COMME JlxEfjB.php (UNE SEULE VOYELLE) NE SERA PAS DÉTECTÉ PAR CE SEUL CRITÈRE - PRÉFÉRÉ À UN
    # SEUIL PLUS LARGE QUI AURAIT AUSSI SIGNALÉ DE VRAIS NOMS DE CLASSE COURTS (TESTÉ ET CONFIRMÉ SUR UNE LISTE DE 40 NOMS)
    if chemin.suffix.lower() != '.php':
        return False
    nom = chemin.stem
    if not re.fullmatch(r'[A-Za-z]{5,10}', nom):
        return False
    if nom.lower() == nom or nom.upper() == nom:
        return False
    if any(c in 'aeiouAEIOU' for c in nom):
        return False
    transitions = sum(1 for a, b in zip(nom, nom[1:]) if a.islower() != b.islower())
    return (transitions / (len(nom) - 1)) >= 0.4

def scannerRepertoireExclu(racineExclue, racineSite, lignesRapport, resumePrioritaire, lignesExcel, fichiersSuspectsAQuarantainer, fichiersHtaccessACorriger, empreintesBlanchies, fichiersAlertesPourRevue, etatCopieSuspects=None, cheminDossierArborescence=None, cheminDossierCumul=None):
    # PARCOURT UN REPERTOIRE EXCLU DE LA COMPARAISON, SANS HACHAGE POUR LA COMPARAISON RÉFÉRENCE (VOIR extensionCode
    # PLUS BAS), ET RECHERCHE DU CODE SUSPECT DANS TOUS LES FICHIERS DE TAILLE RAISONNABLE, QUELLE QUE SOIT LEUR EXTENSION
    # LES FICHIERS AVEC UN SIGNAL FORT (CATÉGORIE BACKDOOR OU EXTENSION DOUBLE) SONT AJOUTÉS À fichiersSuspectsAQuarantainer
    # POUR ÊTRE PROPOSÉS DANS UN SCRIPT DE QUARANTAINE DÉDIÉ (CES FICHIERS NE PASSENT PAS PAR LA COMPARAISON AVEC LA RÉFÉRENCE)
    # TOUT FICHIER AVEC AU MOINS UNE ALERTE, MÊME UN SEUL SIGNAL FAIBLE (EX. NOM DE FICHIER ALÉATOIRE SEUL, SANS MOTIF
    # BACKDOOR), VA AUSSI DANS fichiersAlertesPourRevue : CETTE LISTE NE PILOTE AUCUNE QUARANTAINE AUTOMATIQUE (RESTE
    # VOLONTAIREMENT RÉSERVÉE AUX SIGNAUX FORTS), ELLE SERT UNIQUEMENT À DÉCIDER QUELS FICHIERS SONT COPIÉS DANS LES
    # DOSSIERS DE FICHIERS SUSPECTS POUR RELECTURE MANUELLE - BUG RÉEL CONFIRMÉ ET CORRIGÉ : UN FICHIER DÉTECTÉ ICI
    # UNIQUEMENT PAR SIGNAL FAIBLE (EX. FpdfTpl.php, "NOM DE FICHIER ALÉATOIRE SUSPECT" SEUL) N'ÉTAIT JAMAIS COPIÉ, DONC
    # IMPOSSIBLE À INSPECTER OU BLANCHIR MANUELLEMENT MALGRÉ SON ALERTE BIEN VISIBLE EN CONSOLE ET DANS LE RAPPORT
    # UN .htaccess AVEC UNE ALERTE (MÊME CHAINE SUSPECTE SEULE, EX. 'suspected') VA DANS fichiersHtaccessACorriger : IL N'EST
    # PAS DÉPLACÉ NI CORRIGÉ INDIVIDUELLEMENT, MAIS SIGNALÉ ET COUVERT PAR LA STANDARDISATION SYSTÉMATIQUE DE TOUS LES
    # .htaccess DU SITE (VOIR genererScriptSSHHtaccessStandard)
    # CE CHEMIN (RÉPERTOIRES EXCLUS) EST DISTINCT DE LA BOUCLE PRINCIPALE DE COMPARAISON : LE
# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
    # EFFECTIVEMENT SCANNÉ, MÊME SI AUCUN FICHIER N'EST BLANCHI, AFIN QUE LE CACHE PIRATE COUVRE AUSSI CES PARCOURS
    compteur = 0
    compteurBlanchisIci = 0
    debut = time.perf_counter()
    for dossierCourant, _, nomsFichiers in os.walk(racineExclue):
        for nom in nomsFichiers:
            compteur += 1
            if compteur % 5000 == 0:
                print('... Contenu de ' + racineExclue.name + ' : ' + str(compteur) + ' fichiers vérifiés (' + formaterDuree(time.perf_counter() - debut) + ' écoulées)')
            chemin = Path(dossierCourant) / nom
            # AJOUT DU CAS SANS EXTENSION AVEC SHEBANG PHP (SCRIPTS bin/ COMPOSER, EX. generate-defuse-key) : SANS QUOI LA
            # BALISE <?php QUI SUIT EST SIGNALÉE À TORT COMME UNE BALISE PHP CACHÉE DANS UN FICHIER "NON-CODE"
            extensionCode = chemin.suffix.lower() in extensionsAInspecter or chemin.name == '.htaccess' or chemin.name.lower() in NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES or (chemin.suffix == '' and possedeShebangPhp(chemin))
            try:
                taille = chemin.stat().st_size
            except Exception:
                continue
            if not extensionCode and taille > TAILLE_MAX_SCAN_OCTETS:
                continue
            relatif = chemin.relative_to(racineSite).as_posix()
            empreinte = None
            try:
                empreinte = empreinteFichierPirateAvecRetentative(chemin, relatif)
            except Exception:
                pass
            if empreintesBlanchies and empreinte in empreintesBlanchies:
                compteurBlanchisIci += 1
                continue
            signalFort = False
            aUneAlerte = False
            estLangue = estFichierLangueOuTraduction(relatif)
            motifsChainesExclus = MOTIFS_EXCLUS_FICHIERS_LANGUE if estLangue else None
            for numeroLigne, motif, ligne, categorie in fusionnerAlertesMemeLigne(neGarderQueDerniereOccurrenceParMotif(analyserContenuFichier(chemin, extensionCode, signalerLignesLongues=False, motifsChainesExclus=motifsChainesExclus, estFichierLangue=estLangue))):
                alerte = '-> MOTIF SUSPECT [' + categorie + '] dans ' + relatif + ' ligne ' + str(numeroLigne) + ' [' + motif + '] : ' + ligne
                # ROUGE POUR UN SIGNAL FORT (BACKDOOR), JAUNE POUR UN SIGNAL FAIBLE (CHAINE SUSPECTE) : LA COULEUR REFLÈTE
                # LA FORCE DU SIGNAL, PAS SEULEMENT LA FONCTION QUI L'A DÉTECTÉ - HARMONISÉ AVEC "NOM DE FICHIER ALÉATOIRE
                # SUSPECT" PLUS BAS, QUI EST LE MÊME NIVEAU DE SIGNAL (CHAINE_SUSPECTE) ET RESTE DONC LUI AUSSI EN JAUNE
                print(colored(alerte, 'red' if categorie == CATEGORIE_BACKDOOR else 'yellow'))
                lignesRapport.append(alerte)
                lignesExcel.append(('MOTIF_SUSPECT_HORS_COMPARAISON', categorie, relatif, motif + ' : ' + ligne))
                priorite = 0 if categorie == CATEGORIE_BACKDOOR else 1
                resumePrioritaire.append((priorite, '[MOTIF SUSPECT HORS COMPARAISON] ' + relatif + ' [' + motif + ']'))
                signalFort = signalFort or categorie == CATEGORIE_BACKDOOR
                aUneAlerte = True
            if possedeExtensionDoubleSuspecte(chemin):
                alerte = '-> EXTENSION DOUBLE SUSPECTE dans ' + relatif + ' : ' + chemin.name
                print(colored(alerte, 'red'))
                lignesRapport.append(alerte)
                lignesExcel.append(('MOTIF_SUSPECT_HORS_COMPARAISON', CATEGORIE_BACKDOOR, relatif, 'EXTENSION DOUBLE SUSPECTE : ' + chemin.name))
                resumePrioritaire.append((0, '[EXTENSION DOUBLE SUSPECTE HORS COMPARAISON] ' + relatif))
                signalFort = True
                aUneAlerte = True
            if possedeNomAleatoireSuspect(chemin):
                # JAUNE : SIGNAL FAIBLE (CATEGORIE_CHAINE_SUSPECTE), COHÉRENT AVEC LES AUTRES ALERTES DE MÊME FORCE CI-DESSUS
                alerte = '-> NOM DE FICHIER ALÉATOIRE SUSPECT dans ' + relatif + ' : ' + chemin.name
                print(colored(alerte, 'yellow'))
                lignesRapport.append(alerte)
                lignesExcel.append(('MOTIF_SUSPECT_HORS_COMPARAISON', CATEGORIE_CHAINE_SUSPECTE, relatif, 'NOM DE FICHIER ALÉATOIRE SUSPECT : ' + chemin.name))
                resumePrioritaire.append((1, '[NOM DE FICHIER ALÉATOIRE SUSPECT HORS COMPARAISON] ' + relatif))
                aUneAlerte = True
            if chemin.name == '.htaccess' and aUneAlerte:
                fichiersHtaccessACorriger.append(relatif)
            elif signalFort:
                fichiersSuspectsAQuarantainer.append(relatif)
            if aUneAlerte:
                fichiersAlertesPourRevue.append(relatif)
            if compteur % FREQUENCE_COPIE_SUSPECTS == 0 and etatCopieSuspects is not None and cheminDossierArborescence is not None and cheminDossierCumul is not None:
                fichiersACopierSoFar = sorted(set(fichiersSuspectsAQuarantainer) | set(fichiersHtaccessACorriger) | set(fichiersAlertesPourRevue))
                copierFichiersSuspects(racineSite, cheminDossierArborescence, cheminDossierCumul, fichiersACopierSoFar, [], etatCopieSuspects)
    duree = formaterDuree(time.perf_counter() - debut)
    print('Contenu de ' + racineExclue.name + ' : ' + str(compteur) + ' fichier(s) parcouru(s) en ' + duree + '.')
    return duree, compteurBlanchisIci


def estDansUnDossier(cheminRelatif, dossiers):
    # VÉRIFIE SI UN CHEMIN RELATIF SE TROUVE À L'INTÉRIEUR D'UN DES DOSSIERS DONNÉS
    return any(cheminRelatif == d or cheminRelatif.startswith(d + '/') for d in dossiers)

def filtrerNiveauSuperieur(chemins):
    # NE GARDE QUE LES CHEMINS DE PLUS HAUT NIVEAU (ÉVITE LES DOUBLONS IMBRIQUÉS)
    return sorted(c for c in chemins if not any(c != a and c.startswith(a + '/') for a in chemins))

def contientSegmentProtege(cheminRelatif):
    # DÉTECTE UN SEGMENT 'cache' OU 'logs' À N'IMPORTE QUELLE PROFONDEUR DU CHEMIN (PAS SEULEMENT À LA RACINE) : UN TEL
    # RÉPERTOIRE NE DOIT JAMAIS ÊTRE SUPPRIMÉ/DÉPLACÉ EN BLOC, MÊME S'IL A ÉTÉ DÉTECTÉ COMME "RÉPERTOIRE CLANDESTIN" AVEC
    # UN FICHIER SUSPECT DEDANS - SEUL LE OU LES FICHIERS SUSPECTS INDIVIDUELS SONT PROPOSÉS AU NETTOYAGE, UN PAR UN
    return any(segment in SEGMENTS_REPERTOIRE_PROTEGES for segment in cheminRelatif.split('/'))

def calculerFenetreCompromission(racine, relatifs):
    # CALCULE LA PLAGE DE DATES DE MODIFICATION DES ÉLÉMENTS DÉTECTÉS (AJOUTÉS + MODIFIÉS), POUR AIDER À CERNER LA PÉRIODE DU PIRATAGE
    # RENVOIE (DATE MIN, DATE MAX, HISTOGRAMME PAR JOUR TRIÉ) OU (None, None, {}) SI AUCUNE DATE EXPLOITABLE
    dates = []
    for relatif in relatifs:
        try:
            dates.append(datetime.fromtimestamp((racine / relatif).stat().st_mtime))
        except OSError:
            continue
    if not dates:
        return None, None, {}
    histogramme = {}
    for date in dates:
        cle = date.strftime('%Y-%m-%d')
        histogramme[cle] = histogramme.get(cle, 0) + 1
    return min(dates), max(dates), dict(sorted(histogramme.items()))

def genererScriptSSH(cheminSortie, elements, nomJournal, titreLot, repertoiresAVider):
    # GÉNÈRE UN SCRIPT BASH DE MISE EN QUARANTAINE (UN LOT) + VIDAGE DES RÉPERTOIRES CACHE/LOGS/TMP, À EXÉCUTER SUR LE SERVEUR VIA SSH
    # LES CHEMINS PROVIENNENT DU SITE PIRATÉ ET PEUVENT DONC CONTENIR DES CARACTÈRES INTERPRÉTÉS PAR BASH : shlex.quote
    # LES TRANSFORME EN MOTS SHELL LITTÉRAUX AVANT LEUR INSERTION DANS LES TABLEAUX DU SCRIPT GÉNÉRÉ
    lignesElements = '\n'.join('    ' + shlex.quote(e) for e in elements) if elements else '    # AUCUN ÉLÉMENT DANS CE LOT'
    lignesAVider = '\n'.join('    ' + shlex.quote(r) for r in repertoiresAVider) if repertoiresAVider else '    # AUCUN RÉPERTOIRE À VIDER'
    gabarit = GABARIT_SCRIPT_SSH.replace('__DATE_GENERATION__', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    gabarit = gabarit.replace('__CHEMIN_SITE__', CHEMIN_SITE_DISTANT)
    gabarit = gabarit.replace('__ELEMENTS__', lignesElements)
    gabarit = gabarit.replace('__REPERTOIRES_A_VIDER__', lignesAVider)
    gabarit = gabarit.replace('__NOM_JOURNAL__', nomJournal)
    gabarit = gabarit.replace('__TITRE_LOT__', titreLot)
    gabarit = gabarit.replace('__NOM_SCRIPT__', cheminSortie.name)
    cheminSortie.parent.mkdir(parents=True, exist_ok=True)
    cheminSortie.write_text(gabarit, encoding='utf-8', newline='\n')
    print(colored('Script SSH généré : ' + str(cheminSortie) + ' (' + str(len(elements)) + ' élément(s) + ' + str(len(repertoiresAVider)) + ' répertoire(s) à vider)', 'green'))

def genererScriptSSHHtaccessStandard(cheminSortie, nomJournal, repertoiresSains, repertoiresPirates):
    # DÉCIDE, POUR CHAQUE RÉPERTOIRE DU SITE PIRATÉ, LE .htaccess À ÉCRIRE. CINQ ORIGINES, DE LA PLUS RESTRICTIVE À LA
    # PLUS PERMISSIVE :
    # [REFUS TOTAL] RÉPERTOIRE DE REPERTOIRES_REFUS_TOTAL_HTACCESS (JOURNAUX) : AUCUN ACCÈS HTTP, QUEL QUE SOIT LE FICHIER
    # [SAIN]        RÉPERTOIRE COMMUN AUX DEUX VERSIONS AVEC UN .htaccess DANS LA RÉFÉRENCE : RESTAURÉ OCTET POUR OCTET
    # [SAIN+VERROU] IDEM MAIS EN ZONE INSCRIPTIBLE : CONTENU DE L'ÉDITEUR CONSERVÉ, NOS DIRECTIVES AJOUTÉES DERRIÈRE
    # [CLANDESTIN]  RÉPERTOIRE ABSENT DE LA RÉFÉRENCE : VERROUILLAGE TOTAL QUEL QUE SOIT SON NOM
    # [VERROU]/[ANTI] RÉPERTOIRE COMMUN SANS .htaccess DANS LA RÉFÉRENCE : GABARIT SELON REPERTOIRES_SANS_VERROU_HTACCESS
    htaccessSains = {}
    for chemin in cheminSain.rglob('.htaccess'):
        if not chemin.is_file():
            continue
        relatifDossier = chemin.parent.relative_to(cheminSain).as_posix()
        if relatifDossier == '.':
            continue
        try:
            htaccessSains[relatifDossier] = chemin.read_bytes()
        except Exception:
            pass

    def estZoneInscriptible(relatif):
        for segment in relatif.split('/'):
            for motif in MOTIFS_VERROUILLAGE_JOOMLA:
                if fnmatch.fnmatch(segment, motif):
                    return True
        return False

    def classificationParRegle(relatif):
        # LE PREMIER SEGMENT DÉCIDE DU GABARIT PAR DÉFAUT, MAIS UN SEGMENT CORRESPONDANT À UN MOTIF DE VERROUILLAGE, À
        # N'IMPORTE QUELLE PROFONDEUR, FORCE LE VERROU : SANS CETTE ESCALADE, administrator/cache HÉRITAIT DU GABARIT
        # ANTI D'administrator ET AUTORISAIT L'EXÉCUTION PHP DANS UNE ZONE INSCRIPTIBLE
        premier = relatif.split('/')[0]
        verrou = 0 if premier in REPERTOIRES_SANS_VERROU_HTACCESS else 1
        for segment in relatif.split('/'):
            for motif in MOTIFS_VERROUILLAGE_JOOMLA:
                if fnmatch.fnmatch(segment, motif):
                    verrou = 1
        return verrou

    # LES RÉPERTOIRES EXCLUS DE LA COMPARAISON N'APPARAISSENT PAS DANS repertoiresPirates : SANS CETTE REPRISE, AUCUNE
    # DÉCISION NE SERAIT PRISE POUR EUX ET LE FILET DE SÉCURITÉ ÉCRIRAIT UN FICHIER DANS CHACUN DE LEURS SOUS-RÉPERTOIRES
    repertoiresACouvrir = set(repertoiresPirates)
    for nom in REPERTOIRES_EXCLUS_RACINE:
        if (cheminPirate / nom).is_dir():
            repertoiresACouvrir.add(nom)
    for nom in REPERTOIRES_EXCLUS_ADMINISTRATOR:
        if (cheminPirate / 'administrator' / nom).is_dir():
            repertoiresACouvrir.add('administrator/' + nom)

    contenuCible, origineCible = {}, {}
    for relatif in sorted(repertoiresACouvrir):
        if relatif in REPERTOIRES_REFUS_TOTAL_HTACCESS:
            contenuCible[relatif] = GABARIT_HTACCESS_REFUS_TOTAL.encode('utf-8')
            origineCible[relatif] = 'REFUS TOTAL'
        elif relatif in htaccessSains:
            contenuSain = htaccessSains[relatif]
            if estZoneInscriptible(relatif) and b'php_flag engine off' not in contenuSain:
                contenuCible[relatif] = contenuSain.rstrip(b'\r\n') + b'\n\n' + GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')
                origineCible[relatif] = 'SAIN+VERROU'
            else:
                contenuCible[relatif] = contenuSain
                origineCible[relatif] = 'SAIN'
        elif relatif not in repertoiresSains:
            contenuCible[relatif] = GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')
            origineCible[relatif] = 'CLANDESTIN'
        elif classificationParRegle(relatif) == 1:
            contenuCible[relatif] = GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')
            origineCible[relatif] = 'VERROU'
        else:
            contenuCible[relatif] = GABARIT_HTACCESS_ANTIFINGERPRINTING.encode('utf-8')
            origineCible[relatif] = 'ANTI'

    # UN .htaccess EST HÉRITÉ PAR TOUS LES SOUS-RÉPERTOIRES : ON N'EN ÉCRIT UN QUE SI SON CONTENU DIFFÈRE DE CELUI HÉRITÉ
    # DE L'ANCÊTRE ÉCRIT LE PLUS PROCHE. UN CONTENU D'ORIGINE [SAIN], [SAIN+VERROU] OU [REFUS TOTAL] FAIT AUTORITÉ SUR
    # TOUT SON SOUS-ARBRE ET N'EST JAMAIS REMPLACÉ PLUS BAS PAR UN GABARIT GÉNÉRIQUE, QUI POURRAIT ÊTRE MOINS RESTRICTIF
    aEcrire, origineEcrite = {}, {}
    for relatif in sorted(contenuCible, key=lambda r: (r.count('/'), r)):
        segments = relatif.split('/')
        contenuHerite = origineHeritee = None
        for i in range(len(segments) - 1, 0, -1):
            ancetre = '/'.join(segments[:i])
            if ancetre in aEcrire:
                contenuHerite, origineHeritee = aEcrire[ancetre], origineEcrite[ancetre]
                break
        if origineHeritee in ('SAIN', 'SAIN+VERROU', 'REFUS TOTAL') and origineCible[relatif] in ('VERROU', 'ANTI'):
            continue
        if contenuHerite != contenuCible[relatif]:
            aEcrire[relatif] = contenuCible[relatif]
            origineEcrite[relatif] = origineCible[relatif]

    def encoder(octets):
        return base64.b64encode(octets).decode('ascii')

    ordre = sorted(aEcrire)
    gabarit = GABARIT_SCRIPT_HTACCESS.replace('__DATE_GENERATION__', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    gabarit = gabarit.replace('__CHEMIN_SITE__', CHEMIN_SITE_DISTANT)
    gabarit = gabarit.replace('__NOM_JOURNAL__', nomJournal)
    gabarit = gabarit.replace('__TITRE_LOT__', 'structure Joomla')
    gabarit = gabarit.replace('__CONTENUS__', '\n' + '\n'.join('  [' + shlex.quote(r) + ']=' + shlex.quote(encoder(aEcrire[r])) for r in ordre) + '\n')
    gabarit = gabarit.replace('__ORIGINES__', '\n' + '\n'.join('  [' + shlex.quote(r) + ']=' + shlex.quote(origineEcrite[r]) for r in ordre) + '\n')
    gabarit = gabarit.replace('__CONNUS__', '\n' + '\n'.join('  [' + shlex.quote(r) + ']=1' for r in sorted(repertoiresACouvrir)) + '\n')
    gabarit = gabarit.replace('__ORDRE__', '\n' + '\n'.join('  ' + shlex.quote(r) for r in ordre) + '\n')
    gabarit = gabarit.replace('__VERROU_B64__', encoder(GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')))
    gabarit = gabarit.replace('__NOM_SCRIPT__', cheminSortie.name)
    cheminSortie.parent.mkdir(parents=True, exist_ok=True)
    cheminSortie.write_text(gabarit, encoding='utf-8', newline='\n')
    print(colored('Script SSH de standardisation .htaccess généré : ' + str(cheminSortie), 'green'))

# GABARIT DU SCRIPT SSH DE RESTRICTION CHMOD : RÉPERTOIRES DE LA STRUCTURE JOOMLA OFFICIELLE (SAUF CONTENU CACHE/UPLOAD/
# RUNTIME) ET TOUT RÉPERTOIRE RACINE HORS STRUCTURE CONNUE PASSENT EN 555 (LECTURE+EXÉCUTION, PLUS D'ÉCRITURE), LEURS
# FICHIERS DIRECTS EN 444 (LECTURE SEULE) - DÉFENSE EN PROFONDEUR EN COMPLÉMENT DES .htaccess : MÊME SI UN ATTAQUANT
# CONTOURNE LE BLOCAGE D'EXÉCUTION DE SCRIPT, IL NE POURRA PLUS ÉCRIRE DE NOUVEAU FICHIER DANS CES DOSSIERS. LES DOSSIERS
# DE CONTENU (cache/upload/tmp/log...) GARDENT DES DROITS NORMAUX POUR QUE JOOMLA CONTINUE DE FONCTIONNER
# ATTENTION : CETTE RESTRICTION BLOQUE AUSSI LES OPÉRATIONS D'ADMINISTRATION NORMALES (INSTALLATION D'EXTENSIONS, MISES
# À JOUR, ÉDITEUR DE TEMPLATE INTÉGRÉ...) TANT QU'ELLE EST ACTIVE - UTILISER LES COMMANDES CHMOD 755/644 DÉJÀ FOURNIES
# PLUS HAUT DANS CE RAPPORT POUR REVENIR EN ARRIÈRE SI BESOIN DE RÉADMINISTRER LE SITE NORMALEMENT
GABARIT_SCRIPT_CHMOD = '''#!/bin/bash
# SCRIPT GÉNÉRÉ AUTOMATIQUEMENT LE __DATE_GENERATION__ PAR AnalyserFichiersJoomla.py
# RESTRICTION DES DROITS CHMOD SUR TOUT LE SITE (__TITRE_LOT__) - VOIR COMMENTAIRE PYTHON CI-DESSUS POUR LE DÉTAIL
# USAGE (SIMULATION, SANS RISQUE) : ./__NOM_SCRIPT__
# USAGE (APPLICATION RÉELLE)      : ./__NOM_SCRIPT__ --executer
set -uo pipefail
# CHEMIN DU SITE, RELATIF AU HOME SSH
CHEMIN_SITE="__CHEMIN_SITE__"
# FICHIER JOURNAL (CRÉÉ UNIQUEMENT EN MODE EXÉCUTION RÉELLE), DANS UN DOSSIER HORODATÉ DU HOME (HORS DU SITE SERVI)
DOSSIER_JOURNAL="$HOME/Restriction Chmod Joo $(date +%Y%m%d_%H%M%S)"
JOURNAL="$DOSSIER_JOURNAL/__NOM_JOURNAL__"
MOTIFS_VERROUILLAGE=(__MOTIFS_VERROUILLAGE__)
REPERTOIRES_OFFICIELS=(__REPERTOIRES_OFFICIELS__)
FICHIERS_OFFICIELS_RACINE=(__FICHIERS_OFFICIELS_RACINE__)
MODE_EXECUTION="non"
if [[ "${1:-}" == "--executer" ]]; then
    MODE_EXECUTION="oui"
fi
journaliser() {
    echo "$1"
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        echo "$1" >> "$JOURNAL"
    fi
}
cd "$CHEMIN_SITE" || { echo "ERREUR : impossible d'accéder à $CHEMIN_SITE"; exit 1; }
RACINE="$(pwd)"
echo "=== RESTRICTION CHMOD (__TITRE_LOT__) ==="
echo "=== MODE : $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'APPLICATION RÉELLE' || echo 'SIMULATION (aucune modification)') ==="
echo "Site : $RACINE"
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Tapez CONFIRMER pour appliquer les restrictions CHMOD (répertoires en 555, fichiers en 444, configuration.php en 444) : " REPONSE
    if [[ "$REPONSE" != "CONFIRMER" ]]; then
        echo "Annulé."
        exit 0
    fi
    mkdir -p "$DOSSIER_JOURNAL"
    { echo "RESTRICTION CHMOD - $(date '+%Y-%m-%d %H:%M:%S')"; echo "Site : $RACINE"; echo ""; } > "$JOURNAL"
fi
COMPTEUR_REPERTOIRES=0
COMPTEUR_FICHIERS=0
EXEMPLE_REPERTOIRE=""
EXEMPLE_REPERTOIRE_HORS_STRUCTURE=""
while read -r DOSSIER; do
    CHEMIN_RELATIF="${DOSSIER#$RACINE/}"
    PREMIER_SEGMENT="${CHEMIN_RELATIF%%/*}"
    EST_OFFICIEL=0
    for REPERTOIRE_OFFICIEL in "${REPERTOIRES_OFFICIELS[@]}"; do
        if [[ "$PREMIER_SEGMENT" == "$REPERTOIRE_OFFICIEL" ]]; then
            EST_OFFICIEL=1
        fi
    done
    EST_PROTEGER=0
    if [[ "$EST_OFFICIEL" -eq 1 ]]; then
        EST_CONTENU=0
        IFS='/' read -ra SEGMENTS <<< "$CHEMIN_RELATIF"
        for SEGMENT in "${SEGMENTS[@]}"; do
            for MOTIF in "${MOTIFS_VERROUILLAGE[@]}"; do
                if [[ "$SEGMENT" == "$MOTIF" ]]; then
                    EST_CONTENU=1
                fi
            done
        done
        if [[ "$EST_CONTENU" -eq 0 ]]; then
            EST_PROTEGER=1
        fi
    else
        EST_PROTEGER=1
    fi
    if [[ "$EST_PROTEGER" -eq 1 ]]; then
        NB_FICHIERS=$(find "$DOSSIER" -maxdepth 1 -type f | wc -l)
        if [[ "$MODE_EXECUTION" == "oui" ]]; then
            chmod 555 "$DOSSIER"
            find "$DOSSIER" -maxdepth 1 -type f -exec chmod 444 {} \\;
            journaliser "[PROTÉGÉ - 555/444] $CHEMIN_RELATIF ($NB_FICHIERS fichier(s))"
        else
            echo "[SERA PROTÉGÉ - 555/444] $CHEMIN_RELATIF ($NB_FICHIERS fichier(s))"
        fi
        COMPTEUR_REPERTOIRES=$((COMPTEUR_REPERTOIRES + 1))
        COMPTEUR_FICHIERS=$((COMPTEUR_FICHIERS + NB_FICHIERS))
        if [[ "$EST_OFFICIEL" -eq 1 ]]; then
            EXEMPLE_REPERTOIRE="$CHEMIN_RELATIF"
        else
            EXEMPLE_REPERTOIRE_HORS_STRUCTURE="$CHEMIN_RELATIF"
        fi
    fi
done < <(find "$RACINE" -mindepth 1 -type d)
COMPTEUR_FICHIERS_RACINE=0
EXEMPLE_FICHIER_RACINE=""
while read -r FICHIER; do
    NOM_FICHIER="$(basename "$FICHIER")"
    if [[ "$NOM_FICHIER" == "configuration.php" ]]; then
        continue
    fi
    EST_OFFICIEL=0
    for FICHIER_OFFICIEL in "${FICHIERS_OFFICIELS_RACINE[@]}"; do
        if [[ "$NOM_FICHIER" == "$FICHIER_OFFICIEL" ]]; then
            EST_OFFICIEL=1
        fi
    done
    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        chmod 444 "$FICHIER"
        journaliser "[PROTÉGÉ - 444] $NOM_FICHIER"
    else
        echo "[SERA PROTÉGÉ - 444] $NOM_FICHIER"
    fi
    COMPTEUR_FICHIERS_RACINE=$((COMPTEUR_FICHIERS_RACINE + 1))
    if [[ "$EST_OFFICIEL" -eq 1 ]]; then
        EXEMPLE_FICHIER_RACINE="$NOM_FICHIER"
    else
        journaliser "[ATTENTION - HORS LISTE OFFICIELLE, PROTÉGÉ QUAND MÊME] $NOM_FICHIER"
    fi
done < <(find "$RACINE" -maxdepth 1 -type f)
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    chmod 444 "$RACINE/configuration.php" 2>/dev/null && journaliser "[PROTÉGÉ - 444] configuration.php" || journaliser "[IGNORÉ - INTROUVABLE] configuration.php"
else
    echo "[SERA PROTÉGÉ - 444] configuration.php"
fi
echo "=== RÉSUMÉ ==="
echo "Répertoires passés en 555 : $COMPTEUR_REPERTOIRES"
echo "Fichiers dans ces répertoires passés en 444 : $COMPTEUR_FICHIERS"
echo "Exemple répertoire officiel protégé : $EXEMPLE_REPERTOIRE"
echo "Exemple répertoire hors structure protégé : $EXEMPLE_REPERTOIRE_HORS_STRUCTURE"
echo "Fichiers racine passés en 444 : $COMPTEUR_FICHIERS_RACINE"
echo "Exemple fichier racine officiel : $EXEMPLE_FICHIER_RACINE"
echo "configuration.php passé en 444"
if [[ "$MODE_EXECUTION" == "oui" ]]; then
    echo "Journal : $JOURNAL"
else
    echo "Aucune modification effectuée. Relancez avec --executer pour appliquer."
fi
'''

def genererScriptSSHChmod(cheminSortie, nomJournal):
    # GÉNÈRE LE SCRIPT BASH DE RESTRICTION CHMOD - VOIR COMMENTAIRE DE GABARIT_SCRIPT_CHMOD CI-DESSUS POUR LE DÉTAIL
    titreLot = 'structure Joomla'
    lignesMotifs = '\n'.join('    "' + m + '"' for m in MOTIFS_VERROUILLAGE_JOOMLA)
    lignesOfficiels = '\n'.join('    "' + r + '"' for r in REPERTOIRES_OFFICIELS_JOOMLA)
    lignesFichiersOfficiels = '\n'.join('    "' + f + '"' for f in FICHIERS_OFFICIELS_RACINE_JOOMLA)
    gabarit = GABARIT_SCRIPT_CHMOD.replace('__DATE_GENERATION__', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    gabarit = gabarit.replace('__CHEMIN_SITE__', CHEMIN_SITE_DISTANT)
    gabarit = gabarit.replace('__NOM_JOURNAL__', nomJournal)
    gabarit = gabarit.replace('__TITRE_LOT__', titreLot)
    gabarit = gabarit.replace('__MOTIFS_VERROUILLAGE__', '\n' + lignesMotifs + '\n')
    gabarit = gabarit.replace('__REPERTOIRES_OFFICIELS__', '\n' + lignesOfficiels + '\n')
    gabarit = gabarit.replace('__FICHIERS_OFFICIELS_RACINE__', '\n' + lignesFichiersOfficiels + '\n')
    gabarit = gabarit.replace('__NOM_SCRIPT__', cheminSortie.name)
    cheminSortie.parent.mkdir(parents=True, exist_ok=True)
    cheminSortie.write_text(gabarit, encoding='utf-8', newline='\n')
    print(colored('Script SSH de restriction CHMOD généré : ' + str(cheminSortie), 'green'))

def annoncerRappel(lignesRappels, message, couleur=None):
    # AFFICHE UN RAPPEL/ALERTE EN CONSOLE (AVEC COULEUR) ET EN GARDE UNE VERSION TEXTE BRUTE (SANS CODE COULEUR ANSI) DANS
    # lignesRappels POUR QU'IL SOIT AUSSI SAUVEGARDÉ DANS LE RAPPORT TEXTE : LA CONSOLE RESTE CONCISE (INCHANGÉE), LE
    # RAPPORT DEVIENT LE SEUL ENDROIT OÙ TOUT EST CONSERVÉ DURABLEMENT, MÊME UNE FOIS LA CONSOLE FERMÉE
    if couleur:
        print(colored(message, couleur))
    else:
        print(message)
    lignesRappels.append(message)

# CARACTÈRES DE CONTRÔLE INTERDITS PAR LE FORMAT XLSX (DÉFINITION MAISON, INDÉPENDANTE DE L'EMPLACEMENT
# INTERNE DE CETTE CONSTANTE DANS OPENPYXL, QUI A VARIÉ SELON LES VERSIONS DE LA LIBRAIRIE)
MOTIF_CARACTERES_ILLEGAUX_EXCEL = re.compile(r'[\000-\010]|[\013-\014]|[\016-\037]')

def nettoyerPourExcel(valeur):
    # SUPPRIME LES CARACTÈRES DE CONTRÔLE INTERDITS PAR LE FORMAT XLSX (EX : BINAIRE BRUT CAPTÉ DANS UNE LIGNE SUSPECTE
    # D'UN FICHIER CORROMPU/NON-TEXTE), POUR NE JAMAIS FAIRE ÉCHOUER L'EXPORT SUR UNE SEULE VALEUR PROBLÉMATIQUE
    if isinstance(valeur, str) and MOTIF_CARACTERES_ILLEGAUX_EXCEL.search(valeur):
        return MOTIF_CARACTERES_ILLEGAUX_EXCEL.sub('', valeur)
    return valeur

def enregistrerRapportExcel(cheminSortie, lignes):
    # ENREGISTRE LES RÉSULTATS DANS UN CLASSEUR EXCEL VIA LA FONCTION PARTAGÉE exporterExcelMisEnForme (modules/fonctions_generiques.py) :
    # MÊME MISE EN FORME STANDARD SUR LES 3 OUTILS ET LES SCRIPTS _1_AnalyserBdd*.py (ENTÊTE FIGÉ, GRAS, FOND GRIS, CENTRÉ,
    # LARGEUR DE COLONNE AJUSTÉE). LE NETTOYAGE DES CARACTÈRES DE CONTRÔLE ET LE TRI RESTENT FAITS ICI, SPÉCIFIQUES À CE RAPPORT
    entetes, donnees = lignes[0], lignes[1:]
    donnees = [tuple(nettoyerPourExcel(valeur) for valeur in ligne) for ligne in donnees]
    donnees.sort(key=lambda ligne: tuple(str(valeur) for valeur in ligne))
    df = pd.DataFrame(donnees, columns=entetes)
    exporterExcelMisEnForme(cheminSortie, {'Analyse piratage': df})

# SUPPRIME UN DOSSIER DE SORTIE S'IL NE CONTIENT AUCUN FICHIER, MÊME S'IL CONTIENT DES SOUS-DOSSIERS VIDES.
def supprimerDossierSiSansFichier(chemin):
    if not chemin.exists() or any(element.is_file() for element in chemin.rglob('*')):
        return False
    derniereErreur = None
    for tentative in range(NB_TENTATIVES_LECTURE_FICHIER):
        try:
            shutil.rmtree(chemin, onerror=gererErreurSuppressionLectureSeule)
            if not chemin.exists():
                return True
        except Exception as erreur:
            derniereErreur = erreur
        if tentative < NB_TENTATIVES_LECTURE_FICHIER - 1:
            time.sleep(DELAI_ENTRE_TENTATIVES_LECTURE_FICHIER)
    if chemin.exists():
        detail = ' (' + str(derniereErreur) + ')' if derniereErreur else ''
        print(colored('ATTENTION : impossible de supprimer le dossier suspect vide ' + str(chemin) + detail + '.', 'red'))
        return False
    return True


# GÉNÈRE LE CLASSEUR DE VALIDATION MANUELLE ET LES COMMANDES DE BLANCHIMENT.
def genererGestionFichiersSuspects():
    lignes = []
    if cheminDossierSuspectsArborescence.exists():
        for fichier in sorted(cheminDossierSuspectsArborescence.rglob('*')):
            if not fichier.is_file():
                continue
            relatif = fichier.relative_to(cheminDossierSuspectsArborescence)
            destination = cheminDossierBlanchis / relatif
            commande = commandeBlanchimentFichier(fichier, destination)
            lignes.append((relatif.as_posix(), str(destination), commande))

    if not lignes:
        cheminGestionFichiersSuspects.unlink(missing_ok=True)
        return 0

    df = pd.DataFrame(lignes, columns=('Fichier suspect', 'Chemin destination blanchiment', 'Commande blanchiment'))
    exporterExcelMisEnForme(cheminGestionFichiersSuspects, {'Gestion blanchiment': df})
    return len(lignes)

# GESTIONNAIRE D'ERREUR POUR shutil.rmtree : RETIRE L'ATTRIBUT LECTURE SEULE DU FICHIER/DOSSIER EN CAUSE PUIS RETENTE
# L'OPÉRATION QUI A ÉCHOUÉ (PAS TOUT L'ARBRE). CAUSE CONNUE ET FRÉQUENTE D'ÉCHEC DE SUPPRESSION SOUS WINDOWS,
# INDÉPENDANTE D'UN ÉVENTUEL VERROU OneDrive/ANTIVIRUS : UN FICHIER MARQUÉ LECTURE SEULE (PAR EXPLORATEUR, UN OUTIL
# TIERS, OU LA COPIE ELLE-MÊME SELON LE SYSTÈME DE FICHIERS SOURCE) FAIT ÉCHOUER shutil.rmtree AVEC [WinError 5]
def gererErreurSuppressionLectureSeule(fonction, chemin, exc_info):
    try:
        os.chmod(chemin, stat.S_IWRITE)
        fonction(chemin)
    except Exception:
        raise



# SUPPRIME ROBUSTEMENT UN FICHIER OU UN DOSSIER DE SORTIE ET VÉRIFIE SA DISPARITION RÉELLE. PORTÉE DEPUIS LIMESURVEY ET
# OWNCLOUD : L'ANCIENNE VERSION JOOMLA SE FIAIT À L'ABSENCE D'EXCEPTION, OR shutil.rmtree PEUT « RÉUSSIR » SANS TOUT
# SUPPRIMER, ET UN FICHIER EN LECTURE SEULE ÉCHOUAIT À unlink() SANS QUE L'ATTRIBUT SOIT RETIRÉ. RENVOIE False SI LE
# CHEMIN EXISTE ENCORE APRÈS TOUTES LES TENTATIVES
def supprimerSortieRobuste(chemin):
    return SupprimerSortie(chemin, cheminDossierBlanchis)


FORCER_REINDEXATION_SAINE = False


def validerRepertoires():
    """Valider les entrées avant toute suppression, création ou indexation."""
    for nom, valeur in (
        ('ZONE_FANTOME', ZONE_FANTOME),
        ('REPERTOIRE_SITE_PIRATE', REPERTOIRE_SITE_PIRATE),
        ('REPERTOIRE_SITE_SAIN', REPERTOIRE_SITE_SAIN),
        ('REPERTOIRE_BLANCHIS', REPERTOIRE_BLANCHIS),
    ):
        if not str(valeur).strip():
            raise ValueError(nom + ' est vide dans ScanJoomla_Config.py.')
    if not cheminSain.is_dir():
        raise ValueError('REPERTOIRE_SITE_SAIN introuvable ou non répertoire : ' + str(cheminSain))
    entrees = list(cheminSain.iterdir())
    if len(entrees) == 1:
        entree = entrees[0]
        if entree.is_dir():
            raise ValueError('REPERTOIRE_SITE_SAIN contient un seul dossier : ' + str(entree)
                             + '. Indiquez la racine de l’arborescence Joomla décompressée.')
        extensionsArchives = {'.zip', '.tar', '.gz', '.tgz', '.bz2', '.tbz', '.tbz2', '.xz', '.txz', '.7z', '.rar', '.zst'}
        with entree.open('rb') as fichier:
            signature = fichier.read(8)
        if entree.suffix.lower() in extensionsArchives or signature.startswith((b'PK\x03\x04', b'PK\x05\x06', b'\x1f\x8b', b'7z\xbc\xaf\x27\x1c', b'Rar!', b'BZh', b'\xfd7zXZ\x00')):
            raise ValueError('REPERTOIRE_SITE_SAIN contient une seule archive : ' + str(entree)
                             + '. Décompressez-la et indiquez la racine de l’arborescence Joomla.')
    # Un arbre de dossiers vides ne constitue pas une référence. Le dossier
    # installation sera retiré comme dans le script original : il ne suffit pas.
    if not any(fichier.is_file() and fichier.relative_to(cheminSain).parts[0] != 'installation'
               for fichier in cheminSain.rglob('*')):
        raise ValueError('REPERTOIRE_SITE_SAIN est vide (aucun fichier de référence exploitable) : ' + str(cheminSain))
    if not cheminTravail.is_dir():
        raise ValueError('ZONE_FANTOME introuvable : ' + str(cheminTravail))
    if not cheminPirate.is_dir():
        raise ValueError('REPERTOIRE_SITE_PIRATE introuvable : ' + str(cheminPirate))
    if cheminDossierBlanchis.exists() and not cheminDossierBlanchis.is_dir():
        raise ValueError('REPERTOIRE_BLANCHIS doit être un répertoire.')
    repertoires = (cheminSain, cheminPirate, cheminDossierBlanchis, cheminRacineAnalyse.resolve())
    for index, premier in enumerate(repertoires):
        for second in repertoires[index + 1:]:
            if premier.is_relative_to(second) or second.is_relative_to(premier):
                raise ValueError('Les répertoires sain, piraté, blanchis et analyse doivent être distincts et non imbriqués.')
    valider_destination(cheminRacineAnalyse, cheminRacinePiratage, cheminTravail)
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', domainSource):
        raise ValueError('DOMAINE_SITE doit contenir un domaine sans protocole, chemin ni espace.')






def analyser():
    validerRepertoires()
    cheminRacinePiratage.mkdir(parents=True, exist_ok=True)
    for Extension in ('.json', '.xlsx'):
        AncienComplement = cheminRacinePiratage / '_Pour IOC' / ('Analyse complémentaire - joomla' + Extension)
        if not SupprimerSortie(AncienComplement, cheminDossierBlanchis):
            raise OSError('Ancien rapport complémentaire verrouillé')
    # LANCE L'ANALYSE, GÉNÈRE LE RAPPORT (TEXTE + EXCEL) PUIS LES SCRIPTS DE NETTOYAGE SSH
    erreur = False
    for nom, chemin in (('cheminSain', cheminSain), ('cheminPirate', cheminPirate)):
        if not chemin.exists():
            print(colored('ERREUR : ' + nom + ' introuvable : ' + str(chemin), 'red'))
            if chemin.parent.exists():
                print('Contenu réel de ' + str(chemin.parent) + ' :')
                for element in sorted(chemin.parent.iterdir()):
                    print('  - ' + element.name)
            else:
                print(colored('Le dossier parent ' + str(chemin.parent) + ' n\'existe pas non plus.', 'red'))
            erreur = True
    if erreur:
        return
    debutTotal = time.perf_counter()

    # SUPPRESSION EN DÉBUT DE SCRIPT (PAS À LEUR POINT DE GÉNÉRATION HABITUEL PLUS LOIN) DES SORTIES DE LA PRÉCÉDENTE
    # EXÉCUTION : LES 3 RAPPORTS, LA LISTE DES FICHIERS À RESTAURER, LES 3 SCRIPTS SSH ET LES 2 DOSSIERS DE FICHIERS
    # SUSPECTS. SI LE SCRIPT S'INTERROMPT EN COURS DE ROUTE, CES ÉLÉMENTS RESTENT ABSENTS PLUTÔT QUE DE MÉLANGER DES
    # RÉSULTATS D'EXÉCUTIONS DIFFÉRENTES - ON SAIT IMMÉDIATEMENT, À LEUR ABSENCE, QUE L'ANALYSE N'EST PAS ALLÉE À SON
    # TERME. cheminListeARestaurer EST DÉSORMAIS ICI AUSSI (AUPARAVANT SEULEMENT ÉCRASÉ PLUS LOIN S'IL Y AVAIT DES
    # FICHIERS MODIFIÉS : UNE LISTE OBSOLÈTE D'UNE EXÉCUTION PRÉCÉDENTE POUVAIT SURVIVRE À TORT SI LA NOUVELLE EXÉCUTION
    # N'EN TROUVE AUCUN). cheminDossierBlanchis N'EST JAMAIS TOUCHÉ ICI NI AILLEURS (BLANCHIMENT MANUEL PERSISTANT D'UNE
    # EXÉCUTION À L'AUTRE), NI cheminCacheSain (CACHE DE LA RÉFÉRENCE, RÉUTILISÉ POUR ACCÉLÉRER LES EXÉCUTIONS SUIVANTES).
# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
    for cheminSortie in (cheminRapport, cheminRapportComplet, cheminRapportExcel, cheminGestionFichiersSuspects, cheminListeARestaurer, cheminScriptSSH, cheminScriptSSHHtaccess, cheminScriptSSHChmod):
        if not supprimerSortieRobuste(cheminSortie):
            raise OSError('Ancienne sortie inaccessible : ' + str(cheminSortie))
    # UN DOSSIER DE SORTIE QUI NE PEUT PAS ÊTRE VIDÉ ARRÊTE L'ANALYSE : CONTINUER MÉLANGERAIT LES FICHIERS SUSPECTS DE DEUX
    # EXÉCUTIONS DIFFÉRENTES DANS LE MÊME DOSSIER, SANS MOYEN DE LES DISTINGUER. L'ANCIENNE VERSION JOOMLA CONTINUAIT
    # MALGRÉ L'ÉCHEC ; LIMESURVEY ET OWNCLOUD S'ARRÊTAIENT DÉJÀ
    for cheminDossier in (cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul):
        if not supprimerSortieRobuste(cheminDossier):
            print(colored("ERREUR : impossible de nettoyer le dossier de sortie précédent " + str(cheminDossier) + " ; l'analyse est arrêtée pour éviter de mélanger des résultats de deux exécutions. Fermez tout programme qui l'utilise (Explorateur, éditeur, antivirus) puis relancez.", 'red'))
            return

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
    # SA PRÉSENCE NE PROUVE DONC PAS LE MODE DE L’EXÉCUTION COURANTE.
    statistiquesCachePirate['refus'] = {}
    cachePirateCharge.clear()
    cachePirateNouveau.clear()
    statistiquesCachePirate.update({'rencontres': 0, 'reprises': 0, 'recalculees': 0, 'sauvegardes': 0})
    # SUPPRESSION PHYSIQUE D'UN ÉVENTUEL RÉPERTOIRE 'installation' DANS LA RÉFÉRENCE SAINE : SANS INTÉRÊT ICI
    # ET GÊNANT POUR LA SUITE (JOOMLA REFUSE DE FONCTIONNER TANT QU'IL EST PRÉSENT SUR UN SITE INSTALLÉ)
    cheminInstallationSain = cheminSain / 'installation'
    if cheminInstallationSain.exists():
        shutil.rmtree(cheminInstallationSain)
        print(colored('Répertoire \'installation\' supprimé de la référence saine : ' + str(cheminInstallationSain), 'yellow'))

    print(colored('\n*** CACHE ACTIF : reprise pour le même répertoire source si identité locale, taille, dates et signature rapide sont inchangées. Supprimez le cache pour forcer un recalcul complet après une nouvelle capture. Le contrôle rapide reste partiel. ***', 'yellow', attrs=['bold']))
    cachePirateCharge.update(chargerCacheEmpreintes(cheminCachePirate))
    if cachePirateCharge:
        print(colored(str(len(cachePirateCharge)) + ' empreinte(s) chargée(s) depuis ' + str(cheminCachePirate), 'yellow'))

    print(colored('\nIndexation du site sain en cours...', 'blue'))
    fichiersSains, repertoiresSains, dureeIndexation = indexerArborescence(cheminSain, 'Site sain', cheminCacheSain, FORCER_REINDEXATION_SAINE)

    # CHARGEMENT DU BLANCHIMENT MANUEL : TOUT FICHIER DONT L'EMPREINTE SHA256 CORRESPOND À UN FICHIER PRÉSENT DANS
    # cheminDossierBlanchis (À N'IMPORTE QUEL EMPLACEMENT DANS CE DOSSIER) SERA IGNORÉ PLUS LOIN, QUEL QUE SOIT SON STATUT
    empreintesBlanchies = chargerEmpreintesBlanchies(cheminDossierBlanchis)
    if empreintesBlanchies:
        print(colored(str(len(empreintesBlanchies)) + ' empreinte(s) de fichier(s) blanchi(s) chargée(s) depuis ' + str(cheminDossierBlanchis), 'blue'))
    compteurBlanchis = 0

    # ÉTAT PARTAGÉ POUR copierFichiersSuspects (VOIR SA DÉFINITION PLUS HAUT) : PERMET DE L'APPELER PLUSIEURS FOIS SANS
    # PERDRE CE QUI A DÉJÀ ÉTÉ COPIÉ NI RÉINITIALISER L'HISTORIQUE DES DOUBLONS
    etatCopieSuspects = {}

    print(colored('\nAnalyse du site piraté en cours...', 'blue'))
    fichiersLongueurSeule = set()
    fichiersPirates, fichiersAjoutes, fichiersModifies, fichiersModifiesSuspects, repertoiresAjoutes, fichiersExclusSuspects, fichiersIllisibles, fichiersAjoutesNonSuspects, fichiersHtaccessACorriger = {}, [], [], [], [], [], [], [], []
    repertoiresPirates = set()
    # TOUT FICHIER AVEC AU MOINS UNE ALERTE DÉTECTÉ VIA scannerRepertoireExclu (RÉPERTOIRES
    # EXCLUS), MÊME UN SEUL SIGNAL FAIBLE (EX. NOM DE FICHIER ALÉATOIRE SEUL) : NE PILOTE AUCUNE QUARANTAINE AUTOMATIQUE,
    # SERT UNIQUEMENT À DÉCIDER QUELS FICHIERS SONT COPIÉS DANS LES DOSSIERS DE FICHIERS SUSPECTS POUR RELECTURE MANUELLE
    fichiersAlertesPourRevue = []
    resumePrioritaire = []
    lignesExcel = [('Type', 'Catégorie', 'Chemin', 'Détail')]
    lignesEntete = ["RAPPORT D'ANALYSE - " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Site sain : ' + str(cheminSain), 'Site pirate : ' + str(cheminPirate), 'Répertoires exclus de la comparaison à la racine du site : ' + ', '.join(REPERTOIRES_EXCLUS_RACINE), 'Répertoires exclus de la comparaison à la racine d\'administrator : ' + ', '.join(REPERTOIRES_EXCLUS_ADMINISTRATOR), 'Fichiers racine exclus de la comparaison mais scannés : ' + ', '.join(FICHIERS_EXCLUS_RACINE)]
    lignesCorps = ['=== ÉLÉMENTS DÉTECTÉS ===']
    # INDICES (DANS lignesCorps) DES LIGNES "[FICHIER MODIFIÉ]" SANS AUCUNE ALERTE : SEUL CAS OÙ UNE ENTRÉE EST AJOUTÉE À
    # lignesCorps SANS ÊTRE INTRINSÈQUEMENT SUSPECTE (UN FICHIER CORE MODIFIÉ EST TOUJOURS DÉTAILLÉ, MOTIF SUSPECT OU
    # NON - VOIR PLUS BAS). EXCLUES DU RAPPORT "SUSPECT UNIQUEMENT" (cheminRapport), CONSERVÉES DANS LE RAPPORT COMPLET
    # (cheminRapportComplet). TOUTES LES AUTRES ENTRÉES DE lignesCorps SONT DÉJÀ INTRINSÈQUEMENT SUSPECTES (RÉPERTOIRE
    # CLANDESTIN, MOTIF SUSPECT, FICHIER DUPLIQUÉ...) ET RESTENT DONC DANS LES DEUX RAPPORTS SANS FILTRAGE
    indicesModifiesSansAlerte = set()
    compteur = 0
    debutAnalyse = time.perf_counter()
    repertoiresExclusPresents = []
    for dossierCourant, sousDossiers, nomsFichiers in os.walk(cheminPirate):
        cheminDossier = Path(dossierCourant)
        if cheminDossier == cheminPirate:
            repertoiresExclusPresents.extend(d for d in sousDossiers if d in REPERTOIRES_EXCLUS_RACINE)
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS_RACINE]
        elif cheminDossier == cheminPirate / 'administrator':
            repertoiresExclusPresents.extend('administrator/' + d for d in sousDossiers if d in REPERTOIRES_EXCLUS_ADMINISTRATOR)
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS_ADMINISTRATOR]

        for nom in sousDossiers:
            compteur += 1
            if compteur % FREQUENCE_COPIE_SUSPECTS == 0:
                fichiersACopierSoFar = sorted(set(fichiersAjoutes) | set(fichiersModifiesSuspects) | set(fichiersHtaccessACorriger))
                copierFichiersSuspects(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, fichiersACopierSoFar, [], etatCopieSuspects)
            if compteur % 2000 == 0:
                print('... ' + str(compteur) + ' éléments analysés (' + formaterDuree(time.perf_counter() - debutAnalyse) + ' écoulées)')
            relatif = (cheminDossier / nom).relative_to(cheminPirate).as_posix()
            repertoiresPirates.add(relatif)
            if relatif not in repertoiresSains:
                # SIGNALEMENT DIFFÉRÉ : ON NE SAIT PAS ENCORE SI CE RÉPERTOIRE CONTIENT UN FICHIER SUSPECT (SES FICHIERS
                # NE SONT ANALYSÉS QUE PLUS LOIN DANS LE PARCOURS) - VOIR LE FILTRAGE APRÈS LA BOUCLE PRINCIPALE
                repertoiresAjoutes.append(relatif)
        for nom in nomsFichiers:
            compteur += 1
            if compteur % FREQUENCE_COPIE_SUSPECTS == 0:
                fichiersACopierSoFar = sorted(set(fichiersAjoutes) | set(fichiersModifiesSuspects) | set(fichiersHtaccessACorriger))
                copierFichiersSuspects(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, fichiersACopierSoFar, [], etatCopieSuspects)
            if compteur % 2000 == 0:
                print('... ' + str(compteur) + ' éléments analysés (' + formaterDuree(time.perf_counter() - debutAnalyse) + ' écoulées)')
            chemin = cheminDossier / nom
            relatif = chemin.relative_to(cheminPirate).as_posix()
            try:
                empreinte = empreinteFichierPirateAvecRetentative(chemin, relatif)
            except Exception as erreur:
                fichiersPirates[relatif] = 'ILLISIBLE'
                fichiersIllisibles.append(relatif)
                message = '[FICHIER ILLISIBLE] ' + relatif + ' : ' + str(erreur)
                lignesCorps.append(message)
                lignesExcel.append(('ILLISIBLE', '', relatif, str(erreur)))
                resumePrioritaire.append((1, message))
                print(colored(message, 'magenta'))
                continue
            fichiersPirates[relatif] = empreinte
            if empreinte in empreintesBlanchies:
                # FICHIER BLANCHI MANUELLEMENT : IGNORÉ COMPLÈTEMENT, QUEL QUE SOIT SON STATUT (AJOUTÉ/MODIFIÉ) - AUCUNE
                # ALERTE, ABSENT DES DEUX RAPPORTS ET DE TOUT SCRIPT SSH. SEUL fichiersPirates EST RENSEIGNÉ CI-DESSUS
                # (NÉCESSAIRE POUR NE PAS LE COMPTER À TORT DANS LES FICHIERS MANQUANTS EN FIN D'ANALYSE)
                compteurBlanchis += 1
                continue
            statut, cible = None, None
            if relatif in FICHIERS_EXCLUS_RACINE:
                pass
            elif relatif not in fichiersSains:
                statut, cible = 'AJOUTÉ', fichiersAjoutes
            elif fichiersSains[relatif] != empreinte:
                statut, cible = 'MODIFIÉ', fichiersModifies
            lignesAlertes, categoriesAlertes = [], []
            if statut or relatif in FICHIERS_EXCLUS_RACINE:
                # AJOUT DU CAS SANS EXTENSION AVEC SHEBANG PHP (SCRIPTS bin/ COMPOSER, EX. generate-defuse-key) : SANS QUOI LA
                # BALISE <?php QUI SUIT EST SIGNALÉE À TORT COMME UNE BALISE PHP CACHÉE DANS UN FICHIER "NON-CODE"
                extensionCode = chemin.suffix.lower() in extensionsAInspecter or chemin.name == '.htaccess' or chemin.name.lower() in NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES or (chemin.suffix == '' and possedeShebangPhp(chemin))
                try:
                    taille = chemin.stat().st_size
                except Exception:
                    taille = 0
                if extensionCode or taille <= TAILLE_MAX_SCAN_OCTETS:
                    # POUR UN FICHIER MODIFIÉ, ON NE RECHERCHE LES MOTIFS BACKDOOR/CHAINE SUSPECTE QUE DANS LES LIGNES
                    # RÉELLEMENT AJOUTÉES OU MODIFIÉES PAR RAPPORT AU FICHIER SAIN (ÉVITE LES FAUX POSITIFS SUR DU CODE
                    # VENDOR INCHANGÉ, EX : exec() DE REGEXP JS, assert() INTERNE À UNE LIBRAIRIE) ; None SI LE DIFF ÉCHOUE
                    # LA DÉTECTION DE LIGNE OBFUSQUÉE S'APPLIQUE AU CODE (extensionCode), SAUF .js (BUNDLE VENDOR MINIFIÉ - EX.
                    # WEBCOMPONENTSJS DU CŒUR JOOMLA, CODEMIRROR/JS-BEAUTIFY DE JCE) ET SAUF vendor/ (BIBLIOTHÈQUE PHP TIERCE -
                    # EX. GROS REGEX/CERTIFICAT BASE64 EN UNE LIGNE CHEZ beberlei/assert, composer/ca-bundle) : DANS LES DEUX
                    # CAS, LA LIGNE TRÈS LONGUE EST NORMALE ET SANS RAPPORT AVEC UNE OBFUSCATION - LES AUTRES MOTIFS RESTENT
                    # RECHERCHÉS DANS CES DEUX CAS
                    signalerLignesLonguesIci = extensionCode and chemin.suffix.lower() not in {'.js', '.html', '.htm'} and not estCheminVendor(relatif)
                    lignesAConsiderer = lignesModifieesDiff(chemin, cheminSain / relatif) if statut == 'MODIFIÉ' else None
                    estLangue = estFichierLangueOuTraduction(relatif)
                    motifsChainesExclus = MOTIFS_EXCLUS_FICHIERS_LANGUE if estLangue else None
                    for numeroLigne, motif, ligne, categorie in fusionnerAlertesMemeLigne(neGarderQueDerniereOccurrenceParMotif(analyserContenuFichier(chemin, extensionCode, signalerLignesLongues=signalerLignesLonguesIci, lignesAConsiderer=lignesAConsiderer, motifsChainesExclus=motifsChainesExclus, estFichierLangue=estLangue))):
                        lignesAlertes.append('-> MOTIF SUSPECT [' + categorie + '] ligne ' + str(numeroLigne) + ' [' + motif + '] : ' + ligne)
                        categoriesAlertes.append(categorie)
                        lignesExcel.append(('MOTIF_SUSPECT', categorie, relatif, motif + ' : ' + ligne))
                if possedeExtensionDoubleSuspecte(chemin):
                    lignesAlertes.append('-> EXTENSION DOUBLE SUSPECTE : ' + chemin.name)
                    categoriesAlertes.append(CATEGORIE_BACKDOOR)
                    lignesExcel.append(('MOTIF_SUSPECT', CATEGORIE_BACKDOOR, relatif, 'EXTENSION DOUBLE SUSPECTE : ' + chemin.name))
                if possedeNomAleatoireSuspect(chemin):
                    lignesAlertes.append('-> NOM DE FICHIER ALÉATOIRE SUSPECT : ' + chemin.name)
                    categoriesAlertes.append(CATEGORIE_CHAINE_SUSPECTE)
                    lignesExcel.append(('MOTIF_SUSPECT', CATEGORIE_CHAINE_SUSPECTE, relatif, 'NOM DE FICHIER ALÉATOIRE SUSPECT : ' + chemin.name))
            # SIGNAL PRIORITAIRE 0 (BACKDOOR) DÈS QU'UN MOTIF DE CETTE CATÉGORIE EST DÉTECTÉ, SINON 1
            if categoriesAlertes and set(categoriesAlertes) == {CATEGORIE_LIGNE_LONGUE}:
                fichiersLongueurSeule.add(relatif)
            prioriteAlertes = min((priorite_categorie(c) for c in categoriesAlertes), default=3)
            if statut:
                message = '[FICHIER ' + statut + '] ' + relatif
                lignesExcel.append((statut, '', relatif, str(len(lignesAlertes)) + ' motif(s) suspect(s)' if lignesAlertes else ''))
                if lignesAlertes and statut == 'MODIFIÉ':
                    fichiersModifiesSuspects.append(relatif)
                if statut == 'MODIFIÉ' or lignesAlertes:
                    # UN FICHIER MODIFIÉ (CORE ALTÉRÉ) EST TOUJOURS DÉTAILLÉ ET PROPOSÉ AU NETTOYAGE, MOTIF SUSPECT OU NON :
                    # C'EST UN SIGNAL FORT EN SOI. UN FICHIER AJOUTÉ (EX. .htaccess/.ini D'EXTENSION LÉGITIME) NE L'EST QUE
                    # S'IL PORTE UN MOTIF SUSPECT : SANS ALERTE, IL EST TROP SOUVENT LÉGITIME POUR MÉRITER LE MOINDRE BRUIT
                    # UN .htaccess AVEC ALERTE PART EN CORRECTION SUR PLACE (fichiersHtaccessACorriger), PAS EN QUARANTAINE,
                    # SAUF LE .htaccess RACINE DU SITE : LUI SEUL PORTE LES RÈGLES DE RÉÉCRITURE SEF DE JOOMLA (PAS UNE SIMPLE
                    # PROTECTION DE RÉPERTOIRE) - L'ÉCRASER AVEC UN "DENY ALL" RENDRAIT TOUT LE SITE INACCESSIBLE (ERREUR 403
                    # GÉNÉRALISÉE) ; IL SUIT DONC LE CIRCUIT NORMAL, AVEC L'ALERTE DÉDIÉE PLUS BAS L'INVITANT À LE RESTAURER
                    # DEPUIS htaccess.txt DE LA RÉFÉRENCE PLUTÔT QUE DE LE CORRIGER AUTOMATIQUEMENT
                    if chemin.name == '.htaccess' and lignesAlertes and relatif != '.htaccess' and relatif not in fichiersLongueurSeule:
                        fichiersHtaccessACorriger.append(relatif)
                    else:
                        cible.append(relatif)
                    if statut == 'MODIFIÉ' and not lignesAlertes:
                        indicesModifiesSansAlerte.add(len(lignesCorps))
                    lignesCorps.append(message)
                    lignesCorps.extend(lignesAlertes)
                if lignesAlertes:
                    print(colored(message, 'red' if statut == 'AJOUTÉ' else 'yellow'))
                    for alerte in lignesAlertes:
                        print(colored(alerte, 'red'))
                    resumePrioritaire.append((prioriteAlertes, message + ' (motif suspect détecté)'))
                elif statut == 'AJOUTÉ':
                    # AUCUN MOTIF SUSPECT : NI IMPRIMÉ EN CONSOLE, NI DÉTAILLÉ DANS LE CORPS DU RAPPORT, NI PROPOSÉ AU
                    # NETTOYAGE SSH - SEULEMENT COMPTABILISÉ ET LISTÉ EN UNE LIGNE PAR FICHIER DANS UNE SECTION DÉDIÉE EN
                    # FIN DE RAPPORT (VOIR PLUS BAS), POUR GARDER UNE TRACE SANS AUCUN BRUIT DANS LE FLUX PRINCIPAL
                    fichiersAjoutesNonSuspects.append(relatif)
            elif lignesAlertes:
                fichiersExclusSuspects.append(relatif)
                message = '[FICHIER RACINE ATTENDU MAIS MOTIF SUSPECT] ' + relatif
                lignesCorps.append(message)
                lignesCorps.extend(lignesAlertes)
                print(colored(message, 'red'))
                for alerte in lignesAlertes:
                    print(colored(alerte, 'red'))
                resumePrioritaire.append((prioriteAlertes, message))
    dureeAnalyse = formaterDuree(time.perf_counter() - debutAnalyse)

    # UN RÉPERTOIRE CLANDESTIN N'EST SIGNALÉ (CONSOLE + RAPPORT + NETTOYAGE SSH) QUE S'IL CONTIENT AU MOINS UN FICHIER
    # AVEC MOTIF SUSPECT CONFIRMÉ : SES FICHIERS SONT ANALYSÉS APRÈS SA DÉTECTION DANS LE PARCOURS, D'OÙ CE FILTRAGE DIFFÉRÉ
    # UNE FOIS fichiersAjoutes CONNU. SANS CELA, UN DOSSIER DE LANGUE/EXTENSION LÉGITIME (EX. administrator/language/es-ES)
    # ÉTAIT SIGNALÉ AU SEUL MOTIF QU'IL N'EST PAS DANS LA RÉFÉRENCE NUE, MÊME QUAND AUCUN DE SES FICHIERS N'EST SUSPECT
    repertoiresAjoutesTous = repertoiresAjoutes
    repertoiresSuspects = sorted(d for d in repertoiresAjoutesTous if any(f == d or f.startswith(d + '/') for f in fichiersAjoutes))
    repertoiresAjoutesNonSuspects = sorted(set(repertoiresAjoutesTous) - set(repertoiresSuspects))
    # PARMI LES RÉPERTOIRES SUSPECTS, UN DOSSIER DE LANGUE (EX. language/fr-FR ABSENT D'UNE RÉFÉRENCE TÉLÉCHARGÉE EN
    # ANGLAIS SEUL) N'EST JAMAIS MIS EN QUARANTAINE EN BLOC MÊME S'IL CONTIENT UN FICHIER SUSPECT : C'EST TRÈS SOUVENT UN
    # VRAI PACK DE TRADUCTION AVEC DES CENTAINES DE FICHIERS LÉGITIMES, DANS LEQUEL UNE BACKDOOR A ÉTÉ CACHÉE POUR SE
    # FONDRE DANS LA MASSE (CAS RÉEL CONFIRMÉ) - SEUL(S) LE(S) FICHIER(S) SUSPECT(S) QU'IL CONTIENT (DÉJÀ DÉTAILLÉ(S)
    # INDIVIDUELLEMENT PLUS HAUT DANS LE RAPPORT) RESTENT PROPOSÉS AU NETTOYAGE SSH, LE DOSSIER LUI-MÊME EST ÉPARGNÉ
    repertoiresAjoutes = sorted(d for d in repertoiresSuspects if not estDossierLanguePotentiellementLegitime(d))
    repertoiresLangueSuspects = sorted(d for d in repertoiresSuspects if estDossierLanguePotentiellementLegitime(d))
    for relatif in repertoiresAjoutes:
        message = '[RÉPERTOIRE ABSENT DE LA RÉFÉRENCE, À VÉRIFIER] ' + relatif
        print(colored(message, 'red'))
        lignesCorps.append(message)
        lignesExcel.append(('REPERTOIRE_A_VERIFIER', '', relatif, 'Aucune quarantaine en bloc'))
        resumePrioritaire.append((1, message))
    for relatif in repertoiresLangueSuspects:
        message = '[DOSSIER DE LANGUE ABSENT DE LA RÉFÉRENCE, CONTENANT UN FICHIER SUSPECT] ' + relatif + " : probablement un vrai pack de traduction - PAS mis en quarantaine en bloc, seul(s) le(s) fichier(s) suspect(s) qu'il contient (détaillé(s) plus haut) sont proposés au nettoyage. Vérifiez le reste de son contenu manuellement en cas de doute."
        print(colored(message, 'yellow'))
        lignesCorps.append(message)
        lignesExcel.append(('DOSSIER_LANGUE_NON_REFERENCE', '', relatif, ''))
        resumePrioritaire.append((1, message))

    # POINT DE CONTRÔLE : LA BOUCLE PRINCIPALE DE COMPARAISON EST TERMINÉE, LE SCAN DES RÉPERTOIRES
    # EXCLUS (SOUVENT LA PHASE LA PLUS LONGUE SUR UN GROS ARBRE VENDOR) N'A PAS ENCORE COMMENCÉ - VOIR pointDeControle()
    pointDeControle(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, etatCopieSuspects, cheminRapport, cheminRapportComplet, lignesEntete, lignesCorps, indicesModifiesSansAlerte, fichiersAjoutes, fichiersModifiesSuspects, [], [], [])

    # PARMI LES RÉPERTOIRES EXCLUS PRÉSENTS, CEUX DESTINÉS AU VIDAGE (cache, tmp) SERONT DE TOUTE FAÇON INTÉGRALEMENT
    # SUPPRIMÉS PAR LE SCRIPT SSH : LEUR SCAN DE CONTENU EST DONC INUTILE ET NE SERT QU'À GÉNÉRER DU BRUIT (FAUX POSITIFS
    # SUR DES BLOBS JSON/JS DE CACHE LÉGITIMES) DANS LE RAPPORT
    repertoiresAScannerContenu = [d for d in repertoiresExclusPresents if d.rsplit('/', 1)[-1] not in REPERTOIRES_A_VIDER]
    repertoiresNonScannesPourVidage = [d for d in repertoiresExclusPresents if d.rsplit('/', 1)[-1] in REPERTOIRES_A_VIDER]
    fichiersSuspectsAQuarantainer = []
    if repertoiresAScannerContenu:
        lignesCorps.append('')
        lignesCorps.append('=== CONTENU DE ' + ', '.join(repertoiresAScannerContenu) + ' (SCAN DE CODE SUSPECT UNIQUEMENT, SANS COMPARAISON) ===')
        print(colored('\nAnalyse du contenu de ' + ', '.join(repertoiresAScannerContenu) + ' (scan de code suspect uniquement)...', 'blue'))
        for nomExclu in repertoiresAScannerContenu:
            _, compteurBlanchisIci = scannerRepertoireExclu(cheminPirate / nomExclu, cheminPirate, lignesCorps, resumePrioritaire, lignesExcel, fichiersSuspectsAQuarantainer, fichiersHtaccessACorriger, empreintesBlanchies, fichiersAlertesPourRevue, etatCopieSuspects, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul)
            compteurBlanchis += compteurBlanchisIci
            # POINT DE CONTRÔLE APRÈS CHAQUE RÉPERTOIRE EXCLU SCANNÉ (PAS SEULEMENT UNE FOIS TOUS SCANNÉS) : SUR PLUSIEURS
            # RÉPERTOIRES, LES RAPPORTS/DOSSIERS SUSPECTS REFLÈTENT LA PROGRESSION AU FUR ET À MESURE, PAS SEULEMENT À LA FIN
            pointDeControle(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, etatCopieSuspects, cheminRapport, cheminRapportComplet, lignesEntete, lignesCorps, indicesModifiesSansAlerte, fichiersAjoutes, fichiersModifiesSuspects, fichiersSuspectsAQuarantainer, fichiersHtaccessACorriger, fichiersAlertesPourRevue)
    if repertoiresNonScannesPourVidage:
        messageNonScannes = 'Contenu de ' + ', '.join(repertoiresNonScannesPourVidage) + ' non scanné : intégralement vidé par le script SSH (voir REPERTOIRES_A_VIDER), le scan de son contenu est donc inutile.'
        lignesCorps.append('')
        lignesCorps.append(messageNonScannes)
        print(colored(messageNonScannes, 'blue'))


# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
    # ET RÉPERTOIRES EXCLUS) : LE CACHE EST RECONSTRUIT INTÉGRALEMENT À CHAQUE EXÉCUTION, LES ENTRÉES DE FICHIERS
    # DISPARUS DU SITE NE S'Y ACCUMULENT DONC PAS
    enregistrerCacheEmpreintes(cheminCachePirate, cachePirateNouveau)
    print('Refus du cache par motif : ' + str(statistiquesCachePirate.get('refus', {})))
    totalCache = statistiquesCachePirate['rencontres']
    tauxCache = round(statistiquesCachePirate['reprises'] * 100 / totalCache, 1) if totalCache else 0.0
    print(colored('\nCache de calcul : cache d\'empreintes du site piraté enregistré (' + str(len(cachePirateNouveau)) + ' fichier(s)) : ' + str(cheminCachePirate), 'yellow'))
    print(colored('Cache pirate : ' + str(statistiquesCachePirate['reprises']) + ' SHA256 repris, ' + str(statistiquesCachePirate['recalculees']) + ' recalculés, taux de réutilisation ' + str(tauxCache) + ' %, ' + str(statistiquesCachePirate['sauvegardes']) + ' sauvegarde(s) intermédiaire(s).', 'yellow'))

    # CORRÉLATION PAR EMPREINTE : UN FICHIER AU CONTENU STRICTEMENT IDENTIQUE À UN FICHIER DÉJÀ CONFIRMÉ SUSPECT AILLEURS
    # SUR LE SITE EST LUI AUSSI SIGNALÉ, MÊME S'IL N'A DÉCLENCHÉ AUCUN MOTIF TEXTUEL DE SON CÔTÉ (CAS RÉEL CONFIRMÉ :
    # LAhoHaHedE.php ET JlxEfjB.php OCTET POUR OCTET IDENTIQUES, DANS DEUX DOSSIERS DIFFÉRENTS - UN ATTAQUANT RÉUTILISE
    # SOUVENT LA MÊME CHARGE UTILE À PLUSIEURS ENDROITS POUR LA REDONDANCE)
    # DOIT S'EXÉCUTER AVANT LA CONSTRUCTION DU RAPPORT TEXTE (lignesRapport/rapport = ... PLUS BAS) : SINON SES AJOUTS À
    # lignesCorps ARRIVENT APRÈS QUE LE RAPPORT AIT DÉJÀ ÉTÉ ASSEMBLÉ ET ÉCRIT SUR DISQUE, ET N'Y APPARAISSENT JAMAIS
    # (BUG RÉEL CONFIRMÉ ET CORRIGÉ : LE RÉSULTAT S'AFFICHAIT EN CONSOLE ET DANS L'EXCEL, MAIS PAS DANS LE .txt)
    fichiersSuspectsConfirmes = (set(fichiersAjoutes) | set(fichiersModifiesSuspects) | set(fichiersSuspectsAQuarantainer) | set(fichiersHtaccessACorriger) | set(fichiersExclusSuspects)) - fichiersLongueurSeule
    fichiersDupliquesSuspects = detecterFichiersDupliquesSuspects(fichiersPirates, fichiersSuspectsConfirmes, cheminPirate)
    if fichiersDupliquesSuspects:
        print(colored('\n=== FICHIER(S) DUPLIQUÉ(S) : MÊME CONTENU (SHA256) QU\'UN FICHIER DÉJÀ CONFIRMÉ SUSPECT AILLEURS SUR CE SITE ===', 'red'))
        for relatif in fichiersDupliquesSuspects:
            message = '[FICHIER DUPLIQUÉ SUSPECT] ' + relatif + " : contenu identique à un autre fichier déjà signalé suspect ailleurs sur ce site"
            print(colored(message, 'red'))
            lignesCorps.append(message)
            lignesExcel.append(('FICHIER_DUPLIQUE_SUSPECT', CATEGORIE_BACKDOOR, relatif, 'Contenu identique à un fichier confirmé suspect ailleurs'))
            resumePrioritaire.append((0, message))

    fichiersManquants = sorted(set(fichiersSains) - set(fichiersPirates))
    for relatif in fichiersManquants:
        lignesExcel.append(('MANQUANT', '', relatif, ''))

    lignesFin = ['', '=== FICHIERS MANQUANTS (' + str(len(fichiersManquants)) + ') ===']
    lignesFin.extend(fichiersManquants or ['Aucun'])
    lignesFin.append('')
    lignesFin.append('=== FICHIERS ILLISIBLES (' + str(len(fichiersIllisibles)) + ') ===')
    lignesFin.extend(fichiersIllisibles or ['Aucun'])
    lignesFin.append('')
    # "FICHIERS AJOUTÉS SANS MOTIF SUSPECT" : SIMPLE LISTE DE TRAÇABILITÉ, PAS UNE ALERTE - EXCLUE DU RAPPORT RÉDUIT
    # (VOIR indicesFinExclusReduit PLUS BAS), CONSERVÉE DANS LE RAPPORT COMPLET
    indexDebutBlocSansMotif = len(lignesFin)
    lignesFin.append('=== FICHIERS AJOUTÉS SANS MOTIF SUSPECT (' + str(len(fichiersAjoutesNonSuspects)) + ') ===')
    lignesFin.append("PROBABLEMENT DES EXTENSIONS/COMPOSANTS TIERS LÉGITIMEMENT INSTALLÉS (ABSENTS DE LA RÉFÉRENCE NUE) : NI IMPRIMÉS EN CONSOLE NI PROPOSÉS AU NETTOYAGE SSH, SIMPLEMENT LISTÉS ICI POUR TRAÇABILITÉ - À VÉRIFIER MANUELLEMENT SI CE VOLUME PARAÎT ANORMAL")
    lignesFin.extend(sorted(fichiersAjoutesNonSuspects) or ['Aucun'])
    indicesFinExclusReduit = set(range(indexDebutBlocSansMotif, len(lignesFin)))
    lignesFin.append('')
    lignesFin.append('=== RÉPERTOIRES ABSENTS DE LA RÉFÉRENCE SANS FICHIER SUSPECT (' + str(len(repertoiresAjoutesNonSuspects)) + ') ===')
    lignesFin.append("MÊME PRINCIPE QUE CI-DESSUS, AU NIVEAU RÉPERTOIRE : AUCUN FICHIER SUSPECT TROUVÉ DEDANS")
    lignesFin.extend(repertoiresAjoutesNonSuspects or ['Aucun'])
    lignesFin.append('')

    # FENÊTRE DE COMPROMISSION : DATES DE MODIFICATION DES ÉLÉMENTS DÉTECTÉS, POUR AIDER À CERNER LA PÉRIODE DU PIRATAGE
    dateMin, dateMax, histogrammeDates = calculerFenetreCompromission(cheminPirate, fichiersAjoutes + fichiersModifies)
    lignesFin.append('=== FENÊTRE DE COMPROMISSION (DATES DE MODIFICATION DES FICHIERS AJOUTÉS/MODIFIÉS) ===')
    if dateMin:
        lignesFin.append('Première modification suspecte : ' + dateMin.strftime('%Y-%m-%d %H:%M:%S'))
        lignesFin.append('Dernière modification suspecte : ' + dateMax.strftime('%Y-%m-%d %H:%M:%S'))
        lignesFin.append('Répartition par jour :')
        lignesFin.extend('  ' + jour + ' : ' + str(nombre) + ' élément(s)' for jour, nombre in histogrammeDates.items())
        print(colored('\nFenêtre de compromission : ' + dateMin.strftime('%Y-%m-%d %H:%M:%S') + ' -> ' + dateMax.strftime('%Y-%m-%d %H:%M:%S'), 'yellow'))
    else:
        lignesFin.append('Aucune date exploitable (aucun fichier ajouté/modifié, ou dates illisibles).')
    lignesFin.append('')
    lignesFin.append('=== RÉSUMÉ ===')

    # AVERTISSEMENT SI LA RÉFÉRENCE NE CORRESPOND PROBABLEMENT PAS À LA VERSION EXACTE INSTALLÉE
    ratioManquants = len(fichiersManquants) / max(len(fichiersSains), 1)
    if ratioManquants > SEUIL_RATIO_FICHIERS_MANQUANTS:
        avertissement = 'ATTENTION : ' + str(len(fichiersManquants)) + ' fichiers manquants (' + str(round(ratioManquants * 100, 1)) + '% de la référence) : la version de référence ne correspond peut-être pas exactement à la version installée (sous-version différente), ce qui fausse la comparaison. Vérifiez la version exacte via Système > Informations sur le système dans Joomla.'
        print(colored(avertissement, 'yellow'))
        lignesFin.append(avertissement)

    lignesFin.append('Répertoires absents de la référence avec fichier signalé (à vérifier, sans quarantaine en bloc) : ' + str(len(repertoiresAjoutes)))
    lignesFin.append('Dossiers de langue absents de la référence, avec fichier suspect (épargnés en bloc, voir fichier(s) suspect(s) individuel(s) ci-dessus) : ' + str(len(repertoiresLangueSuspects)))
    lignesFin.append('Répertoires absents de la référence sans fichier suspect (non proposés, voir section dédiée) : ' + str(len(repertoiresAjoutesNonSuspects)))
    lignesFin.append('Fichiers ajoutés avec motif suspect (proposés au nettoyage SSH) : ' + str(len(fichiersAjoutes)))
    lignesFin.append('Fichiers suspects hors comparaison (répertoires exclus) proposés au nettoyage SSH : ' + str(len(fichiersSuspectsAQuarantainer)))
    lignesFin.append('Fichiers ajoutés sans motif suspect (non proposés, voir section dédiée) : ' + str(len(fichiersAjoutesNonSuspects)))
    lignesFin.append('Fichiers modifiés : ' + str(len(fichiersModifies)) + ' (dont ' + str(len(fichiersModifiesSuspects)) + ' avec motif suspect)')
    lignesFin.append('Fichiers manquants : ' + str(len(fichiersManquants)))
    lignesFin.append('Fichiers illisibles (accès refusé) : ' + str(len(fichiersIllisibles)))
    lignesFin.append('Fichiers blanchis manuellement (exclus de toute alerte, voir ' + cheminDossierBlanchis.name + ') : ' + str(compteurBlanchis))
    lignesFin.append('Fichiers racine attendus mais avec motif suspect : ' + str(len(fichiersExclusSuspects)))
    dureeTotale = formaterDuree(time.perf_counter() - debutTotal)
    lignesFin.append('Durée indexation site sain : ' + dureeIndexation)
    lignesFin.append('Durée analyse site piraté : ' + dureeAnalyse)
    lignesFin.append('Durée totale : ' + dureeTotale)
    totalCache = statistiquesCachePirate['rencontres']
    tauxCache = round(statistiquesCachePirate['reprises'] * 100 / totalCache, 1) if totalCache else 0.0
    lignesFin.append('Cache pirate : ' + str(statistiquesCachePirate['reprises']) + ' SHA256 repris, ' + str(statistiquesCachePirate['recalculees']) + ' recalculés, taux de réutilisation ' + str(tauxCache) + ' %, ' + str(statistiquesCachePirate['sauvegardes']) + ' sauvegarde(s) intermédiaire(s)')

    # CONSTRUCTION FINALE DES 2 RAPPORTS TEXTE : ENTÊTE, PUIS SUSPECTS PRIORITAIRES SI PRÉSENTS, PUIS DÉTAIL, PUIS FIN
    # TRI STABLE DES SUSPECTS PRIORITAIRES : LES SIGNAUX BACKDOOR (PRIORITÉ 0) REMONTENT AVANT LE RESTE (PRIORITÉ 1),
    # L'ORDRE DE DÉTECTION D'ORIGINE ÉTANT CONSERVÉ AU SEIN DE CHAQUE GROUPE
    resumePrioritaire.sort(key=lambda element: element[0])
    messagesPrioritaires = [message for _, message in resumePrioritaire]
    lignesRapportBase = list(lignesEntete)
    if messagesPrioritaires:
        lignesRapportBase.append('')
        lignesRapportBase.append('=== SUSPECTS PRIORITAIRES (TOP ' + str(min(len(messagesPrioritaires), LIMITE_SUSPECTS_PRIORITAIRES)) + ' SUR ' + str(len(messagesPrioritaires)) + ', BACKDOOR EN TÊTE) ===')
        lignesRapportBase.extend(messagesPrioritaires[:LIMITE_SUSPECTS_PRIORITAIRES])
    lignesRapportBase.append('')

    # RAPPORT PRINCIPAL (cheminRapport) : NE CONTIENT QUE LES ÉLÉMENTS SUSPECTS - LES SIMPLES "[FICHIER MODIFIÉ]" SANS
    # AUCUNE ALERTE (SIGNAL FORT EN SOI MAIS SANS MOTIF PRÉCIS) EN SONT EXCLUS (VOIR indicesModifiesSansAlerte PLUS HAUT),
    # DE MÊME QUE LE BLOC "FICHIERS AJOUTÉS SANS MOTIF SUSPECT" (SIMPLE TRAÇABILITÉ, VOIR indicesFinExclusReduit PLUS HAUT)
    lignesCorpsSuspect = [ligne for i, ligne in enumerate(lignesCorps) if i not in indicesModifiesSansAlerte]
    lignesFinReduit = [ligne for i, ligne in enumerate(lignesFin) if i not in indicesFinExclusReduit]
    lignesRapport = lignesRapportBase + lignesCorpsSuspect + lignesFinReduit
    rapport = '\n'.join(lignesRapport)
    cheminRapport.parent.mkdir(parents=True, exist_ok=True)
    try:
        cheminRapport.write_text(rapport, encoding='utf-8')
    except Exception as erreurEcriture:
        print(colored('ERREUR : impossible d\'écrire le rapport dans ' + str(cheminRapport) + ' (' + str(erreurEcriture) + ').', 'red'))
        print('Le contenu du rapport reste affiché ci-dessus dans la console.')

    # RAPPORT COMPLET (cheminRapportComplet) : VERSION EXHAUSTIVE, INCLUT AUSSI LES SIMPLES "[FICHIER MODIFIÉ]" SANS
    # ALERTE - JAMAIS AFFICHÉ EN CONSOLE, UNIQUEMENT ÉCRIT SUR DISQUE POUR CONSULTATION APPROFONDIE ULTÉRIEURE SI BESOIN
    lignesRapportComplet = lignesRapportBase + lignesCorps + lignesFin
    rapportComplet = '\n'.join(lignesRapportComplet)
    try:
        cheminRapportComplet.write_text(rapportComplet, encoding='utf-8')
    except Exception as erreurEcritureComplet:
        print(colored('ERREUR : impossible d\'écrire le rapport complet dans ' + str(cheminRapportComplet) + ' (' + str(erreurEcritureComplet) + ').', 'red'))

    # EXPORT EXCEL
    # CRITÈRE DE "RÉSULTAT RÉEL" : PAS JUSTE len(lignesExcel) > 1, QUI ÉTAIT PRESQUE TOUJOURS VRAI EN PRATIQUE - CHAQUE
    # FICHIER AJOUTÉ/MODIFIÉ, MÊME SANS LA MOINDRE ALERTE, GÉNÈRE UNE LIGNE (VOIR PLUS HAUT lignesExcel.append((statut,
    # '', relatif, ...))), OR UN VRAI SITE EN PRODUCTION A PRESQUE TOUJOURS AU MOINS UN FICHIER AJOUTÉ/MODIFIÉ LÉGITIME
    # (CACHE, SESSIONS, UPLOADS...) - BUG RÉEL CONFIRMÉ ET CORRIGÉ : LE CLASSEUR N'ÉTAIT DONC QUASIMENT JAMAIS SUPPRIMÉ
    # EN PRATIQUE MALGRÉ CE CORRECTIF. ON NE GARDE MAINTENANT LE CLASSEUR QUE S'IL Y A AU MOINS UNE VRAIE LIGNE SUSPECTE
    # (CATÉGORIES TOUJOURS SUSPECTES, OU AJOUTÉ/MODIFIÉ AVEC UN DÉTAIL NON VIDE C'EST-À-DIRE AVEC DE VRAIES ALERTES),
    # OU UN FICHIER ILLISIBLE/MANQUANT (POTENTIELLEMENT RÉVÉLATEUR, MÊME SANS MOTIF DE CONTENU PRÉCIS)
    TYPES_TOUJOURS_SUSPECTS = {'MOTIF_SUSPECT', 'MOTIF_SUSPECT_HORS_COMPARAISON', 'REPERTOIRE_A_VERIFIER', 'DOSSIER_LANGUE_NON_REFERENCE', 'FICHIER_DUPLIQUE_SUSPECT', 'ILLISIBLE', 'MANQUANT'}
    resultatsReelsSuspects = any(
        ligne[0] in TYPES_TOUJOURS_SUSPECTS or (ligne[0] in ('AJOUTÉ', 'MODIFIÉ') and ligne[3])
        for ligne in lignesExcel[1:]
    )
    try:
        if resultatsReelsSuspects:
            enregistrerRapportExcel(cheminRapportExcel, lignesExcel)
            print(colored('Export Excel enregistré : ' + str(cheminRapportExcel), 'green'))
        else:
            # AUCUN RÉSULTAT RÉELLEMENT SUSPECT : UN CLASSEUR SANS VALEUR EST SUPPRIMÉ PLUTÔT QUE LAISSÉ EN PLACE
            cheminRapportExcel.unlink(missing_ok=True)
            print(colored('Aucun résultat suspect à exporter : ' + str(cheminRapportExcel) + ' supprimé (sans contenu utile).', 'green'))
    except Exception as erreurExcel:
        print(colored('ERREUR : impossible d\'écrire l\'export Excel dans ' + str(cheminRapportExcel) + ' (' + str(erreurExcel) + ').', 'red'))

    print('\nAnalyse terminée : ' + str(compteur) + ' éléments traités en ' + dureeAnalyse + '.')
    print('Résumé : ' + str(len(repertoiresAjoutes)) + ' répertoires absents de la référence avec fichier signalé (sans quarantaine en bloc) (+ ' + str(len(repertoiresAjoutesNonSuspects)) + ' sans, non proposés, + ' + str(len(repertoiresLangueSuspects)) + ' dossier(s) de langue épargné(s) en bloc), ' + str(len(fichiersAjoutes)) + ' fichiers ajoutés avec motif suspect (+ ' + str(len(fichiersAjoutesNonSuspects)) + ' sans, non proposés), ' + str(len(fichiersModifies)) + ' fichiers modifiés (dont ' + str(len(fichiersModifiesSuspects)) + ' avec motif suspect), ' + str(len(fichiersManquants)) + ' fichiers manquants, ' + str(len(fichiersIllisibles)) + ' fichiers illisibles.')
    print('Durée totale : ' + dureeTotale + ' (indexation : ' + dureeIndexation + ', analyse : ' + dureeAnalyse + ').')
    print(colored('\nRapport enregistré : ' + str(cheminRapport), 'green'))

    # LISTE DES FICHIERS MODIFIÉS (CORE JOOMLA ALTÉRÉ), À RESTAURER DEPUIS LA VERSION SAINE PLUTÔT QU'À METTRE EN QUARANTAINE
    if fichiersModifies:
        lignesARestaurer = ['LISTE DES FICHIERS MODIFIÉS PAR RAPPORT À LA VERSION SAINE', 'NE PAS SUPPRIMER : RESTAUREZ CHAQUE FICHIER DEPUIS ' + str(cheminSain) + ' PUIS RÉ-APPLIQUEZ VOS PERSONNALISATIONS ÉVENTUELLES', '']
        lignesARestaurer.extend(sorted(fichiersModifies))
        cheminListeARestaurer.parent.mkdir(parents=True, exist_ok=True)
        try:
            cheminListeARestaurer.write_text('\n'.join(lignesARestaurer), encoding='utf-8')
            print(colored('Liste des fichiers à restaurer enregistrée : ' + str(cheminListeARestaurer), 'green'))
        except Exception as erreurListe:
            print(colored('ERREUR : impossible d\'écrire la liste à restaurer dans ' + str(cheminListeARestaurer) + ' (' + str(erreurListe) + ').', 'red'))

    # LES RÉPERTOIRES CLANDESTINS CONTENANT UN SEGMENT 'cache' OU 'logs' (À TOUTE PROFONDEUR) SONT EXCLUS DE LA
    # QUARANTAINE EN BLOC : SEULS LEURS FICHIERS SUSPECTS INDIVIDUELS RESTENT DANS fichiersAjoutes ET SERONT DONC
    # PROPOSÉS AU NETTOYAGE UN PAR UN (VOIR contientSegmentProtege)
    repertoiresRetenus = []  # Aucune sélection en bloc sur la seule absence de référence.
    fichiersRetenus = sorted(set(f for f in fichiersAjoutes if f not in fichiersLongueurSeule and not estDansUnDossier(f, repertoiresRetenus)) | set(f for f in fichiersDupliquesSuspects if not estDansUnDossier(f, repertoiresRetenus)))
    repertoiresAVider = sorted(d for d in repertoiresExclusPresents if d.rsplit('/', 1)[-1] in REPERTOIRES_A_VIDER)

    print(colored('\nGénération du script de nettoyage SSH en cours...', 'blue'))

    # FICHIERS TROUVÉS UNIQUEMENT PAR MOTIF SUSPECT (CATÉGORIE BACKDOOR OU EXTENSION DOUBLE) DANS LES
    # RÉPERTOIRES EXCLUS, SANS COMPARAISON À LA RÉFÉRENCE SAINE : INTÉGRÉS AU MÊME SCRIPT,
    # LA LOGIQUE DE CONFIRMATION (SIMULATION PAR DÉFAUT, --executer PUIS CONFIRMER) S'APPLIQUE DE LA MÊME FAÇON À TOUS
    fichiersSuspectsAQuarantainer = sorted(set(fichiersSuspectsAQuarantainer))

    tousLesElements = repertoiresRetenus + fichiersRetenus + fichiersSuspectsAQuarantainer
    titre = 'NETTOYAGE (' + str(len(fichiersRetenus) + len(fichiersSuspectsAQuarantainer)) + ' fichier(s) + ' + str(len(repertoiresRetenus)) + ' répertoire(s))'
    scriptNettoyageNecessaire = bool(tousLesElements or repertoiresAVider)
    if scriptNettoyageNecessaire:
        genererScriptSSH(cheminScriptSSH, tousLesElements, 'Journal Quarantaine Joo.txt', titre, repertoiresAVider)
    else:
        cheminScriptSSH.unlink(missing_ok=True)
        print(colored('Aucune cible de nettoyage : aucun script ' + cheminScriptSSH.name + ' généré.', 'green'))

    # SCRIPT DE STANDARDISATION COMPLÈTE DES .htaccess DU SITE (SAUF LA RACINE, VOIR ALERTE .HTACCESS DÉDIÉE PLUS BAS) :
    # GÉNÉRÉ SYSTÉMATIQUEMENT, REMPLACE LA CORRECTION AU CAS PAR CAS DES SEULS .htaccess DÉTECTÉS SUSPECTS PENDANT
    # L'ANALYSE (fichiersHtaccessACorriger RESTE UTILISÉ POUR LE SIGNALEMENT DANS LE RAPPORT, PAS POUR LA CORRECTION)
    fichiersHtaccessACorriger = sorted(set(fichiersHtaccessACorriger))
    genererScriptSSHHtaccessStandard(cheminScriptSSHHtaccess, 'Journal Standardisation Htaccess Joo.txt', repertoiresSains, repertoiresPirates)

    # COPIE PHYSIQUE DE TOUS LES FICHIERS/RÉPERTOIRES SUSPECTS DANS LES DEUX DOSSIERS (ARBORESCENCE + CUMUL À PLAT), POUR
    # RELECTURE VISUELLE DIRECTE SANS NAVIGUER DANS L'ARBORESCENCE COMPLÈTE DU SITE (VOIR copierFichiersSuspects PLUS
    # HAUT ET LE MÉCANISME DE BLANCHIMENT PAR EMPREINTE EN DÉBUT DE FONCTION)
    fichiersACopier = sorted(set(fichiersAjoutes) | set(fichiersModifiesSuspects) | set(fichiersRetenus) | set(fichiersSuspectsAQuarantainer) | set(fichiersHtaccessACorriger) | set(fichiersAlertesPourRevue))
    nbFichiersCopies = copierFichiersSuspects(cheminPirate, cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul, fichiersACopier, repertoiresRetenus, etatCopieSuspects)
    print(colored(str(nbFichiersCopies) + ' fichier(s) suspect(s) copié(s) dans ' + str(cheminDossierSuspectsArborescence) + ' et ' + str(cheminDossierSuspectsCumul), 'blue'))

    try:
        nbFichiersGestion = genererGestionFichiersSuspects()
        if nbFichiersGestion:
            print(colored(
                'Gestion des fichiers suspects enregistrée : ' + str(cheminGestionFichiersSuspects)
                + ' (' + str(nbFichiersGestion) + ' fichier(s))',
                'green'
            ))
        else:
            supprimerDossierSiSansFichier(cheminDossierSuspectsArborescence)
            supprimerDossierSiSansFichier(cheminDossierSuspectsCumul)
            print(colored(
                'Aucun fichier suspect à évaluer manuellement : aucun classeur de gestion ni dossier suspect vide conservé.',
                'green'
            ))
    except Exception as erreurGestion:
        print(colored(
            "ERREUR : impossible d'écrire la gestion des fichiers suspects dans "
            + str(cheminGestionFichiersSuspects) + ' (' + str(erreurGestion) + ').',
            'red'
        ))

    # SUPPRIME INDÉPENDAMMENT EN FIN D'EXÉCUTION CHAQUE DOSSIER DE SUSPECTS QUI NE CONTIENT AUCUN FICHIER.
    # CE NETTOYAGE EST INCONDITIONNEL : IL S'APPLIQUE MÊME SI L'AUTRE DOSSIER CONTIENT DES FICHIERS OU SI LE CLASSEUR
    # DE GESTION A ÉTÉ GÉNÉRÉ.
    supprimerDossierSiSansFichier(cheminDossierSuspectsArborescence)
    supprimerDossierSiSansFichier(cheminDossierSuspectsCumul)

    # SCRIPT DE RESTRICTION CHMOD SUR TOUT LE SITE : GÉNÉRÉ SYSTÉMATIQUEMENT, DÉFENSE EN PROFONDEUR EN COMPLÉMENT DES
    # .htaccess (VOIR GABARIT_SCRIPT_CHMOD POUR LE DÉTAIL)
    genererScriptSSHChmod(cheminScriptSSHChmod, 'Journal Restriction Chmod Joo.txt')

    # TOUS LES RAPPELS/ALERTES CI-DESSOUS SONT AFFICHÉS EN CONSOLE (VIA annoncerRappel) ET AUSSI SAUVEGARDÉS DANS
    # lignesRappels, AJOUTÉ EN FIN DE RAPPORT TEXTE PLUS BAS (VOIR '=== RAPPELS ET ALERTES OPÉRATIONNELLES ===') : LA
    # CONSOLE RESTE CONCISE ET INCHANGÉE, LE RAPPORT DEVIENT LA RÉFÉRENCE COMPLÈTE MÊME UNE FOIS LA CONSOLE FERMÉE
    lignesRappels = []

    annoncerRappel(lignesRappels, '')
    annoncerRappel(lignesRappels, 'Passer tous les répertoires en 755 si besoin :', 'yellow')
    annoncerRappel(lignesRappels, 'cd ' + CHEMIN_SITE_DISTANT)
    annoncerRappel(lignesRappels, 'find . -type d -exec chmod 755 {} \\;')

    annoncerRappel(lignesRappels, '')
    annoncerRappel(lignesRappels, 'Passer tous fichier en 644 si besoin :', 'yellow')
    annoncerRappel(lignesRappels, 'cd ' + CHEMIN_SITE_DISTANT)
    annoncerRappel(lignesRappels, 'find . -type f -exec chmod 644 {} \\;')

    annoncerRappel(lignesRappels, '')
    annoncerRappel(lignesRappels, 'Rappels de l\'exécution des scripts SSH :', 'yellow')
    if scriptNettoyageNecessaire:
        annoncerRappel(lignesRappels, '1. Uploadez ' + cheminScriptSSH.name + ' en SSH à la racine de votre home Infomaniak, puis : chmod +x ' + cheminScriptSSH.name)
        annoncerRappel(lignesRappels, '2. Lancez-le sans argument (./' + cheminScriptSSH.name + '), vérifiez la liste affichée, puis relancez avec --executer et tapez CONFIRMER')
        annoncerRappel(lignesRappels, '3. Chaque élément voit systématiquement les droits de son répertoire parent et de lui-même ouverts avant la tentative de mise en quarantaine (utile si ' + cheminScriptSSHChmod.name + ' est déjà passé par là) ; s\'il reste malgré tout des éléments bloqués à la fin, le script affiche une alerte avec, pour chacun, les commandes SSH à copier-coller pour forcer leur suppression manuellement')
        if repertoiresAVider:
            annoncerRappel(lignesRappels, '4. Les répertoires suivants seront en plus VIDÉS DÉFINITIVEMENT (contenu supprimé, dossier conservé), sans passage par la quarantaine : ' + ', '.join(repertoiresAVider) + ' (jamais images, cache ni logs, scannés puis leurs fichiers suspects individuels quarantainés un par un)')
        annoncerRappel(lignesRappels, '5. Vérifiez sur le site que les ' + str(len(tousLesElements)) + ' éléments ont bien disparu et que le site fonctionne toujours normalement')
        annoncerRappel(lignesRappels, '6. Le journal ("Journal Quarantaine Joo.txt") est écrit sur le serveur, dans le dossier de quarantaine de l\'exécution : téléchargez-le ensuite en SFTP vers ' + str(cheminRapport.parent) + ' pour le garder à côté du rapport')
        if fichiersSuspectsAQuarantainer:
            annoncerRappel(lignesRappels, '7. ATTENTION : ' + str(len(fichiersSuspectsAQuarantainer)) + ' fichier(s) parmi ceux ci-dessus ont été détectés par motif suspect uniquement (backdoor probable) dans des répertoires exclus, SANS confirmation par comparaison à une référence saine - donc plus susceptibles de nécessiter une relecture manuelle que le reste. Relisez la liste affichée par le script avant de lancer --executer.', 'red')
    else:
        annoncerRappel(lignesRappels, 'Aucun script de nettoyage SSH : aucune cible de nettoyage ni répertoire temporaire à vider détecté.')
    if fichiersHtaccessACorriger:
        annoncerRappel(lignesRappels, '8. ' + str(len(fichiersHtaccessACorriger)) + ' fichier(s) .htaccess détecté(s) avec une chaîne suspecte pendant l\'analyse (listés dans le rapport) : ils ne sont PAS mis en quarantaine ni corrigés individuellement, mais couverts par la standardisation systématique de TOUS les .htaccess du site via ' + cheminScriptSSHHtaccess.name + ' (voir point 9 ci-dessous).', 'yellow')
    annoncerRappel(lignesRappels, '9. ' + cheminScriptSSHHtaccess.name + " supprime TOUS les .htaccess du site (sauf la racine, originaux sauvegardés) et en recrée un dans chaque répertoire : verrouillage total (PHP désactivé + exécution de script bloquée) pour les dossiers de cache/upload/runtime et tout dossier racine hors structure Joomla connue, anti-fingerprinting (.xml/.ini bloqués) partout ailleurs. Simulation par défaut, même logique de confirmation que les scripts ci-dessus.")
    annoncerRappel(lignesRappels, '10. ' + cheminScriptSSHChmod.name + " passe les répertoires de la structure Joomla officielle (hors cache/upload/runtime) et tout répertoire racine hors structure connue en 555 (lecture+exécution, plus d'écriture), leurs fichiers directs en 444 (lecture seule) - défense en profondeur, en complément des .htaccess. ATTENTION : bloque aussi l'administration normale du site (installation d'extensions, mises à jour...) tant qu'il reste actif ; utilisez les commandes CHMOD 755/644 données plus haut pour revenir en arrière. Simulation par défaut, même logique de confirmation.")

    annoncerRappel(lignesRappels, 'Rappels spécifiques Joomla (en complément du nettoyage ci-dessus) :', 'yellow')
    annoncerRappel(lignesRappels, '11. Les fichiers MODIFIÉS listés dans ' + cheminListeARestaurer.name + ' (dont .htaccess et index.php) ne sont volontairement PAS mis en quarantaine par les scripts ci-dessus : restaurez-les via SFTP depuis ' + str(cheminSain) + ', sans quoi le site ne fonctionnera plus')
    annoncerRappel(lignesRappels, '12. Vérifiez la liste des super-utilisateurs Joomla (Utilisateurs > Gérer) : supprimez tout compte administrateur que vous ne reconnaissez pas')
    annoncerRappel(lignesRappels, '13. Vérifiez la liste des extensions installées (Extensions > Gérer) : désinstallez tout plugin, module ou composant que vous n\'avez pas installé vous-même')
    annoncerRappel(lignesRappels, '14. Changez la valeur "Secret" dans configuration.php ainsi que les identifiants de vos comptes Super Utilisateur, en plus des mots de passe BDD et FTP déjà changés')
    annoncerRappel(lignesRappels, '15. Si votre référence contient encore htaccess.txt ou robots.txt.txt non renommés, .htaccess/robots.txt seront classés en AJOUTÉ plutôt qu\'en MODIFIÉ : sans gravité, ils restent scannés pour du code suspect')
    if fichiersIllisibles:
        annoncerRappel(lignesRappels, '16. ' + str(len(fichiersIllisibles)) + ' fichier(s) n\'ont pas pu être lus (section FICHIERS ILLISIBLES du rapport) :\nexcluez le dossier ' + str(cheminPirate) + ' dans Windows Defender (Protection contre les virus et menaces > Gérer les paramètres > Exclusions) puis relancez ce script pour les inspecter', 'yellow')
        annoncerRappel(lignesRappels, '17. Si Defender a déjà supprimé certains fichiers avant votre copie, \nconsultez Windows Security > Protection contre les virus et menaces > Historique de protection pour retrouver leur nom d\'origine', 'yellow')

    annoncerRappel(lignesRappels, '')
    annoncerRappel(lignesRappels, '=== ALERTE CONFIGURATION.PHP ===', 'yellow')
    annoncerRappel(lignesRappels, 'Ce fichier ne fait JAMAIS partie des éléments mis en quarantaine ni de la liste à restaurer générées par ce script, \net ne doit JAMAIS être remplacé ou supprimé en SSH (ni via ces scripts, ni via un chmod/rm manuel) : il contient vos identifiants de base de données et les réglages propres à ce site, \nabsents de toute version de référence. Vérifiez-le et corrigez-le VOUS-MÊME, à la main, ligne par ligne via SFTP/SSH.', 'yellow')
    if 'configuration.php' in fichiersExclusSuspects:
        annoncerRappel(lignesRappels, 'Un motif suspect a justement été détecté dans configuration.php (voir le rapport, section "FICHIER RACINE ATTENDU MAIS MOTIF SUSPECT") : \nexaminez-le avec une attention particulière avant toute correction manuelle.', 'red')

    annoncerRappel(lignesRappels, '')
    annoncerRappel(lignesRappels, '=== ALERTE VERSION PHP ===', 'yellow')
    versionJoomlaDetectee = detecterVersionJoomla(cheminSain)
    phpMinimumDetecte = detecterPhpMinimumRequis(cheminSain)
    if versionJoomlaDetectee:
        branche = versionJoomlaDetectee.rsplit('.', 1)[0]
        phpMaxRecommande = TABLE_PHP_MAX_RECOMMANDE_PAR_BRANCHE.get(branche)
        annoncerRappel(lignesRappels, 'Version Joomla détectée dans la référence saine : ' + versionJoomlaDetectee + ' (branche ' + branche + ')' + (', PHP minimum requis : ' + phpMinimumDetecte if phpMinimumDetecte else ''))
        if phpMaxRecommande:
            annoncerRappel(lignesRappels, 'Pour la branche ' + branche + ', ne dépassez pas PHP ' + phpMaxRecommande + ' (version maximale recommandée). Les versions plus récentes ne sont pas garanties compatibles avec cette version de Joomla. Vérifiez la version PHP actuellement utilisée par votre hébergement Infomaniak et ajustez-la si besoin.', 'yellow')
        else:
            annoncerRappel(lignesRappels, 'Branche ' + branche + ' absente de la table interne TABLE_PHP_MAX_RECOMMANDE_PAR_BRANCHE (probablement une version plus récente que la dernière mise à jour de ce script) : vérifiez la version PHP maximale recommandée sur https://manual.joomla.org/docs/get-started/technical-requirements/ puis ajustez la table si besoin.', 'yellow')
    else:
        annoncerRappel(lignesRappels, 'Version Joomla non détectée automatiquement dans ' + str(cheminSain) + ' (structure libraries/src/Version.php absente ou différente, probablement une version antérieure à Joomla 4). Vérifiez manuellement la version PHP maximale recommandée sur https://manual.joomla.org/docs/get-started/technical-requirements/', 'yellow')

    # ALERTE .HTACCESS : LA RÉFÉRENCE SAINE LIVRE HABITUELLEMENT 'htaccess.txt' NON RENOMMÉ, DONC LE '.htaccess' DU SITE
    # PIRATE N'A PAS DE CORRESPONDANCE DANS fichiersSains ET EST CLASSÉ 'AJOUTÉ' (PAS 'MODIFIÉ') MÊME S'IL S'AGIT EN RÉALITÉ
    # D'UN DÉTOURNEMENT DU FICHIER LÉGITIME : IL PART DONC EN QUARANTAINE PAR LES SCRIPTS SSH, SANS PASSER PAR LA LISTE
    # À RESTAURER, CE QUI LAISSE LE SITE SANS .htaccess TANT QU'IL N'EST PAS REMIS EN PLACE MANUELLEMENT
    if '.htaccess' in fichiersAjoutes:
        cheminHtaccessTxtSain = cheminSain / 'htaccess.txt'
        annoncerRappel(lignesRappels, '=== ALERTE .HTACCESS ===', 'yellow')
        annoncerRappel(lignesRappels, 'Le .htaccess à la racine du site piraté a été classé AJOUTÉ (et non MODIFIÉ) car votre référence saine livre probablement htaccess.txt non renommé : il ne figure donc PAS dans ' + cheminListeARestaurer.name + ' et sera mis en QUARANTAINE par les scripts SSH ci-dessus, laissant le site SANS .htaccess. \nAprès exécution des scripts SSH, faites une copie de ' + str(cheminHtaccessTxtSain) + ', renommez-la en .htaccess, PUIS uploadez-la en SFTP à la racine du site pour restaurer les règles de réécriture Joomla d\'origine.', 'yellow')
        if cheminHtaccessTxtSain.exists():
            annoncerRappel(lignesRappels, 'Fichier retrouvé : ' + str(cheminHtaccessTxtSain), 'yellow')
        else:
            annoncerRappel(lignesRappels, 'ATTENTION : ' + str(cheminHtaccessTxtSain) + ' introuvable dans la référence saine, vérifiez son nom exact (htaccess.txt) à la racine de ' + str(cheminSain) + '.', 'red')

    blocRappels = '\n\n=== RAPPELS ET ALERTES OPÉRATIONNELLES ===\n' + '\n'.join(lignesRappels)
    for cheminCible in (cheminRapport, cheminRapportComplet):
        with cheminCible.open('a', encoding='utf-8') as fichierRappels:
            fichierRappels.write(blocRappels)

    if ANALYSES_COMPLEMENTAIRES:
        AnalyserComplements(cheminPirate, cheminRacinePiratage / '_Pour IOC', 'joomla', empreintesBlanchies, fichiersSuspectsConfirmes)

if __name__ == '__main__':
    try:
        analyser()
    except (ValueError, OSError) as erreur:
        print(colored('ERREUR : ' + str(erreur), 'red'))
        raise SystemExit(1)
