"""Composants visuels communs aux pages et aux tableaux."""
from PySide6.QtCore import QCoreApplication, QLibraryInfo, QRectF, QSize, Qt, QTranslator
from PySide6.QtGui import QPainterPath, QRegion
from PySide6.QtWidgets import QComboBox, QListView, QStyledItemDelegate, QStyle, QLabel, QSizePolicy

from interface.langues import langue, t

_traduction_qt = None


def traduire_qt():
    """Textes propres à Qt, comme OK ou Copier, dans la langue courante."""
    global _traduction_qt
    application = QCoreApplication.instance()
    if _traduction_qt is not None:
        application.removeTranslator(_traduction_qt)
    _traduction_qt = QTranslator(application)
    if _traduction_qt.load('qtbase_' + langue(), QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        application.installTranslator(_traduction_qt)


def texte(contenu, nom=None):
    label = QLabel(contenu)
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if nom:
        label.setObjectName(nom)
    return label


class SelectionListe(QStyledItemDelegate):
    def paint(self, peintre, option, index):
        option.state &= ~QStyle.StateFlag.State_HasFocus
        super().paint(peintre, option, index)


class ListeDeroulante(QComboBox):
    def showPopup(self):
        popup = self.view().window()
        popup.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        popup.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        popup.setObjectName('listePopup')
        popup.setStyleSheet('QFrame#listePopup { background: white; border: 1px solid #C8C8C8; '
                            'border-radius: 8px; } '
                            'QListView { background: white; border: none; padding: 6px; }')
        super().showPopup()
        contour = QPainterPath()
        contour.addRoundedRect(QRectF(popup.rect()), 8, 8)
        popup.setMask(QRegion(contour.toFillPolygon().toPolygon()))


class ChoixLangue(ListeDeroulante):
    def wheelEvent(self, evenement):
        # Le choix s'applique aussitôt : la molette ne doit pas le modifier au passage.
        evenement.ignore()


def liste_deroulante(classe=ListeDeroulante):
    liste = classe()
    vue = QListView(liste)
    vue.setItemDelegate(SelectionListe(vue))
    vue.setSpacing(2)
    liste.setView(vue)
    return liste


class CheminAbrege(QLabel):
    """Chemin sur une ligne, abrégé au milieu selon sa largeur réelle."""
    def __init__(self, chemin, parent=None):
        super().__init__(parent)
        self.complet = str(chemin)
        self.setObjectName('stockage')
        self.setWordWrap(False)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setToolTip(self.complet)
        self.setAccessibleName(t('Chemin de stockage de vos paramètres : {chemin}', chemin=self.complet))
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self.actualiser()

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())

    def actualiser(self):
        largeur = max(0, self.contentsRect().width())
        mesure = self.fontMetrics().horizontalAdvance
        if mesure(self.complet) <= largeur:
            self.setText(self.complet)
            return
        # Conserver autant de caractères que possible avec trois points littéraux.
        bas, haut = 0, len(self.complet)
        resultat = '...' if mesure('...') <= largeur else ''
        while bas <= haut:
            nombre = (bas + haut) // 2
            gauche = nombre // 2
            droite = nombre - gauche
            candidat = self.complet[:gauche] + '...' + (self.complet[-droite:] if droite else '')
            if mesure(candidat) <= largeur:
                resultat, bas = candidat, nombre + 1
            else:
                haut = nombre - 1
        self.setText(resultat)

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        self.actualiser()

    def showEvent(self, evenement):
        super().showEvent(evenement)
        self.actualiser()
