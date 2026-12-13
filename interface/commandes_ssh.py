"""Production locale des blocs à coller ; aucune connexion ni exécution SSH."""
from pathlib import PureWindowsPath
import sqlite3

from interface.analyses import lire_analyses
from interface.quarantaine import NOM_SCRIPT, enregistrer_lot, publier_script
from modules import sp_scan

NOMS = (NOM_SCRIPT, 'ScanPur - Htaccess.ztxt')


def cible_relative(texte):
    windows = PureWindowsPath(texte)
    chemin = texte.replace('\\', '/')
    parties = chemin.split('/')
    if (not texte or windows.drive or windows.root or ':' in texte
            or any(p in ('', '.', '..') for p in parties)
            or any(ord(c) < 32 or ord(c) == 127 for c in texte)):
        raise ValueError('Chemin relatif non valide : ' + repr(texte))
    if chemin in sp_scan.FICHIERS_PROTEGES or chemin == '.htaccess':
        raise ValueError('Fichier protégé : ' + chemin)
    return chemin


def bloc_a_coller(elements, htaccess=False):
    """Utiliser le même bloc Bash que le mode autonome."""
    return sp_scan.blocNettoyageAColler(elements, htaccess)


def produire_commandes(identifiant, base, lignes):
    resultat = dict(produits=[], erreurs=[], dossier=None)
    try:
        if not lignes:
            raise ValueError('Cochez au moins un fichier dans Nettoyages.')
        courant = lire_analyses(identifiant, base)
        if courant['erreur']:
            raise ValueError(courant['message'])
        presentes = {tuple(ligne) for ligne in courant['lignes']}
        cibles = []
        for ligne in dict.fromkeys(tuple(ligne) for ligne in lignes):
            if ligne not in presentes:
                raise ValueError('La sélection a changé ; actualisez les résultats.')
            try:
                relatif = cible_relative(ligne[0])
                if relatif.rsplit('/', 1)[-1] == '.htaccess':
                    raise ValueError('Protection des .htaccess en cours de préparation : ' + relatif)
                cibles.append(relatif)
            except ValueError as exc:
                resultat['erreurs'].append(str(exc))
        if not cibles:
            raise ValueError('Aucune cible sélectionnée admissible. Aucun fichier produit.')
        elements = sorted(set(cibles))
        numero = enregistrer_lot(identifiant, base, elements, bloc_a_coller(elements))
        try:
            destination = publier_script(identifiant, base, numero)
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise ValueError('Lot conservé. Utilisez « Ouvrir le dossier du script » pour réessayer. ' + str(exc)) from exc
        resultat['dossier'] = destination.parent
        resultat['produits'].append(destination)
    except (OSError, ValueError, sqlite3.Error) as exc:
        resultat['erreurs'].append(str(exc))
    return resultat


def produire_protection(identifiant, base):
    """Protection reste désactivée dans l'attente de sa réalisation."""
    return dict(produits=[], erreurs=['La production du fichier de protection est en cours de préparation.'], dossier=None)
