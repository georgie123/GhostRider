# Fabrication d'un seul exécutable, sans console ni dossier compagnon.
from pathlib import Path

dossier = Path(SPECPATH)
racine = dossier.parent
a = Analysis(
    [str(dossier / 'lanceur.py')], pathex=[str(racine)],
    binaries=[], datas=[(str(dossier / 'ressources'), 'interface/ressources')],
    hiddenimports=['scans.ScanPur', 'openpyxl', 'PySide6.QtSvg'],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets',
              'PySide6.QtPdf', 'PySide6.QtQml', 'PySide6.QtQuick',
              'matplotlib', 'scipy', 'pytest', 'IPython', 'notebook',
              'tkinter', 'sqlalchemy', 'MySQLdb'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name='GhostRider-Dev', debug=False, bootloader_ignore_signals=False,
          strip=False, upx=False, console=False,
          version=str(dossier / 'version_windows.txt'),
          icon=str(dossier / 'ressources/GestionPiratage.ico'))
