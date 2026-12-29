"""Lecture des résultats existants, sans modifier les fichiers d'analyse."""
from pathlib import Path
from datetime import datetime
import re
import sqlite3
from contextlib import closing
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from interface.langues import t
from modules.sp_params import charger_configuration
from modules.sp_scan import NOM_MARQUEUR_INCOMPLET, resoudreRepertoire
from modules.chemins_analyses import valider_destination

COLONNES = ('Fichier suspect', 'Chemin destination blanchiment')
CLASSEUR = '_Fichiers Suspects Gestion Scan fichiers.xlsx'
COLONNES_RAPPORT = ('Type', 'Catégorie', 'Chemin')
CLASSEUR_RAPPORT = 'Scan fichiers - Rapport Analyse.xlsx'
RAPPORT_TEXTE = 'Scan fichiers - Rapport Analyse.txt'
# Phrases traduites à l'affichage.
MESSAGES_GESTION = dict(
    absent='Classeur de gestion de Scan fichiers absent.',
    verrouille='Le classeur de gestion de Scan fichiers est inaccessible ou verrouillé. Fermez-le puis actualisez la page.',
    illisible='Impossible de lire le classeur de gestion de Scan fichiers\u00a0: {erreur}',
)
MESSAGES_RAPPORT = dict(
    absent='Classeur Rapport de Scan fichiers absent.',
    verrouille='Le classeur Rapport de Scan fichiers est inaccessible ou verrouillé. Fermez-le puis actualisez la page.',
    illisible='Impossible de lire le classeur Rapport de Scan fichiers\u00a0: {erreur}',
)
MOIS_FR = ('janv', 'févr', 'mars', 'avr', 'mai', 'juin',
           'juil', 'août', 'sept', 'oct', 'nov', 'déc')


def est_incomplet(dossier):
    """Le moteur ne retire cette marque qu'à la fin normale d'un scan."""
    return (Path(dossier) / NOM_MARQUEUR_INCOMPLET).exists()


def est_analyse(dossier):
    return est_incomplet(dossier) or (Path(dossier) / RAPPORT_TEXTE).is_file() or (Path(dossier) / CLASSEUR).is_file()


def lire_date_scan(dossier):
    """Date de l'en-tête du rapport, indépendante des modifications des sorties."""
    fichier = Path(dossier) / RAPPORT_TEXTE
    try:
        if fichier.is_symlink() or not fichier.is_file():
            return t('Date du scan indisponible')
        with fichier.open(encoding='utf-8-sig') as rapport:
            entete = rapport.readline(256).strip()
        prefixe = 'RAPPORT DE SCAN FICHIERS - '
        if not entete.startswith(prefixe):
            return t('Date du scan indisponible')
        date = datetime.strptime(entete[len(prefixe):], '%Y-%m-%d %H:%M:%S')
        return t('{jour} {mois} {annee} à {heure}h{minute}', jour=date.day, mois=t(MOIS_FR[date.month - 1]),
                 annee=date.year, heure=date.hour, minute=f'{date.minute:02d}')
    except (OSError, ValueError, UnicodeError):
        return t('Date du scan indisponible')


def chemins_site(identifiant, base):
    configuration = charger_configuration(identifiant, base)
    travail = resoudreRepertoire(configuration.ZONE_FANTOME, Path(base).resolve().parent)
    site = resoudreRepertoire(configuration.REPERTOIRE_SITE_PIRATE, travail)
    racine = travail / (site.name + ' - Diagnostics')
    sortie = racine / 'Scan fichiers'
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
                    message='', erreur=False, incomplet=est_incomplet(sortie), analyse=est_analyse(sortie), signes={},
                    rapport=dict(lignes=[], message=t('Aucun répertoire de diagnostics pour ce site.'), erreur=False))
    resultat['autres'] = autres_analyses(identifiant, base, sortie)
    if not racine.exists():
        resultat['message'] = t('Aucun répertoire de diagnostics pour ce site.')
        return resultat
    resultat.update(lire_classeur(sortie / CLASSEUR, COLONNES, MESSAGES_GESTION))
    resultat['rapport'] = lire_classeur(sortie / CLASSEUR_RAPPORT, COLONNES_RAPPORT, MESSAGES_RAPPORT, 'Détail')
    resultat['signes'] = regrouper_signes(resultat['rapport'])
    return resultat


def regrouper_signes(rapport):
    """Signes et catégories de chaque fichier. Les nombres propres à un fichier, comme une taille, ne distinguent pas deux signes."""
    signes = {}
    for (genre, categorie, chemin), detail in zip(rapport['lignes'], rapport.get('details', ())):
        motif = re.match(r'ligne \d+ \[(.*?)\] : ', detail, re.DOTALL)
        categories, trouves = signes.setdefault(chemin, (set(), set()))
        categories.add(categorie)
        trouves.add((genre, categorie, re.sub(r'\d+(?:[.,]\d+)?', '#', motif[1]) if motif else ''))
    return {chemin: (tuple(sorted(filter(None, categories))), frozenset(trouves)) for chemin, (categories, trouves) in signes.items()}


def lire_classeur(fichier, colonnes, messages, detail=None):
    """Une erreur de lecture reste propre à son tableau ; aucun fichier écrit. La colonne « detail », facultative, est lue à part."""
    resultat = dict(lignes=[], message='', erreur=False)
    livre = None
    try:
        if not fichier.exists():
            resultat['message'] = t(messages['absent'])
            return resultat
        if fichier.is_symlink() or fichier.resolve().parent != fichier.parent or not fichier.is_file():
            raise ValueError(t('Le classeur n’est pas un fichier local valide.'))
        livre = load_workbook(fichier, read_only=True, data_only=False, keep_links=False)
        feuille = livre.worksheets[0]
        cellules = feuille.iter_rows(min_col=1, max_col=len(colonnes) + (detail is not None))
        entetes = tuple(c.value for c in next(cellules, ()))
        avec_detail = detail is not None and entetes[len(colonnes):] == (detail,)
        if avec_detail:
            resultat['details'] = []
        if entetes[:len(colonnes)] != colonnes:
            raise ValueError(t('Colonnes attendues : {colonnes}.', colonnes=', '.join(colonnes)))
        for ligne in cellules:
            valeurs = tuple('' if c.value is None else str(c.value) for c in ligne)
            if any(valeurs[:len(colonnes)]):
                resultat['lignes'].append(valeurs[:len(colonnes)])
                if avec_detail:
                    resultat['details'].append(valeurs[-1])
        nombre = len(resultat['lignes'])
        resultat['message'] = (t('{nombre} ligne(s) — lecture seule.', nombre=nombre) if nombre
                               else t('Le classeur ne contient aucun fichier à afficher.'))
    except PermissionError:
        resultat.update(message=t(messages['verrouille']), erreur=True)
        resultat['lignes'] = []
    except (OSError, BadZipFile, InvalidFileException, ParseError, ValueError, KeyError, IndexError) as exc:
        resultat.update(message=t(messages['illisible'], erreur=exc), erreur=True)
        resultat['lignes'] = []
    finally:
        if livre is not None:
            livre.close()
    return resultat
