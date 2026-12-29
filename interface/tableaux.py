"""Tableaux de consultation : tri global et pagination de 10 à 100 lignes."""
from html import escape
import re

from PySide6.QtCore import QAbstractTableModel, QEvent, QItemSelectionModel, QModelIndex, Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, Qt as TexteQt
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableView,
    QAbstractItemView, QHeaderView, QSizePolicy, QStyledItemDelegate, QStyle,
    QCheckBox, QComboBox, QBoxLayout, QWidget,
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
# Nombre de fichiers semblables d'un même dossier à partir duquel ils sont réunis sur une ligne.
TAILLE_GROUPE = 10


class Groupe:
    """Fichiers d'un même dossier qui portent exactement les mêmes signes suspects."""
    def __init__(self, dossier, membres):
        self.dossier, self.membres = dossier, membres

    def libelle(self, deplie):
        return ('▾ ' if deplie else '▸ ') + t('{dossier}\u00a0: {nombre} fichiers du même type',
                                              dossier=self.dossier or t('Racine du site'), nombre=len(self.membres))


def dossier_de(ligne):
    return str(ligne[0]).replace('\\', '/').rpartition('/')[0]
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
        etat = index.data(Qt.ItemDataRole.CheckStateRole)
        coche, partielle = etat == Qt.CheckState.Checked, etat == Qt.CheckState.PartiallyChecked
        bloquee = index.model().verrouille
        peintre.setPen(QPen(QColor('#B0B8C0' if bloquee else '#4E6478'), 1.5))
        peintre.setBrush(QColor(('#9DB4C8' if bloquee else '#0F6CBD') if coche or partielle else '#F0F0F0' if bloquee else '#FFFFFF'))
        peintre.drawRoundedRect(cadre, 2, 2)
        if partielle:
            peintre.setPen(QPen(QColor('#FFFFFF'), 2))
            peintre.drawLine(cadre.center() - QPointF(4, 0), cadre.center() + QPointF(4, 0))
        if coche:
            peintre.setPen(QPen(QColor('#FFFFFF'), 2))
            peintre.drawLine(QPointF(cadre.left()+3, cadre.top()+8), QPointF(cadre.left()+7, cadre.top()+12))
            peintre.drawLine(QPointF(cadre.left()+7, cadre.top()+12), QPointF(cadre.left()+13, cadre.top()+4))
        if option.state & QStyle.StateFlag.State_HasFocus:
            peintre.setBrush(Qt.BrushStyle.NoBrush)
            peintre.setPen(QPen(QColor('#0F6CBD'), 1, Qt.PenStyle.DotLine))
            peintre.drawRoundedRect(cadre.adjusted(-3, -3, 3, 3), 3, 3)
        peintre.restore()

    def editorEvent(self, evenement, modele, option, index):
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
        # Signes de chaque fichier, groupes dépliés, filtres et cases bloquées pendant un scan.
        self.signes, self.deplies, self.regrouper = {}, set(), True
        self.dossier = self.categorie = None
        self.groupes, self.filtrees, self.verrouille = {}, [], False

    def cle(self, ligne):
        if isinstance(ligne, Groupe):
            return self.identite_groupe(ligne.membres[0])
        return tuple(ligne[:self.longueur_cle])

    def identite_groupe(self, ligne):
        signes = self.signes.get(ligne[0])
        return (dossier_de(ligne), signes[1]) if signes else None

    def cles(self, ligne):
        """Clés des lignes cochées par cette ligne : tous les fichiers d'un groupe."""
        return {self.cle(membre) for membre in ligne.membres} if isinstance(ligne, Groupe) else {self.cle(ligne)}

    def _retenue(self, ligne):
        return ((self.dossier is None or dossier_de(ligne).partition('/')[0] == self.dossier)
                and (self.categorie is None or self.categorie in self.signes.get(ligne[0], ((),))[0]))

    def _reunir(self):
        """Placer chaque groupe au rang de son premier fichier, suivi de ses fichiers s'il est déplié."""
        self.groupes = {}
        if not self.signes:
            return
        for ligne in self.lignes:
            identite = self.identite_groupe(ligne)
            if identite is not None:
                self.groupes.setdefault(identite, []).append(ligne)
        self.groupes = {cle: Groupe(cle[0], membres) for cle, membres in self.groupes.items() if len(membres) >= TAILLE_GROUPE}
        if not self.regrouper or not self.groupes:
            return
        reunies, places = [], set()
        for ligne in self.lignes:
            identite = self.identite_groupe(ligne)
            if identite not in self.groupes:
                reunies.append(ligne)
            elif identite not in places:
                places.add(identite)
                reunies.append(self.groupes[identite])
                if identite in self.deplies:
                    reunies += self.groupes[identite].membres
        self.lignes = reunies

    def basculer_groupe(self, index):
        ligne = self.lignes[self.page * self.taille_page + index.row()] if index.isValid() else None
        if isinstance(ligne, Groupe):
            self.beginResetModel()
            self.deplies ^= {self.cle(ligne)}
            self._ordonner()
            self.endResetModel()
            self.change.emit()

    def filtrer(self, dossier, categorie, regrouper):
        self.beginResetModel()
        self.dossier, self.categorie, self.regrouper, self.page = dossier, categorie, regrouper, 0
        self._ordonner()
        self.endResetModel()
        self.change.emit()

    def masquees(self):
        """Nombre de lignes cochées que le filtre ne montre pas."""
        return len(self.coches - {self.cle(ligne) for ligne in self.filtrees}) if len(self.filtrees) < len(self.originales) else 0

    def _ordonner(self):
        self.filtrees = [ligne for ligne in self.originales if self._retenue(ligne)] if self.signes else self.originales
        self.lignes = list(self.filtrees)
        if self.colonne_tri >= 0:
            self.lignes.sort(key=lambda ligne: (self.cle(ligne) in self.coches) if self.cochable and self.colonne_tri == 0
                             else cle_tri(ligne[self.colonne_tri - int(self.cochable)]),
                             reverse=self.ordre_tri == Qt.SortOrder.DescendingOrder)
        self._reunir()
        self.page = max(0, min(self.page, self.nombre_pages - 1))

    def remplacer(self, lignes, signes=None):
        self.beginResetModel()
        self.originales = list(lignes)
        self.signes = signes or {}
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
                cles = self.cles(ligne)
                return (Qt.CheckState.Checked if cles <= self.coches else
                        Qt.CheckState.Unchecked if cles.isdisjoint(self.coches) else Qt.CheckState.PartiallyChecked)
            return
        if isinstance(ligne, Groupe):
            if role == Qt.ItemDataRole.DisplayRole:
                return ligne.libelle(self.cle(ligne) in self.deplies) if index.column() == int(self.cochable) else ''
            if role == Qt.ItemDataRole.ToolTipRole:
                return t('Cliquez pour afficher ou masquer les fichiers de ce groupe.')
            if role == Qt.ItemDataRole.FontRole:
                police = QFont()
                police.setBold(True)
                return police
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
                and role == Qt.ItemDataRole.CheckStateRole) or self.verrouille:
            return False
        ligne = self.lignes[self.page * self.taille_page + index.row()]
        cles = self.cles(ligne)
        retrier = self.colonne_tri == 0
        if retrier:
            self.beginResetModel()
        if valeur in (Qt.CheckState.Checked, Qt.CheckState.Checked.value):
            self.coches |= cles
        else:
            self.coches -= cles
        if retrier:
            self._ordonner()
            self.endResetModel()
        else:
            # Un groupe et ses fichiers affichés changent ensemble.
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, 0), [role])
        self.change.emit()
        return True

    def selection(self):
        return list(dict.fromkeys(self.cle(ligne) for ligne in self.originales if self.cle(ligne) in self.coches))

    def cocher_page_visible(self):
        self._modifier_page_visible(decocher=False)

    def _cles_page_visible(self):
        debut = self.page * self.taille_page
        return set().union(*(self.cles(ligne) for ligne in self.lignes[debut:debut + self.rowCount()]))

    def page_visible_cochee(self):
        return bool(self.rowCount()) and self._cles_page_visible() <= self.coches

    def basculer_page_visible(self):
        self._modifier_page_visible(decocher=self.page_visible_cochee())

    def _modifier_page_visible(self, decocher):
        if not self.cochable or not self.rowCount() or self.verrouille:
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
        self.filtres = QWidget()
        filtres = QHBoxLayout(self.filtres)
        filtres.setContentsMargins(0, 0, 0, 0)
        filtres.setSpacing(12)
        self.filtre_dossier, self.filtre_categorie = liste_deroulante(), liste_deroulante()
        for liste, nom in ((self.filtre_dossier, t('Dossier')), (self.filtre_categorie, t('Catégorie'))):
            liste.setAccessibleName(t('{titre} — filtre\u00a0: {nom}', titre=titre, nom=nom))
            liste.setStyleSheet('QComboBox { font-size: 12px; padding: 6px; padding-right: 24px; }')
            liste.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            liste.setMaximumWidth(300)
            filtres.addWidget(QLabel(nom))
            filtres.addWidget(liste)
            liste.currentIndexChanged.connect(self.filtrer)
        self.regrouper = QCheckBox(t('Regrouper les fichiers semblables'))
        self.regrouper.setChecked(True)
        self.regrouper.toggled.connect(self.filtrer)
        filtres.addWidget(self.regrouper)
        filtres.addStretch()
        self.filtres.hide()
        disposition.addWidget(self.filtres)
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
        self.vue.clicked.connect(lambda index: self.modele.basculer_groupe(index) if index.column() else None)
        self.vue.installEventFilter(self)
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

    def eventFilter(self, objet, evenement):
        # Entrée déplie ou replie un groupe ; Espace garde son rôle sur la case.
        if objet is self.vue and evenement.type() == QEvent.Type.KeyPress and evenement.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            rang = self.vue.currentIndex().row()
            self.modele.basculer_groupe(self.vue.currentIndex())
            self.vue.setCurrentIndex(self.modele.index(rang, int(self.modele.cochable)))
            return True
        return super().eventFilter(objet, evenement)

    def filtrer(self, *_):
        self.modele.filtrer(self.filtre_dossier.currentData(), self.filtre_categorie.currentData(), self.regrouper.isChecked())

    def _preparer_filtres(self):
        """Proposer les dossiers et catégories présents, en gardant les choix encore valables."""
        modele = self.modele
        dossiers = sorted({dossier_de(ligne).partition('/')[0] for ligne in modele.originales}, key=str.casefold) if modele.signes else []
        categories = sorted({c for ligne in modele.originales for c in modele.signes.get(ligne[0], ((),))[0]}) if modele.signes else []
        for liste, tous, valeurs in ((self.filtre_dossier, t('Tous les dossiers'), dossiers), (self.filtre_categorie, t('Toutes les catégories'), categories)):
            ancien = liste.currentData()
            liste.blockSignals(True)
            liste.clear()
            liste.addItem(tous, None)
            for valeur in valeurs:
                liste.addItem(valeur or t('Racine du site'), valeur)
            liste.setCurrentIndex(max(0, liste.findData(ancien)) if ancien is not None else 0)
            liste.blockSignals(False)
        self.filtrer()
        self.regrouper.setVisible(bool(modele.groupes) or not self.regrouper.isChecked())
        self.filtres.setVisible(len(dossiers) > 1 or len(categories) > 1 or bool(modele.groupes))

    def verrouiller(self, actif):
        """Pendant un scan, le tableau se lit mais ses cases ne changent pas."""
        if self.modele.verrouille != actif:
            self.modele.verrouille = actif
            self.actualiser()
            self.vue.viewport().update()

    def resizeEvent(self, evenement):
        self.pied.setDirection(QBoxLayout.Direction.TopToBottom if self.width() < 850
                               else QBoxLayout.Direction.LeftToRight)
        super().resizeEvent(evenement)
        self.ajuster_hauteur()

    def afficher(self, resultat, reinitialiser_tri=False):
        if reinitialiser_tri:
            self.vue.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
            self.modele.deplies.clear()
            self.filtre_dossier.setCurrentIndex(0)
            self.filtre_categorie.setCurrentIndex(0)
        self.modele.remplacer(resultat['lignes'], resultat.get('signes'))
        self._preparer_filtres()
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
                    coches=set(modele.coches), surlignees=surlignees, deplies=set(modele.deplies),
                    filtres=(self.filtre_dossier.currentIndex(), self.filtre_categorie.currentIndex(), self.regrouper.isChecked()))

    def retablir(self, releve):
        modele = self.modele
        self.taille_page.setCurrentIndex(self.taille_page.findData(releve['taille']))
        modele.deplies = releve['deplies']
        dossier, categorie, regrouper = releve['filtres']
        self.filtre_dossier.setCurrentIndex(dossier)
        self.filtre_categorie.setCurrentIndex(categorie)
        self.regrouper.setChecked(regrouper)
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
            self.tout_cocher.setEnabled(bool(modele.rowCount()) and not modele.verrouille)
            if modele.originales and self.etat.objectName() != 'erreur':
                phrase = self.phrase_selection.format(total=len(modele.filtrees), selection=len(modele.selection()))
                if modele.masquees():
                    phrase += ' ' + t('{nombre} ligne(s) sélectionnée(s) sont masquées par le filtre.', nombre=modele.masquees())
                self.etat.setText(phrase)
        self.precedent.setEnabled(modele.page > 0)
        self.suivant.setEnabled(modele.page + 1 < modele.nombre_pages)
        self.pagination.setText(t('Page {page} / {pages} · {total} lignes',
            page=modele.page + 1 if modele.nombre_pages else 0, pages=modele.nombre_pages, total=len(modele.lignes)))
        self.vue.setVisible(bool(modele.lignes))
        self.ajuster_hauteur()

    def ajuster_hauteur(self):
        defilement = self.vue.hauteur_defilement() if isinstance(self.vue, VueLarge) else 0
        self.vue.setFixedHeight(self.vue.horizontalHeader().sizeHint().height() + max(1, self.modele.rowCount()) * self.hauteur_ligne + 4 + defilement)
