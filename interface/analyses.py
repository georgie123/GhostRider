"""Lecture des résultats existants, sans modifier les fichiers d'analyse."""
from pathlib import Path
from datetime import datetime
import sqlite3
from contextlib import closing
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from modules.sp_params import charger_configuration
from modules.sp_scan import resoudreRepertoire
from modules.chemins_analyses import valider_destination

COLONNES = ('Fichier suspect', 'Chemin destination blanchiment')
CLASSEUR = '_Fichiers Suspects Gestion ScanPur.xlsx'
COLONNES_RAPPORT = ('Type', 'Catégorie', 'Chemin')
CLASSEUR_RAPPORT = 'ScanPur - Rapport Analyse.xlsx'
RAPPORT_TEXTE = 'ScanPur - Rapport Analyse.txt'
MOIS_FR = ('janv', 'févr', 'mars', 'avr', 'mai', 'juin',
           'juil', 'août', 'sept', 'oct', 'nov', 'déc')


def lire_date_scan(dossier):
    """Date de l'en-tête du rapport, indépendante des modifications des sorties."""
    fichier = Path(dossier) / RAPPORT_TEXTE
    try:
        if fichier.is_symlink() or not fichier.is_file():
            return 'Date du scan indisponible'
        with fichier.open(encoding='utf-8-sig') as rapport:
            entete = rapport.readline(256).strip()
        prefixe = 'RAPPORT DE SCANPUR - '
        if not entete.startswith(prefixe):
            return 'Date du scan indisponible'
        date = datetime.strptime(entete[len(prefixe):], '%Y-%m-%d %H:%M:%S')
        return f'{date.day} {MOIS_FR[date.month - 1]} {date.year} à {date.hour}h{date.minute:02d}'
    except (OSError, ValueError, UnicodeError):
        return 'Date du scan indisponible'


def chemins_site(identifiant, base):
    configuration = charger_configuration(identifiant, base)
    travail = resoudreRepertoire(configuration.ZONE_FANTOME, Path(base).resolve().parent)
    site = resoudreRepertoire(configuration.REPERTOIRE_SITE_PIRATE, travail)
    racine = travail / (site.name + ' - Diagnostics')
    sortie = racine / 'ScanPur'
    valider_destination(racine, sortie, travail)
    return configuration, travail, racine, sortie


def inventorier_diagnostics(base):
    """Inventaire ScanPur indépendant du site choisi, avec erreurs explicites."""
    with closing(sqlite3.connect(Path(base).resolve().as_uri() + '?mode=ro', uri=True)) as connexion:
        sites = connexion.execute('SELECT id, site FROM sites ORDER BY site, id').fetchall()
    resultat, erreurs, vus = [], [], set()
    for cle, nom in sites:
        try:
            _, _, _, dossier = chemins_site(cle, base)
            if dossier.resolve() in vus or not dossier.is_dir():
                continue
            fichiers = sorted(p.name for p in dossier.iterdir()
                              if p.is_file() and not p.is_symlink()
                              and not p.name.startswith('_Cache')
                              and p.suffix.lower() in ('.txt', '.ztxt', '.xlsx', '.sh', '.json'))
            if fichiers:
                resultat.append((cle, nom, dossier, fichiers))
                vus.add(dossier.resolve())
        except (OSError, ValueError) as exc:
            erreurs.append(nom + ' : ' + str(exc))
    return resultat, erreurs


def autres_analyses(identifiant, base, courante):
    """Compatibilité du lecteur : résultats des autres sites."""
    diagnostics, _ = inventorier_diagnostics(base)
    return [(nom, dossier, fichiers) for cle, nom, dossier, fichiers in diagnostics
            if cle != identifiant and dossier.resolve() != courante.resolve()]


def lire_analyses(identifiant, base):
    _, _, racine, sortie = chemins_site(identifiant, base)
    resultat = dict(racine=racine, classeur=sortie / CLASSEUR, lignes=[], autres=[],
                    date_scan=lire_date_scan(sortie),
                    message='', erreur=False,
                    rapport=dict(lignes=[], message='Aucun répertoire de diagnostics pour ce site.', erreur=False))
    resultat['autres'] = autres_analyses(identifiant, base, sortie)
    if not racine.exists():
        resultat['message'] = 'Aucun répertoire de diagnostics pour ce site.'
        return resultat
    resultat.update(lire_classeur(sortie / CLASSEUR, COLONNES, 'de gestion ScanPur'))
    resultat['rapport'] = lire_classeur(sortie / CLASSEUR_RAPPORT, COLONNES_RAPPORT, 'Rapport ScanPur')
    return resultat


def lire_classeur(fichier, colonnes, nom):
    """Une erreur de lecture reste propre à son tableau ; aucun fichier écrit."""
    resultat = dict(lignes=[], message='', erreur=False)
    livre = None
    try:
        if not fichier.exists():
            resultat['message'] = 'Classeur ' + nom + ' absent.'
            return resultat
        if fichier.is_symlink() or fichier.resolve().parent != fichier.parent or not fichier.is_file():
            raise ValueError('Le classeur n’est pas un fichier local valide.')
        livre = load_workbook(fichier, read_only=True, data_only=False, keep_links=False)
        feuille = livre.worksheets[0]
        cellules = feuille.iter_rows(min_col=1, max_col=len(colonnes))
        entetes = next(cellules, ())
        if tuple(c.value for c in entetes) != colonnes:
            raise ValueError('Colonnes attendues : ' + ', '.join(colonnes) + '.')
        for ligne in cellules:
            valeurs = tuple('' if c.value is None else str(c.value) for c in ligne)
            if any(valeurs):
                resultat['lignes'].append(valeurs)
        nombre = len(resultat['lignes'])
        resultat['message'] = (str(nombre) + ' ligne(s) — lecture seule.' if nombre
                               else 'Le classeur ne contient aucun fichier à afficher.')
    except PermissionError:
        resultat.update(message='Le classeur ' + nom + ' est inaccessible ou verrouillé. Fermez-le puis actualisez la page.', erreur=True)
        resultat['lignes'] = []
    except (OSError, BadZipFile, InvalidFileException, ParseError, ValueError, KeyError, IndexError) as exc:
        resultat.update(message='Impossible de lire le classeur ' + nom + ' : ' + str(exc), erreur=True)
        resultat['lignes'] = []
    finally:
        if livre is not None:
            livre.close()
    return resultat
