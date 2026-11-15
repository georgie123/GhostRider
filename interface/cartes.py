"""Carte de sélection accessible à la souris et au clavier."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel


class CarteSelection(QFrame):
    activee = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName('carte')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def preparer(self, titre):
        self.setAccessibleName(titre)
        for label in self.findChildren(QLabel):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def mouseReleaseEvent(self, evenement):
        if self.isEnabled() and evenement.button() == Qt.MouseButton.LeftButton and self.rect().contains(evenement.position().toPoint()):
            self.activee.emit()
        super().mouseReleaseEvent(evenement)

    def keyPressEvent(self, evenement):
        if self.isEnabled() and evenement.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activee.emit()
            evenement.accept()
        else:
            super().keyPressEvent(evenement)
