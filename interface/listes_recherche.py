"""Choix fermés : le texte saisi filtre, seul un choix valide est enregistré."""
from PySide6.QtCore import Qt, QEvent, QTimer, QCoreApplication
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QComboBox, QCompleter, QToolTip
from interface.composants import ListeDeroulante
from interface.langues import t


class ListeRecherche(ListeDeroulante):
    def __init__(self, nom, defaut, valeur_defaut=None):
        super().__init__()
        self.setAccessibleName(nom)
        self.defaut, self.valeur_defaut = defaut, valeur_defaut
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        # Le compléteur du champ ne modifie pas l'index validé du combo.
        self.setCompleter(None)
        completion = QCompleter(self.model(), self)
        completion.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completion.setFilterMode(Qt.MatchFlag.MatchContains)
        completion.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completion.setMaxVisibleItems(12)
        self.lineEdit().setCompleter(completion)
        self._completion = completion
        completion.popup().setFont(self.font())
        self._restauration = QTimer(self)
        self._restauration.setSingleShot(True)
        self._restauration.timeout.connect(self._restaurer_si_ferme)
        self._navigation = QTimer(self)
        self._navigation.setSingleShot(True)
        self._navigation.timeout.connect(self._deplacer_focus)
        self._avancer = True
        completion.popup().setStyleSheet(
            'QListView { background: white; color: #1B1B1B; border: 1px solid #C8C8C8; }'
            'QListView::item { padding: 6px 12px; }'
            'QListView::item:selected { background: #E3EEF9; color: #174A78; }')
        self.lineEdit().setPlaceholderText(defaut)
        self.lineEdit().setAccessibleName(nom)
        completion.activated[str].connect(self._choisir)
        self.currentIndexChanged.connect(self._afficher_selection)
        self.lineEdit().textEdited.connect(self._rechercher)
        self.lineEdit().editingFinished.connect(self._fin_edition)
        self.lineEdit().installEventFilter(self)
        completion.popup().installEventFilter(self)
        self.remplacer(())

    def completer(self):
        return self._completion

    def remplacer(self, valeurs, selection=None):
        bloque = self.blockSignals(True)
        try:
            self._completion.popup().hide()
            self.clear()
            choix = valeurs.items() if isinstance(valeurs, dict) else ((str(v), v) for v in valeurs)
            for libelle, valeur in choix:
                self.addItem(libelle, valeur)
            index = -1
            if selection is not None and selection != self.valeur_defaut:
                index = self.findData(selection)
                if index < 0:
                    self.addItem(str(selection), selection)
                    index = self.count() - 1
                    self.setItemData(index, t('Valeur historique enregistrée'), Qt.ItemDataRole.ToolTipRole)
            self.setCurrentIndex(index)
            self._afficher_selection()
        finally:
            self.blockSignals(bloque)

    def valeur(self):
        return self.currentData()

    def currentData(self, role=Qt.ItemDataRole.UserRole):
        if self.currentIndex() < 0 and role == Qt.ItemDataRole.UserRole:
            return self.valeur_defaut
        return super().currentData(role)

    def _afficher_selection(self, *_):
        self.lineEdit().setText(self.itemText(self.currentIndex()) if self.currentIndex() >= 0 else '')
        self.lineEdit().setCursorPosition(0)
        QToolTip.hideText()

    def _choisir(self, texte):
        index = self.findText(texte, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchCaseSensitive)
        if index >= 0:
            self.setCurrentIndex(index)
        self._afficher_selection()

    def _rechercher(self, texte):
        QToolTip.hideText()
        self._completion.setCompletionPrefix(texte)
        if self._completion.completionCount():
            # Qt ouvre sinon la liste au-dessus quand sa hauteur dépasse
            # l'espace sous le champ. Garder une liste courte avec défilement.
            popup = self._completion.popup()
            dessous = self.lineEdit().mapToGlobal(self.lineEdit().rect().bottomLeft())
            disponible = self.screen().availableGeometry().bottom() - dessous.y() - 8
            ligne = max(1, popup.sizeHintForRow(0))
            self._completion.setMaxVisibleItems(min(12, max(1, disponible // ligne)))
            self._completion.complete(self.rect())
        else:
            self._completion.popup().hide()
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), t('Aucun résultat'), self)

    def showPopup(self):
        self.lineEdit().setFocus()
        self.lineEdit().selectAll()
        self._rechercher('')

    def hidePopup(self):
        if hasattr(self, '_completion'):
            self._completion.popup().hide()
            self._afficher_selection()
        super().hidePopup()

    def _fin_edition(self):
        # L'activation d'une proposition est émise après editingFinished.
        self._restauration.start(0)

    def _restaurer_si_ferme(self):
        if not self._completion.popup().isVisible() and (
                not self.lineEdit().hasFocus() or self._completion.completionCount()):
            self._afficher_selection()

    def _deplacer_focus(self):
        self.setFocus()
        self.focusNextPrevChild(self._avancer)

    def eventFilter(self, objet, evenement):
        if evenement.type() == QEvent.Type.MouseButtonRelease and objet is self.lineEdit():
            if evenement.button() == Qt.MouseButton.LeftButton:
                self.showPopup()
                return True
        if evenement.type() == QEvent.Type.KeyPress:
            touche = evenement.key()
            if touche in (Qt.Key.Key_Escape, Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                popup = self._completion.popup()
                avancer = touche == Qt.Key.Key_Tab and not evenement.modifiers() & Qt.KeyboardModifier.ShiftModifier
                index = popup.currentIndex()
                proposition = index.data() if avancer and popup.isVisible() and index.isValid() else None
                if proposition is not None:
                    # Réutiliser la validation d'Entrée de QCompleter, y compris
                    # sa fermeture et sa restitution interne du focus.
                    QCoreApplication.sendEvent(popup, QKeyEvent(
                        QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
                popup.hide()
                self._afficher_selection()
                if touche != Qt.Key.Key_Escape:
                    # Laisser Qt terminer la fermeture et restaurer sa fenêtre
                    # active avant de déplacer le focus hors du champ.
                    self._avancer = avancer
                    self._navigation.start(0)
                return True
            if objet is self.lineEdit() and touche in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not self._completion.popup().isVisible():
                self._afficher_selection()
                return True
            if objet is self.lineEdit() and touche == Qt.Key.Key_Down and not self._completion.popup().isVisible():
                self.showPopup()
                return True
        if objet is self._completion.popup() and evenement.type() == QEvent.Type.Hide:
            self._fin_edition()
        return super().eventFilter(objet, evenement)
