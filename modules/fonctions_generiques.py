import re
import base64
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .motifs_recherche import MOTIFS_HTACCESS_OFFENSIFS

# ÉCRIT UN CLASSEUR EXCEL MULTI-ONGLETS À PARTIR D'UN DICTIONNAIRE {NOM D'ONGLET : DATAFRAME}, AVEC MISE EN FORME STANDARD :
# EN-TÊTE GRAS CENTRÉ FOND GRIS, LIGNE D'EN-TÊTE FIGÉE, AUTRES CELLULES SANS COULEUR NI BORDURE (voir _1_AnalyserBdd*.py)
# CARACTÈRES DE TÊTE DÉCLENCHANT UNE INTERPRÉTATION COMME FORMULE : '=' PROVOQUE UNE VRAIE CORRUPTION AVEC pandas/openpyxl
# (LA CHAÎNE EST SILENCIEUSEMENT STOCKÉE COMME <f>...</f> AU LIEU D'UN TEXTE, EXCEL ÉCHOUE À L'ÉVALUER ET DEMANDE UNE RÉPARATION
# À L'OUVERTURE - CONFIRMÉ PAR TEST). '+'/'-'/'@' NE CAUSENT PAS CE BUG PRÉCIS MAIS SONT LES MÊMES DÉCLENCHEURS CLASSIQUES
# D'INJECTION DE FORMULE SI CES DONNÉES SONT UN JOUR RECOPIÉES DANS UN AUTRE OUTIL (CSV, GOOGLE SHEETS...) - NEUTRALISÉS PAR PRUDENCE
CARACTERES_DECLENCHANT_FORMULE = ('=', '+', '-', '@')
LIBELLES_CHAMPS_EXCEL = {
    'chemin': 'Chemin relatif', 'sha256': 'SHA256', 'indices': 'Indices', 'origine': 'Origine', 'taille': 'Taille en octets', 'modification': 'Date de modification', 'erreur': 'Erreur',
    'id': 'ID', 'uid': 'ID utilisateur', 'user_id': 'ID utilisateur', 'userid': 'ID utilisateur',
    'gid': 'ID groupe', 'ugid': 'ID groupe', 'pid': 'ID permission', 'entity_id': 'ID entité',
    'username': 'Identifiant', 'users_name': 'Identifiant', 'displayname': 'Nom affiché', 'display_name': 'Nom affiché',
    'name': 'Nom', 'full_name': 'Nom complet', 'email': 'Email', 'ip': 'Adresse IP', 'ip_address': 'Adresse IP',
    'created': 'Date de création', 'created_at': 'Date de création', 'modified': 'Dernière modification',
    'last_login': 'Dernière connexion', 'last_check': 'Dernier contrôle du jeton', 'last_activity': 'Dernière activité',
    'last_attempt': 'Dernière tentative', 'attempt_time': 'Date de tentative', 'attempted_at': 'Date de tentative',
    'occurred': 'Date de l’événement', 'expires': 'Expiration', 'attempts': 'Nombre de tentatives',
    'action': 'Action', 'entity': 'Entité', 'permission': 'Permission', 'create_p': 'Droit de création',
    'read_p': 'Droit de lecture', 'update_p': 'Droit de modification', 'delete_p': 'Droit de suppression',
    'import_p': 'Droit d’import', 'export_p': 'Droit d’export', 'appid': 'Application', 'configkey': 'Clé de configuration',
    'configvalue': 'Valeur de configuration', 'type': 'Type', 'scope': 'Périmètre', 'value': 'Valeur', 'data': 'Données',
}

# REND LES CHAMPS BRUTS LISIBLES DANS EXCEL EN CONSERVANT LEUR NOM TECHNIQUE POUR L'ANALYSE
def libelleColonneExcel(nom):
    if nom in LIBELLES_CHAMPS_EXCEL:
        return LIBELLES_CHAMPS_EXCEL[nom] + ' (' + nom + ')'
    return nom

# PRÉFIXE D'UN GUILLEMET SIMPLE TOUTE VALEUR TEXTE COMMENÇANT PAR UN CARACTÈRE DÉCLENCHANT UNE FORMULE, POUR LA FORCER EN TEXTE BRUT
def neutraliserFormule(valeur):
    if isinstance(valeur, str) and valeur.startswith(CARACTERES_DECLENCHANT_FORMULE):
        return '\'' + valeur
    return valeur

# ÉCRIT UN CLASSEUR EXCEL MULTI-ONGLETS À PARTIR D'UN DICTIONNAIRE {NOM D'ONGLET : DATAFRAME}, AVEC MISE EN FORME STANDARD :
# EN-TÊTE GRAS CENTRÉ FOND GRIS, LIGNE D'EN-TÊTE FIGÉE, FILTRE AUTOMATIQUE, AUTRES CELLULES SANS COULEUR NI BORDURE (voir _1_AnalyserBdd*.py)
def exporterExcelMisEnForme(cheminExcel, feuilles):
    policeEntete = Font(bold=True)
    fondEntete = PatternFill(start_color='FFD9D9D9', end_color='FFD9D9D9', fill_type='solid')
    alignementEntete = Alignment(horizontal='center', vertical='center')

    with pd.ExcelWriter(cheminExcel, engine='openpyxl') as writer:
        NomsUtilises = set()
        for nomOnglet, df in feuilles.items():
            Base = re.sub(r'[\[\]:*?/\\]', '_', nomOnglet).strip("'") or 'Résultats'
            nomOngletTronque = Base[:31]
            Numero = 2
            while nomOngletTronque.casefold() in NomsUtilises:
                Suffixe = ' (' + str(Numero) + ')'
                nomOngletTronque = Base[:31 - len(Suffixe)] + Suffixe
                Numero += 1
            NomsUtilises.add(nomOngletTronque.casefold())
            Donnees = df.rename(columns=libelleColonneExcel)
            Donnees = Donnees.map(neutraliserFormule) if hasattr(Donnees, 'map') else Donnees.applymap(neutraliserFormule)
            Donnees.to_excel(writer, sheet_name=nomOngletTronque, index=False)
            feuille = writer.sheets[nomOngletTronque]

            for cellule in feuille[1]:
                cellule.font = policeEntete
                cellule.fill = fondEntete
                cellule.alignment = alignementEntete
                cellule.border = Border(bottom=Side(style='thin', color='808080'))
            feuille.freeze_panes = 'A2'
            feuille.auto_filter.ref = feuille.dimensions
            for colonne in feuille.columns:
                largeurMax = max((len(str(cellule.value)) if cellule.value is not None else 0) for cellule in colonne)
                # LES COLONNES BOOLÉENNES (0/1) COMME "Compte bloqué" SONT VISUELLEMENT TROP ÉTROITES AVEC LE SEUL CALCUL AUTOMATIQUE
                supplementLargeur = 8 if colonne[0].value == 'Compte bloqué' else 2
                feuille.column_dimensions[get_column_letter(colonne[0].column)].width = min(largeurMax + supplementLargeur, 60)

# CONSTRUIT LA COMMANDE WINDOWS DE BLANCHIMENT D'UN FICHIER SUSPECT : COPIE DE cheminSource VERS cheminDestination.
# COMMUNE AUX TROIS CMS, POUR QU'UNE CORRECTION NE SOIT À FAIRE QU'UNE SEULE FOIS.
# POWERSHELL PLUTÔT QUE cmd, ET CHEMINS ENCODÉS EN BASE64, POUR QUATRE RAISONS :
# - ACCENTS : cmd TRAVAILLE EN PAGE DE CODE OEM, UN CHEMIN COMME '_Zone fantôme' Y EST CORROMPU. LE DÉCODAGE BASE64 VERS
#   UNE CHAÎNE .NET DONNE UN CHEMIN UNICODE CORRECT QUELLE QUE SOIT LA CONFIGURATION DU TERMINAL
# - ÉCHAPPEMENT : ESPACES, APOSTROPHES, CROCHETS ET ACCENTS NE PEUVENT PLUS CASSER LA COMMANDE, OÙ QU'ELLE SOIT COLLÉE
# - ARBORESCENCE : New-Item -Force CRÉE TOUTE LA CHAÎNE DE DOSSIERS MANQUANTS EN UNE INSTRUCTION
# - COLLISION : LA BOUCLE DE RENUMÉROTATION ('fichier (2).php', '(3)'...) ÉVITE D'ÉCRASER SILENCIEUSEMENT UN FICHIER DE
#   MÊME NOM VENANT D'UN AUTRE RÉPERTOIRE - CAS RÉEL RENCONTRÉ AVEC LES TROIS autoload_real.php DE COMPOSER
# -LiteralPath PARTOUT EMPÊCHE POWERSHELL D'INTERPRÉTER LES CROCHETS OU JOKERS PRÉSENTS DANS UN NOM DE FICHIER
def commandeBlanchimentFichier(cheminSource, cheminDestination):
    sourceEncodee = base64.b64encode(str(cheminSource).encode('utf-8')).decode('ascii')
    destinationEncodee = base64.b64encode(str(cheminDestination).encode('utf-8')).decode('ascii')
    return (
        'powershell -NoProfile -Command "'
        + "$s=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + sourceEncodee + "')); "
        + "$d=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + destinationEncodee + "')); "
        + "$dir=Split-Path -Parent $d; "
        + "try { "
        + "if (!(Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force -ErrorAction Stop | Out-Null }; "
        + "$c=$d; $i=2; $nom=[IO.Path]::GetFileName($d); $ext=[IO.Path]::GetExtension($nom); "
        + "if ([string]::IsNullOrEmpty($ext) -or $ext -eq $nom) { $base=$nom; $ext='' } "
        + "else { $base=$nom.Substring(0,$nom.Length-$ext.Length) }; "
        + "while (Test-Path -LiteralPath $c) { $c=Join-Path $dir ($base+' ('+$i+')'+$ext); $i++ }; "
        + "Copy-Item -LiteralPath $s -Destination $c -ErrorAction Stop; "
        + "Write-Host ('1 fichier(s) copié(s) : '+$c) "
        + "} catch { Write-Host ('ERREUR : copie impossible : '+$_.Exception.Message); exit 1 }"
        + '"'
    )

# CONSTRUIT LA LISTE DE MOTIFS .htaccess EN NEUTRALISANT LE MOTIF DE REDIRECTION EXTERNE POUR LE DOMAINE DU SITE :
# UNE REDIRECTION VERS SON PROPRE DOMAINE EST LÉGITIME (HTTPS, www, ALIAS), VERS UN AUTRE C'EST UN DÉTOURNEMENT
def motifsHtaccess(domaineDuSite=None):
    motifs = []
    for motif in MOTIFS_HTACCESS_OFFENSIFS:
        if '%s' in motif:
            if not domaineDuSite:
                continue
            motif = motif % re.escape(domaineDuSite)
        motifs.append(motif)
    return motifs
