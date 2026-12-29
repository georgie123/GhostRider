"""Copie contrôlée des fichiers ScanPur sélectionnés, sans exécuter leurs contenus."""
import filecmp
import os
from pathlib import Path, PureWindowsPath
import shutil
import stat
import tempfile

from interface.analyses import chemins_site, CLASSEUR, COLONNES
from interface.langues import t
from openpyxl import load_workbook


def verifier_chemin(chemin):
    """Refuser les redirections dans chaque composante, y compris les jonctions Windows."""
    for partie in (*reversed(chemin.parents), chemin):
        try:
            informations = partie.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(informations.st_mode)
                or getattr(informations, 'st_file_attributes', 0) & 0x400):
            raise ValueError(t('Lien ou jonction non autorisé : {chemin}', chemin=partie))


def destination_libre(copie, destination):
    """Premier nom libre, numéroté comme les commandes Excel ; None si ce contenu est déjà blanchi."""
    candidat, numero = destination, 2
    while True:
        verifier_chemin(candidat)
        if not candidat.exists():
            return candidat
        if candidat.is_file() and filecmp.cmp(copie, candidat, shallow=False):
            return None
        candidat = destination.with_name(destination.stem + ' (' + str(numero) + ')' + destination.suffix)
        numero += 1


def copier_selection(identifiant, base, lignes):
    resultat = dict(copies=0, erreurs=[])
    reussies = set()
    try:
        config, travail, _, sortie = chemins_site(identifiant, base)
        source = sortie / '_Fichiers Suspects Arborescence - Scan fichiers'
        brut = Path(config.REPERTOIRE_BLANCHIS).expanduser()
        blanchis = brut if brut.is_absolute() else travail / brut
        verifier_chemin(blanchis)
        blanchis = blanchis.resolve()
        if blanchis == travail or not blanchis.is_relative_to(travail):
            raise ValueError(t('Le blanchiment doit se trouver dans la zone fantôme.'))
        site = Path(config.REPERTOIRE_SITE_PIRATE)
        site = (site if site.is_absolute() else travail / site).resolve()
        for autre in (site, sortie.parent):
            if blanchis == autre or blanchis.is_relative_to(autre) or autre.is_relative_to(blanchis):
                raise ValueError(t('Les répertoires du site, des diagnostics et du blanchiment doivent être distincts.'))
    except (OSError, ValueError) as exc:
        resultat['erreurs'].append(str(exc))
        return resultat
    for relatif, affichee in dict.fromkeys(tuple(ligne) for ligne in lignes):
        temporaire = None
        try:
            rel = Path(relatif)
            windows = PureWindowsPath(relatif)
            if (not relatif or rel.is_absolute() or windows.drive or windows.root
                    or '..' in windows.parts or ':' in relatif or rel == Path('.')):
                raise ValueError(t('Chemin relatif non valide.'))
            depart, destination = source / rel, blanchis / rel
            verifier_chemin(depart)
            verifier_chemin(destination)
            if not depart.resolve().is_relative_to(source.resolve()):
                raise ValueError(t('Source hors du répertoire des fichiers suspects.'))
            if not destination.resolve().is_relative_to(blanchis):
                raise ValueError(t('Destination hors du répertoire de blanchiment.'))
            if not Path(affichee).is_absolute() or Path(affichee) != destination:
                raise ValueError(t('Destination différente des paramètres de la zone fantôme\u00a0; actualisez les résultats.'))
            if not depart.is_file():
                raise ValueError(t('Fichier suspect absent ou non valide.'))
            destination.parent.mkdir(parents=True, exist_ok=True)
            verifier_chemin(destination)
            fd, nom = tempfile.mkstemp(prefix='.ghostrider-', suffix='.tmp', dir=destination.parent)
            os.close(fd)
            temporaire = Path(nom)
            shutil.copy2(depart, temporaire)
            verifier_chemin(depart)
            # Le répertoire est commun aux sites : ne jamais remplacer un autre contenu déjà blanchi.
            finale = destination_libre(temporaire, destination)
            if finale is not None:
                os.replace(temporaire, finale)
            resultat['copies'] += 1
            reussies.add((relatif, affichee))
        except (OSError, ValueError) as exc:
            resultat['erreurs'].append(str(relatif) + ' : ' + str(exc))
        finally:
            if temporaire is not None and temporaire.exists():
                try:
                    # copy2 peut avoir conservé l'attribut lecture seule de la source.
                    temporaire.chmod(stat.S_IWRITE | stat.S_IREAD)
                    temporaire.unlink()
                except OSError as exc:
                    resultat['erreurs'].append(t('Nettoyage du fichier temporaire {chemin}\u00a0: {erreur}', chemin=temporaire, erreur=exc))
    if reussies:
        try:
            retirer_lignes(sortie / CLASSEUR, reussies)
        except Exception as exc:
            resultat['erreurs'].append(t('Copies réalisées, mais mise à jour du classeur de gestion échouée\u00a0: {erreur}', erreur=exc))
    return resultat


def retirer_lignes(classeur, reussies):
    """Retirer uniquement les copies réussies et publier le classeur atomiquement."""
    verifier_chemin(classeur)
    livre = None
    temporaire = None
    try:
        livre = load_workbook(classeur, keep_links=False)
        feuille = livre.worksheets[0]
        if tuple(feuille.cell(1, c).value for c in (1, 2)) != COLONNES:
            raise ValueError(t('Colonnes du classeur de gestion incompatibles.'))
        # Descendre pour ne pas décaler les numéros des lignes encore à retirer.
        # Des lignes voisines partent ensemble : un groupe de milliers de fichiers reste rapide.
        fin = None
        for numero in range(feuille.max_row, 0, -1):
            retirer = numero > 1 and tuple('' if feuille.cell(numero, c).value is None else str(feuille.cell(numero, c).value)
                                           for c in (1, 2)) in reussies
            if retirer:
                fin = fin or numero
            elif fin is not None:
                feuille.delete_rows(numero + 1, fin - numero)
                fin = None
        if feuille.auto_filter.ref:
            feuille.auto_filter.ref = f'A1:{feuille.cell(1, feuille.max_column).column_letter}{max(1, feuille.max_row)}'
        fd, nom = tempfile.mkstemp(prefix='.ghostrider-gestion-', suffix='.xlsx', dir=classeur.parent)
        os.close(fd)
        temporaire = Path(nom)
        livre.save(temporaire)
        livre.close()
        livre = None
        verifier_chemin(classeur)
        os.replace(temporaire, classeur)
    finally:
        if livre is not None:
            livre.close()
        if temporaire is not None and temporaire.exists():
            temporaire.unlink()
