"""Organisation des résultats des scans de fichiers, sans création de dossier."""
from pathlib import Path


def valider_destination(racine, sortie, travail):
    """Refuser une destination redirigée avant les écritures du moteur."""
    racine, sortie, travail = Path(racine), Path(sortie), Path(travail).resolve()
    for chemin, parent in ((racine, travail), (sortie, racine)):
        if (chemin.is_symlink()
                or getattr(chemin, 'is_junction', lambda: False)()
                or chemin.resolve().parent != parent
                or (chemin.exists() and not chemin.is_dir())):
            raise ValueError('Répertoire de sortie non valide : ' + str(chemin))
