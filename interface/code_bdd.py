"""Code enregistré dans une base : déclencheurs, événements, procédures, fonctions, règles et vues. Il est lu, jamais exécuté."""
from collections import namedtuple
import re

from openpyxl import load_workbook

from interface.fragments_bdd import (
    CODE_AFFICHE, FAMILLES, FORCES, LONGUEUR_EXTRAIT, LONGUEUR_FRAGMENT, MASQUE, _chercher, _nettoyer, _versions, est_secret,
)
from interface.langues import t
from interface.scan_bdd import (
    ErreurBase, LiaisonPerdue, RequeteTropLongue, afficher_date, afficher_instant, afficher_nombre, nom_complet, remplir_feuille,
)
from interface.tableaux import Cellule
from modules.audit_bdd import MOTIF_SECRET_STRUCTURE
from modules.motifs_recherche import (
    MOTIFS_CODE_SQL, MOTIFS_LIGNE_DE_COMPTE_SQL, SIGNE_COMPTES_SQL, SIGNE_LANGAGE_SQL, SIGNE_TEXTE_CODE_SQL, SIGNES_CODE_SQL, TABLES_DE_COMPTES_SQL,
    TABLE_DE_COMPTES_SQL,
)

FEUILLE_CODE, FEUILLE_COUVERTURE = 'Code de la base', 'Couverture du code'
# Noms français : ils identifient aussi les colonnes du classeur.
COLONNES_AFFICHEES = ('Type', 'Nom', 'Table', 'Signes trouvés', 'Force', 'Créé le', 'Extrait')
COLONNES_CODE = ('Schéma', 'Type', 'Nom', 'Table', 'Déclenchement', 'Signes trouvés', 'Force', 'Fragments trouvés', 'Extrait', 'Longueur',
                 'Langage', 'Compte', 'Actif', 'Créé le', 'Modifié le', 'Commande de consultation')
COLONNES_COUVERTURE = ('Type', 'État', 'Nombre trouvé', 'Nombre lisible', 'Droit manquant')
LU, PARTIEL, NON_VERIFIE, ECARTE = 'Lu', 'Partiel', 'Non vérifié', 'Écarté'
DECLENCHEURS, EVENEMENTS, ROUTINES, VUES = 'Déclencheurs', 'Événements programmés', 'Procédures et fonctions', 'Vues'
DECLENCHEURS_EVENEMENT, REGLES, EXTENSIONS = 'Déclencheurs sur événement', 'Règles', 'Fonctions et vues d’extensions'
GROUPES = (DECLENCHEURS, EVENEMENTS, DECLENCHEURS_EVENEMENT, ROUTINES, REGLES, VUES)
TYPES = ('Déclencheur', 'Événement', 'Déclencheur sur événement', 'Procédure', 'Fonction', 'Règle', 'Vue', 'Vue matérialisée')
FORCES_SIGNES = dict(SIGNES_CODE_SQL)
# Traduits à l'affichage, en français dans le classeur.
BLOCAGE, ILLISIBLE = 'Blocage volontaire', 'Code non lisible pour cet utilisateur.'
COMPTE_UTILISE, AUTRE_COMPTE = 'Compte utilisé', 'Autre compte'
PLANIFICATEUR_ARRETE = 'Non\u00a0: planificateur du serveur arrêté'
# Un droit de cette liste suffit à confirmer que le code de ce type est visible.
DROITS_MYSQL = {DECLENCHEURS: ('TRIGGER',), EVENEMENTS: ('EVENT',), ROUTINES: ('EXECUTE', 'CREATE ROUTINE', 'ALTER ROUTINE'), VUES: ('SHOW VIEW',)}

SQL_COMPTE_MYSQL = 'SELECT CURRENT_USER()'
SQL_DROITS_MYSQL = '''SELECT
GRANTEE,
TABLE_SCHEMA AS nom_base,
PRIVILEGE_TYPE
FROM INFORMATION_SCHEMA.SCHEMA_PRIVILEGES
UNION ALL
SELECT
GRANTEE,
NULL AS nom_base,
PRIVILEGE_TYPE
FROM INFORMATION_SCHEMA.USER_PRIVILEGES'''
# Propre à MySQL : un droit général peut y être retiré pour une base.
SQL_REVOCATIONS_MYSQL = "SHOW VARIABLES LIKE 'partial_revokes'"
SQL_PLANIFICATEUR_MYSQL = 'SELECT @@event_scheduler'
SQL_DECLENCHEURS_MYSQL = '''SELECT
TRIGGER_NAME,
ACTION_TIMING,
EVENT_MANIPULATION,
EVENT_OBJECT_TABLE,
ACTION_STATEMENT,
DEFINER,
CREATED
FROM INFORMATION_SCHEMA.TRIGGERS
WHERE TRIGGER_SCHEMA = %s
ORDER BY TRIGGER_NAME'''
SQL_EVENEMENTS_MYSQL = '''SELECT
EVENT_NAME,
STATUS,
EXECUTE_AT,
INTERVAL_VALUE,
INTERVAL_FIELD,
EVENT_DEFINITION,
DEFINER,
CREATED,
LAST_ALTERED
FROM INFORMATION_SCHEMA.EVENTS
WHERE EVENT_SCHEMA = %s
ORDER BY EVENT_NAME'''
SQL_ROUTINES_MYSQL = '''SELECT
ROUTINE_NAME,
ROUTINE_TYPE,
ROUTINE_DEFINITION,
DEFINER,
CREATED,
LAST_ALTERED
FROM INFORMATION_SCHEMA.ROUTINES
WHERE ROUTINE_SCHEMA = %s
ORDER BY ROUTINE_NAME'''
SQL_VUES_MYSQL = '''SELECT
TABLE_NAME,
VIEW_DEFINITION,
DEFINER
FROM INFORMATION_SCHEMA.VIEWS
WHERE TABLE_SCHEMA = %s
ORDER BY TABLE_NAME'''

# Le code installé par une extension est compté, pas lu. Un agrégat n'a pas de code : la fonction qu'il appelle est lue.
SQL_ROUTINES_POSTGRESQL = '''SELECT
d.est_extension,
n.nspname AS nom_schema,
p.proname AS nom,
TO_JSONB(p) ->> 'prokind' AS genre,
l.lanname AS langage,
NOT l.lanpltrusted AS est_sans_restriction,
CASE WHEN NOT d.est_extension THEN pg_catalog.pg_get_functiondef(p.oid) END AS code,
pg_catalog.pg_get_userbyid(p.proowner) = CURRENT_USER AS est_du_compte,
FORMAT('%I.%I(%s)', n.nspname, p.proname, pg_catalog.oidvectortypes(p.proargtypes)) AS designation
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n
ON n.oid = p.pronamespace
JOIN pg_catalog.pg_language l
ON l.oid = p.prolang
CROSS JOIN LATERAL (
SELECT EXISTS (
SELECT 1
FROM pg_catalog.pg_depend e
WHERE e.classid = CAST('pg_catalog.pg_proc' AS REGCLASS)
AND e.objid = p.oid
AND e.deptype = 'e'
) AS est_extension
) d
WHERE n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
AND NOT EXISTS (
SELECT 1
FROM pg_catalog.pg_aggregate a
WHERE a.aggfnoid = p.oid
)
ORDER BY n.nspname, p.proname, p.oid'''
# Un déclencheur PostgreSQL appelle une fonction : son code est celui de cette fonction.
SQL_DECLENCHEURS_POSTGRESQL = '''SELECT
n.nspname AS nom_schema,
t.tgname AS nom,
c.relname AS nom_table,
t.tgenabled AS etat,
pg_catalog.pg_get_triggerdef(t.oid) AS definition,
pg_catalog.pg_get_functiondef(t.tgfoid) AS code,
l.lanname AS langage,
pg_catalog.pg_get_userbyid(c.relowner) = CURRENT_USER AS est_du_compte,
FORMAT('%I.%I', n.nspname, c.relname) AS designation
FROM pg_catalog.pg_trigger t
JOIN pg_catalog.pg_class c
ON c.oid = t.tgrelid
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
JOIN pg_catalog.pg_proc p
ON p.oid = t.tgfoid
JOIN pg_catalog.pg_language l
ON l.oid = p.prolang
WHERE NOT t.tgisinternal
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
ORDER BY n.nspname, c.relname, t.tgname'''
SQL_DECLENCHEURS_EVENEMENT_POSTGRESQL = '''SELECT
e.evtname AS nom,
e.evtevent AS evenement,
e.evtenabled AS etat,
pg_catalog.pg_get_functiondef(e.evtfoid) AS code,
l.lanname AS langage,
pg_catalog.pg_get_userbyid(e.evtowner) = CURRENT_USER AS est_du_compte
FROM pg_catalog.pg_event_trigger e
JOIN pg_catalog.pg_proc p
ON p.oid = e.evtfoid
JOIN pg_catalog.pg_language l
ON l.oid = p.prolang
ORDER BY e.evtname'''
SQL_REGLES_POSTGRESQL = '''SELECT
n.nspname AS nom_schema,
r.rulename AS nom,
c.relname AS nom_table,
r.ev_enabled AS etat,
pg_catalog.pg_get_ruledef(r.oid) AS code,
pg_catalog.pg_get_userbyid(c.relowner) = CURRENT_USER AS est_du_compte,
FORMAT('%I.%I', n.nspname, c.relname) AS designation
FROM pg_catalog.pg_rewrite r
JOIN pg_catalog.pg_class c
ON c.oid = r.ev_class
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
WHERE r.rulename <> '_RETURN'
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
ORDER BY n.nspname, c.relname, r.rulename'''
SQL_VUES_POSTGRESQL = '''SELECT
d.est_extension,
n.nspname AS nom_schema,
c.relname AS nom,
c.relkind AS genre,
CASE WHEN NOT d.est_extension THEN pg_catalog.pg_get_viewdef(c.oid) END AS code,
pg_catalog.pg_get_userbyid(c.relowner) = CURRENT_USER AS est_du_compte,
FORMAT('%I.%I', n.nspname, c.relname) AS designation
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
CROSS JOIN LATERAL (
SELECT EXISTS (
SELECT 1
FROM pg_catalog.pg_depend e
WHERE e.classid = CAST('pg_catalog.pg_class' AS REGCLASS)
AND e.objid = c.oid
AND e.deptype = 'e'
) AS est_extension
) d
WHERE c.relkind IN ('v', 'm')
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
ORDER BY n.nspname, c.relname'''

Objet = namedtuple('Objet', 'schema type nom table declenchement code langage du_compte actif cree modifie commande sans_restriction',
                   defaults=('', '', None, '', '', None, '', None, None, '', False))
Examen = namedtuple('Examen', 'signes force fragments extrait')

# ---------------------------------------------------------------- Recherche dans le code

_SIGNES = [(signe, re.compile(motif, re.I)) for signe, motif in MOTIFS_CODE_SQL]
_LIGNE_DE_COMPTE = [re.compile(motif, re.I) for motif in MOTIFS_LIGNE_DE_COMPTE_SQL]
_TABLE_DE_COMPTES = re.compile(TABLES_DE_COMPTES_SQL + '$', re.I)
# UPDATE portant sur plusieurs tables : la table de comptes n'est pas forcément la première.
_UPDATE_MULTIPLE = re.compile(r'\bUPDATE\b([^;]{1,500}?)\bSET\b([^;]{1,500})', re.I)
_COMPTE_ET_ALIAS = re.compile(r'(?<![\w$`".])(' + TABLE_DE_COMPTES_SQL + r')(?:\s+(?:AS\s+)?(?!(?:JOIN|INNER|LEFT|RIGHT|CROSS|ON|SET|USING|WHERE)\b)[`"]?(\w{1,64}))?', re.I)
# Une chaîne jamais refermée va jusqu'à la fin : la rechercher depuis chaque guillemet serait interminable.
_CHAINES = {True: r"""'(?:[^'\\]|\\[\s\S]|'')*(?:'|\\?\Z)|"(?:[^"\\]|\\[\s\S]|"")*(?:"|\\?\Z)|`[^`]*(?:`|\Z)""",
            False: r"""'(?:[^']|'')*(?:'|\Z)|"(?:[^"]|"")*(?:"|\Z)|`[^`]*(?:`|\Z)"""}
_BLOC = r'/\*(?!M?!)[\s\S]*?(?:\*/|\Z)'
# MySQL exécute le contenu de /*! … */ : seules ses marques sont retirées.
_COMMENTAIRES = {False: _BLOC + r'|/\*M?!\d*|\*/|--(?=\s|$)[^\n]*|#[^\n]*', True: _BLOC + r'|--[^\n]*'}
_SANS_COMMENTAIRES = {(postgresql, echappement): re.compile('(' + chaines + ')|' + commentaires)
                      for postgresql, commentaires in _COMMENTAIRES.items() for echappement, chaines in _CHAINES.items()}
_HEXA = r"[0-9a-f]"
_TEXTE_HEXA = re.compile(r"\b(?:UNHEX\s*\(\s*'(?P<unhex>" + _HEXA + r"{8,})'\s*\)|decode\s*\(\s*E?'(?P<decode>" + _HEXA + r"{8,})'\s*,\s*'hex'\s*\)|0x(?P<zero>" + _HEXA
                         + r"{8,})\b|x'(?P<x>" + _HEXA + r"{8,})')|'\\{1,2}x(?P<octets>" + _HEXA + r"{8,})'", re.I)
_NOMBRE = r'(?:0x[0-9a-f]{1,8}|\d{1,10})'
_CARACTERES = r'\bCHA?R\s*\(\s*' + _NOMBRE + r'(?:\s*,\s*' + _NOMBRE + r')*(?:\s+USING\s+\w+)?\s*\)'
_SUITE_CARACTERES = re.compile(_CARACTERES + r'(?:\s*(?:\|\||,)\s*' + _CARACTERES + ')*', re.I)
# Une suite plus courte peut être une empreinte ou un identifiant.
HEXA_LONG, CARACTERES_LONGS = 65, 16
_CORPS_POSTGRESQL = re.compile(r'\$(?:function|procedure)x*\$\s*')
_BLOCAGE = re.compile(r"\s*(?:BEGIN\s+)?SIGNAL\s+SQLSTATE\s+(?:VALUE\s+)?'45000'\s+SET\s+MESSAGE_TEXT\s*=\s*'[^'\\<>]{0,300}'\s*;?(?:\s*END)?\s*;?\s*", re.I)
# Secrets propres au SQL : mot de passe d'un compte, adresse de connexion, clé de chiffrement.
_SECRET_SQL = re.compile(r'\bIDENTIFIED\b|://[^/\s:@]+:[^/\s@]+@|\b(?:(?:AES|DES)_(?:EN|DE)CRYPT|pgp_\w+|crypt|hmac|dblink_connect\w*)\s*\(', re.I)


def _retirer_commentaires(texte, postgresql, echappement):
    return _SANS_COMMENTAIRES[postgresql, echappement].sub(lambda trouve: trouve[1] or ' ', texte)


def _texte_des_octets(octets):
    """Texte lisible contenu dans des octets, sinon None."""
    texte = octets.replace(b'\0', b'').decode('utf-8', 'replace')
    lisibles = sum(c != '\ufffd' and (c.isprintable() or c in '\t\r\n') for c in texte)
    return texte if texte and lisibles >= .85 * len(texte) else None


def _decoder(texte):
    """Remplacer les textes codés par leur contenu ; renvoie aussi la position de ceux qui résistent, dans le texte rendu."""
    resistants, morceaux, fin, longueur = [], [], 0, 0

    def contenu(trouve):
        if trouve.re is _TEXTE_HEXA:
            chiffres = trouve['unhex'] or trouve['decode'] or trouve['zero'] or trouve['x'] or trouve['octets']
            return _texte_des_octets(bytes.fromhex('0' * (len(chiffres) % 2) + chiffres)), len(chiffres) >= HEXA_LONG
        nombres = [int(n, 0) if n[:2].lower() == '0x' else int(n) for n in re.findall(r'(?<![\w])' + _NOMBRE + r'(?!\w)', trouve[0], re.I)]
        if re.match('chr', trouve[0], re.I):
            clair = ''.join(chr(n) if n < 0x110000 else '\ufffd' for n in nombres)
            return (clair if clair.isprintable() or not clair.strip() else _texte_des_octets(clair.encode('utf-8', 'replace'))), len(nombres) >= CARACTERES_LONGS
        return _texte_des_octets(b''.join(n.to_bytes(max(1, (n.bit_length() + 7) // 8), 'big') for n in nombres)), len(nombres) >= CARACTERES_LONGS

    for trouve in sorted([*_TEXTE_HEXA.finditer(texte), *_SUITE_CARACTERES.finditer(texte)], key=lambda m: m.start()):
        if trouve.start() < fin:
            continue
        clair, long = contenu(trouve)
        avant = texte[fin:trouve.start()]
        if clair is None and long:
            resistants.append((longueur + len(avant), trouve[0]))
        remplacement = trouve[0] if clair is None else "'" + clair + "'"
        morceaux += [avant, remplacement]
        longueur += len(avant) + len(remplacement)
        fin = trouve.end()
    return ''.join(morceaux) + texte[fin:], resistants


def _signes_sql(texte, table):
    for signe, motif in _SIGNES:
        trouve = motif.search(texte)
        if trouve:
            yield signe, trouve.start(), trouve[0]
    for changement in _UPDATE_MULTIPLE.finditer(texte):
        for compte in _COMPTE_ET_ALIAS.finditer(changement[1]):
            nom = compte[2] or compte[1].rpartition('.')[2].strip('`" ')
            if re.search(r'(?:^|,)\s*[`"]?' + re.escape(nom) + r'[`"]?\s*\.\s*[`"]?\w+[`"]?\s*=', changement[2], re.I):
                yield SIGNE_COMPTES_SQL, changement.start(), changement[0]
    if table and _TABLE_DE_COMPTES.search(table):
        for motif in _LIGNE_DE_COMPTE:
            trouve = motif.search(texte)
            if trouve:
                yield SIGNE_COMPTES_SQL, trouve.start(), trouve[0]


def _fragments(texte, domaines):
    """Fragments déjà recherchés dans les tables."""
    vus = set()
    for version, _, _, affiche in _versions(texte):
        for famille, position, contenu in _chercher(version, domaines):
            if affiche:
                if famille in vus or FAMILLES[famille][1] == FORCES[-1]:
                    continue
                famille = CODE_AFFICHE
            vus.add(famille)
            yield famille, version, position, contenu


def _formes(code, postgresql):
    """Code sans commentaire, avec les textes codés décodés. Le rôle de la barre oblique inverse dépend d'un réglage du serveur."""
    formes = {}
    for echappement in ((not postgresql, postgresql) if '\\' in code else (True,)):
        texte = _retirer_commentaires(code, postgresql, echappement)
        formes.setdefault(texte)
        decode, resistants = _decoder(texte)
        formes[decode] = resistants
    return formes.items()


def _extrait(texte, position, longueur):
    marge = max(0, LONGUEUR_EXTRAIT - min(longueur, LONGUEUR_EXTRAIT)) // 3
    debut = max(0, position - marge)
    fin = debut + LONGUEUR_EXTRAIT
    # Un nom de secret voisin suffit : la valeur peut être plus loin, comme dans INSERT INTO … (password) VALUES (…).
    voisinage = texte[max(0, debut - 2 * LONGUEUR_EXTRAIT):fin + 30]
    if _a_masquer(voisinage):
        return MASQUE
    return ('…' if debut else '') + _nettoyer(texte[debut:fin]) + ('…' if fin < len(texte) else '')


def _a_masquer(texte):
    return bool(est_secret(texte) or MOTIF_SECRET_STRUCTURE.search(texte) or _SECRET_SQL.search(texte))


def examiner(objet, domaines, postgresql=False):
    """Signes suspects du code d'un objet, avec un extrait court."""
    if objet.code is None:
        return Examen((), '', (), ILLISIBLE)
    trouves, meilleur, premiere = {}, None, None

    def retenir(signe, force, texte, position, contenu):
        nonlocal meilleur
        fragments, propre = trouves.setdefault(signe, []), _nettoyer(contenu)
        propre = MASQUE if _a_masquer(contenu) else propre[:LONGUEUR_FRAGMENT] + ('…' if len(propre) > LONGUEUR_FRAGMENT else '')
        if len(fragments) < 5 and propre not in fragments:
            fragments.append(propre)
        if meilleur is None or FORCES.index(force) < meilleur[0]:
            meilleur = FORCES.index(force), signe, force, texte, position, len(contenu)

    for texte, resistants in _formes(objet.code, postgresql):
        premiere = premiere or texte
        for signe, position, contenu in _signes_sql(texte, objet.table):
            retenir(signe, FORCES_SIGNES[signe], texte, position, contenu)
        for famille, version, position, contenu in _fragments(texte, domaines):
            retenir(famille, FAMILLES[famille][1], version, position, contenu)
        for position, contenu in resistants or ():
            retenir(SIGNE_TEXTE_CODE_SQL, FORCES_SIGNES[SIGNE_TEXTE_CODE_SQL], texte, position, contenu)
    if objet.sans_restriction:
        retenir(SIGNE_LANGAGE_SQL, FORCES_SIGNES[SIGNE_LANGAGE_SQL], premiere or '', 0, objet.langage)
    if meilleur is None:
        # Le nom ne suffit pas : un pirate pourrait l'imiter.
        blocage = objet.type == TYPES[0] and objet.nom.lower().startswith('bloquer_') and _BLOCAGE.fullmatch(premiere or '')
        corps = _CORPS_POSTGRESQL.search(premiere or '') if postgresql else None
        return Examen((BLOCAGE,) if blocage else (), '', (), _extrait(premiere or '', corps.end() if corps else 0, LONGUEUR_EXTRAIT))
    _, principal, force, texte, position, longueur = meilleur
    toutes = {**FORCES_SIGNES, **{famille: valeurs[1] for famille, valeurs in FAMILLES.items()}}
    signes = tuple(sorted(trouves, key=lambda signe: (signe != principal, FORCES.index(toutes[signe]))))
    fragments = tuple(dict.fromkeys(fragment for signe in signes for fragment in trouves[signe]))
    return Examen(signes, force, fragments, _extrait(texte, position, longueur))


# ---------------------------------------------------------------- Lecture

def _texte(valeur):
    return bytes(valeur).decode('utf-8', 'replace') if isinstance(valeur, (bytes, bytearray)) else valeur


def _nom_mysql(nom):
    return '`' + nom.replace('`', '``') + '`'


def _litteral(texte):
    return "'" + texte.replace("'", "''") + "'"


def _correspond(motif, base):
    """Les droits d'une base peuvent être donnés avec les jokers de LIKE."""
    expression = ''.join(re.escape(m[1]) if m[1] else '.*' if m[0] == '%' else '.' if m[0] == '_' else re.escape(m[0])
                         for m in re.finditer(r'\\([\s\S])|[\s\S]', motif))
    return re.fullmatch(expression, base, re.I | re.S) is not None


def droits_mysql(lignes, compte, base, revocations):
    """Droits confirmés de ce compte sur cette base. Dans le doute, un droit n'est pas retenu."""
    utilisateur, _, hote = compte.rpartition('@')
    beneficiaire = "'" + utilisateur + "'@'" + hote + "'"
    generaux, bases = set(), {}
    for nom, motif, droit in lignes:
        if nom != beneficiaire:
            continue
        if motif is None:
            generaux.add(droit.upper())
        elif _correspond(motif, base):
            bases.setdefault(motif, set()).add(droit.upper())
    # Le serveur n'applique que les droits du motif le plus précis.
    exacts = [droits for motif, droits in bases.items() if re.sub(r'\\(.)', r'\1', motif).casefold() == base.casefold()]
    locaux = exacts[0] if exacts else set.intersection(*bases.values()) if bases else set()
    return locaux | (set() if revocations else generaux)


class LectureMysql:
    postgresql = False

    def __init__(self, requete, connexion):
        self.requete, self.base, self.version = requete, connexion.base, connexion.version
        self.utilisateur = str(self.requete(SQL_COMPTE_MYSQL)[0][0])
        try:
            revocations = any(str(valeur).upper() == 'ON' for _, valeur in requete(SQL_REVOCATIONS_MYSQL))
            self.droits = droits_mysql(requete(SQL_DROITS_MYSQL), self.utilisateur, self.base, revocations)
        except LiaisonPerdue:
            raise
        except (ErreurBase, RequeteTropLongue):
            self.droits = set()
        # Un droit donné par un rôle est absent de ces tables. Pour les événements, le serveur refuse cette demande si le droit manque.
        if 'EVENT' not in self.droits:
            try:
                requete('SHOW EVENTS FROM ' + _nom_mysql(self.base).replace('%', '%%') + ' LIKE %s', ('',))
                self.droits.add('EVENT')
            except LiaisonPerdue:
                raise
            except (ErreurBase, RequeteTropLongue):
                pass
        self.groupes = {DECLENCHEURS: self.declencheurs, EVENEMENTS: self.evenements, ROUTINES: self.routines, VUES: self.vues}

    def _du_compte(self, createur):
        return str(createur).rpartition('@')[0] == self.utilisateur.rpartition('@')[0]

    def manquant(self, groupe):
        attendus = DROITS_MYSQL[groupe]
        return '' if self.droits.intersection(attendus) else attendus[0]

    def droit_de_lire(self, groupe):
        """Droit qui donnerait accès au code déjà visible par son nom."""
        return 'SHOW_ROUTINE' if groupe == ROUTINES and self.version.startswith('MySQL') else ''

    def declencheurs(self):
        for nom, moment, action, table, code, createur, cree in self.requete(SQL_DECLENCHEURS_MYSQL, (self.base,)):
            yield Objet('', 'Déclencheur', nom, table, moment + ' ' + action, _texte(code), 'SQL', self._du_compte(createur), 'Oui', cree, None,
                        'SHOW CREATE TRIGGER ' + _nom_mysql(nom) + ' ;')

    def evenements(self):
        arrete = str(self.requete(SQL_PLANIFICATEUR_MYSQL)[0][0]).upper() not in ('ON', '1')
        for nom, etat, date, valeur, unite, code, createur, cree, modifie in self.requete(SQL_EVENEMENTS_MYSQL, (self.base,)):
            yield Objet('', 'Événement', nom, '', 'AT ' + str(date) if date else f'EVERY {valeur} {unite}', _texte(code), 'SQL', self._du_compte(createur),
                        'Non' if etat != 'ENABLED' else PLANIFICATEUR_ARRETE if arrete else 'Oui', cree, modifie, 'SHOW CREATE EVENT ' + _nom_mysql(nom) + ' ;')

    def routines(self):
        for nom, genre, code, createur, cree, modifie in self.requete(SQL_ROUTINES_MYSQL, (self.base,)):
            yield Objet('', 'Fonction' if genre == 'FUNCTION' else 'Procédure', nom, '', '', _texte(code), 'SQL', self._du_compte(createur), '', cree, modifie,
                        'SHOW CREATE ' + genre + ' ' + _nom_mysql(nom) + ' ;')

    def vues(self):
        for nom, code, createur in self.requete(SQL_VUES_MYSQL, (self.base,)):
            # Sans droit, le serveur renvoie un code vide.
            yield Objet('', 'Vue', nom, '', '', _texte(code) or None, 'SQL', self._du_compte(createur), '', None, None, 'SHOW CREATE VIEW ' + _nom_mysql(nom) + ' ;')


class LecturePostgresql:
    """Tout utilisateur voit la description de toute la base : aucun droit n'est à vérifier."""
    postgresql = True

    def __init__(self, requete, connexion):
        self.requete, self.extensions = requete, 0
        self.groupes = {DECLENCHEURS: self.declencheurs, DECLENCHEURS_EVENEMENT: self.declencheurs_evenement, ROUTINES: self.routines,
                        REGLES: self.regles, VUES: self.vues}

    def manquant(self, groupe): return ''
    droit_de_lire = manquant

    def routines(self):
        for extension, schema, nom, genre, langage, sans_restriction, code, du_compte, designation in self.requete(SQL_ROUTINES_POSTGRESQL):
            if extension:
                self.extensions += 1
                continue
            yield Objet(schema, 'Procédure' if genre == 'p' else 'Fonction', nom, '', '', code, langage, du_compte, '', None, None,
                        'SELECT pg_get_functiondef(' + _litteral(designation) + '::regprocedure) ;', sans_restriction)

    def declencheurs(self):
        for schema, nom, table, etat, definition, code, langage, du_compte, designation in self.requete(SQL_DECLENCHEURS_POSTGRESQL):
            moment = re.search(r'\b(?:BEFORE|AFTER|INSTEAD OF)\s.+?(?=\sON\s)', definition or '')
            yield Objet(schema, 'Déclencheur', nom, table, moment[0] if moment else '', None if code is None else (definition or '') + ' ;\n' + code, langage,
                        du_compte, 'Non' if etat == 'D' else 'Oui', None, None,
                        'SELECT pg_get_functiondef(tgfoid) FROM pg_trigger WHERE tgname = ' + _litteral(nom) + ' AND tgrelid = ' + _litteral(designation) + '::regclass ;')

    def declencheurs_evenement(self):
        for nom, evenement, etat, code, langage, du_compte in self.requete(SQL_DECLENCHEURS_EVENEMENT_POSTGRESQL):
            yield Objet('', 'Déclencheur sur événement', nom, '', evenement, code, langage, du_compte, 'Non' if etat == 'D' else 'Oui', None, None,
                        'SELECT pg_get_functiondef(evtfoid) FROM pg_event_trigger WHERE evtname = ' + _litteral(nom) + ' ;')

    def regles(self):
        for schema, nom, table, etat, code, du_compte, designation in self.requete(SQL_REGLES_POSTGRESQL):
            moment = re.search(r'\bON (SELECT|INSERT|UPDATE|DELETE) TO\b', code or '')
            yield Objet(schema, 'Règle', nom, table, moment[1] if moment else '', code, 'sql', du_compte, 'Non' if etat == 'D' else 'Oui', None, None,
                        'SELECT pg_get_ruledef(oid) FROM pg_rewrite WHERE rulename = ' + _litteral(nom) + ' AND ev_class = ' + _litteral(designation) + '::regclass ;')

    def vues(self):
        for extension, schema, nom, genre, code, du_compte, designation in self.requete(SQL_VUES_POSTGRESQL):
            if extension:
                self.extensions += 1
                continue
            yield Objet(schema, 'Vue matérialisée' if genre == 'm' else 'Vue', nom, '', '', code, 'sql', du_compte, '', None, None,
                        'SELECT pg_get_viewdef(' + _litteral(designation) + '::regclass) ;')


def _ligne(objet, examen):
    return (objet.schema, objet.type, objet.nom, objet.table, objet.declenchement, ', '.join(examen.signes), examen.force, ' | '.join(examen.fragments), examen.extrait,
            None if objet.code is None else len(objet.code), objet.langage, '' if objet.du_compte is None else COMPTE_UTILISE if objet.du_compte else AUTRE_COMPTE,
            objet.actif, objet.cree, objet.modifie, objet.commande)


def lire(session, domaines, annoncer=lambda ligne: None, arret=lambda: False):
    """Lire et examiner tout le code de la base ; un échec n'empêche pas la lecture des tables."""
    postgresql = session.acces.get('type_base') == 'postgresql'

    def requete(sql, valeurs=None):
        return session.lire(lambda lecture: lecture.connexion.requete(sql, valeurs))
    lignes, couverture, lecture, coupee, lus = [], [], None, False, 0
    prevus = (DECLENCHEURS, DECLENCHEURS_EVENEMENT, ROUTINES, REGLES, VUES) if postgresql else tuple(DROITS_MYSQL)
    if not arret():
        try:
            lecture = (LecturePostgresql if postgresql else LectureMysql)(requete, session.connexion)
        except (ErreurBase, RequeteTropLongue) as erreur:
            coupee = isinstance(erreur, LiaisonPerdue)
    for groupe in prevus:
        objets = None
        if lecture is not None and not coupee and not arret():
            try:
                objets = list(lecture.groupes[groupe]())
            except (ErreurBase, RequeteTropLongue) as erreur:
                # Le texte du serveur peut citer le nom du compte : il n'est pas repris.
                coupee = isinstance(erreur, LiaisonPerdue)
        if objets is None:
            couverture.append((groupe, NON_VERIFIE, 0, 0, ''))
            annoncer(t('{type}\u00a0: lecture du code impossible ou interrompue.', type=t(groupe)))
            continue
        lus += 1
        for objet in objets:
            examen = examiner(objet, domaines, postgresql)
            # Une vue ne modifie rien d'elle-même : seule une vue suspecte est listée, les autres sont comptées.
            if examen.force or groupe != VUES:
                lignes.append(_ligne(objet, examen))
        lisibles, manquant = sum(objet.code is not None for objet in objets), lecture.manquant(groupe)
        etat = NON_VERIFIE if manquant else PARTIEL if lisibles < len(objets) else LU
        couverture.append((groupe, etat, len(objets), lisibles, manquant or (lecture.droit_de_lire(groupe) if etat == PARTIEL else '')))
    if postgresql and lecture is not None and lecture.extensions:
        couverture.append((EXTENSIONS, ECARTE, lecture.extensions, 0, ''))
    # Le tri conserve l'ordre des types et des noms pour une même force.
    lignes.sort(key=lambda ligne: FORCES.index(ligne[6]) if ligne[6] else len(FORCES))
    code = dict(lignes=lignes, couverture=couverture, lu=lus > 0)
    annoncer(phrase(code))
    return code


# ---------------------------------------------------------------- Résultats

def ajouter_feuilles(classeur, code):
    liste, portee = classeur.create_sheet(FEUILLE_CODE), classeur.create_sheet(FEUILLE_COUVERTURE)
    remplir_feuille(liste, COLONNES_CODE, code['lignes'], (14, 24, 34, 34, 22, 44, 12, 50, 90, 12, 14, 18, 14, 18, 18, 70))
    remplir_feuille(portee, COLONNES_COUVERTURE, code['couverture'], (34, 16, 16, 16, 24))
    for feuille in (liste, portee):
        feuille.auto_filter.ref = feuille.dimensions


def phrase(code):
    """Résultat et couverture, à lire ensemble : un code non vérifié peut être suspect."""
    lignes, couverture = code['lignes'], code['couverture']
    suspects = sum(bool(ligne[6]) for ligne in lignes)
    vues_suspectes = sum(ligne[1].startswith('Vue') for ligne in lignes)
    vues = next((lisibles for groupe, _, _, lisibles, _ in couverture if groupe == VUES), 0) - vues_suspectes
    if lignes:
        phrases = [t('Code de la base\u00a0: {nombre} élément(s), dont {suspects} suspect(s).', nombre=afficher_nombre(len(lignes)), suspects=afficher_nombre(suspects))]
    elif all(etat in (LU, ECARTE) and (groupe != VUES or not nombre) for groupe, etat, nombre, _, _ in couverture):
        phrases = [t('Aucun code dans cette base.')]
    else:
        phrases = [t('Aucun code suspect trouvé dans la base.')]
    if vues:
        phrases.append(t('{nombre} vue(s) sans signe suspect.', nombre=afficher_nombre(vues)))
    ecartes = sum(nombre for _, etat, nombre, _, _ in couverture if etat == ECARTE)
    if ecartes:
        phrases.append(t('{nombre} fonction(s) ou vue(s) installée(s) par une extension, non analysée(s).', nombre=afficher_nombre(ecartes)))
    illisibles = sum(nombre - lisibles for _, etat, nombre, lisibles, _ in couverture if etat != ECARTE)
    if illisibles:
        phrases.append(t('{nombre} élément(s) dont le code n’est pas lisible.', nombre=afficher_nombre(illisibles)))
    non_verifies = [t(groupe) for groupe, etat, *_ in couverture if etat == NON_VERIFIE]
    if non_verifies:
        phrases.append(t('Non vérifié\u00a0: {types}. Il peut y avoir du code que votre utilisateur ne voit pas.', types=', '.join(non_verifies)))
    droits = list(dict.fromkeys(droit for *_, droit in couverture if droit))
    if droits:
        phrases.append(t('Droit(s) à demander à votre hébergeur\u00a0: {droits}.', droits=', '.join(droits)))
    return ' '.join(phrases)


def relire(fichier):
    """Relire le code de la dernière recherche, prêt à être affiché."""
    if fichier is None or not fichier.is_file():
        return dict(lignes=[], message=t('Aucune recherche enregistrée pour cette base.'), erreur=False)
    classeur = load_workbook(fichier, read_only=True, data_only=True)
    try:
        if FEUILLE_CODE not in classeur.sheetnames or FEUILLE_COUVERTURE not in classeur.sheetnames:
            return dict(lignes=[], message=t('Ce résultat vient d’une version antérieure. Relancez la recherche pour lire aussi le code de la base.'), erreur=False)
        date = dict(classeur['Recherche'].iter_rows(min_row=2, max_col=2, values_only=True))['Date de la recherche']
        lues, portee = classeur[FEUILLE_CODE].iter_rows(values_only=True), classeur[FEUILLE_COUVERTURE].iter_rows(values_only=True)
        if tuple(next(lues)) != COLONNES_CODE or tuple(next(portee)) != COLONNES_COUVERTURE:
            raise ValueError(t('Le fichier Excel de cette base n’a pas les colonnes attendues.'))
        code = dict(lignes=[tuple('' if v is None else v for v in ligne) for ligne in lues], couverture=[(*ligne[:4], ligne[4] or '') for ligne in portee])
    finally:
        classeur.close()
    affichees = []
    for schema, genre, nom, table, _, signes, force, fragments, extrait, _, _, _, _, cree, _, _ in code['lignes']:
        rang = FORCES.index(force) + 1 if force else len(FORCES) + 1
        affichees.append((t(genre), nom_complet(dict(schema=schema, table=str(nom))), str(table),
                          Cellule(', '.join(t(signe) for signe in signes.split(', ') if signe), signes.casefold() or None, str(fragments) or None, a_droite=False),
                          Cellule(t(force) if force else '', rang, a_droite=False),
                          Cellule(afficher_date(cree) if cree else '', cree.timestamp() if cree else None),
                          t(ILLISIBLE) if extrait == ILLISIBLE else str(extrait)))
    return dict(lignes=affichees, message=t('{date} · {bilan}', date=afficher_instant(date), bilan=phrase(code)), erreur=False)
