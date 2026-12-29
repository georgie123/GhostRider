"""Scan d'une base de données : liste de ses tables, en lecture seule et sans tenir compte de l'outil."""
from datetime import datetime
import os
from pathlib import Path
import re
import tempfile
import time

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from interface.analyses import MOIS_FR, chemins_site
from interface.langues import langue, t
from interface.tableaux import Cellule
from modules.chemins_analyses import valider_destination

TYPES_BASE = {'mysql': ('MySQL / MariaDB', 3306), 'postgresql': ('PostgreSQL', 5432)}
DUREE_MAX, DELAI_CONNEXION = 45, 10
CLASSEUR_TABLES = 'Scan BDD - Tables.xlsx'
# Noms français : ils identifient aussi les colonnes du classeur.
FAMILLES = ('Texte', 'JSON', 'Binaires', 'Entiers', 'Décimaux', 'Dates', 'Autres')
SORTES_INDEX = ('Index uniques', 'Index non uniques', 'Index spatiaux')
COLONNES_TABLES = ('Table', 'Enregistrements', 'Champs', *FAMILLES, *SORTES_INDEX, 'Taille', 'Modifiée le')
COLONNES_CLASSEUR = ('Schéma', 'Table', 'Type', 'Enregistrements', 'Comptage', 'Champs', *FAMILLES, *SORTES_INDEX, 'Taille (Ko)',
                     'Moteur', 'Créée le', 'Modifiée le')
# Classeurs produits jusqu'à la version 1.7, sans le détail des champs ni les index.
COLONNES_ANTERIEURES = ('Schéma', 'Table', 'Type', 'Enregistrements', 'Comptage', 'Champs', 'Champs texte', 'Taille (Ko)',
                        'Moteur', 'Créée le', 'Modifiée le')
COLONNES_TYPES = ('Schéma', 'Table', 'Type de champ', 'Famille', 'Nombre')
# Un type absent de ces listes est compté dans « Autres ».
TYPES_MYSQL = {
    'Texte': ('char', 'varchar', 'tinytext', 'text', 'mediumtext', 'longtext'),
    'JSON': ('json',),
    'Binaires': ('binary', 'varbinary', 'tinyblob', 'blob', 'mediumblob', 'longblob'),
    'Entiers': ('tinyint', 'smallint', 'mediumint', 'int', 'bigint'),
    'Décimaux': ('decimal', 'float', 'double'),
    'Dates': ('date', 'datetime', 'timestamp', 'time', 'year'),
}
TYPES_POSTGRESQL = {
    'Texte': ('text', 'varchar', 'bpchar', 'char', 'name', 'xml'),
    'JSON': ('json', 'jsonb'),
    'Binaires': ('bytea',),
    'Entiers': ('int2', 'int4', 'int8'),
    'Décimaux': ('numeric', 'float4', 'float8', 'money'),
    'Dates': ('date', 'timestamp', 'timestamptz', 'time', 'timetz', 'interval'),
}
SQL_MYSQL = '''SELECT
TABLE_NAME,
TABLE_TYPE,
TABLE_ROWS AS nombre_estime,
DATA_LENGTH + INDEX_LENGTH AS taille,
ENGINE,
CREATE_TIME,
UPDATE_TIME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = %s
ORDER BY TABLE_NAME'''
SQL_CHAMPS_MYSQL = '''SELECT
TABLE_NAME,
DATA_TYPE,
COUNT(*) AS nombre
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = %s
GROUP BY TABLE_NAME, DATA_TYPE'''
# Cette vue contient une ligne par champ indexé.
SQL_INDEX_MYSQL = '''SELECT DISTINCT
TABLE_NAME,
INDEX_NAME,
NON_UNIQUE = 0 AS est_unique,
INDEX_TYPE = 'SPATIAL' AS est_spatial
FROM INFORMATION_SCHEMA.STATISTICS
WHERE TABLE_SCHEMA = %s'''
SQL_POSTGRESQL = '''SELECT
c.oid AS cle,
n.nspname AS schema_table,
c.relname AS nom_table,
c.relkind AS type_table,
CAST(c.reltuples AS BIGINT) AS nombre_estime,
pg_total_relation_size(c.oid) AS taille,
has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT') AS lecture_autorisee
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p', 'f', 'v', 'm')
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
ORDER BY n.nspname, c.relname'''
SQL_CHAMPS_POSTGRESQL = '''SELECT
a.attrelid AS cle,
a.atttypid AS type_champ,
pg_catalog.format_type(a.atttypid, NULL) AS nom_type,
COUNT(*) AS nombre
FROM pg_catalog.pg_attribute a
JOIN pg_catalog.pg_class c
ON c.oid = a.attrelid
WHERE a.attnum > 0
AND NOT a.attisdropped
AND c.relkind IN ('r', 'p', 'f', 'v', 'm')
GROUP BY a.attrelid, a.atttypid'''
SQL_TYPES_POSTGRESQL = '''SELECT
oid AS cle,
typname AS nom,
typcategory AS categorie,
CASE WHEN typtype = 'd' THEN typbasetype WHEN typcategory = 'A' THEN typelem ELSE 0 END AS type_contenu
FROM pg_catalog.pg_type
WHERE typtype <> 'c'
ORDER BY oid'''
# Le type accepté par l'index est connu même s'il porte sur une expression.
SQL_INDEX_POSTGRESQL = '''SELECT
i.indrelid AS cle,
i.indexrelid AS cle_index,
i.indisunique AS est_unique,
m.amname IN ('gist', 'spgist', 'brin') AND EXISTS (
SELECT 1
FROM pg_catalog.pg_opclass o
JOIN pg_catalog.pg_type t
ON t.oid = o.opcintype
WHERE o.oid = ANY (i.indclass)
AND (t.typcategory = 'G' OR t.typname IN ('geometry', 'geography'))
) AS est_spatial
FROM pg_catalog.pg_index i
JOIN pg_catalog.pg_class c
ON c.oid = i.indexrelid
JOIN pg_catalog.pg_am m
ON m.oid = c.relam'''


class RequeteTropLongue(Exception):
    pass


class ErreurBase(ValueError):
    pass


class LiaisonPerdue(ErreurBase):
    """La base ne répond plus, même après une nouvelle connexion."""


def acces_manquants(acces):
    return [nom for cle, nom in (('serveur', t('Serveur')), ('nom_base', t('Nom de la base')), ('utilisateur', t('Utilisateur')))
            if not (acces.get(cle) or '').strip()]


def _texte_erreur(erreur, mot_de_passe):
    # Un PostgreSQL français sous Windows répond en cp1252 avant d'avoir choisi son encodage.
    if isinstance(erreur, UnicodeDecodeError):
        contenu = bytes(erreur.object).decode('cp1252', 'replace')
    else:
        contenu = str(erreur.args[1] if len(erreur.args) > 1 else erreur)
    contenu = ' '.join(contenu.split())
    return contenu.replace(mot_de_passe, '•••') if mot_de_passe else contenu


def expliquer_echec(acces, erreur, mot_de_passe=''):
    """Raison compréhensible d'un échec de connexion, sans jamais citer le mot de passe."""
    detail = _texte_erreur(erreur, mot_de_passe)
    code = erreur.args[0] if erreur.args and isinstance(erreur.args[0], int) else None
    if acces.get('type_base') == 'postgresql':
        def contient(*motifs):
            return any(re.search(motif, detail, re.IGNORECASE) for motif in motifs)
        if contient('could not translate host name', 'name or service not known', 'n.a pas pu traduire le nom'):
            code = 2005
        elif contient('pg_hba.conf'):
            code = 1130
        elif contient('password authentication failed', 'no password supplied', 'authentification.*(échou|choué)',
                      'role .* does not exist', 'le rôle .* n.existe pas'):
            code = 1045
        elif contient('database .* does not exist', 'base de données .* n.existe pas', 'permission denied for database', 'droit refusé pour la base'):
            code = 1049
        elif contient('timeout expired', 'timed out', 'connection refused', 'could not connect', 'is the server running', 'connexion refusée', 'unreachable'):
            code = 2003
    if code == 2005:
        return t('Serveur introuvable. Vérifiez son nom\u00a0: il est souvent différent du domaine du site.')
    if code in (2002, 2003, 2013, 2026, 1129, 1130):
        return t('Le serveur ne répond pas ou refuse la connexion. Votre hébergeur bloque peut-être les connexions extérieures\u00a0: '
                 'vérifiez dans votre espace client si votre adresse IP doit être autorisée.')
    if code in (1045, 1698):
        return t('Utilisateur ou mot de passe refusé par le serveur. Certains hébergeurs demandent aussi d’autoriser votre adresse IP.')
    if code in (1044, 1049):
        return t('La base «\u00a0{base}\u00a0» est introuvable, ou cet utilisateur n’y a pas accès.', base=acces.get('nom_base'))
    return t('Connexion impossible\u00a0: {erreur}', erreur=detail)


def nom_serveur(type_serveur, annonce):
    """« MariaDB 10.11.6 » depuis « 5.5.5-10.11.6-MariaDB-log », sans les précisions de l'hébergeur."""
    trouve = re.search(r'(\d+(?:\.\d+)+)-mariadb', annonce, re.IGNORECASE) or re.search(r'\d+(?:\.\d+)*', annonce)
    return (type_serveur + ' ' + trouve[trouve.lastindex or 0]) if trouve else type_serveur


def _famille(nom, familles):
    return next((famille for famille, types in familles.items() if nom in types), 'Autres')


def _decrire(champs, index):
    """Regrouper par table les champs (clé, type, famille, nombre) et les index (clé, nom, unique, spatial)."""
    types, sortes = {}, {}
    for cle, nom, famille, nombre in champs:
        types.setdefault(cle, []).append((nom, famille, int(nombre)))
    for cle, _, unique, spatial in index:
        compte = sortes.setdefault(cle, [0] * len(SORTES_INDEX))
        compte[2 if spatial else 0 if unique else 1] += 1

    def decrire(cle):
        presents = sorted(types.get(cle, ()), key=lambda champ: (-champ[2], champ[0]))
        return dict(champs=sum(nombre for _, _, nombre in presents), types=presents,
                    familles=[sum(nombre for _, f, nombre in presents if f == famille) for famille in FAMILLES],
                    index=sortes.get(cle, [0] * len(SORTES_INDEX)))
    return decrire


class ConnexionMysql:
    TYPES = {'BASE TABLE': 'Table', 'SYSTEM VERSIONED': 'Table', 'VIEW': 'Vue', 'SYSTEM VIEW': 'Vue', 'SEQUENCE': 'Séquence'}

    def __init__(self, acces, mot_de_passe, attente):
        import MySQLdb
        self.erreurs, self.base = MySQLdb.Error, acces['nom_base'].strip()
        def connecter(chiffrement):
            return MySQLdb.connect(host=acces['serveur'].strip(), port=acces.get('port') or TYPES_BASE['mysql'][1],
                                   user=acces['utilisateur'].strip(), password=mot_de_passe, database=self.base,
                                   charset='utf8mb4', connect_timeout=DELAI_CONNEXION, read_timeout=attente,
                                   write_timeout=DELAI_CONNEXION, autocommit=True, local_infile=0, ssl_mode=chiffrement)
        try:
            self.connexion = connecter('REQUIRED')
        except MySQLdb.Error as erreur:
            # 2026 : le serveur ne propose pas de connexion chiffrée. Le pilote PostgreSQL gère seul ce cas.
            if not erreur.args or erreur.args[0] != 2026:
                raise
            self.connexion = connecter('DISABLED')
        self.perdue = False
        # Le constat vient de la session ouverte, pas de l'option demandée.
        try:
            self.chiffree = any(valeur for _, valeur in self.requete("SHOW SESSION STATUS LIKE 'Ssl_cipher'"))
        except (ErreurBase, RequeteTropLongue):
            # Sans constat, ne pas annoncer une protection.
            self.chiffree = False

    def preparer(self):
        annonce = str(self.requete('SELECT VERSION()')[0][0])
        mariadb = 'mariadb' in annonce.lower()
        self.version = nom_serveur('MariaDB' if mariadb else 'MySQL', annonce)
        for ordre in ('SET SESSION max_statement_time = ' + str(DUREE_MAX) if mariadb
                      else 'SET SESSION max_execution_time = ' + str(DUREE_MAX * 1000), 'SET SESSION TRANSACTION READ ONLY'):
            try:
                self.requete(ordre)
            except ErreurBase:
                # Serveur ancien : le délai de lecture reste actif, et le scan n'envoie que des lectures.
                pass

    def requete(self, sql, valeurs=None):
        debut = time.monotonic()
        try:
            with self.connexion.cursor() as curseur:
                curseur.execute(sql, valeurs)
                return curseur.fetchall() if curseur.description else ()
        except self.erreurs as erreur:
            code = erreur.args[0] if erreur.args else None
            self.perdue = code in (2006, 2013, 2055)
            if code in (1969, 3024) or (self.perdue and time.monotonic() - debut >= DUREE_MAX - 1):
                raise RequeteTropLongue from None
            raise ErreurBase(_texte_erreur(erreur, '')) from None

    def tables(self):
        lignes = self.requete(SQL_MYSQL, (self.base,))
        decrire = _decrire([(table, genre, _famille(genre.lower(), TYPES_MYSQL), nombre)
                            for table, genre, nombre in self.requete(SQL_CHAMPS_MYSQL, (self.base,))],
                           self.requete(SQL_INDEX_MYSQL, (self.base,)))
        for nom, genre, estimation, taille, moteur, creee, modifiee in lignes:
            genre = self.TYPES.get(genre, genre)
            yield dict(schema='', table=nom, type=genre, **decrire(nom),
                       estimation=None if estimation is None else int(estimation), taille=None if taille is None else int(taille),
                       moteur=moteur or '', creee=creee, modifiee=modifiee, comptable=genre == 'Table')

    def compter(self, ligne):
        def proteger(nom): return '`' + nom.replace('`', '``') + '`'
        return int(self.requete('SELECT COUNT(*) FROM ' + proteger(self.base) + '.' + proteger(ligne['table']))[0][0])

    def fermer(self):
        try:
            self.connexion.close()
        except self.erreurs:
            pass


class ConnexionPostgresql:
    TYPES = {'r': 'Table', 'p': 'Table partitionnée', 'f': 'Table externe', 'v': 'Vue', 'm': 'Vue matérialisée'}

    def __init__(self, acces, mot_de_passe, attente):
        import psycopg2
        self.erreurs, self.trop_longue = psycopg2.Error, psycopg2.errors.QueryCanceled
        self.connexion = psycopg2.connect(host=acces['serveur'].strip(), port=acces.get('port') or TYPES_BASE['postgresql'][1],
                                          user=acces['utilisateur'].strip(), password=mot_de_passe, dbname=acces['nom_base'].strip(),
                                          connect_timeout=DELAI_CONNEXION, application_name='GhostRider', keepalives=1,
                                          keepalives_idle=10, keepalives_interval=10, keepalives_count=3)
        self.perdue, self.chiffree = False, bool(self.connexion.info.ssl_in_use)

    def preparer(self):
        self.connexion.set_client_encoding('UTF8')
        self.connexion.set_session(readonly=True, autocommit=True)
        self.requete('SET statement_timeout = ' + str(DUREE_MAX * 1000))
        self.version = nom_serveur('PostgreSQL', str(self.requete('SHOW server_version')[0][0]))

    def requete(self, sql, valeurs=None):
        try:
            with self.connexion.cursor() as curseur:
                curseur.execute(sql, valeurs)
                return curseur.fetchall() if curseur.description else ()
        except self.trop_longue:
            raise RequeteTropLongue from None
        except self.erreurs as erreur:
            self.perdue = bool(self.connexion.closed)
            raise ErreurBase(_texte_erreur(erreur, '')) from None

    def familles(self):
        """Fonction donnant la famille d'un type depuis sa clé."""
        connus = {cle: (nom, categorie, contenu) for cle, nom, categorie, contenu in self.requete(SQL_TYPES_POSTGRESQL)}

        def famille(cle):
            # Un tableau suit ses éléments, et un domaine son type d'origine.
            while cle in connus and connus[cle][2]:
                cle = connus[cle][2]
            nom, categorie, _ = connus.get(cle, ('', '', 0))
            return 'Texte' if categorie == 'S' else _famille(nom, TYPES_POSTGRESQL)
        return famille

    def tables(self):
        lignes, famille = self.requete(SQL_POSTGRESQL), self.familles()
        decrire = _decrire([(table, nom, famille(genre), nombre) for table, genre, nom, nombre in self.requete(SQL_CHAMPS_POSTGRESQL)],
                           self.requete(SQL_INDEX_POSTGRESQL))
        for cle, schema, nom, genre, estimation, taille, autorisee in lignes:
            yield dict(schema=schema, table=nom, type=self.TYPES[genre], **decrire(cle),
                       estimation=estimation if estimation >= 0 else None, taille=taille if genre in 'rpm' else None,
                       moteur='', creee=None, modifiee=None, comptable=autorisee and genre in 'rp')

    def compter(self, ligne):
        def proteger(nom): return '"' + nom.replace('"', '""') + '"'
        return self.requete('SELECT COUNT(*) FROM ' + proteger(ligne['schema']) + '.' + proteger(ligne['table']))[0][0]

    def fermer(self):
        self.connexion.close()


def ouvrir(acces, mot_de_passe, attente=DUREE_MAX + 5):
    """Ouvrir la connexion, ou expliquer pourquoi elle échoue."""
    classe = ConnexionPostgresql if acces.get('type_base') == 'postgresql' else ConnexionMysql
    try:
        return classe(acces, mot_de_passe, attente)
    except ImportError:
        raise ErreurBase(t('La bibliothèque de connexion à ce type de base est absente de cette version.')) from None
    except Exception as erreur:
        raise ErreurBase(expliquer_echec(acces, erreur, mot_de_passe)) from None


def tester_connexion(acces, mot_de_passe):
    """Ouvrir puis fermer la connexion ; indique si elle était chiffrée."""
    connexion = ouvrir(acces, mot_de_passe, DELAI_CONNEXION)
    connexion.fermer()
    return connexion.chiffree


def lister_tables(acces, mot_de_passe, annoncer=lambda ligne: None, avancer=lambda part: None):
    """Décrire chaque table et compter ses enregistrements ; renvoie aussi la version du serveur."""
    connexion = ouvrir(acces, mot_de_passe)
    try:
        connexion.preparer()
        annoncer(t('Connexion réussie et chiffrée\u00a0: {base} sur {serveur}', base=acces['nom_base'], serveur=acces['serveur']) if connexion.chiffree
                 else t('Connexion réussie, mais non chiffrée car le serveur ne le permet pas\u00a0: {base} sur {serveur}', base=acces['nom_base'], serveur=acces['serveur']))
        version = connexion.version
        annoncer(t('Serveur\u00a0: {version}', version=version))
        lignes = list(connexion.tables())
        annoncer(t('Tables trouvées\u00a0: {nombre}', nombre=len(lignes)))
        for rang, ligne in enumerate(lignes, 1):
            ligne.update(enregistrements=None, comptage='')
            if ligne['comptable']:
                if connexion.perdue:
                    connexion.fermer()
                    connexion = ouvrir(acces, mot_de_passe)
                    connexion.preparer()
                try:
                    ligne.update(enregistrements=connexion.compter(ligne), comptage='exact')
                except RequeteTropLongue:
                    ligne.update(enregistrements=ligne['estimation'], comptage='estimé' if ligne['estimation'] is not None else '')
                    annoncer(t('{table}\u00a0: comptage arrêté après {duree} secondes, nombre estimé par le serveur.',
                               table=nom_complet(ligne), duree=DUREE_MAX))
                except ErreurBase as erreur:
                    annoncer(t('{table}\u00a0: enregistrements non comptés. {erreur}', table=nom_complet(ligne), erreur=erreur))
            avancer(rang / len(lignes))
            if rang % 25 == 0 and rang < len(lignes):
                annoncer(t('Tables analysées\u00a0: {rang} / {nombre}', rang=rang, nombre=len(lignes)))
        return lignes, version
    finally:
        connexion.fermer()


def nom_complet(ligne):
    return ligne['table'] if ligne['schema'] in ('', 'public') else ligne['schema'] + '.' + ligne['table']


def _identite(acces):
    return [acces.get('type_base') or 'mysql', (acces.get('serveur') or '').strip().casefold(),
            str(acces.get('port') or TYPES_BASE[acces.get('type_base') or 'mysql'][1]), (acces.get('nom_base') or '').strip()]


def _lire_origine(fichier):
    classeur = load_workbook(fichier, read_only=True)
    try:
        return [('' if v is None else str(v)) for _, v in classeur['Scan'].iter_rows(min_row=2, max_row=5, max_col=2, values_only=True)]
    finally:
        classeur.close()


def dossier_resultats(identifiant, base_sqlite, acces):
    """Répertoire propre à une base ; deux bases de même nom sur des serveurs différents restent séparées."""
    _, travail, racine, _ = chemins_site(identifiant, base_sqlite)
    sortie = racine / 'Scan BDD'
    valider_destination(racine, sortie, travail)
    nom = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', (acces.get('nom_base') or '').strip())[:80].strip(' .') or 'Base'
    if re.fullmatch(r'(con|prn|aux|nul|com\d|lpt\d)(\..*)?', nom, re.IGNORECASE):
        nom = '_' + nom
    rang = 1
    while True:
        dossier = sortie / (nom if rang == 1 else nom + ' - ' + str(rang))
        valider_destination(sortie, dossier, racine)
        fichier = dossier / CLASSEUR_TABLES
        if not fichier.exists():
            return dossier
        try:
            if _lire_origine(fichier) == _identite(acces):
                return dossier
        except PermissionError:
            raise ValueError(t('Le fichier Excel de cette base est inaccessible. Fermez-le dans Excel, puis réessayez.')) from None
        except Exception:
            # Classeur illisible ou étranger au scan : ne pas l'écraser.
            pass
        rang += 1


def remplir_feuille(cible, entetes, contenu, largeurs):
    cible.append(entetes)
    for cellule in cible[1]:
        cellule.font, cellule.fill = Font(bold=True), PatternFill('solid', fgColor='D9D9D9')
        cellule.alignment = Alignment(horizontal='center', vertical='center')
    for rang, ligne in enumerate(contenu, 2):
        for colonne, valeur in enumerate(ligne, 1):
            cellule = cible.cell(rang, colonne)
            if isinstance(valeur, str):
                # Un texte commençant par « = » n'est pas une formule.
                cellule.value, cellule.data_type = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '_', valeur), 's'
            elif valeur is not None:
                cellule.value = valeur
                if isinstance(valeur, datetime):
                    cellule.number_format = 'dd/mm/yyyy hh:mm'
    for colonne, largeur in enumerate(largeurs, 1):
        cible.column_dimensions[get_column_letter(colonne)].width = largeur
    cible.freeze_panes = 'A2'


def enregistrer_classeur(classeur, dossier, nom):
    """Écrire en une fois : un export interrompu ne remplace jamais le précédent."""
    dossier.mkdir(parents=True, exist_ok=True)
    fd, temporaire = tempfile.mkstemp(prefix='.scan-bdd-', suffix='.xlsx', dir=dossier)
    os.close(fd)
    try:
        classeur.save(temporaire)
        os.replace(temporaire, dossier / nom)
    except PermissionError:
        raise ValueError(t('Le fichier Excel de cette base est inaccessible. Fermez-le dans Excel, puis réessayez.')) from None
    finally:
        Path(temporaire).unlink(missing_ok=True)
    return dossier / nom


def exporter(dossier, acces, lignes, date, version):
    classeur = Workbook()
    feuille, types, origine = classeur.active, classeur.create_sheet('Types de champs'), classeur.create_sheet('Scan')
    feuille.title = 'Tables'

    remplir_feuille(feuille, COLONNES_CLASSEUR, [(l['schema'], l['table'], l['type'], l['enregistrements'], l['comptage'], l['champs'], *l['familles'], *l['index'],
            None if l['taille'] is None else round(l['taille'] / 1024, 1), l['moteur'], l['creee'], l['modifiee']) for l in lignes],
            (14, 42, 20, 18, 12, 10, *[12] * len(FAMILLES), *[19] * len(SORTES_INDEX), 14, 12, 18, 18))
    remplir_feuille(types, COLONNES_TYPES, [(l['schema'], l['table'], *champ) for l in lignes for champ in l['types']], (14, 42, 30, 14, 12))
    for cible in (feuille, types):
        cible.auto_filter.ref = cible.dimensions
    remplir_feuille(origine, ('Information', 'Valeur'), [*zip(('Type de base', 'Serveur', 'Port', 'Nom de la base'), _identite(acces)),
            ('Date du scan', date), ('Tables', len(lignes)), ('Version du serveur', version)], (20, 42))
    return enregistrer_classeur(classeur, dossier, CLASSEUR_TABLES)


def scanner(identifiant, base_sqlite, acces, mot_de_passe, annoncer=lambda ligne: None, avancer=lambda part: None):
    # Vérifier la destination avant de solliciter le serveur.
    dossier = dossier_resultats(identifiant, base_sqlite, acces)
    lignes, version = lister_tables(acces, mot_de_passe, annoncer, avancer)
    fichier = exporter(dossier, acces, lignes, datetime.now().replace(microsecond=0), version)
    annoncer(t('Fichier Excel enregistré\u00a0: {fichier}', fichier=fichier.name))
    return len(lignes)


def afficher_nombre(valeur):
    return f'{valeur:,}' if langue() == 'en' else f'{valeur:,}'.replace(',', '\u202f')


def afficher_taille(ko):
    for limite, division, phrase in ((1024, 1, t('{valeur} Ko')), (1024 ** 2, 1024, t('{valeur} Mo')), (float('inf'), 1024 ** 2, t('{valeur} Go'))):
        if ko < limite:
            valeur = ko / division
            texte = f'{valeur:.0f}' if valeur >= 10 or valeur == int(valeur) else f'{valeur:.1f}'
            return phrase.format(valeur=texte if langue() == 'en' else texte.replace('.', ','))


def afficher_date(date):
    return t('{jour} {mois} {annee}', jour=date.day, mois=t(MOIS_FR[date.month - 1]), annee=date.year)


def afficher_instant(date):
    return t('{jour} {mois} {annee} à {heure}h{minute}', jour=date.day, mois=t(MOIS_FR[date.month - 1]), annee=date.year,
             heure=date.hour, minute=f'{date.minute:02d}')


def _lire_types(classeur):
    """Détail exact des champs de chaque table, dans l'ordre du classeur."""
    details = {}
    for schema, table, nom, _, nombre in classeur['Types de champs'].iter_rows(min_row=2, max_col=5, values_only=True):
        details.setdefault((schema or '', str(table)), []).append(t('{type}\u00a0: {nombre}', type=nom, nombre=afficher_nombre(nombre)))
    return {cle: ', '.join(champs) for cle, champs in details.items()}


def lire_resultats(identifiant, base_sqlite, acces):
    """Relire le dernier classeur de cette base, prêt à être affiché."""
    dossier = dossier_resultats(identifiant, base_sqlite, acces)
    fichier = dossier / CLASSEUR_TABLES
    if not fichier.is_file():
        return dict(lignes=[], message=t('Aucun scan enregistré pour cette base.'), erreur=False, dossier=None, tables={})
    classeur = load_workbook(fichier, read_only=True, data_only=True)
    try:
        date = next(v for n, v in classeur['Scan'].iter_rows(min_row=2, max_col=2, values_only=True) if n == 'Date du scan')
        lues = classeur['Tables'].iter_rows(values_only=True)
        colonnes = tuple(next(lues))
        anterieur = colonnes == COLONNES_ANTERIEURES
        if not anterieur and colonnes != COLONNES_CLASSEUR:
            raise ValueError(t('Le fichier Excel de cette base n’a pas les colonnes attendues.'))
        lignes, tables, details = [], {}, {} if anterieur else _lire_types(classeur)

        def entier(valeur, infobulle=None):
            return Cellule('' if valeur is None else afficher_nombre(valeur), valeur, infobulle)

        for valeurs in lues:
            ligne = dict(zip(colonnes, valeurs))
            schema, table, nombre, taille, modifiee = ligne['Schéma'] or '', str(ligne['Table']), ligne['Enregistrements'], ligne['Taille (Ko)'], ligne['Modifiée le']
            nom = nom_complet(dict(schema=schema, table=table))
            tables[nom] = dict(schema=schema, table=table, enregistrements=nombre, estime=ligne['Comptage'] == 'estimé')
            lignes.append((nom,
                           Cellule('' if nombre is None else ('≈ ' if ligne['Comptage'] == 'estimé' else '') + afficher_nombre(nombre), nombre),
                           entier(ligne['Champs'], details.get((schema, table))),
                           *(entier(ligne.get(colonne)) for colonne in (*FAMILLES, *SORTES_INDEX)),
                           Cellule('' if taille is None else afficher_taille(taille), taille),
                           Cellule('' if modifiee is None else afficher_date(modifiee), None if modifiee is None else modifiee.timestamp())))
    finally:
        classeur.close()
    message = '' if lignes else t('Aucune table visible dans cette base.')
    phrase = t('{date} · {total} ligne(s) - {selection} sélectionnée(s) pour la recherche.').replace('{date}', afficher_instant(date))
    if anterieur and lignes:
        conseil = '\n' + t('Ce résultat vient d’une version antérieure. Relancez le scan pour obtenir les champs par type et les index.')
        phrase += conseil
    return dict(lignes=lignes, message=message, erreur=False, dossier=dossier, tables=tables, phrase=phrase, date=date)
