"""Lots de nettoyage persistants et déplacements dans la seule zone fantôme."""

import json
import os
from pathlib import Path, PureWindowsPath
import stat
import tempfile

from interface.analyses import chemins_site
from interface.blanchiment import verifier_chemin
from interface.langues import t
from interface.stockage import Stockage
from modules import sp_scan


NOM_SCRIPT = 'Scan fichiers - Nettoyage.ztxt'
NOM_QUARANTAINE = '_Quarantaine GhostRider'


def _dossier(valeur, base):
    brut = Path(valeur).expanduser()
    chemin = brut if brut.is_absolute() else base / brut
    verifier_chemin(chemin)
    return chemin.resolve()


def _chevauche(premier, second):
    return premier.is_relative_to(second) or second.is_relative_to(premier)


def _contexte(identifiant, stockage):
    config, zone, diagnostic, sortie = chemins_site(identifiant, stockage.base)
    _dossier(config.ZONE_FANTOME, stockage.base.resolve().parent)
    copie = _dossier(config.REPERTOIRE_SITE_PIRATE, zone)
    if copie == zone or not copie.is_relative_to(zone) or not copie.is_dir():
        raise ValueError(t('La copie du site doit être un dossier existant dans la zone fantôme.'))
    base_quarantaine = zone / NOM_QUARANTAINE
    verifier_chemin(base_quarantaine)
    autres_copies = []
    for site in stockage.sites():
        if not site['repertoire_site_pirate']:
            continue
        chemin = Path(site['repertoire_site_pirate']).expanduser()
        autres_copies.append((chemin if chemin.is_absolute() else zone / chemin).resolve())
    if any(_chevauche(base_quarantaine, chemin) for chemin in
           (diagnostic, _dossier(config.REPERTOIRE_BLANCHIS, zone), *autres_copies)):
        raise ValueError(t('La quarantaine doit être distincte des copies, diagnostics et fichiers blanchis.'))
    return zone, copie, sortie, base_quarantaine / ('Site ' + str(identifiant))


def _chemin(racine, relatif):
    windows = PureWindowsPath(relatif)
    parties = relatif.split('/')
    if (windows.drive or windows.root or windows.is_reserved()
            or any(not p or p in ('.', '..') or p.endswith(('.', ' ')) or '\\' in p
                   or ':' in p or PureWindowsPath(p).is_reserved() for p in parties)
            or any(ord(c) < 32 or ord(c) == 127 for c in relatif)
            or parties[-1].casefold() == '.htaccess'
            or relatif.casefold() in {p.casefold() for p in sp_scan.FICHIERS_PROTEGES}):
        raise ValueError(t('Chemin non autorisé dans le lot.'))
    chemin = racine.joinpath(*parties)
    verifier_chemin(chemin)
    if not chemin.resolve().is_relative_to(racine):
        raise ValueError(t('Chemin hors du dossier autorisé.'))
    return chemin


def _identite(chemin):
    try:
        info = chemin.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(t('La cible doit être un fichier ordinaire.'))
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def lot_en_attente(identifiant, base):
    if identifiant is None:
        return None
    with Stockage(base).connexion() as connexion:
        return connexion.execute(
            "SELECT * FROM lots_nettoyage WHERE site_id=? AND etat IN ('attente','application')",
            (identifiant,),
        ).fetchone()


def cibles_lot(lot):
    return json.loads(lot['fichiers'])


def enregistrer_lot(identifiant, base, fichiers, script):
    stockage = Stockage(base)
    zone, copie, _, _ = _contexte(identifiant, stockage)
    identites = {}
    for relatif in fichiers:
        try:
            identites[relatif] = _identite(_chemin(copie, relatif))
        except (OSError, ValueError):
            identites[relatif] = None
    with stockage.connexion() as connexion:
        connexion.execute('BEGIN IMMEDIATE')
        if connexion.execute("SELECT id FROM lots_nettoyage WHERE site_id=? AND etat IN ('attente','application')",
                             (identifiant,)).fetchone():
            raise ValueError(t('Un lot attend déjà une confirmation ou une annulation pour ce site.'))
        return connexion.execute(
            """INSERT INTO lots_nettoyage(site_id,zone,copie,fichiers,script,etat)
               VALUES (?,?,?,?,?,'attente')""",
            (identifiant, str(zone), str(copie), json.dumps(identites, ensure_ascii=False), script),
        ).lastrowid


def _lot(connexion, identifiant, numero, etat):
    lot = connexion.execute('SELECT * FROM lots_nettoyage WHERE site_id=? AND id=? AND etat=?',
                            (identifiant, numero, etat)).fetchone()
    if lot is None:
        raise ValueError(t('Ce lot ne correspond plus à la demande.'))
    return lot


def _verifier_copie(lot, zone, copie):
    if zone != Path(lot['zone']) or copie != Path(lot['copie']):
        raise ValueError(t('La zone fantôme ou la copie a changé depuis la production du script.'))


def publier_script(identifiant, base, numero):
    stockage = Stockage(base)
    zone, copie, sortie, _ = _contexte(identifiant, stockage)
    temporaire = None
    try:
        with stockage.connexion() as connexion:
            connexion.execute('BEGIN IMMEDIATE')
            lot = _lot(connexion, identifiant, numero, 'attente')
            _verifier_copie(lot, zone, copie)
            destination = sortie / NOM_SCRIPT
            verifier_chemin(destination)
            sortie.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                             prefix='.ghostrider-', dir=sortie, delete=False) as fichier:
                temporaire = Path(fichier.name)
                fichier.write(lot['script'])
            verifier_chemin(destination)
            os.replace(temporaire, destination)
    finally:
        if temporaire is not None:
            temporaire.unlink(missing_ok=True)
    return destination


def annuler_lot(identifiant, base, numero):
    with Stockage(base).connexion() as connexion:
        connexion.execute('BEGIN IMMEDIATE')
        _lot(connexion, identifiant, numero, 'attente')
        connexion.execute("UPDATE lots_nettoyage SET etat='annule' WHERE id=?", (numero,))


def _deplacer(source, destination):
    """Un déplacement conserve les données et réserve la destination sans écraser."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    verifier_chemin(source)
    verifier_chemin(destination)
    if os.name == 'nt':
        source.rename(destination)
    else:
        os.link(source, destination, follow_symlinks=False)
        try:
            source.unlink()
        except OSError:
            destination.unlink()
            raise


def confirmer_lot(identifiant, base, numero):
    stockage = Stockage(base)
    zone, copie, _, site_quarantaine = _contexte(identifiant, stockage)
    rapport = dict(deplaces=[], erreurs=[])
    with stockage.connexion() as connexion:
        connexion.execute('BEGIN IMMEDIATE')
        lot = connexion.execute(
            "SELECT * FROM lots_nettoyage WHERE site_id=? AND id=? AND etat IN ('attente','application')",
            (identifiant, numero),
        ).fetchone()
        if lot is None:
            raise ValueError(t('Ce lot ne correspond plus à la demande.'))
        _verifier_copie(lot, zone, copie)
        # Conserver la décision même en cas d'interruption pendant les déplacements.
        connexion.execute("UPDATE lots_nettoyage SET etat='application' WHERE id=?", (numero,))
    with stockage.connexion() as connexion:
        connexion.execute('BEGIN IMMEDIATE')
        lot = _lot(connexion, identifiant, numero, 'application')
        _verifier_copie(lot, zone, copie)
        quarantine = site_quarantaine / str(numero)
        for relatif, attendu in cibles_lot(lot).items():
            try:
                source = _chemin(copie, relatif)
                destination = _chemin(quarantine, relatif)
                existe = _identite(source)
                deja_deplace = _identite(destination)
                if existe is None and deja_deplace == attendu and attendu is not None:
                    rapport['deplaces'].append(relatif)
                    continue
                if existe is None or existe != attendu:
                    raise ValueError(t('Fichier absent ou modifié depuis la production du script.'))
                if deja_deplace is not None:
                    raise ValueError(t('Cet emplacement est déjà occupé dans la quarantaine.'))
                _deplacer(source, destination)
                rapport['deplaces'].append(relatif)
            except (OSError, ValueError) as exc:
                rapport['erreurs'].append(relatif + ' — ' + str(exc))
        connexion.execute("UPDATE lots_nettoyage SET etat='confirme' WHERE id=?", (numero,))
    return rapport


def fichiers_en_quarantaine(identifiant, base):
    if identifiant is None:
        return []
    stockage = Stockage(base)
    with stockage.connexion() as connexion:
        lots = connexion.execute("SELECT * FROM lots_nettoyage WHERE site_id=? AND etat='confirme' ORDER BY id DESC",
                                 (identifiant,)).fetchall()
    if not lots:
        return []
    zone, copie, _, site_quarantaine = _contexte(identifiant, stockage)
    resultats = []
    for lot in lots:
        if zone != Path(lot['zone']) or copie != Path(lot['copie']):
            continue
        quarantine = site_quarantaine / str(lot['id'])
        for relatif in cibles_lot(lot):
            try:
                if _identite(_chemin(quarantine, relatif)) is not None:
                    resultats.append((relatif, str(lot['id'])))
            except (OSError, ValueError):
                continue
    return resultats


def fichiers_retires(identifiant, base, fichiers):
    if not fichiers:
        return set()
    _, copie, _, _ = _contexte(identifiant, Stockage(base))
    return {relatif for relatif, _ in fichiers if not (copie / relatif).exists()}


def restaurer_fichier(identifiant, base, numero, relatif):
    stockage = Stockage(base)
    zone, copie, _, site_quarantaine = _contexte(identifiant, stockage)
    with stockage.connexion() as connexion:
        connexion.execute('BEGIN IMMEDIATE')
        lot = _lot(connexion, identifiant, numero, 'confirme')
        _verifier_copie(lot, zone, copie)
        if relatif not in cibles_lot(lot):
            raise ValueError(t('Ce fichier ne fait pas partie du lot.'))
        source = _chemin(site_quarantaine / str(numero), relatif)
        destination = _chemin(copie, relatif)
        if _identite(source) is None:
            raise ValueError(t('Fichier absent de la quarantaine.'))
        if _identite(destination) is not None:
            raise ValueError(t('Un fichier existe déjà à l’emplacement d’origine.'))
        _deplacer(source, destination)
