"""Langue de l'interface. Le texte français du code sert de clé de traduction."""
import json
import os
from pathlib import Path
import tempfile

LANGUES = {'fr': 'Français', 'en': 'English'}
DEFAUT = 'fr'
NOM_PREFERENCE = 'interface.json'

_langue = DEFAUT
_traductions = {}


def charger_traductions(code):
    """Le français n'a pas de fichier : les textes du code sont utilisés tels quels."""
    if code == DEFAUT:
        return {}
    fichier = Path(__file__).parent / 'ressources/langues' / (code + '.json')
    return json.loads(fichier.read_text(encoding='utf-8'))


def choisir(code):
    global _langue, _traductions
    _traductions = charger_traductions(code)
    _langue = code


def langue():
    return _langue


def t(texte, **valeurs):
    """Traduire un texte, puis remplir ses emplacements nommés."""
    traduit = _traductions.get(texte, texte)
    return traduit.format(**valeurs) if valeurs else traduit


def lire_preference(dossier):
    """Une préférence absente, illisible ou inconnue donne le français."""
    try:
        code = json.loads((Path(dossier) / NOM_PREFERENCE).read_text(encoding='utf-8'))['langue']
        return code if code in LANGUES else DEFAUT
    except (OSError, ValueError, KeyError, TypeError):
        return DEFAUT


def enregistrer_preference(dossier, code):
    if code not in LANGUES:
        raise ValueError('Langue inconnue : ' + repr(code))
    fd, nom = tempfile.mkstemp(prefix='.interface-', suffix='.tmp', dir=dossier)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fichier:
            json.dump({'langue': code}, fichier)
        os.replace(nom, Path(dossier) / NOM_PREFERENCE)
    except OSError:
        Path(nom).unlink(missing_ok=True)
        raise
