"""Lecture seule des paramètres ScanPur dans sites et configuration."""
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3


def chemin_base():
    local = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
    return local / 'GhostRider' / 'GhostRider.db'


@dataclass(frozen=True)
class ConfigurationScanPur:
    id_site: int
    site: str
    ZONE_FANTOME: str
    REPERTOIRE_SITE_PIRATE: str
    REPERTOIRE_BLANCHIS: str


def charger_configuration(id_site, base=None):
    """Lire le site désigné ; aucun repli sur un fichier ou un autre site."""
    if type(id_site) is not int or id_site <= 0:
        raise ValueError('ID_SITE doit être un entier strictement positif.')
    fichier = Path(base or chemin_base()).expanduser().resolve()
    if not fichier.is_file():
        raise ValueError('Base SQLite de Scan fichiers introuvable : ' + str(fichier))
    connexion = None
    try:
        connexion = sqlite3.connect(fichier.as_uri() + '?mode=ro', uri=True, timeout=10)
        connexion.row_factory = sqlite3.Row
        connexion.execute('PRAGMA foreign_keys=ON')
        connexion.execute('PRAGMA query_only=ON')
        sites = {r['name'] for r in connexion.execute('PRAGMA table_info(sites)')}
        communs = {r['name'] for r in connexion.execute('PRAGMA table_info(configuration)')}
        if not {'id', 'site', 'repertoire_site_pirate', 'configuration_id'} <= sites:
            raise ValueError('La table sites ou ses champs pour Scan fichiers sont absents de la base SQLite.')
        if not {'id', 'zone_fantome', 'repertoire_blanchis'} <= communs:
            raise ValueError('La table configuration ou ses champs pour Scan fichiers sont absents de la base SQLite.')
        ligne = connexion.execute('''
            SELECT s.id, s.site, s.repertoire_site_pirate, s.configuration_id,
                   c.id AS configuration_trouvee, c.zone_fantome, c.repertoire_blanchis
            FROM sites AS s
            LEFT JOIN configuration AS c ON c.id = s.configuration_id
            WHERE s.id = ?
        ''', (id_site,)).fetchone()
        if ligne is None:
            raise ValueError('Aucun site pour ID_SITE = ' + str(id_site) + '.')
        if type(ligne['configuration_id']) is not int or ligne['configuration_id'] <= 0:
            raise ValueError('sites.configuration_id est à renseigner pour ID_SITE = ' + str(id_site) + '.')
        if ligne['configuration_trouvee'] is None:
            raise ValueError('La configuration ' + str(ligne['configuration_id']) + ' associée au site est introuvable.')
        for champ in ('zone_fantome', 'repertoire_site_pirate', 'repertoire_blanchis'):
            if not isinstance(ligne[champ], str) or not ligne[champ].strip():
                raise ValueError('Le champ ' + champ + ' est à renseigner pour ID_SITE = ' + str(id_site) + '.')
        return ConfigurationScanPur(ligne['id'], ligne['site'], ligne['zone_fantome'],
                                    ligne['repertoire_site_pirate'], ligne['repertoire_blanchis'])
    except sqlite3.Error:
        raise ValueError('Impossible de lire la base SQLite de Scan fichiers : fichier invalide, verrouillé ou inaccessible.') from None
    finally:
        if connexion is not None:
            connexion.close()
