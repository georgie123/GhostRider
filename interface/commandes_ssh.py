"""Production locale des blocs à coller ; aucune connexion ni exécution SSH."""
import os
from pathlib import Path, PureWindowsPath
import tempfile

from interface.analyses import chemins_site, lire_analyses
from interface.blanchiment import verifier_chemin
from modules import sp_scan

NOMS = ('ScanPur - Nettoyage.ztxt', 'ScanPur - Htaccess.ztxt')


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
        sortie = chemins_site(identifiant, base)[3]
        verifier_chemin(sortie)
        sortie.mkdir(parents=True, exist_ok=True)
        resultat['dossier'] = sortie
        for nom, elements, htaccess in ((NOMS[0], cibles, False),):
            temporaire = None
            try:
                destination = sortie / nom
                verifier_chemin(destination)
                contenu = bloc_a_coller(sorted(set(elements)), htaccess)
                fd, chemin = tempfile.mkstemp(prefix='.ghostrider-commandes-', suffix='.tmp', dir=sortie)
                temporaire = Path(chemin)
                with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as fichier:
                    fichier.write(contenu)
                verifier_chemin(destination)
                os.replace(temporaire, destination)
                resultat['produits'].append(destination)
            except (OSError, ValueError) as exc:
                resultat['erreurs'].append(nom + ' : ' + str(exc))
            finally:
                if temporaire is not None and temporaire.exists():
                    temporaire.unlink()
    except (OSError, ValueError) as exc:
        resultat['erreurs'].append(str(exc))
    return resultat


def produire_protection(identifiant, base):
    """Point de départ de Protection : fichier vide, remplacé atomiquement."""
    resultat = dict(produits=[], erreurs=[], dossier=None)
    temporaire = None
    try:
        sortie = chemins_site(identifiant, base)[3]
        verifier_chemin(sortie)
        sortie.mkdir(parents=True, exist_ok=True)
        resultat['dossier'] = sortie
        destination = sortie / NOMS[1]
        verifier_chemin(destination)
        fd, chemin = tempfile.mkstemp(prefix='.ghostrider-protection-', suffix='.tmp', dir=sortie)
        temporaire = Path(chemin)
        os.close(fd)
        verifier_chemin(destination)
        os.replace(temporaire, destination)
        resultat['produits'].append(destination)
    except (OSError, ValueError) as exc:
        resultat['erreurs'].append(NOMS[1] + ' : ' + str(exc))
    finally:
        if temporaire is not None and temporaire.exists():
            temporaire.unlink()
    return resultat
