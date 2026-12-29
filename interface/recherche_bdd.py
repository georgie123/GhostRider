"""Recherche de contenus suspects dans le code, puis les champs texte et JSON d'une base, en lecture seule et par lots."""
from datetime import datetime
from functools import lru_cache
import re
import time

from openpyxl import Workbook, load_workbook

from interface import code_bdd, scan_bdd
from interface.fragments_bdd import FORCES, MASQUE, Domaines, analyser, est_secret
from interface.langues import t
from interface.scan_bdd import (
    DUREE_MAX, SQL_MYSQL, SQL_POSTGRESQL, TYPES_MYSQL, ErreurBase, LiaisonPerdue, RequeteTropLongue, _famille, _identite, _texte_erreur,
    afficher_instant, afficher_nombre, dossier_resultats, enregistrer_classeur, nom_complet, remplir_feuille,
)
from interface.tableaux import Cellule

CLASSEUR_CONTENUS = 'Scan BDD - Contenus suspects.xlsx'
COLONNES_SUSPECTS = ('Table', 'Champ', 'Enregistrement', 'Famille', 'Force', 'Extrait')
# Noms français : ils identifient les colonnes du classeur.
COLONNES_CONTENUS = ('Schéma', 'Table', 'Champ', 'Type de champ', 'Enregistrement', 'Famille', 'Catégorie', 'Force', 'Fragments trouvés',
                     'Extrait', 'Longueur', 'Explication')
COLONNES_COUVERTURE = ('Schéma', 'Table', 'État', 'Raison', 'Champs inspectés', 'Champs ignorés', 'Champs binaires', 'Enregistrements lus',
                       'Enregistrements au scan', 'Contenus suspects', 'Contenus enregistrés')
COMPLETE, PARTIELLE, NON_LUE, SANS_OBJET = 'Complète', 'Partielle', 'Non lue', 'Sans objet'
# Traduites à l'affichage, en français dans le classeur.
RAISONS = dict(
    lente='Lecture trop lente.', arret='Arrêt demandé.', non_atteinte='Recherche arrêtée avant cette table.', decochee='Table décochée.',
    absente='Table introuvable. Relancez le scan BDD.', droit='Lecture non autorisée pour cet utilisateur.',
    vue='Vue\u00a0: son contenu vient d’autres tables.', partitions='Son contenu est lu dans ses partitions.',
    coupure='Le serveur ne répond plus.', externe='Table située sur un autre serveur.', sans_champ='Aucun champ texte ou JSON à inspecter.',
)
# Champs que Joomla remplit avec les demandes des visiteurs : une attaque y laisse sa trace, sans avoir forcément réussi.
TABLE_DES_DEMANDES, CHAMPS_DES_DEMANDES = '_redirect_links', ('old_url', 'referer')
# Traduite à l'affichage, en français dans le classeur.
EXPLICATION_DEMANDE = ('Adresse demandée par un visiteur et notée par Joomla. Il s’agit le plus souvent d’une tentative d’attaque, '
                       'pas d’une infection.')
LOT, PETIT_LOT, TABLES_LENTES = 500, 50, 3
# Une valeur plus longue est lue à part, en morceaux recollés avant la recherche.
VALEUR_LONGUE, MORCEAU = 100_000, 1_000_000
# Volume de texte, en caractères, au-delà duquel un lot complet prendrait trop de mémoire.
VOLUME_MAX = 20_000_000
CHAMP_COURT, ALERTES_PAR_FAMILLE = 10, 500
SANS_LIMITE = 2 ** 63 - 1
NOMS_DE_CLE = ('configkey', 'key', 'name', 'option_name', 'meta_key', 'stg_name', 'setting_key', 'param_name')
VALEURS_DE_CLE = ('value', 'configvalue', 'data', 'option_value', 'meta_value', 'stg_value', 'setting_value', 'param_value')

SQL_COLONNES_MYSQL = '''SELECT
TABLE_NAME,
COLUMN_NAME,
DATA_TYPE,
CHARACTER_MAXIMUM_LENGTH
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = %s
ORDER BY TABLE_NAME, ORDINAL_POSITION'''
SQL_CLES_MYSQL = '''SELECT
TABLE_NAME,
INDEX_NAME,
INDEX_NAME = 'PRIMARY' AS est_primaire,
COLUMN_NAME,
SUB_PART IS NULL AND NULLABLE <> 'YES' AS est_utilisable
FROM INFORMATION_SCHEMA.STATISTICS
WHERE TABLE_SCHEMA = %s
AND NON_UNIQUE = 0
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX'''
SQL_COLONNES_POSTGRESQL = '''SELECT
a.attrelid AS cle,
a.attname AS nom,
a.atttypid AS type_champ,
pg_catalog.format_type(a.atttypid, a.atttypmod) AS nom_type,
CASE WHEN a.atttypid IN (1042, 1043) AND a.atttypmod > 4 THEN a.atttypmod - 4 END AS longueur
FROM pg_catalog.pg_attribute a
JOIN pg_catalog.pg_class c
ON c.oid = a.attrelid
WHERE a.attnum > 0
AND NOT a.attisdropped
AND c.relkind = 'r'
ORDER BY a.attrelid, a.attnum'''
# Un index peut contenir des champs ajoutés qui ne font pas partie de sa clé.
SQL_CLES_POSTGRESQL = '''SELECT
i.indrelid AS cle,
i.indexrelid AS cle_index,
i.indisprimary AS est_primaire,
a.attname AS nom,
a.attnotnull AS est_utilisable
FROM pg_catalog.pg_index i
CROSS JOIN LATERAL UNNEST(CAST(i.indkey AS SMALLINT[])) WITH ORDINALITY AS k (numero, rang)
JOIN pg_catalog.pg_attribute a
ON a.attrelid = i.indrelid
AND a.attnum = k.numero
WHERE i.indisunique
AND i.indisvalid
AND i.indpred IS NULL
AND i.indexprs IS NULL
AND k.rang <= COALESCE(CAST(TO_JSONB(i) ->> 'indnkeyatts' AS INTEGER), i.indnatts)
ORDER BY i.indrelid, i.indexrelid, k.rang'''


def _choisir_cle(index):
    """Clé primaire, sinon la clé unique la plus courte sans champ vide possible."""
    utilisables = [(not primaire, len(champs), nom, champs) for nom, (primaire, champs) in index.items() if None not in champs]
    return min(utilisables)[3] if utilisables else []


def _regrouper_cles(lignes, utilisable):
    index = {}
    for table, nom, primaire, champ, convient in lignes:
        champs = index.setdefault(table, {}).setdefault(str(nom), (bool(primaire), []))[1]
        champs.append(champ if convient and champ is not None and utilisable(table, champ) else None)
    return {table: _choisir_cle(groupes) for table, groupes in index.items()}


class Lecture:
    """Lecture par lots d'une table, dans l'ordre de sa clé."""
    def __init__(self, connexion):
        self.connexion = connexion

    def champ(self, nom):
        # Sans le nom de la table, PostgreSQL trierait la clé convertie en texte : 10 avant 9.
        return 'lue.' + self.proteger(nom)

    def _suite(self, noms, apres):
        """Condition « après cet enregistrement », rapide même si la clé a plusieurs champs."""
        nom, reste = self.champ(noms[0]), noms[1:]
        if not reste:
            return nom + ' > %s', [apres[0]]
        suite, valeurs = self._suite(reste, apres[1:])
        return nom + ' >= %s\nAND (' + nom + ' > %s OR (' + suite + '))', [apres[0], apres[0], *valeurs]

    def _selection(self, table):
        colonnes = [self.lire_cle(nom) for nom in table['cle']]
        for champ in table['champs']:
            contenu = self.lire_texte(champ)
            if champ['long']:
                longueur = self.LONGUEUR + '(' + contenu + ')'
                colonnes += ['CASE WHEN ' + longueur + ' <= ' + str(VALEUR_LONGUE) + ' THEN ' + contenu + ' END', longueur]
            else:
                colonnes.append(contenu)
        return 'SELECT\n' + ',\n'.join(colonnes) + '\nFROM ' + self.source(table) + ' AS lue'

    def _decouper(self, table, valeurs):
        """Clé puis valeurs de chaque champ ; une valeur longue n'est connue que par sa longueur."""
        valeurs = list(valeurs)
        cle, reste = valeurs[:len(table['cle'])], iter(valeurs[len(table['cle']):])
        contenus = []
        for champ in table['champs']:
            contenu, longueur = next(reste), next(reste) if champ['long'] else 0
            contenus.append((contenu.decode('utf-8', 'replace') if isinstance(contenu, (bytes, bytearray)) else contenu, longueur or 0))
        return cle, contenus

    def lot(self, table, apres, nombre):
        condition, valeurs = self._suite(table['cle'], apres) if apres else ('', [])
        sql = self._selection(table) + ('\nWHERE ' + condition if condition else '') \
            + '\nORDER BY ' + ', '.join(map(self.champ, table['cle'])) + '\nLIMIT %s'
        return [self._decouper(table, ligne) for ligne in self.connexion.requete(sql, (*valeurs, nombre))]

    def morceau(self, table, champ, cle, debut):
        condition = '\nAND '.join(self.champ(nom) + ' = %s' for nom in table['cle'])
        lignes = self.connexion.requete('SELECT\n' + self.EXTRAIRE + '(' + self.lire_texte(champ) + ', %s, %s)\nFROM ' + self.source(table)
                                        + ' AS lue\nWHERE ' + condition, (debut, MORCEAU, *cle))
        contenu = lignes[0][0] if lignes else None
        return contenu.decode('utf-8', 'replace') if isinstance(contenu, (bytes, bytearray)) else contenu or ''

    def flux(self, table):
        """Lecture continue d'une table sans clé : elle ne peut pas être reprise."""
        entiere = dict(table, champs=[dict(champ, long=False) for champ in table['champs']])
        for ligne in self.derouler(self._selection(entiere) + '\nLIMIT %s'):
            yield self._decouper(entiere, ligne)


class LectureMysql(Lecture):
    LONGUEUR, EXTRAIRE = 'CHAR_LENGTH', 'SUBSTRING'
    # Les autres types sont triés ou comparés autrement que leur valeur affichée.
    TYPES_DE_CLE = ('tinyint', 'smallint', 'mediumint', 'int', 'bigint', 'decimal', 'year', 'char', 'varchar', 'binary', 'varbinary', 'date', 'datetime')
    GENRES = {'VIEW': 'vue', 'SYSTEM VIEW': 'vue', 'SEQUENCE': 'sans_champ'}

    @staticmethod
    def proteger(nom):
        # Le signe % est doublé : il désigne sinon une valeur de la requête.
        return '`' + nom.replace('`', '``').replace('%', '%%') + '`'

    def source(self, table): return self.proteger(self.connexion.base) + '.' + self.proteger(table['table'])
    def lire_cle(self, nom): return self.champ(nom)

    def lire_texte(self, champ):
        nom = self.champ(champ['nom'])
        return 'CAST(' + nom + ' AS CHAR)' if champ['type'] == 'json' else nom

    def structure(self):
        base = (self.connexion.base,)
        champs, types = {}, {}
        for table, nom, genre, longueur in self.connexion.requete(SQL_COLONNES_MYSQL, base):
            genre = genre.lower()
            types[table, nom] = genre
            champs.setdefault(table, []).append(dict(nom=nom, type=genre, famille=_famille(genre, TYPES_MYSQL), longueur=longueur,
                                                     long=longueur is None or longueur > VALEUR_LONGUE))
        cles = _regrouper_cles(self.connexion.requete(SQL_CLES_MYSQL, base), lambda table, nom: types.get((table, nom)) in self.TYPES_DE_CLE)
        return {('', table): dict(schema='', table=table, raison=self.GENRES.get(genre), colonnes=champs.get(table, []), cle=cles.get(table, []))
                for table, genre, *_ in self.connexion.requete(SQL_MYSQL, base)}

    def derouler(self, sql):
        from MySQLdb.cursors import SSCursor
        debut, termine, connexion = time.monotonic(), False, self.connexion
        curseur = connexion.connexion.cursor(SSCursor)
        try:
            curseur.execute(sql, (SANS_LIMITE,))
            while lignes := curseur.fetchmany(LOT):
                yield from lignes
            termine = True
        except connexion.erreurs as erreur:
            connexion.perdue = True
            if (erreur.args and erreur.args[0] in (1969, 3024)) or time.monotonic() - debut >= DUREE_MAX - 1:
                raise RequeteTropLongue from None
            raise ErreurBase(_texte_erreur(erreur, '')) from None
        finally:
            if termine:
                curseur.close()
            else:
                # Fermer le curseur lirait toute la fin de la table : abandonner la connexion.
                connexion.perdue = True
                connexion.fermer()


class LecturePostgresql(Lecture):
    LONGUEUR, EXTRAIRE = 'CHAR_LENGTH', 'SUBSTR'
    GENRES = {'v': 'vue', 'm': 'vue', 'p': 'partitions', 'f': 'externe'}

    @staticmethod
    def proteger(nom):
        return '"' + nom.replace('"', '""').replace('%', '%%') + '"'

    # Sans ONLY, une table lirait aussi celles qui en héritent, déjà lues à part.
    def source(self, table): return 'ONLY ' + self.proteger(table['schema']) + '.' + self.proteger(table['table'])
    # Une clé relue sous forme de texte se compare ensuite selon le type de son champ.
    def lire_cle(self, nom): return 'CAST(' + self.champ(nom) + ' AS TEXT)'
    def lire_texte(self, champ): return 'CAST(' + self.champ(champ['nom']) + ' AS TEXT)'

    def structure(self):
        famille, champs = self.connexion.familles(), {}
        for table, nom, genre, nom_type, longueur in self.connexion.requete(SQL_COLONNES_POSTGRESQL):
            champs.setdefault(table, []).append(dict(nom=nom, type=nom_type, famille=famille(genre), longueur=longueur,
                                                     long=longueur is None or longueur > VALEUR_LONGUE))
        cles = _regrouper_cles(self.connexion.requete(SQL_CLES_POSTGRESQL), lambda *_: True)
        return {(schema, nom): dict(schema=schema, table=nom, raison=self.GENRES.get(genre) or (None if autorisee else 'droit'),
                                    colonnes=champs.get(cle, []), cle=cles.get(cle, []))
                for cle, schema, nom, genre, _, _, autorisee in self.connexion.requete(SQL_POSTGRESQL)}

    def derouler(self, sql):
        connexion = self.connexion
        try:
            # Un curseur du serveur évite de garder toute la table en mémoire ; il n'existe que dans une transaction.
            connexion.connexion.autocommit = False
            with connexion.connexion.cursor('lecture_ghostrider') as curseur:
                curseur.itersize = LOT
                curseur.execute(sql, (SANS_LIMITE,))
                yield from curseur
        except connexion.trop_longue:
            raise RequeteTropLongue from None
        except connexion.erreurs as erreur:
            connexion.perdue = bool(connexion.connexion.closed)
            raise ErreurBase(_texte_erreur(erreur, '')) from None
        finally:
            if not connexion.connexion.closed:
                connexion.connexion.rollback()
                connexion.connexion.autocommit = True


class Session:
    """Connexion rouverte après une coupure ou une requête trop longue."""
    def __init__(self, acces, mot_de_passe):
        self.acces, self.mot_de_passe, self.connexion = acces, mot_de_passe, None
        self.ouvrir()

    def ouvrir(self):
        self.connexion = scan_bdd.ouvrir(self.acces, self.mot_de_passe)
        self.connexion.preparer()
        self.lecture = (LecturePostgresql if self.acces.get('type_base') == 'postgresql' else LectureMysql)(self.connexion)

    def lire(self, demande):
        """Exécuter une lecture ; une coupure donne droit à un second essai."""
        for essai in (1, 2):
            self.retablir()
            try:
                return demande(self.lecture)
            except ErreurBase:
                if not self.connexion.perdue or essai == 2:
                    raise

    def retablir(self):
        if self.connexion.perdue:
            self.fermer()
            try:
                self.ouvrir()
            except (ErreurBase, RequeteTropLongue) as erreur:
                raise LiaisonPerdue(str(erreur)) from None

    def fermer(self):
        self.connexion.fermer()


def _decrire_cle(noms, valeurs):
    parties = []
    for nom, valeur in zip(noms, valeurs):
        valeur = '0x' + bytes(valeur).hex() if isinstance(valeur, (bytes, bytearray)) else ' '.join(str(valeur).split())
        # Une clé peut être une adresse électronique ou un identifiant de session.
        if est_secret(nom) or re.search(r'\S@\S', valeur):
            valeur = MASQUE
        parties.append(nom + ' = ' + (valeur if len(valeur) <= 80 else valeur[:79] + '…'))
    return ', '.join(parties)


class _Table:
    """Résultat de l'inspection d'une table."""
    def __init__(self, table):
        self.table, self.lus, self.trouves, self.alertes, self.par_famille = table, 0, 0, [], {}

    def examiner(self, cle, contenus, domaines):
        table = self.table
        ligne = {nom.lower(): valeur for nom, valeur in zip(table['cle'], cle)}
        ligne.update((champ['nom'].lower(), contenu) for champ, (contenu, _) in zip(table['champs'], contenus))
        nom_secret = any(isinstance(ligne.get(nom), str) and est_secret(ligne[nom]) for nom in NOMS_DE_CLE)
        for champ, (contenu, _) in zip(table['champs'], contenus):
            if not contenu:
                continue
            secret = champ['secret'] or (nom_secret and champ['nom'].lower() in VALEURS_DE_CLE)
            alerte = analyser(str(contenu), domaines, secret)
            if alerte is None:
                continue
            self.trouves += 1
            demande = table['table'].lower().endswith(TABLE_DES_DEMANDES) and champ['nom'].lower() in CHAMPS_DES_DEMANDES
            # Comptées à part, les demandes des visiteurs ne prennent pas la place des autres alertes.
            familles = [(famille, demande) for famille in alerte.familles]
            for famille in familles:
                self.par_famille[famille] = self.par_famille.get(famille, 0) + 1
            if any(self.par_famille[famille] <= ALERTES_PAR_FAMILLE for famille in familles):
                self.alertes.append((table['schema'], table['table'], champ['nom'], champ['type'],
                                     _decrire_cle(table['cle'], cle) if table['cle'] else '', ', '.join(alerte.familles), alerte.categorie,
                                     FORCES[-1] if demande else alerte.force, ' | '.join(alerte.fragments), alerte.extrait, len(contenu),
                                     EXPLICATION_DEMANDE if demande else ''))
        self.lus += 1


def _completer(session, table, cle, contenus, arret):
    """Lire en entier les valeurs trop longues pour un lot."""
    completes = []
    for champ, (contenu, longueur) in zip(table['champs'], contenus):
        if contenu is None and longueur > VALEUR_LONGUE:
            morceaux, debut = [], 1
            while debut <= longueur and not arret():
                morceau = session.lire(lambda lecture: lecture.morceau(table, champ, cle, debut))
                if not morceau:
                    break
                morceaux.append(morceau)
                debut += MORCEAU
            contenu = ''.join(morceaux)
        completes.append((contenu, longueur))
    return completes


def _lire_table(session, resultat, domaines, arret, avancer):
    """Lire toute la table ; renvoie son état et la raison d'une lecture incomplète."""
    table, apres, lente = resultat.table, None, False
    variable = any(champ['long'] for champ in table['champs'])
    taille = PETIT_LOT if variable else LOT

    def interrompue(raison):
        return (PARTIELLE if resultat.lus else NON_LUE), raison
    try:
        if not table['cle']:
            session.retablir()
            fin, lignes = time.monotonic() + DUREE_MAX, session.lecture.flux(table)
            try:
                for cle, contenus in lignes:
                    if arret():
                        return interrompue('arret')
                    if time.monotonic() > fin:
                        return interrompue('lente')
                    resultat.examiner(cle, contenus, domaines)
                    avancer()
            finally:
                lignes.close()
            return COMPLETE, ''
        while True:
            if arret():
                return interrompue('arret')
            try:
                lignes = session.lire(lambda lecture: lecture.lot(table, apres, taille))
            except RequeteTropLongue:
                if taille == PETIT_LOT:
                    return interrompue('lente')
                taille, lente = PETIT_LOT, True
                continue
            for cle, contenus in lignes:
                if arret():
                    return interrompue('arret')
                resultat.examiner(cle, _completer(session, table, cle, contenus, arret), domaines)
                avancer()
            if len(lignes) < taille:
                return COMPLETE, ''
            apres = lignes[-1][0]
            if variable and not lente:
                volume = sum(len(contenu or '') for _, contenus in lignes for contenu, _ in contenus)
                taille = LOT if volume * LOT <= VOLUME_MAX * len(lignes) else PETIT_LOT
    except RequeteTropLongue:
        return interrompue('lente')
    except LiaisonPerdue:
        raise
    except (ErreurBase, UnicodeError) as erreur:
        return interrompue(str(erreur) or 'coupure')


def _preparer_table(table):
    """Séparer les champs à inspecter de ceux qui ne le sont pas."""
    texte = [champ for champ in table['colonnes'] if champ['famille'] in ('Texte', 'JSON')]
    courts = [champ for champ in texte if champ['longueur'] is not None and champ['longueur'] < CHAMP_COURT]
    table['champs'] = [dict(champ, secret=est_secret(champ['nom'])) for champ in texte if champ not in courts]
    table['ignores'] = ', '.join(champ['nom'] + ' (moins de ' + str(CHAMP_COURT) + ' caractères)' for champ in courts)
    table['binaires'] = sum(champ['famille'] == 'Binaires' for champ in table['colonnes'])
    return table


def inspecter(acces, mot_de_passe, tables, domaines, annoncer=lambda ligne: None, avancer=lambda etat: None, arret=lambda: False):
    """Lire le code de la base, puis inspecter les tables cochées ; renvoie les alertes, la couverture de chaque table et le bilan."""
    session = Session(acces, mot_de_passe)
    domaines, alertes, couverture = Domaines(domaines), [], []
    fin, lentes, dernier = '', 0, 0
    try:
        annoncer(t('Connexion réussie et chiffrée\u00a0: {base} sur {serveur}', base=acces['nom_base'], serveur=acces['serveur']) if session.connexion.chiffree
                 else t('Connexion réussie, mais non chiffrée car le serveur ne le permet pas\u00a0: {base} sur {serveur}', base=acces['nom_base'], serveur=acces['serveur']))
        version, connues = session.connexion.version, session.lecture.structure()
        # Tout le code est lu, quelles que soient les tables cochées : un déclencheur peut agir sur une autre table.
        code = code_bdd.lire(session, domaines, annoncer, arret)
        cochees = sum(table['cochee'] for table in tables)
        # Travail prévu : les enregistrements comptés au scan, et un par table pour les tables vides.
        prevus = {(table['schema'], table['table']): (table['enregistrements'] or 0) + 1 for table in tables if table['cochee']}
        total, fait = sum(prevus.values()), 0
        annoncer(t('Tables à inspecter\u00a0: {nombre}', nombre=cochees))
        rang = 0
        for demandee in tables:
            table = connues.get((demandee['schema'], demandee['table']))
            resultat = _Table(_preparer_table(table) if table else dict(demandee, champs=[], cle=[], ignores='', binaires=0))
            nom = nom_complet(demandee)
            if not demandee['cochee']:
                etat, raison = NON_LUE, 'decochee'
            elif fin:
                etat, raison = NON_LUE, 'non_atteinte'
            elif table is None:
                etat, raison = NON_LUE, 'absente'
            elif table['raison']:
                etat, raison = (NON_LUE if table['raison'] in ('droit', 'externe') else SANS_OBJET), table['raison']
            elif not table['champs']:
                etat, raison = SANS_OBJET, 'sans_champ'
            else:
                def suivre():
                    nonlocal dernier
                    if time.monotonic() - dernier >= .3:
                        dernier = time.monotonic()
                        avancer(dict(table=nom, rang=rang, nombre=cochees, lus=resultat.lus, alertes=len(alertes) + len(resultat.alertes),
                                     part=(fait + min(resultat.lus, prevus[demandee['schema'], demandee['table']])) / total))
                dernier = 0
                try:
                    etat, raison = _lire_table(session, resultat, domaines, arret, suivre)
                except LiaisonPerdue as erreur:
                    etat, raison = (PARTIELLE if resultat.lus else NON_LUE), str(erreur) or 'coupure'
                    fin = 'coupee'
                lentes = lentes + 1 if raison == 'lente' else 0
                if raison == 'arret':
                    fin = 'arret'
                elif lentes == TABLES_LENTES:
                    fin = 'lente'
                if resultat.trouves:
                    annoncer(t('{table}\u00a0: {nombre} contenu(s) suspect(s).', table=nom, nombre=resultat.trouves))
                if etat != COMPLETE:
                    annoncer(t('{table}\u00a0: lecture incomplète. {raison}', table=nom, raison=t(RAISONS[raison]) if raison in RAISONS else raison))
            rang += demandee['cochee']
            fait += prevus.get((demandee['schema'], demandee['table']), 0)
            alertes += resultat.alertes
            couverture.append((demandee['schema'], demandee['table'], etat, RAISONS.get(raison, raison), ', '.join(c['nom'] for c in resultat.table['champs']),
                               resultat.table['ignores'], resultat.table['binaires'], resultat.lus, demandee['enregistrements'], resultat.trouves, len(resultat.alertes)))
            if arret() and not fin:
                fin = 'arret'
            if rang % 25 == 0 and rang < cochees and demandee['cochee'] and not fin:
                annoncer(t('Tables inspectées\u00a0: {rang} / {nombre}', rang=rang, nombre=cochees))
    finally:
        session.fermer()
    # Le tri conserve l'ordre des tables et des enregistrements pour une même force.
    alertes.sort(key=lambda alerte: FORCES.index(alerte[7]))
    etats = [ligne[2] for ligne in couverture]
    bilan = dict(fin=fin, completes=etats.count(COMPLETE), partielles=etats.count(PARTIELLE), non_lues=etats.count(NON_LUE),
                 trouves=sum(ligne[9] for ligne in couverture))
    return alertes, couverture, dict(bilan, version=version, code=code)


def exporter(dossier, acces, alertes, couverture, bilan, date):
    classeur = Workbook()
    contenus, portee, origine = classeur.active, classeur.create_sheet('Couverture'), classeur.create_sheet('Recherche')
    contenus.title = 'Contenus suspects'
    remplir_feuille(contenus, COLONNES_CONTENUS, alertes, (14, 34, 24, 18, 28, 32, 20, 12, 50, 90, 12, 60))
    remplir_feuille(portee, COLONNES_COUVERTURE, couverture, (14, 34, 12, 44, 50, 34, 16, 20, 24, 18, 20))
    for feuille in (contenus, portee):
        feuille.auto_filter.ref = feuille.dimensions
    code_bdd.ajouter_feuilles(classeur, bilan['code'])
    remplir_feuille(origine, ('Information', 'Valeur'), [*zip(('Type de base', 'Serveur', 'Port', 'Nom de la base'), _identite(acces)),
                    ('Date de la recherche', date), ('Version du serveur', bilan['version']), ('Recherche complète', 'Non' if bilan['fin'] else 'Oui'),
                    ('Tables lues en entier', bilan['completes']), ('Tables partielles', bilan['partielles']), ('Tables non lues', bilan['non_lues']),
                    ('Contenus suspects', bilan['trouves'])], (24, 42))
    return enregistrer_classeur(classeur, dossier, CLASSEUR_CONTENUS)


def chercher(identifiant, base_sqlite, acces, mot_de_passe, tables, domaines, annoncer=lambda ligne: None, avancer=lambda etat: None, arret=lambda: False):
    dossier = dossier_resultats(identifiant, base_sqlite, acces)
    alertes, couverture, bilan = inspecter(acces, mot_de_passe, tables, domaines, annoncer, avancer, arret)
    # Une recherche arrêtée avant la lecture d'une table ne remplace pas la précédente ; sans précédente, le code déjà lu est gardé.
    bilan['enregistree'] = bool(not bilan['fin'] or bilan['completes'] or bilan['partielles']
                                or (bilan['code']['lu'] and not (dossier / CLASSEUR_CONTENUS).exists()))
    if bilan['enregistree']:
        fichier = exporter(dossier, acces, alertes, couverture, bilan, datetime.now().replace(microsecond=0))
        annoncer(t('Fichier Excel enregistré\u00a0: {fichier}', fichier=fichier.name))
    return bilan


def phrase_bilan(bilan):
    """Résultat et couverture, à lire ensemble : une table non lue peut cacher un contenu suspect."""
    phrases = [t('{nombre} contenu(s) suspect(s) dans {tables} table(s) lue(s).', nombre=afficher_nombre(bilan['trouves']), tables=bilan['completes'] + bilan['partielles'])
               if bilan['trouves'] else t('Aucun contenu suspect trouvé dans {tables} table(s) lue(s).', tables=bilan['completes'] + bilan['partielles'])]
    if bilan['partielles']:
        phrases.append(t('{nombre} table(s) lue(s) en partie seulement.', nombre=bilan['partielles']))
    if bilan['non_lues']:
        phrases.append(t('{nombre} table(s) non lue(s).', nombre=bilan['non_lues']))
    if 'code' in bilan:
        phrases.append(code_bdd.phrase(bilan['code']))
    return ' '.join(phrases)


@lru_cache(maxsize=64)
def _resume(fichier, _instant):
    classeur = load_workbook(fichier, read_only=True, data_only=True)
    try:
        infos = dict(classeur['Recherche'].iter_rows(min_row=2, max_col=2, values_only=True))
        code = 0
        if code_bdd.FEUILLE_CODE in classeur.sheetnames:
            rang = code_bdd.COLONNES_CODE.index('Force') + 1
            code = sum(bool(force) for force, in classeur[code_bdd.FEUILLE_CODE].iter_rows(min_row=2, min_col=rang, max_col=rang, values_only=True))
    finally:
        classeur.close()
    return dict(date=infos['Date de la recherche'], contenus=infos['Contenus suspects'], code=code,
                complete=infos['Recherche complète'] == 'Oui' and not infos['Tables partielles'] and not infos['Tables non lues'])


def lire_resume(dossier):
    """Date et nombres de la dernière recherche, sans lire les contenus ; None si elle n'a jamais eu lieu."""
    fichier = dossier / CLASSEUR_CONTENUS if dossier else None
    if fichier is None or not fichier.is_file():
        return None
    etat = fichier.stat()
    return _resume(fichier, (etat.st_mtime_ns, etat.st_size))


def lire_code(dossier):
    """Relire le code trouvé par la dernière recherche."""
    return code_bdd.relire(dossier / CLASSEUR_CONTENUS if dossier else None)


def lire_contenus(dossier):
    """Relire la dernière recherche de cette base, prête à être affichée."""
    fichier = dossier / CLASSEUR_CONTENUS if dossier else None
    if fichier is None or not fichier.is_file():
        return dict(lignes=[], message=t('Aucune recherche enregistrée pour cette base.'), erreur=False)
    classeur = load_workbook(fichier, read_only=True, data_only=True)
    try:
        infos = dict(classeur['Recherche'].iter_rows(min_row=2, max_col=2, values_only=True))
        lues = classeur['Contenus suspects'].iter_rows(values_only=True)
        colonnes = tuple(next(lues))
        # Un classeur antérieur n'a pas la colonne « Explication ».
        if colonnes not in (COLONNES_CONTENUS, COLONNES_CONTENUS[:-1]):
            raise ValueError(t('Le fichier Excel de cette base n’a pas les colonnes attendues.'))
        lignes = []
        for schema, table, champ, _, cle, familles, _, force, fragments, extrait, _, *explication in lues:
            noms, explication = familles.split(', '), explication[0] if explication else None
            lignes.append((nom_complet(dict(schema=schema or '', table=str(table))), str(champ), str(cle or t('Sans clé')),
                           Cellule(', '.join(map(t, noms)), familles.casefold(), str(fragments or ''), a_droite=False),
                           Cellule(t(force), FORCES.index(force) + 1, t(explication) if explication else None, a_droite=False), str(extrait or '')))
    finally:
        classeur.close()
    bilan = dict(trouves=infos['Contenus suspects'], completes=infos['Tables lues en entier'], partielles=infos['Tables partielles'], non_lues=infos['Tables non lues'])
    message = t('{date} · {bilan}', date=afficher_instant(infos['Date de la recherche']), bilan=phrase_bilan(bilan))
    if infos['Recherche complète'] != 'Oui':
        message += '\n' + t('Résultat partiel\u00a0: la recherche s’est arrêtée avant la fin.')
    if len(lignes) < bilan['trouves']:
        message += '\n' + t('Les {nombre} premiers contenus suspects sont listés. Le nombre par table figure dans le fichier Excel.', nombre=afficher_nombre(len(lignes)))
    return dict(lignes=lignes, message=message, erreur=False)
