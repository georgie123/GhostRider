"""Listes à recherche par saisie, limitées aux propositions existantes."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QCompleter, QListView
from interface.composants import ListeDeroulante, SelectionListe


class ListeRecherche(ListeDeroulante):
    def __init__(self, nom, defaut, valeur_defaut=None):
        super().__init__()
        self.setAccessibleName(nom)
        self.defaut, self.valeur_defaut = defaut, valeur_defaut
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        vue = QListView(self)
        vue.setItemDelegate(SelectionListe(vue))
        vue.setSpacing(2)
        self.setView(vue)
        self.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer().setMaxVisibleItems(12)
        self.completer().popup().setStyleSheet(
            'QListView { background: white; color: #1B1B1B; border: 1px solid #C8C8C8; }'
            'QListView::item { padding: 6px; }'
            'QListView::item:selected { background: #E3EEF9; color: #174A78; }')
        self.lineEdit().setPlaceholderText('Saisir pour rechercher')
        self.remplacer(())

    def remplacer(self, valeurs, selection=None):
        bloque = self.blockSignals(True)
        try:
            self.clear()
            self.addItem(self.defaut, self.valeur_defaut)
            for valeur in valeurs:
                self.addItem(valeur, valeur)
            if selection is not None and selection != self.valeur_defaut:
                index = self.findData(selection, flags=Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchCaseSensitive)
                if index < 0:
                    self.addItem(selection, selection)
                    self.setItemData(self.count() - 1, 'Valeur historique enregistrée', Qt.ItemDataRole.ToolTipRole)
                    index = self.count() - 1
                self.setCurrentIndex(index)
            else:
                self.setCurrentIndex(0)
        finally:
            self.blockSignals(bloque)

    def valeur(self):
        # QComboBox.currentData() peut encore désigner l'ancien index pendant la saisie.
        index = self._index_texte()
        if index < 0:
            raise ValueError('Sélectionnez une valeur proposée pour « ' + self.accessibleName() + ' ».')
        return self.itemData(index)

    def currentData(self, role=Qt.ItemDataRole.UserRole):
        index = self._index_texte()
        return self.itemData(index, role) if index >= 0 else None

    def _index_texte(self):
        index = self.findText(self.currentText(), Qt.MatchFlag.MatchFixedString | Qt.MatchFlag.MatchCaseSensitive)
        return index if index >= 0 else self.findText(self.currentText(), Qt.MatchFlag.MatchFixedString)
