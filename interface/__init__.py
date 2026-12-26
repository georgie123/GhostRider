"""Interface ScanPur ; le moteur et le chargeur restent dans modules/."""

import os
from pathlib import Path
import sys

VERSION = '1.6.1'
# Windows attend toujours quatre nombres.
VERSION_WINDOWS = (tuple(map(int, VERSION.split('.'))) + (0, 0, 0))[:4]
# Identifiant et titre de chaque page, dans l'ordre du menu.
PAGES = {
    'zone': 'Zone fantôme', 'sites': 'Sites', 'scan_fichiers': 'Scan fichiers', 'scan_bdd': 'Scan BDD (en test)',
    'diagnostics': 'Diagnostics', 'nettoyages': 'Nettoyages', 'protection': 'Protection (en test)',
}
PAGES_EN_TEST = ('scan_bdd', 'protection')
PROFILS = {
    'stable': ('GhostRider', tuple(page for page in PAGES if page not in PAGES_EN_TEST)),
    'dev': ('GhostRider-Dev', tuple(PAGES)),
}

if getattr(sys, 'frozen', False):
    PROFIL = Path(__file__).with_name('profil.txt').read_text(encoding='ascii').strip()
else:
    PROFIL = os.environ.get('GHOSTRIDER_PROFIL', 'stable')
if PROFIL not in PROFILS:
    raise ValueError(f'Profil GhostRider inconnu : {PROFIL!r}. Choisir stable ou dev.')
NOM_APPLICATION, PAGES_MENU = PROFILS[PROFIL]
