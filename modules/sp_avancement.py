"""Avancement et arrêt du scan de fichiers ; sans observateur, comme en mode autonome, rien n'est mesuré."""
import os

# Appelé avec (étape, travail fait, travail total) ; renvoie vrai pour demander l'arrêt du scan.
observateur = None

# Le temps passé dépend du nombre de fichiers et de la quantité de texte lue.
# Rapports mesurés sur de vrais sites : les images et archives ne sont pas lues, les lignes géantes à peine analysées.
COUT_PAR_FICHIER = 600
COUT_SANS_LECTURE = 150
ALLEGEMENT_LIGNES_LONGUES, ALLEGEMENT_STYLES = 12, 3


def signaler(etape, fait=0, total=0):
    return bool(observateur is not None and observateur(etape, fait, total))


def cout(nom, taille, extensions_lues, taille_max, binaires=()):
    """Travail estimé d'un fichier, d'après son nom et sa taille seulement."""
    nom = nom.lower()
    extension = os.path.splitext(nom)[1]
    if extension in binaires or (taille > taille_max and extension not in extensions_lues):
        return COUT_SANS_LECTURE
    if '.min.' in nom or extension in ('.map', '.svg'):
        taille //= ALLEGEMENT_LIGNES_LONGUES
    elif extension == '.css':
        taille //= ALLEGEMENT_STYLES
    return COUT_PAR_FICHIER + taille


def mesurer(racine, exclus, extensions_lues, taille_max, binaires=()):
    """Travail total, avec les mêmes répertoires exclus que l'analyse. Zéro sans observateur ou après un arrêt."""
    total, nombre, dossiers = 0, 0, [racine]
    while observateur is not None and dossiers:
        try:
            with os.scandir(dossiers.pop()) as entrees:
                for entree in entrees:
                    try:
                        if entree.is_dir(follow_symlinks=False):
                            if entree.name not in exclus and not entree.is_junction():
                                dossiers.append(entree.path)
                            continue
                        total += cout(entree.name, entree.stat().st_size, extensions_lues, taille_max, binaires)
                    except OSError:
                        total += COUT_PAR_FICHIER
                    nombre += 1
        except OSError:
            continue
        if signaler('preparation', nombre):
            return 0
    return total
