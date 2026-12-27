"""Production locale des blocs à coller ; aucune connexion ni exécution SSH."""
from pathlib import PureWindowsPath
import sqlite3

from interface.analyses import lire_analyses
from interface.langues import t
from interface.quarantaine import NOM_SCRIPT, enregistrer_lot, publier_script
from modules import sp_scan

NOMS = (NOM_SCRIPT, 'Scan fichiers - Htaccess.ztxt')


def cible_relative(texte):
    windows = PureWindowsPath(texte)
    chemin = texte.replace('\\', '/')
    parties = chemin.split('/')
    if (not texte or windows.drive or windows.root or ':' in texte
            or any(p in ('', '.', '..') for p in parties)
            or any(ord(c) < 32 or ord(c) == 127 for c in texte)):
        raise ValueError(t('Chemin relatif non valide : {chemin}', chemin=repr(texte)))
    if chemin in sp_scan.FICHIERS_PROTEGES or chemin == '.htaccess':
        raise ValueError(t('Fichier protégé : {chemin}', chemin=chemin))
    return chemin


def bloc_a_coller(elements, htaccess=False):
    """Utiliser le même bloc Bash que le mode autonome, textes dans la langue de l'interface."""
    return sp_scan.blocNettoyageAColler(elements, htaccess, traduire=t)


def produire_commandes(identifiant, base, lignes):
    resultat = dict(produits=[], erreurs=[], dossier=None)
    try:
        if not lignes:
            raise ValueError(t('Cochez au moins un fichier dans Nettoyages.'))
        courant = lire_analyses(identifiant, base)
        if courant['erreur']:
            raise ValueError(courant['message'])
        presentes = {tuple(ligne) for ligne in courant['lignes']}
        cibles = []
        for ligne in dict.fromkeys(tuple(ligne) for ligne in lignes):
            if ligne not in presentes:
                raise ValueError(t('La sélection a changé\u00a0; actualisez les résultats.'))
            try:
                relatif = cible_relative(ligne[0])
                if relatif.rsplit('/', 1)[-1] == '.htaccess':
                    raise ValueError(t('Protection des .htaccess en cours de préparation : {chemin}', chemin=relatif))
                cibles.append(relatif)
            except ValueError as exc:
                resultat['erreurs'].append(str(exc))
        if not cibles:
            raise ValueError(t('Aucune cible sélectionnée admissible. Aucun fichier produit.'))
        elements = sorted(set(cibles))
        numero = enregistrer_lot(identifiant, base, elements, bloc_a_coller(elements))
        try:
            destination = publier_script(identifiant, base, numero)
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise ValueError(t('Lot conservé. Utilisez «\u00a0Ouvrir le dossier du script\u00a0» pour réessayer. {erreur}', erreur=exc)) from exc
        resultat['dossier'] = destination.parent
        resultat['produits'].append(destination)
    except (OSError, ValueError, sqlite3.Error) as exc:
        resultat['erreurs'].append(str(exc))
    return resultat


def produire_protection(identifiant, base):
    """Protection reste désactivée dans l'attente de sa réalisation."""
    return dict(produits=[], erreurs=[t('La production du fichier de protection est en cours de préparation.')], dossier=None)
