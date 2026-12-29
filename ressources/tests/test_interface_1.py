"""Prépare le dossier de test distant, puis envoie le dossier local avec FileZilla.

Dépendances : python -m pip install pywinauto pywin32 termcolor
Langue de GhostRider : --langue fr ou --langue en. Sans cette option, le test la demande.
"""

import argparse
from contextlib import closing, contextmanager
from pathlib import Path
import hashlib
import json
import os
import shlex
import sqlite3
import csv
import ctypes
from ctypes import wintypes
import re
import runpy
import stat
import struct
import subprocess
import time
import unicodedata
import winreg
from xml.etree import ElementTree
import zipfile
import zlib

try:
    from termcolor import colored
except ImportError:
    raise SystemExit(
        "Installez les couleurs avec : python -m pip install termcolor"
    ) from None


# Valeurs du poste, lues au lancement dans la configuration locale ignorée par Git.
CONFIGURATION = Path(__file__).with_name("test_interface_1_Config.py")
MODELE_CONFIGURATION = Path(__file__).with_name("test_interface_1_Config_Modele.py")
# Contenus que la recherche de Scan BDD doit trouver, dans un fichier local ignoré par Git.
CONTENUS_ATTENDUS = Path(__file__).with_name("contenus_suspects_attendus.json")
FILEZILLA = None
SITE = None
REPERTOIRE_LOCAL = None
BASE_SCAN_BDD = ""
# Cibles volontairement non configurables : seul /sites/_Site de test peut être supprimé ou remplacé.
REPERTOIRE_DISTANT = "/sites"
REPERTOIRE_A_SELECTIONNER = "_Site de test"
REPERTOIRE_DIAGNOSTICS = "_Site de test - Diagnostics"
FICHIERS_A_BLANCHIR = (
    "language/fr-FR/common_helper.php",
    "templates/system/SurveyIndex.php",
    "tmp/_statistics_view_scripts.php",
)
FICHIERS_A_NETTOYER = ("66dbb0975findex.php", "media/plg_editors_tinymce/js/btEFq.php")
DELAI_FIN_SCAN = 30 * 60
DELAI_SCAN_BDD = 5 * 60
DELAI_RECHERCHE_BDD = 30 * 60
DELAI_SUPPRESSION = 5 * 60
INTERVALLE_SUPPRESSION = 5
DELAI_TRANSFERT = 12 * 60 * 60
INTERVALLE_TRANSFERT = 2
ECHECS_TRANSFERT_TOLERES = 5
NOMS_EXECUTABLES = ("GhostRider.exe", "GhostRider-Dev.exe")


def trouver_executable(projet):
    """Donne l’exécutable du projet testé, toujours pris dans le dossier GhostRider.

    Toutes les fabrications y sont rangées, y compris celle de la copie de travail voisine GhostRider-Dev.
    L’autre édition n’est jamais prise à la place : le test porterait sur la mauvaise version.
    """
    principal = projet.with_name("GhostRider")
    dossier = principal if principal.is_dir() else projet
    nom = NOMS_EXECUTABLES[1] if projet.name.casefold() == "ghostrider-dev" else NOMS_EXECUTABLES[0]
    return dossier / "interface" / "dist" / nom


EXECUTABLE_GHOSTRIDER = trouver_executable(Path(__file__).resolve().parents[2])
LANGUES = {"fr": "français", "en": "anglais"}
LANGUE = "fr"
TRADUCTIONS = {}
# Textes de GhostRider recherchés par le test. Le texte français sert de clé de traduction.
LIBELLES = (
    "Zone fantôme", "Enregistrer la zone fantôme", "Sites", "Site à modifier", "Enregistrer la configuration",
    "Scan fichiers", "Site à analyser", "Lancer le scan", "Scan en cours : {site}", "Scan terminé.",
    "Le scan est terminé. Gérez les fichiers suspects dans l'onglet <b>Diagnostics</b>.",
    "Scan interrompu ou en erreur (code {code}).", "Impossible de démarrer le scan : {erreur}",
    "Le scan n’a pas terminé correctement. Consultez les messages et le journal.", "Journal complet : {chemin}",
    "Diagnostics", "Site des diagnostics", "Gestion des fichiers suspects", "{titre} — sélection pour blanchiment",
    "{total} ligne(s) - {selection} sélectionnée(s) pour blanchiment.", "Envoyer au blanchiment",
    "{nombre} fichier(s) envoyé(s) au blanchiment. Vous pouvez générer un script de nettoyage ciblé dans l'onglet "
    "<b>Nettoyages</b>.",
    "Nettoyages", "Site des nettoyages", "Gestion des fichiers infectieux — sélection pour nettoyage",
    "Produire le script de nettoyage", "Fichiers de commandes produits", "Fermer", "CONFIRMER",
    "Confirmer le nettoyage SSH", "Quarantaine locale", "{titre} — lecture seule", "Restaurer le fichier",
)
# Textes de la page Scan BDD, présente seulement dans GhostRider-Dev.
AVANCEMENT_RECHERCHE = (
    "Table {rang} / {nombre}\u00a0: {table}. {lus} enregistrement(s) lu(s), {alertes} contenu(s) suspect(s) au total."
)
LIBELLES_SCAN_BDD = (
    "Scan BDD (en test)", "Site du scan BDD", "Base du scan BDD", "Lister les tables", "Actualiser la liste",
    "{nombre} table(s) trouvée(s). Aucun contenu suspect n’a encore été cherché\u00a0: passez à l’étape 2.", "Scan abandonné.", "Le scan n’a pas abouti.",
    "Chercher les contenus suspects", "Recherche terminée.", "Recherche incomplète.", "La recherche n’a pas abouti.",
    "Contenus suspects", AVANCEMENT_RECHERCHE,
    "Le scan est terminé. Gérez les fichiers suspects dans l’onglet <b>Diagnostics</b>, puis cherchez les contenus suspects "
    "de la base de données dans l’onglet <b>Scan BDD (en test)</b>.",
    "Le scan est terminé. Gérez les fichiers suspects dans l’onglet <b>Diagnostics</b>. "
    "Pour vérifier aussi sa base de données, enregistrez ses accès dans l’onglet <b>Sites</b>.",
)
ECRAN_AUTOMATISATION = None
APPLICATION_AUTOMATISATION = None
HANDLE_PRINCIPAL_FILEZILLA = None


def afficher(message, couleur="cyan"):
    """Affiche immédiatement une étape dans la console."""
    print(colored(message, couleur), end="\n\n", flush=True)


def charger_configuration():
    """Lit les valeurs du poste et refuse une configuration absente, incomplète ou non personnalisée."""
    global FILEZILLA, SITE, REPERTOIRE_LOCAL, BASE_SCAN_BDD
    if not CONFIGURATION.is_file():
        raise RuntimeError(f"Configuration absente. Copiez {MODELE_CONFIGURATION.name} sous le nom "
                           f"{CONFIGURATION.name}, puis renseignez les valeurs de votre poste de test.")
    valeurs = runpy.run_path(str(CONFIGURATION))
    modele = runpy.run_path(str(MODELE_CONFIGURATION)) if MODELE_CONFIGURATION.is_file() else {}
    for nom in ("SITE_FILEZILLA", "ZONE_FANTOME", "FILEZILLA"):
        valeur = valeurs.get(nom)
        if not isinstance(valeur, str) or not valeur.strip():
            raise ValueError(f"Configuration incomplète : renseignez {nom} dans {CONFIGURATION.name}.")
        if nom != "FILEZILLA" and valeur == modele.get(nom):
            raise ValueError(f"Configuration non personnalisée : {nom} a encore la valeur du modèle.")
    site = valeurs["SITE_FILEZILLA"].strip()
    # Le site est reconnu par sa présence dans le titre de FileZilla : un nom trop vague serait toujours reconnu.
    if len(site) < 4 or site.casefold() in "filezilla" or any(caractere in site for caractere in "/\\"):
        raise ValueError("SITE_FILEZILLA doit être le nom exact du site, d’au moins quatre caractères, sans « / » ni « \\ ».")
    zone = Path(valeurs["ZONE_FANTOME"].strip())
    if not zone.is_absolute() or ".." in zone.parts or zone == Path(zone.anchor) or not zone.is_dir():
        raise ValueError("ZONE_FANTOME doit être le chemin absolu d’un dossier existant, autre que la racine d’un disque.")
    base = valeurs.get("BASE_SCAN_BDD", "")
    if not isinstance(base, str):
        raise ValueError("BASE_SCAN_BDD doit être le nom de la base affiché dans GhostRider, ou rester vide.")
    FILEZILLA, SITE, REPERTOIRE_LOCAL, BASE_SCAN_BDD = Path(valeurs["FILEZILLA"].strip()), site, zone, base.strip()


def page_scan_bdd_presente():
    """La page Scan BDD n’existe que dans l’édition de développement."""
    return EXECUTABLE_GHOSTRIDER.name == NOMS_EXECUTABLES[1]


def scan_bdd_prevu():
    return page_scan_bdd_presente() and bool(BASE_SCAN_BDD)


def lire_traductions_executable(executable):
    """Lit les textes anglais contenus dans l’exécutable testé, qui peuvent différer des sources.

    GhostRider est un fichier unique PyInstaller : une table, placée à la fin, donne la position de chaque ressource.
    Renvoie None si l’exécutable ne contient pas l’anglais.
    """
    contenu = executable.read_bytes()
    pied = contenu.rfind(b"MEI\014\013\012\013\016")
    if pied < 0:
        raise RuntimeError(f"Contenu de {executable.name} illisible : les libellés anglais ne peuvent pas être vérifiés.")
    longueur, table, taille = struct.unpack("!III", contenu[pied + 8:pied + 20])
    debut = pied + 88 - longueur
    position, fin = debut + table, debut + table + taille
    while position < fin:
        entree, depart, stockee, _, compresse, _ = struct.unpack("!IIIIBc", contenu[position:position + 18])
        nom = contenu[position + 18:position + entree].rstrip(b"\0").decode("utf-8")
        if nom.replace("\\", "/") == "interface/ressources/langues/en.json":
            donnees = contenu[debut + depart:debut + depart + stockee]
            return json.loads(zlib.decompress(donnees) if compresse else donnees)
        position += entree
    return None


def choisir_langue(langue):
    """Prépare les libellés recherchés et refuse une langue absente de l’exécutable, avant toute action."""
    global LANGUE, TRADUCTIONS
    if langue not in LANGUES:
        raise ValueError(f"Langue inconnue : {langue}. Choisissez {' ou '.join(LANGUES)}.")
    traductions = {}
    if langue == "en":
        traductions = lire_traductions_executable(EXECUTABLE_GHOSTRIDER)
        if traductions is None:
            raise RuntimeError(f"{EXECUTABLE_GHOSTRIDER.name} ne contient pas l’anglais. "
                               "Utilisez une fabrication bilingue ou lancez le test en français.")
        recherches = LIBELLES + (LIBELLES_SCAN_BDD if page_scan_bdd_presente() else ())
        absents = [texte for texte in recherches if not traductions.get(texte)]
        if absents:
            raise RuntimeError("Libellés anglais absents de l’exécutable :\n- " + "\n- ".join(absents))
    LANGUE, TRADUCTIONS = langue, traductions


def demander_langue():
    try:
        return input("Langue de GhostRider, fr ou en (Entrée pour fr) : ").strip().lower() or "fr"
    except (EOFError, KeyboardInterrupt):
        afficher("Test annulé. Aucune action n’a été effectuée.", "yellow")
        raise SystemExit(130) from None


def libelle_interface(texte, **valeurs):
    """Donne le texte affiché par GhostRider dans la langue du test, sans mise en forme."""
    if texte not in LIBELLES and texte not in LIBELLES_SCAN_BDD:
        raise KeyError(f"Libellé à déclarer dans LIBELLES ou LIBELLES_SCAN_BDD : {texte}")
    affiche = re.sub(r"</?b>", "", TRADUCTIONS.get(texte, texte))
    return affiche.format(**valeurs) if valeurs else affiche


def debut_libelle(texte):
    """Partie fixe d’un message, avant sa première valeur variable."""
    return libelle_interface(texte).split("{")[0].strip()


@contextmanager
def langue_au_demarrage():
    """Règle la langue lue par GhostRider à son ouverture, puis remet le choix de l’utilisateur."""
    preference = Path(os.environ["LOCALAPPDATA"]) / "GhostRider/interface.json"
    precedente = preference.read_bytes() if preference.is_file() else None
    try:
        preference.write_text(json.dumps({"langue": LANGUE}), encoding="utf-8")
        yield
    finally:
        if precedente is None:
            preference.unlink(missing_ok=True)
        else:
            preference.write_bytes(precedente)


def version_executable(executable):
    """Lit la version dans les propriétés Windows du fichier, par exemple 1.7 pour 1.7.0.0."""
    import win32api

    try:
        infos = win32api.GetFileVersionInfo(str(executable), "\\")
    except win32api.error:
        return "inconnue"
    haut, bas = infos["FileVersionMS"], infos["FileVersionLS"]
    numeros = [haut >> 16, haut & 0xFFFF, bas >> 16, bas & 0xFFFF]
    while len(numeros) > 2 and not numeros[-1]:
        numeros.pop()
    return ".".join(map(str, numeros))


def confirmer_lancement():
    """Affiche les cibles et attend un accord explicite avant toute action."""
    scan_bdd = ""
    if page_scan_bdd_presente():
        scan_bdd = "Scan BDD, en lecture seule : " + (BASE_SCAN_BDD or "non testé, BASE_SCAN_BDD n’est pas renseignée") + "\n"
    afficher("=== CE TEST SUPPRIME ET REMPLACE DES FICHIERS ===\n"
             f"Site FileZilla : {SITE}\n"
             f"Dossier distant supprimé puis renvoyé : {REPERTOIRE_DISTANT}/{REPERTOIRE_A_SELECTIONNER}\n"
             f"Zone fantôme : {REPERTOIRE_LOCAL}\n"
             f"Dossier local supprimé : {REPERTOIRE_DIAGNOSTICS}\n"
             "Dossier local mis à la corbeille : contenu de _Fichiers blanchis\n"
             f"Exécutable testé : {EXECUTABLE_GHOSTRIDER}\n"
             f"Version de GhostRider : {version_executable(EXECUTABLE_GHOSTRIDER)}\n"
             f"Langue de GhostRider : {LANGUES[LANGUE]}\n"
             f"{scan_bdd}"
             "GhostRider sera fermé. Ne touchez ni au clavier ni à la souris pendant les étapes automatiques.", "yellow")
    try:
        reponse = input("Tapez OUI pour lancer le test : ")
    except (EOFError, KeyboardInterrupt):
        reponse = ""
    if reponse.strip() != "OUI":
        afficher("Test annulé. Aucune action n’a été effectuée.", "yellow")
        raise SystemExit(130) from None


def ghostrider_est_ouvert():
    resultat = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True, text=True, encoding="oem", errors="replace", check=True,
    )
    actifs = {ligne[0].casefold() for ligne in csv.reader(resultat.stdout.splitlines()) if ligne}
    return tuple(nom for nom in NOMS_EXECUTABLES if nom.casefold() in actifs)


def nom_executable_processus(identifiant):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ouvrir = kernel32.OpenProcess
    ouvrir.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    ouvrir.restype = wintypes.HANDLE
    lire = kernel32.QueryFullProcessImageNameW
    lire.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                     ctypes.POINTER(wintypes.DWORD)]
    lire.restype = wintypes.BOOL
    fermer = kernel32.CloseHandle
    fermer.argtypes = [wintypes.HANDLE]
    fermer.restype = wintypes.BOOL
    handle = ouvrir(0x1000, False, identifiant)
    if not handle:
        return ""
    try:
        chemin = ctypes.create_unicode_buffer(32768)
        longueur = wintypes.DWORD(len(chemin))
        if lire(handle, 0, chemin, ctypes.byref(longueur)):
            return Path(chemin.value).name.casefold()
        return ""
    finally:
        fermer(handle)


def cliquer_controle_interface(fenetre, libelle):
    correspondances = [
        controle for controle in fenetre.descendants()
        if controle.window_text().strip() == libelle and controle.is_visible()
    ]
    boutons = [controle for controle in correspondances
               if controle.element_info.control_type == "Button"]
    candidats = boutons or correspondances
    if not candidats:
        raise RuntimeError(f"Contrôle GhostRider introuvable : {libelle}")
    candidats[0].click_input()


def lire_sans_erreur_passagere(lire):
    """Donne None si GhostRider redessine ses tableaux pendant la lecture : l’élément lu n’existe déjà plus."""
    try:
        return lire()
    except Exception as erreur:
        if isinstance(erreur, KeyError) or type(erreur).__name__ == "COMError":
            return None
        raise


def surveiller_fin_scan(fenetre):
    afficher("Surveillance du scan : attente du message « Le scan est terminé »…")
    # GhostRider-Dev propose aussi la suite du côté de la base de données : la fin du message y change.
    confirmations = {libelle_interface(texte) for texte in LIBELLES + (LIBELLES_SCAN_BDD if page_scan_bdd_presente() else ())
                     if texte.startswith("Le scan est terminé. Gérez")}
    termine = libelle_interface("Scan terminé.")
    debuts_erreurs = tuple(debut_libelle(texte) for texte in (
        "Scan interrompu ou en erreur (code {code}).", "Impossible de démarrer le scan : {erreur}",
        "Le scan n’a pas terminé correctement. Consultez les messages et le journal.",
    ))
    debut_en_cours = debut_libelle("Scan en cours : {site}")
    debut_journal = debut_libelle("Journal complet : {chemin}")
    debut = time.monotonic()
    prochaine_information = debut + 30
    demarre = False
    debut_scan = None
    while True:
        if not fenetre.exists(timeout=0):
            raise RuntimeError("GhostRider a été fermé avant la confirmation de fin du scan.")
        textes = lire_sans_erreur_passagere(lambda: {
            " ".join(controle.window_text().split()) for controle in fenetre.descendants() if controle.is_visible()}) or set()
        erreurs = [texte for texte in textes if texte.startswith(debuts_erreurs)]
        if erreurs:
            raise RuntimeError("GhostRider signale un échec du scan. " + " ".join(sorted(erreurs)))
        if confirmations & textes and termine in textes:
            afficher("Le scan est terminé. Fin confirmée dans GhostRider.", "green")
            return
        maintenant = time.monotonic()
        etat_scan = sorted(texte for texte in textes if texte.startswith(debut_en_cours))
        if etat_scan and not demarre:
            demarre, debut_scan = True, maintenant
        if debut_scan is not None and maintenant - debut_scan >= DELAI_FIN_SCAN:
            journal = next((texte for texte in textes if texte.startswith(debut_journal)), "")
            raise TimeoutError(f"Fin du scan non confirmée après {DELAI_FIN_SCAN // 60} minutes. "
                               f"{' '.join(etat_scan)} {journal}".strip())
        if not demarre and maintenant - debut >= 60:
            raise RuntimeError("Le démarrage du scan n’a pas été confirmé après une minute. "
                               "Consultez le message affiché dans la page Scan.")
        if maintenant >= prochaine_information:
            afficher(f"Attente de la fin du scan : {int(maintenant - debut)} secondes écoulées…")
            prochaine_information = maintenant + 30
        time.sleep(2)


def afficher_fichiers_suspects_visibles(fenetre):
    nom_tableau = libelle_interface("{titre} — sélection pour blanchiment",
                                    titre=libelle_interface("Gestion des fichiers suspects"))
    limite = time.monotonic() + 30
    while time.monotonic() < limite:
        tableaux = [controle for controle in fenetre.descendants()
                    if controle.window_text().strip() == nom_tableau and controle.is_visible()]
        if tableaux:
            tableau = tableaux[0]
            try:
                fichiers = []
                for ligne in range(tableau.item_count()):
                    cellule = tableau.cell(ligne, 1)
                    nom = cellule.window_text().strip()
                    if not nom:
                        nom = " ".join(texte.window_text().strip()
                                       for texte in cellule.descendants() if texte.window_text().strip())
                    fichiers.append(nom)
            except (AttributeError, IndexError, ValueError) as erreur:
                raise RuntimeError("Lecture du tableau Gestion des fichiers suspects impossible.") from erreur
            afficher(f"Gestion des fichiers suspects — {len(fichiers)} fichier(s) sur la page affichée :")
            for nom in fichiers:
                print(nom, flush=True)
            racine_site = (REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER).as_posix().rstrip("/") + "/"
            chemins = []
            for nom in fichiers:
                chemin = nom.strip().replace("\\", "/")
                if chemin.casefold().startswith(racine_site.casefold()):
                    chemin = chemin[len(racine_site):]
                chemins.append(chemin.removeprefix("./"))
            temoins = set(FICHIERS_A_BLANCHIR + FICHIERS_A_NETTOYER)
            if len(chemins) == len(temoins) and set(chemins) == temoins:
                afficher("Les cinq fichiers témoins sont présents, et eux seuls.", "green")
                return tableau, {chemin: ligne for ligne, chemin in enumerate(chemins)}
            else:
                manquants = sorted(temoins - set(chemins))
                autres = sorted(set(chemins) - temoins)
                afficher(f"Fichiers témoins non conformes. Manquants : {manquants or 'aucun'} ; "
                         f"autres lignes : {autres or 'aucune'}.", "red")
                raise SystemExit(1)
        time.sleep(0.5)
    raise RuntimeError("Le tableau Gestion des fichiers suspects est introuvable dans Diagnostics.")


def verifier_selection_blanchiment(tableau, lignes_fichiers):
    coches = set()
    for chemin, ligne in lignes_fichiers.items():
        etat = tableau.cell(ligne, 0).iface_toggle.CurrentToggleState
        if etat == 1:
            coches.add(chemin)
        elif etat != 0:
            raise RuntimeError(f"État de la case Blanchir indéterminé pour {chemin}.")
    if coches != set(FICHIERS_A_BLANCHIR):
        raise RuntimeError("Les cases cochées ne correspondent pas aux trois fichiers témoins à blanchir.")


def attendre_fin_blanchiment(fenetre):
    afficher("Attente de la fin de la copie au blanchiment…")
    modele = libelle_interface(
        "{nombre} fichier(s) envoyé(s) au blanchiment. Vous pouvez générer un script de nettoyage ciblé dans l'onglet "
        "<b>Nettoyages</b>.")
    confirmation = modele.format(nombre=len(FICHIERS_A_BLANCHIR))
    # Première phrase seule : elle est aussi affichée après une copie partielle.
    premiere_phrase = r"^\d+" + re.escape(modele.removeprefix("{nombre}").split(".")[0] + ".")
    limite = time.monotonic() + 300
    while time.monotonic() < limite:
        if not fenetre.exists(timeout=0):
            raise RuntimeError("GhostRider a été fermé pendant le blanchiment.")
        for controle in fenetre.descendants():
            texte = " ".join(controle.window_text().split())
            if controle.is_visible() and re.match(premiere_phrase, texte):
                if texte != confirmation:
                    raise RuntimeError("Blanchiment incomplet ou en erreur. " + texte)
                return
        time.sleep(0.5)
    raise RuntimeError("La fin du blanchiment n’a pas été confirmée après cinq minutes.")


def verifier_fichiers_blanchis(dossier):
    manquants = [chemin for chemin in FICHIERS_A_BLANCHIR if not (dossier / chemin).is_file()]
    if manquants:
        afficher("Blanchiment non conforme. Fichiers absents : " + ", ".join(manquants), "red")
        raise SystemExit(1)
    afficher("Les trois fichiers témoins sont présents dans _Fichiers blanchis.", "green")


def fermer_ghostrider():
    afficher("Vérification des instances de GhostRider…")
    ouverts = ghostrider_est_ouvert()
    if not ouverts:
        return
    afficher("GhostRider est ouvert. Demande de fermeture…", "yellow")
    # Sans /F, Windows demande une fermeture normale à l'application.
    for nom in ouverts:
        subprocess.run(["taskkill", "/IM", nom], capture_output=True, timeout=30)
    limite = time.monotonic() + 30
    while ghostrider_est_ouvert():
        if time.monotonic() >= limite:
            raise RuntimeError("Une instance de GhostRider est toujours ouverte. Préparation FileZilla interrompue.")
        time.sleep(0.5)
    afficher("GhostRider est fermé.", "green")


def pause():
    afficher("Pause de 2 secondes…", "yellow")
    time.sleep(2)
    assurer_ecran_automatisation()


def attendre_vue_explorateur(fenetres, repertoire, selection=None):
    from pywintypes import com_error

    limite = time.monotonic() + 30
    while time.monotonic() < limite:
        for fenetre in fenetres():
            try:
                vue = fenetre.Document
                if fenetre.Busy or Path(vue.Folder.Self.Path) != repertoire:
                    continue
                if selection is not None:
                    elements = vue.SelectedItems()
                    if elements.Count != 1 or Path(elements.Item(0).Path) != selection:
                        continue
                return fenetre
            except (AttributeError, com_error):
                # Une vue peut être en cours de chargement ou de fermeture.
                continue
        time.sleep(0.2)
    raise RuntimeError(f"L’Explorateur Windows n’est pas prêt dans {repertoire}.")


def retrouver_explorateur(handle):
    """Reprend la fenêtre par son identifiant, car sa référence COM peut expirer pendant le scan."""
    from pywintypes import com_error
    from win32com.client import Dispatch

    limite = time.monotonic() + 10
    while time.monotonic() < limite:
        for fenetre in Dispatch("Shell.Application").Windows():
            try:
                if fenetre.HWND == handle:
                    return fenetre
            except (AttributeError, com_error):
                continue
        time.sleep(0.2)
    raise RuntimeError("La fenêtre de l’Explorateur utilisée par le test a été fermée.")


def centrer_explorateur(fenetre, ecran):
    import win32con
    import win32gui

    gauche, haut, droite, bas = ecran["travail"]
    largeur = (droite - gauche) // 2
    hauteur = (bas - haut) // 2
    x = gauche + (droite - gauche - largeur) // 2
    y = haut + (bas - haut - hauteur) // 2
    handle = fenetre.HWND
    if win32gui.GetWindowPlacement(handle)[1] != win32con.SW_SHOWNORMAL:
        win32gui.ShowWindow(handle, win32con.SW_RESTORE)
    win32gui.SetWindowPos(handle, 0, x, y, largeur, hauteur,
                          win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)


def trouver_intrus_blanchis(cible, copie):
    """Renvoie les éléments de _Fichiers blanchis qui ne sont pas les trois témoins du test."""
    if not cible.exists():
        return []
    racine = cible.resolve()
    temoins = {Path(relatif) for relatif in FICHIERS_A_BLANCHIR}
    dossiers = {parent for relatif in temoins for parent in relatif.parents}
    intrus = []

    def parcourir(dossier):
        for element in sorted(dossier.iterdir()):
            relatif = element.relative_to(cible)
            if element.resolve() != racine / relatif:
                intrus.append(f"{relatif} (lien)")
            elif element.is_dir() and relatif in dossiers:
                parcourir(element)
            elif element.is_dir() or relatif not in temoins:
                intrus.append(str(relatif))
            # Un vrai fichier blanchi d’un autre site peut porter le même nom qu’un témoin.
            elif element.read_bytes() != (copie / relatif).read_bytes():
                intrus.append(f"{relatif} (contenu différent du témoin)")

    parcourir(cible)
    return intrus


def verifier_blanchis_reserves_au_test(cible, copie):
    intrus = trouver_intrus_blanchis(cible, copie)
    if intrus:
        raise RuntimeError(
            "Arrêt : _Fichiers blanchis contient autre chose que les trois témoins du test. Rien n’a été mis à la "
            "corbeille.\n- " + "\n- ".join(intrus)
            + "\nDéplacez ces éléments ailleurs si vous voulez les conserver, puis relancez le test."
        )


def mettre_fichiers_blanchis_a_la_corbeille():
    import pythoncom
    from win32com.shell import shell, shellcon

    zone = REPERTOIRE_LOCAL.resolve(strict=True)
    cible = REPERTOIRE_LOCAL / "_Fichiers blanchis"
    if cible.resolve(strict=True) != zone / "_Fichiers blanchis":
        raise ValueError("Mise à la corbeille refusée : le dossier de blanchiment pointe ailleurs.")
    chemins = list(cible.iterdir())
    if not chemins:
        afficher("Le dossier _Fichiers blanchis est déjà vide.", "green")
        return
    verifier_blanchis_reserves_au_test(cible, REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER)
    afficher(f"Mise à la corbeille de {len(chemins)} élément(s) de {cible}…", "yellow")
    pythoncom.CoInitialize()
    try:
        operation = pythoncom.CoCreateInstance(
            shell.CLSID_FileOperation, None, pythoncom.CLSCTX_INPROC_SERVER,
            shell.IID_IFileOperation,
        )
        # FOFX_RECYCLEONDELETE demande explicitement la corbeille (Windows 8 et suivants).
        operation.SetOperationFlags(shellcon.FOF_NO_UI | shellcon.FOFX_EARLYFAILURE | 0x00080000)
        for chemin in chemins:
            element = shell.SHCreateItemFromParsingName(str(chemin.absolute()), None, shell.IID_IShellItem)
            operation.DeleteItem(element, None)
        operation.PerformOperations()
        if operation.GetAnyOperationsAborted():
            raise RuntimeError("Mise à la corbeille interrompue. Vérifiez les éléments restants.")
    finally:
        pythoncom.CoUninitialize()
    if any(cible.iterdir()):
        raise RuntimeError("Des éléments restent dans _Fichiers blanchis après la mise à la corbeille.")
    afficher("Contenu mis à la corbeille. Le dossier _Fichiers blanchis est vide.", "green")


def ouvrir_zone_dans_explorateur(ecran):
    from win32com.client import Dispatch

    if not REPERTOIRE_LOCAL.is_dir():
        raise SystemExit(colored(f"Le répertoire local est introuvable : {REPERTOIRE_LOCAL}", "red"))
    cible = REPERTOIRE_LOCAL / "_Fichiers blanchis"
    shell = Dispatch("Shell.Application")
    selection = cible if cible.is_dir() else None
    if selection is None:
        afficher(f"{cible.name} est absent. Ouverture de {REPERTOIRE_LOCAL} dans l’Explorateur.")
        subprocess.Popen(["explorer.exe", str(REPERTOIRE_LOCAL)])
    else:
        afficher(f"Sélection de {cible} dans l’Explorateur Windows…")
        subprocess.Popen(f'explorer.exe /select,"{cible}"')
    fenetre = attendre_vue_explorateur(shell.Windows, REPERTOIRE_LOCAL, selection=selection)
    centrer_explorateur(fenetre, ecran)
    if selection is None:
        return fenetre
    pause()
    afficher(f"Ouverture de {cible.name}…")
    fenetre.Navigate2(str(cible))
    attendre_vue_explorateur(lambda: [fenetre], cible)
    pause()
    vue = fenetre.Document
    if Path(vue.Folder.Self.Path) != cible:
        raise RuntimeError(f"L’Explorateur a quitté {cible}.")
    elements = vue.Folder.Items()
    for element in elements:
        vue.SelectItem(element, 1)
    if vue.SelectedItems().Count != elements.Count:
        raise RuntimeError(f"La sélection du contenu de {cible} est incomplète.")
    afficher(f"{cible.name} : {elements.Count} élément(s) sélectionné(s).", "green")
    pause()
    mettre_fichiers_blanchis_a_la_corbeille()
    fenetre.Refresh()
    return fenetre


def dimensions_physiques(user32, nom_ecran):
    """Associe la sortie Windows à l'EDID du moniteur branché sur cette sortie."""
    class Peripherique(ctypes.Structure):
        _fields_ = [("taille", wintypes.DWORD), ("nom", wintypes.WCHAR * 32),
                    ("description", wintypes.WCHAR * 128), ("etat", wintypes.DWORD),
                    ("identifiant", wintypes.WCHAR * 128), ("cle", wintypes.WCHAR * 128)]

    lire = user32.EnumDisplayDevicesW
    lire.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(Peripherique), wintypes.DWORD]
    lire.restype = wintypes.BOOL
    appareil = Peripherique()
    appareil.taille = ctypes.sizeof(appareil)
    if not lire(nom_ecran, 0, ctypes.byref(appareil), 1):
        return None
    morceaux = appareil.identifiant.split("#")
    if len(morceaux) != 4 or not morceaux[0].upper().endswith("DISPLAY"):
        return None
    cle = rf"SYSTEM\CurrentControlSet\Enum\DISPLAY\{morceaux[1]}\{morceaux[2]}\Device Parameters"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle) as moniteur:
            edid, _ = winreg.QueryValueEx(moniteur, "EDID")
    except OSError:
        return None
    if len(edid) >= 128 and edid[21] and edid[22]:
        return edid[21], edid[22]
    return None


def reperer_ecrans_et_pycharm():
    """Lit les moniteurs Windows et les fenêtres PyCharm, sans les déplacer."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.SetThreadDpiAwarenessContext.argtypes = [wintypes.HANDLE]
    user32.SetThreadDpiAwarenessContext.restype = wintypes.HANDLE
    if not user32.SetThreadDpiAwarenessContext(wintypes.HANDLE(-4)):
        raise ctypes.WinError(ctypes.get_last_error())

    class InfosMoniteur(ctypes.Structure):
        _fields_ = [("taille", wintypes.DWORD), ("rectangle", wintypes.RECT),
                    ("travail", wintypes.RECT), ("drapeaux", wintypes.DWORD),
                    ("nom", wintypes.WCHAR * 32)]

    callback_ecran = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                       ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    callback_fenetre = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    signatures = (
        (user32.EnumDisplayMonitors, [wintypes.HDC, ctypes.POINTER(wintypes.RECT), callback_ecran, wintypes.LPARAM], wintypes.BOOL),
        (user32.GetMonitorInfoW, [wintypes.HANDLE, ctypes.POINTER(InfosMoniteur)], wintypes.BOOL),
        (user32.EnumWindows, [callback_fenetre, wintypes.LPARAM], wintypes.BOOL),
        (user32.IsWindowVisible, [wintypes.HWND], wintypes.BOOL),
        (user32.IsIconic, [wintypes.HWND], wintypes.BOOL),
        (user32.IsZoomed, [wintypes.HWND], wintypes.BOOL),
        (user32.GetWindowRect, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        (user32.GetWindowThreadProcessId, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
        (user32.MonitorFromWindow, [wintypes.HWND, wintypes.DWORD], wintypes.HANDLE),
        (kernel32.OpenProcess, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        (kernel32.QueryFullProcessImageNameW, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
        (kernel32.CloseHandle, [wintypes.HANDLE], wintypes.BOOL),
    )
    for fonction, arguments, resultat in signatures:
        fonction.argtypes, fonction.restype = arguments, resultat

    def rectangle(rect):
        return (rect.left, rect.top, rect.right, rect.bottom)

    ecrans, pycharm, erreurs, processus = [], [], [], {}

    @callback_ecran
    def ajouter_ecran(moniteur, contexte, zone, donnees):
        infos = InfosMoniteur()
        infos.taille = ctypes.sizeof(infos)
        if not user32.GetMonitorInfoW(moniteur, ctypes.byref(infos)):
            erreurs.append("Impossible de lire un écran Windows.")
            return False
        ecrans.append(dict(handle=moniteur, nom=infos.nom, rectangle=rectangle(infos.rectangle),
                           taille_cm=dimensions_physiques(user32, infos.nom),
                           travail=rectangle(infos.travail), principal=bool(infos.drapeaux & 1)))
        return True

    @callback_fenetre
    def ajouter_pycharm(fenetre, donnees):
        if not user32.IsWindowVisible(fenetre):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(fenetre, ctypes.byref(pid))
        if pid.value not in processus:
            nom = ""
            handle = kernel32.OpenProcess(0x1000, False, pid.value)
            if handle:
                try:
                    tampon = ctypes.create_unicode_buffer(32768)
                    taille = wintypes.DWORD(len(tampon))
                    if kernel32.QueryFullProcessImageNameW(handle, 0, tampon, ctypes.byref(taille)):
                        nom = Path(tampon.value).name.casefold()
                finally:
                    kernel32.CloseHandle(handle)
            processus[pid.value] = nom
        if processus[pid.value] not in ("pycharm.exe", "pycharm64.exe"):
            return True
        rect = wintypes.RECT()
        if not user32.GetWindowRect(fenetre, ctypes.byref(rect)):
            erreurs.append("Impossible de localiser une fenêtre PyCharm.")
            return False
        minimise = bool(user32.IsIconic(fenetre))
        pycharm.append(dict(handle=fenetre, rectangle=rectangle(rect), minimise=minimise,
                            ecran_minimise=user32.MonitorFromWindow(fenetre, 2)
                            if minimise or user32.IsZoomed(fenetre) else None))
        return True

    if not user32.EnumDisplayMonitors(None, None, ajouter_ecran, 0) or not ecrans:
        raise RuntimeError("La détection des écrans Windows a échoué.")
    if not user32.EnumWindows(ajouter_pycharm, 0) or erreurs:
        raise RuntimeError(erreurs[0] if erreurs else "La détection de PyCharm a échoué.")
    return ecrans, pycharm


def choisir_ecran_automatisation(ecrans, pycharm, precedent=None):
    """Utilise l’écran unique ou choisit un écran libre parmi plusieurs."""
    if len(ecrans) == 1:
        return ecrans[0]

    disponibles = []
    for ecran in ecrans:
        gauche, haut, droite, bas = ecran["rectangle"]
        occupe = False
        for fenetre in pycharm:
            fg, fh, fd, fb = fenetre["rectangle"]
            if fenetre["ecran_minimise"] is not None:
                occupe = fenetre["ecran_minimise"] == ecran["handle"]
            else:
                # Ignorer les quelques pixels du cadre invisible des fenêtres maximisées.
                occupe = min(droite, fd) - max(gauche, fg) > 8 and min(bas, fb) - max(haut, fh) > 8
            if occupe:
                break
        if not occupe:
            disponibles.append(ecran)
    if not disponibles:
        raise RuntimeError("Aucun écran distinct de ceux de PyCharm n'est disponible. Automatisation arrêtée.")

    def priorite(ecran):
        gauche, haut, droite, bas = ecran["travail"]
        surface = (droite - gauche) * (bas - haut)
        deja_choisi = precedent is not None and ecran["nom"] == precedent["nom"]
        largeur_cm, hauteur_cm = ecran.get("taille_cm") or (0, 0)
        return largeur_cm * hauteur_cm, surface, deja_choisi, ecran["principal"], -gauche, -haut

    return max(disponibles, key=priorite)


def reduire_pycharm(pycharm):
    a_reduire = [fenetre["handle"] for fenetre in pycharm if not fenetre["minimise"]]
    if not a_reduire:
        return

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindowAsync.restype = wintypes.BOOL
    for fonction in (user32.IsWindowVisible, user32.IsIconic):
        fonction.argtypes = [wintypes.HWND]
        fonction.restype = wintypes.BOOL

    for handle in a_reduire:
        if not user32.IsWindowVisible(handle) or user32.IsIconic(handle):
            continue
        afficher(f"Réduction de la fenêtre PyCharm (handle {handle:#x})…")
        user32.ShowWindowAsync(handle, 6)  # SW_MINIMIZE
        limite = time.monotonic() + 2
        while user32.IsWindowVisible(handle) and not user32.IsIconic(handle):
            if time.monotonic() >= limite:
                raise RuntimeError(f"Impossible de réduire la fenêtre PyCharm (handle {handle:#x}).")
            time.sleep(0.05)


def preparer_ecran_automatisation(ecrans, pycharm, precedent=None):
    ecran = choisir_ecran_automatisation(ecrans, pycharm, precedent)
    if len(ecrans) == 1:
        reduire_pycharm(pycharm)
    return ecran


def placer_fenetre_sur_ecran(fenetre, ecran):
    gauche, haut, droite, bas = ecran["travail"]
    rect = fenetre.rectangle()
    if gauche <= rect.left < rect.right <= droite and haut <= rect.top < rect.bottom <= bas:
        return
    # Le titre complet de FileZilla contient l’identifiant et le serveur FTP : ne pas l’afficher.
    titre = fenetre.window_text()
    afficher(f"Placement de {'FileZilla' if 'FileZilla' in titre else titre} sur l’écran {ecran['nom']}…")
    if fenetre.is_maximized() or fenetre.is_minimized():
        afficher("Pause de 2 secondes avant restauration de la fenêtre…", "yellow")
        time.sleep(2)
        fenetre.restore()
    afficher("Pause de 2 secondes avant déplacement de la fenêtre…", "yellow")
    time.sleep(2)
    # Windows redimensionne la fenêtre si l'échelle d'affichage du nouvel écran diffère.
    # Recentrer alors avec les dimensions obtenues après ce changement.
    for tentative in range(3):
        if tentative:
            time.sleep(0.5)
        rect = fenetre.rectangle()
        largeur = min(rect.right - rect.left, droite - gauche)
        hauteur = min(rect.bottom - rect.top, bas - haut)
        fenetre.move_window(gauche + (droite - gauche - largeur) // 2,
                            haut + (bas - haut - hauteur) // 2, largeur, hauteur)
        rect = fenetre.rectangle()
        if gauche <= rect.left < rect.right <= droite and haut <= rect.top < rect.bottom <= bas:
            return
    raise RuntimeError("La fenêtre ne tient pas sur l’écran réservé. Automatisation arrêtée.")


def maximiser_filezilla_sur_ecran(fenetre, ecran):
    def deja_maximisee_sur_ecran():
        if not fenetre.is_maximized():
            return False
        # Le cadre invisible d'une fenêtre maximisée peut déborder sur l'écran voisin.
        rect = fenetre.rectangle()
        x, y = (rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2
        gauche, haut, droite, bas = ecran["rectangle"]
        return gauche <= x < droite and haut <= y < bas

    if deja_maximisee_sur_ecran():
        return
    placer_fenetre_sur_ecran(fenetre, ecran)
    afficher(f"Agrandissement de FileZilla sur l’écran {ecran['nom']} dans deux secondes…")
    time.sleep(2)
    fenetre.maximize()
    if not deja_maximisee_sur_ecran():
        raise RuntimeError("FileZilla n’a pas pu être maximisé sur l’écran choisi.")


def maximiser_ghostrider_sur_ecran(fenetre, ecran):
    gauche, haut, droite, bas = ecran["rectangle"]
    rect = fenetre.rectangle()
    centre_x = (rect.left + rect.right) // 2
    centre_y = (rect.top + rect.bottom) // 2
    if fenetre.is_maximized() and gauche <= centre_x < droite and haut <= centre_y < bas:
        return
    placer_fenetre_sur_ecran(fenetre, ecran)
    afficher(f"Maximisation de GhostRider sur l’écran {ecran['nom']}…")
    fenetre.maximize()
    rect = fenetre.rectangle()
    centre_x = (rect.left + rect.right) // 2
    centre_y = (rect.top + rect.bottom) // 2
    if not fenetre.is_maximized() or not (gauche <= centre_x < droite and haut <= centre_y < bas):
        raise RuntimeError("GhostRider n’a pas pu être maximisé sur l’écran choisi.")


def assurer_ecran_automatisation():
    global ECRAN_AUTOMATISATION
    if ECRAN_AUTOMATISATION is None:
        return
    ecrans, pycharm = reperer_ecrans_et_pycharm()
    if APPLICATION_AUTOMATISATION is None and len(ecrans) != 1:
        return
    ECRAN_AUTOMATISATION = preparer_ecran_automatisation(ecrans, pycharm, ECRAN_AUTOMATISATION)
    if APPLICATION_AUTOMATISATION is None:
        return
    for fenetre in APPLICATION_AUTOMATISATION.windows():
        if fenetre.is_visible():
            if fenetre.handle == HANDLE_PRINCIPAL_FILEZILLA:
                maximiser_filezilla_sur_ecran(fenetre, ECRAN_AUTOMATISATION)
            else:
                placer_fenetre_sur_ecran(fenetre, ECRAN_AUTOMATISATION)


def normaliser_libelle(texte):
    texte = texte.replace("&", "").replace("’", "'")
    return " ".join(
        "".join(caractere for caractere in unicodedata.normalize("NFKD", texte)
                if not unicodedata.combining(caractere)).casefold().split()
    )


def extraire_compteurs_transfert(textes):
    libelles = {
        "fichiers en file d'attente": "attente", "queued files": "attente",
        "transferts echoues": "echecs", "failed transfers": "echecs",
        "transferts reussis": "reussis", "successful transfers": "reussis",
    }
    compteurs = {}
    for texte in textes:
        texte = normaliser_libelle(texte)
        for libelle, cle in libelles.items():
            correspondance = re.fullmatch(re.escape(libelle) + r"(?:\s*\(([\d\s.,]+)\))?", texte)
            if correspondance:
                nombre = re.sub(r"\D", "", correspondance.group(1) or "0")
                compteurs[cle] = int(nombre)
    if set(compteurs) != {"attente", "echecs", "reussis"}:
        raise RuntimeError("Les trois compteurs de transfert FileZilla sont illisibles ; fermeture automatique refusée.")
    return compteurs


def compteurs_depuis_listes(fenetre):
    """Identifie les trois tableaux FileZilla par leurs colonnes, même si un onglet est masqué."""
    tableaux = {}
    for liste in fenetre.descendants(class_name="SysListView32"):
        colonnes = [normaliser_libelle(colonne["text"]) for colonne in liste.columns()]
        if "direction" not in colonnes or not {"fichier distant", "remote file"}.intersection(colonnes):
            continue
        if {"raison", "reason"}.intersection(colonnes):
            cle = "echecs"
        elif {"statut", "status"}.intersection(colonnes):
            cle = "attente"
        elif {"temps", "time"}.intersection(colonnes):
            cle = "reussis"
        else:
            continue
        if cle in tableaux:
            return None
        tableaux[cle] = liste, colonnes.index("direction")

    if tableaux.keys() != {"attente", "echecs", "reussis"}:
        return None
    # La file doit être entièrement vide, y compris ses opérations en cours.
    compteurs = {"attente": tableaux["attente"][0].item_count()}
    for cle in ("echecs", "reussis"):
        liste, direction = tableaux[cle]
        # Les lignes d'en-tête de serveur n'ont pas de sens de transfert.
        compteurs[cle] = sum(bool(liste.get_item(i, direction).text().strip())
                             for i in range(liste.item_count()))
    return compteurs


def lire_compteurs_transfert(fenetre):
    textes = []
    for onglets in fenetre.descendants(class_name="SysTabControl32"):
        textes.extend(onglets.texts())
    try:
        return extraire_compteurs_transfert(textes)
    except RuntimeError:
        compteurs = compteurs_depuis_listes(fenetre)
        if compteurs is not None:
            return compteurs
        # Certains contrôles wxWidgets exposent leurs onglets uniquement via UIA.
        from pywinauto import Application
        interface_uia = Application(backend="uia").connect(process=fenetre.process_id())
        fenetre_uia = interface_uia.window(handle=fenetre.handle)
        textes = [onglet.window_text() for onglet in fenetre_uia.descendants(control_type="TabItem")]
        return extraire_compteurs_transfert(textes)


def trouver_bouton(dialogue, libelle):
    boutons = [bouton for bouton in dialogue.descendants(class_name="Button")
               if normaliser_libelle(bouton.window_text()) == normaliser_libelle(libelle)]
    if len(boutons) != 1:
        raise RuntimeError(f"Option de confirmation non identifiée de façon unique : {libelle}")
    return boutons[0]


def traiter_remplacement(application, fenetre):
    """Ne valide que la boîte de collision, avec portée limitée à la file actuelle."""
    assurer_ecran_automatisation()
    for dialogue in application.windows():
        if dialogue.handle == fenetre.handle or not dialogue.is_visible():
            continue
        textes = [dialogue.window_text()]
        textes.extend(element.window_text() for element in dialogue.descendants(class_name="Static"))
        if not any("le fichier cible existe deja" in normaliser_libelle(texte)
                   or "target file already exists" in normaliser_libelle(texte) for texte in textes):
            continue

        remplacer = trouver_bouton(dialogue, "Remplacer")
        toujours = trouver_bouton(dialogue, "Toujours effectuer cette action")
        file_actuelle = trouver_bouton(dialogue, "Appliquer uniquement à la file d’attente actuelle")
        valider = trouver_bouton(dialogue, "OK")
        afficher("Fichier déjà présent : remplacement limité à la file d’attente actuelle.", "yellow")
        for bouton, message in (
            (remplacer, "Choix : Remplacer."),
            (toujours, "Choix : Toujours effectuer cette action."),
            (file_actuelle, "Choix : Appliquer uniquement à la file d’attente actuelle."),
        ):
            if bouton.get_check_state() != 1:
                pause()
                afficher(message)
                if not bouton.is_enabled():
                    raise RuntimeError(f"Option de remplacement désactivée : {message}")
                bouton.click()
        pause()
        if any(bouton.get_check_state() != 1 for bouton in (remplacer, toujours, file_actuelle)):
            raise RuntimeError("Les choix de remplacement ne sont pas confirmés ; dialogue laissé ouvert.")
        afficher("Validation du remplacement pour la file actuelle uniquement…")
        valider.click()
        return True
    return False


def surveiller_transfert(application, fenetre, initial, nombre_fichiers):
    afficher(f"Surveillance de l’envoi : {nombre_fichiers} fichier(s) attendu(s).")
    if nombre_fichiers == 0:
        raise RuntimeError(
            "Aucun fichier à compter dans le dossier envoyé. "
            "La fin de création des dossiers n'est pas vérifiable par les compteurs ; FileZilla reste ouvert."
        )
    debut = time.monotonic()
    dernier_etat = None
    stable_depuis = None
    incomplet_depuis = None
    while time.monotonic() - debut < DELAI_TRANSFERT:
        assurer_ecran_automatisation()
        if traiter_remplacement(application, fenetre):
            stable_depuis = None
        if not fenetre.is_enabled():
            stable_depuis = None
            incomplet_depuis = None
            time.sleep(INTERVALLE_TRANSFERT)
            continue
        etat = lire_compteurs_transfert(fenetre)
        if etat["reussis"] < initial["reussis"] or etat["echecs"] < initial["echecs"]:
            raise RuntimeError("Les compteurs ont été réinitialisés ; fin de transfert non vérifiable. FileZilla reste ouvert.")
        reussis = etat["reussis"] - initial["reussis"]
        echecs = etat["echecs"] - initial["echecs"]
        if etat != dernier_etat:
            afficher(f"En file : {etat['attente']} — Réussis : {reussis}/{nombre_fichiers} — Échecs : {echecs}")
            dernier_etat = etat
        if echecs > ECHECS_TRANSFERT_TOLERES:
            raise RuntimeError(
                f"{echecs} transferts ont échoué, au-delà du maximum toléré de "
                f"{ECHECS_TRANSFERT_TOLERES}. FileZilla reste ouvert pour consultation."
            )
        if etat["attente"] == 0 and reussis + echecs < nombre_fichiers:
            if incomplet_depuis is None:
                incomplet_depuis = time.monotonic()
            elif time.monotonic() - incomplet_depuis >= 60:
                raise RuntimeError(
                    "La file est vide, mais tous les succès attendus ne sont pas vérifiables. "
                    "Vérifiez notamment les filtres et le retrait automatique des transferts réussis. "
                    "FileZilla reste ouvert."
                )
        else:
            incomplet_depuis = None
        termine = (etat["attente"] == 0 and reussis + echecs >= nombre_fichiers
                   and nombre_fichiers > 0)
        if termine:
            if stable_depuis is None:
                stable_depuis = time.monotonic()
            elif time.monotonic() - stable_depuis >= 5:
                pause()
                # Recontrôler juste avant la fermeture, sans forcer l'arrêt du processus.
                final = lire_compteurs_transfert(fenetre)
                if (not fenetre.is_enabled() or final != etat
                        or traiter_remplacement(application, fenetre)):
                    stable_depuis = None
                    continue
                if echecs:
                    afficher(
                        f"Envoi terminé avec {echecs} transfert(s) échoué(s), dans la limite tolérée. "
                        "Fermeture de cette instance FileZilla…", "yellow",
                    )
                else:
                    afficher("Envoi terminé sans échec détecté. Fermeture de cette instance FileZilla…", "green")
                fenetre.close()
                fenetre.wait_not("exists", timeout=30)
                afficher("FileZilla fermé. Suite du script autorisée.", "green")
                return
        else:
            stable_depuis = None
        time.sleep(INTERVALLE_TRANSFERT)
    raise RuntimeError("Fin de transfert non confirmée dans le délai de surveillance. FileZilla reste ouvert.")


def lire_repertoire_distant(champ_distant):
    # FileZilla sélectionne le chemin dans la liste déroulante après le chargement du répertoire.
    affiche = champ_distant.window_text()
    combo = champ_distant.parent()
    index = combo.selected_index()
    chemins = combo.item_texts() if index >= 0 else []
    confirme = chemins[index] if 0 <= index < len(chemins) else None
    return affiche, confirme


def repertoire_distant_confirme(affiche, confirme):
    chemins = ("/sites", "/sites/")
    return REPERTOIRE_DISTANT == "/sites" and affiche in chemins and confirme in chemins


def connecter_filezilla():
    """Lance FileZilla sur le site de test, place sa fenêtre et attend le champ distant."""
    global APPLICATION_AUTOMATISATION, HANDLE_PRINCIPAL_FILEZILLA
    from pywinauto import Application
    from pywinauto.timings import TimeoutError as DelaiDepasse

    afficher(f"Lancement de FileZilla avec la connexion {SITE}…")
    processus = subprocess.Popen([
        str(FILEZILLA), "-c", f"0/{SITE}",
    ])
    pause()
    debut = time.monotonic()
    etape = "Recherche de la fenêtre FileZilla"
    try:
        afficher("Recherche de la fenêtre FileZilla…")
        application = Application(backend="win32").connect(
            process=processus.pid, timeout=30,
        )
        fenetre = application.window(title_re=r".*FileZilla.*")
        fenetre.wait("visible", timeout=30)
        fenetre = application.window(handle=fenetre.handle)
        HANDLE_PRINCIPAL_FILEZILLA = fenetre.handle
        APPLICATION_AUTOMATISATION = application
        assurer_ecran_automatisation()
        etape = "Préparation de la fenêtre FileZilla"
        fenetre.wait("visible ready", timeout=30)
        afficher("Fenêtre FileZilla prête.", "green")

        # Le champ distant devient disponible lorsque la connexion est prête.
        # Le nom associe le libellé français au champ de saisie voisin.
        champ_distant = fenetre.child_window(best_match="Site distantEdit")
        afficher("Attente de la disponibilité du champ distant…")
        etape = "Connexion et champ du site distant"
        champ_distant.wait("visible enabled", timeout=60)
    except DelaiDepasse as erreur:
        ecoule = int(time.monotonic() - debut)
        raise TimeoutError(f"{etape} en échec après {ecoule} secondes depuis l’ouverture de FileZilla. "
                           "Vérifiez les éventuels dialogues de cette fenêtre.") from erreur
    return application, fenetre, champ_distant


def ouvrir_repertoire_distant(fenetre, champ_distant):
    if REPERTOIRE_DISTANT != "/sites" or SITE not in fenetre.window_text():
        raise ValueError(f"Ouverture distante refusée : la cible autorisée est /sites sur {SITE}.")

    def ouverture_confirmee():
        if SITE not in fenetre.window_text():
            raise ValueError(f"Ouverture distante interrompue : le site {SITE} n'est plus identifié.")
        return fenetre.is_enabled() and repertoire_distant_confirme(*lire_repertoire_distant(champ_distant))

    for tentative in range(2):
        if ouverture_confirmee():
            break
        if fenetre.is_enabled() and champ_distant.is_enabled():
            champ_distant.set_focus()
            champ_distant.set_edit_text(REPERTOIRE_DISTANT)
            champ_distant.type_keys("{ENTER}")
        try:
            attendre_etat("Ouverture du répertoire distant /sites", ouverture_confirmee, 15)
            break
        except TimeoutError as erreur:
            if tentative == 1:
                affiche, confirme = lire_repertoire_distant(champ_distant)
                raise TimeoutError(f"FileZilla n’a pas confirmé l’ouverture de /sites après 30 secondes "
                                   f"(champ affiché {affiche!r}, chemin sélectionné {confirme!r}).") from erreur
            afficher("Ouverture de /sites en attente. Nouvelle tentative…", "yellow")
    afficher("Répertoire distant /sites ouvert.", "green")


def verifier_cible_suppression(fenetre, champ_distant, liste_distante):
    """Refuse une suppression si le site, le chemin ou la sélection diffère."""
    if SITE not in fenetre.window_text():
        raise ValueError(f"Suppression refusée : le site {SITE} n'est pas identifié.")
    if not repertoire_distant_confirme(*lire_repertoire_distant(champ_distant)):
        raise ValueError("Suppression refusée : l’ouverture du répertoire distant /sites n’est plus confirmée.")
    if REPERTOIRE_A_SELECTIONNER != "_Site de test":
        raise ValueError("Suppression refusée : la cible autorisée est /sites/_Site de test.")
    if liste_distante.get_selected_count() != 1:
        raise ValueError("Suppression refusée : un seul dossier doit être sélectionné.")

    for index in range(liste_distante.item_count()):
        if liste_distante.is_selected(index):
            if liste_distante.get_item(index).text() != "_Site de test":
                raise ValueError("Suppression refusée : le dossier sélectionné a changé.")
            # Vérifier également le type pour refuser un fichier ou un lien.
            for colonne, informations in enumerate(liste_distante.columns()):
                if informations["text"].strip().casefold() in ("type", "type de fichier"):
                    type_element = liste_distante.get_item(index, colonne).text().strip().casefold()
                    if type_element in ("dossier", "répertoire", "dossier de fichiers", "directory", "folder"):
                        return
                    raise ValueError("Suppression refusée : l'élément n'est pas identifié comme un dossier.")
            raise ValueError("Suppression refusée : impossible de vérifier le type du dossier.")
    raise ValueError("Suppression refusée : la sélection est introuvable.")


def proposer_suppression(fenetre, champ_distant, liste_distante):
    verifier_cible_suppression(fenetre, champ_distant, liste_distante)
    pause()
    afficher("Nouvelle vérification de la cible avant suppression…")
    liste_distante.set_focus()
    verifier_cible_suppression(fenetre, champ_distant, liste_distante)
    afficher("Envoi de la demande de suppression de /sites/_Site de test…", "yellow")
    liste_distante.type_keys("{DELETE}")
    afficher("Validez ou annulez manuellement la confirmation de suppression FileZilla.", "yellow")


def attendre_suppression_distante(fenetre, champ_distant):
    afficher(
        "Attente de la disparition de /sites/_Site de test :\n"
        "cinq minutes maximum, vérification toutes les cinq secondes.",
        "yellow",
    )
    debut = time.monotonic()
    while True:
        assurer_ecran_automatisation()
        if fenetre.is_enabled():
            if (SITE not in fenetre.window_text()
                    or not repertoire_distant_confirme(*lire_repertoire_distant(champ_distant))):
                raise ValueError("Attente interrompue : le site ou le répertoire distant a changé.")
            liste = trouver_liste_repertoire(fenetre, champ_distant, "distant")
            present = any(liste.get_item(index).text() == "_Site de test"
                          for index in range(liste.item_count()))
            if not present:
                afficher("Le dossier distant a disparu de /sites. Suite autorisée.", "green")
                return
        ecoule = time.monotonic() - debut
        if ecoule >= DELAI_SUPPRESSION:
            raise RuntimeError(
                "Suppression distante non confirmée après cinq minutes. "
                "Arrêt du script ; FileZilla reste ouvert."
            )
        afficher(f"Suppression distante en attente : {int(ecoule)} / {DELAI_SUPPRESSION} secondes…", "yellow")
        time.sleep(min(INTERVALLE_SUPPRESSION, DELAI_SUPPRESSION - ecoule))


def trouver_liste_repertoire(fenetre, champ, cote):
    """Repère la liste du panneau associé à son champ de chemin."""
    position_champ = champ.rectangle()
    centre_horizontal = (position_champ.left + position_champ.right) // 2
    listes = []
    for liste in fenetre.descendants(class_name="SysListView32"):
        position = liste.rectangle()
        if (
            liste.is_visible()
            and position.left <= centre_horizontal < position.right
            and position.top >= position_champ.bottom
        ):
            listes.append(liste)

    if not listes:
        raise SystemExit(colored(f"La liste du panneau {cote} est introuvable.", "red"))

    # Prendre la liste sous le champ de chemin, avant la file des transferts.
    return min(listes, key=lambda liste: liste.rectangle().top)


def selectionner_repertoire(fenetre, champ, cote, repertoire_parent, nom=None):
    """Sélectionne le dossier dans le panneau indiqué et lui donne le focus."""
    assurer_ecran_automatisation()
    nom = REPERTOIRE_A_SELECTIONNER if nom is None else nom
    afficher(f"Recherche du répertoire {cote} : {nom}")
    liste = trouver_liste_repertoire(fenetre, champ, cote)
    for index in range(liste.item_count()):
        element = liste.get_item(index)
        if element.text() == nom:
            afficher(f"Sélection du répertoire {cote} : {nom}")
            liste.set_focus()
            element.ensure_visible()
            element.select()
            afficher(f"Répertoire {cote} sélectionné avec focus : {nom}", "green")
            return liste

    afficher(
        f"Répertoire {cote} absent de {repertoire_parent} : {nom}",
        "yellow",
    )


def selectionner_repertoire_distant(fenetre, champ_distant):
    if not repertoire_distant_confirme(*lire_repertoire_distant(champ_distant)):
        raise ValueError("Lecture du dossier distant refusée : l’ouverture de /sites n’est plus confirmée.")
    return selectionner_repertoire(fenetre, champ_distant, "distant", REPERTOIRE_DISTANT)


def selectionner_repertoire_local(fenetre, champ_local):
    if Path(champ_local.window_text()) != REPERTOIRE_LOCAL:
        raise ValueError("Sélection locale refusée : le répertoire affiché n'est pas la zone fantôme.")
    cible = REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER
    if not cible.is_dir():
        afficher(f"Répertoire local absent : {cible}", "yellow")
        return
    return selectionner_repertoire(fenetre, champ_local, "local", REPERTOIRE_LOCAL)


def verifier_cible_suppression_locale(champ_local, liste):
    cible = REPERTOIRE_LOCAL / REPERTOIRE_DIAGNOSTICS
    if (REPERTOIRE_DIAGNOSTICS != "_Site de test - Diagnostics"
            or Path(champ_local.window_text()) != REPERTOIRE_LOCAL):
        raise ValueError("Suppression locale refusée : le chemin autorisé a changé.")
    if not cible.is_dir():
        raise ValueError("Suppression locale refusée : le dossier Diagnostics n'existe plus.")
    if getattr(cible.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Suppression locale refusée : la cible est un lien ou une jonction.")
    noms = [liste.get_item(index).text() for index in range(liste.item_count())
            if liste.is_selected(index)]
    if liste.get_selected_count() != 1 or noms != ["_Site de test - Diagnostics"]:
        raise ValueError("Suppression locale refusée : la sélection ne correspond pas au dossier Diagnostics seul.")
    return cible


def supprimer_diagnostics_locaux(fenetre, champ_local):
    cible = REPERTOIRE_LOCAL / REPERTOIRE_DIAGNOSTICS
    if not cible.is_dir():
        afficher(f"Répertoire Diagnostics local absent : {cible}. Étape ignorée.", "yellow")
        return
    if Path(champ_local.window_text()) != REPERTOIRE_LOCAL:
        raise ValueError("Suppression locale refusée : le panneau local n'affiche pas la zone fantôme.")
    pause()
    liste = selectionner_repertoire(fenetre, champ_local, "local", REPERTOIRE_LOCAL, REPERTOIRE_DIAGNOSTICS)
    if liste is None:
        raise RuntimeError("Le dossier Diagnostics existe mais n'est pas visible dans FileZilla. Arrêt du script.")
    verifier_cible_suppression_locale(champ_local, liste)
    pause()
    liste.set_focus()
    verifier_cible_suppression_locale(champ_local, liste)
    afficher(f"Envoi de la demande de suppression locale : {cible}", "yellow")
    liste.type_keys("{DELETE}")
    afficher("Validez ou annulez manuellement une éventuelle confirmation FileZilla.", "yellow")
    debut = time.monotonic()
    while cible.exists():
        assurer_ecran_automatisation()
        ecoule = time.monotonic() - debut
        if ecoule >= DELAI_SUPPRESSION:
            raise RuntimeError("Suppression locale non confirmée après cinq minutes. Arrêt du script ; FileZilla reste ouvert.")
        afficher(f"Suppression locale en attente : {int(ecoule)} / {DELAI_SUPPRESSION} secondes…", "yellow")
        time.sleep(min(INTERVALLE_SUPPRESSION, DELAI_SUPPRESSION - ecoule))
    afficher("Le dossier Diagnostics local a disparu. Suite autorisée.", "green")


def verifier_cible_envoi(fenetre, champ_local, champ_distant, liste_locale):
    """Vérifie la source sélectionnée et la destination avant l'envoi."""
    if SITE not in fenetre.window_text():
        raise ValueError(f"Envoi refusé : le site {SITE} n'est pas identifié.")
    affiche, confirme = lire_repertoire_distant(champ_distant)
    if not repertoire_distant_confirme(affiche, confirme):
        raise ValueError(f"Envoi refusé : le répertoire distant /sites n’est plus confirmé "
                         f"(champ affiché {affiche!r}, chemin sélectionné {confirme!r}).")
    if REPERTOIRE_A_SELECTIONNER != "_Site de test":
        raise ValueError("Envoi refusé : la source autorisée est le dossier _Site de test.")
    if Path(champ_local.window_text()) != REPERTOIRE_LOCAL:
        raise ValueError("Envoi refusé : le répertoire local affiché a changé.")
    if not (REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER).is_dir():
        raise ValueError("Envoi refusé : le dossier local n'existe plus.")
    if liste_locale.get_selected_count() != 1:
        raise ValueError("Envoi refusé : un seul dossier local doit être sélectionné.")
    noms_selectionnes = [
        liste_locale.get_item(index).text()
        for index in range(liste_locale.item_count())
        if liste_locale.is_selected(index)
    ]
    if noms_selectionnes != ["_Site de test"]:
        raise ValueError("Envoi refusé : la sélection locale a changé.")


def envoyer_repertoire_local(fenetre, champ_local, champ_distant, liste_locale):
    pause()
    afficher("Vérification du dossier local sélectionné et de la destination /sites…")
    liste_locale.set_focus()
    verifier_cible_envoi(fenetre, champ_local, champ_distant, liste_locale)
    afficher(
        f"Envoi de {REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER}\n"
        f"vers {SITE} : /sites/_Site de test…"
    )
    # Alt+Bas transfère la sélection locale vers le répertoire distant affiché.
    liste_locale.type_keys("%{DOWN}")
    afficher(
        "Demande de transfert envoyée à FileZilla. Démarrage de la surveillance…",
        "yellow",
    )


def attendre_etat(description, lire, delai=30):
    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        resultat = lire()
        if resultat:
            return resultat
        time.sleep(0.25)
    raise TimeoutError(f"{description} non confirmé après {delai} secondes.")


def ouvrir_base_test(base):
    return closing(sqlite3.connect(base.as_uri() + "?mode=ro", uri=True, timeout=5))


def lire_contenus_attendus():
    """Lit les contenus à retrouver : {(table, champ, enregistrement): famille}."""
    if not CONTENUS_ATTENDUS.is_file():
        raise FileNotFoundError(f"Liste des contenus suspects attendus introuvable : {CONTENUS_ATTENDUS}")
    try:
        attendus = {(ligne["table"], ligne["champ"], ligne["enregistrement"]): ligne["famille"]
                    for ligne in json.loads(CONTENUS_ATTENDUS.read_text(encoding="utf-8")) if "code" not in ligne}
    except (ValueError, KeyError, TypeError) as erreur:
        raise ValueError(f"{CONTENUS_ATTENDUS.name} est illisible. Refaites la base de test.") from erreur
    if not attendus:
        raise ValueError(f"{CONTENUS_ATTENDUS.name} ne contient aucun contenu attendu.")
    return attendus


def lire_code_attendu():
    """Lit les déclencheurs à retrouver : {nom: signe}. Une base de test préparée avant ce contrôle n’en a aucun."""
    try:
        return {ligne["code"]: ligne["signe"]
                for ligne in json.loads(CONTENUS_ATTENDUS.read_text(encoding="utf-8")) if "code" in ligne}
    except (ValueError, KeyError, TypeError) as erreur:
        raise ValueError(f"{CONTENUS_ATTENDUS.name} est illisible. Refaites la base de test.") from erreur


def verifier_acces_scan_bdd(connexion, identifiant):
    """Vérifie avant toute action ce que demandent le scan BDD et la recherche de contenus suspects."""
    try:
        domaine = connexion.execute("SELECT domaine FROM sites WHERE id=?", (identifiant,)).fetchone()[0]
        bases = connexion.execute(
            "SELECT COALESCE(NULLIF(nom_affiche, ''), nom_base), mot_de_passe_chiffre IS NOT NULL "
            "FROM bases_donnees WHERE site_id=?", (identifiant,)).fetchall()
    except sqlite3.OperationalError as erreur:
        raise RuntimeError("Les accès aux bases sont illisibles. Ouvrez une fois GhostRider-Dev, puis relancez.") from erreur
    if not domaine:
        raise RuntimeError("Le champ « Domaine du site » est vide. Renseignez-le dans la page Sites de GhostRider-Dev : "
                           "sans lui, la recherche de contenus suspects est refusée.")
    mots_de_passe = [present for nom, present in bases if nom == BASE_SCAN_BDD]
    if len(mots_de_passe) != 1:
        raise RuntimeError("La base indiquée dans BASE_SCAN_BDD n’est pas enregistrée une seule fois pour le site de test.")
    if not mots_de_passe[0]:
        raise RuntimeError("Le mot de passe de la base de test n’est pas enregistré dans la page Sites de GhostRider-Dev.")
    lire_contenus_attendus()
    lire_code_attendu()


def verifier_preparation():
    if not EXECUTABLE_GHOSTRIDER.is_file():
        raise FileNotFoundError(f"Exécutable GhostRider introuvable : {EXECUTABLE_GHOSTRIDER}")
    if not FILEZILLA.is_file():
        raise FileNotFoundError(f"FileZilla est introuvable : {FILEZILLA}")
    copie = (REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER).resolve()
    empreintes = {}
    for relatif in (*FICHIERS_A_BLANCHIR, *FICHIERS_A_NETTOYER):
        fichier = copie / relatif
        if not fichier.is_file() or fichier.resolve() != fichier:
            raise RuntimeError(f"Témoin absent ou non valide : {fichier}. Restaurez le jeu de test avant de relancer.")
        empreintes[relatif] = hashlib.sha256(fichier.read_bytes()).digest()
    verifier_blanchis_reserves_au_test(copie.parent / "_Fichiers blanchis", copie)
    base = (Path(os.environ["LOCALAPPDATA"]) / "GhostRider/GhostRider.db").resolve()
    with ouvrir_base_test(base) as connexion:
        configurations = connexion.execute("SELECT id, zone_fantome, repertoire_blanchis FROM configuration").fetchall()
        if len(configurations) != 1:
            raise RuntimeError("La zone fantôme du test n’est pas identifiée de manière unique.")
        config, zone, blanchis = configurations[0]
        if Path(zone).resolve() != copie.parent or (copie.parent / blanchis).resolve() != copie.parent / "_Fichiers blanchis":
            raise RuntimeError("GhostRider ne pointe pas vers les dossiers réservés au scénario de test.")
        sites = connexion.execute("SELECT id, site, repertoire_site_pirate FROM sites WHERE configuration_id=?",
                                   (config,)).fetchall()
        trouves = [(cle, nom) for cle, nom, chemin in sites if chemin and (copie.parent / chemin).resolve() == copie]
        if len(trouves) != 1 or sum(nom.casefold() == trouves[0][1].casefold() for _, nom, _ in sites) != 1:
            raise RuntimeError("Le site de test n’est pas identifié de manière unique dans GhostRider.")
        identifiant, nom_site = trouves[0]
        table = connexion.execute("SELECT 1 FROM sqlite_master WHERE name='lots_nettoyage'").fetchone()
        if table and connexion.execute(
            "SELECT 1 FROM lots_nettoyage WHERE site_id=? AND etat IN ('attente','application')", (identifiant,),
        ).fetchone():
            raise RuntimeError("Un lot attend déjà dans Nettoyages. Terminez-le ou annulez-le avant de relancer le test.")
        if scan_bdd_prevu():
            verifier_acces_scan_bdd(connexion, identifiant)
    return base, identifiant, nom_site, copie, empreintes


def choisir_site_interface(fenetre, libelle, site):
    champ = fenetre.child_window(title=libelle, control_type="ComboBox")
    liste = champ.wait("visible enabled", timeout=30)
    if liste.selected_text() != site:
        liste.select(site)
    if liste.selected_text() != site:
        raise RuntimeError(f"{libelle} : « {site} » n’a pas été sélectionné.")


def activer_bouton(fenetre, *libelles):
    """Clique sur le bouton qui porte l’un de ces libellés."""
    libelle = " / ".join(libelles)
    def trouver():
        boutons = [bouton for bouton in fenetre.descendants(control_type="Button")
                   if bouton.window_text().strip() in libelles and bouton.is_enabled()]
        if len(boutons) > 1:
            raise RuntimeError(f"Plusieurs boutons portent le libellé « {libelle} ».")
        return boutons[0] if boutons else None
    attendre_etat(f"Bouton « {libelle} »", trouver).invoke()


def lire_cellule(tableau, ligne, colonne):
    cellule = tableau.cell(ligne, colonne)
    return (cellule.window_text().strip() or
            " ".join(enfant.window_text().strip() for enfant in cellule.descendants()
                     if enfant.window_text().strip()))


def lire_tableau(fenetre, libelle, colonnes):
    tableaux = [controle for controle in fenetre.descendants()
                if controle.window_text().strip() == libelle and controle.is_visible()]
    if len(tableaux) > 1:
        raise RuntimeError(f"Plusieurs tableaux portent le libellé « {libelle} ».")
    if not tableaux:
        return None
    tableau = tableaux[0]
    lignes = [tuple(lire_cellule(tableau, ligne, col) for col in colonnes)
              for ligne in range(tableau.item_count())]
    return (tableau, lignes) if lignes and all(all(ligne) for ligne in lignes) else None


def attente_ssh(script):
    afficher("=== TEST EN PAUSE — NETTOYAGE SSH MANUEL ===\n"
             f"Script à ouvrir : {script}\n"
             "Exécutez le bloc sur le site distant de test dans votre terminal SSH.\n"
             f"Vérifiez la simulation, tapez {libelle_interface('CONFIRMER')} dans le terminal, puis lisez le bilan.\n"
             "Après un bilan réussi, revenez dans cette console et appuyez sur Entrée.\n"
             "Ctrl+C arrête le test.", "yellow")
    try:
        reponse = input("Entrée pour reprendre après le nettoyage SSH : ")
    except (EOFError, KeyboardInterrupt):
        afficher("Recette arrêtée pendant la pause SSH. Le lot reste en attente.", "yellow")
        raise SystemExit(130) from None
    if reponse.strip():
        raise RuntimeError("Saisie inattendue. Arrêt de la recette, le lot reste en attente.")
    afficher("Reprise du test — vérification du nettoyage.", "green")


def lire_noms_distants(fenetre, champ_distant, chemin):
    """Ouvre un dossier du site de test sur le serveur et lit les noms affichés, sans rien modifier."""
    racine = f"{REPERTOIRE_DISTANT}/{REPERTOIRE_A_SELECTIONNER}"
    if racine != "/sites/_Site de test" or not (chemin + "/").startswith(racine + "/") or ".." in chemin:
        raise ValueError(f"Lecture distante refusée hors de /sites/_Site de test : {chemin}")
    precedent = None

    def liste_stable():
        nonlocal precedent
        if SITE not in fenetre.window_text():
            raise ValueError(f"Contrôle du serveur interrompu : le site {SITE} n'est plus identifié.")
        if (not fenetre.is_enabled()
                or any(lu not in (chemin, chemin + "/") for lu in lire_repertoire_distant(champ_distant))):
            precedent = None
            return None
        liste = trouver_liste_repertoire(fenetre, champ_distant, "distant")
        noms = [liste.get_item(index).text() for index in range(liste.item_count())]
        stable, precedent = noms == precedent, noms
        return noms if noms and stable else None

    for tentative in range(2):
        if fenetre.is_enabled() and champ_distant.is_enabled():
            champ_distant.set_focus()
            champ_distant.set_edit_text(chemin)
            champ_distant.type_keys("{ENTER}")
        try:
            return attendre_etat(f"Lecture du dossier distant {chemin}", liste_stable, 20)
        except TimeoutError:
            if tentative == 1:
                raise
            afficher(f"Lecture de {chemin} en attente. Nouvelle tentative…", "yellow")


def controler_noms_distants(copie, lire_noms):
    """Renvoie les anomalies du serveur : témoin nettoyé encore présent ou fichier blanchi absent."""
    temoins = (*FICHIERS_A_NETTOYER, *FICHIERS_A_BLANCHIR)
    anomalies = []
    for dossier in sorted({Path(relatif).parent for relatif in temoins}):
        chemin = "/".join((REPERTOIRE_DISTANT, REPERTOIRE_A_SELECTIONNER, *dossier.parts))
        noms = set(lire_noms(chemin))
        # Une absence ne prouve rien si le dossier n’a pas été lu : retrouver d’abord un autre élément connu.
        voisins = {element.name for element in (copie / dossier).iterdir()} - {Path(relatif).name for relatif in temoins}
        if not voisins & noms:
            raise RuntimeError(f"Le contenu de {chemin} n’a pas pu être lu sur le serveur. "
                               "Le nettoyage n’est pas vérifié et le lot reste en attente.")
        for relatif in temoins:
            if Path(relatif).parent != dossier:
                continue
            present = Path(relatif).name in noms
            if relatif in FICHIERS_A_NETTOYER and present:
                anomalies.append(f"encore présent : {relatif}")
            elif relatif in FICHIERS_A_BLANCHIR and not present:
                anomalies.append(f"absent : {relatif}")
    return anomalies


def verifier_serveur_nettoye(copie):
    """Contrôle le résultat du nettoyage SSH dans une nouvelle instance de FileZilla, en lecture seule."""
    global APPLICATION_AUTOMATISATION
    afficher("Contrôle du serveur dans FileZilla, en lecture seule…")
    try:
        _, fenetre, champ_distant = connecter_filezilla()
        anomalies = controler_noms_distants(copie, lambda chemin: lire_noms_distants(fenetre, champ_distant, chemin))
        if anomalies:
            raise RuntimeError(
                "Le serveur n’est pas dans l’état attendu après le nettoyage SSH :\n- " + "\n- ".join(anomalies)
                + "\nLe nettoyage n’a pas été confirmé dans GhostRider et FileZilla reste ouvert. "
                "Vérifiez le bilan du script SSH, puis terminez ou annulez le lot avant de relancer le test."
            )
        afficher("Serveur vérifié : les deux témoins nettoyés sont absents et les trois fichiers blanchis sont présents.",
                 "green")
        # Montrer les dossiers d’où les deux témoins ont disparu.
        for relatif in FICHIERS_A_NETTOYER:
            chemin = "/".join((REPERTOIRE_DISTANT, REPERTOIRE_A_SELECTIONNER, *Path(relatif).parent.parts))
            lire_noms_distants(fenetre, champ_distant, chemin)
            afficher(f"{Path(relatif).name} a disparu de {chemin}.", "green")
            pause()
        fenetre.close()
        fenetre.wait_not("exists", timeout=30)
    finally:
        APPLICATION_AUTOMATISATION = None


def ouvrir_dialogue_nettoyage(fenetre, application_win32, application_uia, libelle, titre=None):
    from pywinauto.timings import TimeoutError as DelaiDepasse

    activer_bouton(fenetre, libelle)
    titre = titre or libelle
    dialogue = application_win32.window(title=titre)
    try:
        handle = dialogue.wait("visible enabled", timeout=30).handle
    except DelaiDepasse as erreur:
        raise RuntimeError(f"Le dialogue « {titre} » n’est pas apparu.") from erreur
    # Laisser le temps de lire le dialogue avant d’y répondre.
    pause()
    return application_uia.window(handle=handle)


def tester_nettoyage(fenetre, app_win32, app_uia, preparation, dossier_scan):
    base, identifiant, site, copie, empreintes = preparation
    cliquer_controle_interface(fenetre, libelle_interface("Nettoyages"))
    choisir_site_interface(fenetre, libelle_interface("Site des nettoyages"), site)
    tableau, lignes = attendre_etat(
        "Tableau des fichiers infectieux",
        lambda: lire_tableau(
            fenetre, libelle_interface("Gestion des fichiers infectieux — sélection pour nettoyage"), (1,)),
    )
    if sorted(chemin for chemin, in lignes) != sorted(FICHIERS_A_NETTOYER):
        raise RuntimeError(f"La liste à nettoyer ne correspond pas aux deux témoins attendus : {lignes}.")
    for ligne in range(len(lignes)):
        case = tableau.cell(ligne, 0)
        if case.iface_toggle.CurrentToggleState == 0:
            case.click_input()
        attendre_etat("Sélection pour le nettoyage", lambda: case.iface_toggle.CurrentToggleState == 1, 10)

    script = dossier_scan / "Scan fichiers - Nettoyage.ztxt"
    precedent = script.read_bytes() if script.is_file() else None
    dialogue = ouvrir_dialogue_nettoyage(fenetre, app_win32, app_uia,
                                        libelle_interface("Produire le script de nettoyage"),
                                        titre=libelle_interface("Fichiers de commandes produits"))
    cliquer_controle_interface(dialogue, libelle_interface("Fermer"))
    if not script.is_file() or script.read_bytes() == precedent:
        raise RuntimeError("Le test n’a pas obtenu un nouveau script de nettoyage.")
    listes = re.findall(r"^ELEMENTS=\(\n(.*?)^\)", script.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    if len(listes) != 1 or sorted(shlex.split(listes[0])) != sorted(FICHIERS_A_NETTOYER):
        raise RuntimeError("Le script SSH ne correspond pas exactement aux témoins attendus.")
    with ouvrir_base_test(base) as connexion:
        lot = connexion.execute(
            "SELECT id, copie, fichiers FROM lots_nettoyage WHERE site_id=? AND etat='attente'", (identifiant,),
        ).fetchone()
    if not lot or Path(lot[1]) != copie or set(json.loads(lot[2])) != set(FICHIERS_A_NETTOYER):
        raise RuntimeError("Le lot SSH ne correspond pas à la copie réservée et aux témoins attendus.")
    numero = lot[0]

    attente_ssh(script)
    assurer_ecran_automatisation()
    verifier_serveur_nettoye(copie)
    fenetre.set_focus()
    libelle = libelle_interface("Confirmer le nettoyage SSH")
    dialogue = ouvrir_dialogue_nettoyage(fenetre, app_win32, app_uia, libelle)
    cliquer_controle_interface(dialogue, libelle)

    def confirmation_terminee():
        with ouvrir_base_test(base) as connexion:
            etat = connexion.execute("SELECT etat FROM lots_nettoyage WHERE id=? AND site_id=?",
                                      (numero, identifiant)).fetchone()
        return etat is not None and etat[0] == "confirme"

    attendre_etat("Déplacement des fichiers vers la quarantaine locale", confirmation_terminee, 120)
    racine_quarantaine = REPERTOIRE_LOCAL / "_Quarantaine GhostRider" / f"Site {identifiant}" / str(numero)
    for relatif in FICHIERS_A_NETTOYER:
        fichier = racine_quarantaine / relatif
        if (copie / relatif).exists() or not fichier.is_file() or hashlib.sha256(fichier.read_bytes()).digest() != empreintes[relatif]:
            raise RuntimeError(f"Quarantaine locale non conforme pour {relatif}.")
    for relatif in FICHIERS_A_BLANCHIR:
        if hashlib.sha256((copie / relatif).read_bytes()).digest() != empreintes[relatif]:
            raise RuntimeError(f"Le nettoyage a modifié un fichier blanchi : {relatif}.")
    afficher("Les deux témoins sont en quarantaine locale et les trois fichiers blanchis sont intacts.", "green")
    # Laisser voir le résultat du nettoyage avant de préparer la prochaine recette.
    pause()

    def lire_lot_en_quarantaine(relatif):
        titre = libelle_interface("{titre} — lecture seule", titre=libelle_interface("Quarantaine locale"))
        releve = lire_tableau(fenetre, titre, (0, 1))
        return releve if releve and (relatif, str(numero)) in releve[1] else None

    for relatif in FICHIERS_A_NETTOYER:
        tableau, lignes = attendre_etat(f"Fichier {relatif} dans la quarantaine",
                                        lambda: lire_lot_en_quarantaine(relatif))
        position = lignes.index((relatif, str(numero)))
        # Le tableau peut se trouver sous la partie visible de la page : ne pas cliquer à la souris.
        tableau.cell(position, 0).iface_selection_item.Select()
        restaurer = libelle_interface("Restaurer le fichier")
        dialogue = ouvrir_dialogue_nettoyage(fenetre, app_win32, app_uia, restaurer)
        cliquer_controle_interface(dialogue, restaurer)
        attendre_etat(f"Restauration de {relatif}", lambda: (copie / relatif).is_file()
                     and not (racine_quarantaine / relatif).exists())
        if hashlib.sha256((copie / relatif).read_bytes()).digest() != empreintes[relatif]:
            raise RuntimeError(f"Contenu restauré non conforme pour {relatif}.")
    afficher("Les deux témoins ont été restaurés dans la copie locale pour le prochain test.", "green")


def lire_feuille(classeur, nom):
    """Lit une feuille Excel sans dépendance : une liste de lignes, chacune {colonne: texte}, sans l’en-tête."""
    principal = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    relation = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

    def texte(element):
        return "".join(partie.text or "" for partie in element.iter(principal + "t"))

    with zipfile.ZipFile(classeur) as archive:
        feuilles = ElementTree.fromstring(archive.read("xl/workbook.xml")).iter(principal + "sheet")
        cle = next((feuille.get(relation) for feuille in feuilles if feuille.get("name") == nom), None)
        if cle is None:
            raise RuntimeError(f"La feuille « {nom} » est absente de {classeur.name}.")
        liens = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        chemin = next(lien.get("Target") for lien in liens if lien.get("Id") == cle).lstrip("/")
        partages = []
        if "xl/sharedStrings.xml" in archive.namelist():
            partages = [texte(element) for element in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))]
        lignes = []
        for ligne in ElementTree.fromstring(archive.read(chemin if chemin.startswith("xl/") else "xl/" + chemin)).iter(principal + "row"):
            valeurs = {}
            for cellule in ligne:
                valeur = cellule.findtext(principal + "v")
                if cellule.get("t") == "s":
                    valeur = partages[int(valeur)]
                elif cellule.get("t") == "inlineStr":
                    valeur = texte(cellule)
                valeurs[re.sub(r"\d", "", cellule.get("r"))] = valeur or ""
            lignes.append(valeurs)
    entetes = lignes[0] if lignes else {}
    return [{entetes[colonne]: valeur for colonne, valeur in ligne.items() if colonne in entetes} for ligne in lignes[1:]]


def surveiller_scan_bdd(fenetre, description, reussite, echecs, delai):
    """Attend un message propre à la page Scan BDD. Les autres pages, masquées, gardent leurs propres messages."""
    avancement = re.compile(re.escape(debut_libelle(AVANCEMENT_RECHERCHE)) + r" \d+ / \d+")
    debut = time.monotonic()
    prochaine_information = debut + 30
    while time.monotonic() - debut < delai:
        if not fenetre.exists(timeout=0):
            raise RuntimeError(f"GhostRider a été fermé avant la fin : {description}.")
        textes = lire_sans_erreur_passagere(
            lambda: {" ".join(controle.window_text().split()) for controle in fenetre.descendants()}) or set()
        echec = next((texte for texte in echecs if texte in textes), None)
        if echec:
            raise RuntimeError(f"{description} : {echec} Consultez les messages de la page Scan BDD.")
        trouve = next((texte for texte in textes if reussite.fullmatch(texte)), None)
        if trouve:
            afficher(f"{description} : {trouve}", "green")
            return
        if time.monotonic() >= prochaine_information:
            etat = next((texte for texte in textes if avancement.match(texte)), "")
            afficher(f"{description} en cours, {int(time.monotonic() - debut)} secondes écoulées. {etat}".strip())
            prochaine_information += 30
        time.sleep(1)
    raise TimeoutError(f"{description} : fin non confirmée après {delai // 60} minutes.")


def controler_contenus_suspects(lignes, attendus):
    """Compare le classeur aux contenus attendus. Renvoie le nombre d’autres contenus signalés."""
    trouves = {(ligne.get("Table"), ligne.get("Champ"), ligne.get("Enregistrement")): ligne.get("Famille", "").split(", ")
               for ligne in lignes}
    anomalies = []
    for cle, famille in attendus.items():
        if famille not in trouves.get(cle, ()):
            anomalies.append(f"{cle[0]}.{cle[1]}, {cle[2]} : {famille}, "
                             + (f"signalé comme {', '.join(trouves[cle])}" if cle in trouves else "non signalé"))
    if anomalies:
        raise RuntimeError(f"{len(anomalies)} contenu(s) suspect(s) attendu(s) sur {len(attendus)} manquant(s) :\n- "
                           + "\n- ".join(anomalies))
    return len(set(trouves) - set(attendus))


def controler_code_suspect(lignes, attendus):
    """Vérifie que chaque déclencheur attendu est signalé dans le code de la base."""
    trouves = {ligne.get("Nom"): ligne.get("Signes trouvés", "").split(", ") for ligne in lignes}
    absents = [f"{nom} : {signe}" for nom, signe in attendus.items() if signe not in trouves.get(nom, ())]
    if absents:
        raise RuntimeError(f"{len(absents)} code(s) suspect(s) attendu(s) sur {len(attendus)} non signalé(s) :\n- " + "\n- ".join(absents))


def tester_scan_bdd(fenetre, preparation, dossier_diagnostics):
    """Liste les tables, cherche les contenus suspects, puis vérifie le classeur Excel. Rien n’est écrit dans la base."""
    attendus = lire_contenus_attendus()
    cliquer_controle_interface(fenetre, libelle_interface("Scan BDD (en test)"))
    pause()
    choisir_site_interface(fenetre, libelle_interface("Site du scan BDD"), preparation[2])
    pause()
    choisir_site_interface(fenetre, libelle_interface("Base du scan BDD"), BASE_SCAN_BDD)
    pause()
    afficher("Lancement du scan BDD…")
    activer_bouton(fenetre, libelle_interface("Lister les tables"), libelle_interface("Actualiser la liste"))
    fin_scan = " ".join(libelle_interface(
        "{nombre} table(s) trouvée(s). Aucun contenu suspect n’a encore été cherché\u00a0: passez à l’étape 2.", nombre="@").split())
    surveiller_scan_bdd(fenetre, "Scan BDD", re.compile(re.escape(fin_scan).replace("@", r"\d+")),
                        (libelle_interface("Scan abandonné."), libelle_interface("Le scan n’a pas abouti.")), DELAI_SCAN_BDD)
    pause()
    afficher("Recherche des contenus suspects dans toutes les tables…")
    depart = time.time()
    activer_bouton(fenetre, libelle_interface("Chercher les contenus suspects"))
    surveiller_scan_bdd(fenetre, "Recherche de contenus suspects", re.compile(re.escape(libelle_interface("Recherche terminée."))),
                        (libelle_interface("Recherche incomplète."), libelle_interface("La recherche n’a pas abouti.")),
                        DELAI_RECHERCHE_BDD)
    # Deux secondes de marge : l’heure d’un fichier peut être arrondie.
    classeurs = [chemin for chemin in (dossier_diagnostics / "Scan BDD").glob("*/Scan BDD - Contenus suspects.xlsx")
                 if chemin.stat().st_mtime >= depart - 2]
    if len(classeurs) != 1:
        raise RuntimeError(f"Un seul nouveau classeur de contenus suspects est attendu, {len(classeurs)} trouvé(s).")
    lignes = lire_feuille(classeurs[0], "Contenus suspects")
    autres = controler_contenus_suspects(lignes, attendus)
    # Les résultats de la base sont dans Diagnostics, avec ceux des fichiers du même site.
    cliquer_controle_interface(fenetre, libelle_interface("Diagnostics"))
    pause()
    choisir_site_interface(fenetre, libelle_interface("Site des diagnostics"), preparation[2])
    titre = libelle_interface("{titre} — lecture seule", titre=libelle_interface("Contenus suspects"))
    _, affichees = attendre_etat("Tableau des contenus suspects", lambda: lire_sans_erreur_passagere(
        lambda: lire_tableau(fenetre, titre, (0, 1, 2))))
    if not set(affichees) <= {(ligne["Table"], ligne["Champ"], ligne["Enregistrement"]) for ligne in lignes}:
        raise RuntimeError("Le tableau des contenus suspects ne correspond pas au classeur Excel.")
    afficher(f"Les {len(attendus)} contenus suspects attendus ont été trouvés, avec {autres} autre(s) contenu(s) à vérifier.",
             "green")
    code_attendu = lire_code_attendu()
    if code_attendu:
        controler_code_suspect(lire_feuille(classeurs[0], "Code de la base"), code_attendu)
        afficher(f"Les {len(code_attendu)} déclencheurs suspects attendus ont été trouvés dans le code de la base.", "green")
    pause()


def main(langue="fr"):
    global ECRAN_AUTOMATISATION, APPLICATION_AUTOMATISATION
    afficher("Chargement de pywinauto…")
    try:
        from pywinauto.timings import TimeoutError as DelaiDepasse
    except ImportError:
        raise SystemExit(
            colored("Installez la dépendance avec : python -m pip install pywinauto", "red")
        ) from None
    charger_configuration()
    preparation = verifier_preparation()
    choisir_langue(langue)
    confirmer_lancement()
    fermer_ghostrider()
    APPLICATION_AUTOMATISATION = None
    afficher("Repérage des écrans et des fenêtres PyCharm…")
    ecrans, pycharm = reperer_ecrans_et_pycharm()
    afficher(f"{len(ecrans)} écran(s) détecté(s), {len(pycharm)} fenêtre(s) PyCharm repérée(s).")
    for ecran in ecrans:
        taille = ecran["taille_cm"]
        mesure = f"{taille[0]} × {taille[1]} cm" if taille else "dimensions physiques inconnues"
        afficher(f"Écran {ecran['nom']} : {mesure}")
    ECRAN_AUTOMATISATION = preparer_ecran_automatisation(ecrans, pycharm)
    afficher(f"Écran réservé aux manipulations FileZilla : {ECRAN_AUTOMATISATION['nom']}", "green")

    debut_filezilla = time.monotonic()
    etape_filezilla = "Ouverture du répertoire distant"
    application, fenetre, champ_distant = connecter_filezilla()
    try:
        afficher(f"Ouverture du répertoire distant : {REPERTOIRE_DISTANT}")
        ouvrir_repertoire_distant(fenetre, champ_distant)
        liste_distante = selectionner_repertoire_distant(fenetre, champ_distant)

        pause()
        afficher("Recherche du champ du répertoire local…")
        champ_local = fenetre.child_window(best_match="Site localEdit")
        etape_filezilla = "Champ du site local"
        champ_local.wait("visible enabled", timeout=30)
        afficher(f"Ouverture du répertoire local : {REPERTOIRE_LOCAL}")
        champ_local.set_edit_text(str(REPERTOIRE_LOCAL))
        champ_local.type_keys("{ENTER}")
        afficher("Commande d’ouverture du répertoire local envoyée.", "green")
        if liste_distante is not None:
            pause()
            afficher("Retour du focus à la sélection du répertoire distant…")
            liste_distante.set_focus()
            afficher("La liste distante a le focus.", "green")
            proposer_suppression(fenetre, champ_distant, liste_distante)
            attendre_suppression_distante(fenetre, champ_distant)

        etape_filezilla = "Réactivation de FileZilla après la suppression"
        fenetre.wait("visible enabled", timeout=300)
        supprimer_diagnostics_locaux(fenetre, champ_local)
        pause()
        liste_locale = selectionner_repertoire_local(fenetre, champ_local)
        if liste_locale is not None:
            initial = lire_compteurs_transfert(fenetre)
            if initial["attente"] != 0:
                raise RuntimeError("La file contient déjà des transferts ; nouvel envoi arrêté.")
            nombre_fichiers = sum(1 for chemin in (REPERTOIRE_LOCAL / REPERTOIRE_A_SELECTIONNER).rglob("*")
                                  if chemin.is_file())
            envoyer_repertoire_local(fenetre, champ_local, champ_distant, liste_locale)
            etape_filezilla = "Transfert et fermeture de FileZilla"
            surveiller_transfert(application, fenetre, initial, nombre_fichiers)
    except DelaiDepasse as erreur:
        ecoule = int(time.monotonic() - debut_filezilla)
        raise TimeoutError(f"{etape_filezilla} en échec après {ecoule} secondes depuis l’ouverture de FileZilla. "
                           "Vérifiez les éventuels dialogues de cette fenêtre.") from erreur

    APPLICATION_AUTOMATISATION = None
    assurer_ecran_automatisation()
    handle_explorateur = ouvrir_zone_dans_explorateur(ECRAN_AUTOMATISATION).HWND
    pause()
    if not EXECUTABLE_GHOSTRIDER.is_file():
        raise FileNotFoundError(f"Exécutable GhostRider introuvable : {EXECUTABLE_GHOSTRIDER}")
    afficher(f"Ouverture de {EXECUTABLE_GHOSTRIDER}…")
    from pywinauto import Application
    from pywinauto import Desktop
    fenetres_ghostrider = []
    # GhostRider lit sa langue avant d’afficher sa fenêtre : le choix de l’utilisateur est remis dès qu’elle apparaît.
    with langue_au_demarrage():
        subprocess.Popen([str(EXECUTABLE_GHOSTRIDER)])
        afficher("Attente de l’ouverture de GhostRider…")
        limite = time.monotonic() + 60
        while time.monotonic() < limite:
            fenetres_ghostrider = [
                fenetre for fenetre in Desktop(backend="uia").windows()
                if fenetre.window_text() == EXECUTABLE_GHOSTRIDER.stem and fenetre.is_visible()
                and fenetre.is_enabled()
                and nom_executable_processus(fenetre.process_id()) == EXECUTABLE_GHOSTRIDER.name.casefold()
            ]
            if fenetres_ghostrider:
                break
            time.sleep(0.5)
    if not fenetres_ghostrider:
        raise TimeoutError("La fenêtre principale GhostRider n’est pas apparue.")
    fenetres_ghostrider.sort(
        key=lambda fenetre: fenetre.rectangle().width() * fenetre.rectangle().height(),
        reverse=True,
    )
    fenetre_ghostrider = fenetres_ghostrider[0]
    application_ghostrider = Application(backend="uia").connect(
        handle=fenetre_ghostrider.handle,
    )
    fenetre_ghostrider = application_ghostrider.window(handle=fenetre_ghostrider.handle)
    # Le déplacement est fourni par le contrôle Win32 de cette même fenêtre.
    application_placement = Application(backend="win32").connect(handle=fenetre_ghostrider.handle)
    fenetre_placement = application_placement.window(handle=fenetre_ghostrider.handle)
    maximiser_ghostrider_sur_ecran(fenetre_placement, ECRAN_AUTOMATISATION)
    pause()
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Zone fantôme"))
    pause()
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Enregistrer la zone fantôme"))
    pause()
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Sites"))
    pause()
    choisir_site_interface(fenetre_ghostrider, libelle_interface("Site à modifier"), preparation[2])
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Enregistrer la configuration"))
    pause()
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Scan fichiers"))
    pause()
    choisir_site_interface(fenetre_ghostrider, libelle_interface("Site à analyser"), preparation[2])
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Lancer le scan"))
    surveiller_fin_scan(fenetre_ghostrider)
    pause()
    afficher("Retour au premier plan de l’Explorateur Windows…")
    explorateur = retrouver_explorateur(handle_explorateur)
    application_explorateur = Application(backend="win32").connect(handle=handle_explorateur)
    fenetre_explorateur = application_explorateur.window(handle=handle_explorateur)
    centrer_explorateur(explorateur, ECRAN_AUTOMATISATION)
    fenetre_explorateur.set_focus()
    pause()
    afficher(f"Retour dans {REPERTOIRE_LOCAL}…")
    explorateur.Navigate2(str(REPERTOIRE_LOCAL))
    attendre_vue_explorateur(lambda: [explorateur], REPERTOIRE_LOCAL)
    pause()
    dossier_diagnostics = REPERTOIRE_LOCAL / REPERTOIRE_DIAGNOSTICS
    if not dossier_diagnostics.is_dir():
        raise FileNotFoundError(f"Le dossier Diagnostics est introuvable : {dossier_diagnostics}")
    afficher(f"Ouverture de {dossier_diagnostics} dans l’Explorateur…")
    explorateur.Navigate2(str(dossier_diagnostics))
    attendre_vue_explorateur(lambda: [explorateur], dossier_diagnostics)
    pause()
    dossier_scan_fichiers = dossier_diagnostics / "Scan fichiers"
    if not dossier_scan_fichiers.is_dir():
        raise FileNotFoundError(f"Le dossier Scan fichiers est introuvable : {dossier_scan_fichiers}")
    afficher(f"Ouverture de {dossier_scan_fichiers} dans l’Explorateur…")
    explorateur.Navigate2(str(dossier_scan_fichiers))
    attendre_vue_explorateur(lambda: [explorateur], dossier_scan_fichiers)
    pause()
    fenetre_ghostrider.set_focus()
    cliquer_controle_interface(fenetre_ghostrider, libelle_interface("Diagnostics"))
    pause()
    choisir_site_interface(fenetre_ghostrider, libelle_interface("Site des diagnostics"), preparation[2])
    tableau, lignes_fichiers = afficher_fichiers_suspects_visibles(fenetre_ghostrider)
    pause()
    selection_blanchiment = "{total} ligne(s) - {selection} sélectionnée(s) pour blanchiment."
    for nombre, chemin in enumerate(FICHIERS_A_BLANCHIR, start=1):
        afficher(f"Cocher Blanchir pour {chemin}…")
        tableau.cell(lignes_fichiers[chemin], 0).click_input()
        attendu = libelle_interface(selection_blanchiment, total=5, selection=nombre)
        limite = time.monotonic() + 10
        while time.monotonic() < limite:
            if any(controle.window_text().strip() == attendu
                   for controle in fenetre_ghostrider.descendants() if controle.is_visible()):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError(f"La case Blanchir de {chemin} n’a pas été confirmée.")
        pause()
    if not any(controle.window_text().strip() == libelle_interface(selection_blanchiment, total=5, selection=3)
               for controle in fenetre_ghostrider.descendants() if controle.is_visible()):
        raise RuntimeError("La sélection des trois fichiers à blanchir a changé.")
    verifier_selection_blanchiment(tableau, lignes_fichiers)
    afficher("Envoi des trois fichiers témoins au blanchiment…")
    confirmation = ouvrir_dialogue_nettoyage(fenetre_ghostrider, application_placement,
                                               application_ghostrider, libelle_interface("Envoyer au blanchiment"))
    verifier_selection_blanchiment(tableau, lignes_fichiers)
    afficher("Confirmation de l’envoi des trois fichiers…")
    cliquer_controle_interface(confirmation, libelle_interface("Envoyer au blanchiment"))
    attendre_fin_blanchiment(fenetre_ghostrider)
    pause()
    afficher("Retour à _Fichiers blanchis dans l’Explorateur Windows…")
    explorateur = retrouver_explorateur(handle_explorateur)
    centrer_explorateur(explorateur, ECRAN_AUTOMATISATION)
    fenetre_explorateur.set_focus()
    pause()
    dossier_blanchis = REPERTOIRE_LOCAL / "_Fichiers blanchis"
    explorateur.Navigate2(str(dossier_blanchis))
    attendre_vue_explorateur(lambda: [explorateur], dossier_blanchis)
    verifier_fichiers_blanchis(dossier_blanchis)
    pause()
    fenetre_ghostrider.set_focus()
    pause()
    tester_nettoyage(fenetre_ghostrider, application_placement, application_ghostrider,
                      preparation, dossier_scan_fichiers)
    if scan_bdd_prevu():
        tester_scan_bdd(fenetre_ghostrider, preparation, dossier_diagnostics)
    elif page_scan_bdd_presente():
        afficher("Scan BDD non testé : BASE_SCAN_BDD n’est pas renseignée dans la configuration.", "yellow")
    afficher("Fin des manipulations automatisées.", "green")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description="Test complet de l’interface GhostRider.")
    options.add_argument("--langue", choices=tuple(LANGUES), help="langue de GhostRider pendant le test")
    choix = options.parse_args().langue
    try:
        main(choix or demander_langue())
    except Exception as erreur:
        afficher(f"Erreur : {erreur}", "red")
        raise SystemExit(1) from None
