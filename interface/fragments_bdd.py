"""Recherche de fragments suspects dans une valeur lue en base : code, scripts, cadres, contenus cachés et spam."""
from bisect import bisect_right
from collections import namedtuple
import html
import json
import re
from urllib.parse import urlsplit

from modules.audit_bdd import MOTIF_SECRET, MOTIF_SECRET_STRUCTURE
from modules.motifs_recherche import FAMILLES_FRAGMENTS_BDD, MOTIFS_BDD, MOTS_DE_SPAM_BDD, MOTS_DE_SPAM_DIFFERENTS_BDD

FORCES = ('Forte', 'Moyenne', 'Faible')
FAMILLES = {famille: (categorie, force) for famille, categorie, force in FAMILLES_FRAGMENTS_BDD}
# Cas ajouté par la recherche : un code affiché comme du texte n'est en général pas exécuté.
CODE_AFFICHE = 'Code affiché comme du texte'
FAMILLES[CODE_AFFICHE] = ('CHAINE SUSPECTE', 'Faible')
MASQUE = '[MASQUÉ]'
LONGUEUR_EXTRAIT, LONGUEUR_FRAGMENT, PROFONDEUR_JSON = 150, 60, 5

Alerte = namedtuple('Alerte', 'familles categorie force fragments extrait')

_SECRET = re.compile(MOTIF_SECRET.pattern + r'|api.?key|mot.?de.?passe|jeton|session_?id|\bpwd\b|(?:^|[_\W]|smtp|ftp|db)pass(?:$|[_\W])', re.I)
_MOTIFS = [(famille, re.compile(motif, re.I), exiges) for famille, motif, exiges in MOTIFS_BDD]
_SPAM = [(re.compile(motif, re.I), exiges) for motif, exiges in MOTS_DE_SPAM_BDD]
# Une seule passe suffit à écarter la plupart des petites valeurs, sans essayer chaque motif.
_TOUJOURS = [motif for *_, motif, exiges in _MOTIFS + _SPAM if not exiges]
_INDICES = re.compile('|'.join(sorted({re.escape(exige) for *_, exiges in _MOTIFS + _SPAM for exige in exiges} | {'<', 'createelement', 'location'})))
PETITE_VALEUR = 5000
# Mot d'un filtre, comme « .*crypto.*|.*bitcoin.*| » : le site s'en protège, il ne le publie pas.
_AVANT_DANS_UN_FILTRE, _APRES_DANS_UN_FILTRE = re.compile(r'(\|)?[\s(^]*\.\*\s*$'), re.compile(r'\s*\.\*[\s)]*(\|)?')
_SIGNATURE_DE_FILTRE = 'we have hacked'
_URL = r'(?:https?:)?//[^\s"\'<>\\)]+'
# Une balise entière : un chevron placé entre guillemets n'en marque pas la fin.
_BALISE = re.compile(r'<([a-z][\w:-]*)([^"\'<>]*(?:(?:"[^"]{0,20000}"|\'[^\']{0,20000}\')[^"\'<>]*)*)>', re.I)
_ATTRIBUT = re.compile(r'([^\s"\'=/<>]+)(?:\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'>]+)))?')
# Les autres balises n'ont pas besoin d'être décomposées.
_A_LIRE = re.compile(r'style|hidden|on[a-z]+\s*=|script|&', re.I)
_ACTIONS = re.compile(r'on(?:error|load|mouse(?:over|enter|move)|focus(?:in)?|pageshow|toggle|begin|animation(?:start|end)|transitionend|pointer(?:enter|over)|hashchange)', re.I)
_JAVASCRIPT_COURANT = re.compile(r'javascript:(?:void\(?0?\)?|;|//|(?:window\.)?(?:history\.(?:back\(\)|go\(-?\d+\))|print\(\)|close\(\))|returnfalse)*;?', re.I)
_SCRIPT_NON_EXECUTE = re.compile(r'json|template|x-tmpl|handlebars|mustache', re.I)
_HORS_ECRAN = re.compile(r'(?<![\w-])(?:left|top|right|text-indent|margin-left|margin-top)\s*:\s*-\d{3,}', re.I)
_INVISIBLE = re.compile(r'(?<![\w-])(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0?\.?0+\s*(?:;|!|$)|(?:font-size|width|height)\s*:\s*[01](?:px|pt|em|rem|%)?\s*(?:;|!|$))', re.I)
_LIEN = re.compile(r'<a\b[^<>]{0,2000}?\bhref\s*=\s*["\']?\s*(' + _URL + ')', re.I)
_CREATION_SCRIPT = re.compile(r'\bcreateElement\s*\(\s*["\']script["\']\s*\)', re.I)
_CHANGEMENT_ADRESSE = re.compile(r'(?<![\w$-])(?:(?:window|document|top|self|parent)\s*\.\s*)*location\s*(?:\.\s*href\s*)?(?:=|\.\s*(?:replace|assign)\s*\()\s*["\'](' + _URL + ')', re.I)
_ECHAPPEMENT = re.compile(r'\\u00([2-7][0-9a-f])|\\([/"\'])', re.I)


def domaine_ascii(nom):
    nom = nom.strip().strip('.').lower()
    try:
        nom = nom.encode('idna').decode('ascii')
    except UnicodeError:
        pass
    return nom.removeprefix('www.')


def hote(adresse):
    """Domaine d'une adresse absolue, sinon une chaîne vide."""
    adresse = re.sub(r'[\t\r\n]', '', adresse).strip().replace('\\', '/')
    try:
        return domaine_ascii(urlsplit(adresse if not adresse.startswith('//') else 'https:' + adresse).hostname or '')
    except ValueError:
        return ''


def est_secret(nom):
    return bool(_SECRET.search(str(nom)))


class Domaines:
    """Domaine du site et domaines de confiance, sous-domaines compris."""
    def __init__(self, domaines=()):
        self.connus = {domaine_ascii(nom) for nom in domaines if nom and nom.strip()}

    def externe(self, adresse):
        nom = hote(adresse)
        return nom if nom and not any(nom == connu or nom.endswith('.' + connu) for connu in self.connus) else ''


def _attributs(contenu):
    trouves = {}
    for nom, *valeurs in _ATTRIBUT.findall(contenu):
        # Comme un navigateur, garder le premier attribut de même nom.
        trouves.setdefault(nom.lower(), html.unescape(next((v for v in valeurs if v), '')).strip())
    return trouves


def _nul(valeur):
    return bool(re.fullmatch(r'[01](?:px)?', valeur.strip(), re.I))


def _balises(texte, domaines):
    for balise in _BALISE.finditer(texte):
        nom, contenu = balise[1].lower(), balise[2]
        if nom not in ('script', 'iframe', 'object', 'embed', 'meta') and not _A_LIRE.search(contenu):
            continue
        attributs = _attributs(contenu)
        if nom == 'script':
            source = attributs.get('src') or attributs.get('href') or attributs.get('xlink:href')
            if source:
                if domaines.externe(source):
                    yield 'Script externe', balise.start(), balise[0]
            elif not _SCRIPT_NON_EXECUTE.search(attributs.get('type', '')):
                fin = texte.find('</script', balise.end(), balise.end() + 200)
                # Une balise vide n'exécute rien.
                if fin < 0 or texte[balise.end():fin].strip():
                    yield 'Script intégré', balise.start(), texte[balise.start():balise.end() + 40]
        style = attributs.get('style', '')
        cache = bool(style and (_HORS_ECRAN.search(style) or _INVISIBLE.search(style)))
        if nom in ('iframe', 'object', 'embed'):
            source = attributs.get('src') or attributs.get('data') or ''
            if (cache or 'hidden' in attributs or _nul(attributs.get('width', '')) or _nul(attributs.get('height', ''))) \
                    and (not hote(source) or domaines.externe(source)) and (source or 'srcdoc' in attributs):
                yield 'Cadre caché', balise.start(), balise[0]
        elif cache or (nom != 'input' and 'hidden' in attributs):
            liens = [attributs.get('href', '')] if nom == 'a' else _LIEN.findall(texte, balise.end(), balise.end() + 2000)
            if any(domaines.externe(html.unescape(lien)) for lien in liens):
                yield 'Contenu caché', balise.start(), balise[0]
        for attribut, valeur in attributs.items():
            if _ACTIONS.fullmatch(attribut) and valeur:
                yield 'Action dans une balise', balise.start(), attribut + '=' + valeur
            elif attribut in ('href', 'src', 'action', 'formaction', 'xlink:href', 'data', 'srcdoc'):
                # Un navigateur ignore les espaces et caractères de contrôle placés dans « javascript: ».
                compact = re.sub(r'[\x00-\x20]', '', valeur)
                if compact[:11].lower() == 'javascript:' and not _JAVASCRIPT_COURANT.fullmatch(compact):
                    yield 'Action dans une balise', balise.start(), valeur
        if nom == 'meta' and attributs.get('http-equiv', '').lower() == 'refresh':
            adresse = re.search(r'url\s*=\s*["\']?\s*(.+)', attributs.get('content', ''), re.I)
            if adresse and domaines.externe(adresse[1]):
                yield 'Redirection', balise.start(), balise[0]


def _possible(exiges, minuscules):
    return not exiges or any(exige in minuscules for exige in exiges)


def _dans_un_filtre(texte, trouve):
    avant = _AVANT_DANS_UN_FILTRE.search(texte, max(0, trouve.start() - 20), trouve.start())
    apres = avant and _APRES_DANS_UN_FILTRE.match(texte, trouve.end())
    return bool(apres and (avant[1] or apres[1]))


def _hors_filtre(motif, texte):
    """Première occurrence qui n'est pas un mot d'un filtre."""
    return next((trouve for trouve in motif.finditer(texte) if not _dans_un_filtre(texte, trouve)), None)


def _chercher(texte, domaines):
    """Fragments d'un texte : (famille, position, contenu trouvé)."""
    minuscules = texte.lower()
    if len(texte) < PETITE_VALEUR and not _INDICES.search(minuscules) and not any(motif.search(texte) for motif in _TOUJOURS):
        return
    for famille, motif, exiges in _MOTIFS:
        trouve = _possible(exiges, minuscules) and (_hors_filtre(motif, texte) if motif.pattern == _SIGNATURE_DE_FILTRE else motif.search(texte))
        if trouve:
            yield famille, trouve.start(), trouve[0]
    if '<' in texte:
        yield from _balises(texte, domaines)
    if 'createelement' in minuscules:
        for creation in _CREATION_SCRIPT.finditer(texte):
            adresses = re.finditer(_URL, texte[creation.end():creation.end() + 1500])
            adresse = next((a[0] for a in adresses if domaines.externe(a[0])), None)
            if adresse:
                yield 'Script externe', creation.start(), creation[0] + ' ' + adresse
                break
    if 'location' in minuscules:
        for changement in _CHANGEMENT_ADRESSE.finditer(texte):
            if domaines.externe(changement[1]):
                yield 'Redirection', changement.start(), changement[0]
    mots = {}
    for motif, exiges in _SPAM:
        trouve = _possible(exiges, minuscules) and _hors_filtre(motif, texte)
        if trouve:
            mots.setdefault(trouve[0].strip().lower(), trouve)
    if len(mots) >= MOTS_DE_SPAM_DIFFERENTS_BDD:
        for trouve in mots.values():
            yield 'Vocabulaire de spam', trouve.start(), trouve[0].strip()


def _feuilles(donnees, secret=False, profondeur=0):
    """Textes d'une structure JSON, avec l'indication d'un nom évoquant un secret."""
    if isinstance(donnees, dict):
        nomme = any(isinstance(donnees.get(cle), str) and est_secret(donnees[cle]) for cle in ('configkey', 'key', 'name'))
        for cle, valeur in donnees.items():
            yield cle, False
            yield from _feuilles(valeur, secret or est_secret(cle) or (nomme and cle.lower() in ('value', 'configvalue', 'data')), profondeur)
    elif isinstance(donnees, list):
        for valeur in donnees:
            yield from _feuilles(valeur, secret, profondeur)
    elif isinstance(donnees, str):
        interne = _lire_json(donnees) if profondeur < PROFONDEUR_JSON else None
        if interne is None:
            yield donnees, secret
        else:
            yield from _feuilles(interne, secret, profondeur + 1)


def _lire_json(texte):
    debut = texte.lstrip()[:1]
    if debut not in ('{', '['):
        return None
    try:
        return json.loads(texte)
    except (ValueError, RecursionError):
        return None


def _extrait(texte, position, longueur_trouvee):
    marge = max(0, LONGUEUR_EXTRAIT - min(longueur_trouvee, LONGUEUR_EXTRAIT)) // 3
    debut = max(0, position - marge)
    fin = debut + LONGUEUR_EXTRAIT
    # Un nom de secret placé juste avant l'extrait suffit à le masquer.
    if MOTIF_SECRET_STRUCTURE.search(texte, max(0, debut - LONGUEUR_EXTRAIT), fin):
        return MASQUE
    return ('…' if debut else '') + _nettoyer(texte[debut:fin]) + ('…' if fin < len(texte) else '')


def _nettoyer(texte):
    return ' '.join(re.sub(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', ' ', texte).split())


def _versions(valeur):
    """Formes à inspecter : texte lu ou contenu du JSON, puis forme décodée si elle diffère."""
    structure = _lire_json(valeur)
    if structure is not None:
        try:
            feuilles = list(_feuilles(structure))
        except RecursionError:
            structure = None
    if structure is None:
        yield valeur, [0], [False], False
        decodee = _ECHAPPEMENT.sub(lambda t: chr(int(t[1], 16)) if t[1] else t[2], valeur) if '\\' in valeur else valeur
        if decodee != valeur:
            yield decodee, [0], [False], False
    else:
        debuts, position = [], 0
        for texte, _ in feuilles:
            debuts.append(position)
            position += len(texte) + 1
        decodee = '\n'.join(texte for texte, _ in feuilles)
        yield decodee, debuts or [0], [secret for _, secret in feuilles] or [False], False
    if '&lt;' in decodee.lower() or '&#' in decodee:
        affichee = html.unescape(decodee)
        if affichee != decodee:
            yield affichee, [0], [False], True


def analyser(valeur, domaines, secret=False):
    """Alerte regroupant tous les fragments d'une valeur, ou None."""
    trouves, meilleur = {}, None
    for texte, debuts, secrets, affiche in _versions(valeur):
        for famille, position, contenu in _chercher(texte, domaines):
            if affiche:
                # Ce qui est déjà signalé sous sa vraie forme ne l'est pas une seconde fois.
                if famille in trouves or FAMILLES[famille][1] == 'Faible':
                    continue
                famille = CODE_AFFICHE
            fragments, feuille = trouves.setdefault(famille, []), bisect_right(debuts, position) - 1
            contenu_propre = _nettoyer(contenu)
            contenu_propre = contenu_propre[:LONGUEUR_FRAGMENT] + ('…' if len(contenu_propre) > LONGUEUR_FRAGMENT else '')
            masque = secret or secrets[feuille]
            if len(fragments) < 5 and contenu_propre not in fragments and not masque:
                fragments.append(contenu_propre)
            rang = (FORCES.index(FAMILLES[famille][1]), affiche)
            if meilleur is None or rang < meilleur[0]:
                fin = debuts[feuille + 1] - 1 if feuille + 1 < len(debuts) else len(texte)
                meilleur = (rang, famille, texte[debuts[feuille]:fin], position - debuts[feuille], len(contenu), masque)
    if meilleur is None:
        return None
    _, principale, texte, position, longueur, masque = meilleur
    familles = sorted(trouves, key=lambda nom: (nom != principale, FORCES.index(FAMILLES[nom][1])))
    fragments = list(dict.fromkeys(fragment for nom in familles for fragment in trouves[nom]))
    extrait = MASQUE if masque else _extrait(texte, position, longueur)
    # Un fragment peut lui-même citer un secret, comme l'adresse d'un script avec son jeton.
    fragments = [MASQUE if MOTIF_SECRET_STRUCTURE.search(fragment) else fragment for fragment in fragments] or [MASQUE]
    categorie, force = FAMILLES[principale]
    return Alerte(tuple(familles), categorie, force, tuple(dict.fromkeys(fragments)), extrait)
