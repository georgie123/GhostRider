"""Restitution des audits : masquage des secrets et couverture des exports."""
import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlparse


MOTIF_SECRET = re.compile(r'password|passwd|secret|token|salt|credential|series|otpkey|private.?key|reset.?key', re.I)
MOTIF_SECRET_STRUCTURE = re.compile(r'(?:' + MOTIF_SECRET.pattern + r''')[^:\s"'<>]*["']?\s*[:=;>]''', re.I)


def ValeurAudit(valeur, colonne=None):
    """Masquer selon le champ d'origine, même après projection SQL en __valeur."""
    if colonne is not None and MOTIF_SECRET.search(str(colonne)):
        return '[MASQUÉ]'
    if isinstance(valeur, str):
        try:
            structure = json.loads(valeur)
        except (ValueError, TypeError):
            structure = None
        if isinstance(structure, (dict, list)):
            return json.dumps(RetirerSecrets(structure), ensure_ascii=False)
        # JSON malformé, sérialisation PHP, URL ou texte portant un secret nommé :
        # masquer l'extrait entier plutôt que tenter un décodage risqué/incomplet.
        if MOTIF_SECRET_STRUCTURE.search(valeur):
            return '[MASQUÉ : contenu avec champ d’authentification]'
    return RetirerSecrets(valeur) if isinstance(valeur, (dict, list, tuple)) else valeur


def RetirerSecrets(donnees, colonneValeur=None):
    if hasattr(donnees, 'columns'):
        restitution = donnees.drop(columns=[nom for nom in donnees.columns if MOTIF_SECRET.search(str(nom))]).copy()
        cles = [nom for nom in ('configkey', 'key', 'name') if nom in donnees.columns]
        sensibles = donnees[cles].apply(lambda ligne: any(MOTIF_SECRET.search(str(v)) for v in ligne), axis=1) if cles else None
        for nom in restitution.columns:
            restitution[nom] = restitution[nom].map(lambda valeur: ValeurAudit(valeur, colonneValeur if nom == '__valeur' else nom))
            if sensibles is not None and str(nom).lower() in {'value', 'configvalue', 'data'}:
                restitution.loc[sensibles, nom] = '[MASQUÉ]'
        return restitution
    if isinstance(donnees, dict):
        # Les tables clé/valeur (preferences, appconfig…) transportent le nom
        # sensible dans une cellule et non dans le nom de la colonne SQL.
        champSecret = any(MOTIF_SECRET.search(str(donnees.get(nom, ''))) for nom in ('configkey', 'key', 'name'))
        return {cle: ('[MASQUÉ]' if champSecret and str(cle).lower() in {'value', 'configvalue', 'data'} else ValeurAudit(valeur, cle))
                for cle, valeur in donnees.items() if not MOTIF_SECRET.search(str(cle))}
    if isinstance(donnees, (list, tuple)):
        return type(donnees)(RetirerSecrets(valeur) for valeur in donnees)
    return donnees


def ExporterAudit(chemin, feuilles):
    import pandas as pd
    from .fonctions_generiques import exporterExcelMisEnForme
    restitution = {nom: RetirerSecrets(donnees) for nom, donnees in feuilles.items()}
    # Appliquer le contrôle clé/valeur également aux lignes des DataFrames.
    for nom, donnees in restitution.items():
        if not donnees.empty and any(c in donnees.columns for c in ('configkey', 'key', 'name')):
            restitution[nom] = pd.DataFrame([RetirerSecrets(ligne) for ligne in donnees.to_dict('records')], columns=donnees.columns)
    restitution['Couverture des exports'] = pd.DataFrame([
        {'Onglet': nom, 'Lignes exportées': len(donnees),
         'Colonnes retirées': ', '.join(str(c) for c in feuilles[nom].columns if c not in donnees.columns),
         'Portée': 'Résultat de la requête ; secrets masqués ; consulter les limites et erreurs du rapport TXT/SQL'}
        for nom, donnees in restitution.items()])
    exporterExcelMisEnForme(chemin, restitution)


def ScriptsExternes(contenu, domaine, domainesAutorises=()):
    autorises = {nom.lower().removeprefix('www.') for nom in (domaine, *domainesAutorises) if nom}
    sources = []

    class Lecteur(HTMLParser):
        def handle_starttag(self, balise, attributs):
            if balise != 'script':
                return
            source = dict(attributs).get('src') or ''
            hote = urlparse('https:' + source if source.startswith('//') else source).hostname
            if hote and hote.lower().removeprefix('www.') not in autorises:
                sources.append(source)

    Lecteur().feed(html.unescape(str(contenu)).replace('\\/', '/').replace('\\"', '"'))
    return sources
