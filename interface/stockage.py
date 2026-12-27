"""Écriture des paramètres de l'interface dans la base commune à ScanPur."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import re

from modules.sp_params import chemin_base, charger_configuration
from interface.base_connaissance import charger as charger_connaissances
from interface.fragments_bdd import domaine_ascii, hote
from interface.langues import t


SCHEMA = '''
CREATE TABLE configuration (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_fantome TEXT NOT NULL,
    repertoire_blanchis TEXT NOT NULL
);
CREATE TABLE sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'Inconnu',
    version TEXT NOT NULL DEFAULT 'Inconnue',
    repertoire_site_pirate TEXT,
    hebergeur TEXT,
    acces_ssh INTEGER CHECK (acces_ssh IN (0, 1)),
    configuration_id INTEGER REFERENCES configuration(id),
    formule TEXT,
    domaine TEXT,
    domaines_confiance TEXT
);
'''


def chemin_dossier(texte, base):
    if not texte.strip():
        raise ValueError(t('Renseignez le répertoire.'))
    chemin = Path(texte.strip()).expanduser()
    return (chemin if chemin.is_absolute() else base / chemin).resolve()


def lire_domaine(texte):
    """Domaine seul depuis un nom ou une adresse copiée du navigateur."""
    saisie = texte.strip()
    nom = hote(saisie if '//' in saisie else '//' + saisie)
    if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z0-9-]{1,63}|localhost', nom):
        raise ValueError(t('Domaine non reconnu\u00a0: {domaine}', domaine=saisie))
    # Garder à l'écran les accents saisis par l'utilisateur.
    lisible = re.split(r'[/?#]', saisie.split('//')[-1])[0].rsplit('@')[-1].split(':')[0].strip().strip('.').lower().removeprefix('www.')
    return lisible if domaine_ascii(lisible) == nom else nom


def lire_domaines(texte):
    return list(dict.fromkeys(map(lire_domaine, re.split(r'[\s,;]+', texte.strip())))) if texte.strip() else []


class Stockage:
    def __init__(self, base=None):
        self.base = Path(base) if base is not None else chemin_base()

    @contextmanager
    def connexion(self):
        c = sqlite3.connect(self.base.resolve().as_uri() + '?mode=rw', uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            with c:
                yield c
        finally:
            c.close()

    def initialiser(self):
        if self.base.resolve() == chemin_base().resolve():
            ancienne = self.base.parent.parent / 'Gestion_Piratage_V2' / 'Gestion_Piratage_V2.db'
            if self.base.exists() and ancienne.exists():
                raise ValueError(t('Deux bases SQLite existent aux emplacements ancien et nouveau. '
                                 'Aucune base n’a été écrasée ou fusionnée. Résolvez ce conflit avant de continuer.'))
        self.base.parent.mkdir(parents=True, exist_ok=True)
        # L'ouverture exclusive évite de remplacer une base créée entre-temps.
        try:
            with self.base.open('xb'):
                pass
        except FileExistsError:
            nouvelle = False
        else:
            nouvelle = True
        with self.connexion() as c:
            if nouvelle:
                c.executescript(SCHEMA)
            c.execute('BEGIN IMMEDIATE')
            for table, attendus in (
                ('configuration', {'id', 'zone_fantome', 'repertoire_blanchis'}),
                ('sites', {'id', 'site', 'repertoire_site_pirate', 'configuration_id'}),
            ):
                presents = {r['name'] for r in c.execute('PRAGMA table_info(' + table + ')')}
                if not attendus <= presents:
                    raise ValueError(t('Base SQLite incompatible\u00a0: table {table} ou champs requis absents. '
                                     'La base est conservée.', table=table))
            if c.execute('SELECT COUNT(*) FROM configuration').fetchone()[0] > 1:
                raise ValueError(t('La base contient plusieurs configurations. Aucune ligne n’a été '
                                 'fusionnée ou supprimée. Une seule zone fantôme est attendue.'))
            if c.execute('''SELECT COUNT(*) FROM sites s LEFT JOIN configuration c
                            ON c.id=s.configuration_id WHERE c.id IS NULL''').fetchone()[0]:
                raise ValueError(t('Des sites ne sont pas rattachés aux paramètres de la zone fantôme. '
                                 'Corrigez leur association dans la base\u00a0; les données sont conservées.'))
            colonnes = {r['name'] for r in c.execute('PRAGMA table_info(sites)')}
            if 'hebergeur' not in colonnes:
                c.execute('ALTER TABLE sites ADD COLUMN hebergeur TEXT')
            if 'acces_ssh' not in colonnes:
                c.execute('ALTER TABLE sites ADD COLUMN acces_ssh INTEGER CHECK (acces_ssh IN (0, 1))')
            for colonne, defaut in (('type', 'Inconnu'), ('version', 'Inconnue')):
                if colonne not in colonnes:
                    c.execute(f"ALTER TABLE sites ADD COLUMN {colonne} TEXT NOT NULL DEFAULT '{defaut}'")
            self._etendre_hebergeurs(c)
            if 'formule' not in colonnes:
                c.execute('ALTER TABLE sites ADD COLUMN formule TEXT')
            for colonne in ('domaine', 'domaines_confiance'):
                if colonne not in colonnes:
                    c.execute('ALTER TABLE sites ADD COLUMN ' + colonne + ' TEXT')
            c.execute('''CREATE TRIGGER IF NOT EXISTS sp_configuration_unique
                         BEFORE INSERT ON configuration
                         WHEN (SELECT COUNT(*) FROM configuration) >= 1
                         BEGIN SELECT RAISE(ABORT, 'Une seule zone fantôme est permise.'); END''')
            c.execute('''CREATE TABLE IF NOT EXISTS lots_nettoyage (
                         id INTEGER PRIMARY KEY AUTOINCREMENT,
                         site_id INTEGER NOT NULL REFERENCES sites(id),
                         zone TEXT NOT NULL,
                         copie TEXT NOT NULL,
                         fichiers TEXT NOT NULL,
                         script TEXT NOT NULL,
                         etat TEXT NOT NULL CHECK (etat IN ('attente','application','confirme','annule')))''')
            c.execute('''CREATE UNIQUE INDEX IF NOT EXISTS lot_nettoyage_unique
                         ON lots_nettoyage(site_id) WHERE etat IN ('attente','application')''')
            c.execute('''CREATE TABLE IF NOT EXISTS bases_donnees (
id INTEGER PRIMARY KEY AUTOINCREMENT,
site_id INTEGER NOT NULL REFERENCES sites(id),
nom_affiche TEXT,
outil TEXT,
type_base TEXT NOT NULL DEFAULT 'mysql' CHECK (type_base IN ('mysql', 'postgresql')),
serveur TEXT,
port INTEGER,
nom_base TEXT,
utilisateur TEXT,
mot_de_passe_chiffre BLOB,
prefixe_tables TEXT)''')

    @staticmethod
    def _etendre_hebergeurs(c):
        """Retirer la liste fermée historique sans perdre les objets SQLite."""
        sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='sites'").fetchone()[0]
        ancien = r"CHECK\s*\(\s*hebergeur\s+IN\s*\(\s*'Siteground'\s*,\s*'Alwaysdata'\s*(?:,\s*'Infomaniak'\s*)?\)\s*\)"
        nouveau, nombre = re.subn(ancien, '', sql,
                                 flags=re.IGNORECASE)
        if not nombre:
            if re.search(r'CHECK\s*\(\s*hebergeur\b', sql, re.IGNORECASE):
                raise ValueError(t('Base SQLite incompatible\u00a0: contrainte hébergeur personnalisée. La base est conservée.'))
            return
        # Un schéma enrichi avec des références entrantes nécessite une migration dédiée.
        for table in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            nom = '"' + table[0].replace('"', '""') + '"'
            if any(r['table'] == 'sites' for r in c.execute('PRAGMA foreign_key_list(' + nom + ')')):
                raise ValueError(t('Base SQLite incompatible avec la migration des hébergeurs\u00a0: '
                                 'une table référence sites. La base est conservée.'))
        objets = c.execute("SELECT sql FROM sqlite_master WHERE tbl_name='sites' "
                           "AND type IN ('index','trigger') AND sql IS NOT NULL").fetchall()
        sequence = c.execute("SELECT seq FROM sqlite_sequence WHERE name='sites'").fetchone()
        colonnes = ','.join('"' + r['name'].replace('"', '""') + '"'
                            for r in c.execute('PRAGMA table_info(sites)'))
        creation = re.sub(r'^(CREATE\s+TABLE\s+)(?:"sites"|`sites`|\[sites\]|sites)',
                          r'\1sites_migration_hebergeur', nouveau, count=1, flags=re.IGNORECASE)
        c.execute(creation)
        c.execute(f'INSERT INTO sites_migration_hebergeur ({colonnes}) SELECT {colonnes} FROM sites')
        c.execute('DROP TABLE sites')
        c.execute('ALTER TABLE sites_migration_hebergeur RENAME TO sites')
        for objet in objets:
            c.execute(objet[0])
        if sequence:
            c.execute("UPDATE sqlite_sequence SET seq=? WHERE name='sites'", (sequence[0],))
        if c.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError(t('Migration des hébergeurs annulée\u00a0: références SQLite incompatibles.'))

    def configuration(self):
        with self.connexion() as c:
            r = c.execute('SELECT * FROM configuration').fetchone()
            return dict(r) if r else None

    def sites(self):
        with self.connexion() as c:
            return [dict(r) for r in c.execute('SELECT * FROM sites ORDER BY site COLLATE NOCASE, id')]

    def enregistrer_configuration(self, zone, blanchis):
        if not Path(zone.strip()).expanduser().is_absolute():
            raise ValueError(t('Choisissez un chemin absolu pour la zone fantôme.'))
        travail = chemin_dossier(zone, self.base.parent)
        blancs = chemin_dossier(blanchis, travail)
        if not travail.is_dir():
            raise ValueError(t('La zone fantôme doit être un dossier existant.'))
        if not blancs.is_relative_to(travail) or blancs == travail:
            raise ValueError(t('Le répertoire de blanchiment doit être situé dans la zone fantôme.'))
        if not blancs.is_dir():
            raise ValueError(t('Le répertoire de blanchiment doit être un dossier existant.'))
        with self.connexion() as c:
            # Un changement de zone est permis, mais ne doit pas créer de chevauchement.
            for site in c.execute('SELECT * FROM sites'):
                self._verifier_dossiers(site['repertoire_site_pirate'], travail, blancs)
            actuel = c.execute('SELECT id FROM configuration').fetchone()
            valeurs = (str(travail), str(blancs.relative_to(travail)))
            if actuel:
                c.execute('UPDATE configuration SET zone_fantome=?, repertoire_blanchis=? WHERE id=?',
                          (*valeurs, actuel['id']))
            else:
                c.execute('INSERT INTO configuration(zone_fantome,repertoire_blanchis) VALUES (?,?)', valeurs)

    @staticmethod
    def _verifier_dossiers(repertoire, travail, blancs):
        site = chemin_dossier(repertoire or '', travail)
        sortie = travail / (site.name + ' - Diagnostics')
        if not site.is_relative_to(travail) or site == travail:
            raise ValueError(t('Le dossier du site doit être situé dans la zone fantôme.'))
        dossiers = (site, blancs, sortie.resolve())
        for i, premier in enumerate(dossiers):
            for second in dossiers[i + 1:]:
                if premier.is_relative_to(second) or second.is_relative_to(premier):
                    raise ValueError(t('Les dossiers du site, de blanchiment et de diagnostics doivent '
                                     'être distincts et non imbriqués.'))
        if sortie.is_symlink() or (sortie.exists() and not sortie.is_dir()):
            raise ValueError(t('Le dossier de diagnostics prévu n’est pas valide.'))
        return site

    def enregistrer_site(self, identifiant, nom, repertoire, hebergeur=None, acces_ssh=None,
                         type_outil=..., version=..., formule=..., domaine=..., domaines_confiance=...):
        if not nom.strip():
            raise ValueError(t('Renseignez le nom du site.'))
        if acces_ssh is not None and (type(acces_ssh) not in (int, bool) or acces_ssh not in (0, 1)):
            raise ValueError(t('Accès SSH non reconnu.'))
        # Sans ces arguments, les domaines enregistrés sont conservés.
        domaines = {}
        if domaine is not ...:
            if not (domaine or '').strip():
                raise ValueError(t('Renseignez le domaine du site.'))
            domaines['domaine'] = lire_domaine(domaine)
        if domaines_confiance is not ...:
            domaines['domaines_confiance'] = ', '.join(lire_domaines(domaines_confiance or '')) or None
        with self.connexion() as c:
            config = c.execute('SELECT * FROM configuration').fetchone()
            if not config:
                raise ValueError(t('Enregistrez d’abord les paramètres dans Zone fantôme.'))
            travail = chemin_dossier(config['zone_fantome'], self.base.parent)
            blancs = chemin_dossier(config['repertoire_blanchis'], travail)
            site = self._verifier_dossiers(repertoire, travail, blancs)
            if not site.is_dir():
                raise ValueError(t('Le dossier du site à analyser doit exister.'))
            for autre in c.execute('SELECT * FROM sites'):
                if autre['id'] == identifiant:
                    continue
                chemin = chemin_dossier(autre['repertoire_site_pirate'], travail)
                if site.name.casefold() == chemin.name.casefold():
                    raise ValueError(t('Un autre site utilise déjà ce nom de dossier et la même sortie de diagnostics.'))
                for premier in (site, (travail / (site.name + ' - Diagnostics')).resolve()):
                    for second in (chemin, (travail / (chemin.name + ' - Diagnostics')).resolve()):
                        if premier.is_relative_to(second) or second.is_relative_to(premier):
                            raise ValueError(t('Les dossiers des sites et de leurs diagnostics ne doivent '
                                             'pas se chevaucher.'))
                if nom.strip().casefold() == autre['site'].casefold():
                    raise ValueError(t('Un site porte déjà ce nom.'))
            ancien = c.execute('SELECT type,version,hebergeur,formule FROM sites WHERE id=?', (identifiant,)).fetchone()
            hebergeurs = charger_connaissances()[1]
            if (hebergeur is not None and hebergeur not in hebergeurs
                    and hebergeur not in ('Siteground', 'Alwaysdata')
                    and not (ancien and hebergeur == ancien['hebergeur'])):
                raise ValueError(t('Hébergeur non reconnu.'))
            if formule is ...:
                formule = ancien['formule'] if ancien and hebergeur == ancien['hebergeur'] else None
            if (formule is not None and formule not in hebergeurs.get(hebergeur, ())
                    and not (ancien and hebergeur == ancien['hebergeur'] and formule == ancien['formule'])):
                raise ValueError(t('Formule non reconnue pour cet hébergeur.'))
            if type_outil is ...:
                type_outil = ancien['type'] if ancien else 'Inconnu'
            else:
                type_outil = (type_outil or '').strip() or 'Inconnu'
            if version is ...:
                version = ancien['version'] if ancien else 'Inconnue'
            else:
                version = (version or '').strip() or 'Inconnue'
            valeurs = (nom.strip(), str(site.relative_to(travail)), config['id'], hebergeur, acces_ssh,
                       type_outil, version, formule)
            if identifiant is None:
                identifiant = c.execute('INSERT INTO sites(site,repertoire_site_pirate,configuration_id,hebergeur,acces_ssh,type,version,formule) '
                                        'VALUES (?,?,?,?,?,?,?,?)', valeurs).lastrowid
            elif c.execute('UPDATE sites SET site=?,repertoire_site_pirate=?,configuration_id=?,hebergeur=?,acces_ssh=?,type=?,version=?,formule=? WHERE id=?',
                           (*valeurs, identifiant)).rowcount != 1:
                raise ValueError(t('Le site à modifier n’existe plus.'))
            for colonne, valeur in domaines.items():
                c.execute('UPDATE sites SET ' + colonne + '=? WHERE id=?', (valeur, identifiant))
            return identifiant

    def bases(self, site_id):
        with self.connexion() as c:
            return [dict(r) for r in c.execute('SELECT * FROM bases_donnees WHERE site_id=? ORDER BY id', (site_id,))]

    def enregistrer_base(self, identifiant, site_id, acces):
        """Ajouter ou modifier une base ; sans la clé mot_de_passe_chiffre, le mot de passe enregistré est conservé."""
        champs = ('nom_affiche', 'outil', 'type_base', 'serveur', 'port', 'nom_base', 'utilisateur', 'prefixe_tables')
        if acces.get('port') is not None and not 1 <= acces['port'] <= 65535:
            raise ValueError(t('Le port doit être un nombre compris entre 1 et 65535.'))
        valeurs = {champ: (acces.get(champ) or '').strip() or None if champ != 'port' else acces.get('port') for champ in champs}
        if 'mot_de_passe_chiffre' in acces:
            valeurs['mot_de_passe_chiffre'] = acces['mot_de_passe_chiffre']
        with self.connexion() as c:
            if identifiant is None:
                return c.execute('INSERT INTO bases_donnees(site_id,' + ','.join(valeurs) + ') VALUES (?' + ',?' * len(valeurs) + ')',
                                 (site_id, *valeurs.values())).lastrowid
            if c.execute('UPDATE bases_donnees SET ' + ','.join(champ + '=?' for champ in valeurs) + ' WHERE id=? AND site_id=?',
                         (*valeurs.values(), identifiant, site_id)).rowcount != 1:
                raise ValueError(t('La base à modifier n’existe plus.'))
            return identifiant

    def retirer_base(self, identifiant):
        with self.connexion() as c:
            # Effacer aussi du fichier les octets du mot de passe retiré.
            c.execute('PRAGMA secure_delete=ON')
            c.execute('DELETE FROM bases_donnees WHERE id=?', (identifiant,))

    def verifier_scan(self, identifiant):
        # Même lecture et mêmes contrôles du moteur, sans démarrer une analyse.
        from modules import sp_scan
        configuration = charger_configuration(identifiant, self.base)
        sp_scan.configurer(configuration, dossier_configuration=self.base.parent)
        sp_scan.validerRepertoires()
        return configuration
