"""Analyse LimeSurvey complète, configurée uniquement par ScanLimeSurvey_Config.py."""

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import base64
import difflib
import shlex
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import time
from datetime import datetime

import pandas as pd
try:
    from termcolor import colored
except ImportError:
    def colored(texte, *args, **kwargs):
        return texte

from modules.chemins_analyses import valider_destination
from modules.qualification_alertes import CATEGORIE_LIGNE_LONGUE, priorite_categorie, fusionner_alertes
from modules.fonctions_generiques import commandeBlanchimentFichier, motifsHtaccess, exporterExcelMisEnForme
from modules.motifs_recherche import backdoorsSuspects, chainesSuspects
from configs import ScanLimeSurvey_Config as configuration
from configs.ScanLimeSurvey_Config import ZONE_FANTOME, REPERTOIRE_SITE_PIRATE, REPERTOIRE_BLANCHIS, REPERTOIRE_SITE_SAIN, DOMAINE_SITE


def resoudreRepertoire(valeur, base):
    chemin = Path(valeur).expanduser()
    return (chemin if chemin.is_absolute() else base / chemin).resolve()


cheminTravail = resoudreRepertoire(ZONE_FANTOME, Path(configuration.__file__).resolve().parent)
cheminPirate = resoudreRepertoire(REPERTOIRE_SITE_PIRATE, cheminTravail)
cheminSain = resoudreRepertoire(REPERTOIRE_SITE_SAIN, cheminTravail)
cheminDossierBlanchis = resoudreRepertoire(REPERTOIRE_BLANCHIS, cheminTravail)
cheminRacineAnalyse = cheminTravail / (cheminPirate.name + ' - Diagnostics')
cheminRacinePiratage = cheminRacineAnalyse / 'LimeSurvey'



# =============================================================================
# SORTIES
# =============================================================================
cheminRapport = cheminRacinePiratage / 'Rapport Analyse - Ls.txt'
cheminRapportExcel = cheminRacinePiratage / 'Rapport Fichiers - Ls.xlsx'
cheminRapportComplet = cheminRacinePiratage / 'Rapport Analyse Complet - Ls.txt'
cheminDossierSuspectsArborescence = cheminRacinePiratage / '_Fichiers Suspects Arborescence - Ls'
cheminDossierSuspectsCumul = cheminRacinePiratage / '_Fichiers Suspects Cumul - Ls'
cheminGestionFichiersSuspects = cheminRacinePiratage / '_Fichiers Suspects Gestion - Ls.xlsx'
# Blanchiment commun aux trois CMS, par contenu SHA256.
# Le chemin de blanchiment vient de ScanLimeSurvey_Config.py.
cheminListeARestaurer = cheminRacinePiratage / 'Fichiers Modifiés À Restaurer.txt'
cheminCacheIndexSain = cheminRacineAnalyse / '_Cache Index Site Sain Ls.json'
cheminCachePirate = cheminRacineAnalyse / '_Cache Index Site Piraté Ls.json'

# METTRE À True POUR FORCER UNE RÉ-INDEXATION COMPLÈTE DU SITE SAIN, EN IGNORANT LE CACHE EXISTANT
FORCER_REINDEXATION_SAINE = False
cheminScriptSSH = cheminRacinePiratage / 'SSH_1_NettoyageLs.sh'
cheminScriptSSHHtaccess = cheminRacinePiratage / 'SSH_2_HtaccessLs.sh'
cheminScriptSSHChmod = cheminRacinePiratage / 'SSH_3_ChmodLs.sh'
domainSource = DOMAINE_SITE
CHEMIN_SITE_DISTANT = 'sites/' + domainSource

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
# PROVENANCE LOCALE AUTOMATIQUE. SUPPRIMER LE CACHE POUR FORCER LE RECALCUL APRÈS UNE NOUVELLE CAPTURE.
# Toutes les analyses complémentaires restent actives, sans configuration externe.
ANALYSES_COMPLEMENTAIRES = True
from modules.maintenance import EmpreinteEnCache, PreparerCacheSain, PublierCacheSain, SupprimerSortie, HachageFichier, SignatureRapide, EcrireJsonAtomique
from modules.analyses_complementaires import ObfuscationLongue, AnalyserComplements

# =============================================================================
# CONFIGURATION
# =============================================================================
SYSTEME_CIBLE = 'limesurvey'
extensionsAInspecter = {'.php', '.phtml', '.phar', '.js', '.html', '.htm'}
EXTENSIONS_FEUILLES_DE_STYLE = {'.css', '.scss', '.sass', '.less'}
BALISES_PHP = [r'<\?php', r'<\?=']
REPERTOIRES_EXCLUS = {'tmp'}
FICHIERS_PROTEGES = {'application/config/config.php'}
SEGMENTS_REPERTOIRE_PROTEGES = {'cache', 'logs', 'upload', 'surveys'}
TAILLE_MAX_SCAN_OCTETS = 5_000_000
SEUIL_LONGUEUR_LIGNE_SUSPECTE = 800
LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS = 5_000
SEUIL_RATIO_FICHIERS_MANQUANTS = 0.05
LIMITE_SUSPECTS_PRIORITAIRES = 40
FREQUENCE_COPIE_SUSPECTS = 500
FREQUENCE_SAUVEGARDE_CACHE_PIRATE = 5000
TAILLE_BLOC_EMPREINTE_RAPIDE = 4096
NB_TENTATIVES_LECTURE_FICHIER = 3
DELAI_ENTRE_TENTATIVES_LECTURE_FICHIER = 0.3
NB_TENTATIVES_SUPPRESSION = 3
DELAI_ENTRE_TENTATIVES_SUPPRESSION = 0.3
TAILLE_MIN_CORRELATION_DUPLICATA = 200
CATEGORIE_BACKDOOR = 'BACKDOOR'
CATEGORIE_CHAINE_SUSPECTE = 'CHAINE SUSPECTE'

SIGNATURES_BINAIRES = {
    '.jpg': [b'\xff\xd8\xff'], '.jpeg': [b'\xff\xd8\xff'],
    '.png': [b'\x89PNG\r\n\x1a\n'], '.gif': [b'GIF87a', b'GIF89a'],
    '.pdf': [b'%PDF-'], '.zip': [b'PK\x03\x04', b'PK\x05\x06'],
    '.docx': [b'PK\x03\x04'], '.xlsx': [b'PK\x03\x04'], '.pptx': [b'PK\x03\x04'],
    '.jar': [b'PK\x03\x04'], '.gz': [b'\x1f\x8b'], '.ico': [b'\x00\x00\x01\x00'],
    '.bmp': [b'BM'], '.webp': [b'RIFF'], '.woff': [b'wOFF'], '.woff2': [b'wOF2'],
    '.ttf': [b'\x00\x01\x00\x00', b'true'], '.otf': [b'OTTO'],
    '.mp3': [b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'], '.mp4': [b'\x00\x00\x00'],
    '.doc': [b'\xd0\xcf\x11\xe0'], '.xls': [b'\xd0\xcf\x11\xe0'], '.ppt': [b'\xd0\xcf\x11\xe0'],
    '.shp': [b'\x00\x00\x27\x0a'], '.shx': [b'\x00\x00\x27\x0a'],
}
NOMS_FICHIERS_DOCUMENTATION = {
    'readme', 'changelog', 'license', 'licence', 'install', 'installing', 'upgrading',
    'upgrade', 'contributing', 'authors', 'notice', 'copying', 'history', 'todo',
    'news', 'security', 'code_of_conduct',
}
EXTENSIONS_DOCUMENTATION = {'.txt', '.md', '.rst', '.adoc', '.bat'}
NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES = {'.php_cs', '.php_cs.dist'}

MOTIF_VERSION_LS = r"\$config\['versionnumber'\]\s*=\s*'([\d.]+)'"
PLAGES_PHP_PAR_VERSION_LS = {'6.': ('8.1.x', '8.3.x'), '5.': ('7.4.x', '8.1.x')}
REPERTOIRES_OFFICIELS_HTACCESS = ['admin', 'application', 'assets', 'docs', 'installer', 'locale', 'modules', 'plugins', 'themes', 'tmp', 'upload', 'vendor']
MOTIFS_VERROUILLAGE_HTACCESS = ['images', 'media', 'cache', 'tmp', 'runtime', 'log', 'logs', 'uploads', 'upload', 'attachments', 'backup', 'backups']

# SEULS RÉPERTOIRES RACINE RECEVANT LE GABARIT ANTI-FINGERPRINTING (QUI LAISSE PHP S'EXÉCUTER) : TOUT LE RESTE REÇOIT
# LE GABARIT DE VERROUILLAGE TOTAL. RÈGLE VOLONTAIREMENT INVERSÉE PAR RAPPORT À REPERTOIRES_OFFICIELS_HTACCESS CI-DESSUS :
# APPARTENIR À LA STRUCTURE OFFICIELLE DE LIMESURVEY NE JUSTIFIE PAS D'AUTORISER L'EXÉCUTION PHP EN ACCÈS HTTP DIRECT.
# application/ ET vendor/ NE DOIVENT JAMAIS ÊTRE ATTEIGNABLES DIRECTEMENT (LIMESURVEY LES APPELLE EN INTERNE PAR
# require/include, JAMAIS PAR URL) - OR CE SCRIPT SUPPRIME D'ABORD LES .htaccess PROTECTEURS LIVRÉS PAR LIMESURVEY :
# LES LAISSER EN ANTI EXPOSERAIT TOUT LEUR CODE PHP, DONT vendor/phpunit/phpunit/src/Util/PHP/eval-stdin.php
# (CVE-2017-9841, RCE HISTORIQUE MASSIVEMENT SCANNÉE PAR LES ROBOTS)
# 'admin' EST CONSERVÉ ICI PAR PRUDENCE : C'EST LE SEUL RÉPERTOIRE QUI PEUT AVOIR À SERVIR DU PHP EN ACCÈS DIRECT SELON
# LA CONFIGURATION (POINT D'ENTRÉE D'ADMINISTRATION). SI VOTRE INSTALLATION PASSE EXCLUSIVEMENT PAR /index.php/admin,
# RETIREZ-LE DE CETTE LISTE POUR VERROUILLER AUSSI CE RÉPERTOIRE
# 'assets' ET 'themes' NE SERVENT QUE DES RESSOURCES STATIQUES (CSS/JS/IMAGES) : AUCUN PHP N'Y EST APPELÉ PAR URL,
# MAIS LE GABARIT ANTI SUFFIT ET ÉVITE TOUT RISQUE DE CASSER LE RENDU
REPERTOIRES_SANS_VERROU_HTACCESS = ['admin', 'assets', 'themes']
REPERTOIRES_OFFICIELS_CHMOD = list(REPERTOIRES_OFFICIELS_HTACCESS)
MOTIFS_VERROUILLAGE_CHMOD = list(MOTIFS_VERROUILLAGE_HTACCESS)
FICHIER_CONFIG_BDD = 'application/config/config.php'


_ETAT_COPIE = {'fichiers': set(), 'repertoires': set(), 'occurrences': {}}

# =============================================================================
# OUTILS DE BASE
# =============================================================================
def formaterDuree(secondes):
    if secondes < 60:
        return str(round(secondes, 1)) + 's'
    minutes, reste = divmod(int(secondes), 60)
    return str(minutes) + 'min ' + str(reste) + 's'


def empreinteFichier(chemin):
    return HachageFichier(chemin)



def chargerEmpreintesBlanchies(dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    empreintes = set()
    for chemin in dossier.rglob('*'):
        if chemin.is_file():
            try:
                empreintes.add(empreinteFichier(chemin))
            except Exception:
                pass
    return empreintes


def estCheminVendor(chemin):
    return bool({p.lower() for p in chemin.parts} & {'vendor'})


def possedeShebangPhp(chemin):
    try:
        premiere = chemin.open('r', encoding='utf-8', errors='ignore').readline()
    except Exception:
        return False
    return premiere.startswith('#!') and 'php' in premiere.lower()


def estBinaireCoherentAvecExtension(chemin):
    # Comme dans le Joomla avancé : reconnaissance par contenu réel, pas seulement par suffixe.
    try:
        with chemin.open('rb') as fichier:
            entete = fichier.read(16)
    except Exception:
        return False
    if entete.startswith(b'RIFF') and entete[8:12] == b'WEBP':
        return True
    return any(entete.startswith(sig) for signatures in SIGNATURES_BINAIRES.values() for sig in signatures)


def estFichierDocumentation(chemin):
    return chemin.stem.lower() in NOMS_FICHIERS_DOCUMENTATION or chemin.suffix.lower() in EXTENSIONS_DOCUMENTATION


def possedeExtensionDoubleSuspecte(chemin):
    if re.search(r'\.(?:js|css)\.LICENSE\.txt$', chemin.name, re.IGNORECASE):
        return False
    suffixes = [s.lower() for s in chemin.suffixes]
    if len(suffixes) < 2 or suffixes[-1] in {'.map', '.pubkey', '.asc', '.org'}:
        return False
    return any(s in extensionsAInspecter for s in suffixes[:-1]) and suffixes[-1] not in extensionsAInspecter


def possedeNomAleatoireSuspect(chemin):
    if chemin.suffix.lower() != '.php':
        return False
    nom = chemin.stem
    if not re.fullmatch(r'[A-Za-z]{6,9}', nom):
        return False
    if nom.lower() == nom or nom.upper() == nom or any(c in 'aeiouAEIOU' for c in nom):
        return False
    transitions = sum(1 for a, b in zip(nom, nom[1:]) if a.islower() != b.islower())
    return transitions / max(len(nom) - 1, 1) >= 0.4


def estDansUnDossier(relatif, dossiers):
    return any(relatif == d or relatif.startswith(d + '/') for d in dossiers)


def filtrerNiveauSuperieur(chemins):
    chemins = sorted(set(chemins))
    return [c for c in chemins if not any(c != a and c.startswith(a + '/') for a in chemins)]


def contientSegmentProtege(relatif):
    return any(segment.lower() in SEGMENTS_REPERTOIRE_PROTEGES for segment in relatif.split('/'))


def estDossierLocalePotentiellementLegitime(relatif):
    segments = relatif.lower().split('/')
    dossiers = {'language', 'languages', 'lang', 'locale', 'locales', 'l10n', 'i18n', 'translations'}
    dernier = relatif.rsplit('/', 1)[-1]
    return bool(re.match(r'^[a-z]{2,3}([_-][a-z]{2,4})?$', dernier, re.IGNORECASE)) and bool(dossiers & set(segments[:-1]))

# =============================================================================
# DIFF + SIGNATURES
# =============================================================================
def lignesModifieesDiff(pirate, sain):
    try:
        lp = pirate.read_text(encoding='utf-8', errors='ignore').splitlines()
        ls = sain.read_text(encoding='utf-8', errors='ignore').splitlines()
    except Exception:
        return None
    sm = difflib.SequenceMatcher(None, ls, lp, autojunk=False)
    numeros = set()
    for tag, _, _, dp, fp in sm.get_opcodes():
        if tag in ('replace', 'insert'):
            numeros.update(range(dp + 1, fp + 1))
    return numeros


def fusionnerAlertesMemeLigne(resultats):
    return fusionner_alertes(resultats, 1)


def estCacheTwigCompileLimeSurvey(chemin, contenu):
    if chemin.suffix.lower() != '.php':
        return False
    marqueurs = (
        'use Twig\\Environment;',
        'class __TwigTemplate_',
        'function getSourceContext()',
        'function checkSecurity()',
    )
    return all(marqueur in contenu for marqueur in marqueurs)


def rechercherMotifsSuspects(chemin, lignesAConsiderer=None):
    estHtaccess = chemin.name == '.htaccess'
    extensionCode = chemin.suffix.lower() in extensionsAInspecter or chemin.name == '.htaccess' or chemin.name.lower() in NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES or (chemin.suffix == '' and possedeShebangPhp(chemin))
    try:
        taille = chemin.stat().st_size
    except Exception:
        return []
    if not extensionCode and taille > TAILLE_MAX_SCAN_OCTETS:
        return []
    # UN FICHIER DE CODE (.php/.phtml/.phar...) N'EST JAMAIS EXCLU SUR LA SEULE BASE DE SON EN-TÊTE : UN WEBSHELL PEUT
    # COMMENCER VOLONTAIREMENT PAR GIF89a OU UNE AUTRE FAUSSE SIGNATURE AVANT SON CODE PHP - FAILLE RÉELLE CONFIRMÉE ET
    # CORRIGÉE (MÊME CORRECTIF QUE SUR JOOMLA) : SANS CE GARDE-FOU, estBinaireCoherentAvecExtension VÉRIFIE LES OCTETS
    # MAGIQUES CONTRE TOUS LES FORMATS CONNUS, PAS SEULEMENT CELUI CORRESPONDANT À L'EXTENSION RÉELLE DU FICHIER
    if not extensionCode and estBinaireCoherentAvecExtension(chemin):
        return []
    try:
        contenu = chemin.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return []

    # Neutralisation des commentaires bloc tout en préservant les numéros de ligne.
    contenu_scan = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), contenu, flags=re.DOTALL)
    feuille_style = chemin.suffix.lower() in EXTENSIONS_FEUILLES_DE_STYLE
    documentation = estFichierDocumentation(chemin)
    cacheTwigCompile = estCacheTwigCompileLimeSurvey(chemin, contenu)
    # LES CACHES TWIG COMPILÉS PEUVENT CONTENIR DES LIGNES LÉGITIMES TRÈS LONGUES (SVG, HTML, CSS GÉNÉRÉS).
    # ON NE NEUTRALISE QUE CE SIGNAL DE LONGUEUR : LES MOTIFS backdoorsSuspects RESTENT TOUJOURS ANALYSÉS.
    signaler_longues = extensionCode and chemin.suffix.lower() not in {'.js', '.html', '.htm'} and not estCheminVendor(chemin) and not cacheTwigCompile
    resultats = []

    for numero, ligne in enumerate(contenu_scan.splitlines(), start=1):
        concernee = lignesAConsiderer is None or numero in lignesAConsiderer
        extrait = ligne.strip().replace('\t', ' ')[:150]
        if concernee and len(ligne) <= LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS:
            # UN .htaccess NE S'EXÉCUTE PAS : IL CONFIGURE APACHE. LUI APPLIQUER LES MOTIFS PRÉVUS POUR DU PHP PRODUIT UN
            # BRUIT MASSIF (VOIR MOTIFS_HTACCESS_OFFENSIFS DANS motifs_recherche.py) ET SIGNALE COMME MALVEILLANTS DES FICHIERS QUI
            # BLOQUENT L'EXÉCUTION - EXACTEMENT CE QUE FONT NOS PROPRES GABARITS. ON N'Y CHERCHE QUE CE QUI EXÉCUTE OU DÉTOURNE
            if estHtaccess:
                for motif in motifsHtaccess(domainSource):
                    if re.search(motif, ligne, re.IGNORECASE):
                        resultats.append((numero, CATEGORIE_BACKDOOR, motif, extrait))
            else:
                for motif in backdoorsSuspects:
                    if re.search(motif, ligne, re.IGNORECASE):
                        resultats.append((numero, CATEGORIE_BACKDOOR, motif, extrait))
                if not feuille_style and not documentation:
                    for motif in chainesSuspects:
                        if re.search(motif, ligne, re.IGNORECASE):
                            resultats.append((numero, CATEGORIE_CHAINE_SUSPECTE, motif, extrait))
        if concernee and chemin.suffix.lower() == '.php' and ObfuscationLongue(ligne):
            resultats.append((numero, CATEGORIE_BACKDOOR, ObfuscationLongue(ligne), extrait))
        if concernee and signaler_longues and len(ligne) > SEUIL_LONGUEUR_LIGNE_SUSPECTE:
            resultats.append((numero, CATEGORIE_LIGNE_LONGUE, 'LIGNE TRÈS LONGUE (' + str(len(ligne)) + ' caractères)', extrait))

    balise_debut = contenu.lstrip()[:10].lower().startswith(('<?php', '<?='))
    if not extensionCode and not (documentation and not balise_debut):
        if any(re.search(balise, contenu, re.IGNORECASE) for balise in BALISES_PHP):
            resultats.insert(0, (0, CATEGORIE_BACKDOOR, 'BALISE PHP DANS FICHIER SANS EXTENSION DE CODE', chemin.name))

    if possedeNomAleatoireSuspect(chemin):
        resultats.append((0, CATEGORIE_CHAINE_SUSPECTE, 'NOM DE FICHIER ALÉATOIRE SUSPECT', chemin.name))

    # Dernière occurrence de chaque motif, puis fusion des motifs d'une même ligne.
    derniere = {}
    for r in resultats:
        derniere[(r[1], r[2])] = r
    return fusionnerAlertesMemeLigne(list(derniere.values()))

# =============================================================================
# CACHE DU SITE SAIN (TAILLE + MTIME + SHA256)
# =============================================================================
def chargerCache(chemin):
    if not chemin.exists():
        return {}
    try:
        data = json.loads(chemin.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


# ENREGISTRE UN CACHE ATOMIQUEMENT POUR ÉVITER DE LAISSER UN JSON PARTIEL EN CAS D'INTERRUPTION.
def enregistrerCacheEmpreintes(cheminCache, cache):
    EcrireJsonAtomique(cheminCache, cache)



# CALCULE UNE SIGNATURE RAPIDE DÉBUT/MILIEU/FIN AVANT TOUTE RÉUTILISATION D'UN SHA256 DU SITE PIRATÉ.
def empreinteRapideFichier(chemin, taille):
    return SignatureRapide(chemin, taille, TAILLE_BLOC_EMPREINTE_RAPIDE)



cachePirateCharge = {}
cachePirateNouveau = {}
statistiquesCachePirate = {'rencontres': 0, 'reprises': 0, 'recalculees': 0, 'sauvegardes': 0}


# RENVOIE LE SHA256 DU SITE PIRATÉ ET NE RÉUTILISE LE CACHE QUE SI TAILLE, MTIME_NS ET SIGNATURE RAPIDE SONT IDENTIQUES.
# REPREND LES EMPREINTES SI LA PROVENANCE LOCALE ET LES CONTRÔLES DU FICHIER CORRESPONDENT.
def empreinteFichierPirate(chemin, relatif):
    valeur = EmpreinteEnCache(chemin, relatif, cheminPirate, 'limesurvey', empreinteFichier, empreinteRapideFichier, cachePirateCharge, cachePirateNouveau, statistiquesCachePirate, 'empreinte')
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
    derniereErreur = None
    for tentative in range(NB_TENTATIVES_LECTURE_FICHIER):
        try:
            return empreinteFichierPirate(chemin, relatif)
        except Exception as erreur:
            derniereErreur = erreur
            if tentative < NB_TENTATIVES_LECTURE_FICHIER - 1:
                time.sleep(DELAI_ENTRE_TENTATIVES_LECTURE_FICHIER)
    raise derniereErreur


def indexerArborescence(racine, libelle, cheminCache=None, forcerReindexation=False):
    contratCacheSain = PreparerCacheSain(cheminCache, racine)
    cache = {} if forcerReindexation else (chargerCache(cheminCache) if cheminCache else {})
    nouveau = {}
    fichiers, repertoires = {}, set()
    compteur = 0
    debut = time.perf_counter()
    for dossierCourant, sousDossiers, nomsFichiers in os.walk(racine):
        dossier = Path(dossierCourant)
        if dossier == racine:
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS]
        for nom in sousDossiers:
            compteur += 1
            repertoires.add((dossier / nom).relative_to(racine).as_posix())
        for nom in nomsFichiers:
            compteur += 1
            if compteur % 2000 == 0:
                print('... ' + libelle + ' : ' + str(compteur) + ' éléments indexés (' + formaterDuree(time.perf_counter() - debut) + ' écoulées)')
            chemin = dossier / nom
            relatif = chemin.relative_to(racine).as_posix()
            try:
                st = chemin.stat()
                ancien = cache.get(relatif)
                if isinstance(ancien, dict) and ancien.get('taille') == st.st_size and ancien.get('mtime') == st.st_mtime and ancien.get('empreinte'):
                    empreinte = ancien['empreinte']
                else:
                    empreinte = empreinteFichier(chemin)
                fichiers[relatif] = empreinte
                nouveau[relatif] = {'taille': st.st_size, 'mtime': st.st_mtime, 'empreinte': empreinte}
            except Exception as erreur:
                fichiers[relatif] = 'ERREUR_LECTURE: ' + str(erreur)
    if cheminCache:
        cheminCache.write_text(json.dumps(nouveau, ensure_ascii=False), encoding='utf-8')
    PublierCacheSain(contratCacheSain, racine)
    duree = formaterDuree(time.perf_counter() - debut)
    print(libelle + ' : indexation terminée (' + str(compteur) + ' éléments, ' + str(len(fichiers)) + ' fichiers, ' + str(len(repertoires)) + ' répertoires) en ' + duree + '.')
    return fichiers, repertoires, duree

# =============================================================================
# COPIE INCRÉMENTALE DES SUSPECTS
# =============================================================================
def copierFichiersSuspects(fichiersSuspects, repertoiresSuspects=()):
    compteur = 0

    def cumul(source, relatif):
        cheminDossierSuspectsCumul.mkdir(parents=True, exist_ok=True)
        occurrences = _ETAT_COPIE['occurrences'].setdefault(source.name, [])
        if relatif not in occurrences:
            occurrences.append(relatif)
        shutil.copy2(source, cheminDossierSuspectsCumul / source.name)

    for relatif in sorted(set(fichiersSuspects)):
        if relatif in _ETAT_COPIE['fichiers']:
            continue
        source = cheminPirate / relatif
        if not source.is_file():
            continue
        try:
            destination = cheminDossierSuspectsArborescence / relatif
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            cumul(source, relatif)
            _ETAT_COPIE['fichiers'].add(relatif)
            compteur += 1
        except Exception:
            pass


    doublons = {nom: chemins for nom, chemins in _ETAT_COPIE['occurrences'].items() if len(chemins) > 1}
    fichier_doublons = cheminDossierSuspectsCumul / '_DOUBLONS.txt'
    if doublons:
        lignes = ['DOUBLONS DE NOM DANS LE DOSSIER À PLAT', 'L’arborescence conserve toutes les occurrences.', '']
        for nom in sorted(doublons):
            lignes.append(nom + ' :')
            for i, chemin in enumerate(doublons[nom]):
                lignes.append('  - ' + chemin + (' <- PRÉSENT À PLAT' if i == len(doublons[nom]) - 1 else ''))
            lignes.append('')
        fichier_doublons.write_text('\n'.join(lignes), encoding='utf-8')
    elif fichier_doublons.exists():
        fichier_doublons.unlink()
    return compteur


def checkpoint(lignesRapportReduit, lignesRapportComplet=None, fichiers=(), repertoires=()):
    # POINT DE CONTRÔLE ALIGNÉ SUR JOOMLA :
    # - met à jour les DEUX rapports texte en réécriture complète ;
    # - met à jour progressivement les deux dossiers de fichiers suspects ;
    # - les scripts SSH restent volontairement générés une seule fois à la fin,
    #   comme dans le script Joomla de référence.
    copierFichiersSuspects(fichiers, repertoires)

    if lignesRapportComplet is None:
        lignesRapportComplet = lignesRapportReduit

    cheminRapport.parent.mkdir(parents=True, exist_ok=True)

    try:
        cheminRapport.write_text(
            '\n'.join(lignesRapportReduit),
            encoding='utf-8',
        )
    except Exception:
        pass

    try:
        cheminRapportComplet.write_text(
            '\n'.join(lignesRapportComplet),
            encoding='utf-8',
        )
    except Exception:
        pass


def construireRapportsPartiels(
    alertesPrioritaires,
    lignesDetail,
    fichiersModifies,
    fichiersModifiesSuspects,
    fichiersAjoutesNonSuspects,
    repertoiresAjoutesNonSuspects,
    fichiersIllisibles,
):
    # Même principe que Joomla : le rapport réduit ne contient que les éléments
    # suspects connus à cet instant ; le rapport complet ajoute immédiatement les
    # éléments non suspects utiles à l'enquête déjà connus après la comparaison.
    entete = [
        "RAPPORT D'ANALYSE - " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'Site sain : ' + str(cheminSain),
        'Site piraté : ' + str(cheminPirate),
        'Blanchiment commun : ' + str(cheminDossierBlanchis),
        '',
    ]

    corpsSuspect = []
    if alertesPrioritaires:
        corpsSuspect.extend(construireBlocPrioritaire(alertesPrioritaires))

    corpsSuspect.extend([
        '=== ÉLÉMENTS SUSPECTS ===',
        *lignesDetail,
    ])

    lignesReduites = entete + corpsSuspect

    lignesCompletes = entete + corpsSuspect + [
        '',
        '=== FICHIERS MODIFIÉS SANS ALERTE ===',
        *(sorted(set(fichiersModifies) - set(fichiersModifiesSuspects)) or ['Aucun']),
        '',
        '=== FICHIERS AJOUTÉS SANS ALERTE ===',
        *(sorted(fichiersAjoutesNonSuspects) or ['Aucun']),
        '',
        '=== RÉPERTOIRES AJOUTÉS SANS SUSPECT ===',
        *(sorted(repertoiresAjoutesNonSuspects) or ['Aucun']),
        '',
        '=== FICHIERS ILLISIBLES ===',
        *(sorted(fichiersIllisibles) or ['Aucun']),
    ]

    return lignesReduites, lignesCompletes

# =============================================================================
# SCAN DES RÉPERTOIRES EXCLUS
# =============================================================================

def scannerRepertoireExclu(racineExclue, blanchis, lignesDetail, lignesExcel, alertesPrioritaires, fichiersHtaccessACorriger):
    forts, faibles, repertoires = set(), set(), set(); nb_blanchis = 0; compteur = 0
    for dossierCourant, _, nomsFichiers in os.walk(racineExclue):
        for nom in nomsFichiers:
            compteur += 1; chemin = Path(dossierCourant) / nom; relatif = chemin.relative_to(cheminPirate).as_posix()
            empreinte = None
            if blanchis:
                try:
                    empreinte = empreinteFichierPirateAvecRetentative(chemin, relatif)
                    if empreinte in blanchis: nb_blanchis += 1; continue
                except Exception: pass
            else:
                try:
                    extensionCode = chemin.suffix.lower() in extensionsAInspecter or chemin.name == '.htaccess' or chemin.name.lower() in NOMS_FICHIERS_PHP_SANS_EXTENSION_LEGITIMES or (chemin.suffix == '' and possedeShebangPhp(chemin))
                    taille = chemin.stat().st_size
                    if extensionCode or taille <= TAILLE_MAX_SCAN_OCTETS:
                        empreinteFichierPirateAvecRetentative(chemin, relatif)
                except Exception:
                    pass
            resultats = rechercherMotifsSuspects(chemin)
            if possedeExtensionDoubleSuspecte(chemin): resultats.append((0, CATEGORIE_BACKDOOR, 'EXTENSION DOUBLE SUSPECTE', chemin.name))
            if not resultats: continue
            resultats = fusionnerAlertesMemeLigne(resultats); categories = {c for _, c, _, _ in resultats}; lignesDetail.append('[FICHIER SUSPECT HORS COMPARAISON] ' + relatif)
            for numero, categorie, motif, extrait in resultats:
                detail = 'ligne ' + str(numero) + ' [' + motif + '] : ' + extrait; lignesDetail.append('    -> [' + categorie + '] ' + detail); lignesExcel.append(('HORS_COMPARAISON', categorie, relatif, detail)); alertesPrioritaires.append((categorie, relatif + ' - ' + detail))
            if chemin.name == '.htaccess' and categories != {CATEGORIE_LIGNE_LONGUE}: fichiersHtaccessACorriger.append(relatif)
            elif CATEGORIE_BACKDOOR in categories and relatif not in FICHIERS_PROTEGES: forts.add(relatif)
            else: faibles.add(relatif)
    print('Contenu de ' + racineExclue.name + ' : ' + str(compteur) + ' fichier(s) vérifié(s).')
    return {'forts': forts, 'faibles': faibles, 'repertoires': repertoires, 'blanchis': nb_blanchis}


# =============================================================================
# DUPLICATAS SHA256
# =============================================================================
def detecterDupliques(empreintesSuspectes, empreintesBlanchies, dejaSuspects):
    if not empreintesSuspectes:
        return []
    doublons = []
    for dossierCourant, sousDossiers, nomsFichiers in os.walk(cheminPirate):
        dossier = Path(dossierCourant)
        if dossier == cheminPirate:
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS]
        for nom in nomsFichiers:
            chemin = dossier / nom
            relatif = chemin.relative_to(cheminPirate).as_posix()
            if relatif in dejaSuspects or relatif in FICHIERS_PROTEGES:
                continue
            try:
                if chemin.stat().st_size < TAILLE_MIN_CORRELATION_DUPLICATA:
                    continue
                h = empreinteFichierPirateAvecRetentative(chemin, relatif)
            except Exception:
                continue
            if h not in empreintesBlanchies and h in empreintesSuspectes:
                doublons.append(relatif)
    return sorted(set(doublons))

# =============================================================================
# EXCEL / DATES
# =============================================================================
MOTIF_CARACTERES_ILLEGAUX_EXCEL = re.compile(r'[\000-\010]|[\013-\014]|[\016-\037]')

def nettoyerPourExcel(valeur):
    return MOTIF_CARACTERES_ILLEGAUX_EXCEL.sub('', valeur) if isinstance(valeur, str) else valeur


def enregistrerRapportExcel(lignes):
    entetes, donnees = lignes[0], lignes[1:]
    donnees = [tuple(nettoyerPourExcel(v) for v in ligne) for ligne in donnees]
    df = pd.DataFrame(donnees, columns=entetes)
    exporterExcelMisEnForme(cheminRapportExcel, {'Analyse piratage': df})


# RETIRE L'ATTRIBUT LECTURE SEULE PUIS RETENTE UNE SUPPRESSION QUI A ÉCHOUÉ.
def gererErreurSuppressionLectureSeule(fonction, chemin, exc_info):
    try:
        os.chmod(chemin, stat.S_IWRITE)
        fonction(chemin)
    except Exception:
        raise


# SUPPRIME ROBUSTEMENT UN FICHIER OU UN DOSSIER ET VÉRIFIE SA DISPARITION RÉELLE.
def supprimerSortieRobuste(chemin):
    return SupprimerSortie(chemin, cheminDossierBlanchis)



# SUPPRIME UN DOSSIER DE SORTIE S'IL NE CONTIENT AUCUN FICHIER, MÊME S'IL CONTIENT DES SOUS-DOSSIERS VIDES.
def supprimerDossierSiSansFichier(chemin):
    if chemin.exists() and not any(element.is_file() for element in chemin.rglob('*')):
        return supprimerSortieRobuste(chemin)
    return False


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
        supprimerSortieRobuste(cheminGestionFichiersSuspects)
        return 0

    df = pd.DataFrame(lignes, columns=('Fichier suspect', 'Chemin destination blanchiment', 'Commande blanchiment'))
    exporterExcelMisEnForme(cheminGestionFichiersSuspects, {'Gestion blanchiment': df})
    return len(lignes)


def calculerFenetreCompromission(relatifs):
    dates = []
    for relatif in relatifs:
        try:
            dates.append(datetime.fromtimestamp((cheminPirate / relatif).stat().st_mtime))
        except OSError:
            pass
    if not dates:
        return None, None, {}
    hist = {}
    for d in dates:
        cle = d.strftime('%Y-%m-%d')
        hist[cle] = hist.get(cle, 0) + 1
    return min(dates), max(dates), dict(sorted(hist.items()))

# =============================================================================
# SCRIPTS SSH
# =============================================================================
GABARIT_HTACCESS_VERROUILLAGE = '''# INTERDIRE L'EXECUTION DE SCRIPTS DANS CE REPERTOIRE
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
Options -Indexes -ExecCGI -FollowSymLinks
'''

GABARIT_HTACCESS_ANTIFINGERPRINTING = '''<FilesMatch "\\.(xml|ini)$">
<IfModule mod_authz_core.c>
Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
</IfModule>
</FilesMatch>
Options -Indexes
'''


def lignesBash(elements):
    # shlex.quote() TRANSFORME CHAQUE CHEMIN EN MOT SHELL LITTÉRAL, PAS UN SIMPLE ÉCHAPPEMENT MANUEL DE \ ET " :
    # UN CHEMIN CONTENANT \$(...) OU \$VARIABLE (VENANT DU SITE PIRATÉ, DONC POTENTIELLEMENT CONTRÔLÉ PAR L'ATTAQUANT)
    # RESTAIT INTERPRÉTÉ PAR BASH MÊME ENTRE GUILLEMETS DOUBLES ÉCHAPPÉS - FAILLE RÉELLE CONFIRMÉE ET CORRIGÉE (MÊME
    # CORRECTIF QUE SUR JOOMLA : UN FICHIER NOMMÉ shell\$(touch PREUVE).php EXÉCUTAIT LA COMMANDE DÈS LE CHARGEMENT DU
    # TABLEAU BASH, MÊME SANS --executer)
    return '\n'.join('    ' + shlex.quote(e) for e in elements)


def genererScriptSSH(elements):
    script = '''#!/bin/bash
set -uo pipefail
CHEMIN_SITE="__SITE__"
DOSSIER_QUARANTAINE="$HOME/Quarantaine Piratage Ls $(date +%Y%m%d_%H%M%S)"
JOURNAL="$DOSSIER_QUARANTAINE/Journal Quarantaine Ls.txt"
ELEMENTS=(
__ELEMENTS__
)
MODE_EXECUTION="non"
[[ "${1:-}" == "--executer" ]] && MODE_EXECUTION="oui"
cd "$CHEMIN_SITE" || exit 1
if [[ "$MODE_EXECUTION" == "oui" ]]; then
  read -r -p "Tapez CONFIRMER pour déplacer les éléments en quarantaine : " REPONSE
  [[ "$REPONSE" == "CONFIRMER" ]] || exit 0
  mkdir -p "$DOSSIER_QUARANTAINE"
  echo "QUARANTAINE - $(date)" > "$JOURNAL"
fi
for REL in "${ELEMENTS[@]}"; do
  if [[ "$REL" == /* || "$REL" == *".."* ]]; then echo "[IGNORÉ] $REL"; continue; fi
  if [[ ! -e "$REL" && ! -L "$REL" ]]; then echo "[INTROUVABLE] $REL"; continue; fi
  if [[ "$MODE_EXECUTION" == "oui" ]]; then
    mkdir -p "$DOSSIER_QUARANTAINE/$(dirname "$REL")"
    chmod 755 -- "$(dirname "$REL")" 2>/dev/null
    chmod -R u+rwX -- "$REL" 2>/dev/null
    if mv -- "$REL" "$DOSSIER_QUARANTAINE/$REL"; then echo "[QUARANTAINE] $REL" | tee -a "$JOURNAL"; else echo "[ÉCHEC] $REL" | tee -a "$JOURNAL"; fi
  else
    echo "[SERA DÉPLACÉ] $REL"
  fi
done
'''
    script = script.replace('__SITE__', CHEMIN_SITE_DISTANT).replace('__ELEMENTS__', lignesBash(elements))
    cheminScriptSSH.write_text(script, encoding='utf-8', newline='\n')


def genererScriptSSHHtaccessStandard(repertoiresSains, repertoiresPirates):
    # LE .htaccess ÉCRIT DANS CHAQUE RÉPERTOIRE EST CHOISI SELON TROIS ORIGINES, DE LA PLUS FIABLE À LA PLUS RESTRICTIVE :
    # [SAIN]       LE RÉPERTOIRE EXISTE DANS LA RÉFÉRENCE SAINE ET Y CONTIENT DÉJÀ UN .htaccess : ON RESTAURE CE CONTENU
    #              À L'IDENTIQUE. C'EST LA PROTECTION VOULUE PAR L'ÉDITEUR, CONNUE POUR NE RIEN CASSER, ET ELLE PEUT ÊTRE
    #              PLUS FINE QUE NOS GABARITS GÉNÉRIQUES
    # [CLANDESTIN] LE RÉPERTOIRE N'EXISTE PAS DANS LA RÉFÉRENCE SAINE : IL N'A AUCUNE RAISON D'EXÉCUTER DU CODE, ON POSE
    #              LE GABARIT LE PLUS RESTRICTIF QUEL QUE SOIT SON NOM (UN DOSSIER PIRATE NOMMÉ 'assets' NE DOIT PAS
    #              BÉNÉFICIER DU TRAITEMENT DE FAVEUR RÉSERVÉ AU VRAI 'assets')
    # [VERROU]     RÉPERTOIRE COMMUN AUX DEUX VERSIONS MAIS SANS .htaccess DANS LA RÉFÉRENCE : GABARIT RESTRICTIF PAR DÉFAUT
    # [ANTI]       IDEM, MAIS RÉPERTOIRE SERVANT DE VRAIES RESSOURCES EN HTTP (REPERTOIRES_SANS_VERROU_HTACCESS)
    htaccessSains = {}
    for chemin in cheminSain.rglob('.htaccess'):
        if not chemin.is_file():
            continue
        relatifDossier = chemin.parent.relative_to(cheminSain).as_posix()
        if relatifDossier == '.':
            continue
        try:
            # LECTURE EN OCTETS BRUTS, PAS read_text() : CE DERNIER DÉCODE EN UTF-8 (UN .htaccess EN LATIN-1 SERAIT
            # CORROMPU EN CARACTÈRES DE REMPLACEMENT) ET NORMALISE LES FINS DE LIGNE (CRLF -> LF). LA RESTITUTION DOIT
            # ÊTRE STRICTEMENT IDENTIQUE À L'ORIGINAL, OCTET POUR OCTET - VÉRIFIÉ PAR TEST SUR UTF-8, LATIN-1, CRLF
            # ET FICHIER SANS SAUT DE LIGNE FINAL
            htaccessSains[relatifDossier] = chemin.read_bytes()
        except Exception:
            pass

    def classificationParRegle(relatif):
        premier = relatif.split('/')[0]
        verrou = 0 if premier in REPERTOIRES_SANS_VERROU_HTACCESS else 1
        for segment in relatif.split('/'):
            for motif in MOTIFS_VERROUILLAGE_HTACCESS:
                if fnmatch.fnmatch(segment, motif):
                    verrou = 1
        return verrou

    def cheminEstZoneInscriptible(relatif):
        # RÉPERTOIRE OÙ DU CONTENU UTILISATEUR PEUT ÊTRE DÉPOSÉ (upload, cache, tmp, log...) : L'EXÉCUTION DE PHP N'Y EST
        # JAMAIS LÉGITIME, QUOI QUE PRÉVOIE L'ÉDITEUR
        for segment in relatif.split('/'):
            for motif in MOTIFS_VERROUILLAGE_HTACCESS:
                if fnmatch.fnmatch(segment, motif):
                    return True
        return False

    # LES RÉPERTOIRES EXCLUS DE LA COMPARAISON (REPERTOIRES_EXCLUS, ex. tmp/) NE FIGURENT PAS DANS repertoiresPirates :
    # SANS CETTE REPRISE, AUCUNE DÉCISION N'ÉTAIT PRISE POUR EUX ET LE FILET DE SÉCURITÉ LEUR APPLIQUAIT LE GABARIT
    # GÉNÉRIQUE RÉPERTOIRE PAR RÉPERTOIRE - SOUS LIMESURVEY, tmp/assets CONTIENT DES MILLIERS DE SOUS-RÉPERTOIRES
    # PUBLIÉS PAR YII. tmp CORRESPONDANT À UN MOTIF DE VERROUILLAGE, IL REÇOIT LE GABARIT VERROU : L'EXÉCUTION PHP Y EST
    # BLOQUÉE, MAIS SES CSS/JS/IMAGES RESTENT SERVIS (LE VERROU NE BLOQUE QUE LES EXTENSIONS EXÉCUTABLES)
    repertoiresACouvrir = set(repertoiresPirates)
    for nomExclu in REPERTOIRES_EXCLUS:
        if (cheminPirate / nomExclu).is_dir():
            repertoiresACouvrir.add(nomExclu)

    contenuCible = {}
    origineCible = {}
    for relatif in sorted(repertoiresACouvrir):
        if relatif in htaccessSains:
            contenuSain = htaccessSains[relatif]
            # DANS UNE ZONE INSCRIPTIBLE, LE .htaccess DE L'ÉDITEUR PEUT ÊTRE INSUFFISANT : CAS RÉEL CONFIRMÉ SUR
            # upload/surveys, DONT LE .htaccess LIVRÉ PAR LIMESURVEY NE REFUSE QUE LES FICHIERS 'fu_xxxxx' (LES PIÈCES
            # JOINTES) ET NE BLOQUE PAS L'EXÉCUTION DE PHP - LE RESTAURER TEL QUEL ÉCRASAIT LE VERROU HÉRITÉ DE upload/
            # ET ROUVRAIT LE RÉPERTOIRE OÙ UN WEBSHELL AVAIT JUSTEMENT ÉTÉ DÉPOSÉ. ON CONSERVE DONC LE CONTENU DE
            # L'ÉDITEUR (SA PROTECTION 'fu_' RESTE UTILE, NOS GABARITS NE LA COUVRENT PAS) ET ON Y AJOUTE NOS DIRECTIVES
            # DE VERROUILLAGE : LES DEUX BLOCS SONT COMPLÉMENTAIRES ET NE SE CONTREDISENT PAS
            if cheminEstZoneInscriptible(relatif) and b'php_flag engine off' not in contenuSain:
                contenuCible[relatif] = contenuSain.rstrip(b'\r\n') + b'\n\n' + GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')
                origineCible[relatif] = 'SAIN+VERROU'
                continue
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

    # UN .htaccess EST HÉRITÉ PAR TOUS LES SOUS-RÉPERTOIRES : ON N'EN ÉCRIT UN QUE SI SON CONTENU DIFFÈRE RÉELLEMENT DE
    # CELUI HÉRITÉ DE L'ANCÊTRE ÉCRIT LE PLUS PROCHE. PROTECTION STRICTEMENT IDENTIQUE, MAIS QUELQUES DIZAINES DE FICHIERS
    # AU LIEU DE PLUSIEURS MILLIERS DANS vendor/ ET node_modules/, ET PAS D'INONDATION DE [FICHIER AJOUTÉ] À LA PROCHAINE ANALYSE
    # UN .htaccess HÉRITÉ D'ORIGINE [SAIN] FAIT AUTORITÉ SUR TOUT SON SOUS-ARBRE : ON NE LE REMPLACE PAS PAR UN GABARIT
    # GÉNÉRIQUE PLUS BAS. SANS CE GARDE-FOU, UN application/.htaccess SAIN EN 'Require all denied' (QUI REFUSE TOUT) SE
    # VOYAIT ÉCRASER DANS application/config PAR NOTRE GABARIT VERROU, QUI NE BLOQUE QUE LES EXTENSIONS EXÉCUTABLES :
    # LA PROTECTION DE L'ÉDITEUR AURAIT ÉTÉ AFFAIBLIE. SEUL UN RÉPERTOIRE CLANDESTIN, OU UN RÉPERTOIRE AYANT SON PROPRE
    # .htaccess SAIN (PLUS SPÉCIFIQUE), JUSTIFIE D'ÉCRIRE SOUS UN ANCÊTRE [SAIN]
    aEcrire = {}
    origineEcrite = {}
    for relatif in sorted(contenuCible, key=lambda r: (r.count('/'), r)):
        segments = relatif.split('/')
        contenuHerite = None
        origineHeritee = None
        for i in range(len(segments) - 1, 0, -1):
            ancetre = '/'.join(segments[:i])
            if ancetre in aEcrire:
                contenuHerite = aEcrire[ancetre]
                origineHeritee = origineEcrite[ancetre]
                break
        if origineHeritee in ('SAIN', 'SAIN+VERROU') and origineCible[relatif] in ('VERROU', 'ANTI'):
            continue
        if contenuHerite != contenuCible[relatif]:
            aEcrire[relatif] = contenuCible[relatif]
            origineEcrite[relatif] = origineCible[relatif]

    def encoder(octets):
        return base64.b64encode(octets).decode('ascii')

    ordre = sorted(aEcrire)
    lignesContenu = '\n'.join('  [' + shlex.quote(r) + ']=' + shlex.quote(encoder(aEcrire[r])) for r in ordre)
    lignesOrigine = '\n'.join('  [' + shlex.quote(r) + ']=' + shlex.quote(origineCible[r]) for r in ordre)
    lignesOrdre = '\n'.join('  ' + shlex.quote(r) for r in ordre)
    lignesConnus = '\n'.join('  [' + shlex.quote(r) + ']=1' for r in sorted(repertoiresACouvrir))

    script = '''#!/bin/bash
set -uo pipefail
CHEMIN_SITE="__SITE__"
BACKUP="$HOME/Sauvegarde Htaccess Ls $(date +%Y%m%d_%H%M%S)"
MODE_EXECUTION="non"
[[ "${1:-}" == "--executer" ]] && MODE_EXECUTION="oui"
cd "$CHEMIN_SITE" || exit 1
RACINE="$(pwd)"
# CONTENU BASE64 DU .htaccess A ECRIRE, PAR CHEMIN RELATIF (CALCULE PAR L'ANALYSE, VOIR LES 4 ORIGINES DANS LE SCRIPT PYTHON)
declare -A CONTENU=(
__CONTENUS__
)
declare -A ORIGINE=(
__ORIGINES__
)
# TOUS LES REPERTOIRES VUS LORS DE L'ANALYSE : CE QUI N'EST PAS DEDANS EST APPARU DEPUIS LE TELECHARGEMENT DU SITE
declare -A CONNU=(
__CONNUS__
)
ORDRE=(
__ORDRE__
)
VERROU_B64="__VERROU_B64__"
mapfile -t HT < <(find "$RACINE" -mindepth 2 -type f -name .htaccess)
if [[ "$MODE_EXECUTION" == "oui" ]]; then
  read -r -p "Tapez CONFIRMER pour standardiser les .htaccess hors racine : " REPONSE
  [[ "$REPONSE" == "CONFIRMER" ]] || exit 0
  mkdir -p "$BACKUP"
fi
for F in "${HT[@]}"; do
  REL="${F#$RACINE/}"
  if [[ "$MODE_EXECUTION" == "oui" ]]; then mkdir -p "$BACKUP/$(dirname "$REL")"; cp -- "$F" "$BACKUP/$REL" && rm -f -- "$F"; else echo "[SAUVEGARDE/SUPPRESSION] $REL"; fi
done
for REL in "${ORDRE[@]}"; do
  D="$RACINE/$REL"
  [[ -d "$D" ]] || continue
  if [[ "$MODE_EXECUTION" == "oui" ]]; then printf '%s' "${CONTENU[$REL]}" | base64 -d > "$D/.htaccess"; else echo "[${ORIGINE[$REL]}] $REL"; fi
done
# FILET DE SECURITE : TOUT REPERTOIRE APPARU DEPUIS L'ANALYSE EST VERROUILLE, SANS EXCEPTION
while read -r D; do
  REL="${D#$RACINE/}"
  [[ -n "${CONNU[$REL]:-}" ]] && continue
  # UN REPERTOIRE AYANT DEJA SA PROPRE DECISION NE DOIT PAS ETRE REECRIT PAR LE GABARIT GENERIQUE
  [[ -n "${CONTENU[$REL]:-}" ]] && continue
  # SI UN ANCETRE A DEJA RECU UN .htaccess, L'HERITAGE APACHE SUFFIT : INUTILE D'EN ECRIRE UN ICI.
  # SANS CE CONTROLE, CHAQUE SOUS-REPERTOIRE DE tmp/assets RECEVAIT SON PROPRE FICHIER
  PARENT="$REL"; COUVERT=0
  while [[ "$PARENT" == */* ]]; do
    PARENT="${PARENT%/*}"
    if [[ -n "${CONTENU[$PARENT]:-}" ]]; then COUVERT=1; break; fi
  done
  [[ "$COUVERT" -eq 1 ]] && continue
  if [[ "$MODE_EXECUTION" == "oui" ]]; then printf '%s' "$VERROU_B64" | base64 -d > "$D/.htaccess"; else echo "[APPARU DEPUIS L ANALYSE -> VERROU] $REL"; fi
done < <(find "$RACINE" -mindepth 1 -type d)
'''
    script = script.replace('__SITE__', CHEMIN_SITE_DISTANT)
    script = script.replace('__CONTENUS__', lignesContenu)
    script = script.replace('__ORIGINES__', lignesOrigine)
    script = script.replace('__CONNUS__', lignesConnus)
    script = script.replace('__ORDRE__', lignesOrdre)
    script = script.replace('__VERROU_B64__', encoder(GABARIT_HTACCESS_VERROUILLAGE.encode('utf-8')))
    cheminScriptSSHHtaccess.write_text(script, encoding='utf-8', newline='\n')


def genererScriptSSHChmod():
    motifs = MOTIFS_VERROUILLAGE_CHMOD
    officiels = REPERTOIRES_OFFICIELS_CHMOD
    script = '''#!/bin/bash
set -uo pipefail
CHEMIN_SITE="__SITE__"
MODE_EXECUTION="non"
[[ "${1:-}" == "--executer" ]] && MODE_EXECUTION="oui"
MOTIFS=(
__MOTIFS__
)
OFFICIELS=(
__OFFICIELS__
)
cd "$CHEMIN_SITE" || exit 1
RACINE="$(pwd)"
if [[ "$MODE_EXECUTION" == "oui" ]]; then read -r -p "Tapez CONFIRMER pour appliquer les CHMOD : " REPONSE; [[ "$REPONSE" == "CONFIRMER" ]] || exit 0; fi
while read -r D; do
  REL="${D#$RACINE/}"; PREMIER="${REL%%/*}"; OFF=0; CONT=0
  for R in "${OFFICIELS[@]}"; do [[ "$PREMIER" == "$R" ]] && OFF=1; done
  IFS='/' read -ra SEG <<< "$REL"
  for S in "${SEG[@]}"; do for M in "${MOTIFS[@]}"; do case "$S" in $M) CONT=1 ;; esac; done; done
  PROTEGER=0; [[ "$OFF" -eq 0 ]] && PROTEGER=1; [[ "$OFF" -eq 1 && "$CONT" -eq 0 ]] && PROTEGER=1
  if [[ "$PROTEGER" -eq 1 ]]; then
    DROITS=555
__CONFIG_DIR__
    if [[ "$MODE_EXECUTION" == "oui" ]]; then chmod "$DROITS" "$D" 2>/dev/null; find "$D" -maxdepth 1 -type f -exec chmod 444 {} \\;; else echo "[$DROITS/444] $REL"; fi
  fi
done < <(find "$RACINE" -mindepth 1 -type d)
if [[ "$MODE_EXECUTION" == "oui" ]]; then find "$RACINE" -maxdepth 1 -type f -exec chmod 444 {} \\;; fi
__CONFIG_FILE__
'''
    script = script.replace('__SITE__', CHEMIN_SITE_DISTANT)
    script = script.replace('__MOTIFS__', '\n'.join('    "' + m + '"' for m in motifs))
    script = script.replace('__OFFICIELS__', '\n'.join('    "' + r + '"' for r in officiels))
    script = script.replace('__CONFIG_DIR__', '')
    script = script.replace('__CONFIG_FILE__', 'if [[ "$MODE_EXECUTION" == "oui" ]]; then chmod 444 "$RACINE/application/config/config.php" 2>/dev/null; else echo "[config.php -> 444]"; fi')
    cheminScriptSSHChmod.write_text(script, encoding='utf-8', newline='\n')

# =============================================================================
# VERSION / PHP
# =============================================================================

def detecterVersionCMS():
    chemin = cheminSain / 'application' / 'config' / 'version.php'
    if not chemin.exists(): return None
    m = re.search(MOTIF_VERSION_LS, chemin.read_text(encoding='utf-8', errors='ignore'))
    return m.group(1) if m else None

def rappelVersionPHP():
    version = detecterVersionCMS()
    if not version: return 'Version LimeSurvey indétectable : vérifier manuellement la compatibilité PHP.'
    for prefixe, plage in PLAGES_PHP_PAR_VERSION_LS.items():
        if version.startswith(prefixe): return 'LimeSurvey ' + version + ' : PHP ' + plage[0] + ' à ' + plage[1] + '.'
    return 'Version LimeSurvey ' + version + ' absente de la table PHP du script.'


# =============================================================================
# ANALYSE PRINCIPALE
# =============================================================================
def nettoyerSortiesPrecedentes():
    for chemin in (cheminRapport, cheminRapportExcel, cheminRapportComplet, cheminGestionFichiersSuspects, cheminListeARestaurer, cheminScriptSSH, cheminScriptSSHHtaccess, cheminScriptSSHChmod):
        if not supprimerSortieRobuste(chemin):
            return False
    for dossier in (cheminDossierSuspectsArborescence, cheminDossierSuspectsCumul):
        if dossier.exists() and not supprimerSortieRobuste(dossier):
            print(colored("ERREUR : impossible de nettoyer le dossier de sortie précédent " + str(dossier) + " ; l'analyse est arrêtée pour éviter de mélanger deux exécutions.", 'red'))
            return False
    for valeur in _ETAT_COPIE.values():
        valeur.clear()
    return True


def construireBlocPrioritaire(alertes):
    alertes = sorted(alertes, key=lambda a: (priorite_categorie(a[0]), a[1]))
    n = min(len(alertes), LIMITE_SUSPECTS_PRIORITAIRES)
    return ['=== MOTIFS SUSPECTS (PRIORITAIRE) (TOP ' + str(n) + ' SUR ' + str(len(alertes)) + ') ==='] + ['[' + cat + '] ' + txt for cat, txt in alertes[:n]] + ['']


def genererListeRestauration(fichiersModifies):
    # AUCUN FICHIER MODIFIÉ : PAS DE LISTE À PRODUIRE - UN FICHIER NE CONTENANT QUE L'EN-TÊTE ET 'Aucun' N'A AUCUNE
    # VALEUR, IL EST SUPPRIMÉ PLUTÔT QUE LAISSÉ EN PLACE (MÊME RÈGLE QUE LES AUTRES SORTIES SANS CONTENU UTILE)
    if not fichiersModifies:
        supprimerSortieRobuste(cheminListeARestaurer)
        return False
    lignes = ['FICHIERS MODIFIÉS À RESTAURER DEPUIS LA RÉFÉRENCE SAINE', 'Ne pas supprimer ces fichiers.', '']
    standards = sorted(set(fichiersModifies) - FICHIERS_PROTEGES)
    proteges = sorted(set(fichiersModifies) & FICHIERS_PROTEGES)
    lignes.extend(standards or ['Aucun'])
    if proteges:
        lignes += ['', '=== FICHIERS PROTÉGÉS : VÉRIFICATION MANUELLE ==='] + proteges
    cheminListeARestaurer.write_text('\n'.join(lignes), encoding='utf-8')
    return True


def validerRepertoires():
    """Valider les entrées avant toute suppression, création ou indexation."""
    for nom, valeur in (
        ('ZONE_FANTOME', ZONE_FANTOME),
        ('REPERTOIRE_SITE_PIRATE', REPERTOIRE_SITE_PIRATE),
        ('REPERTOIRE_SITE_SAIN', REPERTOIRE_SITE_SAIN),
        ('REPERTOIRE_BLANCHIS', REPERTOIRE_BLANCHIS),
    ):
        if not str(valeur).strip():
            raise ValueError(nom + ' est vide dans ScanLimeSurvey_Config.py.')
    if not cheminSain.is_dir():
        raise ValueError('REPERTOIRE_SITE_SAIN introuvable ou non répertoire : ' + str(cheminSain))
    entrees = list(cheminSain.iterdir())
    if len(entrees) == 1:
        entree = entrees[0]
        if entree.is_dir():
            raise ValueError('REPERTOIRE_SITE_SAIN contient un seul dossier : ' + str(entree)
                             + '. Indiquez la racine de l’arborescence LimeSurvey décompressée.')
        extensionsArchives = {'.zip', '.tar', '.gz', '.tgz', '.bz2', '.tbz', '.tbz2', '.xz', '.txz', '.7z', '.rar', '.zst'}
        with entree.open('rb') as fichier:
            signature = fichier.read(8)
        if entree.suffix.lower() in extensionsArchives or signature.startswith((b'PK\x03\x04', b'PK\x05\x06', b'\x1f\x8b', b'7z\xbc\xaf\x27\x1c', b'Rar!', b'BZh', b'\xfd7zXZ\x00')):
            raise ValueError('REPERTOIRE_SITE_SAIN contient une seule archive : ' + str(entree)
                             + '. Décompressez-la et indiquez la racine de l’arborescence LimeSurvey.')
    # Un arbre de dossiers vides ne constitue pas une référence.
    if not any(fichier.is_file()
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
        AncienComplement = cheminRacinePiratage / '_Pour IOC' / ('Analyse complémentaire - limesurvey' + Extension)
        if not SupprimerSortie(AncienComplement, cheminDossierBlanchis):
            raise OSError('Ancien rapport complémentaire verrouillé')
    if not nettoyerSortiesPrecedentes():
        return
    statistiquesCachePirate['refus'] = {}
    cachePirateCharge.clear()
    cachePirateNouveau.clear()
    statistiquesCachePirate.update({'rencontres': 0, 'reprises': 0, 'recalculees': 0, 'sauvegardes': 0})
    for nom, chemin in (('cheminSain', cheminSain), ('cheminPirate', cheminPirate)):
        if not chemin.exists():
            print(colored('ERREUR : ' + nom + ' introuvable : ' + str(chemin), 'red'))
            return

    debut_total = time.perf_counter()

    print(colored('\n*** CACHE DE CALCUL ACTIF : cache du site piraté utilisé uniquement si taille, mtime_ns et signature rapide sont inchangés. Provenance locale automatique ; supprimer le cache pour forcer un recalcul complet après une nouvelle capture. Le contrôle rapide reste partiel. ***', 'yellow', attrs=['bold']))
    cachePirateCharge.update(chargerCache(cheminCachePirate))
    if cachePirateCharge:
        print(colored(str(len(cachePirateCharge)) + ' empreinte(s) chargée(s) depuis ' + str(cheminCachePirate), 'yellow'))

    print(colored('\nIndexation du site sain en cours...', 'blue'))
    fichiersSains, repertoiresSains, dureeIndexation = indexerArborescence(cheminSain, 'Site sain', cheminCacheIndexSain, FORCER_REINDEXATION_SAINE)

    blanchis = chargerEmpreintesBlanchies(cheminDossierBlanchis)
    if blanchis:
        print(colored(str(len(blanchis)) + ' empreinte(s) de fichier(s) blanchi(s) chargée(s) depuis ' + str(cheminDossierBlanchis), 'blue'))
    compteurBlanchis = 0

    print(colored('\nAnalyse du site piraté en cours...', 'blue'))
    fichiersLongueurSeule = set()
    fichiersPirates = {}; repertoiresPirates = set(); repertoiresAjoutesTous = []
    fichiersAjoutesSuspects = []; fichiersAjoutesNonSuspects = []; fichiersModifies = []; fichiersModifiesSuspects = []
    fichiersIllisibles = []; fichiersHtaccessACorriger = []; htaccessRacineFlagge = False
    alertesPrioritaires = []; lignesDetail = []; lignesExcel = [('Type', 'Catégorie', 'Chemin', 'Détail')]
    repertoiresExclusPresents = []
    compteur = 0; debut_analyse = time.perf_counter()

    for dossierCourant, sousDossiers, nomsFichiers in os.walk(cheminPirate):
        dossier = Path(dossierCourant)
        if dossier == cheminPirate:
            repertoiresExclusPresents = [d for d in sousDossiers if d in REPERTOIRES_EXCLUS]
            sousDossiers[:] = [d for d in sousDossiers if d not in REPERTOIRES_EXCLUS]
        for nom in sousDossiers:
            compteur += 1
            if compteur % FREQUENCE_COPIE_SUSPECTS == 0:
                copierFichiersSuspects(set(fichiersAjoutesSuspects + fichiersModifiesSuspects + fichiersHtaccessACorriger))
            if compteur % 2000 == 0:
                print('... ' + str(compteur) + ' éléments analysés (' + formaterDuree(time.perf_counter() - debut_analyse) + ' écoulées)')
            relatif = (dossier / nom).relative_to(cheminPirate).as_posix(); repertoiresPirates.add(relatif)
            if relatif not in repertoiresSains: repertoiresAjoutesTous.append(relatif)
        for nom in nomsFichiers:
            compteur += 1
            if compteur % FREQUENCE_COPIE_SUSPECTS == 0:
                copierFichiersSuspects(set(fichiersAjoutesSuspects + fichiersModifiesSuspects + fichiersHtaccessACorriger))
            if compteur % 2000 == 0: print('... ' + str(compteur) + ' éléments analysés (' + formaterDuree(time.perf_counter() - debut_analyse) + ' écoulées)')
            chemin = dossier / nom; relatif = chemin.relative_to(cheminPirate).as_posix()
            try: h = empreinteFichierPirateAvecRetentative(chemin, relatif)
            except Exception as erreur:
                fichiersPirates[relatif] = 'ILLISIBLE'; fichiersIllisibles.append(relatif); lignesDetail.append('[FICHIER ILLISIBLE] ' + relatif + ' : ' + str(erreur)); lignesExcel.append(('ILLISIBLE', '', relatif, str(erreur))); continue
            fichiersPirates[relatif] = h
            if h in blanchis: compteurBlanchis += 1; continue
            if relatif not in fichiersSains: statut = 'AJOUTÉ'
            elif fichiersSains[relatif] != h: statut = 'MODIFIÉ'; fichiersModifies.append(relatif)
            else: continue
            lignes_diff = lignesModifieesDiff(chemin, cheminSain / relatif) if statut == 'MODIFIÉ' else None
            resultats = rechercherMotifsSuspects(chemin, lignes_diff)
            if possedeExtensionDoubleSuspecte(chemin): resultats.append((0, CATEGORIE_BACKDOOR, 'EXTENSION DOUBLE SUSPECTE', chemin.name))
            resultats = fusionnerAlertesMemeLigne(resultats) if resultats else []
            if not resultats:
                lignesExcel.append((statut, '', relatif, ''))
                if statut == 'AJOUTÉ': fichiersAjoutesNonSuspects.append(relatif)
                continue
            lignesDetail.append('[FICHIER ' + statut + '] ' + relatif)
            categories = set()
            for numero, categorie, motif, extrait in resultats:
                categories.add(categorie); detail = 'ligne ' + str(numero) + ' [' + motif + '] : ' + extrait
                lignesDetail.append('    -> [' + categorie + '] ' + detail); lignesExcel.append((statut, categorie, relatif, detail)); alertesPrioritaires.append((categorie, relatif + ' - ' + detail))
            if categories == {CATEGORIE_LIGNE_LONGUE}: fichiersLongueurSeule.add(relatif)
            if statut == 'MODIFIÉ': fichiersModifiesSuspects.append(relatif)
            else: fichiersAjoutesSuspects.append(relatif)
            if chemin.name == '.htaccess':
                if relatif == '.htaccess': htaccessRacineFlagge = True
                elif categories != {CATEGORIE_LIGNE_LONGUE}: fichiersHtaccessACorriger.append(relatif)
            print(colored('[FICHIER ' + statut + '] ' + relatif, 'red' if CATEGORIE_BACKDOOR in categories else 'yellow'))

    dureeAnalyse = formaterDuree(time.perf_counter() - debut_analyse)
    repertoiresSuspects = sorted(d for d in set(repertoiresAjoutesTous) if any(f == d or f.startswith(d + '/') for f in fichiersAjoutesSuspects))
    repertoiresAjoutesNonSuspects = sorted(set(repertoiresAjoutesTous) - set(repertoiresSuspects))
    repertoiresLocale = sorted(d for d in repertoiresSuspects if estDossierLocalePotentiellementLegitime(d))
    repertoiresAjoutesSuspects = sorted(set(repertoiresSuspects) - set(repertoiresLocale))
    for d in repertoiresAjoutesSuspects: lignesDetail.append('[RÉPERTOIRE ABSENT DE LA RÉFÉRENCE, À VÉRIFIER] ' + d); lignesExcel.append(('REPERTOIRE_A_VERIFIER', '', d, 'Absence de la référence ; aucune quarantaine en bloc'))
    for d in repertoiresLocale: lignesDetail.append('[DOSSIER DE LOCALE AVEC SUSPECT - CONSERVÉ EN BLOC] ' + d)

    rapportPartielReduit, rapportPartielComplet = construireRapportsPartiels(
        alertesPrioritaires,
        lignesDetail,
        fichiersModifies,
        fichiersModifiesSuspects,
        fichiersAjoutesNonSuspects,
        repertoiresAjoutesNonSuspects,
        fichiersIllisibles,
    )
    checkpoint(
        rapportPartielReduit,
        rapportPartielComplet,
        set(fichiersAjoutesSuspects + fichiersModifiesSuspects + fichiersHtaccessACorriger),
        filtrerNiveauSuperieur(repertoiresAjoutesSuspects),
    )

    forts_exclus = set(); faibles_exclus = set(); reps_exclus = set()
    for nomExclu in repertoiresExclusPresents:
        print(colored('\nAnalyse du contenu de ' + nomExclu + ' (scan de code suspect uniquement)...', 'blue'))
        resultat = scannerRepertoireExclu(cheminPirate / nomExclu, blanchis, lignesDetail, lignesExcel, alertesPrioritaires, fichiersHtaccessACorriger)
        forts_exclus |= resultat['forts']; faibles_exclus |= resultat['faibles']; reps_exclus |= resultat['repertoires']; compteurBlanchis += resultat['blanchis']
        rapportPartielReduit, rapportPartielComplet = construireRapportsPartiels(
            alertesPrioritaires,
            lignesDetail,
            fichiersModifies,
            fichiersModifiesSuspects,
            fichiersAjoutesNonSuspects,
            repertoiresAjoutesNonSuspects,
            fichiersIllisibles,
        )
        checkpoint(
            rapportPartielReduit,
            rapportPartielComplet,
            forts_exclus | faibles_exclus | set(fichiersHtaccessACorriger),
            reps_exclus,
        )

    suspects_hash = (set(fichiersAjoutesSuspects) | set(fichiersModifiesSuspects) | forts_exclus) - fichiersLongueurSeule
    empreintesSuspectes = set()
    for relatif in suspects_hash:
        try:
            chemin = cheminPirate / relatif
            if chemin.stat().st_size >= TAILLE_MIN_CORRELATION_DUPLICATA: empreintesSuspectes.add(empreinteFichierPirateAvecRetentative(chemin, relatif))
        except Exception: pass
    fichiersDupliques = detecterDupliques(empreintesSuspectes, blanchis, suspects_hash)
    enregistrerCacheEmpreintes(cheminCachePirate, cachePirateNouveau)
    print('Refus du cache par motif : ' + str(statistiquesCachePirate.get('refus', {})))
    totalCache = statistiquesCachePirate['rencontres']
    tauxCache = round(statistiquesCachePirate['reprises'] * 100 / totalCache, 1) if totalCache else 0.0
    print(colored('\nCache de calcul : cache d\'empreintes du site piraté enregistré (' + str(len(cachePirateNouveau)) + ' fichier(s)) : ' + str(cheminCachePirate), 'yellow'))
    print(colored('Cache pirate : ' + str(statistiquesCachePirate['reprises']) + ' SHA256 repris, ' + str(statistiquesCachePirate['recalculees']) + ' recalculés, taux de réutilisation ' + str(tauxCache) + ' %, ' + str(statistiquesCachePirate['sauvegardes']) + ' sauvegarde(s) intermédiaire(s).', 'yellow'))

    for relatif in fichiersDupliques:
        lignesDetail.append('[FICHIER DUPLIQUÉ SUSPECT] ' + relatif); lignesExcel.append(('FICHIER_DUPLIQUE_SUSPECT', CATEGORIE_BACKDOOR, relatif, 'SHA256 identique à un suspect')); alertesPrioritaires.append((CATEGORIE_BACKDOOR, relatif + ' - SHA256 identique à un suspect'))
    copierFichiersSuspects(fichiersDupliques)

    fichiersManquants = sorted(set(fichiersSains) - set(fichiersPirates)); repertoiresManquants = sorted(repertoiresSains - repertoiresPirates)
    for r in fichiersManquants: lignesExcel.append(('MANQUANT', '', r, ''))
    ratio = len(fichiersManquants) / max(len(fichiersSains), 1)
    listeRestaurationProduite = genererListeRestauration(fichiersModifies)

    repertoiresRetenus = []  # Absence de référence : information, jamais quarantaine en bloc.
    fichiersRetenus = sorted({r for r in (fichiersAjoutesSuspects + sorted(forts_exclus) + fichiersDupliques) if r not in fichiersLongueurSeule and r not in FICHIERS_PROTEGES and Path(r).name != '.htaccess' and not estDansUnDossier(r, repertoiresRetenus)})

    dateMin, dateMax, hist = calculerFenetreCompromission(list(set(fichiersAjoutesSuspects + fichiersAjoutesNonSuspects + fichiersModifies)))
    complet = ["RAPPORT D'ANALYSE - " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Site sain : ' + str(cheminSain), 'Site piraté : ' + str(cheminPirate), 'Blanchiment commun : ' + str(cheminDossierBlanchis), '']
    if alertesPrioritaires: complet += construireBlocPrioritaire(alertesPrioritaires)
    complet += ['=== ÉLÉMENTS SUSPECTS ===', *lignesDetail, '', '=== FICHIERS MODIFIÉS SANS ALERTE ===', *sorted(set(fichiersModifies) - set(fichiersModifiesSuspects)), '', '=== FICHIERS AJOUTÉS SANS ALERTE ===', *(sorted(fichiersAjoutesNonSuspects) or ['Aucun']), '', '=== RÉPERTOIRES AJOUTÉS SANS SUSPECT ===', *(repertoiresAjoutesNonSuspects or ['Aucun']), '', '=== RÉPERTOIRES MANQUANTS ===', *(repertoiresManquants or ['Aucun']), '', '=== FICHIERS MANQUANTS ===', *(fichiersManquants or ['Aucun']), '', '=== FICHIERS ILLISIBLES ===', *(fichiersIllisibles or ['Aucun']), '', '=== FENÊTRE DE COMPROMISSION ===']
    if dateMin:
        complet += ['Première : ' + dateMin.strftime('%Y-%m-%d %H:%M:%S'), 'Dernière : ' + dateMax.strftime('%Y-%m-%d %H:%M:%S')]
        complet += ['  ' + jour + ' : ' + str(n) for jour, n in hist.items()]
    else: complet += ['Aucune date exploitable']
    complet += ['', '=== RÉSUMÉ ===', 'Fichiers ajoutés suspects : ' + str(len(fichiersAjoutesSuspects)), 'Fichiers modifiés : ' + str(len(fichiersModifies)) + ' dont ' + str(len(fichiersModifiesSuspects)) + ' avec alerte', 'Hors comparaison forts : ' + str(len(forts_exclus)), 'Hors comparaison faibles : ' + str(len(faibles_exclus)), 'Doublons SHA256 suspects : ' + str(len(fichiersDupliques)), 'Fichiers manquants : ' + str(len(fichiersManquants)), 'Fichiers blanchis : ' + str(compteurBlanchis), 'Durée indexation : ' + dureeIndexation, 'Durée analyse : ' + dureeAnalyse, 'Durée totale : ' + formaterDuree(time.perf_counter() - debut_total)]
    totalCache = statistiquesCachePirate['rencontres']
    tauxCache = round(statistiquesCachePirate['reprises'] * 100 / totalCache, 1) if totalCache else 0.0
    complet += ['Cache pirate : ' + str(statistiquesCachePirate['reprises']) + ' SHA256 repris, ' + str(statistiquesCachePirate['recalculees']) + ' recalculés, taux de réutilisation ' + str(tauxCache) + ' %, ' + str(statistiquesCachePirate['sauvegardes']) + ' sauvegarde(s) intermédiaire(s)']
    if ratio > SEUIL_RATIO_FICHIERS_MANQUANTS: complet += ['ATTENTION : ' + str(round(ratio * 100, 1)) + '% de la référence manque : vérifier la version saine.']

    reduit = ["RAPPORT D'ANALYSE - " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Site sain : ' + str(cheminSain), 'Site piraté : ' + str(cheminPirate), '']
    if alertesPrioritaires: reduit += construireBlocPrioritaire(alertesPrioritaires)
    reduit += ['=== ÉLÉMENTS SUSPECTS ===', *lignesDetail, '', '=== RÉSUMÉ ===', 'Ajoutés suspects : ' + str(len(fichiersAjoutesSuspects)), 'Modifiés avec alerte : ' + str(len(fichiersModifiesSuspects)), 'Hors comparaison forts : ' + str(len(forts_exclus)), 'Hors comparaison faibles : ' + str(len(faibles_exclus)), 'Doublons : ' + str(len(fichiersDupliques))]
    cheminRapport.write_text('\n'.join(reduit), encoding='utf-8')
    cheminRapportComplet.write_text('\n'.join(complet), encoding='utf-8')

    # CRITÈRE DE "RÉSULTAT RÉEL" : PAS JUSTE len(lignesExcel) > 1 (PRESQUE TOUJOURS VRAI EN PRATIQUE, CHAQUE FICHIER
    # AJOUTÉ/MODIFIÉ MÊME SANS ALERTE GÉNÈRE UNE LIGNE) - BUG RÉEL CONFIRMÉ ET CORRIGÉ, LE CLASSEUR N'ÉTAIT DONC QUASI
    # JAMAIS SUPPRIMÉ EN PRATIQUE. ON NE GARDE LE CLASSEUR QUE S'IL Y A AU MOINS UNE VRAIE LIGNE SUSPECTE
    TYPES_TOUJOURS_SUSPECTS = {'HORS_COMPARAISON', 'REPERTOIRE_A_VERIFIER', 'FICHIER_DUPLIQUE_SUSPECT', 'ILLISIBLE', 'MANQUANT'}
    resultatsReelsSuspects = any(ligne[0] in TYPES_TOUJOURS_SUSPECTS or (ligne[0] in ('AJOUTÉ', 'MODIFIÉ', 'EXTENSION_TIERCE') and ligne[3]) for ligne in lignesExcel[1:])
    try:
        if resultatsReelsSuspects:
            enregistrerRapportExcel(lignesExcel)
            print(colored('Export Excel enregistré : ' + str(cheminRapportExcel), 'green'))
        else:
            # AUCUN RÉSULTAT RÉELLEMENT SUSPECT : UN CLASSEUR SANS VALEUR EST SUPPRIMÉ PLUTÔT QUE LAISSÉ EN PLACE
            if supprimerSortieRobuste(cheminRapportExcel):
                print(colored('Aucun résultat suspect à exporter : ' + str(cheminRapportExcel) + ' supprimé (sans contenu utile).', 'green'))
            else:
                print(colored('ATTENTION : le classeur sans contenu utile subsiste car sa suppression a échoué : ' + str(cheminRapportExcel), 'red'))
    except Exception as erreurExcel:
        print(colored("ERREUR : impossible d'écrire l'export Excel dans " + str(cheminRapportExcel) + ' (' + str(erreurExcel) + ').', 'red'))

    dureeTotale = formaterDuree(time.perf_counter() - debut_total)
    print('Analyse terminée : ' + str(compteur) + ' éléments traités en ' + dureeAnalyse + '.')
    print(
        'Résumé : '
        + str(len(repertoiresRetenus)) + ' répertoires proposés à la quarantaine en bloc (+ '
        + str(len(repertoiresAjoutesNonSuspects)) + ' sans, non proposés, + '
        + str(len(repertoiresLocale)) + ' dossier(s) de locale épargné(s) en bloc), '
        + str(len(fichiersAjoutesSuspects)) + ' fichiers ajoutés avec motif suspect (+ '
        + str(len(fichiersAjoutesNonSuspects)) + ' sans, non proposés), '
        + str(len(fichiersModifies)) + ' fichiers modifiés (dont '
        + str(len(fichiersModifiesSuspects)) + ' avec motif suspect), '
        + str(len(fichiersManquants)) + ' fichiers manquants, '
        + str(len(fichiersIllisibles)) + ' fichiers illisibles.'
    )
    print('Durée totale : ' + dureeTotale + ' (indexation : ' + dureeIndexation + ', analyse : ' + dureeAnalyse + ').')
    print(colored('Rapport enregistré : ' + str(cheminRapport), 'green'))
    if listeRestaurationProduite:
        print(colored('Liste des fichiers à restaurer enregistrée : ' + str(cheminListeARestaurer), 'green'))
    else:
        print(colored('Aucun fichier modifié à restaurer : ' + cheminListeARestaurer.name + ' non généré.', 'green'))

    print(colored('\nGénération du script de nettoyage SSH en cours...', 'blue'))

    nbFichiersCopies = copierFichiersSuspects(
        set(fichiersAjoutesSuspects + fichiersModifiesSuspects + fichiersHtaccessACorriger + fichiersDupliques)
        | forts_exclus
        | faibles_exclus,
        repertoiresRetenus
    )
    print(colored(
        str(nbFichiersCopies) + ' fichier(s) suspect(s) copié(s) dans '
        + str(cheminDossierSuspectsArborescence) + ' et '
        + str(cheminDossierSuspectsCumul),
        'blue'
    ))

    try:
        nbFichiersGestion = genererGestionFichiersSuspects()
        if nbFichiersGestion:
            print(colored(
                'Gestion des fichiers suspects enregistrée : ' + str(cheminGestionFichiersSuspects)
                + ' (' + str(nbFichiersGestion) + ' fichier(s))',
                'green'
            ))
        else:
            suppressionArborescence = supprimerDossierSiSansFichier(cheminDossierSuspectsArborescence)
            suppressionCumul = supprimerDossierSiSansFichier(cheminDossierSuspectsCumul)
            if not cheminDossierSuspectsArborescence.exists() and not cheminDossierSuspectsCumul.exists():
                print(colored(
                    'Aucun fichier suspect à évaluer manuellement : aucun classeur de gestion ni dossier suspect vide conservé.',
                    'green'
                ))
            else:
                print(colored(
                    'ATTENTION : aucun fichier suspect n\'a été trouvé, mais au moins un dossier suspect vide n\'a pas pu être supprimé.',
                    'red'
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

    elementsNettoyageSSH = repertoiresRetenus + fichiersRetenus
    if elementsNettoyageSSH:
        genererScriptSSH(elementsNettoyageSSH)
        print(colored(
            'Script SSH généré : ' + str(cheminScriptSSH) + ' (' + str(len(elementsNettoyageSSH)) + ' élément(s))',
            'green'
        ))
    else:
        if supprimerSortieRobuste(cheminScriptSSH):
            print(colored('Aucune cible de nettoyage : aucun script ' + cheminScriptSSH.name + ' généré.', 'green'))
        else:
            print(colored('ATTENTION : aucune cible de nettoyage, mais l\'ancien script ' + cheminScriptSSH.name + ' n\'a pas pu être supprimé.', 'red'))

    genererScriptSSHHtaccessStandard(repertoiresSains, repertoiresPirates)
    print(colored('Script SSH de standardisation .htaccess généré : ' + str(cheminScriptSSHHtaccess), 'green'))

    genererScriptSSHChmod()
    print(colored('Script SSH de restriction CHMOD généré : ' + str(cheminScriptSSHChmod), 'green'))

    print('')
    print(colored('Passer tous les répertoires en 755 si besoin :', 'yellow'))
    print('cd ' + CHEMIN_SITE_DISTANT)
    print('find . -type d -exec chmod 755 {} \\;')

    print('')
    print(colored('Passer tous fichier en 644 si besoin :', 'yellow'))
    print('cd ' + CHEMIN_SITE_DISTANT)
    print('find . -type f -exec chmod 644 {} \\;')

    print('')
    print(colored("Rappels de l'exécution des scripts SSH :", 'yellow'))
    if elementsNettoyageSSH:
        print('1. Uploadez ' + cheminScriptSSH.name + ' en SSH à la racine de votre home Infomaniak, puis : chmod +x ' + cheminScriptSSH.name)
        print('2. Lancez-le sans argument(./' + cheminScriptSSH.name + '), vérifiez la liste affichée, puis relancez avec --executer et tapez CONFIRMER')
        print('3. Vérifiez ensuite que le site fonctionne normalement')
    else:
        print('Aucun script de nettoyage SSH : aucune cible de nettoyage détectée.')
    print(cheminScriptSSHHtaccess.name + ' standardise les .htaccess hors racine, avec sauvegarde préalable des originaux')
    print(cheminScriptSSHChmod.name + ' applique la restriction CHMOD en dernier ; restaurez 755/644 avant une mise à jour ou une opération d’administration nécessitant l’écriture')

    print('')
    print(colored('RAPPEL : sous LimeSurvey, ' + FICHIER_CONFIG_BDD + ' doit être en CHMOD 444 (lecture seule), et non 644.', 'yellow'))

    if FICHIER_CONFIG_BDD in fichiersAjoutesSuspects or FICHIER_CONFIG_BDD in fichiersAjoutesNonSuspects:
        statutConfig = 'détecté comme AJOUTÉ (absent de la référence saine)'
    elif FICHIER_CONFIG_BDD in fichiersModifies:
        statutConfig = 'détecté comme MODIFIÉ par rapport à la référence saine'
    else:
        statutConfig = 'non signalé dans cette analyse'

    print(colored(
        'RAPPEL : ' + FICHIER_CONFIG_BDD + ' (' + statutConfig + ') ne doit jamais être remplacé ni supprimé, en SSH ou autrement : '
        'il contient les identifiants de connexion à la base. Ce fichier est exclu des scripts de quarantaine générés et doit être vérifié et géré manuellement.',
        'yellow'
    ))

    versionLimeSurveyDetectee = detecterVersionCMS()
    if versionLimeSurveyDetectee:
        plagePHP = next((plage for prefixe, plage in PLAGES_PHP_PAR_VERSION_LS.items() if versionLimeSurveyDetectee.startswith(prefixe)), None)
    else:
        plagePHP = None

    if versionLimeSurveyDetectee and plagePHP:
        print(colored(
            'RAPPEL : LimeSurvey ' + versionLimeSurveyDetectee + ' (détecté depuis la référence saine) est supporté de PHP '
            + plagePHP[0] + ' à PHP ' + plagePHP[1]
            + ' au maximum (documentation officielle) : vérifiez la version PHP configurée sur votre hébergement Infomaniak et ne dépassez pas ce plafond.',
            'yellow'
        ))
    elif versionLimeSurveyDetectee:
        print(colored(
            'ATTENTION : version LimeSurvey ' + versionLimeSurveyDetectee
            + ' détectée mais absente de PLAGES_PHP_PAR_VERSION_LS : complétez la table ou vérifiez manuellement la plage PHP supportée dans la documentation officielle.',
            'yellow'
        ))
    else:
        print(colored(
            'ATTENTION : impossible de détecter la version LimeSurvey depuis ' + str(cheminSain)
            + ' : vérifiez manuellement la plage PHP supportée.',
            'yellow'
        ))

    if htaccessRacineFlagge:
        print('')
        print(colored('=== ALERTE .HTACCESS RACINE ===', 'yellow'))
        print(colored(
            "Le .htaccess à la racine du site piraté a été détecté MODIFIÉ ou suspect, mais n'est volontairement PAS inclus dans les scripts automatiques : comparez-le manuellement à la référence saine.",
            'yellow'
        ))


    # CONSERVE AUSSI LES RAPPELS SPÉCIFIQUES LIMESURVEY DANS LES DEUX RAPPORTS TEXTE.
    rappelsSpecifiques = []
    rappelsSpecifiques.append('RAPPEL : sous LimeSurvey, ' + FICHIER_CONFIG_BDD + ' doit être en CHMOD 444 (lecture seule), et non 644.')
    rappelsSpecifiques.append(
        'RAPPEL : ' + FICHIER_CONFIG_BDD + ' (' + statutConfig + ') ne doit jamais être remplacé ni supprimé, en SSH ou autrement : '
        'il contient les identifiants de connexion à la base. Ce fichier est exclu des scripts de quarantaine générés et doit être vérifié et géré manuellement.'
    )
    if versionLimeSurveyDetectee and plagePHP:
        rappelsSpecifiques.append(
            'RAPPEL : LimeSurvey ' + versionLimeSurveyDetectee + ' est supporté de PHP '
            + plagePHP[0] + ' à PHP ' + plagePHP[1] + ' au maximum.'
        )
    elif versionLimeSurveyDetectee:
        rappelsSpecifiques.append(
            'ATTENTION : version LimeSurvey ' + versionLimeSurveyDetectee
            + ' absente de PLAGES_PHP_PAR_VERSION_LS : vérification manuelle requise.'
        )
    else:
        rappelsSpecifiques.append(
            'ATTENTION : version LimeSurvey indétectable depuis la référence saine : vérification manuelle de PHP requise.'
        )
    if htaccessRacineFlagge:
        rappelsSpecifiques.append(
            'ALERTE .HTACCESS RACINE : fichier détecté modifié/suspect, jamais corrigé automatiquement ; comparaison manuelle avec la référence saine requise.'
        )

    blocRappels = '\n\n=== RAPPELS ET ALERTES OPÉRATIONNELLES ===\n' + '\n'.join(rappelsSpecifiques)
    for cheminRapportCible in (cheminRapport, cheminRapportComplet):
        try:
            with cheminRapportCible.open('a', encoding='utf-8') as fichierRapport:
                fichierRapport.write(blocRappels)
        except Exception as erreurAjout:
            print(colored(
                "ERREUR : impossible d'ajouter les rappels au rapport dans " + str(cheminRapportCible) + ' (' + str(erreurAjout) + ').',
                'red'
            ))

    if ANALYSES_COMPLEMENTAIRES:
        AnalyserComplements(cheminPirate, cheminRacinePiratage / '_Pour IOC', 'limesurvey', blanchis, fichiersAjoutesSuspects + fichiersModifiesSuspects)

if __name__ == '__main__':
    try:
        analyser()
    except (ValueError, OSError) as erreur:
        print(colored('ERREUR : ' + str(erreur), 'red'))
        raise SystemExit(1)
