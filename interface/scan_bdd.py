"""Scan d'une base de données : liste de ses tables, en lecture seule et sans tenir compte de l'outil."""
from datetime import datetime
import os
from pathlib import Path
import re
import tempfile
import time

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from interface.analyses import MOIS_FR, chemins_site
from interface.langues import langue, t
from interface.tableaux import Cellule
from modules.chemins_analyses import valider_destination

TYPES_BASE = {'mysql': ('MySQL / MariaDB', 3306), 'postgresql': ('PostgreSQL', 5432)}
DUREE_MAX, DELAI_CONNEXION = 45, 10
CLASSEUR_TABLES = 'Scan BDD - Tables.xlsx'
# Noms français : ils identifient aussi les colonnes du classeur.
COLONNES_TABLES = ('Table', 'Enregistrements', 'Champs', 'Champs texte', 'Taille', 'Modifiée le')
COLONNES_CLASSEUR = ('Schéma', 'Table', 'Type', 'Enregistrements', 'Comptage', 'Champs', 'Champs texte', 'Taille (Ko)',
                     'Moteur', 'Créée le', 'Modifiée le')
SQL_MYSQL = '''SELECT
t.TABLE_NAME,
t.TABLE_TYPE,
COUNT(c.COLUMN_NAME) AS nombre_champs,
COALESCE(SUM(c.DATA_TYPE IN ('char', 'varchar', 'tinytext', 'text', 'mediumtext', 'longtext', 'json', 'binary', 'varbinary', 'tinyblob', 'blob', 'mediumblob', 'longblob')), 0) AS nombre_champs_texte,
t.TABLE_ROWS AS nombre_estime,
t.DATA_LENGTH + t.INDEX_LENGTH AS taille,
t.ENGINE,
t.CREATE_TIME,
t.UPDATE_TIME
FROM INFORMATION_SCHEMA.TABLES t
LEFT JOIN INFORMATION_SCHEMA.COLUMNS c
ON c.TABLE_SCHEMA = t.TABLE_SCHEMA
AND c.TABLE_NAME = t.TABLE_NAME
WHERE t.TABLE_SCHEMA = %s
GROUP BY t.TABLE_NAME, t.TABLE_TYPE, t.TABLE_ROWS, t.DATA_LENGTH, t.INDEX_LENGTH, t.ENGINE, t.CREATE_TIME, t.UPDATE_TIME
ORDER BY t.TABLE_NAME'''
SQL_POSTGRESQL = '''SELECT
n.nspname AS schema_table,
c.relname AS nom_table,
c.relkind AS type_table,
COUNT(a.attname) AS nombre_champs,
COUNT(a.attname) FILTER (WHERE 'S' IN (t.typcategory, e.typcategory) OR t.typname IN ('json', 'jsonb', 'xml', 'bytea', '_json', '_jsonb', '_xml', '_bytea')) AS nombre_champs_texte,
CAST(c.reltuples AS BIGINT) AS nombre_estime,
pg_total_relation_size(c.oid) AS taille,
has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT') AS lecture_autorisee
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n
ON n.oid = c.relnamespace
LEFT JOIN pg_catalog.pg_attribute a
ON a.attrelid = c.oid
AND a.attnum > 0
AND NOT a.attisdropped
LEFT JOIN pg_catalog.pg_type t
ON t.oid = a.atttypid
LEFT JOIN pg_catalog.pg_type e
ON e.oid = t.typelem
AND t.typcategory = 'A'
WHERE c.relkind IN ('r', 'p', 'f', 'v', 'm')
AND n.nspname <> 'information_schema'
AND LEFT(n.nspname, 3) <> 'pg_'
GROUP BY n.nspname, n.oid, c.relname, c.relkind, c.reltuples, c.oid
ORDER BY n.nspname, c.relname'''


class RequeteTropLongue(Exception):
    pass


class ErreurBase(ValueError):
    pass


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
        for nom, genre, champs, textes, estimation, taille, moteur, creee, modifiee in self.requete(SQL_MYSQL, (self.base,)):
            genre = self.TYPES.get(genre, genre)
            yield dict(schema='', table=nom, type=genre, champs=int(champs), champs_texte=int(textes),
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

    def tables(self):
        for schema, nom, genre, champs, textes, estimation, taille, autorisee in self.requete(SQL_POSTGRESQL):
            yield dict(schema=schema, table=nom, type=self.TYPES[genre], champs=champs, champs_texte=textes,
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


def lister_tables(acces, mot_de_passe, annoncer=lambda ligne: None):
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


def exporter(dossier, acces, lignes, date, version):
    """Écrire le classeur en une fois : un export interrompu ne remplace jamais le précédent."""
    classeur = Workbook()
    feuille, origine = classeur.active, classeur.create_sheet('Scan')
    feuille.title = 'Tables'

    def remplir(cible, entetes, contenu, largeurs):
        cible.append(entetes)
        for cellule in cible[1]:
            cellule.font, cellule.fill = Font(bold=True), PatternFill('solid', fgColor='D9D9D9')
            cellule.alignment = Alignment(horizontal='center', vertical='center')
        for rang, ligne in enumerate(contenu, 2):
            for colonne, valeur in enumerate(ligne, 1):
                cellule = cible.cell(rang, colonne)
                if isinstance(valeur, str):
                    # Un nom de table commençant par « = » reste un texte.
                    cellule.value, cellule.data_type = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '_', valeur), 's'
                elif valeur is not None:
                    cellule.value = valeur
                    if isinstance(valeur, datetime):
                        cellule.number_format = 'dd/mm/yyyy hh:mm'
        for lettre, largeur in largeurs.items():
            cible.column_dimensions[lettre].width = largeur
        cible.freeze_panes = 'A2'

    remplir(feuille, COLONNES_CLASSEUR, [(l['schema'], l['table'], l['type'], l['enregistrements'], l['comptage'], l['champs'], l['champs_texte'],
            None if l['taille'] is None else round(l['taille'] / 1024, 1), l['moteur'], l['creee'], l['modifiee']) for l in lignes],
            dict(A=14, B=42, C=20, D=18, E=12, F=10, G=14, H=14, I=12, J=18, K=18))
    feuille.auto_filter.ref = feuille.dimensions
    remplir(origine, ('Information', 'Valeur'), [*zip(('Type de base', 'Serveur', 'Port', 'Nom de la base'), _identite(acces)),
            ('Date du scan', date), ('Tables', len(lignes)), ('Version du serveur', version)], dict(A=20, B=42))
    dossier.mkdir(parents=True, exist_ok=True)
    fd, temporaire = tempfile.mkstemp(prefix='.scan-bdd-', suffix='.xlsx', dir=dossier)
    os.close(fd)
    try:
        classeur.save(temporaire)
        os.replace(temporaire, dossier / CLASSEUR_TABLES)
    except PermissionError:
        raise ValueError(t('Le fichier Excel de cette base est inaccessible. Fermez-le dans Excel, puis réessayez.')) from None
    finally:
        Path(temporaire).unlink(missing_ok=True)
    return dossier / CLASSEUR_TABLES


def scanner(identifiant, base_sqlite, acces, mot_de_passe, annoncer=lambda ligne: None):
    # Vérifier la destination avant de solliciter le serveur.
    dossier = dossier_resultats(identifiant, base_sqlite, acces)
    lignes, version = lister_tables(acces, mot_de_passe, annoncer)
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


def lire_resultats(identifiant, base_sqlite, acces):
    """Relire le dernier classeur de cette base, prêt à être affiché."""
    dossier = dossier_resultats(identifiant, base_sqlite, acces)
    fichier = dossier / CLASSEUR_TABLES
    if not fichier.is_file():
        return dict(lignes=[], message=t('Aucun scan enregistré pour cette base.'), erreur=False, dossier=None)
    classeur = load_workbook(fichier, read_only=True, data_only=True)
    try:
        date = next(v for n, v in classeur['Scan'].iter_rows(min_row=2, max_col=2, values_only=True) if n == 'Date du scan')
        lues = classeur['Tables'].iter_rows(values_only=True)
        if tuple(next(lues)) != COLONNES_CLASSEUR:
            raise ValueError(t('Le fichier Excel de cette base n’a pas les colonnes attendues.'))
        lignes = []
        for schema, table, _, nombre, comptage, champs, textes, taille, _, _, modifiee in lues:
            lignes.append((nom_complet(dict(schema=schema or '', table=str(table))),
                           Cellule('' if nombre is None else ('≈ ' if comptage == 'estimé' else '') + afficher_nombre(nombre), nombre),
                           Cellule(afficher_nombre(champs), champs), Cellule(afficher_nombre(textes), textes),
                           Cellule('' if taille is None else afficher_taille(taille), taille),
                           Cellule('' if modifiee is None else afficher_date(modifiee), None if modifiee is None else modifiee.timestamp())))
    finally:
        classeur.close()
    date = t('{jour} {mois} {annee} à {heure}h{minute}', jour=date.day, mois=t(MOIS_FR[date.month - 1]), annee=date.year,
             heure=date.hour, minute=f'{date.minute:02d}')
    message = t('{date} · {nombre} ligne(s) — lecture seule.', date=date, nombre=len(lignes)) if lignes else t('Aucune table visible dans cette base.')
    return dict(lignes=lignes, message=message, erreur=False, dossier=dossier)
