"""Tableaux de consultation : tri global et dix lignes maximum par page."""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal, QRectF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableView,
    QAbstractItemView, QHeaderView, QSizePolicy, QStyledItemDelegate, QStyle,
)

LIGNES_PAR_PAGE = 10


class CaseSelection(QStyledItemDelegate):
    """Contour contrasté et focus de cellule sans rectangle de texte vide."""
    def paint(self, peintre, option, index):
        peintre.save()
        selection = bool(option.state & QStyle.StateFlag.State_Selected)
        fond = '#E3EEF9' if selection else ('#F5F8FC' if index.row() % 2 else '#FFFFFF')
        peintre.fillRect(option.rect, QColor(fond))
        peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
        taille = 16
        cadre = QRectF(option.rect.center().x() - taille / 2, option.rect.center().y() - taille / 2, taille, taille)
        coche = index.data(Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
        peintre.setPen(QPen(QColor('#4E6478'), 1.5))
        peintre.setBrush(QColor('#0F6CBD' if coche else '#FFFFFF'))
        peintre.drawRoundedRect(cadre, 2, 2)
        if coche:
            peintre.setPen(QPen(QColor('#FFFFFF'), 2))
            from PySide6.QtCore import QPointF
            peintre.drawLine(QPointF(cadre.left()+3, cadre.top()+8), QPointF(cadre.left()+7, cadre.top()+12))
            peintre.drawLine(QPointF(cadre.left()+7, cadre.top()+12), QPointF(cadre.left()+13, cadre.top()+4))
        if option.state & QStyle.StateFlag.State_HasFocus:
            peintre.setBrush(Qt.BrushStyle.NoBrush)
            peintre.setPen(QPen(QColor('#0F6CBD'), 1, Qt.PenStyle.DotLine))
            peintre.drawRoundedRect(cadre.adjusted(-3, -3, 3, 3), 3, 3)
        peintre.restore()

    def editorEvent(self, evenement, modele, option, index):
        from PySide6.QtCore import QEvent
        if not option.state & QStyle.StateFlag.State_Enabled:
            return False
        souris = evenement.type() == QEvent.Type.MouseButtonRelease and evenement.button() == Qt.MouseButton.LeftButton
        clavier = evenement.type() == QEvent.Type.KeyPress and evenement.key() in (Qt.Key.Key_Space, Qt.Key.Key_Select)
        if souris or clavier:
            etat = index.data(Qt.ItemDataRole.CheckStateRole)
            return modele.setData(index, Qt.CheckState.Unchecked if etat == Qt.CheckState.Checked else Qt.CheckState.Checked,
                                  Qt.ItemDataRole.CheckStateRole)
        return False


class ModelePagine(QAbstractTableModel):
    change = Signal()

    def __init__(self, colonnes, parent=None, cochable=False):
        super().__init__(parent)
        self.cochable = cochable
        self.colonnes = ('Blanchir',) + tuple(colonnes) if cochable else colonnes
        self.coches = set()
        self.originales = []
        self.lignes = []
        self.page = 0
        self.colonne_tri = -1
        self.ordre_tri = Qt.SortOrder.AscendingOrder

    def _ordonner(self):
        self.lignes = list(self.originales)
        if self.colonne_tri >= 0:
            self.lignes.sort(key=lambda ligne: (tuple(ligne) in self.coches) if self.cochable and self.colonne_tri == 0
                             else ligne[self.colonne_tri - int(self.cochable)].casefold(),
                             reverse=self.ordre_tri == Qt.SortOrder.DescendingOrder)

    def remplacer(self, lignes):
        self.beginResetModel()
        self.originales = list(lignes)
        self.coches.clear()
        self._ordonner()
        self.page = 0
        self.endResetModel()
        self.change.emit()

    def sort(self, colonne, ordre=Qt.SortOrder.AscendingOrder):
        if not -1 <= colonne < len(self.colonnes):
            return
        self.beginResetModel()
        self.colonne_tri, self.ordre_tri, self.page = colonne, ordre, 0
        self._ordonner()
        self.endResetModel()
        self.change.emit()

    @property
    def nombre_pages(self):
        return (len(self.lignes) + LIGNES_PAR_PAGE - 1) // LIGNES_PAR_PAGE

    def aller(self, page):
        page = max(0, min(page, max(0, self.nombre_pages - 1)))
        self.beginResetModel()
        self.page = page
        self.endResetModel()
        self.change.emit()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else min(LIGNES_PAR_PAGE, max(0, len(self.lignes) - self.page * LIGNES_PAR_PAGE))

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.colonnes)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return
        ligne = self.lignes[self.page * LIGNES_PAR_PAGE + index.row()]
        if self.cochable and index.column() == 0:
            if role == Qt.ItemDataRole.CheckStateRole:
                return Qt.CheckState.Checked if tuple(ligne) in self.coches else Qt.CheckState.Unchecked
            return
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return ligne[index.column() - int(self.cochable)]

    def flags(self, index):
        resultat = super().flags(index)
        if index.isValid() and self.cochable and index.column() == 0:
            resultat |= Qt.ItemFlag.ItemIsUserCheckable
        return resultat

    def setData(self, index, valeur, role=Qt.ItemDataRole.EditRole):
        if not (index.isValid() and self.cochable and index.column() == 0
                and role == Qt.ItemDataRole.CheckStateRole):
            return False
        cle = tuple(self.lignes[self.page * LIGNES_PAR_PAGE + index.row()])
        retrier = self.colonne_tri == 0
        if retrier:
            self.beginResetModel()
        if valeur in (Qt.CheckState.Checked, Qt.CheckState.Checked.value):
            self.coches.add(cle)
        else:
            self.coches.discard(cle)
        if retrier:
            self._ordonner()
            self.endResetModel()
        else:
            self.dataChanged.emit(index, index, [role])
        self.change.emit()
        return True

    def selection(self):
        return list(dict.fromkeys(tuple(ligne) for ligne in self.originales if tuple(ligne) in self.coches))

    def cocher_page_visible(self):
        if not self.cochable or not self.rowCount():
            return
        # Figer la page avant de retrier : le tri sur les cases peut déplacer les lignes.
        debut = self.page * LIGNES_PAR_PAGE
        visibles = self.lignes[debut:debut + self.rowCount()]
        self.beginResetModel()
        self.coches.update(tuple(ligne) for ligne in visibles)
        if self.colonne_tri == 0:
            self._ordonner()
        self.endResetModel()
        self.change.emit()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.colonnes[section]


class TableauPagine(QFrame):
    def __init__(self, titre, colonnes, parent=None, cochable=False):
        super().__init__(parent)
        self.setObjectName('carte')
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(20, 18, 20, 20)
        disposition.setSpacing(12)
        label = QLabel(titre); label.setObjectName('section')
        disposition.addWidget(label)
        self.etat = QLabel('Choisissez un site pour consulter ses résultats.')
        self.etat.setObjectName('aide')
        self.etat.setWordWrap(True)
        self.etat.setTextFormat(Qt.TextFormat.PlainText)
        self.etat.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        disposition.addWidget(self.etat)
        self.modele = ModelePagine(colonnes, self, cochable)
        if cochable:
            selection = QHBoxLayout()
            self.tout_cocher = QPushButton('Tout cocher')
            self.tout_cocher.setToolTip('Cocher uniquement les lignes de la page affichée de ce tableau.')
            self.tout_cocher.setAccessibleName(titre + ' — cocher la page affichée')
            self.tout_cocher.clicked.connect(self.modele.cocher_page_visible)
            selection.addWidget(self.tout_cocher)
            selection.addStretch()
            disposition.addLayout(selection)
        self.vue = QTableView()
        self.vue.setAccessibleName(titre + (' — sélection pour blanchiment' if cochable else ' — lecture seule'))
        self.vue.setModel(self.modele)
        self.vue.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.vue.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vue.setAlternatingRowColors(True)
        self.vue.setShowGrid(False)
        self.vue.setWordWrap(False)
        self.vue.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.vue.verticalHeader().hide()
        self.vue.verticalHeader().setDefaultSectionSize(40)
        self.vue.horizontalHeader().setMinimumSectionSize(40)
        self.vue.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.vue.horizontalHeader().setStyleSheet('QHeaderView::section { font-size: 12px; padding: 10px 6px; }')
        if cochable:
            self.vue.setItemDelegateForColumn(0, CaseSelection(self.vue))
            self.vue.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            self.vue.setColumnWidth(0, 85)
        self.vue.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.vue.setSortingEnabled(True)
        disposition.addWidget(self.vue)
        controles = QHBoxLayout()
        controles.setSpacing(6)
        self.actions = QHBoxLayout()
        controles.addLayout(self.actions)
        controles.addStretch()
        self.precedent = QPushButton('Précédent')
        self.precedent.setStyleSheet('font-size: 12px; padding: 8px;')
        self.precedent.setAccessibleName(titre + ' — page précédente')
        self.suivant = QPushButton('Suivant')
        self.suivant.setStyleSheet('font-size: 12px; padding: 8px;')
        self.suivant.setAccessibleName(titre + ' — page suivante')
        self.pagination = QLabel()
        self.pagination.setObjectName('aide')
        self.pagination.setStyleSheet('font-size: 12px;')
        self.pagination.setWordWrap(False)
        self.pagination.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pagination.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        controles.addWidget(self.precedent)
        controles.addWidget(self.pagination)
        controles.addWidget(self.suivant)
        disposition.addLayout(controles)
        self.precedent.clicked.connect(lambda: self.modele.aller(self.modele.page - 1))
        self.suivant.clicked.connect(lambda: self.modele.aller(self.modele.page + 1))
        self.modele.change.connect(self.actualiser)
        self.actualiser()

    def afficher(self, resultat, reinitialiser_tri=False):
        if reinitialiser_tri:
            self.vue.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.modele.remplacer(resultat['lignes'])
        self.etat.setText(resultat['message'])
        self.etat.setObjectName('erreur' if resultat['erreur'] else 'aide')
        self.etat.style().unpolish(self.etat)
        self.etat.style().polish(self.etat)

    def actualiser(self):
        modele = self.modele
        if modele.cochable:
            self.tout_cocher.setEnabled(bool(modele.rowCount()))
        self.precedent.setEnabled(modele.page > 0)
        self.suivant.setEnabled(modele.page + 1 < modele.nombre_pages)
        self.pagination.setText('Page ' + str(modele.page + 1 if modele.nombre_pages else 0)
                                + ' / ' + str(modele.nombre_pages) + ' · ' + str(len(modele.lignes)) + ' lignes')
        self.vue.setVisible(bool(modele.lignes))
        self.vue.setFixedHeight(self.vue.horizontalHeader().sizeHint().height() + max(1, modele.rowCount()) * 40 + 4)
