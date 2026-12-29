"""Entrée graphique et processus enfant exécutant le ScanPur existant."""
from pathlib import Path
import sys

if not __package__ and not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def observer_scan(journal):
    """Écrire l'avancement à côté du journal et y lire la demande d'arrêt, deux fois par seconde au plus."""
    import json
    import time
    from modules import sp_avancement
    suivi, arret = journal.with_suffix('.avancement'), journal.with_suffix('.arret')
    etat = dict(instant=0.0, etape=None, arret=False)

    def observer(etape, fait, total):
        maintenant = time.monotonic()
        if etape != etat['etape'] or maintenant - etat['instant'] >= .5:
            etat.update(instant=maintenant, etape=etape, arret=etat['arret'] or arret.exists())
            try:
                with suivi.open('a', encoding='utf-8') as sortie:
                    sortie.write(json.dumps([etape, fait, total]) + '\n')
            except OSError:
                # L'avancement est une aide : il n'interrompt jamais le scan.
                pass
        return etat['arret']
    sp_avancement.observateur = observer


def executer_scan(identifiant, journal):
    import runpy
    import traceback
    # Un exécutable sans console n'a pas de stdout : journal commun aux deux modes.
    precedent = sys.stdout, sys.stderr, sys.argv
    try:
        with open(journal, 'w', encoding='utf-8', buffering=1) as sortie:
            sys.stdout = sys.stderr = sortie
            observer_scan(Path(journal))
            sys.argv = ['ScanPur.py', '--id-site', str(identifiant), '--origine', 'interface']
            try:
                runpy.run_module('scans.ScanPur', run_name='__main__')
                return 0
            except SystemExit as erreur:
                return erreur.code if isinstance(erreur.code, int) else 1
            except Exception:
                traceback.print_exc()
                return 1
    finally:
        sys.stdout, sys.stderr, sys.argv = precedent
        from modules import sp_avancement
        sp_avancement.observateur = None


def main():
    if len(sys.argv) == 5 and sys.argv[1] == '--executer-scan' and sys.argv[3] == '--journal':
        return executer_scan(int(sys.argv[2]), sys.argv[4])
    from PySide6.QtCore import QLockFile
    from PySide6.QtGui import QIcon, QColor, QPalette
    from PySide6.QtWidgets import QApplication, QMessageBox
    from modules.sp_params import chemin_base
    from interface.langues import choisir, lire_preference, t
    from interface.composants import traduire_qt
    from interface.stockage import Stockage
    from interface.fenetre import Fenetre
    from interface import NOM_APPLICATION, __file__ as fichier_interface
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NOM_APPLICATION)
    application = QApplication(sys.argv[:1])
    application.setApplicationName(NOM_APPLICATION)
    application.setStyle('Fusion')
    palette = QPalette()
    for role, couleur in ((QPalette.ColorRole.Window, '#F3F3F3'),
                          (QPalette.ColorRole.WindowText, '#1B1B1B'),
                          (QPalette.ColorRole.Base, '#FFFFFF'),
                          (QPalette.ColorRole.Text, '#1B1B1B'),
                          (QPalette.ColorRole.Button, '#FFFFFF'),
                          (QPalette.ColorRole.ButtonText, '#1B1B1B'),
                          (QPalette.ColorRole.Highlight, '#0F6CBD'),
                          (QPalette.ColorRole.HighlightedText, '#FFFFFF')):
        palette.setColor(role, QColor(couleur))
    application.setPalette(palette)
    application.setWindowIcon(QIcon(str(Path(fichier_interface).parent / 'ressources/GestionPiratage.ico')))
    base = chemin_base()
    choisir(lire_preference(base.parent))
    traduire_qt()
    try:
        base.parent.mkdir(parents=True, exist_ok=True)
        verrou = QLockFile(str(base.parent / 'interface.lock'))
        if not verrou.tryLock(100):
            QMessageBox.information(None, t('Interface déjà ouverte'),
                t('Une autre instance de l’interface est déjà ouverte. Revenez à sa fenêtre. '
                'Si elle ne répond plus, fermez GhostRider dans le Gestionnaire des tâches.'))
            return 1
        stockage = Stockage(base)
        stockage.initialiser()
    except Exception as erreur:
        QMessageBox.critical(None, t('Base SQLite indisponible'), str(erreur))
        return 1
    fenetre = Fenetre(stockage)
    fenetre.showMaximized()
    resultat = application.exec()
    verrou.unlock()
    return resultat


if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
