"""Tableaux de consultation : tri global et pagination de 10 à 100 lignes."""
from html import escape
import re

from PySide6.QtCore import QAbstractTableModel, QItemSelectionModel, QModelIndex, Qt, Signal, QRectF
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, Qt as TexteQt
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableView,
    QAbstractItemView, QHeaderView, QSizePolicy, QStyledItemDelegate, QStyle,
    QComboBox, QBoxLayout, QWidget,
)
from interface.composants import liste_deroulante
from interface.langues import t

class Cellule(str):
    """Texte trié d'après sa valeur, affiché à droite par défaut ; une valeur absente reste en premier."""
    def __new__(cls, texte, valeur, infobulle=None, a_droite=True):
        cellule = super().__new__(cls, texte)
        cellule.valeur = (valeur is not None, valeur or 0)
        cellule.infobulle, cellule.a_droite = infobulle, a_droite
        return cellule


def cle_tri(cellule):
    return cellule.valeur if isinstance(cellule, Cellule) else cellule.casefold()


LIGNES_PAR_PAGE = 10
TAILLES_PAGE = (10, 25, 50, 100)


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

    def __init__(self, colonnes, parent=None, cochable=False, case='Blanchir', longueur_cle=None):
        super().__init__(parent)
        self.cochable = cochable
        self.colonnes = (case,) + tuple(colonnes) if cochable else colonnes
        # Nombre de premières colonnes identifiant une ligne ; toutes par défaut.
        self.longueur_cle = longueur_cle
        self.coches = set()
        self.originales = []
        self.lignes = []
        self.page = 0
        self.taille_page = LIGNES_PAR_PAGE
        self.colonne_tri = -1
        self.ordre_tri = Qt.SortOrder.AscendingOrder

    def cle(self, ligne):
        return tuple(ligne[:self.longueur_cle])

    def _ordonner(self):
        self.lignes = list(self.originales)
        if self.colonne_tri >= 0:
            self.lignes.sort(key=lambda ligne: (self.cle(ligne) in self.coches) if self.cochable and self.colonne_tri == 0
                             else cle_tri(ligne[self.colonne_tri - int(self.cochable)]),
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
        return (len(self.lignes) + self.taille_page - 1) // self.taille_page

    def changer_taille_page(self, taille):
        if taille not in TAILLES_PAGE or taille == self.taille_page:
            return
        self.beginResetModel()
        debut = self.page * self.taille_page
        self.taille_page = taille
        self.page = min(debut // taille, max(0, self.nombre_pages - 1))
        self.endResetModel()
        self.change.emit()

    def aller(self, page):
        page = max(0, min(page, max(0, self.nombre_pages - 1)))
        self.beginResetModel()
        self.page = page
        self.endResetModel()
        self.change.emit()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else min(self.taille_page, max(0, len(self.lignes) - self.page * self.taille_page))

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.colonnes)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return
        ligne = self.lignes[self.page * self.taille_page + index.row()]
        if self.cochable and index.column() == 0:
            if role == Qt.ItemDataRole.CheckStateRole:
                return Qt.CheckState.Checked if self.cle(ligne) in self.coches else Qt.CheckState.Unchecked
            return
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            cellule = ligne[index.column() - int(self.cochable)]
            if role == Qt.ItemDataRole.DisplayRole:
                return cellule
            bulle = getattr(cellule, 'infobulle', None) or cellule
            # Qt interprète comme du HTML une infobulle qui en contient : l'afficher telle quelle.
            return '<p>' + escape(bulle) + '</p>' if TexteQt.mightBeRichText(bulle) else bulle
        if role == Qt.ItemDataRole.TextAlignmentRole and getattr(ligne[index.column() - int(self.cochable)], 'a_droite', False):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

    def flags(self, index):
        resultat = super().flags(index)
        if index.isValid() and self.cochable and index.column() == 0:
            resultat |= Qt.ItemFlag.ItemIsUserCheckable
        return resultat

    def setData(self, index, valeur, role=Qt.ItemDataRole.EditRole):
        if not (index.isValid() and self.cochable and index.column() == 0
                and role == Qt.ItemDataRole.CheckStateRole):
            return False
        cle = self.cle(self.lignes[self.page * self.taille_page + index.row()])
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
        return list(dict.fromkeys(self.cle(ligne) for ligne in self.originales if self.cle(ligne) in self.coches))

    def cocher_page_visible(self):
        self._modifier_page_visible(decocher=False)

    def _cles_page_visible(self):
        debut = self.page * self.taille_page
        return {self.cle(ligne) for ligne in self.lignes[debut:debut + self.rowCount()]}

    def page_visible_cochee(self):
        return bool(self.rowCount()) and self._cles_page_visible() <= self.coches

    def basculer_page_visible(self):
        self._modifier_page_visible(decocher=self.page_visible_cochee())

    def _modifier_page_visible(self, decocher):
        if not self.cochable or not self.rowCount():
            return
        # Le tri sur les cases peut déplacer ces lignes après la modification.
        visibles = self._cles_page_visible()
        self.beginResetModel()
        if decocher:
            self.coches.difference_update(visibles)
        else:
            self.coches.update(visibles)
        if self.colonne_tri == 0:
            self._ordonner()
        self.endResetModel()
        self.change.emit()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            # Les colonnes gardent leur nom français : il identifie celles des classeurs.
            return t(self.colonnes[section])


class TexteSurPlusieursLignes(QStyledItemDelegate):
    """Texte qui peut passer à la ligne même dans une longue suite sans espace, comme une adresse."""
    def displayText(self, valeur, langue):
        return re.sub(r'(\S{12})(?=\S)', '\\1\u200b', super().displayText(valeur, langue))


class VueLarge(QTableView):
    """Vue de nombreuses colonnes : le nom de la ligne reste lisible et le reste défile horizontalement."""
    LARGEUR_LISIBLE, LARGEUR_CASE = 320, 85

    def __init__(self, texte_long=False):
        super().__init__()
        # Colonne dont le texte passe à la ligne et occupe la largeur restante, à la place du nom.
        self.texte_long = texte_long
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def ajuster(self):
        entete, colonnes = self.horizontalHeader(), self.model().columnCount()
        entete.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        # Mesurer chaque colonne sur une seule ligne.
        self.setWordWrap(False)
        police = QFont(self.font())
        police.setPixelSize(12)
        police.setWeight(QFont.Weight.DemiBold)
        mesure = QFontMetrics(police)
        # Garder autour du titre la place de la flèche de tri.
        largeurs = [max(mesure.horizontalAdvance(self.model().headerData(colonne, Qt.Orientation.Horizontal)) + 36,
                        self.sizeHintForColumn(colonne) + 4) for colonne in range(colonnes)]
        nom = int(self.model().cochable)
        if nom:
            largeurs[0] = self.LARGEUR_CASE
        for colonne in range(colonnes):
            self.setColumnWidth(colonne, largeurs[colonne])
        self.setWordWrap(self.texte_long)
        extensible = colonnes - 1 if self.texte_long else nom
        contenu = min(largeurs[extensible], self.LARGEUR_LISIBLE)
        if self.texte_long:
            largeurs[nom] = min(largeurs[nom], self.LARGEUR_LISIBLE)
            self.setColumnWidth(nom, largeurs[nom])
        autres = sum(largeurs) - largeurs[extensible]
        self.setColumnWidth(extensible, max(contenu, self.viewport().width() - autres))
        self.defile = contenu + autres > self.viewport().width()

    def hauteur_defilement(self):
        self.ajuster()
        return self.horizontalScrollBar().sizeHint().height() if self.defile else 0


class TableauPagine(QFrame):
    def __init__(self, titre, colonnes, parent=None, cochable=False, large=False, case='Blanchir', longueur_cle=None, usage=None,
                 texte_long=False):
        super().__init__(parent)
        self.setObjectName('carte')
        self.phrase_selection = t('{total} ligne(s) - {selection} sélectionnée(s) pour blanchiment.')
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(20, 18, 20, 20)
        disposition.setSpacing(12)
        label = QLabel(titre); label.setObjectName('section')
        disposition.addWidget(label)
        self.etat = QLabel(t('Choisissez un site pour consulter son diagnostic.'))
        self.etat.setObjectName('aide')
        self.etat.setWordWrap(True)
        self.etat.setTextFormat(Qt.TextFormat.PlainText)
        self.etat.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        disposition.addWidget(self.etat)
        self.modele = ModelePagine(colonnes, self, cochable, case, longueur_cle)
        if cochable:
            selection = QHBoxLayout()
            self.titre_selection = titre
            self.tout_cocher = QPushButton()
            self.tout_cocher.clicked.connect(self.modele.basculer_page_visible)
            selection.addWidget(self.tout_cocher)
            selection.addStretch()
            disposition.addLayout(selection)
        self.vue = VueLarge(texte_long) if large else QTableView()
        self.vue.setAccessibleName((usage or t('{titre} — sélection pour blanchiment') if cochable
                                    else t('{titre} — lecture seule')).format(titre=titre))
        self.vue.setModel(self.modele)
        self.vue.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.vue.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.vue.setAlternatingRowColors(True)
        self.vue.setShowGrid(False)
        self.vue.setWordWrap(False)
        self.vue.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.vue.verticalHeader().hide()
        # Trois lignes de texte au plus pour la colonne qui passe à la ligne.
        self.hauteur_ligne = 80 if texte_long else 40
        self.vue.verticalHeader().setDefaultSectionSize(self.hauteur_ligne)
        if texte_long:
            self.vue.setItemDelegateForColumn(len(colonnes) - 1, TexteSurPlusieursLignes(self.vue))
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
        self.pied = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.actions_widget = QWidget()
        self.actions = QHBoxLayout(self.actions_widget)
        self.actions.setContentsMargins(0, 0, 0, 0)
        self.pied.addWidget(self.actions_widget, 1)
        self.controles_widget = QWidget()
        controles = QHBoxLayout(self.controles_widget)
        controles.setContentsMargins(0, 0, 0, 0)
        controles.setSpacing(6)
        controles.addStretch()
        self.taille_page = liste_deroulante()
        self.taille_page.setAccessibleName(t('{titre} — lignes par page', titre=titre))
        self.taille_page.setToolTip(t('Nombre de lignes par page'))
        self.taille_page.setStyleSheet('QComboBox { font-size: 12px; padding: 6px; padding-right: 24px; }')
        for taille in TAILLES_PAGE:
            self.taille_page.addItem(str(taille), taille)
        controles.addWidget(QLabel(t('Lignes :')))
        controles.addWidget(self.taille_page)
        self.precedent = QPushButton(t('Précédent'))
        self.precedent.setStyleSheet('font-size: 12px; padding: 8px;')
        self.precedent.setAccessibleName(t('{titre} — page précédente', titre=titre))
        self.suivant = QPushButton(t('Suivant'))
        self.suivant.setStyleSheet('font-size: 12px; padding: 8px;')
        self.suivant.setAccessibleName(t('{titre} — page suivante', titre=titre))
        self.pagination = QLabel()
        self.pagination.setObjectName('aide')
        self.pagination.setStyleSheet('font-size: 12px;')
        self.pagination.setWordWrap(False)
        self.pagination.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pagination.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        controles.addWidget(self.precedent)
        controles.addWidget(self.pagination)
        controles.addWidget(self.suivant)
        self.pied.addWidget(self.controles_widget)
        disposition.addLayout(self.pied)
        self.precedent.clicked.connect(lambda: self.modele.aller(self.modele.page - 1))
        self.suivant.clicked.connect(lambda: self.modele.aller(self.modele.page + 1))
        self.modele.change.connect(self.actualiser)
        self.taille_page.currentIndexChanged.connect(
            lambda: self.modele.changer_taille_page(self.taille_page.currentData()))
        self.actualiser()

    def resizeEvent(self, evenement):
        self.pied.setDirection(QBoxLayout.Direction.TopToBottom if self.width() < 850
                               else QBoxLayout.Direction.LeftToRight)
        super().resizeEvent(evenement)
        self.ajuster_hauteur()

    def afficher(self, resultat, reinitialiser_tri=False):
        if reinitialiser_tri:
            self.vue.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.modele.remplacer(resultat['lignes'])
        self.etat.setText(resultat['message'])
        self.etat.setObjectName('erreur' if resultat['erreur'] else 'aide')
        self.etat.style().unpolish(self.etat)
        self.etat.style().polish(self.etat)
        self.actualiser()

    def relever(self):
        """Tri, page, cases et lignes surlignées, à rétablir dans un tableau identique."""
        modele = self.modele
        debut = modele.page * modele.taille_page
        surlignees = {modele.cle(modele.lignes[debut + index.row()]) for index in self.vue.selectionModel().selectedRows()}
        return dict(taille=modele.taille_page, tri=(modele.colonne_tri, modele.ordre_tri), page=modele.page,
                    coches=set(modele.coches), surlignees=surlignees)

    def retablir(self, releve):
        modele = self.modele
        self.taille_page.setCurrentIndex(self.taille_page.findData(releve['taille']))
        # Les cases d'abord : le tri peut porter sur elles.
        modele.coches = releve['coches'] & {modele.cle(ligne) for ligne in modele.originales}
        self.vue.horizontalHeader().setSortIndicator(*releve['tri'])
        modele.sort(*releve['tri'])
        modele.aller(releve['page'])
        debut = modele.page * modele.taille_page
        for rang in range(modele.rowCount()):
            if modele.cle(modele.lignes[debut + rang]) in releve['surlignees']:
                self.vue.selectionModel().select(modele.index(rang, 0), QItemSelectionModel.SelectionFlag.Select
                                                 | QItemSelectionModel.SelectionFlag.Rows)

    def actualiser(self):
        modele = self.modele
        if modele.cochable:
            if modele.page_visible_cochee():
                libelle = t('Décocher toutes les cases visibles')
                bulle = t('Décocher uniquement les lignes de la page affichée de ce tableau.')
                nom = t('{titre} — décocher la page affichée')
            else:
                libelle = t('Cocher toutes les cases visibles')
                bulle = t('Cocher uniquement les lignes de la page affichée de ce tableau.')
                nom = t('{titre} — cocher la page affichée')
            self.tout_cocher.setText(libelle)
            self.tout_cocher.setToolTip(bulle)
            self.tout_cocher.setAccessibleName(nom.format(titre=self.titre_selection))
            self.tout_cocher.setEnabled(bool(modele.rowCount()))
            if modele.lignes and self.etat.objectName() != 'erreur':
                self.etat.setText(self.phrase_selection.format(total=len(modele.lignes),
                                                               selection=len(modele.selection())))
        self.precedent.setEnabled(modele.page > 0)
        self.suivant.setEnabled(modele.page + 1 < modele.nombre_pages)
        self.pagination.setText(t('Page {page} / {pages} · {total} lignes',
            page=modele.page + 1 if modele.nombre_pages else 0, pages=modele.nombre_pages, total=len(modele.lignes)))
        self.vue.setVisible(bool(modele.lignes))
        self.ajuster_hauteur()

    def ajuster_hauteur(self):
        defilement = self.vue.hauteur_defilement() if isinstance(self.vue, VueLarge) else 0
        self.vue.setFixedHeight(self.vue.horizontalHeader().sizeHint().height() + max(1, self.modele.rowCount()) * self.hauteur_ligne + 4 + defilement)
