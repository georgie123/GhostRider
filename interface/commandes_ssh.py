"""Production locale des blocs à coller ; aucune connexion ni exécution SSH."""
import os
from pathlib import Path, PureWindowsPath
import tempfile
import uuid

from interface.analyses import chemins_site, lire_analyses
from interface.blanchiment import verifier_chemin
from modules import sp_scan

NOMS = ('ScanPur - Nettoyage.ztxt', 'ScanPur - Htaccess.ztxt')


def cible_relative(texte):
    windows = PureWindowsPath(texte)
    chemin = texte.replace('\\', '/')
    parties = chemin.split('/')
    if (not texte or windows.drive or windows.root or ':' in texte
            or any(p in ('', '.', '..') for p in parties)
            or any(ord(c) < 32 or ord(c) == 127 for c in texte)):
        raise ValueError('Chemin relatif non valide : ' + repr(texte))
    if chemin in sp_scan.FICHIERS_PROTEGES or chemin == '.htaccess':
        raise ValueError('Fichier protégé : ' + chemin)
    return chemin


def bloc_a_coller(elements, htaccess=False):
    """Réutiliser le gabarit autonome ; seule son enveloppe interactive change."""
    nom = NOMS[int(htaccess)]
    entete = ('# Se placer à la racine du site dans un terminal Bash connecté en SSH.\n'
              '# Prérequis : Bash, commandes usuelles (mv, cp, mkdir, chmod, date, dirname, cat),\n'
              '# droits sur les fichiers du site et écriture dans le répertoire personnel ($HOME).\n'
              '# Copier-coller le bloc complet ci-dessous. Simulation puis confirmation CONFIRMER.\n'
              '# Aucun fichier auxiliaire, Python ou GhostRider nécessaire sur le serveur.\n')
    if not elements:
        return entete + "( printf '%s\\n' 'Aucune cible sélectionnée pour ce traitement. Aucune modification.' )\n"
    generateur = sp_scan.genererScriptSSHHtaccess if htaccess else sp_scan.genererScriptSSH
    script = generateur(Path(nom), elements, 'SÉLECTION NETTOYAGES SCANPUR', retourner_contenu=True)
    # Le script est fourni sur stdin : la réponse humaine doit venir du terminal.
    script = script.replace(' REPONSE\n', ' REPONSE < /dev/tty\n')
    # Ne jamais suivre un lien du site vers une autre arborescence sur le serveur.
    garde = '''    if ! chemin_autorise "$CHEMIN_RELATIF"; then
        journaliser "[IGNORÉ - CHEMIN OU LIEN NON AUTORISÉ] $CHEMIN_RELATIF"
        continue
    fi
'''
    marqueur = 'for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do\n    if'
    script = script.replace(marqueur, 'for CHEMIN_RELATIF in "${ELEMENTS[@]}"; do\n' + garde + '    if')
    script = script.replace('mkdir -p "$DOSSIER_QUARANTAINE"\n',
                            'mkdir -p "$DOSSIER_QUARANTAINE" || return 1\n')
    # Les consignes autonomes de relance d'un fichier .sh ne concernent pas le collage.
    script = '\n'.join(l for l in script.splitlines() if not l.startswith('# USAGE '))
    script = script.replace('Aucune modification effectuée. Relancez avec --executer pour appliquer.',
                            'Fin de la simulation. Confirmation requise pour appliquer.')
    delimiteur = 'SCANPUR_' + uuid.uuid4().hex
    protection = '''chemin_autorise() {
    local P="$1" PARTIE CUMUL=""
    [[ -n "$P" && "$P" != /* ]] || return 1
    local -a PARTIES
    IFS='/' read -r -a PARTIES <<< "$P"
    for PARTIE in "${PARTIES[@]}"; do
        [[ -n "$PARTIE" && "$PARTIE" != '.' && "$PARTIE" != '..' ]] || return 1
        CUMUL="${CUMUL:+$CUMUL/}$PARTIE"
        [[ ! -L "$CUMUL" ]] || return 1
    done
}
'''
    # Sous-shell : les exit, cd et options du gabarit ne touchent pas le terminal humain.
    return (entete + "(\nbash -s -- <<'" + delimiteur + "'\n" + protection
            + 'traiter_selection() {\n' + script + '\n}\n'
            + 'traiter_selection || exit 1\n'
            + 'if [[ ! -r /dev/tty ]]; then\n'
            + '    echo "Terminal interactif requis. Aucune modification."; exit 1\nfi\n'
            + 'traiter_selection --executer\n' + delimiteur + '\n)\n')


def produire_commandes(identifiant, base, lignes):
    resultat = dict(produits=[], erreurs=[], dossier=None)
    try:
        if not lignes:
            raise ValueError('Cochez au moins un fichier dans Nettoyages.')
        courant = lire_analyses(identifiant, base)
        if courant['erreur']:
            raise ValueError(courant['message'])
        presentes = {tuple(ligne) for ligne in courant['lignes']}
        cibles = [[], []]
        for ligne in dict.fromkeys(tuple(ligne) for ligne in lignes):
            if ligne not in presentes:
                raise ValueError('La sélection a changé ; actualisez les résultats.')
            try:
                relatif = cible_relative(ligne[0])
                cibles[int(relatif.rsplit('/', 1)[-1] == '.htaccess')].append(relatif)
            except ValueError as exc:
                resultat['erreurs'].append(str(exc))
        if not any(cibles):
            raise ValueError('Aucune cible sélectionnée admissible. Aucun fichier produit.')
        sortie = chemins_site(identifiant, base)[3]
        verifier_chemin(sortie)
        sortie.mkdir(parents=True, exist_ok=True)
        resultat['dossier'] = sortie
        for nom, elements, htaccess in zip(NOMS, cibles, (False, True)):
            temporaire = None
            try:
                destination = sortie / nom
                verifier_chemin(destination)
                contenu = bloc_a_coller(sorted(set(elements)), htaccess)
                fd, chemin = tempfile.mkstemp(prefix='.ghostrider-commandes-', suffix='.tmp', dir=sortie)
                temporaire = Path(chemin)
                with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as fichier:
                    fichier.write(contenu)
                verifier_chemin(destination)
                os.replace(temporaire, destination)
                resultat['produits'].append(destination)
            except (OSError, ValueError) as exc:
                resultat['erreurs'].append(nom + ' : ' + str(exc))
            finally:
                if temporaire is not None and temporaire.exists():
                    temporaire.unlink()
    except (OSError, ValueError) as exc:
        resultat['erreurs'].append(str(exc))
    return resultat
