"""ScanPur : sélectionner le site dans la base SQLite locale."""

# Identifiant de la ligne de la table sites à analyser.
ID_SITE = 1
# Code de sortie d'un scan arrêté à la demande de l'utilisateur.
CODE_ARRET = 3

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import sp_scan
from modules.sp_params import charger_configuration, chemin_base


def analyser(origine_execution='autonome'):
    base = chemin_base()
    configuration = charger_configuration(ID_SITE, base)
    print('Configuration de Scan fichiers : site ' + str(configuration.id_site) + ' — ' + configuration.site)
    sp_scan.configurer(configuration, dossier_configuration=base.parent,
                       origine_execution=origine_execution)
    if sp_scan.analyser() is False:
        raise SystemExit(CODE_ARRET)


if __name__ == '__main__':
    import argparse
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument('--id-site', type=int, default=ID_SITE,
                           help='Identifiant du site dans la base SQLite locale.')
    arguments.add_argument('--origine', choices=('autonome', 'interface'), default='autonome',
                           help='Origine du lancement, mentionnée dans le rapport.')
    options = arguments.parse_args()
    ID_SITE = options.id_site
    try:
        analyser(origine_execution=options.origine)
    except (ValueError, OSError) as erreur:
        print('ERREUR : ' + str(erreur))
        raise SystemExit(1)
