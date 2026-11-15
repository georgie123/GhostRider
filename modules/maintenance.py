import hashlib
import json
import os
import shutil
import stat
import time
from pathlib import Path


# REFUSE LA SUPPRESSION DU BLANCHIMENT, DE SES DESCENDANTS ET DE SES PARENTS.
def SupprimerSortie(Chemin, DossierBlanchis=None):
    Chemin = Path(Chemin)
    Resolution = Chemin.resolve()
    if any(Segment.casefold() == '_fichiers blanchis' for Segment in Resolution.parts):
        raise ValueError('Suppression du blanchiment interdite.')
    if DossierBlanchis is not None:
        Blanchis = Path(DossierBlanchis).resolve()
        if Resolution == Blanchis or Resolution in Blanchis.parents or Blanchis in Resolution.parents:
            raise ValueError('Suppression affectant le blanchiment interdite.')
    if not Chemin.exists() and not Chemin.is_symlink():
        return True
    def Retenter(Fonction, Nom, Erreur):
        os.chmod(Nom, stat.S_IWRITE | stat.S_IREAD)
        Fonction(Nom)
    for Tentative in range(3):
        try:
            if Chemin.is_symlink() or not Chemin.is_dir():
                Chemin.chmod(stat.S_IWRITE | stat.S_IREAD)
                Chemin.unlink()
            else:
                shutil.rmtree(Chemin, onerror=Retenter)
            return not Chemin.exists()
        except OSError as Erreur:
            if Tentative == 2:
                print('ÉCHEC suppression : ' + str(Chemin) + ' (' + str(Erreur) + ')')
                return False
            time.sleep(0.1)


# ENREGISTRE UN JSON COMPLET AVANT SON REMPLACEMENT ATOMIQUE.
def EcrireJsonAtomique(Chemin, Donnees):
    Chemin = Path(Chemin)
    Chemin.parent.mkdir(parents=True, exist_ok=True)
    Temporaire = Chemin.with_name(Chemin.name + '.tmp-' + str(os.getpid()))
    try:
        Temporaire.write_text(json.dumps(Donnees, ensure_ascii=False, indent=2), encoding='utf-8')
        Temporaire.replace(Chemin)
    finally:
        Temporaire.unlink(missing_ok=True)


# VALIDE LA PROVENANCE DU CACHE EN PLUS DES MÉTADONNÉES ET ÉCHANTILLONS EXISTANTS.
def IdentiteFichier(Chemin, Racine, Cms, Etat=None):
    Etat = Etat if Etat is not None else Path(Chemin).stat()
    Creation = getattr(Etat, 'st_birthtime_ns', None)
    # Provenance locale automatique, sans identifiant de capture à configurer.
    # L'identité change si le fichier est remplacé ou ses métadonnées modifiées.
    return {'version': 2, 'racine': str(Path(Racine).resolve()), 'cms': Cms,
            'creation_ns': Creation, 'ctime_ns': Etat.st_ctime_ns}


# LES ANCIENS CACHES SANS IDENTITÉ LOCALE COMPATIBLE SONT RECALCULÉS.
def CacheReutilisable(Ancien, Identite):
    return bool(Identite is not None and isinstance(Ancien, dict) and Ancien.get('identite_capture') == Identite)


# EXPLIQUE LE REFUS D'UNE EMPREINTE SANS CONFONDRE CACHE ET VERDICT.
def MotifCache(Ancien, Identite, Etat, Signature, Cle='hachage'):
    import re
    if Identite is None:
        return 'identite_absente'
    if not isinstance(Ancien, dict) or not isinstance(Ancien.get(Cle), str) or not re.fullmatch(r'[0-9a-fA-F]{64}', Ancien[Cle]):
        return 'entree_invalide'
    if Ancien.get('identite_capture') != Identite:
        return 'provenance_incompatible'
    if Ancien.get('taille') != Etat.st_size or Ancien.get('mtime_ns') != Etat.st_mtime_ns:
        return 'metadonnees_modifiees'
    return 'contenu_modifie' if Ancien.get('signature_rapide') != Signature else ''


# CALCULE UNE EMPREINTE STABLE OU REPREND CELLE DU MÊME FICHIER LOCAL.
def EmpreinteEnCache(Chemin, Relatif, Racine, Systeme, Calculer, Signer, Charge, Nouveau, Statistiques, Cle='hachage'):
    Chemin = Path(Chemin)
    Statistiques['rencontres'] += 1
    Refus = Statistiques.setdefault('refus', {})
    EntreeModifiee = False
    try:
        Avant = Chemin.stat()
        Signature = Signer(Chemin, Avant.st_size)
        Identite = IdentiteFichier(Chemin, Racine, Systeme, Avant)
        Ancien = Nouveau.get(Relatif) or Charge.get(Relatif)
        Motif = MotifCache(Ancien, Identite, Avant, Signature, Cle)
        if Motif:
            Refus[Motif] = Refus.get(Motif, 0) + 1
            Statistiques['recalculees'] += 1
            Valeur = Calculer(Chemin)
        else:
            Valeur = Ancien[Cle]
        Apres = Chemin.stat()
        if Valeur is None:
            Refus['lecture_impossible'] = Refus.get('lecture_impossible', 0) + 1
            Nouveau.pop(Relatif, None)
            return None
        if (Avant.st_size, Avant.st_mtime_ns) != (Apres.st_size, Apres.st_mtime_ns):
            EntreeModifiee = True
            Refus['entree_modifiee_pendant_lecture'] = Refus.get('entree_modifiee_pendant_lecture', 0) + 1
            raise OSError('Fichier modifié pendant le calcul de son empreinte.')
        if not Motif:
            Statistiques['reprises'] += 1
        Nouveau[Relatif] = {'identite_capture': Identite, 'taille': Avant.st_size, 'mtime_ns': Avant.st_mtime_ns, 'signature_rapide': Signature, Cle: Valeur}
        return Valeur
    except OSError:
        Nouveau.pop(Relatif, None)
        if not EntreeModifiee:
            Refus['lecture_impossible'] = Refus.get('lecture_impossible', 0) + 1
        raise


# SIGNALE UN LIEN OU UNE JONCTION REFUSÉS SANS CONFONDRE CAPTURE ET RÉFÉRENCE.
class InventaireIndirect(ValueError):
    pass


# RECENSE LES MÉTADONNÉES SANS SUIVRE DE LIEN NI LIRE LE CONTENU.
def InventaireLeger(Racine, Annulation=None):
    Racine = Path(Racine)
    if not Racine.is_dir() or Racine.is_symlink() or getattr(Racine, 'is_junction', lambda: False)():
        raise ValueError('Dossier indisponible ou indirect : ' + str(Racine) + '.')
    Nombre, Taille, Recent = 0, 0, 0
    Pile = [Racine]
    while Pile:
        if Annulation is not None and Annulation():
            raise InterruptedError('Préparation annulée.')
        with os.scandir(Pile.pop()) as Entrees:
            for Entree in Entrees:
                if Annulation is not None and Annulation():
                    raise InterruptedError('Préparation annulée.')
                if Entree.is_symlink() or getattr(os.path, 'isjunction', lambda Chemin: False)(Entree.path):
                    raise InventaireIndirect('Inventaire incomplet : lien ou jonction dans ' + str(Racine) + ' ; élément : ' + Path(Entree.path).relative_to(Racine).as_posix() + '.')
                if Entree.is_dir(follow_symlinks=False):
                    Pile.append(Entree.path)
                elif Entree.is_file(follow_symlinks=False):
                    Etat = Entree.stat(follow_symlinks=False)
                    Nombre += 1
                    Taille += Etat.st_size
                    Recent = max(Recent, Etat.st_mtime_ns)
    return {'fichiers': Nombre, 'octets': Taille, 'mtime_max_ns': Recent}


# VALIDE LA PROVENANCE D'UN INDEX SAIN AVANT SA LECTURE.
def PreparerCacheSain(Chemin, Racine):
    if Chemin is None:
        return None
    Contrat = {'version': 1, 'racine': str(Path(Racine).resolve()), 'inventaire': InventaireLeger(Racine)}
    Marqueur = Path(str(Chemin) + '.provenance.json')
    try:
        Ancien = json.loads(Marqueur.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        Ancien = None
    if Ancien != Contrat:
        Path(Chemin).unlink(missing_ok=True)
    # INVALIDЕ L'ANCIEN CONTRAT AVANT RECONSTRUCTION, MÊME SI CELLE-CI ÉCHOUE.
    Marqueur.unlink(missing_ok=True)
    return Marqueur, Contrat


# PUBLIE LA PROVENANCE SEULEMENT SI LA RÉFÉRENCE N'A PAS CHANGÉ PENDANT L'INDEXATION.
def PublierCacheSain(Contexte, Racine):
    if Contexte is not None and InventaireLeger(Racine) == Contexte[1]['inventaire']:
        EcrireJsonAtomique(*Contexte)


# CALCULE LE SHA256 COMPLET PAR BLOCS SANS CHARGER LE FICHIER EN MÉMOIRE.
def HachageFichier(Chemin):
    Hachage = hashlib.sha256()
    with Path(Chemin).open('rb') as Fichier:
        for Bloc in iter(lambda: Fichier.read(1048576), b''):
            Hachage.update(Bloc)
    return Hachage.hexdigest()


# CONSERVE LE FORMAT HISTORIQUE TAILLE/POSITION/OCTETS DES ÉCHANTILLONS.
def SignatureRapide(Chemin, Taille, Bloc=4096):
    Hachage = hashlib.sha256()
    Hachage.update(str(Taille).encode('ascii'))
    Positions = [0]
    if Taille > Bloc * 2:
        Positions.append(max(0, Taille // 2 - Bloc // 2))
    if Taille > Bloc:
        Positions.append(max(0, Taille - Bloc))
    with Path(Chemin).open('rb') as Fichier:
        for Position in sorted(set(Positions)):
            Fichier.seek(Position)
            Hachage.update(str(Position).encode('ascii'))
            Hachage.update(b':')
            Hachage.update(Fichier.read(Bloc))
    return Hachage.hexdigest()
