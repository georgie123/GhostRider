"""Bases de données d'un site : saisie des accès, essai de connexion et retrait."""
from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from interface.acces_site import serveur_local
from interface.base_connaissance import cle_nom
from interface.composants import liste_deroulante, texte
from interface.langues import t
from interface.listes_recherche import ListeRecherche
from interface.scan_bdd import TYPES_BASE, acces_manquants, tester_connexion
from interface.secrets_windows import chiffrer, dechiffrer


class EssaiConnexion(QThread):
    """Essai en arrière-plan ; le mot de passe reste en mémoire et n'apparaît dans aucun message."""
    termine = Signal(str, bool)

    def __init__(self, acces, mot_de_passe, parent):
        super().__init__(parent)
        self.acces, self.mot_de_passe = acces, mot_de_passe

    def run(self):
        chiffree, echec = False, ''
        try:
            chiffree = tester_connexion(self.acces, self.mot_de_passe)
        except Exception as erreur:
            echec = str(erreur)
        self.mot_de_passe = None
        self.termine.emit(echec, chiffree)


def nom_base(acces):
    return acces.get('nom_affiche') or acces.get('nom_base') or t('Base sans nom')


def nom_outil(acces, outil_site):
    outil = acces.get('outil') or (outil_site if outil_site != 'Inconnu' else None)
    if outil is None:
        return t('Outil : non renseigné')
    return t('Outil : {valeur}', valeur=outil) if acces.get('outil') else t('Outil : {valeur} (celui du site)', valeur=outil)


class DemandeMotDePasse(QDialog):
    def __init__(self, parent, acces, illisible=False):
        super().__init__(parent)
        self.setWindowTitle(t('Mot de passe'))
        self.setMinimumWidth(480)
        self.setMaximumWidth(620)
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(24, 20, 24, 20)
        disposition.setSpacing(12)
        disposition.addWidget(texte(t('Mot de passe de l’utilisateur {utilisateur} pour la base {base}. Il ne sera pas enregistré.',
                                      utilisateur=acces.get('utilisateur'), base=nom_base(acces))))
        if illisible:
            disposition.addWidget(texte(t('Le mot de passe enregistré n’est pas lisible dans cette session Windows. '
                                          'Vous pouvez l’enregistrer de nouveau dans la configuration du site.')))
        self.champ = QLineEdit()
        self.champ.setEchoMode(QLineEdit.EchoMode.Password)
        self.champ.setAccessibleName(t('Mot de passe'))
        disposition.addWidget(self.champ)
        ligne = QHBoxLayout()
        ligne.setSpacing(12)
        ligne.addStretch()
        annuler, valider = QPushButton(t('Annuler')), QPushButton(t('Continuer'))
        annuler.setAutoDefault(False)
        annuler.clicked.connect(self.reject)
        valider.setObjectName('principal')
        valider.setDefault(True)
        valider.clicked.connect(self.accept)
        ligne.addWidget(annuler)
        ligne.addWidget(valider)
        disposition.addLayout(ligne)


def obtenir_mot_de_passe(parent, acces):
    """Mot de passe enregistré, sinon demandé ; None si l'utilisateur annule."""
    if acces.get('mot_de_passe_chiffre'):
        mot_de_passe = dechiffrer(acces['mot_de_passe_chiffre'])
        if mot_de_passe is not None:
            return mot_de_passe
    dialogue = DemandeMotDePasse(parent, acces, bool(acces.get('mot_de_passe_chiffre')))
    accepte = dialogue.exec() == QDialog.DialogCode.Accepted
    return dialogue.champ.text() if accepte else None


class MessageEssai(QLabel):
    """Résultat d'un essai, vert ou rouge, sous le bouton qui l'a lancé."""
    def __init__(self):
        super().__init__()
        # Encadré dès le départ : Qt n'ajoute pas les marges d'un cadre apparu ensuite.
        self.setObjectName('essai')
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.hide()

    def montrer(self, contenu, etat):
        self.setText(contenu)
        self.setObjectName(etat)
        self.style().unpolish(self)
        self.style().polish(self)
        self.show()

    def conclure(self, echec, chiffree):
        self.montrer(echec or (t('Connexion réussie et chiffrée. Aucune table n’a été lue.') if chiffree
                               else t('Connexion réussie, mais non chiffrée car le serveur ne le permet pas. Aucune table n’a été lue.')),
                     'erreur' if echec else 'confirmation')


class FenetreBase(QDialog):
    def __init__(self, parent, acces, outil_site, outils, essayer, lire_acces=None):
        super().__init__(parent)
        self.acces, self.essayer, self.oublier = acces, essayer, False
        self.setWindowTitle(t('Modifier une base') if acces.get('id') else t('Ajouter une base'))
        self.setMinimumWidth(700)
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(24, 20, 24, 20)
        disposition.setSpacing(12)
        disposition.addWidget(texte(t('Aucun champ n’est obligatoire pour enregistrer.'), 'aide'))
        grille = QGridLayout()
        grille.setHorizontalSpacing(24)
        grille.setVerticalSpacing(4)
        for colonne in (0, 1):
            grille.setColumnStretch(colonne, 1)
        disposition.addLayout(grille)

        def placer(rang, colonne, nom, champ):
            champ.setAccessibleName(nom)
            grille.addWidget(texte(nom, 'champ'), 2 * rang, colonne, Qt.AlignmentFlag.AlignBottom)
            grille.addWidget(champ, 2 * rang + 1, colonne)
            return champ

        def saisie(rang, colonne, nom, valeur=''):
            return placer(rang, colonne, nom, QLineEdit(str(valeur or '')))

        self.nom_affiche = saisie(0, 0, t('Nom affiché'), acces.get('nom_affiche'))
        du_site = t('Celui du site ({outil})', outil=outil_site) if outil_site and outil_site != 'Inconnu' else t('Celui du site')
        self.outil = ListeRecherche(t('Outil'), du_site)
        self.outil.remplacer({du_site: None, **{outil: outil for outil in sorted(outils, key=cle_nom)}}, acces.get('outil'))
        placer(0, 1, t('Outil'), self.outil)
        self.type_base = placer(1, 0, t('Type de base'), liste_deroulante())
        for cle, (libelle, _) in TYPES_BASE.items():
            self.type_base.addItem(libelle, cle)
        self.type_base.setCurrentIndex(self.type_base.findData(acces.get('type_base') or 'mysql'))
        self.nom_base = saisie(1, 1, t('Nom de la base'), acces.get('nom_base'))
        self.serveur = saisie(2, 0, t('Serveur'), acces.get('serveur'))
        self.port = saisie(2, 1, t('Port'), acces.get('port') or self.port_habituel())
        self.port.setValidator(QIntValidator(1, 65535, self))
        self.dernier_port = self.port_habituel()
        self.type_base.currentIndexChanged.connect(self.suivre_port)
        self.utilisateur = saisie(3, 0, t('Utilisateur'), acces.get('utilisateur'))
        self.mot_de_passe = saisie(3, 1, t('Mot de passe'))
        self.mot_de_passe.setEchoMode(QLineEdit.EchoMode.Password)
        self.prefixe = saisie(4, 0, t('Préfixe des tables'), acces.get('prefixe_tables'))
        self.aide = texte('', 'aide')
        grille.addWidget(self.aide, 8, 1, Qt.AlignmentFlag.AlignTop)
        self.effacer = QPushButton(t('Effacer le mot de passe enregistré'))
        self.effacer.setAutoDefault(False)
        self.effacer.clicked.connect(self.effacer_mot_de_passe)
        grille.addWidget(self.effacer, 9, 1, Qt.AlignmentFlag.AlignLeft)
        self.decrire_mot_de_passe()
        self.tester = QPushButton(t('Tester la connexion'))
        self.tester.setAutoDefault(False)
        self.tester.clicked.connect(self.lancer_essai)
        self.lire_acces = lire_acces
        self.lecture = QPushButton(t('Lire les accès du site'))
        self.lecture.setAutoDefault(False)
        self.lecture.setToolTip(t('Remplir les champs avec le fichier de configuration de la copie locale. Rien n’est enregistré sans votre accord.'))
        self.lecture.clicked.connect(self.remplir_acces)
        self.lecture.setVisible(lire_acces is not None)
        aides = QHBoxLayout()
        aides.setSpacing(12)
        aides.addWidget(self.lecture)
        aides.addWidget(self.tester)
        aides.addStretch()
        disposition.addLayout(aides)
        self.resultat = MessageEssai()
        disposition.addWidget(self.resultat)
        ligne = QHBoxLayout()
        ligne.setSpacing(12)
        ligne.addStretch()
        annuler = QPushButton(t('Annuler'))
        annuler.setAutoDefault(False)
        annuler.clicked.connect(self.reject)
        self.enregistrer = QPushButton(t('Enregistrer la base'))
        self.enregistrer.setObjectName('principal')
        self.enregistrer.setDefault(True)
        self.enregistrer.clicked.connect(self.accept)
        ligne.addWidget(annuler)
        ligne.addWidget(self.enregistrer)
        disposition.addLayout(ligne)
        for champ in (self.nom_base, self.serveur, self.utilisateur):
            champ.textChanged.connect(self.actualiser)
        self.en_cours = False
        self.actualiser()

    def remplir_acces(self):
        try:
            lus = self.lire_acces()
        except (OSError, ValueError) as erreur:
            self.resultat.montrer(str(erreur), 'erreur')
            return
        if 'type_base' in lus:
            self.type_base.setCurrentIndex(self.type_base.findData(lus['type_base']))
        self.port.setText(str(lus.get('port') or self.port_habituel()))
        for cle, champ in (('nom_base', self.nom_base), ('serveur', self.serveur), ('utilisateur', self.utilisateur),
                           ('mot_de_passe', self.mot_de_passe), ('prefixe_tables', self.prefixe)):
            if cle in lus:
                champ.setText(lus[cle])
        phrase = t('Accès lus dans la copie du site. Vérifiez-les, puis enregistrez la base.')
        if serveur_local(lus.get('serveur', '')):
            phrase += '\n' + t('Le serveur {serveur} n’est joignable que depuis l’hébergement. Remplacez-le par l’adresse externe donnée par votre hébergeur.',
                               serveur=lus['serveur'])
        self.resultat.montrer(phrase, 'essai')

    def port_habituel(self):
        return TYPES_BASE[self.type_base.currentData()][1]

    def suivre_port(self, *_):
        # Un port saisi par l'utilisateur est conservé.
        if self.port.text() in ('', str(self.dernier_port)):
            self.port.setText(str(self.port_habituel()))
        self.dernier_port = self.port_habituel()

    def enregistre(self):
        return bool(self.acces.get('mot_de_passe_chiffre')) and not self.oublier

    def decrire_mot_de_passe(self):
        self.effacer.setVisible(self.enregistre())
        self.mot_de_passe.setPlaceholderText(t('Enregistré') if self.enregistre() else '')
        self.aide.setText(t('Laissez vide pour conserver le mot de passe enregistré.') if self.enregistre()
                          else t('Chiffré par Windows. Vide\u00a0: demandé à chaque scan.'))

    def effacer_mot_de_passe(self):
        self.oublier = True
        self.mot_de_passe.clear()
        self.decrire_mot_de_passe()

    def valeurs(self):
        return dict(id=self.acces.get('id'), nom_affiche=self.nom_affiche.text(), outil=self.outil.valeur(),
                    type_base=self.type_base.currentData(), serveur=self.serveur.text().strip(),
                    port=int(self.port.text()) if self.port.text() else None, nom_base=self.nom_base.text().strip(),
                    utilisateur=self.utilisateur.text().strip(), prefixe_tables=self.prefixe.text())

    def a_enregistrer(self):
        """Accès saisis ; le mot de passe est chiffré ici et n'est cité que s'il change."""
        valeurs = self.valeurs()
        if self.mot_de_passe.text():
            valeurs['mot_de_passe_chiffre'] = chiffrer(self.mot_de_passe.text())
        elif self.oublier:
            valeurs['mot_de_passe_chiffre'] = None
        return valeurs

    def actualiser(self, *_):
        self.tester.setEnabled(not self.en_cours and not acces_manquants(self.valeurs()))

    def lancer_essai(self):
        acces, mot_de_passe = self.valeurs(), self.mot_de_passe.text()
        if not mot_de_passe:
            conserve = self.acces['mot_de_passe_chiffre'] if self.enregistre() else None
            mot_de_passe = obtenir_mot_de_passe(self, {**acces, 'mot_de_passe_chiffre': conserve})
            if mot_de_passe is None:
                return
        self.en_cours = True
        self.actualiser()
        self.resultat.montrer(t('Essai de connexion en cours…'), 'essai')
        self.essayer(acces, mot_de_passe, self.fin_essai)

    def fin_essai(self, echec, chiffree):
        self.en_cours = False
        self.resultat.conclure(echec, chiffree)
        self.actualiser()


class BlocBases(QWidget):
    """Bases enregistrées d'un site, avec leurs actions."""
    ajouter, modifier, retirer = Signal(), Signal(object), Signal(object)

    def __init__(self, essayer):
        super().__init__()
        self.essayer, self.bases, self.boutons = essayer, [], []
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(10)
        self.aide = texte('', 'aide')
        disposition.addWidget(self.aide)
        self.cartes = QVBoxLayout()
        self.cartes.setSpacing(10)
        disposition.addLayout(self.cartes)
        self.nouvelle = QPushButton(t('Ajouter une base'))
        self.nouvelle.clicked.connect(lambda: self.ajouter.emit())
        disposition.addWidget(self.nouvelle, alignment=Qt.AlignmentFlag.AlignLeft)

    def remplir(self, site_id, bases, outil_site):
        while self.cartes.count():
            ancienne = self.cartes.takeAt(0).widget()
            ancienne.hide()
            ancienne.deleteLater()
        self.bases, self.boutons, self.site_id = bases, [], site_id
        self.aide.setText(t('Facultatif. Un site peut avoir plusieurs bases.') if site_id is not None
                          else t('Enregistrez d’abord le site pour lui ajouter des bases.'))
        for acces in bases:
            self.cartes.addWidget(self._carte(acces, outil_site))

    def _carte(self, acces, outil_site):
        cadre = QFrame()
        cadre.setObjectName('carteBase')
        disposition = QVBoxLayout(cadre)
        disposition.setContentsMargins(16, 12, 16, 14)
        disposition.setSpacing(4)
        nom = nom_base(acces)
        disposition.addWidget(texte(nom, 'nomBase'))
        disposition.addWidget(texte(nom_outil(acces, outil_site) + ' · ' + TYPES_BASE[acces['type_base']][0], 'aide'))
        manquants = acces_manquants(acces)
        disposition.addWidget(texte(t('À compléter avant un scan BDD\u00a0: {champs}', champs=', '.join(manquants)) if manquants
                                    else t('{base} sur {serveur}', base=acces['nom_base'], serveur=acces['serveur']), 'aide'))
        actions = QHBoxLayout()
        actions.setSpacing(8)
        tester, modifier, retirer = QPushButton(t('Tester la connexion')), QPushButton(t('Modifier')), QPushButton(t('Retirer'))
        for bouton, phrase in ((tester, t('{base} — tester la connexion', base=nom)), (modifier, t('{base} — modifier', base=nom)),
                               (retirer, t('{base} — retirer', base=nom))):
            bouton.setAccessibleName(phrase)
            actions.addWidget(bouton)
        actions.addStretch()
        disposition.addSpacing(4)
        disposition.addLayout(actions)
        resultat = MessageEssai()
        disposition.addWidget(resultat)
        tester.setProperty('incomplet', bool(manquants))
        tester.setEnabled(not manquants)
        tester.clicked.connect(lambda: self._tester(acces, tester, resultat))
        modifier.clicked.connect(lambda: self.modifier.emit(acces))
        retirer.clicked.connect(lambda: self.retirer.emit(acces))
        self.boutons += [tester, modifier, retirer]
        return cadre

    def _tester(self, acces, bouton, resultat):
        mot_de_passe = obtenir_mot_de_passe(self, acces)
        if mot_de_passe is None:
            return
        bouton.setEnabled(False)
        resultat.montrer(t('Essai de connexion en cours…'), 'essai')

        def conclure(echec, chiffree):
            bouton.setEnabled(True)
            resultat.conclure(echec, chiffree)
        self.essayer(acces, mot_de_passe, conclure)

    def activer(self, actif):
        self.nouvelle.setEnabled(actif and self.site_id is not None)
        for bouton in self.boutons:
            bouton.setEnabled(actif and not bouton.property('incomplet'))
