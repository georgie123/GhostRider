"""Interface ScanPur ; le moteur et le chargeur restent dans modules/."""

import os
from pathlib import Path
import sys

VERSION = '1.5'
VERSION_WINDOWS = tuple(map(int, VERSION.split('.'))) + (0, 0)
PAGES_COMMUNES = ('Zone fantôme', 'Sites', 'Scan', 'Diagnostics', 'Nettoyages')
PROFILS = {
    'stable': ('GhostRider', PAGES_COMMUNES),
    'dev': ('GhostRider-Dev', PAGES_COMMUNES + ('Protection (en test)', 'Analyse BDD (en test)')),
}

if getattr(sys, 'frozen', False):
    PROFIL = Path(__file__).with_name('profil.txt').read_text(encoding='ascii').strip()
else:
    PROFIL = os.environ.get('GHOSTRIDER_PROFIL', 'stable')
if PROFIL not in PROFILS:
    raise ValueError(f'Profil GhostRider inconnu : {PROFIL!r}. Choisir stable ou dev.')
NOM_APPLICATION, PAGES_MENU = PROFILS[PROFIL]
