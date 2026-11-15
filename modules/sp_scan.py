import os
import re
import time
import math
import json
import shlex
import shutil
import hashlib
import statistics
import stat
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
try:
    from termcolor import colored
except ImportError:
    # La couleur du terminal est facultative.
    def colored(texte, *args, **kwargs):
        return texte

from modules.qualification_alertes import CATEGORIE_LIGNE_LONGUE, priorite_categorie, fusionner_alertes
from modules.chemins_analyses import valider_destination
from modules.motifs_recherche import backdoorsSuspects, chainesSuspects, MOTIFS_EXCLUS_FICHIERS_LANGUE
from modules.fonctions_generiques import exporterExcelMisEnForme, commandeBlanchimentFichier

# =============================================================================
# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
# =============================================================================

# Supprimer le cache pour imposer un recalcul complet des empreintes.
# Tant que le contenu de cheminSite ne change pas, le cache est neutre (mêmes
# résultats, plus vite). La réutilisation d'un SHA256 exige taille + mtime en
# nanosecondes + signature rapide (début/milieu/fin du fichier) identiques :
# cela réduit fortement le risque de timestomping par rapport à taille+mtime
# seul, sans être une garantie absolue contre une modification délibérée
# limitée à une zone non échantillonnée.
from modules.maintenance import SupprimerSortie, HachageFichier, SignatureRapide, EcrireJsonAtomique
from modules.analyses_complementaires import ObfuscationLongue


# =============================================================================
# CONFIGURATION DU SITE SCANPUR
# =============================================================================


def configurer(configuration, dossier_configuration=None, *, origine_execution='autonome'):
    """Configurer les trois chemins avant le lancement, sans lire d'autre config."""
    global ZONE_FANTOME, REPERTOIRE_SITE_PIRATE, REPERTOIRE_BLANCHIS
    global NOM_SCAN, NOM_PROGRAMME, NOM_SITE
    global ORIGINE_EXECUTION
    global cheminTravail
    global cheminSite
    global CHEMIN_DOSSIER_BLANCHIS
    global cheminAnalyse
    global cheminRacineAnalyse
    global cheminRapport
    global cheminRapportExcel
    global cheminDossierSuspectsArborescence
    global cheminDossierSuspectsCumul
    global cheminGestionFichiersSuspects
    global cheminScriptSSH
    global cheminScriptSSHHtaccess
    global cheminDossierIOC
    global cheminIOCExcel
    global cheminIOCJson
    global cheminIOCDoublons
    global cheminCachePirate
    ZONE_FANTOME = configuration.ZONE_FANTOME
    REPERTOIRE_SITE_PIRATE = configuration.REPERTOIRE_SITE_PIRATE
    REPERTOIRE_BLANCHIS = configuration.REPERTOIRE_BLANCHIS
    base = Path(dossier_configuration).resolve() if dossier_configuration else Path(configuration.__file__).resolve().parent
    NOM_SCAN = 'ScanPur'
    NOM_PROGRAMME = 'ScanPur'
    NOM_SITE = configuration.site
    if origine_execution not in ('autonome', 'interface'):
        raise ValueError('Origine d’exécution ScanPur inconnue.')
    ORIGINE_EXECUTION = 'mode autonome' if origine_execution == 'autonome' else 'interface'
    cheminTravail = resoudreRepertoire(ZONE_FANTOME, base)
    cheminSite = resoudreRepertoire(REPERTOIRE_SITE_PIRATE, cheminTravail)
    CHEMIN_DOSSIER_BLANCHIS = resoudreRepertoire(REPERTOIRE_BLANCHIS, cheminTravail)
    cheminRacineAnalyse = cheminTravail / (cheminSite.name + ' - Diagnostics')
    cheminAnalyse = cheminRacineAnalyse / 'ScanPur'
    cheminRapport = (
        cheminAnalyse
        / 'ScanPur - Rapport Analyse.txt'.replace('ScanPur', NOM_SCAN)
    )
    cheminRapportExcel = (
        cheminAnalyse
        / 'ScanPur - Rapport Analyse.xlsx'.replace('ScanPur', NOM_SCAN)
    )
    cheminDossierSuspectsArborescence = (
        cheminAnalyse
        / '_Fichiers Suspects Arborescence - ScanPur'.replace('ScanPur', NOM_SCAN)
    )
    cheminDossierSuspectsCumul = (
        cheminAnalyse
        / '_Fichiers Suspects Cumul - ScanPur'.replace('ScanPur', NOM_SCAN)
    )
    cheminGestionFichiersSuspects = (
        cheminAnalyse
        / '_Fichiers Suspects Gestion ScanPur.xlsx'.replace('ScanPur', NOM_PROGRAMME)
    )
    cheminScriptSSH = (
        cheminAnalyse
        / 'ScanPur - Nettoyage.ztxt'
    )
    cheminScriptSSHHtaccess = (
        cheminAnalyse
        / 'ScanPur_NettoyageHtaccess.sh'.replace('ScanPur', NOM_PROGRAMME)
    )
    cheminDossierIOC = cheminAnalyse / '_Pour IOC'
    cheminIOCExcel = cheminDossierIOC / 'ScanPur - Hachages IOC.xlsx'.replace('ScanPur', NOM_SCAN)
    cheminIOCJson = cheminDossierIOC / 'ScanPur - IOC.json'.replace('ScanPur', NOM_SCAN)
    cheminIOCDoublons = cheminDossierIOC / 'ScanPur - Doublons Hash.txt'.replace('ScanPur', NOM_SCAN)
    cheminCachePirate = (
        cheminRacineAnalyse
        / '_Cache Index Site Piraté - ScanPur.json'.replace('ScanPur', NOM_SCAN)
    )


def resoudreRepertoire(valeur, base):
    chemin = Path(valeur).expanduser()
    return (chemin if chemin.is_absolute() else base / chemin).resolve()


def validerRepertoires():
    """Vérifier les entrées avant toute création ou suppression de sortie."""
    if not cheminTravail.is_dir():
        raise ValueError('Répertoire de travail introuvable : ' + str(cheminTravail))
    for nom, chemin in (
        ('site piraté', cheminSite),
        ('fichiers blanchis', CHEMIN_DOSSIER_BLANCHIS),
    ):
        if not chemin.is_relative_to(cheminTravail) or chemin == cheminTravail:
            raise ValueError('Le répertoire ' + nom + ' doit être dans le répertoire de travail.')
        if not chemin.is_dir():
            raise ValueError('Répertoire ' + nom + ' introuvable : ' + str(chemin))
    repertoires = (cheminSite, CHEMIN_DOSSIER_BLANCHIS, cheminRacineAnalyse.resolve())
    for index, premier in enumerate(repertoires):
        for second in repertoires[index + 1:]:
            if premier.is_relative_to(second) or second.is_relative_to(premier):
                raise ValueError('Les répertoires du site, des blanchis et de l’analyse doivent être distincts et non imbriqués.')
    valider_destination(cheminRacineAnalyse, cheminAnalyse, cheminTravail)


# =============================================================================
# SPÉCIFICITÉS PAR CMS
# =============================================================================

CONFIG_SYSTEMES = {
    'autre': {
        'fichiers_proteges': set(),
        'segments_vendor': {'vendor'},
    },
    'joomla': {
        'fichiers_proteges': {'configuration.php'},
        'segments_vendor': {'vendor'},
    },
    'limesurvey': {
        'fichiers_proteges': {'application/config/config.php'},
        'segments_vendor': {'vendor'},
    },
    'owncloud': {
        'fichiers_proteges': {'config/config.php'},
        'segments_vendor': {'vendor', '3rdparty'},
    },
}

# Sans profil à renseigner, conserver les protections de tous les CMS connus.
FICHIERS_PROTEGES = set().union(*(
    configuration['fichiers_proteges'] for configuration in CONFIG_SYSTEMES.values()
))
SEGMENTS_VENDOR = set().union(*(
    configuration['segments_vendor'] for configuration in CONFIG_SYSTEMES.values()
))

# ScanPur regarde tout par défaut. La liste reste modifiable manuellement.
REPERTOIRES_EXCLUS = set()


# =============================================================================
# PARAMÈTRES DU SCAN
# =============================================================================

extensionsAInspecter = {
    '.php',
    '.phtml',
    '.phar',
    '.js',
    '.html',
    '.htm',
}

EXTENSIONS_FEUILLES_DE_STYLE = {
    '.css',
    '.scss',
    '.sass',
    '.less',
}

BALISES_PHP = [
    r'<\?php',
    r'<\?=',
    r'<%\s*eval',
]

SIGNATURES_ARCHIVE_DEGUISEES = {
    b'PK\x03\x04': 'ARCHIVE ZIP (PK\\x03\\x04)',
}

EXTENSIONS_ARCHIVES_LEGITIMES = {
    '.zip',
    '.docx',
    '.xlsx',
    '.pptx',
    '.jar',
}

SIGNATURES_BINAIRES = {
    '.jpg': [b'\xff\xd8\xff'],
    '.jpeg': [b'\xff\xd8\xff'],
    '.png': [b'\x89PNG\r\n\x1a\n'],
    '.gif': [b'GIF87a', b'GIF89a'],
    '.pdf': [b'%PDF-'],
    '.zip': [b'PK\x03\x04', b'PK\x05\x06'],
    '.docx': [b'PK\x03\x04'],
    '.xlsx': [b'PK\x03\x04'],
    '.pptx': [b'PK\x03\x04'],
    '.jar': [b'PK\x03\x04'],
    '.gz': [b'\x1f\x8b'],
    '.ico': [b'\x00\x00\x01\x00'],
    '.bmp': [b'BM'],
    '.webp': [b'RIFF'],
    '.woff': [b'wOFF'],
    '.woff2': [b'wOF2'],
    '.ttf': [b'\x00\x01\x00\x00', b'true'],
    '.otf': [b'OTTO'],
    '.mp3': [b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'],
    '.mp4': [b'\x00\x00\x00'],
    '.doc': [b'\xd0\xcf\x11\xe0'],
    '.xls': [b'\xd0\xcf\x11\xe0'],
    '.ppt': [b'\xd0\xcf\x11\xe0'],
}

NOMS_FICHIERS_DOCUMENTATION = {
    'readme',
    'changelog',
    'license',
    'licence',
    'install',
    'installing',
    'upgrading',
    'upgrade',
    'contributing',
    'authors',
    'notice',
    'copying',
    'history',
    'todo',
    'news',
    'security',
    'code_of_conduct',
}

EXTENSIONS_DOCUMENTATION = {
    '.txt',
    '.md',
    '.rst',
    '.adoc',
    '.bat',
}

# Valeur propre à ScanPur : le scan n'a pas de référence saine et parcourt tout.
TAILLE_MAX_SCAN_OCTETS = 300_000

LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS = 5_000
SEUIL_LONGUEUR_LIGNE_SUSPECTE = 800


LONGUEUR_MIN_TOKEN_ENTROPIE = 40
SEUIL_ENTROPIE_SUSPECTE = 5.0
MOTIF_TOKEN_ENCODE = re.compile(
    r'[A-Za-z0-9+/=]{'
    + str(LONGUEUR_MIN_TOKEN_ENTROPIE)
    + r',}'
)

NOMBRE_MIN_FICHIERS_POUR_ANOMALIE = 5
SEUIL_ECART_JOURS_ANOMALIE_DATE = 30

TAILLE_MIN_CORRELATION_DUPLICATA = 200
FREQUENCE_CHECKPOINT = 2_000
LIMITE_SUSPECTS_PRIORITAIRES = 40

# Taille (en octets) de chaque bloc échantillonné par la signature rapide
# (début/milieu/fin du fichier), et fréquence (en nombre de fichiers rencontrés)
# DE LA SAUVEGARDE DE SECOURS DU CACHE PIRATE PENDANT L'EXÉCUTION.
TAILLE_BLOC_SIGNATURE_RAPIDE = 4_096
FREQUENCE_SAUVEGARDE_CACHE_PIRATE = 5_000

CATEGORIE_BACKDOOR = 'BACKDOOR'
CATEGORIE_CHAINE_SUSPECTE = 'CHAINE SUSPECTE'
CATEGORIE_SPAM_SEO = 'SPAM SEO'

MOTIF_CHAINE_EXCLU_SPAM = r'\bsuspected\b'
MOTIFS_CHAINES_SPAM_PRIORITAIRE = (
    set(chainesSuspects)
    - {MOTIF_CHAINE_EXCLU_SPAM}
)

# Correction ciblée des seuls .htaccess signalés par ScanPur.
CONTENU_HTACCESS_SECURISE = '''# BLOCAGE D'ACCÈS AU RÉPERTOIRE

<IfModule mod_authz_core.c>
Require all denied
</IfModule>

<IfModule !mod_authz_core.c>
Order Allow,Deny
Deny from all
</IfModule>

Options -Indexes -ExecCGI -FollowSymLinks
'''

_ETAT_COPIE = {
    'fichiers': set(),
    'occurrences': {},
}


# =============================================================================
# OUTILS GÉNÉRAUX
# =============================================================================

def formaterDuree(secondes):
    if secondes < 60:
        return str(round(secondes, 1)) + 's'
    minutes, reste = divmod(int(secondes), 60)
    return str(minutes) + 'min ' + str(reste) + 's'


def calculerHachageFichier(chemin):
    try:
        return HachageFichier(chemin)
    except Exception:
        return None


def chargerCacheHachages(cheminCache):
    if not cheminCache.exists():
        return {}
    try:
        cache = json.loads(cheminCache.read_text(encoding='utf-8'))
        return cache if isinstance(cache, dict) else {}
    except Exception:
        return {}


def enregistrerCacheHachages(cheminCache, cache):
    EcrireJsonAtomique(cheminCache, cache)


def calculerSignatureRapideFichier(chemin, taille):
    return SignatureRapide(chemin, taille, TAILLE_BLOC_SIGNATURE_RAPIDE)


# CACHE D'EMPREINTES DU SITE PIRATÉ (IDENTITÉ ET VALIDITÉ REQUISES), ALIMENTÉ PAR TOUS LES
# APPELS À calculerHachageFichierAvecCache : BOUCLE PRINCIPALE ET CORRÉLATION
# SHA256, LES CLÉS ÉTANT DES CHEMINS RELATIFS AU SITE DANS LES DEUX CAS.
cachePirateCharge = {}
cachePirateNouveau = {}
statistiquesCachePirate = {
    'rencontres': 0,
    'reprises': 0,
    'recalculees': 0,
    'sauvegardes': 0,
}


# REPREND UNIQUEMENT LES EMPREINTES D'UNE MÊME CAPTURE DÉCLARÉE.
def calculerHachageFichierAvecCache(chemin, relatif):
    try:
        identite = chemin.stat()
        signature = calculerSignatureRapideFichier(chemin, identite.st_size)
        criteres = {
            'version': 1,
            'site': str(cheminSite),
            'taille': identite.st_size,
            'mtime_ns': identite.st_mtime_ns,
            'ctime_ns': identite.st_ctime_ns,
            'signature': signature,
        }
        statistiquesCachePirate['rencontres'] += 1
        entree = cachePirateNouveau.get(relatif, cachePirateCharge.get(relatif))
        if (
            signature is not None
            and isinstance(entree, dict)
            and all(entree.get(cle) == valeur for cle, valeur in criteres.items())
            and re.fullmatch(r'[0-9a-f]{64}', str(entree.get('hachage', '')))
        ):
            valeur = entree['hachage']
            statistiquesCachePirate['reprises'] += 1
        else:
            valeur = calculerHachageFichier(chemin)
            statistiquesCachePirate['recalculees'] += 1
        apres = chemin.stat()
        if valeur and (
            identite.st_size, identite.st_mtime_ns, identite.st_ctime_ns
        ) == (apres.st_size, apres.st_mtime_ns, apres.st_ctime_ns):
            cachePirateNouveau[relatif] = dict(criteres, hachage=valeur)
    except OSError:
        return None
    if statistiquesCachePirate['rencontres'] % FREQUENCE_SAUVEGARDE_CACHE_PIRATE == 0:
        try:
            cacheProvisoire = dict(cachePirateCharge)
            cacheProvisoire.update(cachePirateNouveau)
            enregistrerCacheHachages(cheminCachePirate, cacheProvisoire)
            statistiquesCachePirate['sauvegardes'] += 1
        except OSError:
            statistiquesCachePirate.setdefault('refus', {})['publication_impossible'] = statistiquesCachePirate.get('refus', {}).get('publication_impossible', 0) + 1
    return valeur

def chargerEmpreintesDossierBlanchi(dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    empreintes = set()
    nombreFichiers = 0
    nombreEchecs = 0

    for chemin in dossier.rglob('*'):
        if not chemin.is_file():
            continue

        nombreFichiers += 1
        hachage = calculerHachageFichier(chemin)

        if hachage:
            empreintes.add(hachage.lower())
        else:
            nombreEchecs += 1

    statistiques = {
        'fichiers': nombreFichiers,
        'empreintes_uniques': len(empreintes),
        'doublons': max(
            0,
            nombreFichiers
            - len(empreintes)
            - nombreEchecs,
        ),
        'echecs': nombreEchecs,
    }

    return empreintes, statistiques


def possedeExtensionDoubleSuspecte(chemin):
    suffixes = [suffixe.lower() for suffixe in chemin.suffixes]

    finalesEcartees = {
        '.map',
        '.pubkey',
        '.asc',
        '.org',
    }

    if (
        len(suffixes) < 2
        or suffixes[-1] in finalesEcartees
    ):
        return False

    return (
        any(
            suffixe in extensionsAInspecter
            for suffixe in suffixes[:-1]
        )
        and suffixes[-1] not in extensionsAInspecter
    )


def possedeNomAleatoireSuspect(chemin):
    if chemin.suffix.lower() != '.php':
        return False

    nom = chemin.stem

    if not re.fullmatch(r'[A-Za-z]{6,9}', nom):
        return False

    if nom.lower() == nom or nom.upper() == nom:
        return False

    if any(caractere in 'aeiouAEIOU' for caractere in nom):
        return False

    transitions = sum(
        1
        for a, b in zip(nom, nom[1:])
        if a.islower() != b.islower()
    )

    return (
        transitions / max(len(nom) - 1, 1)
        >= 0.4
    )


def estPhpCache(chemin):
    return (
        chemin.suffix.lower() == '.php'
        and chemin.name.startswith('.')
    )


def estCheminVendor(relatif):
    segments = set(relatif.lower().split('/'))
    return bool(segments & SEGMENTS_VENDOR)


# DÉTECTE LES FICHIERS DE CACHE PHP GÉNÉRÉS PAR JOOMLA.
def estCacheJoomla(chemin):
    if chemin.suffix.lower() != '.php':
        return False

    if not re.fullmatch(
        r'[0-9a-f]{32}-cache-.+-[0-9a-f]{32}\.php',
        chemin.name.lower(),
    ):
        return False

    try:
        with chemin.open('rb') as fichier:
            entete = fichier.read(100)
    except Exception:
        return False

    return entete.startswith(
        b'<?php die("Access Denied"); ?>#x#'
    )


def possedeShebangPhp(chemin):
    try:
        with chemin.open(
            'r',
            encoding='utf-8',
            errors='ignore',
        ) as fichier:
            premiereLigne = fichier.readline()
    except Exception:
        return False

    return (
        premiereLigne.startswith('#!')
        and 'php' in premiereLigne.lower()
    )


def estBinaireCoherentAvecExtension(chemin):
    signatures = SIGNATURES_BINAIRES.get(
        chemin.suffix.lower()
    )

    if not signatures:
        return False

    try:
        with chemin.open('rb') as fichier:
            entete = fichier.read(16)
    except Exception:
        return False

    if chemin.suffix.lower() == '.webp':
        return (
            entete.startswith(b'RIFF')
            and entete[8:12] == b'WEBP'
        )

    return any(
        entete.startswith(signature)
        for signature in signatures
    )


def estFichierDocumentation(chemin):
    return (
        chemin.stem.lower()
        in NOMS_FICHIERS_DOCUMENTATION
        or chemin.suffix.lower()
        in EXTENSIONS_DOCUMENTATION
    )


def estFichierLangueOuTraduction(relatif):
    # Comportement historique ScanPur/Joomla : seulement .ini sous language/.
    segments = relatif.lower().split('/')
    return (
        relatif.lower().endswith('.ini')
        and 'language' in segments
    )


def calculerEntropieShannon(texte):
    if not texte:
        return 0.0

    compteurs = {}
    for caractere in texte:
        compteurs[caractere] = (
            compteurs.get(caractere, 0)
            + 1
        )

    longueur = len(texte)
    entropie = 0.0

    for occurrences in compteurs.values():
        probabilite = occurrences / longueur
        entropie -= (
            probabilite
            * math.log2(probabilite)
        )

    return entropie


def possedeSignatureArchiveDeguisee(chemin):
    if (
        chemin.suffix.lower()
        in EXTENSIONS_ARCHIVES_LEGITIMES
    ):
        return None

    try:
        with chemin.open('rb') as fichier:
            entete = fichier.read(4)
    except Exception:
        return None

    for signature, description in (
        SIGNATURES_ARCHIVE_DEGUISEES.items()
    ):
        if entete.startswith(signature):
            return description

    return None


# =============================================================================
# FUSION ET PRIORITÉ DES ALERTES
# =============================================================================

def prioriteCategorie(categorie):
    return priorite_categorie(categorie)


def neGarderQueDerniereOccurrenceParMotif(resultats):
    derniere = {}

    for resultat in resultats:
        numero, motif, extrait, categorie = resultat
        derniere[(categorie, motif)] = resultat

    return sorted(
        derniere.values(),
        key=lambda resultat: (
            resultat[0],
            prioriteCategorie(resultat[3]),
            resultat[1],
        ),
    )


def fusionnerAlertesMemeLigne(resultats):
    return fusionner_alertes(resultats, 3)


def estSignalFort(categories):
    return (
        CATEGORIE_BACKDOOR in categories
        or CATEGORIE_SPAM_SEO in categories
    )


# =============================================================================
# ANALYSE DU CONTENU
# =============================================================================

def analyserContenuFichier(
    chemin,
    extensionCode,
    signalerLignesLongues=True,
    estFichierLangue=False,
    estVendor=False,
    estCacheJoomla=False,
):
    resultats = []

    if estBinaireCoherentAvecExtension(chemin):
        return resultats

    try:
        contenu = chemin.read_text(
            encoding='utf-8',
            errors='ignore',
        )
    except Exception:
        return resultats

    estFeuilleDeStyle = (
        chemin.suffix.lower()
        in EXTENSIONS_FEUILLES_DE_STYLE
    )
    estDocumentation = estFichierDocumentation(chemin)

    # Avancée Joomla/LS/OC : neutralisation des commentaires de bloc tout en
    # conservant les numéros de ligne.
    contenuPourMotifs = re.sub(
        r'/\*.*?\*/',
        lambda correspondance: (
            '\n'
            * correspondance.group(0).count('\n')
        ),
        contenu,
        flags=re.DOTALL,
    )

    for numeroLigne, ligne in enumerate(
        contenuPourMotifs.splitlines(),
        start=1,
    ):
        extrait = (
            ligne.strip()
            .replace('\t', ' ')[:150]
        )

        if (
            len(ligne)
            <= LONGUEUR_MAX_POUR_RECHERCHE_MOTIFS
        ):
            if not estFichierLangue:
                for motif in backdoorsSuspects:
                    if re.search(
                        motif,
                        ligne,
                        re.IGNORECASE,
                    ):
                        resultats.append((
                            numeroLigne,
                            motif,
                            extrait,
                            CATEGORIE_BACKDOOR,
                        ))

            if (
                not estFeuilleDeStyle
                and not estDocumentation
            ):
                for motif in chainesSuspects:
                    if (
                        estFichierLangue
                        and motif
                        in MOTIFS_EXCLUS_FICHIERS_LANGUE
                    ):
                        continue

                    if re.search(
                        motif,
                        ligne,
                        re.IGNORECASE,
                    ):
                        categorie = (
                            CATEGORIE_SPAM_SEO
                            if motif
                            in MOTIFS_CHAINES_SPAM_PRIORITAIRE
                            else CATEGORIE_CHAINE_SUSPECTE
                        )

                        resultats.append((
                            numeroLigne,
                            motif,
                            extrait,
                            categorie,
                        ))

            # Spécificité ScanPur : forte entropie.
            if (
                not estVendor
                and not estDocumentation
                and not estCacheJoomla
            ):
                for correspondance in (
                    MOTIF_TOKEN_ENCODE.finditer(ligne)
                ):
                    contexteAvant = ligne[
                        max(
                            0,
                            correspondance.start() - 20,
                        ):
                        correspondance.start()
                    ].lower()

                    if 'base64,' in contexteAvant:
                        continue

                    entropie = calculerEntropieShannon(
                        correspondance.group()
                    )

                    if (
                        entropie
                        >= SEUIL_ENTROPIE_SUSPECTE
                    ):
                        detail = (
                            'TOKEN HAUTE ENTROPIE ('
                            + str(round(entropie, 2))
                            + ' bits/caractère, '
                            + str(
                                len(
                                    correspondance.group()
                                )
                            )
                            + ' caractères)'
                        )

                        resultats.append((
                            numeroLigne,
                            detail,
                            extrait,
                            CATEGORIE_CHAINE_SUSPECTE,
                        ))
                        break

        if chemin.suffix.lower() == '.php' and ObfuscationLongue(ligne):
            resultats.append((numeroLigne, ObfuscationLongue(ligne), extrait, CATEGORIE_BACKDOOR))

        if (
            signalerLignesLongues
            and len(ligne)
            > SEUIL_LONGUEUR_LIGNE_SUSPECTE
        ):
            resultats.append((
                numeroLigne,
                'LIGNE TRÈS LONGUE ('
                + str(len(ligne))
                + ' caractères)',
                extrait,
                CATEGORIE_LIGNE_LONGUE,
            ))

    if not extensionCode:
        balisePhpEnDebut = (
            contenu.lstrip()[:10]
            .lower()
            .startswith(
                ('<?php', '<?=')
            )
        )

        ignorerBalisePhp = (
            estFichierDocumentation(chemin)
            and not balisePhpEnDebut
        )

        if not ignorerBalisePhp:
            for balise in BALISES_PHP:
                if re.search(
                    balise,
                    contenu,
                    re.IGNORECASE,
                ):
                    resultats.insert(0, (
                        0,
                        'BALISE PHP DANS FICHIER '
                        'SANS EXTENSION DE CODE',
                        chemin.name,
                        CATEGORIE_BACKDOOR,
                    ))
                    break

        descriptionArchive = (
            possedeSignatureArchiveDeguisee(
                chemin
            )
        )

        if descriptionArchive:
            resultats.insert(0, (
                0,
                'SIGNATURE '
                + descriptionArchive
                + ' DANS FICHIER '
                'SANS EXTENSION DE CODE',
                chemin.name,
                CATEGORIE_BACKDOOR,
            ))

    # Avancées génériques des analyseurs CMS.
    if possedeNomAleatoireSuspect(chemin):
        resultats.append((
            0,
            'NOM DE FICHIER ALÉATOIRE SUSPECT',
            chemin.name,
            CATEGORIE_CHAINE_SUSPECTE,
        ))

    # Spécificité ScanPur : PHP caché.
    if estPhpCache(chemin):
        resultats.append((
            0,
            'FICHIER PHP CACHÉ',
            chemin.name,
            CATEGORIE_CHAINE_SUSPECTE,
        ))

    resultats = (
        neGarderQueDerniereOccurrenceParMotif(
            resultats
        )
    )

    return fusionnerAlertesMemeLigne(
        resultats
    )


# =============================================================================
# COPIE PROGRESSIVE DES SUSPECTS
# =============================================================================

def copierFichiersSuspects(fichiersSuspects):
    fichiersACopier = [
        relatif
        for relatif in sorted(set(fichiersSuspects))
        if relatif not in _ETAT_COPIE['fichiers']
    ]

    if not fichiersACopier:
        return 0

    cheminDossierSuspectsArborescence.mkdir(
        parents=True,
        exist_ok=True,
    )
    cheminDossierSuspectsCumul.mkdir(
        parents=True,
        exist_ok=True,
    )

    compteur = 0

    for relatif in fichiersACopier:
        source = cheminSite / relatif

        if not source.is_file():
            continue

        try:
            destination = (
                cheminDossierSuspectsArborescence
                / relatif
            )
            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )
            shutil.copy2(
                source,
                destination,
            )

            occurrences = (
                _ETAT_COPIE['occurrences']
                .setdefault(
                    source.name,
                    [],
                )
            )
            if relatif not in occurrences:
                occurrences.append(relatif)

            shutil.copy2(
                source,
                cheminDossierSuspectsCumul
                / source.name,
            )

            _ETAT_COPIE['fichiers'].add(
                relatif
            )
            compteur += 1

        except Exception:
            pass

    doublonsNom = {
        nom: chemins
        for nom, chemins
        in _ETAT_COPIE['occurrences'].items()
        if len(chemins) > 1
    }

    cheminDoublonsNom = (
        cheminDossierSuspectsCumul
        / '_DOUBLONS.txt'
    )

    if doublonsNom:
        lignes = [
            'DOUBLONS DE NOM DANS LE DOSSIER À PLAT',
            'L’arborescence conserve toutes les occurrences.',
            'Le dernier fichier copié est celui physiquement présent à plat.',
            '',
        ]

        for nom in sorted(doublonsNom):
            chemins = doublonsNom[nom]
            lignes.append(
                nom
                + ' ('
                + str(len(chemins))
                + ' occurrences) :'
            )

            for index, chemin in enumerate(
                chemins
            ):
                suffixe = (
                    '  <- PRÉSENT À PLAT'
                    if index
                    == len(chemins) - 1
                    else ''
                )
                lignes.append(
                    '  - '
                    + chemin
                    + suffixe
                )

            lignes.append('')

        cheminDoublonsNom.write_text(
            '\n'.join(lignes),
            encoding='utf-8',
        )

    elif cheminDoublonsNom.exists():
        cheminDoublonsNom.unlink()

    return compteur


# =============================================================================
# RAPPORT PROGRESSIF
# =============================================================================

def construireBlocPrioritaire(
    resumePrioritaire,
):
    if not resumePrioritaire:
        return []

    resumeTrie = sorted(
        resumePrioritaire,
        key=lambda item: (
            item[0],
            item[1],
        ),
    )

    limite = min(
        len(resumeTrie),
        LIMITE_SUSPECTS_PRIORITAIRES,
    )

    lignes = [
        '=== FICHIERS SUSPECTS '
        '(PRIORITAIRE) (TOP '
        + str(limite)
        + ' SUR '
        + str(len(resumeTrie))
        + ', BACKDOOR EN TÊTE) ==='
    ]

    for (
        priorite,
        relatif,
        detail,
        categorie,
    ) in resumeTrie[:limite]:
        lignes.append(
            '['
            + categorie
            + '] '
            + relatif
            + ' ('
            + detail
            + ')'
        )

    lignes.append('')
    return lignes


def construireRapportCourant(
    lignesDetail,
    resumePrioritaire,
    fichiersIllisibles,
    compteur,
    compteurSansAlerte,
    compteurListeBlanche,
    htaccessAProposer,
    debutTotal,
    final=False,
    datesFichiersSuspects=None,
    fichiersDupliques=None,
):
    lignes = [
        'RAPPORT DE ' + NOM_SCAN.upper() + ' - '
        + datetime.now().strftime(
            '%Y-%m-%d %H:%M:%S'
        ),
        'Nom du site : '
        + NOM_SITE,
        "Origine de l'exécution : " + ORIGINE_EXECUTION,
        'Site scanné : '
        + str(cheminSite),
        'Répertoires exclus : '
        + (
            ', '.join(
                sorted(REPERTOIRES_EXCLUS)
            )
            or 'Aucun'
        ),
        'Blanchiment commun : '
        + str(CHEMIN_DOSSIER_BLANCHIS),
        '',
    ]

    lignes.extend(
        construireBlocPrioritaire(
            resumePrioritaire
        )
    )

    lignes.extend([
        '=== ÉLÉMENTS DÉTECTÉS ===',
        *lignesDetail,
        '',
        '=== FICHIERS ILLISIBLES ('
        + str(len(fichiersIllisibles))
        + ') ===',
        *(
            fichiersIllisibles
            or ['Aucun']
        ),
    ])

    if final:
        datesFichiersSuspects = (
            datesFichiersSuspects
            or []
        )
        fichiersDupliques = (
            fichiersDupliques
            or []
        )

        dateMin, dateMax, histogramme = (
            calculerFenetreCompromission(
                datesFichiersSuspects
            )
        )

        lignes.extend([
            '',
            '=== FENÊTRE DE COMPROMISSION '
            '(DATES DE MODIFICATION DES '
            'FICHIERS SUSPECTS) ===',
        ])

        if dateMin:
            lignes.append(
                'Première modification suspecte : '
                + dateMin.strftime(
                    '%Y-%m-%d %H:%M:%S'
                )
            )
            lignes.append(
                'Dernière modification suspecte : '
                + dateMax.strftime(
                    '%Y-%m-%d %H:%M:%S'
                )
            )
            lignes.append(
                'Répartition par jour :'
            )
            lignes.extend(
                '  '
                + jour
                + ' : '
                + str(nombre)
                + ' élément(s)'
                for jour, nombre
                in histogramme.items()
            )
        else:
            lignes.append(
                'Aucune date exploitable '
                '(aucun fichier suspect détecté).'
            )

        lignes.extend([
            '',
            '=== RÉSUMÉ ===',
            'Fichiers scannés : '
            + str(compteur),
            'Fichiers suspects : '
            + str(
                len(
                    {
                        item[1]
                        for item
                        in resumePrioritaire
                    }
                )
            ),
            'Fichiers sans alerte : '
            + str(compteurSansAlerte),
            'Fichiers exclus par blanchiment : '
            + str(compteurListeBlanche),
            'Fichiers illisibles : '
            + str(len(fichiersIllisibles)),
            'Fichiers .htaccess suspects '
            'proposés à la correction : '
            + str(len(htaccessAProposer)),
            'Fichiers dupliqués suspects '
            'par SHA256 : '
            + str(len(fichiersDupliques)),
            'Durée totale : '
            + formaterDuree(
                time.perf_counter()
                - debutTotal
            ),
        ])

    else:
        lignes.extend([
            '',
            '=== POINT DE CONTRÔLE ===',
            'Fichiers parcourus : '
            + str(compteur),
            'Fichiers suspects connus : '
            + str(
                len(
                    {
                        item[1]
                        for item
                        in resumePrioritaire
                    }
                )
            ),
            'Fichiers illisibles connus : '
            + str(len(fichiersIllisibles)),
            'Durée écoulée : '
            + formaterDuree(
                time.perf_counter()
                - debutTotal
            ),
        ])

    return lignes


def pointDeControle(
    lignesDetail,
    resumePrioritaire,
    fichiersIllisibles,
    compteur,
    compteurSansAlerte,
    compteurListeBlanche,
    htaccessAProposer,
    debutTotal,
    fichiersACopier=(),
):
    # Même philosophie que Joomla / LS / OC :
    # rapport consultable pendant le scan + copies suspectes progressives.
    copierFichiersSuspects(
        fichiersACopier
    )

    lignes = construireRapportCourant(
        lignesDetail,
        resumePrioritaire,
        fichiersIllisibles,
        compteur,
        compteurSansAlerte,
        compteurListeBlanche,
        htaccessAProposer,
        debutTotal,
        final=False,
    )

    cheminRapport.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    try:
        cheminRapport.write_text(
            '\n'.join(lignes),
            encoding='utf-8',
        )
    except Exception:
        pass


# =============================================================================
# FENÊTRE DE COMPROMISSION
# =============================================================================

def calculerFenetreCompromission(
    datesFichiers,
):
    if not datesFichiers:
        return None, None, {}

    histogramme = {}

    for date in datesFichiers:
        cle = date.strftime('%Y-%m-%d')
        histogramme[cle] = (
            histogramme.get(cle, 0)
            + 1
        )

    return (
        min(datesFichiers),
        max(datesFichiers),
        dict(sorted(histogramme.items())),
    )


# =============================================================================
# EXCEL
# =============================================================================

MOTIF_CARACTERES_ILLEGAUX_EXCEL = re.compile(
    r'[\000-\010]|[\013-\014]|[\016-\037]'
)


def nettoyerPourExcel(valeur):
    if (
        isinstance(valeur, str)
        and MOTIF_CARACTERES_ILLEGAUX_EXCEL.search(
            valeur
        )
    ):
        return MOTIF_CARACTERES_ILLEGAUX_EXCEL.sub(
            '',
            valeur,
        )
    return valeur


def enregistrerRapportExcel(
    cheminSortie,
    lignes,
    nomOnglet='Scan pur',
):
    entetes = lignes[0]
    donnees = lignes[1:]

    donnees = [
        tuple(
            nettoyerPourExcel(valeur)
            for valeur in ligne
        )
        for ligne in donnees
    ]

    donnees.sort(
        key=lambda ligne: tuple(
            str(valeur)
            for valeur in ligne
        )
    )

    df = pd.DataFrame(
        donnees,
        columns=entetes,
    )

    exporterExcelMisEnForme(
        cheminSortie,
        {
            nomOnglet: df,
        },
    )


# GÉNÈRE LE CLASSEUR DE VALIDATION MANUELLE ET LES COMMANDES DE BLANCHIMENT.
def genererGestionFichiersSuspects():
    lignes = []

    if cheminDossierSuspectsArborescence.exists():
        for fichier in sorted(
            cheminDossierSuspectsArborescence.rglob('*')
        ):
            if not fichier.is_file():
                continue

            relatif = fichier.relative_to(
                cheminDossierSuspectsArborescence
            )
            destination = (
                CHEMIN_DOSSIER_BLANCHIS
                / relatif
            )
            commande = commandeBlanchimentFichier(fichier, destination)

            lignes.append((
                relatif.as_posix(),
                str(destination),
                commande,
            ))

    if not lignes:
        cheminGestionFichiersSuspects.unlink(
            missing_ok=True
        )
        return 0

    df = pd.DataFrame(
        lignes,
        columns=(
            'Fichier suspect',
            'Chemin destination blanchiment',
            'Commande blanchiment',
        ),
    )

    exporterExcelMisEnForme(
        cheminGestionFichiersSuspects,
        {
            'Gestion blanchiment': df,
        },
    )

    return len(lignes)


# =============================================================================
# SCRIPTS SSH
# =============================================================================

def listeBash(elements):
    # Protection des noms contrôlés par un attaquant.
    return '\n'.join(
        '    ' + shlex.quote(element)
        for element in elements
    )


def blocNettoyageAColler(elements, htaccess=False, titre='SÉLECTION NETTOYAGES SCANPUR'):
    """Réutiliser le gabarit autonome ; seule son enveloppe interactive change."""
    nom = ('ScanPur - Nettoyage.ztxt', 'ScanPur - Htaccess.ztxt')[int(htaccess)]
    entete = ('# Se placer à la racine du site dans un terminal Bash connecté en SSH.\n'
              '# Prérequis : Bash, commandes usuelles (mv, cp, mkdir, chmod, date, dirname, cat),\n'
              '# droits sur les fichiers du site et écriture dans le répertoire personnel ($HOME).\n'
              '# Copier-coller le bloc complet ci-dessous. Simulation puis confirmation CONFIRMER.\n'
              '# Aucun fichier auxiliaire, Python ou GhostRider nécessaire sur le serveur.\n')
    if not elements:
        return entete + "( printf '%s\\n' 'Aucune cible sélectionnée pour ce traitement. Aucune modification.' )\n"
    generateur = genererScriptSSHHtaccess if htaccess else genererScriptSSH
    script = generateur(Path(nom), elements, titre, retourner_contenu=True)
    # Le script est fourni sur stdin : la réponse humaine doit venir du terminal.
    script = script.replace(' REPONSE\n', ' REPONSE < /dev/tty\n')
    # Ne jamais suivre un lien du site vers une autre arborescence sur le serveur.
    garde = '''    if ! chemin_autorise "$CHEMIN_RELATIF"; then
        journaliser "[IGNORÉ - CHEMIN OU LIEN NON AUTORISÉ] $CHEMIN_RELATIF"
        continue
    fi
'''
    marqueur = 'for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do\n    if'
    script = script.replace(marqueur, 'for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do\n' + garde + '    if')
    script = script.replace('mkdir -p "$DOSSIER_QUARANTAINE"\n',
                            'mkdir -p "$DOSSIER_QUARANTAINE" || return 1\n')
    # Les consignes autonomes de relance d'un fichier .sh ne concernent pas le collage.
    script = '\n'.join(l for l in script.splitlines() if not l.startswith('# USAGE '))
    script = script.replace('Aucune modification effectuée. Relancez avec --executer pour appliquer.',
                            'Fin de la simulation. Confirmation requise pour appliquer.')
    delimiteur = 'SCANPUR_' + uuid.uuid4().hex
    protection = '''chemin_autorise() {
    local P="$1" PARTIE CUMUL=""
    [[ -n "$P" && "$P" != /* ]] || return 1
    local -a PARTIES
    IFS='/' read -r -a PARTIES <<< "$P"
    for PARTIE in "${PARTIES[@]}"; do
        [[ -n "$PARTIE" && "$PARTIE" != '.' && "$PARTIE" != '..' ]] || return 1
        CUMUL="${CUMUL:+$CUMUL/}$PARTIE"
        [[ ! -L "$CUMUL" ]] || return 1
    done
}
'''
    # Sous-shell : les exit, cd et options du gabarit ne touchent pas le terminal humain.
    return (entete + "(\nbash -s -- <<'" + delimiteur + "'\n" + protection
            + 'traiter_selection() {\n' + script + '\n}\n'
            + 'traiter_selection || exit 1\n'
            + 'if [[ ! -r /dev/tty ]]; then\n'
            + '    echo "Terminal interactif requis. Aucune modification."; exit 1\nfi\n'
            + 'traiter_selection --executer\n' + delimiteur + '\n)\n')


def genererScriptSSH(
    cheminSortie,
    elements,
    titreLot,
    *, retourner_contenu=False,
):
    gabarit = '''#!/bin/bash
# SCRIPT GÉNÉRÉ AUTOMATIQUEMENT LE __DATE_GENERATION__ PAR ScanPur.py
# __TITRE_LOT__
# MISE EN QUARANTAINE : AUCUNE SUPPRESSION DIRECTE
# USAGE SIMULATION : ./__NOM_SCRIPT__
# USAGE RÉEL       : ./__NOM_SCRIPT__ --executer

set -uo pipefail

CHEMIN_SITE="$PWD"
DOSSIER_QUARANTAINE="$HOME/Quarantaine ScanPur $(date +%Y%m%d_%H%M%S)"
JOURNAL="$DOSSIER_QUARANTAINE/Journal Quarantaine ScanPur.txt"

ELEMENTS=(
__LISTE_ELEMENTS__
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

chemin_dangereux() {
    local P="$1"
    [[ "$P" == /* ]] && return 0
    [[ "$P" == ".." ]] && return 0
    [[ "$P" == ../* ]] && return 0
    [[ "$P" == */../* ]] && return 0
    [[ "$P" == */.. ]] && return 0
    return 1
}

cd "$CHEMIN_SITE" || {
    echo "ERREUR : impossible d'accéder à $CHEMIN_SITE"
    exit 1
}

echo "=== __TITRE_LOT__ ==="
echo "=== MODE : $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'APPLICATION RÉELLE' || echo 'SIMULATION (aucune modification)') ==="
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
    {
        echo "QUARANTAINE - $(date '+%Y-%m-%d %H:%M:%S')"
        echo "Site : $(pwd)"
        echo ""
    } > "$JOURNAL"
fi

COMPTEUR_TRAITES=0
COMPTEUR_IGNORES=0
COMPTEUR_ERREURS=0
ELEMENTS_BLOQUES=()

for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do
    if chemin_dangereux "$CHEMIN_RELATIF"; then
        journaliser "[IGNORÉ - CHEMIN NON AUTORISÉ] $CHEMIN_RELATIF"
        COMPTEUR_IGNORES=$((COMPTEUR_IGNORES + 1))
        continue
    fi

    if [[ ! -e "$CHEMIN_RELATIF" && ! -L "$CHEMIN_RELATIF" ]]; then
        journaliser "[IGNORÉ - INTROUVABLE] $CHEMIN_RELATIF"
        COMPTEUR_IGNORES=$((COMPTEUR_IGNORES + 1))
        continue
    fi

    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        mkdir -p "$DOSSIER_QUARANTAINE/$(dirname "$CHEMIN_RELATIF")"

        if mv -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF" 2>/dev/null; then
            journaliser "[DÉPLACÉ EN QUARANTAINE] $CHEMIN_RELATIF"
            COMPTEUR_TRAITES=$((COMPTEUR_TRAITES + 1))
            continue
        fi

        chmod u+rw -- "$CHEMIN_RELATIF" 2>/dev/null
        chmod u+rwx -- "$(dirname "$CHEMIN_RELATIF")" 2>/dev/null

        if mv -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF" 2>/dev/null; then
            journaliser "[DÉPLACÉ APRÈS AJUSTEMENT CHMOD] $CHEMIN_RELATIF"
            COMPTEUR_TRAITES=$((COMPTEUR_TRAITES + 1))
        else
            journaliser "[ÉCHEC] $CHEMIN_RELATIF"
            COMPTEUR_ERREURS=$((COMPTEUR_ERREURS + 1))
            ELEMENTS_BLOQUES+=("$CHEMIN_RELATIF")
        fi
    else
        echo "[SERA DÉPLACÉ EN QUARANTAINE] $CHEMIN_RELATIF"
        COMPTEUR_TRAITES=$((COMPTEUR_TRAITES + 1))
    fi
done

echo "=== RÉSUMÉ ==="
echo "Éléments traités : $COMPTEUR_TRAITES"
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
    echo "Éléments encore bloqués :"
    for ELEMENT in "${ELEMENTS_BLOQUES[@]}"; do
        echo "  - $ELEMENT"
    done
fi
'''

    gabarit = gabarit.replace('ScanPur.py', globals().get('NOM_PROGRAMME', 'ScanPur') + '.py').replace('ScanPur', globals().get('NOM_SCAN', 'ScanPur'))
    contenu = gabarit.replace(
        '__DATE_GENERATION__',
        datetime.now().strftime(
            '%Y-%m-%d %H:%M:%S'
        ),
    )
    contenu = contenu.replace(
        '__TITRE_LOT__',
        titreLot,
    )
    contenu = contenu.replace(
        '__NOM_SCRIPT__',
        cheminSortie.name,
    )
    contenu = contenu.replace(
        '__LISTE_ELEMENTS__',
        listeBash(elements),
    )

    if retourner_contenu:
        return contenu

    contenu = blocNettoyageAColler(elements, titre=titreLot)

    cheminSortie.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    with cheminSortie.open('w', encoding='utf-8', newline='\n') as fichier:
        fichier.write(contenu)


def genererScriptSSHHtaccess(
    cheminSortie,
    elements,
    titreLot,
    *, retourner_contenu=False,
):
    # Spécificité ScanPur : correction ciblée, pas standardisation globale.
    elements = [
        element
        for element in elements
        if element != '.htaccess'
    ]

    gabarit = '''#!/bin/bash
# SCRIPT GÉNÉRÉ AUTOMATIQUEMENT LE __DATE_GENERATION__ PAR ScanPur.py
# __TITRE_LOT__
# SAUVEGARDE L'ORIGINAL PUIS REMPLACE UNIQUEMENT LES .htaccess SIGNALÉS.
# LE .htaccess RACINE N'EST JAMAIS MODIFIÉ AUTOMATIQUEMENT.
# USAGE SIMULATION : ./__NOM_SCRIPT__
# USAGE RÉEL       : ./__NOM_SCRIPT__ --executer

set -uo pipefail

CHEMIN_SITE="$PWD"
DOSSIER_QUARANTAINE="$HOME/Quarantaine ScanPur Htaccess $(date +%Y%m%d_%H%M%S)"
JOURNAL="$DOSSIER_QUARANTAINE/Journal Correction Htaccess.txt"

ELEMENTS=(
__LISTE_ELEMENTS__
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

cd "$CHEMIN_SITE" || {
    echo "ERREUR : impossible d'accéder à $CHEMIN_SITE"
    exit 1
}

echo "=== __TITRE_LOT__ ==="
echo "=== MODE : $([[ "$MODE_EXECUTION" == "oui" ]] && echo 'APPLICATION RÉELLE' || echo 'SIMULATION (aucune modification)') ==="

if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Tapez CONFIRMER pour sauvegarder puis corriger ces .htaccess : " REPONSE
    [[ "$REPONSE" == "CONFIRMER" ]] || exit 0

    mkdir -p "$DOSSIER_QUARANTAINE"
    echo "CORRECTION HTACCESS - $(date)" > "$JOURNAL"
fi

for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do
    if [[ "$CHEMIN_RELATIF" == ".htaccess" ]]; then
        journaliser "[IGNORÉ - .htaccess RACINE] $CHEMIN_RELATIF"
        continue
    fi

    if [[ "$CHEMIN_RELATIF" == /* || "$CHEMIN_RELATIF" == *"/../"* ]]; then
        journaliser "[IGNORÉ - CHEMIN NON AUTORISÉ] $CHEMIN_RELATIF"
        continue
    fi

    if [[ ! -f "$CHEMIN_RELATIF" ]]; then
        journaliser "[IGNORÉ - INTROUVABLE] $CHEMIN_RELATIF"
        continue
    fi

    if [[ "$MODE_EXECUTION" == "oui" ]]; then
        mkdir -p "$DOSSIER_QUARANTAINE/$(dirname "$CHEMIN_RELATIF")"

        if cp -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF"; then
            cat > "$CHEMIN_RELATIF" <<'EOF_HTACCESS'
__CONTENU_SECURISE__
EOF_HTACCESS
            journaliser "[CORRIGÉ - ORIGINAL SAUVEGARDÉ] $CHEMIN_RELATIF"
        else
            journaliser "[ÉCHEC SAUVEGARDE - NON MODIFIÉ] $CHEMIN_RELATIF"
        fi
    else
        echo "[SERA CORRIGÉ, ORIGINAL SAUVEGARDÉ] $CHEMIN_RELATIF"
    fi
done

if [[ "$MODE_EXECUTION" == "oui" ]]; then
    echo "Sauvegardes : $DOSSIER_QUARANTAINE"
    echo "Journal : $JOURNAL"
else
    echo "Aucune modification effectuée. Relancez avec --executer pour appliquer."
fi
'''

    gabarit = gabarit.replace('ScanPur.py', globals().get('NOM_PROGRAMME', 'ScanPur') + '.py').replace('ScanPur', globals().get('NOM_SCAN', 'ScanPur'))
    contenu = gabarit.replace(
        '__DATE_GENERATION__',
        datetime.now().strftime(
            '%Y-%m-%d %H:%M:%S'
        ),
    )
    contenu = contenu.replace(
        '__TITRE_LOT__',
        titreLot,
    )
    contenu = contenu.replace(
        '__NOM_SCRIPT__',
        cheminSortie.name,
    )
    contenu = contenu.replace(
        '__LISTE_ELEMENTS__',
        listeBash(elements),
    )
    contenu = contenu.replace(
        '__CONTENU_SECURISE__',
        CONTENU_HTACCESS_SECURISE.rstrip(),
    )

    if retourner_contenu:
        return contenu

    cheminSortie.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    with cheminSortie.open('w', encoding='utf-8', newline='\n') as fichier:
        fichier.write(contenu)


# =============================================================================
# CORRÉLATION SHA256
# =============================================================================

def detecterDupliquesDeSuspectsForts(
    empreintesSuspectesFortes,
    hachagesBlanchis,
    fichiersDejaSuspects,
):
    if not empreintesSuspectesFortes:
        return []

    print(colored(
        '\nCorrélation SHA256 des fichiers suspects en cours...',
        'blue',
    ))

    doublons = []
    compteur = 0
    debut = time.perf_counter()

    for (
        cheminDossier,
        sousDossiers,
        nomsFichiers,
    ) in os.walk(cheminSite):
        sousDossiers[:] = [
            dossier
            for dossier in sousDossiers
            if dossier not in REPERTOIRES_EXCLUS
        ]

        for nom in nomsFichiers:
            compteur += 1

            if compteur % 2_000 == 0:
                print(
                    '... '
                    + str(compteur)
                    + ' fichiers corrélés ('
                    + formaterDuree(
                        time.perf_counter()
                        - debut
                    )
                    + ' écoulées)'
                )

            chemin = Path(cheminDossier) / nom
            relatif = (
                chemin.relative_to(
                    cheminSite
                ).as_posix()
            )

            if relatif in fichiersDejaSuspects:
                continue

            try:
                if (
                    chemin.stat().st_size
                    < TAILLE_MIN_CORRELATION_DUPLICATA
                ):
                    continue
            except Exception:
                continue

            hachage = calculerHachageFichierAvecCache(
                chemin, relatif
            )

            if not hachage:
                continue

            if hachage.lower() in hachagesBlanchis:
                continue

            if hachage in empreintesSuspectesFortes:
                doublons.append(relatif)

    print(
        'Corrélation SHA256 terminée : '
        + str(compteur)
        + ' fichier(s) vérifié(s) en '
        + formaterDuree(
            time.perf_counter()
            - debut
        )
        + '.'
    )

    return sorted(set(doublons))


# =============================================================================
# NETTOYAGE DES ANCIENNES SORTIES
# =============================================================================

# RETENTE LA SUPPRESSION APRÈS AVOIR RETIRÉ LES ATTRIBUTS BLOQUANTS WINDOWS.
def supprimerArborescence(chemin):
    if not SupprimerSortie(chemin, CHEMIN_DOSSIER_BLANCHIS):
        raise OSError('Ancienne sortie inaccessible : ' + str(chemin))


# SUPPRIME LES DOSSIERS DE SORTIE NE CONTENANT AUCUN FICHIER.
def nettoyerDossiersSuspectsVides():
    for dossier in (
        cheminDossierSuspectsArborescence,
        cheminDossierSuspectsCumul,
        cheminDossierIOC,
    ):
        if not dossier.exists():
            continue

        try:
            contientFichier = any(
                chemin.is_file()
                for chemin in dossier.rglob('*')
            )

            if not contientFichier:
                supprimerArborescence(
                    dossier
                )
        except Exception:
            pass


def nettoyerSortiesPrecedentes():
    # Préserver les anciennes sorties sous leur nom historique, hors résultats courants.
    anciennes = [cheminAnalyse / nom for nom in (
        'Scan Pur - Rapport Analyse.txt', 'Scan Pur - Rapport Analyse.xlsx',
        '_Fichiers Suspects Arborescence - Scan Pur', '_Fichiers Suspects Cumul - Scan Pur',
        '_Cache Index Site Piraté - Scan Pur.json',
        '_Pour IOC/Scan Pur - Hachages IOC.xlsx', '_Pour IOC/Scan Pur - IOC.json',
        '_Pour IOC/Scan Pur - Doublons Hash.txt',
    )]
    presentes = [p for p in anciennes if p.exists()]
    if presentes:
        archive = cheminAnalyse / '_Archives sorties ScanPur' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        for source in presentes:
            if not source.resolve().is_relative_to(cheminAnalyse.resolve()):
                raise ValueError('Ancienne sortie située hors du dossier d’analyse : ' + str(source))
            destination = archive / source.relative_to(cheminAnalyse)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(destination))

    for chemin in (
        cheminRapport,
        cheminRapportExcel,
        cheminGestionFichiersSuspects,
        cheminScriptSSH,
        cheminAnalyse / 'ScanPur_NettoyageSuspects.sh',
        cheminScriptSSHHtaccess,
        cheminIOCExcel,
        cheminIOCJson,
        cheminIOCDoublons,
    ):
        if not SupprimerSortie(chemin, CHEMIN_DOSSIER_BLANCHIS):
            raise OSError('Ancienne sortie inaccessible : ' + str(chemin))

    for dossier in (
        cheminDossierSuspectsArborescence,
        cheminDossierSuspectsCumul,
    ):
        if dossier.exists():
            supprimerArborescence(
                dossier
            )

    _ETAT_COPIE['fichiers'].clear()
    _ETAT_COPIE['occurrences'].clear()

# CACHE CONSERVE ; REPRISE CONDITIONNEE PAR IDENTITE ET VALIDITE, RECALCUL EXPLICITE POSSIBLE.
    # SANS LE LIRE. SA PRÉSENCE NE PROUVE PAS LE MODE DE L’EXÉCUTION COURANTE.
    statistiquesCachePirate['refus'] = {}
    cachePirateCharge.clear()
    cachePirateNouveau.clear()
    statistiquesCachePirate.update({
        'rencontres': 0,
        'reprises': 0,
        'recalculees': 0,
        'sauvegardes': 0,
    })

# =============================================================================
# ANALYSE PRINCIPALE
# =============================================================================

def analyser():
    validerRepertoires()
    cheminAnalyse.mkdir(parents=True, exist_ok=True)
    nettoyerSortiesPrecedentes()

    debutTotal = time.perf_counter()

    print(colored(
        '\n' + NOM_SCAN + ' du site '
        + NOM_SITE
        + ' en cours...',
        'blue',
    ))
    print(
        'Site : '
        + str(cheminSite)
    )

    print(colored(
        '\n*** CACHE ACTIF : reprise pour le même répertoire source, '
        'si taille, dates et signature rapide sont inchangées. '
        'Supprimer le cache pour forcer un recalcul complet. '
        'Le contrôle rapide ne prouve pas l’intégrité complète. ***',
        'yellow',
        attrs=['bold'],
    ))
    cachePirateCharge.update(
        chargerCacheHachages(cheminCachePirate)
    )
    if cachePirateCharge:
        print(colored(
            str(len(cachePirateCharge))
            + ' empreinte(s) chargée(s) depuis '
            + str(cheminCachePirate),
            'yellow',
        ))

    (
        hachagesBlanchis,
        statistiquesBlanchiment,
    ) = chargerEmpreintesDossierBlanchi(
        CHEMIN_DOSSIER_BLANCHIS
    )

    print(
        'Fichiers blanchis communs : '
        + str(statistiquesBlanchiment['fichiers'])
        + ' fichier(s), '
        + str(statistiquesBlanchiment['empreintes_uniques'])
        + ' empreinte(s) unique(s), '
        + str(statistiquesBlanchiment['doublons'])
        + ' doublon(s), '
        + str(statistiquesBlanchiment['echecs'])
        + ' échec(s) de hachage, depuis '
        + str(CHEMIN_DOSSIER_BLANCHIS)
    )

    fichiersSuspects = []
    fichiersIllisibles = []
    resumePrioritaire = []
    datesFichiersSuspects = []
    htaccessAProposer = []
    htaccessRacineFlagge = False

    donneesIOC = []
    fichiersParHachage = {}

    lignesExcel = [
        (
            'Type',
            'Catégorie',
            'Chemin',
            'Détail',
        )
    ]

    lignesDetail = []

    compteur = 0
    compteurSansAlerte = 0
    compteurListeBlanche = 0

    empreintesSuspectesFortes = set()

    for (
        cheminDossier,
        sousDossiers,
        nomsFichiers,
    ) in os.walk(cheminSite):
        sousDossiers[:] = [
            dossier
            for dossier in sousDossiers
            if dossier not in REPERTOIRES_EXCLUS
        ]

        # Spécificité ScanPur : anomalie locale de date.
        datesDossier = []

        for nom in nomsFichiers:
            try:
                datesDossier.append(
                    datetime.fromtimestamp(
                        (
                            Path(cheminDossier)
                            / nom
                        ).stat().st_mtime
                    )
                )
            except Exception:
                pass

        dateMedianeDossier = (
            statistics.median_low(
                datesDossier
            )
            if (
                len(datesDossier)
                >= NOMBRE_MIN_FICHIERS_POUR_ANOMALIE
            )
            else None
        )

        for nom in nomsFichiers:
            compteur += 1

            if (
                compteur
                % FREQUENCE_CHECKPOINT
                == 0
            ):
                print(
                    '... '
                    + str(compteur)
                    + ' fichiers analysés ('
                    + formaterDuree(
                        time.perf_counter()
                        - debutTotal
                    )
                    + ' écoulées)'
                )

                pointDeControle(
                    lignesDetail,
                    resumePrioritaire,
                    fichiersIllisibles,
                    compteur,
                    compteurSansAlerte,
                    compteurListeBlanche,
                    htaccessAProposer,
                    debutTotal,
                    fichiersSuspects,
                )

            chemin = (
                Path(cheminDossier)
                / nom
            )
            relatif = (
                chemin.relative_to(
                    cheminSite
                ).as_posix()
            )

            extensionCode = (
                chemin.suffix.lower()
                in extensionsAInspecter
                or chemin.name == '.htaccess'
                or (
                    chemin.suffix == ''
                    and possedeShebangPhp(
                        chemin
                    )
                )
            )

            try:
                statFichier = chemin.stat()
                taille = statFichier.st_size
                dateModif = (
                    datetime.fromtimestamp(
                        statFichier.st_mtime
                    )
                )
            except Exception as erreur:
                fichiersIllisibles.append(
                    relatif
                )

                message = (
                    '[FICHIER ILLISIBLE - '
                    'ACCÈS REFUSÉ, PEUT-ÊTRE '
                    'MIS EN QUARANTAINE PAR '
                    'L’ANTIVIRUS] '
                    + relatif
                )

                lignesDetail.append(message)
                lignesExcel.append((
                    'ILLISIBLE',
                    '',
                    relatif,
                    str(erreur),
                ))

                print(colored(
                    message,
                    'magenta',
                ))
                continue

            if (
                not extensionCode
                and taille
                > TAILLE_MAX_SCAN_OCTETS
            ):
                compteurSansAlerte += 1
                continue

            if estBinaireCoherentAvecExtension(chemin):
                compteurSansAlerte += 1
                continue

            estLangue = (
                estFichierLangueOuTraduction(
                    relatif
                )
            )
            estVendor = estCheminVendor(
                relatif
            )

            signalerLignesLonguesIci = (
                extensionCode
                and chemin.suffix.lower()
                not in {'.js', '.html', '.htm'}
                and not estVendor
                and not estCacheJoomla(chemin)
            )

            resultats = analyserContenuFichier(
                chemin,
                extensionCode,
                signalerLignesLongues=(
                    signalerLignesLonguesIci
                ),
                estFichierLangue=estLangue,
                estVendor=estVendor,
                estCacheJoomla=estCacheJoomla(chemin),
            )

            if possedeExtensionDoubleSuspecte(
                chemin
            ):
                resultats.append((
                    0,
                    'EXTENSION DOUBLE SUSPECTE',
                    chemin.name,
                    CATEGORIE_BACKDOOR,
                ))

            if dateMedianeDossier is not None:
                ecartJours = abs(
                    (
                        dateModif
                        - dateMedianeDossier
                    ).days
                )

                if (
                    ecartJours
                    >= SEUIL_ECART_JOURS_ANOMALIE_DATE
                ):
                    resultats.append((
                        0,
                        'ANOMALIE DE DATE : '
                        'écart de '
                        + str(ecartJours)
                        + ' jour(s) par rapport '
                        'à la médiane du dossier ('
                        + str(len(datesDossier))
                        + ' fichier(s))',
                        chemin.name,
                        CATEGORIE_CHAINE_SUSPECTE,
                    ))

            if resultats:
                resultats = (
                    neGarderQueDerniereOccurrenceParMotif(
                        resultats
                    )
                )
                resultats = (
                    fusionnerAlertesMemeLigne(
                        resultats
                    )
                )

            if not resultats:
                compteurSansAlerte += 1
                continue

            hachage = calculerHachageFichierAvecCache(
                chemin, relatif
            )

            if (
                hachage
                and hachage.lower()
                in hachagesBlanchis
            ):
                compteurListeBlanche += 1
                continue

            categoriesAlertes = [
                categorie
                for (
                    _,
                    _,
                    _,
                    categorie,
                )
                in resultats
            ]

            fichiersSuspects.append(relatif)
            datesFichiersSuspects.append(
                dateModif
            )

            message = (
                '[FICHIER SUSPECT] '
                + relatif
            )

            lignesDetail.append(message)

            couleurFichier = (
                'red'
                if estSignalFort(
                    categoriesAlertes
                )
                else 'yellow'
            )

            print(colored(
                message,
                couleurFichier,
            ))

            for (
                numeroLigne,
                motif,
                ligne,
                categorie,
            ) in resultats:
                alerte = (
                    '    -> MOTIF SUSPECT ['
                    + categorie
                    + '] ligne '
                    + str(numeroLigne)
                    + ' ['
                    + motif
                    + '] : '
                    + ligne
                )

                lignesDetail.append(
                    alerte
                )
                lignesExcel.append((
                    'MOTIF_SUSPECT',
                    categorie,
                    relatif,
                    'ligne '
                    + str(numeroLigne)
                    + ' ['
                    + motif
                    + '] : '
                    + ligne,
                ))

                print(colored(
                    alerte,
                    (
                        'red'
                        if categorie
                        in {
                            CATEGORIE_BACKDOOR,
                            CATEGORIE_SPAM_SEO,
                        }
                        else 'yellow'
                    ),
                ))

            prioriteForte = estSignalFort(
                categoriesAlertes
            )
            categoriePrioritaire = min(
                set(categoriesAlertes),
                key=prioriteCategorie,
            )

            resumePrioritaire.append((
                prioriteCategorie(categoriePrioritaire),
                relatif,
                str(len(resultats))
                + ' alerte(s)',
                categoriePrioritaire,
            ))

            if (
                prioriteForte
                and hachage
                and taille
                >= TAILLE_MIN_CORRELATION_DUPLICATA
            ):
                empreintesSuspectesFortes.add(
                    hachage
                )

            if chemin.name == '.htaccess':
                if relatif == '.htaccess':
                    htaccessRacineFlagge = True
                else:
                    htaccessAProposer.append(
                        relatif
                    )

            if hachage:
                donneesIOC.append({
                    'chemin': relatif,
                    'sha256': hachage,
                    'categories': sorted(
                        set(categoriesAlertes)
                    ),
                    'date_modification': (
                        dateModif.strftime(
                            '%Y-%m-%d %H:%M:%S'
                        )
                    ),
                    'taille_octets': taille,
                    'origine_detection': (
                        'analyse_contenu'
                    ),
                })

                fichiersParHachage.setdefault(
                    hachage,
                    [],
                ).append(relatif)

            # Écriture/copie immédiate après un nouveau suspect.
            pointDeControle(
                lignesDetail,
                resumePrioritaire,
                fichiersIllisibles,
                compteur,
                compteurSansAlerte,
                compteurListeBlanche,
                htaccessAProposer,
                debutTotal,
                [relatif],
            )

    # -------------------------------------------------------------------------
    # CORRÉLATION SHA256 DES SIGNAUX FORTS
    # -------------------------------------------------------------------------

    fichiersDupliques = (
        detecterDupliquesDeSuspectsForts(
            empreintesSuspectesFortes,
            hachagesBlanchis,
            set(fichiersSuspects),
        )
    )

    for relatif in fichiersDupliques:
        chemin = cheminSite / relatif

        try:
            statFichier = chemin.stat()
            dateModif = datetime.fromtimestamp(
                statFichier.st_mtime
            )
            taille = statFichier.st_size
        except Exception:
            dateModif = None
            taille = 0

        hachage = calculerHachageFichierAvecCache(
            chemin, relatif
        )

        fichiersSuspects.append(relatif)

        if dateModif:
            datesFichiersSuspects.append(
                dateModif
            )

        message = (
            '[FICHIER DUPLIQUÉ SUSPECT] '
            + relatif
            + ' : SHA256 identique à un '
            'fichier déjà confirmé suspect'
        )

        lignesDetail.append(message)
        lignesExcel.append((
            'FICHIER_DUPLIQUE_SUSPECT',
            CATEGORIE_BACKDOOR,
            relatif,
            'SHA256 identique à un '
            'fichier déjà confirmé suspect',
        ))

        resumePrioritaire.append((
            0,
            relatif,
            'SHA256 identique à un suspect',
            CATEGORIE_BACKDOOR,
        ))

        print(colored(
            message,
            'red',
        ))

        if Path(relatif).name == '.htaccess':
            if relatif == '.htaccess':
                htaccessRacineFlagge = True
            else:
                htaccessAProposer.append(
                    relatif
                )

        if hachage:
            donneesIOC.append({
                'chemin': relatif,
                'sha256': hachage,
                'categories': [
                    CATEGORIE_BACKDOOR,
                ],
                'date_modification': (
                    dateModif.strftime(
                        '%Y-%m-%d %H:%M:%S'
                    )
                    if dateModif
                    else ''
                ),
                'taille_octets': taille,
                'origine_detection': (
                    'correlation_sha256'
                ),
            })

            fichiersParHachage.setdefault(
                hachage,
                [],
            ).append(relatif)

    copierFichiersSuspects(
        fichiersDupliques
    )

    # SAUVEGARDE DÉFINITIVE DU CACHE PIRATE : REMPLACE LE CACHE PROVISOIRE PAR
    # cachePirateNouveau SEUL, DONC SANS LES ENTRÉES OBSOLÈTES D'UN FICHIER
    # SUPPRIMÉ/RENOMMÉ DEPUIS LA DERNIÈRE EXÉCUTION.
    enregistrerCacheHachages(cheminCachePirate, cachePirateNouveau)
    print('Refus du cache par motif : ' + str(statistiquesCachePirate.get('refus', {})))
    print(colored(
        '\nCache de calcul : cache d\'empreintes du site piraté enregistré ('
        + str(len(cachePirateNouveau))
        + ' fichier(s)) : '
        + str(cheminCachePirate),
        'yellow',
    ))
    print(
        'Cache pirate : '
        + str(statistiquesCachePirate['rencontres'])
        + ' rencontre(s), '
        + str(statistiquesCachePirate['reprises'])
        + ' reprise(s), '
        + str(statistiquesCachePirate['recalculees'])
        + ' recalculée(s), '
        + str(statistiquesCachePirate['sauvegardes'])
        + ' sauvegarde(s) de secours en cours de route.'
    )

    try:
        nombreGestion = genererGestionFichiersSuspects()

        if nombreGestion:
            print(colored(
                'Classeur de gestion des suspects enregistré : '
                + str(cheminGestionFichiersSuspects)
                + ' ('
                + str(nombreGestion)
                + ' fichier(s))',
                'green',
            ))
        else:
            nettoyerDossiersSuspectsVides()
            print(colored(
                'Aucun fichier suspect : '
                'pas de classeur de gestion ni de dossier suspect vide conservé.',
                'blue',
            ))
    except Exception as erreurGestion:
        print(colored(
            "ERREUR : impossible d'écrire "
            'le classeur de gestion des suspects dans '
            + str(cheminGestionFichiersSuspects)
            + ' ('
            + str(erreurGestion)
            + ').',
            'red',
        ))

    # -------------------------------------------------------------------------
    # RAPPORT FINAL
    # -------------------------------------------------------------------------

    lignesRapportFinal = (
        construireRapportCourant(
            lignesDetail,
            resumePrioritaire,
            fichiersIllisibles,
            compteur,
            compteurSansAlerte,
            compteurListeBlanche,
            sorted(
                set(htaccessAProposer)
            ),
            debutTotal,
            final=True,
            datesFichiersSuspects=(
                datesFichiersSuspects
            ),
            fichiersDupliques=(
                fichiersDupliques
            ),
        )
    )

    if htaccessRacineFlagge:
        lignesRapportFinal.extend([
            '',
            '=== ALERTE .HTACCESS RACINE ===',
            'Le .htaccess racine a été '
            'signalé mais ne sera jamais '
            'modifié automatiquement par '
            + NOM_PROGRAMME + '. Vérification manuelle '
            'obligatoire.',
        ])

    fichiersProtegesSuspects = sorted(
        set(fichiersSuspects)
        & FICHIERS_PROTEGES
    )

    if fichiersProtegesSuspects:
        lignesRapportFinal.extend([
            '',
            '=== FICHIERS PROTÉGÉS ===',
            'Ces fichiers ont été signalés '
            'mais sont exclus de toute '
            'quarantaine automatique :',
            *fichiersProtegesSuspects,
        ])

    cheminRapport.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    try:
        cheminRapport.write_text(
            '\n'.join(lignesRapportFinal),
            encoding='utf-8',
        )
    except Exception as erreurEcriture:
        print(colored(
            "ERREUR : impossible d'écrire "
            'le rapport dans '
            + str(cheminRapport)
            + ' ('
            + str(erreurEcriture)
            + ').',
            'red',
        ))

    if len(lignesExcel) > 1:
        try:
            enregistrerRapportExcel(
                cheminRapportExcel,
                lignesExcel,
                NOM_SCAN,
            )
            print(colored(
                'Export Excel enregistré : '
                + str(cheminRapportExcel),
                'green',
            ))
        except Exception as erreurExcel:
            print(colored(
                "ERREUR : impossible d'écrire "
                "l'export Excel dans "
                + str(cheminRapportExcel)
                + ' ('
                + str(erreurExcel)
                + ').',
                'red',
            ))
    else:
        # AUCUNE LIGNE DE DONNÉES : cheminRapportExcel A DÉJÀ ÉTÉ SUPPRIMÉ EN
        # DÉBUT D'EXÉCUTION PAR nettoyerSortiesPrecedentes(), PAS BESOIN DE
        # LE RECRÉER ICI AVEC UN CLASSEUR VIDE (EN-TÊTES SEULES)
        print(colored(
            'Aucune ligne de résultat : '
            'pas de classeur Excel principal généré.',
            'blue',
        ))

    dureeTotale = formaterDuree(
        time.perf_counter()
        - debutTotal
    )

    print(
        'Scan terminé : '
        + str(compteur)
        + ' fichiers traités en '
        + dureeTotale
        + '.'
    )
    print(
        'Résumé : '
        + str(len(set(fichiersSuspects)))
        + ' fichiers suspects, '
        + str(compteurSansAlerte)
        + ' sans alerte, '
        + str(compteurListeBlanche)
        + ' exclus par blanchiment, '
        + str(len(fichiersIllisibles))
        + ' fichiers illisibles.'
    )
    print(colored(
        'Rapport enregistré : '
        + str(cheminRapport),
        'green',
    ))

    # -------------------------------------------------------------------------
    # SCRIPTS SSH : UNE SEULE GÉNÉRATION FINALE
    # -------------------------------------------------------------------------

    fichiersAProposer = sorted({
        relatif
        for (
            priorite,
            relatif,
            _,
            _,
        ) in resumePrioritaire
        if (
            priorite in (0, 1)
            and relatif
            not in FICHIERS_PROTEGES
            and Path(relatif).name
            != '.htaccess'
        )
    })

    if fichiersAProposer:
        print(colored(
            '\nGénération du bloc '
            'de nettoyage SSH en cours...',
            'blue',
        ))

        titreLot = (
            'FICHIERS SUSPECTS '
            '(BACKDOOR / SPAM SEO / '
            'DUPLICATA SHA256) ('
            + str(len(fichiersAProposer))
            + ' fichier(s))'
        )

        genererScriptSSH(
            cheminScriptSSH,
            fichiersAProposer,
            titreLot,
        )

        print(colored(
            'Bloc de nettoyage SSH enregistré : '
            + str(cheminScriptSSH),
            'green',
        ))

    else:
        print(colored(
            '\nAucun fichier à signal fort : '
            'pas de fichier de nettoyage SSH généré.',
            'blue',
        ))

    htaccessAProposer = sorted(
        set(htaccessAProposer)
        - {'.htaccess'}
    )

    if htaccessAProposer:
        print(colored(
            '\nGénération du script de '
            'correction des .htaccess '
            'suspects en cours...',
            'blue',
        ))

        titreLotHtaccess = (
            'FICHIERS .htaccess AVEC '
            'ALERTE ('
            + str(len(htaccessAProposer))
            + ' fichier(s))'
        )

        genererScriptSSHHtaccess(
            cheminScriptSSHHtaccess,
            htaccessAProposer,
            titreLotHtaccess,
        )

        print(colored(
            'Script SSH de correction '
            '.htaccess enregistré : '
            + str(
                cheminScriptSSHHtaccess
            ),
            'green',
        ))

    else:
        print(colored(
            'Aucun .htaccess non-racine '
            'à corriger automatiquement.',
            'blue',
        ))

    # -------------------------------------------------------------------------
    # EXPORT IOC : SPÉCIFICITÉ SCANPUR CONSERVÉE
    # -------------------------------------------------------------------------

    if donneesIOC:
        cheminDossierIOC.mkdir(
            parents=True,
            exist_ok=True,
        )

        lignesIOCExcel = [(
            'Chemin',
            'SHA256',
            'Catégories',
            'Date modification',
            'Taille (octets)',
            'Origine détection',
        )]

        for enregistrement in donneesIOC:
            lignesIOCExcel.append((
                enregistrement['chemin'],
                enregistrement['sha256'],
                ', '.join(
                    enregistrement['categories']
                ),
                enregistrement[
                    'date_modification'
                ],
                enregistrement[
                    'taille_octets'
                ],
                enregistrement[
                    'origine_detection'
                ],
            ))

        enregistrerRapportExcel(
            cheminIOCExcel,
            lignesIOCExcel,
            'IOC ' + NOM_SCAN,
        )

        cheminIOCJson.write_text(
            json.dumps(
                donneesIOC,
                ensure_ascii=False,
                indent=2,
            ),
            encoding='utf-8',
        )

        doublons = {
            hachage: sorted(set(chemins))
            for hachage, chemins
            in fichiersParHachage.items()
            if len(set(chemins)) > 1
        }

        if doublons:
            lignesDoublons = [
                'DOUBLONS DE HACHAGE '
                '(MÊME FICHIER DÉTECTÉ '
                'À PLUSIEURS ENDROITS DU SITE) - '
                + str(len(doublons))
                + ' groupe(s)',
                '',
            ]

            for hachage in sorted(doublons):
                chemins = doublons[hachage]

                lignesDoublons.append(
                    hachage
                    + ' ('
                    + str(len(chemins))
                    + ' occurrence(s)) :'
                )

                lignesDoublons.extend(
                    '  ' + chemin
                    for chemin in chemins
                )
                lignesDoublons.append('')

            cheminIOCDoublons.write_text(
                '\n'.join(lignesDoublons),
                encoding='utf-8',
            )

            print(colored(
                str(len(doublons))
                + ' groupe(s) de fichiers '
                'dupliqués : '
                + str(cheminIOCDoublons),
                'yellow',
            ))

        print(colored(
            'Export IOC enregistré : '
            + str(cheminDossierIOC),
            'green',
        ))

    else:
        print(colored(
            "Aucun fichier suspect : "
            "pas d'export IOC généré.",
            'blue',
        ))

    # -------------------------------------------------------------------------
    # RAPPELS
    # -------------------------------------------------------------------------

    # L'interface présentera ces consignes dans sa page dédiée au nettoyage.
    # Les alertes de diagnostic ci-dessous restent visibles dans les deux modes.
    if ORIGINE_EXECUTION != 'interface':
        print('')
        print(colored(
            "Rappels de l'exécution "
            'du script SSH :',
            'yellow',
        ))

        if fichiersAProposer:
            print(
                '1. Ouvrez '
                + cheminScriptSSH.name
                + ' et collez son bloc complet dans un terminal SSH Bash, '
                'placé à la racine du site.'
            )
            print(
                '2. Vérifiez la simulation, puis saisissez CONFIRMER '
                'pour appliquer la mise en quarantaine.'
            )
            print(
                '3. Vérifiez ensuite le '
                'fonctionnement du site.'
            )

        if htaccessAProposer:
            print(
                '4. '
                + cheminScriptSSHHtaccess.name
                + ' ne corrige que les .htaccess '
                'signalés hors racine, avec '
                'sauvegarde préalable.'
            )

    if fichiersProtegesSuspects:
        print(colored(
            'ATTENTION : fichier(s) protégé(s) '
            'signalé(s), jamais inclus dans '
            'la quarantaine automatique : '
            + ', '.join(
                fichiersProtegesSuspects
            ),
            'yellow',
        ))

    if htaccessRacineFlagge:
        print('')
        print(colored(
            '=== ALERTE .HTACCESS RACINE ===',
            'yellow',
        ))
        print(colored(
            'Le .htaccess racine est suspect '
            'mais reste volontairement hors '
            'de tout script automatique.',
            'yellow',
        ))

    # SI CETTE EXÉCUTION N'A TROUVÉ AUCUN FICHIER SUSPECT, LES DEUX DOSSIERS
    # DE COPIE DES SUSPECTS DOIVENT DISPARAÎTRE, MÊME S'ILS CONTIENNENT DES
    # RÉSIDUS D'UNE EXÉCUTION PRÉCÉDENTE.
    if not fichiersSuspects:
        for dossier in (
            cheminDossierSuspectsArborescence,
            cheminDossierSuspectsCumul,
        ):
            if dossier.exists():
                supprimerArborescence(
                    dossier
                )

            if dossier.exists():
                print(colored(
                    'ATTENTION : impossible de supprimer le dossier de suspects : '
                    + str(dossier),
                    'yellow',
                ))

    # PASSAGE FINAL INCONDITIONNEL, QUEL QUE SOIT LE CHEMIN DE CODE EMPRUNTÉ
    # CI-DESSUS : GARANTIT QU'AUCUN DOSSIER (SUSPECTS OU IOC) NE RESTE VIDE SUR
    # LE DISQUE EN FIN D'EXÉCUTION.
    nettoyerDossiersSuspectsVides()


