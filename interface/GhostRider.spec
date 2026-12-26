# Fabrication d'un seul exécutable, sans console ni dossier compagnon.
from pathlib import Path
from runpy import run_path

dossier = Path(SPECPATH)
racine = dossier.parent
edition = run_path(str(dossier / '__init__.py'))
nom = edition['NOM_APPLICATION']
generation = dossier / 'build' / edition['PROFIL']
generation.mkdir(parents=True, exist_ok=True)
profil = generation / 'profil.txt'
profil.write_text(edition['PROFIL'], encoding='ascii')
version = generation / 'version_windows.txt'
version.write_text((dossier / 'version_windows.txt').read_text(encoding='utf-8').format(
    nom=nom, version=edition['VERSION'], numeros=edition['VERSION_WINDOWS'],
    version_fichier='.'.join(map(str, edition['VERSION_WINDOWS']))), encoding='utf-8')
# Les pilotes de bases de données ne servent qu'à la page Scan BDD de l'édition dev.
pilotes = ['MySQLdb', 'psycopg2']
avec_bdd = edition['PROFIL'] == 'dev'
a = Analysis(
    [str(dossier / 'lanceur.py')], pathex=[str(racine)],
    binaries=[], datas=[(str(dossier / 'ressources'), 'interface/ressources'), (str(profil), 'interface')],
    hiddenimports=['scans.ScanPur', 'openpyxl', 'PySide6.QtSvg'] + (pilotes + ['MySQLdb.cursors', 'MySQLdb.constants'] if avec_bdd else []),
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets',
              'PySide6.QtPdf', 'PySide6.QtQml', 'PySide6.QtQuick',
              'matplotlib', 'scipy', 'pytest', 'IPython', 'notebook',
              'tkinter', 'sqlalchemy'] + ([] if avec_bdd else pilotes),
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name=nom, debug=False, bootloader_ignore_signals=False,
          strip=False, upx=False, console=False,
          version=str(version),
          icon=str(dossier / 'ressources/GestionPiratage.ico'))
