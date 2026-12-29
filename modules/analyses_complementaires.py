import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .maintenance import EcrireJsonAtomique, HachageFichier, SupprimerSortie


# DÉTECTE UNE COMBINAISON FORTE SANS EXÉCUTER NI DÉCODER LE PHP.
def ObfuscationLongue(Ligne, Seuil=5000):
    if len(Ligne) <= Seuil:
        return ''
    Minuscule = Ligne.lower()
    Execution = 'eval' in Minuscule and any(Mot in Minuscule for Mot in ('base64_decode', 'gzinflate', 'gzuncompress', 'gzdecode', 'str_rot13'))
    Echappements = len(re.findall(r'\\x[0-9a-f]{2}|\\[0-7]{3}', Ligne, re.I))
    Sauts = 'goto ' in Minuscule and Echappements >= 20
    return 'PHP FORTEMENT OBFUSQUÉ SUR LIGNE TRÈS LONGUE' if Execution or Sauts else ''


# RECONNAÎT UNE PAGE PHP QUI PERMET D'ENVOYER ET DE GÉRER LES FICHIERS DU SERVEUR, MÊME SANS FONCTION DANGEREUSE.
FORMULAIRE_ENVOI = re.compile(r'<input\b[^>]*\btype\s*=\s*\\?["\']?file\b', re.I)
GESTES_GESTIONNAIRE = tuple(re.compile(Motif, re.I) for Motif in (
    # Supprimer, modifier, renommer, parcourir.
    r'\bunlink\s*\(|\brmdir\s*\(|\bdelete\w*(?:file|dir|folder)\w*\s*[(=]|[?&](?:del|delete|remove)='
    r'|(?:name|value)\s*=\s*\\?["\'](?:del|delete|remove)\w*\\?["\']',
    r'<textarea\b|\bedit\w*file\w*\s*\(|[?&]edit=',
    r'\brename\w*\s*\(|\brename=|(?:name|value)\s*=\s*\\?["\'](?:rename|newname|new_name|oldname)\w*\\?["\']',
    r'\b(?:opendir|scandir|readdir|DirectoryIterator|is_dir|getcwd|fileperms)\b',
))


def GestionnaireFichiers(Contenu):
    if '<?' not in Contenu or not FORMULAIRE_ENVOI.search(Contenu):
        return ''
    Gestes = sum(bool(Motif.search(Contenu)) for Motif in GESTES_GESTIONNAIRE)
    return 'GESTIONNAIRE DE FICHIERS WEB' if Gestes >= 3 else ''


# MESURE UN INDICE D'ENCODAGE, PAS UNE PREUVE DE COMPROMISSION.
def Entropie(Texte):
    if not Texte:
        return 0
    return -sum((Nombre / len(Texte)) * math.log2(Nombre / len(Texte)) for Nombre in Counter(Texte).values())


# AJOUTE DES INDICES ET IOC INDÉPENDANTS, SANS MODIFIER LES CIBLES DE QUARANTAINE.
def AnalyserComplements(Racine, Sortie, Cms, EmpreintesBlanchies=(), Suspects=()):
    from .fonctions_generiques import exporterExcelMisEnForme
    import pandas as pd
    Racine, Sortie = Path(Racine), Path(Sortie)
    FichierJson = Sortie / ('Analyse complémentaire - ' + Cms + '.json')
    FichierExcel = FichierJson.with_suffix('.xlsx')
    for Fichier in (FichierJson, FichierExcel):
        if not SupprimerSortie(Fichier):
            raise OSError('Ancienne sortie complémentaire inaccessible : ' + str(Fichier))
    Dates = defaultdict(list)
    Fichiers, Resultats, Erreurs = [], [], []
    for Chemin in Racine.rglob('*'):
        if Chemin.is_symlink() or not Chemin.is_file():
            continue
        try:
            Etat = Chemin.stat()
            Dates[Chemin.parent].append(Etat.st_mtime)
            Fichiers.append((Chemin, Etat))
        except OSError as Erreur:
            Erreurs.append({'chemin': str(Chemin), 'erreur': str(Erreur)})
    Suspects = set(Suspects)
    for Chemin, Etat in Fichiers:
        Relatif = Chemin.relative_to(Racine).as_posix()
        Indices = []
        try:
            with Chemin.open('rb') as Fichier:
                Entete = Fichier.read(16)
                Fichier.seek(0)
                Contenu = Fichier.read(300000).decode('utf-8', errors='ignore')
            Archive = Entete.startswith((b'PK\x03\x04', b'\x1f\x8b'))
            if Archive and Chemin.suffix.lower() not in {'.zip', '.gz', '.tgz', '.docx', '.xlsx', '.pptx', '.jar', '.odt', '.ods'}:
                Indices.append('Signature archive sous extension inattendue')
            Vendor = any(Segment in {'vendor', '3rdparty', 'node_modules', 'cache', 'tmp'} for Segment in Chemin.parts)
            if not Vendor and Chemin.suffix.lower() in {'.php', '.phtml', '.js'}:
                if any(Entropie(Motif.group()) >= 4.5 for Motif in re.finditer(r'[A-Za-z0-9+/=]{160,}', Contenu)):
                    Indices.append('Chaîne à forte entropie, indice faible')
            if len(Dates[Chemin.parent]) >= 5:
                Ecart = abs(Etat.st_mtime - statistics.median(Dates[Chemin.parent])) / 86400
                if Ecart >= 30:
                    Indices.append('Date atypique dans le dossier, écart en jours : ' + str(round(Ecart)))
            if not Indices and Relatif not in Suspects:
                continue
            Hachage = HachageFichier(Chemin)
            if Hachage in EmpreintesBlanchies:
                continue
            Resultats.append({'chemin': Relatif, 'sha256': Hachage, 'indices': Indices, 'origine': 'analyse comparative' if Relatif in Suspects else 'complément sans décision de nettoyage', 'taille': Etat.st_size, 'modification': datetime.fromtimestamp(Etat.st_mtime).isoformat()})
        except OSError as Erreur:
            Erreurs.append({'chemin': Relatif, 'erreur': str(Erreur)})
    if Resultats or Erreurs:
        EcrireJsonAtomique(FichierJson, {'cms': Cms, 'resultats': Resultats, 'erreurs': Erreurs})
        Feuilles = {}
        if Resultats:
            Feuilles['Indices et IOC'] = pd.DataFrame([{**Ligne, 'indices': ', '.join(Ligne['indices'])} for Ligne in Resultats])
        if Erreurs:
            Feuilles['Erreurs de lecture'] = pd.DataFrame(Erreurs)
        exporterExcelMisEnForme(FichierExcel, Feuilles)
    return Resultats
