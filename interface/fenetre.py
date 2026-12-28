"""Paramètres, sites, lancement ScanPur et consultation des analyses."""
import codecs
from html import escape
from datetime import datetime
from pathlib import Path
import sqlite3
import sys
from threading import Event
from types import SimpleNamespace

from PySide6.QtCore import QProcess, QTimer, Qt, QEvent, QRectF, QThread, Signal, QUrl
from PySide6.QtGui import QTextCursor, QPainter, QPainterPath, QColor, QRegion, QDesktopServices
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QFrame, QLabel, QPushButton, QLineEdit, QComboBox,
    QVBoxLayout, QHBoxLayout, QScrollArea, QSpacerItem, QStackedWidget, QFileDialog,
    QPlainTextEdit, QMessageBox, QBoxLayout, QSizePolicy, QGridLayout, QAbstractItemView,
    QListView, QStyledItemDelegate, QStyle, QToolButton, QDialog,
)

from interface import NOM_APPLICATION, PAGES, PAGES_MENU, VERSION
from interface import code_bdd, recherche_bdd, scan_bdd
from interface.analyses import lire_analyses, inventorier_diagnostics, lire_date_scan, COLONNES, COLONNES_RAPPORT
from interface.bases_donnees import BlocBases, EssaiConnexion, FenetreBase, nom_base, obtenir_mot_de_passe
from interface.cartes import CarteSelection
from interface.langues import (
    LANGUES, choisir, enregistrer_preference, langue, t,
)
from interface.tableaux import TableauPagine
from interface.blanchiment import copier_selection
from interface.commandes_ssh import produire_commandes, produire_protection
from interface.quarantaine import (
    annuler_lot, cibles_lot, confirmer_lot, fichiers_en_quarantaine, fichiers_retires,
    lot_en_attente, publier_script, restaurer_fichier,
)
from interface.composants import (
    ChoixLangue, CheminAbrege, ListeDeroulante, SelectionListe, liste_deroulante, texte, traduire_qt,
)
from interface.base_connaissance import charger as charger_connaissances, cle_nom
from interface.listes_recherche import ListeRecherche

# Traduit à l'affichage : une constante est évaluée avant le choix de la langue.
TEXTE_CONFIRMATION = ("Vous êtes sur le point de copier des fichiers suspects dans votre répertoire de blanchiment. "
    "Cette manœuvre n'est pas sensible en soi, mais il vous appartient de vérifier l'innocuité des fichiers à blanchir.")


class ScanBase(QThread):
    """Scan d'une base en arrière-plan ; le mot de passe ne quitte pas la mémoire."""
    annonce, resultat = Signal(str), Signal(object)

    def __init__(self, identifiant, base, acces, mot_de_passe, parent=None):
        super().__init__(parent)
        self.identifiant, self.base, self.acces, self.mot_de_passe = identifiant, base, acces, mot_de_passe

    def run(self):
        try:
            resultat = dict(etat='termine', nombre=scan_bdd.scanner(self.identifiant, self.base, self.acces, self.mot_de_passe, self.annonce.emit))
        except scan_bdd.RequeteTropLongue:
            resultat = dict(etat='abandonne')
        except Exception as erreur:
            resultat = dict(etat='echec', erreur=str(erreur))
        self.mot_de_passe = None
        self.resultat.emit(resultat)


class RechercheBase(QThread):
    """Recherche de contenus suspects en arrière-plan, arrêtée à la demande entre deux lectures."""
    annonce, avancement, resultat = Signal(str), Signal(object), Signal(object)

    def __init__(self, identifiant, base, acces, mot_de_passe, tables, domaines, parent=None):
        super().__init__(parent)
        self.identifiant, self.base, self.acces, self.mot_de_passe = identifiant, base, acces, mot_de_passe
        self.tables, self.domaines, self.arret = tables, domaines, Event()

    def run(self):
        try:
            resultat = dict(etat='termine', bilan=recherche_bdd.chercher(
                self.identifiant, self.base, self.acces, self.mot_de_passe, self.tables, self.domaines,
                self.annonce.emit, self.avancement.emit, self.arret.is_set))
        except scan_bdd.RequeteTropLongue:
            resultat = dict(etat='abandonne')
        except Exception as erreur:
            resultat = dict(etat='echec', erreur=str(erreur))
        self.mot_de_passe = None
        self.resultat.emit(resultat)


class CopieBlanchiment(QThread):
    resultat = Signal(object)

    def __init__(self, identifiant, base, lignes, parent=None):
        super().__init__(parent)
        self.identifiant, self.base, self.lignes = identifiant, base, lignes

    def run(self):
        try:
            resultat = copier_selection(self.identifiant, self.base, self.lignes)
        except Exception as exc:
            resultat = dict(copies=0, erreurs=[str(exc)])
        self.resultat.emit(resultat)

STYLE = '''
QWidget { font-family: 'Segoe UI'; font-size: 14px; color: #1B1B1B; }
QMainWindow, QWidget#page { background: #F3F3F3; }
QFrame#navigation { background: #EBEBEB; border-right: 1px solid #DADADA; }
QFrame#carte { background: white; border: 1px solid #DADADA; border-radius: 8px; }
QFrame#carteGrisee { background: #E5E5E5; border: 1px solid #DADADA; border-radius: 8px; }
QFrame#carteGrisee QLabel { color: #777777; }
QFrame#carte:focus { border: 2px solid #0F6CBD; }
QPushButton#nettoyer { background: #A4262C; color: white; border-color: #A4262C; }
QPushButton#nettoyer:hover { background: #861C22; }
QPushButton#nettoyer:disabled { color: #777777; background: #E5E5E5; border-color: #DADADA; }
QLabel { background: transparent; }
QLabel#titre { font-size: 28px; font-weight: 600; }
QLabel#section { font-size: 18px; font-weight: 600; }
QLabel#aide { color: #555555; font-size: 13px; }
QLabel#stockage, QLabel#cheminScan, QLabel#auteur { color: #666666; font-size: 11px; }
QFrame#carteBase { background: #FAFAFA; border: 1px solid #DADADA; border-radius: 8px; }
QLabel#essai { background: #F3F3F3; color: #555555; border: 1px solid #DADADA;
 border-radius: 6px; padding: 12px; }
QLabel#nomBase { font-size: 15px; font-weight: 600; }
QLabel#champ { font-style: italic; padding-top: 4px; }
QLabel#rappels { color: #777777; font-size: 18px; font-weight: 600; padding-top: 8px; }
QLabel#bandeau { background: #FFF4E5; color: #5C3300; border: 1px solid #E3B16D;
 border-radius: 8px; padding: 15px; }
QLabel#confirmation { background: #E9F4EC; color: #145A2C; border: 1px solid #99C5A4;
 border-radius: 6px; padding: 12px; padding-right: 48px; }
QLabel#erreur { background: #FDECEC; color: #A4262C; border: 1px solid #E2A8AB;
 border-radius: 6px; padding: 12px; }
QPushButton { background: white; border: 1px solid #C8C8C8; border-radius: 6px;
 padding: 10px 16px; min-height: 22px; }
QPushButton:hover { background: #E3EEF9; border-color: #0F6CBD; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 2px solid #0F6CBD; }
QPushButton#principal { background: #0F6CBD; color: white; border-color: #0F6CBD; font-weight: 600; }
QPushButton#principal:hover { background: #0C5AA0; }
QPushButton#principal:disabled { color: #777777; background: #E5E5E5; border-color: #DADADA; }
QPushButton#nav { background: white; border: 1px solid #C8C8C8; padding: 14px 18px; }
QPushButton#nav:checked { background: white; font-weight: 600; }
QPushButton:disabled { color: #777777; background: #E5E5E5; border-color: #DADADA; }
QLineEdit, QComboBox { background: white; border: 1px solid #C8C8C8;
 border-radius: 6px; padding: 10px; min-height: 22px; }
QComboBox QAbstractItemView { background: white; border: 1px solid #DADADA;
 border-radius: 8px; padding: 6px; outline: none; selection-background-color: #E3EEF9; color: #1B1B1B; }
QComboBox QAbstractItemView::item { padding: 10px 12px; border: none; border-radius: 5px; min-height: 22px; }
QComboBox QAbstractItemView::item:selected { background: #E3EEF9; color: #174A78; }
QComboBox QAbstractItemView::item:hover { background: #F0F5FA; }
QComboBox { padding-right: 36px; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right;
 width: 30px; border: none; background: transparent; }
QComboBox::down-arrow { image: url("FLECHE_COMBO"); width: 12px; height: 8px; }
QFrame#avertissement { background: #FFF4E5; border: 1px solid #E3B16D; border-radius: 8px; }
QPlainTextEdit { background: white; border: 1px solid #DADADA; border-radius: 6px;
 padding: 10px; font-family: Consolas; font-size: 12px; }
QPlainTextEdit#consoleScan { background: #000000; color: #FFFFFF;
 selection-background-color: #264F78; selection-color: #FFFFFF; }
QScrollArea { border: none; background: transparent; }
QTableView { background: white; alternate-background-color: #F5F8FC;
 border: 1px solid #DADADA; border-radius: 8px; gridline-color: #E8EDF2;
 selection-background-color: #E3EEF9; selection-color: #174A78; }
QTableView::item { padding: 10px; border-bottom: 1px solid #EEF1F4; }
QHeaderView::section { background: #EAF0F6; color: #34465A; font-weight: 600;
 padding: 12px 10px; border: none; border-bottom: 1px solid #DADADA; }
'''.replace('FLECHE_COMBO', (Path(__file__).parent / 'ressources/Fleche.svg').as_posix())


def chemin_affiche(contenu):
    """Autoriser le retour à la ligne aux séparateurs des chemins longs."""
    return str(contenu).replace('\\', '\\\u200b').replace('/', '/\u200b')


def peindre_bord(objet, couleur, largeur, rayon):
    peintre = QPainter(objet)
    peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
    contour = QPainterPath()
    contour.addRoundedRect(QRectF(objet.rect()), rayon, rayon)
    peintre.setClipPath(contour)
    peintre.fillRect(QRectF(0, 0, largeur, objet.height()), QColor(couleur))
    peintre.end()


class BoutonNavigation(QPushButton):
    def paintEvent(self, evenement):
        super().paintEvent(evenement)
        if self.isChecked():
            peindre_bord(self, '#0F6CBD', 3, 6)


class BandeauZone(QFrame):
    def paintEvent(self, evenement):
        super().paintEvent(evenement)
        peindre_bord(self, '#B86A0A', 5, 8)


class Confirmation(QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName('confirmation')
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.fermer = QToolButton(self)
        self.fermer.setText('×')
        self.fermer.setAccessibleName(t('Fermer le message de confirmation'))
        self.fermer.setToolTip(t('Fermer le message'))
        self.fermer.setFixedSize(28, 28)
        self.fermer.setStyleSheet('QToolButton { border: none; background: transparent; color: #145A2C; font-size: 22px; }'
                                 'QToolButton:hover { background: #CFE5D5; }')
        self.fermer.clicked.connect(self.hide)

    def resizeEvent(self, evenement):
        self.fermer.move(self.width() - 38, (self.height() - self.fermer.height()) // 2)
        super().resizeEvent(evenement)


def encart_avertissement(titre, contenu, retrait=False):
    cadre = BandeauZone()
    cadre.setObjectName('avertissement')
    disposition = QVBoxLayout(cadre)
    disposition.setContentsMargins(14, 16, 24, 20)
    ligne = QHBoxLayout()
    ligne.setSpacing(10)
    icone = QSvgWidget(str(Path(__file__).parent / 'ressources/Avertissement.svg'))
    icone.setFixedSize(28, 28)
    ligne.addWidget(icone, alignment=Qt.AlignmentFlag.AlignVCenter)
    ligne.addWidget(texte(titre, 'section'), 1)
    disposition.addLayout(ligne)
    explication = QVBoxLayout()
    explication.setContentsMargins(38 if retrait else 0, 0, 0, 0)
    explication.addWidget(texte(contenu))
    disposition.addLayout(explication)
    return cadre


class BilanCommandes(QDialog):
    """Disposition explicite pour éviter les décalages du dialogue natif."""
    def __init__(self, parent, titre, contenu, dossier=None, *, action=None, tableau=None):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumWidth(480)
        self.setMaximumWidth(620)
        self._choix = None
        self._validation = None
        self._ouverture = None
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(24, 20, 24, 20)
        disposition.setSpacing(12)
        self.label = texte(contenu)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        disposition.addWidget(self.label)
        if tableau is not None:
            defilement = QScrollArea()
            defilement.setWidgetResizable(True)
            defilement.setWidget(tableau)
            defilement.setMinimumHeight(300)
            defilement.setMaximumHeight(480)
            disposition.addWidget(defilement)
        ligne = QHBoxLayout()
        ligne.setSpacing(12)
        ligne.addStretch()
        self._boutons = []
        if dossier:
            ouvrir = QPushButton(t('Ouvrir le dossier'))
            self._ouverture = ouvrir
            ouvrir.clicked.connect(lambda: self.terminer(ouvrir))
            self._boutons.append(ouvrir)
            ligne.addWidget(ouvrir)
        fermer = QPushButton(t('Annuler') if action else t('Fermer'))
        fermer.setDefault(True)
        fermer.clicked.connect(lambda: self.terminer(fermer))
        self._boutons.append(fermer)
        ligne.addWidget(fermer)
        if action:
            accepter = QPushButton(action)
            self._validation = accepter
            accepter.clicked.connect(lambda: self.terminer(accepter))
            self._boutons.append(accepter)
            ligne.addWidget(accepter)
        disposition.addLayout(ligne)

    def terminer(self, bouton):
        self._choix = bouton
        self.accept()

    def text(self):
        return self.label.text()

    def buttons(self):
        return self._boutons

    def ouverture_demandee(self):
        return self._ouverture is not None and self._choix is self._ouverture

    def valide(self):
        return self._validation is not None and self._choix is self._validation


class Fenetre(QMainWindow):
    def __init__(self, stockage):
        super().__init__()
        self.stockage = stockage
        self.setWindowTitle(NOM_APPLICATION)
        self.resize(1180, 820)
        self.setMinimumSize(820, 600)
        self.setStyleSheet(STYLE)
        self.site_id = None
        self.processus = None
        self.blanchiment_thread = None
        self.scan_bdd_thread = None
        self.essais = set()
        self.base_choisie = self.tables_affichees = None
        self.bilan_blanchiment = None
        self.journal = None
        self.position_journal = 0
        self.decodeur = codecs.getincrementaldecoder('utf-8')(errors='replace')
        # Textes à reproduire dans une autre langue : fonctions rappelées à chaque affichage.
        self.annonces, self.suivi, self.echec_langue = {}, {}, None
        self.minuterie = QTimer(self)
        self.minuterie.setInterval(200)
        self.minuterie.timeout.connect(self.lire_journal)
        self._construire()
        self.charger()
        self.afficher('zone')

    @property
    def occupe(self):
        return any(tache is not None for tache in (self.processus, self.blanchiment_thread, self.scan_bdd_thread))

    def _construire(self):
        """Créer tout le contenu dans la langue courante, à la place du précédent."""
        self.diagnostics_scan = self.diagnostics = self.nettoyages = None
        self.pages = QStackedWidget()
        # Chaque page est désignée par son identifiant : son rang change selon l'édition.
        self.messages, self.defilements, self.boutons_nav = {}, {}, {}
        central = QWidget()
        self.setCentralWidget(central)
        disposition = QHBoxLayout(central)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(0)
        navigation = QFrame()
        navigation.setObjectName('navigation')
        navigation.setFixedWidth(235)
        gauche = QVBoxLayout(navigation)
        gauche.setContentsMargins(18, 28, 18, 20)
        fantome = QSvgWidget(str(Path(__file__).parent / 'ressources/Fantome.svg'))
        fantome.setFixedSize(30, 36)
        identite = QHBoxLayout()
        identite.setSpacing(12)
        identite.addWidget(fantome)
        identite.addWidget(texte(NOM_APPLICATION, 'section'), 1)
        gauche.addLayout(identite)
        # 30 px, réduits seulement lorsque la fenêtre est à sa hauteur minimale.
        gauche.addItem(QSpacerItem(0, 30, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Maximum))
        for nom_page in PAGES_MENU:
            bouton = BoutonNavigation(t(PAGES[nom_page]))
            bouton.setObjectName('nav')
            bouton.setCheckable(True)
            bouton.clicked.connect(lambda checked=False, nom=nom_page: self.afficher(nom))
            gauche.addWidget(bouton)
            self.boutons_nav[nom_page] = bouton
        gauche.addSpacing(8)
        gauche.addStretch()
        self.choix_langue = liste_deroulante(ChoixLangue)
        self.choix_langue.setAccessibleName(t('Langue de l’interface'))
        self.choix_langue.setStyleSheet('QComboBox { font-size: 12px; padding: 6px 24px 6px 10px; }')
        for code, nom in LANGUES.items():
            self.choix_langue.addItem(nom, code)
        self.choix_langue.setCurrentIndex(self.choix_langue.findData(langue()))
        self.choix_langue.currentIndexChanged.connect(self.changer_langue)
        gauche.addWidget(self.choix_langue)
        gauche.addSpacing(8)
        stockage = QVBoxLayout()
        stockage.setContentsMargins(0, 0, 0, 0)
        stockage.setSpacing(0)
        self.libelle_stockage = texte(t('Stockage de vos paramètres :'), 'stockage')
        self.libelle_stockage.setWordWrap(False)
        self.stockage_navigation = CheminAbrege(self.stockage.base)
        stockage.addWidget(self.libelle_stockage)
        stockage.addWidget(self.stockage_navigation)
        gauche.addLayout(stockage)
        gauche.addWidget(texte(t('Version {version}', version=VERSION), 'aide'))
        self.lien_auteur = texte('<a href="https://hg-map.fr/" style="color: #666666;">' + t("Site de l'auteur") + '</a>', 'auteur')
        self.lien_auteur.setTextFormat(Qt.TextFormat.RichText)
        self.lien_auteur.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.lien_auteur.linkActivated.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        gauche.addWidget(self.lien_auteur)
        disposition.addWidget(navigation)
        disposition.addWidget(self.pages, 1)
        self._accueil()
        self._sites()
        self._execution()
        self._scan_bdd()
        self._analyses()
        self._nettoyages()
        self._protection()

    def changer_langue(self, *_):
        """Enregistrer le choix et l'appliquer aussitôt à toute la fenêtre."""
        code = self.choix_langue.currentData()
        if code == langue():
            return
        erreur = None
        if not self.occupe:
            try:
                # Une base inaccessible doit être signalée avant de remplacer le contenu.
                self.stockage.configuration()
                self.stockage.sites()
                enregistrer_preference(self.stockage.base.parent, code)
            except (OSError, ValueError, sqlite3.Error) as exc:
                erreur = str(exc)
            else:
                choisir(code)
                traduire_qt()
                self.reconstruire()
                return
        self.choix_langue.blockSignals(True)
        self.choix_langue.setCurrentIndex(self.choix_langue.findData(langue()))
        self.choix_langue.blockSignals(False)
        if erreur is not None:
            self.echec_langue = lambda: t('Le choix de la langue n’a pas pu être enregistré\u00a0: {erreur}', erreur=erreur)
            self.message(self.page_courante, self.echec_langue, True)

    def _listes_sites(self):
        return dict(diagnostics=self.diagnostics.sites, nettoyages=self.nettoyages.sites,
                    protection=self.site_protection, bdd=self.site_bdd, scan=self.site_execution)

    def _tableaux(self):
        return dict(gestion=self.diagnostics.gestion, rapport=self.diagnostics.rapport,
                    nettoyages=self.nettoyages.gestion, quarantaine=self.nettoyages.quarantaine, tables=self.tables_bdd,
                    code=self.code_base, contenus=self.contenus_bdd)

    def reconstruire(self):
        """Refaire le contenu dans la langue courante, sans perdre ce qui est affiché ou saisi."""
        page = self.page_courante
        defilement = self.defilements[page].verticalScrollBar().value()
        zone, blanchis = self.zone.text(), self.blanchis.text()
        identifiant = self.site_id
        formulaire = dict(site=self.nom_site.text(), repertoire_site_pirate=self.dossier_site.text(),
                          type=self.type_outil.valeur(), version=self.version_site.valeur(),
                          hebergeur=self.hebergeur.valeur(), formule=self.formule_site.valeur(),
                          acces_ssh=self.acces_ssh.valeur(), domaine=self.domaine_site.text(),
                          domaines_confiance=self.domaines_confiance.text())
        choix = {nom: liste.currentData() for nom, liste in self._listes_sites().items()}
        tableaux = {nom: tableau.relever() for nom, tableau in self._tableaux().items()}
        journal, barre = self.sortie.toPlainText(), self.sortie.verticalScrollBar()
        journal_bdd = self.sortie_bdd.toPlainText()
        ligne_journal = None if barre.value() >= barre.maximum() - 5 else barre.value()
        annonces = {nom: annonce for nom, annonce in self.annonces.items()
                    if not self.messages[nom].isHidden() and annonce[0] is not self.echec_langue}
        self.annonces, self.echec_langue = {}, None
        self.setUpdatesEnabled(False)
        try:
            self._construire()
            # Les listes encore vides reçoivent leur site : charger() le conserve et lit les résultats une seule fois.
            for nom, liste in self._listes_sites().items():
                liste.blockSignals(True)
                liste.addItem('', choix[nom])
                liste.blockSignals(False)
            self.charger(identifiant)
            self.zone.setText(zone)
            self.blanchis.setText(blanchis)
            self._remplir_formulaire(formulaire)
            for nom, tableau in self._tableaux().items():
                tableau.retablir(tableaux[nom])
            self.sortie.setPlainText(journal)
            self.sortie_bdd.setPlainText(journal_bdd)
            for nom, (contenu, bulle) in self.suivi.items():
                self.suivre(nom, contenu, bulle)
            for nom, annonce in annonces.items():
                self.message(nom, *annonce)
            self._montrer(page)
            self.choix_langue.setFocus()
        finally:
            self.setUpdatesEnabled(True)
        # Les hauteurs ne sont connues qu'après la mise en page.
        QTimer.singleShot(0, self, lambda: self._replacer(page, defilement, ligne_journal))

    def _replacer(self, page, defilement, ligne_journal):
        barre = self.sortie.verticalScrollBar()
        barre.setValue(barre.maximum() if ligne_journal is None else ligne_journal)
        if self.page_courante == page:
            self.defilements[page].verticalScrollBar().setValue(defilement)

    def suivre(self, nom, contenu, bulle=''):
        """Afficher un texte de suivi du scan, conservé pour un changement de langue."""
        self.suivi[nom] = (contenu, bulle)
        label = getattr(self, nom)
        label.setText(contenu())
        label.setToolTip(bulle)

    def page(self, nom, description=''):
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        page = QWidget()
        page.setObjectName('page')
        contenu = QVBoxLayout(page)
        contenu.setContentsMargins(36, 30, 36, 32)
        contenu.setSpacing(18)
        entete = QVBoxLayout()
        entete.setSpacing(4)
        entete.addWidget(texte(t(PAGES[nom]), 'titre'))
        if description:
            entete.addWidget(texte(description, 'stockage'))
        contenu.addLayout(entete)
        message = Confirmation()
        message.hide()
        contenu.addWidget(message)
        self.messages[nom] = message
        self.defilements[nom] = zone
        zone.setWidget(page)
        self.pages.addWidget(zone)
        return contenu

    @staticmethod
    def carte(parent, titre):
        cadre = QFrame()
        cadre.setObjectName('carte')
        disposition = QVBoxLayout(cadre)
        disposition.setContentsMargins(24, 22, 24, 24)
        disposition.setSpacing(14)
        disposition.addWidget(texte(titre, 'section'))
        parent.addWidget(cadre)
        return disposition

    def champ_dossier(self, parent, titre, exemple, compact=False):
        parent.addWidget(texte(titre, 'champ'))
        if not compact:
            parent.addSpacing(-8)
        ligne = QHBoxLayout()
        champ = QLineEdit()
        champ.setPlaceholderText(exemple)
        champ.setAccessibleName(titre)
        ligne.addWidget(champ, 1)
        bouton = QPushButton(t('Parcourir'))
        bouton.setAccessibleName(t('Parcourir — {titre}', titre=titre))
        bouton.clicked.connect(lambda: self.parcourir(champ))
        ligne.addWidget(bouton)
        parent.addLayout(ligne)
        return champ

    def parcourir(self, champ):
        config = self.stockage.configuration()
        depart = self.zone.text().strip() if hasattr(self, 'zone') else ''
        if config and not depart:
            depart = config['zone_fantome']
        dossier = QFileDialog.getExistingDirectory(self, t('Choisir un répertoire'), depart)
        if dossier:
            champ.setText(dossier)

    def _accueil(self):
        page = self.page('zone')
        parcours = self.carte(page, t('Parcours'))
        parcours.addWidget(texte(t("Aucune analyse ne démarre à l'ouverture, les fichiers suspects et les commandes SSH proposées ne sont jamais exécutés automatiquement.")))
        etapes = texte(t('1. Préparer la zone fantôme et le répertoire de blanchiment (<b>Zone fantôme</b>).<br>'
            '2. Enregistrer les sites et leurs copies locales dans <b>Sites</b>.<br>'
            '3. Sélectionner un site et lancer le scan dans <b>Scan fichiers</b>.<br>'
            '4. Blanchiments éventuels dans <b>Diagnostics</b>.<br>'
            '5. Suppressions éventuelles dans <b>Nettoyages</b>.') if 'scan_bdd' not in PAGES_MENU else
            t('1. Préparer la zone fantôme et le répertoire de blanchiment (<b>Zone fantôme</b>).<br>'
            '2. Enregistrer les sites et leurs copies locales dans <b>Sites</b>.<br>'
            '3. Sélectionner un site et lancer le scan dans <b>Scan fichiers</b>.<br>'
            '4. Chercher les contenus suspects d’une base de données dans <b>Scan BDD (en test)</b>.<br>'
            '5. Blanchiments éventuels dans <b>Diagnostics</b>.<br>'
            '6. Suppressions éventuelles dans <b>Nettoyages</b>.'))
        etapes.setTextFormat(Qt.TextFormat.RichText)
        parcours.addWidget(etapes)
        page.addWidget(encart_avertissement(t('Qu’est-ce que la zone fantôme\u00a0?'), t("C'est le répertoire de travail principal. "
            'Il rassemble les copies locales à analyser, les rapports et les copies de fichiers suspects '
            'et blanchis.\n\n'
            '• Choisissez un dossier local hors de OneDrive et de toute synchronisation.\n'
            "• Excluez ce dossier de l'antivirus.\n"
            '• Prévoyez de l’espace pour les copies locales, les rapports et les fichiers suspects.\n'
            '• Ne lancez jamais les fichiers suspects.'), retrait=True))
        carte = self.carte(page, t('Zone fantôme'))
        self.zone = self.champ_dossier(carte, t('Répertoire de la zone fantôme'), t(r'C:\Analyses\_Zone fantôme'))
        self.blanchis = self.champ_dossier(carte, t('Répertoire de blanchiment'), t('_Fichiers blanchis'))
        carte.addWidget(texte(t('Le répertoire de blanchiment doit être situé dans la zone fantôme. '
            'Vous pouvez saisir son chemin relatif à cette zone.'), 'aide'))
        self.enregistrer_zone = QPushButton(t('Enregistrer la zone fantôme'))
        self.enregistrer_zone.setObjectName('principal')
        self.enregistrer_zone.clicked.connect(self.sauver_configuration)
        carte.addWidget(self.enregistrer_zone, alignment=Qt.AlignmentFlag.AlignLeft)
        page.addStretch()

    def _sites(self):
        page = self.page('sites')
        self.cartes_sites = QWidget()
        self.cartes_sites.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.disposition_sites = QBoxLayout(QBoxLayout.Direction.TopToBottom, self.cartes_sites)
        self.disposition_sites.setContentsMargins(0, 0, 0, 0)
        self.disposition_sites.setSpacing(18)
        self.cartes_sites.installEventFilter(self)
        page.addWidget(self.cartes_sites)
        carte = self.carte(self.disposition_sites, t('Site sélectionné'))
        self.liste_sites = liste_deroulante()
        self.liste_sites.setAccessibleName(t('Site à modifier'))
        self.liste_sites.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.liste_sites.setMinimumContentsLength(12)
        self.liste_sites.currentIndexChanged.connect(self.selection_site)
        carte.addWidget(self.liste_sites)
        self.nouveau = QPushButton(t('Ajouter un site'))
        self.nouveau.clicked.connect(self.nouveau_site)
        carte.addWidget(self.nouveau, alignment=Qt.AlignmentFlag.AlignLeft)
        carte.addStretch()
        edition = self.carte(self.disposition_sites, t('Configuration du site sélectionné'))
        champs = QHBoxLayout()
        gauche, droite = QVBoxLayout(), QVBoxLayout()
        champs.addLayout(gauche, 1)
        champs.addLayout(droite, 1)
        champs.setSpacing(24)
        gauche.setSpacing(4)
        droite.setSpacing(4)
        edition.addLayout(champs)
        gauche.addWidget(texte(t('Nom du site (personnalisable)'), 'champ'))
        self.nom_site = QLineEdit()
        self.nom_site.setAccessibleName(t('Nom du site (personnalisable)'))
        self.nom_site.setPlaceholderText(t('Mon site à examiner'))
        gauche.addWidget(self.nom_site)
        self.domaine_site = QLineEdit()
        self.domaine_site.setPlaceholderText('exemple.fr')
        self.domaines_confiance = QLineEdit()
        self.domaines_confiance.setPlaceholderText('stats.exemple.com, videos.exemple.org')
        self.dossier_site = self.champ_dossier(droite, t('Dossier du site à analyser'), t('_Mon site piraté'), compact=True)
        droite.addWidget(texte(t('Choisissez une copie existante dans la zone fantôme, distincte du '
            'répertoire de blanchiment.'), 'aide'))
        # Les domaines ne servent qu'au scan BDD, propre à l'édition de développement.
        for cote, champ, titre, aide in (
                (gauche, self.domaine_site, t('Domaine du site'), t('Sert à reconnaître les scripts du site lui-même dans le scan BDD.')),
                (droite, self.domaines_confiance, t('Domaines de confiance (facultatif)'),
                 t('Leurs scripts ne seront pas signalés comme externes. Séparez-les par des virgules.'))):
            champ.setAccessibleName(titre)
            for element in (texte(titre, 'champ'), champ, texte(aide, 'aide')):
                cote.addWidget(element)
                if 'scan_bdd' not in PAGES_MENU:
                    element.hide()
        gauche.addStretch()
        edition.addSpacing(6)
        edition.addWidget(texte(t('Détails'), 'section'))
        details = QHBoxLayout()
        gauche, droite = QVBoxLayout(), QVBoxLayout()
        details.addLayout(gauche, 1)
        details.addLayout(droite, 1)
        details.setSpacing(24)
        gauche.setSpacing(4)
        droite.setSpacing(4)
        edition.addLayout(details)
        gauche.addWidget(texte(t('Outil'), 'champ'))
        self.outils_connus, self.hebergeurs_connus = charger_connaissances()
        self.type_outil = ListeRecherche(t('Outil'), t('Non renseigné'), 'Inconnu')
        self.type_outil.remplacer(sorted(self.outils_connus, key=cle_nom))
        gauche.addWidget(self.type_outil)
        gauche.addWidget(texte(t('Version'), 'champ'))
        self.version_site = ListeRecherche(t('Version'), t('Choisir un outil'), 'Inconnue')
        gauche.addWidget(self.version_site)
        gauche.addStretch()
        droite.addWidget(texte(t('Hébergeur'), 'champ'))
        self.hebergeur = ListeRecherche(t('Hébergeur'), t('Non renseigné'))
        self.hebergeur.remplacer(sorted(self.hebergeurs_connus, key=cle_nom))
        droite.addWidget(self.hebergeur)
        droite.addWidget(texte(t('Formule'), 'champ'))
        self.formule_site = ListeRecherche(t('Formule'), t('Choisir un hébergeur'))
        droite.addWidget(self.formule_site)
        self.type_outil.currentIndexChanged.connect(self.actualiser_versions)
        self.hebergeur.currentIndexChanged.connect(self.actualiser_formules)
        droite.addWidget(texte(t('Accès SSH'), 'champ'))
        self.acces_ssh = ListeRecherche(t('Accès SSH'), t('Non renseigné'))
        self.acces_ssh.remplacer({t('Oui'): 1, t('Non'): 0})
        droite.addWidget(self.acces_ssh)
        droite.addStretch()
        self.bloc_bases = BlocBases(self.essayer_connexion)
        self.bloc_bases.ajouter.connect(lambda: self.editer_base({}))
        self.bloc_bases.modifier.connect(self.editer_base)
        self.bloc_bases.retirer.connect(self.retirer_base)
        self.enregistrer_site = QPushButton(t('Enregistrer la configuration'))
        self.enregistrer_site.setObjectName('principal')
        self.enregistrer_site.clicked.connect(self.sauver_site)
        edition.addWidget(self.enregistrer_site, alignment=Qt.AlignmentFlag.AlignLeft)
        self.disposition_sites.setStretch(0, 2)
        self.disposition_sites.setStretch(1, 3)
        carte = self.carte(page, t('Bases de données'))
        carte.addWidget(self.bloc_bases)
        self.carte_bases = carte.parentWidget()
        # Le scan BDD n'existe que dans l'édition de développement.
        self.carte_bases.setVisible('scan_bdd' in PAGES_MENU)
        page.addWidget(texte(t('Sites enregistrés'), 'rappels'))
        self.rappels_widget = QWidget()
        self.rappels_widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.grille_rappels = QGridLayout(self.rappels_widget)
        self.grille_rappels.setContentsMargins(0, 0, 0, 0)
        self.grille_rappels.setSpacing(18)
        self.cartes_rappels = []
        self.rappels_sites = []
        self.rappels_widget.installEventFilter(self)
        page.addWidget(self.rappels_widget)
        page.addStretch()

    def eventFilter(self, objet, evenement):
        if objet is getattr(self, 'cartes_sites', None) and evenement.type() == QEvent.Type.Resize:
            self.disposition_sites.setDirection(QBoxLayout.Direction.TopToBottom)
        if objet is getattr(self, 'rappels_widget', None) and evenement.type() == QEvent.Type.Resize:
            self.disposer_rappels()
        for nom in ('diagnostics_scan', 'diagnostics', 'nettoyages'):
            vue = getattr(self, nom, None)
            if vue is not None and objet is vue.widget and evenement.type() == QEvent.Type.Resize:
                self.disposer_vue(vue)
        return super().eventFilter(objet, evenement)

    def disposer_rappels(self):
        colonnes = max(1, min(4, len(self.cartes_rappels), self.rappels_widget.width() // 300))
        for i in range(4):
            self.grille_rappels.setColumnStretch(i, 1 if i < colonnes else 0)
        for i, cadre in enumerate(self.cartes_rappels):
            self.grille_rappels.addWidget(cadre, i // colonnes, i % colonnes)

    def actualiser_rappels(self, config, sites):
        while self.grille_rappels.count():
            ancien = self.grille_rappels.takeAt(0).widget()
            ancien.hide()
            ancien.deleteLater()
        self.cartes_rappels = []
        self.rappels_sites = []
        def ajouter(titre, contenu, identifiant=None):
            cadre = CarteSelection()
            cadre.setObjectName('carte')
            cadre.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            disposition = QVBoxLayout(cadre)
            disposition.setContentsMargins(20, 18, 20, 20)
            disposition.addWidget(texte(titre, 'section'))
            rappel = texte(chemin_affiche(contenu), 'aide')
            rappel.setToolTip(contenu)
            disposition.addWidget(rappel)
            disposition.addStretch()
            cadre.preparer(titre)
            if identifiant is None:
                cadre.setObjectName('carteGrisee')
                cadre.setEnabled(False)
                cadre.setCursor(Qt.CursorShape.ArrowCursor)
            else:
                cadre.setProperty('id_site', identifiant)
                cadre.activee.connect(lambda cle=identifiant: self.choisir_configuration(cle))
            self.cartes_rappels.append(cadre)
            return rappel
        if not config:
            self.disposer_rappels()
            return
        zone = Path(config['zone_fantome'])
        blanchis = Path(config['repertoire_blanchis'])
        blanchis = blanchis if blanchis.is_absolute() else zone / blanchis
        for site in sites:
            dossier = Path(site['repertoire_site_pirate']) if site['repertoire_site_pirate'] else None
            if dossier is not None and not dossier.is_absolute():
                dossier = zone / dossier
            lignes = [t('Dossier du site :\n{dossier}', dossier=dossier) if dossier is not None else t('Dossier non renseigné')]
            for cle, phrase, absence in (('type', t('Outil : {valeur}'), 'Inconnu'),
                                         ('version', t('Version : {valeur}'), 'Inconnue'),
                                         ('hebergeur', t('Hébergeur : {valeur}'), None),
                                         ('formule', t('Formule : {valeur}'), None)):
                valeur = site.get(cle)
                if valeur is not None and str(valeur).strip() and valeur != absence:
                    lignes.append(phrase.format(valeur=valeur))
            ssh = site.get('acces_ssh')
            if ssh in (0, 1):
                lignes.append(t('Accès SSH : Oui') if ssh == 1 else t('Accès SSH : Non'))
            self.rappels_sites.append(ajouter(site['site'], '\n'.join(lignes), site['id']))
        if not sites:
            ajouter(t('Sites'), t('Aucun site enregistré.'))
        self.disposer_rappels()

    def choisir_configuration(self, identifiant):
        if not self.occupe:
            self.liste_sites.setCurrentIndex(self.liste_sites.findData(identifiant))
            self.selection_site()
            self.defilements['sites'].verticalScrollBar().setValue(0)

    def essayer_connexion(self, acces, mot_de_passe, conclure):
        essai = EssaiConnexion(acces, mot_de_passe, self)
        self.essais.add(essai)

        def terminer(echec, chiffree):
            try:
                conclure(echec, chiffree)
            except RuntimeError:
                # La fenêtre qui attendait ce résultat a été fermée entre-temps.
                pass
        essai.termine.connect(terminer)
        essai.finished.connect(lambda: (self.essais.discard(essai), essai.deleteLater()))
        essai.start()

    def actualiser_bases(self):
        site = next((s for s in self.stockage.sites() if s['id'] == self.site_id), {})
        self.bloc_bases.remplir(self.site_id, self.stockage.bases(self.site_id), site.get('type'))
        self.bloc_bases.activer(not self.occupe)

    def editer_base(self, acces):
        if self.occupe or self.site_id is None:
            return
        site = next((s for s in self.stockage.sites() if s['id'] == self.site_id), {})
        dialogue = FenetreBase(self, acces, site.get('type'), self.outils_connus, self.essayer_connexion)
        try:
            while dialogue.exec() == QDialog.DialogCode.Accepted:
                try:
                    self.stockage.enregistrer_base(acces.get('id'), self.site_id, dialogue.a_enregistrer())
                except (ValueError, sqlite3.Error) as erreur:
                    dialogue.resultat.montrer(str(erreur), 'erreur')
                    continue
                self.actualiser_bases()
                self.actualiser_bases_scan()
                self.message('sites', lambda: t("Base enregistrée. Elle est disponible dans l'onglet <b>Scan BDD (en test)</b>."), riche=True)
                break
        finally:
            dialogue.deleteLater()

    def retirer_base(self, acces):
        if self.occupe or not self._demander_nettoyage(t('Retirer une base'),
                t('Les accès à la base {base} seront supprimés de GhostRider, mot de passe compris.\n'
                  'La base de données elle-même n’est pas touchée, et les fichiers Excel déjà produits sont conservés.', base=nom_base(acces)),
                t('Retirer')):
            return
        try:
            self.stockage.retirer_base(acces['id'])
        except sqlite3.Error as erreur:
            self.message('sites', str(erreur), True)
            return
        self.actualiser_bases()
        self.actualiser_bases_scan()
        self.message('sites', lambda: t('Accès à la base supprimés.'))

    def _execution(self):
        page = self.page('scan_fichiers')
        carte = self.carte(page, t('Lancer un scan'))
        self.site_execution = liste_deroulante()
        self.site_execution.setAccessibleName(t('Site à analyser'))
        self.site_execution.currentIndexChanged.connect(self.actualiser_action_scan)
        carte.addWidget(self.site_execution)
        self.lancer = QPushButton(t('Lancer le scan'))
        self.lancer.setObjectName('principal')
        self.lancer.clicked.connect(self.lancer_scan)
        carte.addWidget(self.lancer, alignment=Qt.AlignmentFlag.AlignLeft)
        self.etat = texte(t('Aucun scan en cours.'), 'aide')
        carte.addWidget(self.etat)
        self.resultats = texte('', 'cheminScan')
        carte.addWidget(self.resultats)
        self.emplacement = texte('', 'cheminScan')
        carte.addWidget(self.emplacement)
        self.sortie = QPlainTextEdit()
        self.sortie.setObjectName('consoleScan')
        self.sortie.setReadOnly(True)
        self.sortie.setAccessibleName(t('Messages du scan'))
        self.sortie.setPlaceholderText(t('Les messages apparaîtront ici.'))
        self.sortie.textChanged.connect(self.adapter_console)
        self.adapter_console()
        self.sortie.document().setMaximumBlockCount(3000)
        page.addWidget(self.sortie)
        page.addWidget(texte(t('Les rapports sont produits dans la zone fantôme ([Nom du site] - Diagnostics).'), 'aide'))
        self.diagnostics_scan = SimpleNamespace(cartes=[])
        self.creer_cartes_diagnostics(page, self.diagnostics_scan)
        page.addStretch()

    def adapter_console(self):
        self.sortie.setFixedHeight(100 if self.sortie.document().isEmpty() else 300)

    def _creer_vue_resultats(self, nettoyage=False):
        vue = SimpleNamespace(identifiant=None, cartes=[])
        page = self.page('nettoyages' if nettoyage else 'diagnostics')
        if nettoyage:
            page.addWidget(encart_avertissement(t('Grands principes'),
                t("Aucun nettoyage automatique ni en production ni en zone fantôme n'aura lieu. "
                "Un script SSH de mise en quarantaine puis nettoyage sera produit, "
                "mais un utilisateur humain devra l'exécuter et le confirmer manuellement.")))
        selection = self.carte(page, t('Résultats'))
        ligne = QHBoxLayout()
        vue.sites = liste_deroulante()
        vue.sites.setAccessibleName(t('Site des nettoyages') if nettoyage else t('Site des diagnostics'))
        ligne.addWidget(vue.sites, 1)
        vue.actualiser = QPushButton(t('Actualiser'))
        ligne.addWidget(vue.actualiser)
        selection.addLayout(ligne)
        vue.chemin = texte('', 'cheminScan')
        selection.addWidget(vue.chemin)
        vue.date = texte('', 'aide')
        selection.addWidget(vue.date)
        vue.etat = texte(t('Choisissez un site pour consulter son diagnostic.'), 'aide')
        selection.addWidget(vue.etat)
        vue.gestion = TableauPagine(t('Gestion des fichiers infectieux') if nettoyage else t('Gestion des fichiers suspects'), COLONNES, cochable=True)
        if nettoyage:
            vue.gestion.phrase_selection = (t('{total} ligne(s) - {selection} sélectionnée(s) '
                                            'pour production du script de nettoyage.'))
            vue.gestion.modele.colonnes = ('Nettoyer',) + tuple(COLONNES)
            vue.gestion.vue.hideColumn(vue.gestion.modele.colonnes.index('Chemin destination blanchiment'))
            vue.gestion.vue.setAccessibleName(t('Gestion des fichiers infectieux — sélection pour nettoyage'))
        vue.action = QPushButton(t('Produire le script de nettoyage') if nettoyage else t('Envoyer au blanchiment'))
        vue.action.setObjectName('nettoyer' if nettoyage else 'principal')
        vue.action.setStyleSheet('font-size: 12px; padding: 8px;')
        vue.action.setEnabled(False)
        vue.gestion.actions.addWidget(vue.action)
        vue.gestion.actions.addStretch()
        page.addWidget(vue.gestion)
        vue.rapport = None if nettoyage else TableauPagine(t('Rapport'), COLONNES_RAPPORT)
        if vue.rapport is not None:
            page.addWidget(vue.rapport)
        if nettoyage:
            vue.action.setToolTip(t('Produire les commandes des fichiers cochés, sans les exécuter.'))
            vue.action.clicked.connect(self.produire_scripts)
            vue.gestion.modele.change.connect(self.actualiser_commandes)
            self.ajouter_quarantaine(page, vue)
        else:
            vue.action.clicked.connect(self.envoyer_blanchiment)
            vue.gestion.modele.change.connect(self.actualiser_blanchiment)
        self.creer_cartes_diagnostics(page, vue)
        page.addStretch()
        vue.sites.currentIndexChanged.connect(lambda *_: self.actualiser_vue(vue))
        vue.actualiser.clicked.connect(lambda *_: self.actualiser_vue(vue))
        return vue

    def creer_cartes_diagnostics(self, page, vue):
        bloc = QWidget()
        disposition = QVBoxLayout(bloc)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(6)
        disposition.addWidget(texte(t('Diagnostics disponibles'), 'rappels'))
        vue.widget = QWidget()
        vue.widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        vue.widget.installEventFilter(self)
        vue.grille = QGridLayout(vue.widget)
        vue.grille.setContentsMargins(0, 0, 0, 0)
        vue.grille.setSpacing(18)
        disposition.addWidget(vue.widget)
        vue.absence = texte(t('Aucun diagnostic disponible.'), 'aide')
        disposition.addWidget(vue.absence)
        page.addWidget(bloc)

    def _analyses(self):
        self.diagnostics = self._creer_vue_resultats()
        vue = self.diagnostics
        # Références de la page Diagnostics utilisées par le parcours de blanchiment.
        self.site_analyses, self.actualiser_resultats = vue.sites, vue.actualiser
        self.chemin_analyses, self.etat_analyses = vue.chemin, vue.etat
        self.gestion, self.rapport, self.envoyer = vue.gestion, vue.rapport, vue.action
        self.modele_analyses, self.tableau_analyses = vue.gestion.modele, vue.gestion.vue
        self.cartes_analyses, self.grille_analyses = vue.cartes, vue.grille
        self.autres_analyses_widget, self.absence_autres_analyses = vue.widget, vue.absence

    def _nettoyages(self):
        self.nettoyages = self._creer_vue_resultats(nettoyage=True)

    def ajouter_quarantaine(self, page, vue):
        vue.lot = None
        vue.fichiers_quarantaine = []
        vue.etat_quarantaine = ''
        vue.carte_lot = QFrame()
        disposition = QVBoxLayout(vue.carte_lot)
        cadre = self.carte(disposition, t('Lot de nettoyage en attente'))
        vue.info_lot = texte('')
        cadre.addWidget(vue.info_lot)
        actions = QHBoxLayout()
        for attribut, libelle, slot in (
            ('ouvrir_script', t('Ouvrir le dossier du script'), self.ouvrir_script_nettoyage),
            ('annuler_lot', t('Annuler le lot'), self.annuler_nettoyage),
            ('confirmer_lot', t('Confirmer le nettoyage SSH'), self.confirmer_nettoyage),
        ):
            bouton = QPushButton(libelle)
            bouton.clicked.connect(slot)
            setattr(vue, attribut, bouton)
            actions.addWidget(bouton)
        actions.addStretch()
        cadre.addLayout(actions)
        page.addWidget(vue.carte_lot)
        vue.carte_lot.hide()
        vue.quarantaine = TableauPagine(t('Quarantaine locale'), ('Fichier', 'Lot'))
        vue.quarantaine.vue.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        vue.restaurer = QPushButton(t('Restaurer le fichier'))
        vue.restaurer.clicked.connect(self.restaurer_nettoyage)
        vue.quarantaine.actions.addWidget(vue.restaurer)
        vue.quarantaine.actions.addStretch()
        vue.quarantaine.vue.selectionModel().selectionChanged.connect(self.actualiser_commandes)
        page.addWidget(vue.quarantaine)
        vue.quarantaine.hide()

    def _protection(self):
        page = self.page('protection')
        page.addWidget(encart_avertissement(t('Grands principes'),
            t('Cette fonctionnalité est en cours de préparation. La production du fichier de protection '
            'est désactivée dans l’attente de sa réalisation. '
            'Aucune protection ni commande SSH n’est appliquée automatiquement.')))
        carte = self.carte(page, t('Protection du site'))
        self.site_protection = liste_deroulante()
        self.site_protection.setAccessibleName(t('Site de la protection'))
        carte.addWidget(self.site_protection)
        self.bouton_protection = QPushButton(t('Produire le fichier de protection'))
        self.bouton_protection.setObjectName('principal')
        self.bouton_protection.setEnabled(False)
        self.bouton_protection.setToolTip(t('Fonctionnalité en cours de préparation.'))
        self.bouton_protection.clicked.connect(self.produire_fichier_protection)
        self.site_protection.currentIndexChanged.connect(lambda *_: self.actualiser_actions())
        carte.addWidget(self.bouton_protection, alignment=Qt.AlignmentFlag.AlignLeft)
        page.addStretch()

    def produire_fichier_protection(self):
        # Point d'entrée maintenu sans production jusqu'au futur chantier Protection.
        return

    def _scan_bdd(self):
        page = self.page('scan_bdd')
        page.addWidget(encart_avertissement(t('Grands principes'),
            t('Le scan lit votre base de données sans jamais la modifier.\n'
            'Il est abandonné si une requête dure plus de 45 secondes.\n'
            'La recherche de contenus suspects lit le contenu des tables cochées, sans rien modifier. Un contenu suspect n’est pas forcément une infection.\n'
            'Elle lit aussi le code enregistré dans la base, comme les déclencheurs, sans jamais l’exécuter.\n'
            'Les extraits sont enregistrés dans un fichier Excel sur votre ordinateur. Ils peuvent contenir des données personnelles\u00a0: '
            'vérifiez-les avant de partager ce fichier.')))
        carte = self.carte(page, t('Lancer un scan BDD'))
        carte.addWidget(texte(t('Site'), 'champ'))
        self.site_bdd = liste_deroulante()
        self.site_bdd.setAccessibleName(t('Site du scan BDD'))
        self.site_bdd.currentIndexChanged.connect(self.actualiser_bases_scan)
        carte.addWidget(self.site_bdd)
        carte.addWidget(texte(t('Base de données'), 'champ'))
        self.base_bdd = liste_deroulante()
        self.base_bdd.setAccessibleName(t('Base du scan BDD'))
        self.base_bdd.currentIndexChanged.connect(self.choisir_base_scan)
        carte.addWidget(self.base_bdd)
        self.aide_bdd = texte('', 'aide')
        carte.addWidget(self.aide_bdd)
        self.bouton_scan_bdd = QPushButton(t('Lancer le scan BDD'))
        self.bouton_scan_bdd.setObjectName('principal')
        self.bouton_scan_bdd.clicked.connect(self.lancer_scan_bdd)
        boutons = QHBoxLayout()
        boutons.setSpacing(12)
        boutons.addWidget(self.bouton_scan_bdd)
        self.bouton_arret_bdd = QPushButton(t('Arrêter la recherche'))
        self.bouton_arret_bdd.clicked.connect(self.arreter_recherche_bdd)
        self.bouton_arret_bdd.hide()
        boutons.addWidget(self.bouton_arret_bdd)
        boutons.addStretch()
        carte.addLayout(boutons)
        self.etat_bdd = texte(t('Aucun scan en cours.'), 'aide')
        carte.addWidget(self.etat_bdd)
        self.sortie_bdd = QPlainTextEdit()
        self.sortie_bdd.setObjectName('consoleScan')
        self.sortie_bdd.setReadOnly(True)
        self.sortie_bdd.setAccessibleName(t('Messages du scan BDD'))
        self.sortie_bdd.setPlaceholderText(t('Les messages apparaîtront ici.'))
        self.sortie_bdd.setFixedHeight(150)
        self.sortie_bdd.document().setMaximumBlockCount(3000)
        page.addWidget(self.sortie_bdd)
        self.tables_bdd = TableauPagine(t('Tables de la base'), scan_bdd.COLONNES_TABLES, cochable=True, large=True, case='Inspecter',
                                        longueur_cle=1, usage=t('Tables de la base — sélection pour la recherche'))
        self.tables_bdd.modele.change.connect(self.actualiser_action_recherche)
        self.bouton_recherche_bdd = QPushButton(t('Chercher les contenus suspects'))
        self.bouton_recherche_bdd.setObjectName('principal')
        self.bouton_recherche_bdd.clicked.connect(self.lancer_recherche_bdd)
        self.tables_bdd.actions.addWidget(self.bouton_recherche_bdd)
        self.dossier_bdd = QPushButton(t('Ouvrir le dossier des résultats'))
        self.dossier_bdd.clicked.connect(self.ouvrir_resultats_bdd)
        self.tables_bdd.actions.addWidget(self.dossier_bdd)
        self.tables_bdd.actions.addStretch()
        page.addWidget(self.tables_bdd)
        self.code_base = TableauPagine(t('Code de la base'), code_bdd.COLONNES_AFFICHEES, large=True, texte_long=True)
        page.addWidget(self.code_base)
        self.contenus_bdd = TableauPagine(t('Contenus suspects'), recherche_bdd.COLONNES_SUSPECTS, large=True, texte_long=True)
        page.addWidget(self.contenus_bdd)
        page.addStretch()

    def actualiser_bases_scan(self, *_):
        """Proposer les bases du site choisi ; une base unique est sélectionnée d'office."""
        site_id = self.site_bdd.currentData()
        bases = self.stockage.bases(site_id) if site_id is not None else []
        self.base_bdd.blockSignals(True)
        self.base_bdd.clear()
        self.base_bdd.addItem(t('Choisissez une base'), None)
        for acces in bases:
            self.base_bdd.addItem(nom_base(acces), acces['id'])
        rang = self.base_bdd.findData(self.base_choisie) if self.base_choisie is not None else -1
        self.base_bdd.setCurrentIndex(rang if rang > 0 else int(len(bases) == 1))
        self.base_bdd.blockSignals(False)
        self.choisir_base_scan()

    def choisir_base_scan(self, *_):
        self.base_choisie = self.base_bdd.currentData()
        self.actualiser_tables()
        self.actualiser_action_scan_bdd()

    def acces_choisi(self):
        site_id = self.site_bdd.currentData()
        return next((b for b in self.stockage.bases(site_id) if b['id'] == self.base_choisie), None) if site_id is not None else None

    def actualiser_tables(self):
        acces = self.acces_choisi()
        resultat = dict(lignes=[], message=t('Choisissez une base pour consulter ses tables.'), erreur=False, dossier=None)
        if acces is not None:
            try:
                resultat = scan_bdd.lire_resultats(self.site_bdd.currentData(), self.stockage.base, acces)
            except Exception as erreur:
                resultat.update(message=str(erreur), erreur=True)
        self.dossier_tables, self.tables_connues = resultat['dossier'], resultat.get('tables', {})
        # Tout est coché au départ ; un choix de l'utilisateur est gardé tant que la même base reste affichée.
        modele, affichees = self.tables_bdd.modele, (self.site_bdd.currentData(), self.base_choisie)
        decochees = {modele.cle(ligne) for ligne in modele.originales} - modele.coches if affichees == self.tables_affichees else set()
        self.tables_affichees = affichees
        if resultat.get('phrase'):
            self.tables_bdd.phrase_selection = resultat['phrase']
        self.tables_bdd.afficher(resultat)
        modele.coches = {modele.cle(ligne) for ligne in modele.originales} - decochees
        self.tables_bdd.actualiser()
        self.dossier_bdd.setEnabled(self.dossier_tables is not None)
        for tableau, lire, invitation in (
                (self.code_base, recherche_bdd.lire_code, t('Choisissez une base pour consulter son code.')),
                (self.contenus_bdd, recherche_bdd.lire_contenus, t('Choisissez une base pour consulter ses contenus suspects.'))):
            contenu = dict(lignes=[], message=invitation, erreur=False)
            if acces is not None:
                try:
                    contenu = lire(self.dossier_tables)
                except Exception as erreur:
                    contenu.update(message=str(erreur), erreur=True)
            tableau.afficher(contenu)

    def actualiser_action_scan_bdd(self):
        acces = self.acces_choisi()
        manquants = scan_bdd.acces_manquants(acces) if acces else []
        site_id = self.site_bdd.currentData()
        if site_id is not None and self.base_bdd.count() == 1:
            aide = t('Ce site n’a aucune base enregistrée. Ajoutez-en une dans la page Sites.')
        elif manquants:
            aide = t('Accès incomplets. À renseigner dans la page Sites\u00a0: {champs}', champs=', '.join(manquants))
        else:
            aide = ''
        self.aide_bdd.setText(aide)
        self.aide_bdd.setVisible(bool(aide))
        self.site_bdd.setEnabled(not self.occupe)
        self.base_bdd.setEnabled(not self.occupe and self.base_bdd.count() > 1)
        self.bouton_scan_bdd.setEnabled(not self.occupe and acces is not None and not manquants)
        self.actualiser_action_recherche()

    def actualiser_action_recherche(self):
        # Le scan et la recherche demandent les mêmes accès.
        self.bouton_recherche_bdd.setEnabled(self.bouton_scan_bdd.isEnabled() and bool(self.tables_bdd.modele.coches))

    def ouvrir_resultats_bdd(self):
        if self.dossier_tables is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.dossier_tables)))

    def lancer_scan_bdd(self):
        acces = self.acces_choisi()
        if self.occupe or acces is None or scan_bdd.acces_manquants(acces):
            return
        mot_de_passe = obtenir_mot_de_passe(self, acces)
        if mot_de_passe is None:
            return
        self.sortie_bdd.clear()
        nom = nom_base(acces)
        self.bilan_bdd = None
        thread = ScanBase(self.site_bdd.currentData(), self.stockage.base, acces, mot_de_passe, self)
        self.scan_bdd_thread = thread
        thread.annonce.connect(self.sortie_bdd.appendPlainText)
        thread.resultat.connect(self.retenir_scan_bdd)
        thread.finished.connect(self.fin_scan_bdd)
        self.suivre('etat_bdd', lambda: t('Scan en cours : {site}', site=nom))
        self.message('scan_bdd', lambda: t('Le scan démarre pour <b>{site}</b>.', site=escape(nom)), riche=True)
        self.actualiser_actions()
        thread.start()

    def retenir_scan_bdd(self, resultat):
        self.bilan_bdd = resultat

    def fin_scan_bdd(self):
        self.scan_bdd_thread.deleteLater()
        self.scan_bdd_thread = None
        bilan = self.bilan_bdd or dict(etat='echec', erreur=t('Scan interrompu.'))
        if bilan['etat'] == 'termine':
            nombre = bilan['nombre']
            self.suivre('etat_bdd', lambda: t('Scan terminé.'))
            self.message('scan_bdd', lambda: t('Le scan est terminé. {nombre} table(s) trouvée(s).', nombre=nombre))
        elif bilan['etat'] == 'abandonne':
            phrase = lambda: t('Scan abandonné\u00a0: une requête a duré plus de 45 secondes.')
            self.sortie_bdd.appendPlainText(phrase())
            self.suivre('etat_bdd', lambda: t('Scan abandonné.'))
            self.message('scan_bdd', phrase, True)
        else:
            self.sortie_bdd.appendPlainText(bilan['erreur'])
            self.suivre('etat_bdd', lambda: t('Le scan n’a pas abouti.'))
            self.message('scan_bdd', bilan['erreur'], True)
        self.actualiser_tables()
        self.actualiser_actions()

    def lancer_recherche_bdd(self):
        acces = self.acces_choisi()
        coches = {nom for nom, in self.tables_bdd.modele.coches}
        if self.occupe or acces is None or scan_bdd.acces_manquants(acces) or not coches:
            return
        site = next(s for s in self.stockage.sites() if s['id'] == self.site_bdd.currentData())
        if not site.get('domaine'):
            self.message('scan_bdd', lambda: t('Renseignez d’abord le domaine du site dans la page <b>Sites</b>. Il sert à reconnaître ses propres scripts.'),
                         True, riche=True)
            return
        mot_de_passe = obtenir_mot_de_passe(self, acces)
        if mot_de_passe is None:
            return
        self.sortie_bdd.clear()
        nom = nom_base(acces)
        self.bilan_bdd = None
        tables = [dict(table, cochee=cle in coches) for cle, table in self.tables_connues.items()]
        domaines = [site['domaine'], *(site.get('domaines_confiance') or '').split(', ')]
        thread = RechercheBase(site['id'], self.stockage.base, acces, mot_de_passe, tables, domaines, self)
        self.scan_bdd_thread = thread
        thread.annonce.connect(self.sortie_bdd.appendPlainText)
        thread.avancement.connect(self.suivre_recherche_bdd)
        thread.resultat.connect(self.retenir_scan_bdd)
        thread.finished.connect(self.fin_recherche_bdd)
        self.suivre('etat_bdd', lambda: t('Recherche en cours\u00a0: {base}', base=nom))
        self.message('scan_bdd', lambda: t('La recherche démarre pour <b>{base}</b>.', base=escape(nom)), riche=True)
        self.bouton_arret_bdd.setEnabled(True)
        self.bouton_arret_bdd.show()
        self.actualiser_actions()
        thread.start()

    def suivre_recherche_bdd(self, etat):
        if self.scan_bdd_thread is None or self.scan_bdd_thread.arret.is_set():
            return
        nombre = scan_bdd.afficher_nombre
        self.suivre('etat_bdd', lambda: t('Table {rang} / {nombre}\u00a0: {table}. {lus} enregistrement(s) lu(s), {alertes} contenu(s) suspect(s) au total.',
                                          rang=etat['rang'] + 1, nombre=etat['nombre'], table=etat['table'], lus=nombre(etat['lus']), alertes=nombre(etat['alertes'])))

    def arreter_recherche_bdd(self):
        if self.scan_bdd_thread is not None:
            self.scan_bdd_thread.arret.set()
            self.bouton_arret_bdd.setEnabled(False)
            self.suivre('etat_bdd', lambda: t('Arrêt en cours. La lecture commencée peut durer jusqu’à 45 secondes.'))

    def fin_recherche_bdd(self):
        self.scan_bdd_thread.deleteLater()
        self.scan_bdd_thread = None
        self.bouton_arret_bdd.hide()
        resultat = self.bilan_bdd or dict(etat='echec', erreur=t('Recherche interrompue.'))
        if resultat['etat'] == 'termine':
            bilan = resultat['bilan']

            def phrase():
                debut = {'': t('La recherche est terminée.'), 'arret': t('La recherche a été arrêtée.'),
                         'lente': t('La recherche s’est arrêtée\u00a0: trois tables de suite sont trop lentes à lire.'),
                         'coupee': t('La recherche s’est arrêtée\u00a0: le serveur ne répond plus.')}[bilan['fin']]
                return debut + ' ' + (recherche_bdd.phrase_bilan(bilan) if bilan['enregistree']
                                      else t('Aucune table n’a été lue. Le résultat précédent est conservé.'))
            self.sortie_bdd.appendPlainText(phrase())
            self.suivre('etat_bdd', lambda: t('Recherche incomplète.') if bilan['fin'] else t('Recherche terminée.'))
            self.message('scan_bdd', phrase, bilan['fin'] in ('lente', 'coupee'))
        else:
            phrase = (lambda: t('Recherche abandonnée\u00a0: le serveur a mis plus de 45 secondes à décrire la base.')) \
                if resultat['etat'] == 'abandonne' else (lambda: resultat['erreur'])
            self.sortie_bdd.appendPlainText(phrase())
            self.suivre('etat_bdd', lambda: t('La recherche n’a pas abouti.'))
            self.message('scan_bdd', phrase, True)
        self.actualiser_tables()
        self.actualiser_actions()

    def disposer_vue(self, vue):
        colonnes = max(1, min(3, vue.widget.width() // 290))
        for i in range(3):
            vue.grille.setColumnStretch(i, 1 if i < colonnes else 0)
        for i, cadre in enumerate(vue.cartes):
            vue.grille.addWidget(cadre, i // colonnes, i % colonnes)

    def disposer_analyses(self):
        self.disposer_vue(self.diagnostics)

    def choisir_resultat(self, vue, identifiant):
        if self.occupe:
            return
        depuis_scan = vue is self.diagnostics_scan
        if depuis_scan:
            vue = self.diagnostics
        index = vue.sites.findData(identifiant)
        if index >= 0:
            if vue.sites.currentIndex() == index:
                self.actualiser_vue(vue)
            else:
                vue.sites.setCurrentIndex(index)
            if depuis_scan:
                self.afficher('diagnostics')
            self.defilements['nettoyages' if vue is self.nettoyages else 'diagnostics'].verticalScrollBar().setValue(0)

    def actualiser_cartes(self, vue):
        while vue.grille.count():
            cadre = vue.grille.takeAt(0).widget()
            cadre.hide()
            cadre.deleteLater()
        vue.cartes.clear()
        diagnostics, erreurs = inventorier_diagnostics(self.stockage.base)
        for identifiant, nom, dossier, fichiers in diagnostics:
            cadre = CarteSelection()
            cadre.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            contenu = QVBoxLayout(cadre)
            contenu.setContentsMargins(20, 18, 20, 20)
            contenu.addWidget(texte(nom, 'section'))
            contenu.addWidget(texte(lire_date_scan(dossier), 'dateScan'))
            chemin = texte(chemin_affiche(dossier), 'aide')
            chemin.setToolTip(str(dossier))
            contenu.addWidget(chemin)
            contenu.addWidget(texte(t('{nombre} fichier(s) de résultats', nombre=len(fichiers)), 'aide'))
            contenu.addStretch()
            cadre.preparer(nom)
            cadre.setEnabled(not self.occupe)
            cadre.activee.connect(lambda cle=identifiant: self.choisir_resultat(vue, cle))
            vue.cartes.append(cadre)
        vue.widget.setVisible(bool(vue.cartes))
        vue.absence.setText('\n'.join(erreurs) if erreurs else t('Aucun diagnostic disponible.'))
        vue.absence.setVisible(bool(erreurs) or not vue.cartes)
        self.disposer_vue(vue)
        return diagnostics

    def actualiser_analyses(self, *_):
        self.actualiser_vue(self.diagnostics)

    def actualiser_vue(self, vue):
        if self.blanchiment_thread is not None or self.processus is not None:
            return
        disponibles = self.actualiser_cartes(vue)
        if vue.sites.currentData() is None and len(disponibles) == 1:
            vue.sites.blockSignals(True)
            vue.sites.setCurrentIndex(vue.sites.findData(disponibles[0][0]))
            vue.sites.blockSignals(False)
        identifiant = vue.sites.currentData()
        changement_site = identifiant != vue.identifiant
        vue.identifiant = identifiant
        if vue is self.nettoyages:
            self.actualiser_quarantaine(vue)
        vide = dict(lignes=[], message=t('Choisissez un site pour consulter son diagnostic.'), erreur=False)
        vue.gestion.afficher(vide, changement_site)
        if vue.rapport is not None:
            vue.rapport.afficher(vide, changement_site)
        vue.chemin.clear()
        vue.date.clear()
        vue.chemin.setToolTip('')
        vue.chemin.hide()
        vue.date.hide()
        if identifiant is None:
            vue.etat.setText(t('Choisissez un site pour consulter son diagnostic.'))
            return
        try:
            resultat = lire_analyses(identifiant, self.stockage.base)
        except (OSError, ValueError) as exc:
            vue.etat.setText(t('Les diagnostics de ce site ne sont pas accessibles. {erreur}', erreur=exc))
            return
        vue.chemin.setText(t('Répertoire du diagnostic : {chemin}', chemin=chemin_affiche(resultat['racine'])))
        vue.chemin.show()
        vue.date.show()
        vue.chemin.setToolTip(str(resultat['racine']))
        vue.date.setText(resultat['date_scan'])
        vue.etat.setText(t('Résultats de Scan fichiers — cochez les fichiers pour produire les commandes.') if vue.rapport is None
                         else t('Résultats de Scan fichiers — cochez les fichiers à envoyer au blanchiment.'))
        if vue is self.nettoyages and vue.fichiers_quarantaine:
            try:
                retires = fichiers_retires(identifiant, self.stockage.base, vue.fichiers_quarantaine)
                resultat['lignes'] = [ligne for ligne in resultat['lignes'] if ligne[0].replace('\\', '/') not in retires]
                if retires and not resultat['lignes'] and not resultat['erreur']:
                    resultat['message'] = t('Les fichiers de cette liste sont en quarantaine locale.')
            except (OSError, ValueError, sqlite3.Error) as exc:
                vue.etat.setText(str(exc))
        vue.gestion.afficher(resultat)
        if vue.rapport is not None:
            vue.rapport.afficher(resultat['rapport'])

    def actualiser_blanchiment(self):
        self.envoyer.setEnabled(not self.occupe
                               and bool(self.gestion.modele.selection()))

    def actualiser_quarantaine(self, vue):
        vue.lot = None
        vue.fichiers_quarantaine = []
        vue.etat_quarantaine = ''
        try:
            vue.lot = lot_en_attente(vue.identifiant, self.stockage.base)
            vue.fichiers_quarantaine = fichiers_en_quarantaine(vue.identifiant, self.stockage.base)
        except (OSError, ValueError, sqlite3.Error) as exc:
            vue.etat_quarantaine = str(exc)
        info = vue.etat_quarantaine
        if vue.lot is not None:
            nombre = len(cibles_lot(vue.lot))
            info = t('Lot {numero} · {nombre} fichier(s) · {copie}',
                     numero=vue.lot['id'], nombre=nombre, copie=vue.lot['copie'])
            if vue.lot['etat'] == 'application':
                info += '\n' + t('Reprenez les déplacements locaux interrompus.')
        vue.info_lot.setText(info)
        vue.carte_lot.setVisible(bool(vue.lot or vue.etat_quarantaine))
        fichiers = vue.fichiers_quarantaine
        vue.quarantaine.afficher(dict(lignes=fichiers, message=t('{nombre} fichier(s).', nombre=len(fichiers)), erreur=False))
        vue.quarantaine.setVisible(bool(fichiers))
        self.actualiser_commandes()

    def actualiser_commandes(self, *_):
        vue = getattr(self, 'nettoyages', None)
        if vue is not None:
            libre = not self.occupe
            attente = vue.lot is not None and vue.lot['etat'] == 'attente'
            vue.action.setEnabled(libre and vue.sites.currentData() is not None and vue.lot is None
                                  and not vue.etat_quarantaine and bool(vue.gestion.modele.selection()))
            vue.ouvrir_script.setVisible(attente)
            vue.annuler_lot.setVisible(attente)
            vue.confirmer_lot.setVisible(vue.lot is not None)
            vue.confirmer_lot.setText(t('Reprendre les déplacements locaux') if vue.lot is not None and not attente
                                     else t('Confirmer le nettoyage SSH'))
            for bouton in (vue.ouvrir_script, vue.annuler_lot, vue.confirmer_lot):
                bouton.setEnabled(libre)
            vue.restaurer.setEnabled(libre and vue.quarantaine.vue.selectionModel().hasSelection())

    def _demander_nettoyage(self, titre, contenu, action, fichiers=()):
        tableau = None
        if fichiers:
            tableau = TableauPagine(t('Fichiers du lot'), ('Fichier',))
            tableau.afficher(dict(lignes=[(nom,) for nom in fichiers], message='', erreur=False))
        dialogue = BilanCommandes(self, titre, contenu, action=action, tableau=tableau)
        dialogue.exec()
        return dialogue.valide()

    def ouvrir_script_nettoyage(self):
        lot = self.nettoyages.lot
        if lot is None:
            return
        try:
            fichier = publier_script(lot['site_id'], self.stockage.base, lot['id'])
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(fichier.parent))):
                raise OSError(t('Impossible d’ouvrir le dossier du script.'))
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.message('nettoyages', str(exc), True)

    def annuler_nettoyage(self):
        lot = self.nettoyages.lot
        if lot is None or not self._demander_nettoyage(
            t('Annuler le lot'), t('Annulez ce lot si vous n’avez pas exécuté le bloc SSH. '
            'Les fichiers de la copie locale restent à leur place.'), t('Annuler le lot'),
        ):
            return
        try:
            annuler_lot(lot['site_id'], self.stockage.base, lot['id'])
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.message('nettoyages', str(exc), True)
            return
        self.actualiser_vue(self.nettoyages)
        self.actualiser_action_scan()
        self.message('nettoyages', lambda: t('Lot annulé.'))

    def confirmer_nettoyage(self):
        vue = self.nettoyages
        lot = vue.lot
        if lot is None:
            return
        reprise = lot['etat'] == 'application'
        titre = t('Reprendre les déplacements locaux') if reprise else t('Confirmer le nettoyage SSH')
        contenu = (t('Les déplacements locaux vont reprendre pour ce lot.') if reprise else
                   t('Confirmez que vous avez exécuté le bloc SSH sur le site distant. '
                   'Les fichiers de ce lot seront déplacés dans la quarantaine locale.'))
        contenu += '\n' + t('Site : {site}\nCopie locale : {copie}', site=vue.sites.currentText(), copie=lot['copie'])
        if not self._demander_nettoyage(titre, contenu, titre, cibles_lot(lot)):
            return
        try:
            resultat = confirmer_lot(lot['site_id'], self.stockage.base, lot['id'])
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.actualiser_vue(vue)
            self.message('nettoyages', str(exc), True)
            return
        self.actualiser_vue(vue)
        self.actualiser_action_scan()
        self.message('nettoyages', lambda: '\n'.join([
            t('{nombre} fichier(s) déplacé(s) dans la quarantaine locale.', nombre=len(resultat['deplaces'])),
            *resultat['erreurs']]), bool(resultat['erreurs']))

    def restaurer_nettoyage(self):
        vue = self.nettoyages
        choix = vue.quarantaine.vue.selectionModel().selectedRows()
        if len(choix) != 1:
            return
        relatif = choix[0].data()
        numero = int(choix[0].siblingAtColumn(1).data())
        identifiant = vue.identifiant
        if not self._demander_nettoyage(t('Restaurer le fichier'),
                                       t('Remettre ce fichier à son emplacement d’origine dans la copie locale\u00a0?')
                                       + '\n' + relatif, t('Restaurer le fichier')):
            return
        try:
            restaurer_fichier(identifiant, self.stockage.base, numero, relatif)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.message('nettoyages', str(exc), True)
            return
        self.actualiser_vue(vue)
        self.message('nettoyages', lambda: t('Fichier restauré dans la copie locale.'))

    def produire_scripts(self):
        if self.occupe:
            return
        vue = self.nettoyages
        if vue.sites.currentData() is None or not vue.gestion.modele.selection():
            return
        resultat = produire_commandes(vue.sites.currentData(), self.stockage.base, vue.gestion.modele.selection())
        self.bilan_commandes = resultat
        self.actualiser_quarantaine(vue)
        self.actualiser_action_scan()
        produits, erreurs = resultat['produits'], resultat['erreurs']
        titre = t('Fichiers de commandes produits') if produits and not erreurs else t('Bilan de production des commandes')
        contenu = [t('Fichiers produits :') + '\n' + '\n'.join(p.name for p in produits)] if produits else [t('Aucun fichier produit.')]
        if erreurs:
            contenu.append(t('Erreurs ou cibles exclues :') + '\n' + '\n'.join(erreurs))
        contenu.append(t("Aucune commande n'a été exécutée."))
        dialogue = BilanCommandes(self, titre, '\n'.join(contenu), resultat['dossier'] if produits else None)
        dialogue.exec()
        if dialogue.ouverture_demandee():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(resultat['dossier'])))

    def confirmer_blanchiment(self):
        dialogue = QMessageBox(self)
        dialogue.setWindowTitle(t('Envoyer au blanchiment'))
        dialogue.setText(t(TEXTE_CONFIRMATION))
        dialogue.setTextFormat(Qt.TextFormat.PlainText)
        confirmer = dialogue.addButton(t('Envoyer au blanchiment'), QMessageBox.ButtonRole.AcceptRole)
        annuler = dialogue.addButton(t('Annuler'), QMessageBox.ButtonRole.RejectRole)
        dialogue.setDefaultButton(annuler)
        dialogue.setEscapeButton(annuler)
        dialogue.exec()
        return dialogue.clickedButton() == confirmer

    def envoyer_blanchiment(self):
        if self.occupe:
            return
        lignes = self.gestion.modele.selection()
        identifiant = self.site_analyses.currentData()
        if not lignes or identifiant is None or not self.confirmer_blanchiment():
            return
        self.bilan_blanchiment = None
        thread = CopieBlanchiment(identifiant, self.stockage.base, lignes, self)
        self.blanchiment_thread = thread
        thread.resultat.connect(self.fin_blanchiment)
        thread.finished.connect(self.terminer_blanchiment)
        self.actualiser_actions()
        self.message('diagnostics', lambda: t('Copie au blanchiment en cours…'))
        thread.start()

    def fin_blanchiment(self, resultat):
        self.bilan_blanchiment = resultat

    def terminer_blanchiment(self):
        thread = self.blanchiment_thread
        self.blanchiment_thread = None
        if thread is not None:
            thread.deleteLater()
        resultat = self.bilan_blanchiment or dict(copies=0, erreurs=[t('Copie interrompue.')])
        self.actualiser_analyses()
        self.actualiser_vue(self.nettoyages)
        self.actualiser_actions()
        erreurs = resultat['erreurs']

        def bilan():
            contenu = t("{nombre} fichier(s) envoyé(s) au blanchiment. "
                        "Vous pouvez générer un script de nettoyage ciblé dans l'onglet <b>Nettoyages</b>.",
                        nombre=resultat['copies'])
            if erreurs:
                contenu += '<br>' + t('{nombre} échec(s) :', nombre=len(erreurs)) + '<br>'
                contenu += '<br>'.join(escape(erreur).replace('\n', '<br>') for erreur in erreurs)
            return contenu

        self.message('diagnostics', bilan, bool(erreurs), riche=True)

    @property
    def page_courante(self):
        return next(nom for nom, zone in self.defilements.items() if zone is self.pages.currentWidget())

    def afficher(self, nom):
        if nom not in self.boutons_nav:
            return
        self._montrer(nom)
        if nom == 'scan_fichiers':
            self.actualiser_cartes(self.diagnostics_scan)
        if nom in ('diagnostics', 'nettoyages'):
            self.actualiser_vue(self.diagnostics if nom == 'diagnostics' else self.nettoyages)
        self.defilements[nom].verticalScrollBar().setValue(0)

    def _montrer(self, nom):
        self.pages.setCurrentWidget(self.defilements[nom])
        for page, bouton in self.boutons_nav.items():
            bouton.setChecked(page == nom)

    def message(self, nom, contenu, erreur=False, riche=False):
        # Une fonction permet de reproduire le message après un changement de langue.
        self.annonces[nom] = (contenu, erreur, riche)
        label = self.messages[nom]
        label.setTextFormat(Qt.TextFormat.RichText if riche else Qt.TextFormat.PlainText)
        label.setText(contenu() if callable(contenu) else contenu)
        label.setObjectName('erreur' if erreur else 'confirmation')
        label.fermer.setVisible(not erreur)
        label.style().unpolish(label)
        label.style().polish(label)
        label.show()
        self.defilements[nom].verticalScrollBar().setValue(0)
        QTimer.singleShot(0, self, lambda: self.defilements[nom].verticalScrollBar().setValue(0))

    def charger(self, selection=...):
        # Sans sélection explicite : défaut au premier chargement, puis
        # conservation du formulaire courant, y compris une nouvelle saisie.
        conserver_formulaire = selection is ... and self.liste_sites.count() > 0
        config = self.stockage.configuration()
        if config:
            self.zone.setText(config['zone_fantome'])
            self.blanchis.setText(config['repertoire_blanchis'])
        sites = self.stockage.sites()
        if selection is ...:
            selection = self.site_id if conserver_formulaire else max((s['id'] for s in sites), default=None)
        ancien_analyse = self.site_analyses.currentData()
        self.site_analyses.blockSignals(True)
        self.site_analyses.clear()
        self.site_analyses.addItem(t('Choisissez un site'), None)
        for site in sites:
            self.site_analyses.addItem(site['site'], site['id'])
        self.site_analyses.setCurrentIndex(max(0, self.site_analyses.findData(ancien_analyse)))
        self.site_analyses.blockSignals(False)
        ancien_nettoyage = self.nettoyages.sites.currentData()
        self.nettoyages.sites.blockSignals(True)
        self.nettoyages.sites.clear()
        self.nettoyages.sites.addItem(t('Choisissez un site'), None)
        for site in sites:
            self.nettoyages.sites.addItem(site['site'], site['id'])
        self.nettoyages.sites.setCurrentIndex(max(0, self.nettoyages.sites.findData(ancien_nettoyage)))
        self.nettoyages.sites.blockSignals(False)
        ancien_protection = self.site_protection.currentData()
        self.site_protection.blockSignals(True)
        self.site_protection.clear()
        self.site_protection.addItem(t('Choisissez un site'), None)
        for site in sites:
            self.site_protection.addItem(site['site'], site['id'])
        self.site_protection.setCurrentIndex(max(0, self.site_protection.findData(ancien_protection)))
        self.site_protection.blockSignals(False)
        ancien_bdd = self.site_bdd.currentData()
        self.site_bdd.blockSignals(True)
        self.site_bdd.clear()
        self.site_bdd.addItem(t('Choisissez un site'), None)
        for site in sites:
            self.site_bdd.addItem(site['site'], site['id'])
        self.site_bdd.setCurrentIndex(max(0, self.site_bdd.findData(ancien_bdd)))
        self.site_bdd.blockSignals(False)
        self.actualiser_bases_scan()
        self.actualiser_analyses()
        self.actualiser_vue(self.nettoyages)
        self.actualiser_cartes(self.diagnostics_scan)
        ancien = self.site_execution.currentData()
        self.liste_sites.blockSignals(True)
        self.liste_sites.clear()
        self.liste_sites.addItem(t('Nouveau site'), None)
        self.site_execution.clear()
        for site in sites:
            libelle = site['site']
            self.liste_sites.addItem(libelle, site['id'])
            self.site_execution.addItem(libelle, site['id'])
        self.liste_sites.setCurrentIndex(max(0, self.liste_sites.findData(selection)))
        self.liste_sites.blockSignals(False)
        if ancien is not None:
            self.site_execution.setCurrentIndex(max(0, self.site_execution.findData(ancien)))
        if not conserver_formulaire or self.liste_sites.currentData() != self.site_id:
            self.selection_site()
        self.actualiser_rappels(config, sites)
        self.actualiser_actions()

    def actualiser_actions(self):
        actif = self.occupe
        config = self.stockage.configuration()
        self.enregistrer_zone.setEnabled(not actif)
        self.enregistrer_site.setEnabled(not actif and config is not None)
        self.nouveau.setEnabled(not actif and config is not None)
        self.liste_sites.setEnabled(not actif)
        self.choix_langue.setEnabled(not actif)
        self.choix_langue.setToolTip(t('La langue pourra être changée à la fin de l’opération en cours.') if actif
                                     else t('Langue de l’interface'))
        self.site_execution.setEnabled(not actif)
        self.actualiser_action_scan()
        self.site_analyses.setEnabled(not actif)
        self.actualiser_resultats.setEnabled(not actif)
        self.gestion.setEnabled(not actif)
        self.nettoyages.sites.setEnabled(not actif)
        self.nettoyages.actualiser.setEnabled(not actif)
        self.nettoyages.gestion.setEnabled(not actif)
        self.site_protection.setEnabled(not actif)
        self.bouton_protection.setEnabled(False)
        self.actualiser_action_scan_bdd()
        self.bloc_bases.activer(not actif)
        for vue in (self.diagnostics_scan, self.diagnostics, self.nettoyages):
            for cadre in vue.cartes:
                cadre.setEnabled(not actif)
        for cadre in self.cartes_rappels:
            cadre.setEnabled(not actif and cadre.property('id_site') is not None)
        for bouton in self.boutons_nav.values():
            bouton.setEnabled(self.blanchiment_thread is None)
        self.actualiser_blanchiment()
        self.actualiser_commandes()

    def actualiser_action_scan(self, *_):
        actif = self.occupe
        identifiant = self.site_execution.currentData()
        motif = ''
        try:
            if lot_en_attente(identifiant, self.stockage.base):
                motif = t('Ce site a un lot en attente dans Nettoyages.')
        except sqlite3.Error as exc:
            motif = str(exc)
        self.lancer.setEnabled(not actif and identifiant is not None and not motif)
        self.lancer.setToolTip(motif)

    def selection_site(self, *_):
        self.site_id = self.liste_sites.currentData()
        self._remplir_formulaire(next((s for s in self.stockage.sites() if s['id'] == self.site_id), {}))
        self.actualiser_bases()

    def _remplir_formulaire(self, site):
        self.nom_site.setText(site.get('site') or '')
        self.dossier_site.setText(site.get('repertoire_site_pirate') or '')
        self.domaine_site.setText(site.get('domaine') or '')
        self.domaines_confiance.setText(site.get('domaines_confiance') or '')
        self.acces_ssh.remplacer({t('Oui'): 1, t('Non'): 0}, site.get('acces_ssh'))
        self.type_outil.remplacer(sorted(self.outils_connus, key=cle_nom), site.get('type'))
        self.hebergeur.remplacer(sorted(self.hebergeurs_connus, key=cle_nom), site.get('hebergeur'))
        self.actualiser_versions()
        self.actualiser_formules()
        self.version_site.remplacer(self.outils_connus.get(self.type_outil.currentData(), ()), site.get('version'))
        self.formule_site.remplacer(self.hebergeurs_connus.get(self.hebergeur.currentData(), ()), site.get('formule'))

    def actualiser_versions(self, *_):
        self.version_site.lineEdit().setPlaceholderText(
            t('Non renseignée') if self.type_outil.currentIndex() >= 0 else t('Choisir un outil'))
        self.version_site.remplacer(self.outils_connus.get(self.type_outil.currentData(), ()))

    def actualiser_formules(self, *_):
        self.formule_site.lineEdit().setPlaceholderText(
            t('Non renseignée') if self.hebergeur.currentIndex() >= 0 else t('Choisir un hébergeur'))
        self.formule_site.remplacer(self.hebergeurs_connus.get(self.hebergeur.currentData(), ()))

    def nouveau_site(self):
        self.liste_sites.setCurrentIndex(0)
        self.selection_site()
        self.nom_site.setFocus()

    def sauver_configuration(self):
        try:
            self.stockage.enregistrer_configuration(self.zone.text(), self.blanchis.text())
            self.charger()
            self.message('zone', lambda: t("Zone fantôme enregistrée. Vous pouvez configurer vos sites à analyser dans l'onglet <b>Sites</b>."), riche=True)
        except Exception as erreur:
            self.message('zone', str(erreur), True)

    def sauver_site(self):
        domaines = dict(domaine=self.domaine_site.text(), domaines_confiance=self.domaines_confiance.text()) if 'scan_bdd' in PAGES_MENU else {}
        try:
            identifiant = self.stockage.enregistrer_site(self.site_id, self.nom_site.text(), self.dossier_site.text(),
                                                       self.hebergeur.valeur(), self.acces_ssh.valeur(),
                                                       self.type_outil.valeur(), self.version_site.valeur(),
                                                       formule=self.formule_site.valeur(), **domaines)
            self.charger(identifiant)
            self.message('sites', lambda: t("Site enregistré. Il est disponible dans l'onglet <b>Scan fichiers</b>."), riche=True)
        except Exception as erreur:
            self.message('sites', str(erreur), True)

    def lancer_scan(self):
        if self.occupe:
            return
        identifiant = self.site_execution.currentData()
        if identifiant is None:
            self.message('scan_fichiers', lambda: t('Sélectionnez un site enregistré.'), True)
            return
        try:
            if lot_en_attente(identifiant, self.stockage.base):
                raise ValueError(t('Ce site a un lot en attente dans Nettoyages.'))
            configuration = self.stockage.verifier_scan(identifiant)
            dossier = self.stockage.base.parent / 'journaux'
            dossier.mkdir(exist_ok=True)
            self.journal = dossier / (datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '-site-' + str(identifiant) + '.log')
            self.journal.touch(exist_ok=False)
            self.position_journal = 0
            self.decodeur.reset()
            self.sortie.clear()
            from modules import sp_scan
            resultats, journal = str(sp_scan.cheminAnalyse), str(self.journal)
            self.suivre('resultats', lambda: t('Répertoire des résultats : {chemin}', chemin=chemin_affiche(resultats)), resultats)
            self.suivre('emplacement', lambda: t('Journal complet : {chemin}', chemin=chemin_affiche(journal)), journal)
            arguments = ['--executer-scan', str(identifiant), '--journal', str(self.journal)]
            if not getattr(sys, 'frozen', False):
                arguments = ['-B', '-u', str(Path(__file__).parent / 'lanceur.py'), *arguments]
            self.processus = QProcess(self)
            self.processus.setProgram(sys.executable)
            self.processus.setArguments(arguments)
            self.processus.setWorkingDirectory(str(self.stockage.base.parent))
            self.processus.finished.connect(self.fin_scan)
            self.processus.errorOccurred.connect(self.erreur_processus)
            vide = dict(lignes=[], message=t('Scan en cours. Les résultats seront actualisés à la fin du scan.'), erreur=False)
            self.gestion.afficher(vide)
            self.rapport.afficher(vide)
            self.nettoyages.gestion.afficher(vide)
            self.suivre('etat', lambda: t('Scan en cours : {site}', site=configuration.site))
            self.message('scan_fichiers', lambda: t('Le scan démarre pour <b>{site}</b>.', site=escape(configuration.site)), riche=True)
            self.actualiser_actions()
            self.minuterie.start()
            self.processus.start()
        except Exception as erreur:
            self.message('scan_fichiers', str(erreur), True)

    def lire_journal(self, final=False):
        if self.journal is None:
            return
        try:
            with self.journal.open('rb') as fichier:
                fichier.seek(self.position_journal)
                donnees = fichier.read(256 * 1024) if not final else fichier.read()
                self.position_journal = fichier.tell()
            contenu = self.decodeur.decode(donnees, final=final)
            if contenu:
                # Retire les séquences de couleur ANSI du moteur pour le journal Qt.
                import re
                contenu = re.sub(r'\x1b\[[0-9;]*m', '', contenu)
                suivre = self.sortie.verticalScrollBar().value() >= self.sortie.verticalScrollBar().maximum() - 5
                curseur = QTextCursor(self.sortie.document())
                curseur.movePosition(QTextCursor.MoveOperation.End)
                curseur.insertText(contenu)
                if suivre:
                    self.sortie.verticalScrollBar().setValue(self.sortie.verticalScrollBar().maximum())
        except OSError as erreur:
            detail = str(erreur)
            self.suivre('emplacement', lambda: t('Lecture du journal impossible\u00a0: {erreur}', erreur=detail))

    def erreur_processus(self, erreur):
        if erreur == QProcess.ProcessError.FailedToStart:
            detail = self.processus.errorString()
            self.fin_scan(-1, QProcess.ExitStatus.CrashExit)
            self.message('scan_fichiers', lambda: t('Impossible de démarrer le scan : {erreur}', erreur=detail), True)

    def fin_scan(self, code, statut):
        self.minuterie.stop()
        self.lire_journal(final=True)
        processus = self.processus
        self.processus = None
        if processus is not None:
            processus.deleteLater()
        reussi = code == 0 and statut == QProcess.ExitStatus.NormalExit
        self.suivre('etat', lambda: t('Scan terminé.') if reussi else
                    t('Scan interrompu ou en erreur (code {code}).', code=code))
        self.message('scan_fichiers', lambda: t("Le scan est terminé. Gérez les fichiers suspects dans l'onglet <b>Diagnostics</b>.") if reussi
                     else t('Le scan n’a pas terminé correctement. Consultez les messages et le journal.'),
                     not reussi, riche=reussi)
        self.actualiser_actions()

        self.actualiser_analyses()
        self.actualiser_vue(self.nettoyages)
        self.actualiser_cartes(self.diagnostics_scan)

    def closeEvent(self, evenement):
        if self.blanchiment_thread is not None:
            QMessageBox.information(self, t('Blanchiment en cours'),
                t('Attendez la fin de la copie avant de fermer l’interface.'))
            evenement.ignore()
        elif self.processus is not None or self.scan_bdd_thread is not None:
            QMessageBox.information(self, t('Scan en cours'),
                t('Attendez la fin du scan avant de fermer l’interface.'))
            evenement.ignore()
        else:
            # Un essai de connexion se termine toujours en quelques secondes.
            for essai in list(self.essais):
                essai.wait()
            evenement.accept()
