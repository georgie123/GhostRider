"""Référentiel figé embarqué ; aucune connexion Access à l'exécution."""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata


def cle_nom(nom):
    return ''.join(c for c in unicodedata.normalize('NFKD', nom.casefold())
                   if not unicodedata.combining(c))


def cle_version(ligne):
    # Les composantes numériques restent entières : 6.10 vient après 6.9.
    naturelle = tuple((1, int(m)) if m.isdigit() else (0, m.casefold())
                     for m in re.findall(r'\d+|\D+', ligne['version']))
    return (ligne.get('date_publication') or '', naturelle)


@lru_cache(maxsize=1)
def charger():
    chemin = Path(__file__).parent / 'ressources/base_connaissance.json'
    donnees = json.loads(chemin.read_text(encoding='utf-8'))
    if donnees.get('format') != 1:
        raise ValueError('Format de la base de connaissance incompatible.')
    outils, hebergeurs = {}, {}
    for table, nom, resultat in (('outils', 'outil', outils),
                                  ('hebergeurs', 'hebergeur', hebergeurs)):
        ids = set()
        for ligne in donnees[table]:
            if not ligne[nom] or ligne[nom] in resultat or ligne['id'] in ids:
                raise ValueError('Doublon ou nom vide dans ' + table)
            ids.add(ligne['id'])
            resultat[ligne[nom]] = []
    for table, parents, cle, champ, resultat in (
        ('outils_versions', 'outils', 'id_outil', 'version', outils),
        ('hebergeurs_formules', 'hebergeurs', 'id_hebergeur', 'formule', hebergeurs),
    ):
        noms = {r['id']: r['outil' if parents == 'outils' else 'hebergeur'] for r in donnees[parents]}
        ids, valeurs = set(), set()
        for ligne in donnees[table]:
            identite = (ligne[cle], ligne[champ])
            if (ligne[cle] not in noms or not ligne[champ] or identite in valeurs
                    or ligne['id'] in ids):
                raise ValueError('Relation ou doublon invalide dans ' + table)
            valeurs.add(identite)
            ids.add(ligne['id'])
            resultat[noms[ligne[cle]]].append(ligne)
        for nom, lignes in resultat.items():
            lignes.sort(key=cle_version if champ == 'version' else lambda r: cle_nom(r[champ]),
                        reverse=champ == 'version')
            resultat[nom] = tuple(r[champ] for r in lignes)
    return outils, hebergeurs
