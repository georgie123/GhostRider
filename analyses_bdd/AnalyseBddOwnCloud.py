"""Analyse BDD OwnCloud, configurée dans configs/ScanOwnCloud_Config.py."""
import sys
from pathlib import Path
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import builtins
import re
from datetime import datetime

from tabulate import tabulate as tabBrut
import pandas as pd
try:
    from termcolor import colored
except ImportError:
    def colored(texte, *args, **kwargs):
        return texte

from configs import ScanOwnCloud_Config as configuration
from modules.connexion_bdd import CheminAnalyse, PreparerAnalyse, AssemblageColonnes
cheminRacinePiratage = CheminAnalyse(configuration)

from modules.motifs_recherche import chainesSuspectsBdd
from configs.ScanOwnCloud_Config import (
    BDD_TABLES_CHAMPS_SENSIBLES as TABLES_CHAMPS_SENSIBLES_OWNCLOUD,
    BDD_MOTIFS_CHAMPS_SENSIBLES as MOTIFS_CHAMPS_SENSIBLES_OWNCLOUD,
    BDD_TABLES_FIGEES_TOTALEMENT as TABLES_FIGEES_TOTALEMENT_OWNCLOUD,
    BDD_TABLES_FIGEES_INSERTION as TABLES_FIGEES_INSERTION_OWNCLOUD,
    BDD_TABLES_FIGEES_ECRITURE as TABLES_FIGEES_ECRITURE_OWNCLOUD,
    BDD_TABLES_FIGEES_SUPPRESSION as TABLES_FIGEES_SUPPRESSION_OWNCLOUD,
    BDD_TABLES_FIGEES_TOTALEMENT_EXTRA as TABLES_FIGEES_TOTALEMENT_EXTRA_OWNCLOUD,
    BDD_TABLES_FIGEES_INSERTION_EXTRA as TABLES_FIGEES_INSERTION_EXTRA_OWNCLOUD,
    BDD_TABLES_FIGEES_ECRITURE_EXTRA as TABLES_FIGEES_ECRITURE_EXTRA_OWNCLOUD,
    BDD_TABLES_FIGEES_SUPPRESSION_EXTRA as TABLES_FIGEES_SUPPRESSION_EXTRA_OWNCLOUD
)

# SUPPRESSION DES SORTIES D'UN RUN PRÉCÉDENT DÈS LE DÉPART : ÉVITE QU'UN FICHIER ANCIEN, LAISSÉ PAR UN RUN INTERROMPU EN COURS DE ROUTE,
# SOIT PRIS PAR ERREUR POUR LE RÉSULTAT DE CE RUN-CI SI CELUI-CI ÉCHOUE AVANT DE RÉGÉNÉRER CE MÊME FICHIER

from modules.audit_bdd import RetirerSecrets, ValeurAudit, ScriptsExternes

# PROTÈGE LES EXPORTS ET LEURS RÉSUMÉS SANS MODIFIER LES DONNÉES ANALYSÉES.
from modules.audit_bdd import ExporterAudit as exporterExcelMisEnForme

# LES TABLEAUX CONSOLE NE DOIVENT PAS DIFFUSER LES SECRETS DES COLONNES.
def tab(Donnees, **Options):
    return tabBrut(RetirerSecrets(Donnees), **Options)

# LANCE L’ANALYSE UNIQUEMENT SUR APPEL EXPLICITE, JAMAIS À L’IMPORT.
def analyser():
    Acces = PreparerAnalyse(configuration, 'owncloud')
    from sqlalchemy import text
    engine = Acces.moteur
    erreursAnalyse = []
    domainSource = Acces.domainSource
    hostSource = Acces.hostSource
    portDbSource = Acces.portDbSource
    userDbSource = Acces.userDbSource
    nameDbSource = Acces.nameDbSource
    pwdDbSource = Acces.pwdDbSource
    prefixTableSource = Acces.prefixTableSource
    try:
        cheminRacinePiratage.mkdir(parents=True, exist_ok=True)
        for nomFichierPrecedent in ('SQL_0_FixBddOc.sql', 'SQL_0_AuditComptesOc.sql', 'SQL_0_AuditObjetsSqlOc.sql', 'Audit Comptes NonBloqués- Oc.xlsx', 'Audit Comptes NonBloqués Oc.xlsx', 'Audit Comptes Analyse Oc.xlsx', 'SQL_0_BlocageTablesOc.sql', 'Rapport Analyse BDD - Oc.txt'):
            (cheminRacinePiratage / nomFichierPrecedent).unlink(missing_ok=True)

        # CHEMIN DU FICHIER SQL REGROUPANT TOUTES LES REQUÊTES DE CORRECTION PROPOSÉES (JAMAIS EXÉCUTÉ AUTOMATIQUEMENT)
        cheminRequetesCorrection = cheminRacinePiratage / 'SQL_0_FixBddOc.sql'

        # LONGUEUR MAXIMALE D'UNE VALEUR D'ORIGINE AFFICHÉE EN COMMENTAIRE (ÉVITE UN FICHIER ILLISIBLE SUR UN BLOB GÉANT)
        LONGUEUR_MAX_VALEUR_AFFICHEE = configuration.BDD_LONGUEUR_MAX_VALEUR_AFFICHEE

        # COLONNES STOCKANT DE LA CONFIGURATION LÉGITIME (SÉRIALISATION PHP OU JSON), PAS DU CONTENU ÉDITORIAL : UN VIDAGE COMPLET
        # FAIT PERDRE DES RÉGLAGES SANS RAPPORT AVEC LE PIRATAGE, DONC ON PROPOSE UN SELECT DE CONSULTATION PLUTÔT QU'UN UPDATE DE VIDAGE
        COLONNES_CONFIGURATION_SENSIBLES = configuration.BDD_COLONNES_CONFIGURATION_SENSIBLES

        # TABLES À EXCLURE DE L'ANALYSE, SANS LE PRÉFIXE : AUCUNE CONNUE POUR L'INSTANT CÔTÉ OWNCLOUD (MÊME MÉCANISME QUE fabrik_elements
        # CÔTÉ JOOMLA) - À COMPLÉTER SI UNE TABLE GÉNÈRE DES FAUX POSITIFS SYSTÉMATIQUES
        TABLES_EXCLUES_OWNCLOUD = configuration.BDD_TABLES_EXCLUES

        # TRONQUE ET NETTOIE UNE VALEUR POUR UN AFFICHAGE LISIBLE SUR UNE SEULE LIGNE DE COMMENTAIRE SQL
        def tronquerValeur(valeur, colonne=None):
            texte = str(ValeurAudit(valeur, colonne)).replace('\n', ' ').replace('\r', ' ')
            if len(texte) > LONGUEUR_MAX_VALEUR_AFFICHEE:
                texte = texte[:LONGUEUR_MAX_VALEUR_AFFICHEE] + '...'
            return texte

        # ÉCHAPPE UN MOTIF POUR UNE INSERTION SÛRE DANS UN LITTÉRAL SQL ENTRE GUILLEMETS SIMPLES
        def echapperPourSql(motif):
            return motif.replace('\\', '\\\\').replace("'", "\\'")

        # CONVERTIT UNE VALEUR DE CLÉ EN LITTÉRAL SQL POUR LES REQUÊTES PROPOSÉES, JAMAIS EXÉCUTÉES PAR LE SCRIPT
        def valeurPourSql(valeur):
            if pd.isna(valeur):
                return 'NULL'
            if isinstance(valeur, bool):
                return '1' if valeur else '0'
            if isinstance(valeur, (int, float)):
                return str(valeur)
            return "'" + echapperPourSql(str(valeur)) + "'"

        # DÉCOUVRE LES CLÉS PRIMAIRES RÉELLES DE TOUTES LES TABLES, Y COMPRIS LES CLÉS COMPOSITES
        def decouvrirClesPrimaires(engine, nomBase):
            sqlCles = text('SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA = :base AND CONSTRAINT_NAME = \'PRIMARY\' ORDER BY TABLE_NAME, ORDINAL_POSITION ;')
            dfCles = pd.read_sql_query(sqlCles, engine, params={'base': nomBase})
            cles = {}
            for nomTable, groupe in dfCles.groupby('TABLE_NAME', sort=False):
                cles[nomTable] = groupe.sort_values('ORDINAL_POSITION')['COLUMN_NAME'].tolist()
            return cles

        # TESTE CHAQUE REGEX UNE SEULE FOIS AVEC LE MOTEUR MYSQL/MARIADB AVANT LE SCAN COMPLET
        def preValiderMotifs(engine, motifs):
            motifsValides = []
            motifsInvalides = []
            requeteTest = text("SELECT 'test' REGEXP :motif AS resultat ;")
            with engine.connect() as connexion:
                for motif in motifs:
                    try:
                        connexion.execute(requeteTest, {'motif': motif}).scalar()
                        motifsValides.append(motif)
                    except Exception as erreur:
                        erreursAnalyse.append(type(erreur).__name__)
                        motifsInvalides.append((motif, str(erreur)))
            return motifsValides, motifsInvalides

        # AUDITE TRIGGERS, ÉVÉNEMENTS, ROUTINES ET VUES AVEC LES MÊMES REGEX QUE LE SCAN DES DONNÉES
        def auditerObjetsSql(engine, nomBase, motifsValides, cheminAudit):
            sources = [
                ('TRIGGER', 'TRIGGERS', 'TRIGGER_NAME', 'ACTION_STATEMENT'),
                ('EVENT', 'EVENTS', 'EVENT_NAME', 'EVENT_DEFINITION'),
                ('ROUTINE', 'ROUTINES', 'ROUTINE_NAME', 'ROUTINE_DEFINITION'),
                ('VIEW', 'VIEWS', 'TABLE_NAME', 'VIEW_DEFINITION')]
            resultats = {}
            for typeObjet, tableInformation, colonneNom, colonneDefinition in sources:
                for motif in motifsValides:
                    requete = text('SELECT `' + colonneNom + '` AS nomObjet, `' + colonneDefinition + '` AS definitionObjet FROM INFORMATION_SCHEMA.`' + tableInformation + '` WHERE ' + ('TRIGGER_SCHEMA' if tableInformation == 'TRIGGERS' else 'EVENT_SCHEMA' if tableInformation == 'EVENTS' else 'ROUTINE_SCHEMA' if tableInformation == 'ROUTINES' else 'TABLE_SCHEMA') + ' = :base AND `' + colonneDefinition + '` REGEXP :motif ;')
                    try:
                        dfObjets = pd.read_sql_query(requete, engine, params={'base': nomBase, 'motif': motif})
                    except Exception as erreur:
                        erreursAnalyse.append(type(erreur).__name__)
                        print(colored('\nÉchec audit ' + typeObjet + ' : ' + str(erreur), 'red'))
                        continue
                    for _, ligne in dfObjets.iterrows():
                        cle = (typeObjet, ligne['nomObjet'])
                        if cle not in resultats:
                            resultats[cle] = {'definition': ligne['definitionObjet'], 'motifs': []}
                        resultats[cle]['motifs'].append(motif)
            with open(cheminAudit, 'w', encoding='utf-8') as fichierAudit:
                fichierAudit.write('-- AUDIT DES OBJETS SQL POUVANT SERVIR DE PERSISTANCE : TRIGGERS, EVENTS, ROUTINES ET VUES\n')
                fichierAudit.write('-- AUCUNE MODIFICATION N\'EST EXÉCUTÉE NI PROPOSÉE AUTOMATIQUEMENT : TOUT OBJET SIGNALÉ DOIT ÊTRE INSPECTÉ MANUELLEMENT\n\n')
                if not resultats:
                    fichierAudit.write('-- AUCUN OBJET SQL NE CORRESPOND AUX MOTIFS VALIDES\n')
                for (typeObjet, nomObjet), details in sorted(resultats.items()):
                    fichierAudit.write('-- ' + typeObjet + ' : ' + str(nomObjet) + '\n')
                    fichierAudit.write('-- Motif(s) : ' + ' | '.join(details['motifs']) + '\n')
                    fichierAudit.write('-- Définition : ' + tronquerValeur(details['definition']) + '\n\n')
            return len(resultats)

        # AUDITE UNE TABLE DE JOURNAL DONT LE SCHÉMA PEUT VARIER SELON LA VERSION DU CMS
        def auditerTableJournal(engine, nomTable, candidatsTri):
            requeteExiste = text('SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table ;')
            with engine.connect() as connexion:
                existe = connexion.execute(requeteExiste, {'base': nameDbSource, 'table': nomTable}).scalar()
            if not existe:
                return None, None
            dfColonnes = pd.read_sql_query(text('SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table ORDER BY ORDINAL_POSITION ;'), engine, params={'base': nameDbSource, 'table': nomTable})
            colonnes = dfColonnes['COLUMN_NAME'].tolist()
            colonneTri = next((colonne for colonne in candidatsTri if colonne in colonnes), None)
            requete = 'SELECT * FROM `' + nomTable + '`'
            if colonneTri:
                requete += ' ORDER BY `' + colonneTri + '` DESC'
            requete += ' LIMIT ' + str(configuration.BDD_LIMITE_JOURNAUX) + ' ;'
            return pd.read_sql_query(requete, engine), requete


        cheminRacinePiratage.mkdir(parents=True, exist_ok=True)
        cheminRapportBdd = cheminRacinePiratage / 'Rapport Analyse BDD - Oc.txt'
        rapportBdd = open(cheminRapportBdd, 'w', encoding='utf-8')
        feuillesAnalyse = {}
        indicesForensic = []

        # Helpers dynamiques : seules les structures réellement présentes sont interrogées.
        def tableExiste(engine, nomTable):
            with engine.connect() as connexion:
                return bool(connexion.execute(text('SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table'), {'base': nameDbSource, 'table': nomTable}).scalar())

        def colonnesTable(engine, nomTable):
            if not tableExiste(engine, nomTable):
                return []
            return pd.read_sql_query(text('SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table ORDER BY ORDINAL_POSITION'), engine, params={'base': nameDbSource, 'table': nomTable})['COLUMN_NAME'].tolist()

        def identifiantSql(nom):
            return '`' + str(nom).replace('`', '``') + '`'

        def rapportSection(titre):
            rapportLigne('\n=== ' + titre + ' ===')

        def rapportLigne(texte=''):
            rapportBdd.write(str(texte) + '\n')
            rapportBdd.flush()

        # Console et rapport progressif partagent les mêmes messages, sans codes ANSI.
        def print(*valeurs, **options):
            builtins.print(*valeurs, **options)
            message = options.get('sep', ' ').join(str(v) for v in valeurs)
            rapportLigne(re.sub(r'\x1b\[[0-9;]*m', '', message))

        # VÉRIFICATION DE COHÉRENCE DES LISTES DE BLOCAGE : TABLES_FIGEES_TOTALEMENT_OWNCLOUD(_EXTRA) NE DOIT JAMAIS SE CROISER
        # AVEC AUCUNE DES 3 LISTES PARTIELLES DE SA PROPRE FAMILLE (INSERTION/ECRITURE/SUPPRESSION). EN REVANCHE LES 3 LISTES
        # PARTIELLES PEUVENT SE CROISER ENTRE ELLES (EX. INSERT + DELETE BLOQUÉS, UPDATE AUTORISÉ).
        def verifierConflitsBlocage(nomFamille, totalement, insertion, ecriture, suppression):
            partielles = insertion | ecriture | suppression
            conflits = totalement & partielles
            if conflits:
                for table in sorted(conflits):
                    print(colored('CONFLIT (' + nomFamille + ') : "' + table + '" est à la fois dans TABLES_FIGEES_TOTALEMENT_OWNCLOUD et dans au moins une liste partielle (INSERTION/ECRITURE/SUPPRESSION)', 'red'))
                raise SystemExit('Arrêt : conflit de configuration dans ' + nomFamille + ', corrigez configs/ScanOwnCloud_Config.py avant de relancer.')

        verifierConflitsBlocage('TABLES_FIGEES_* (in-OwnCloud)', TABLES_FIGEES_TOTALEMENT_OWNCLOUD, TABLES_FIGEES_INSERTION_OWNCLOUD, TABLES_FIGEES_ECRITURE_OWNCLOUD, TABLES_FIGEES_SUPPRESSION_OWNCLOUD)
        verifierConflitsBlocage('TABLES_FIGEES_*_EXTRA_OWNCLOUD', TABLES_FIGEES_TOTALEMENT_EXTRA_OWNCLOUD, TABLES_FIGEES_INSERTION_EXTRA_OWNCLOUD, TABLES_FIGEES_ECRITURE_EXTRA_OWNCLOUD, TABLES_FIGEES_SUPPRESSION_EXTRA_OWNCLOUD)

        VERBE_PAR_EVENEMENT_OWNCLOUD = {'INSERT': 'INSERTION', 'UPDATE': 'ÉCRITURE', 'DELETE': 'SUPPRESSION'}

        # ACCUMULE LES ÉVÉNEMENTS À BLOQUER PAR TABLE : LES LISTES PARTIELLES PEUVENT SE CUMULER SANS S'ÉCRASER.
        def construireEvenementsParTable(totalement, insertion, ecriture, suppression):
            evenementsParTable = {}
            for nomTable in totalement:
                evenementsParTable[nomTable] = ['INSERT', 'UPDATE', 'DELETE']
            for nomTable in insertion:
                evenementsParTable.setdefault(nomTable, [])
                if 'INSERT' not in evenementsParTable[nomTable]:
                    evenementsParTable[nomTable].append('INSERT')
            for nomTable in ecriture:
                evenementsParTable.setdefault(nomTable, [])
                if 'UPDATE' not in evenementsParTable[nomTable]:
                    evenementsParTable[nomTable].append('UPDATE')
            for nomTable in suppression:
                evenementsParTable.setdefault(nomTable, [])
                if 'DELETE' not in evenementsParTable[nomTable]:
                    evenementsParTable[nomTable].append('DELETE')
            return evenementsParTable

        # CONSTRUIT LES CREATE TRIGGER ET LES COMMANDES DE DÉBLOCAGE COMMENTÉES ; prefixe VAUT prefixTableSource POUR OWNCLOUD,
        # ET '' POUR UNE ÉVENTUELLE TABLE EXTRA-OWNCLOUD SANS PRÉFIXE. LES TABLES ABSENTES SONT IGNORÉES POUR TENIR COMPTE DES
        # VARIATIONS DE SCHÉMA ENTRE INSTALLATIONS/VERSIONS OWNCLOUD.
        def construireSegmentsBlocage(evenementsParTable, prefixe):
            segments = []
            for nomTableSansPrefixe, evenements in evenementsParTable.items():
                nomTableComplet = prefixe + nomTableSansPrefixe
                if not tableExiste(engine, nomTableComplet):
                    rapportLigne('Blocage ignoré : table absente ' + nomTableComplet)
                    continue
                segment = '-- BLOQUER LA TABLE ' + nomTableSansPrefixe.upper() + ' (' + '/'.join(evenements) + ')\n'
                nomsTriggers = []
                for evenement in evenements:
                    nomTrigger = 'bloquer_' + evenement.lower() + '_' + nomTableComplet
                    nomsTriggers.append(nomTrigger)
                    segment += (
                        'CREATE TRIGGER `' + nomTrigger + '`\n'
                        + 'BEFORE ' + evenement + ' ON `' + nomTableComplet + '`\n'
                        + 'FOR EACH ROW\n'
                        + "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '" + VERBE_PAR_EVENEMENT_OWNCLOUD[evenement] + " BLOQUÉE VOLONTAIREMENT SUR " + nomTableComplet.upper() + "' ;\n\n"
                    )
                segment += '-- DÉBLOQUER LA TABLE ' + nomTableSansPrefixe.upper() + '\n'
                for nomTrigger in nomsTriggers:
                    segment += '-- DROP TRIGGER `' + nomTrigger + '` ;\n'
                segment += '\n'
                segments.append(segment)
            return segments

        def analyserChampsSensibles(structure, motifs):
            rapportSection('ANALYSE CIBLÉE DES CHAMPS SENSIBLES')
            for table, candidates in structure.items():
                nom = prefixTableSource + table
                try:
                    presentes = colonnesTable(engine, nom)
                    colonnes = [c for c in candidates if c in presentes]
                    if not colonnes or not motifs:
                        rapportLigne(nom + ' : table/colonnes absentes ou motifs vides, analyse ignorée')
                        continue
                    # LOCATE traite les fragments littéralement (ni wildcard LIKE ni SQL interpolé).
                    conditions = ['LOCATE(:m' + str(i) + ', LOWER(CAST(' + identifiantSql(c) + ' AS CHAR))) > 0' for c in colonnes for i in range(len(motifs))]
                    requete = text('SELECT * FROM ' + identifiantSql(nom) + ' WHERE ' + ' OR '.join(conditions))
                    df = pd.read_sql_query(requete, engine, params={'m' + str(i): m.lower() for i, m in enumerate(motifs)})
                    print(str(len(df)) + ' ligne(s) à examiner dans ' + nom)
                    if not df.empty:
                        feuillesAnalyse['Cible ' + str(len(feuillesAnalyse) + 1)] = df
                        indicesForensic.append({'Source': nom, 'Indice': 'Contenu ciblé à examiner (pas une preuve)', 'Nombre': len(df)})
                        print(tab(df.head(10), headers='keys', tablefmt='psql', showindex=False))
                except Exception as erreur:
                    erreursAnalyse.append(type(erreur).__name__)
                    print('ÉCHEC analyse ciblée ' + nom + ' : ' + str(erreur))

        def lireForensic(table, onglet, filtre=None, params=None):
            nom = prefixTableSource + table
            try:
                colonnes = colonnesTable(engine, nom)
                if not colonnes:
                    rapportLigne('Forensic : table absente ' + nom)
                    return None
                # Ne pas recopier les secrets d'authentification dans les nouveaux exports.
                colonnes = [c for c in colonnes if not any(m in c.lower() for m in ('password', 'passwd', 'secret', 'token', 'salt'))]
                if not colonnes:
                    return None
                requete = 'SELECT ' + ', '.join(identifiantSql(c) for c in colonnes) + ' FROM ' + identifiantSql(nom)
                if filtre:
                    requete += ' WHERE ' + filtre
                tri = next((c for c in ('last_check', 'last_login', 'last_attempt', 'occurred', 'created', 'id') if c in colonnes), None)
                if tri:
                    requete += ' ORDER BY ' + identifiantSql(tri) + ' DESC'
                df = pd.read_sql_query(text(requete), engine, params=params or {})
                feuillesAnalyse[onglet] = df
                rapportLigne(onglet + ' : ' + str(len(df)) + ' ligne(s)')
                return df
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print('ÉCHEC forensic ' + nom + ' : ' + str(erreur))
                return None

        def synthetiserEchecs(df):
            # Synthèse de l'échantillon explicitement limité à 1000 lignes par l'audit existant.
            groupes = [c for c in ('ip', 'ip_address', 'uid', 'user_id', 'username', 'users_name', 'action') if c in df.columns]
            if not groupes:
                return pd.DataFrame([{'Lignes exportées (maximum 1000)': len(df)}])
            groupe = df.groupby(groupes, dropna=False)
            resultat = groupe.size().rename('Nombre de lignes (échantillon)').to_frame()
            date = next((c for c in ('last_attempt', 'attempt_time', 'occurred', 'attempted_at', 'created_at', 'created') if c in df.columns), None)
            if date:
                resultat['Première trace (échantillon)'] = groupe[date].min()
                resultat['Dernière trace (échantillon)'] = groupe[date].max()
            return resultat.reset_index().sort_values('Nombre de lignes (échantillon)', ascending=False)

        rapportSection('ANALYSE BDD OwnCloud — ' + datetime.now().isoformat(timespec='seconds'))
        rapportLigne('Base : ' + str(nameDbSource) + ' | Hôte : ' + str(hostSource) + ' | Préfixe : ' + str(prefixTableSource))

        # CONSTRUCTION DE L'URL VIA URL.create : ÉCHAPPE AUTOMATIQUEMENT LES CARACTÈRES SPÉCIAUX DU MOT DE PASSE (@, :, /, %...)

        # OUVERTURE DU FICHIER D'EXPORT DÈS LE DÉPART, POUR CONSULTATION EN COURS DE SCAN
        cheminRequetesCorrection.parent.mkdir(parents=True, exist_ok=True)
        fichierExport = open(cheminRequetesCorrection, 'w', encoding='utf-8')
        fichierExport.write('-- REQUÊTES DE CORRECTION GÉNÉRÉES AUTOMATIQUEMENT, À RELIRE UNE PAR UNE AVANT EXÉCUTION\n')
        fichierExport.write('-- AUCUNE N\'A ÉTÉ EXÉCUTÉE PAR CE SCRIPT\n')
        fichierExport.write('-- LES MOTIFS SONT DE VRAIES REGEX (OPÉRATEUR REGEXP), PAS DE SIMPLES SOUS-CHAÎNES : LA SYNTAXE REGEXP DE MySQL/MariaDB EST PROCHE DE PCRE MAIS PAS IDENTIQUE À CELLE DE PYTHON, TESTEZ UN MOTIF AU BESOIN\n')
        fichierExport.write('-- TOUTES LES VALEURS D\'ORIGINE TROUVÉES SONT LISTÉES CI-DESSOUS (TRONQUÉES À ' + str(LONGUEUR_MAX_VALEUR_AFFICHEE) + ' CARACTÈRES) : VÉRIFIEZ SI UN VIDAGE COMPLET EST ADAPTÉ OU SI SEUL LE FRAGMENT SUSPECT DOIT ÊTRE RETIRÉ\n')
        fichierExport.write('-- CONTRAIREMENT À JOOMLA/LIMESURVEY, UNE LIGNE OWNCLOUD TOUCHÉE EST SOUVENT ENTIÈREMENT ILLÉGITIME (JOB, PARTAGE, JETON OU MONTAGE EXTERNE INJECTÉ) PLUTÔT QU\'UN CHAMP ÉDITORIAL POLLUÉ : ENVISAGEZ UN DELETE DE LA LIGNE PLUTÔT QU\'UN VIDAGE DE COLONNE APRÈS VÉRIFICATION\n')
        fichierExport.write('-- POUR LES COLONNES ' + ', '.join(sorted(COLONNES_CONFIGURATION_SENSIBLES)) + ' : UN SELECT DE CONSULTATION EST PROPOSÉ À LA PLACE DE L\'UPDATE, CORRECTION MANUELLE RECOMMANDÉE (VOIR EXPLICATION)\n\n')
        fichierExport.flush()


        analyserChampsSensibles(TABLES_CHAMPS_SENSIBLES_OWNCLOUD, MOTIFS_CHAMPS_SENSIBLES_OWNCLOUD)

        # GÉNÈRE LE SCRIPT DE BLOCAGE/DÉBLOCAGE SELON LES 4 NIVEAUX DE RESTRICTION OWNCLOUD, SANS L'EXÉCUTER AUTOMATIQUEMENT.
        # COMME POUR JOOMLA ET LIMESURVEY, LE FICHIER COMMENCE PAR SUPPRIMER TOUS LES TRIGGERS "bloquer_*" RÉELLEMENT PRÉSENTS
        # EN BASE AVANT DE RECRÉER CEUX DÉCRITS PAR configs/ScanOwnCloud_Config.py. UNE TABLE RETIRÉE OU DÉPLACÉE D'UNE LISTE NE CONSERVE
        # DONC PAS UN ANCIEN TRIGGER OBSOLÈTE ET LE SCRIPT PEUT ÊTRE RELANCÉ SANS ERREUR "TRIGGER ALREADY EXISTS".
        print(colored('\nSCRIPT DE BLOCAGE/DÉBLOCAGE', 'blue'))
        rapportSection('BLOCAGE PAR TRIGGERS — SCRIPT NON EXÉCUTÉ')
        cheminBlocageTables = cheminRacinePiratage / 'SQL_0_BlocageTablesOc.sql'

        evenementsParTableOwnCloud = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_OWNCLOUD, TABLES_FIGEES_INSERTION_OWNCLOUD, TABLES_FIGEES_ECRITURE_OWNCLOUD, TABLES_FIGEES_SUPPRESSION_OWNCLOUD)
        evenementsParTableExtra = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_EXTRA_OWNCLOUD, TABLES_FIGEES_INSERTION_EXTRA_OWNCLOUD, TABLES_FIGEES_ECRITURE_EXTRA_OWNCLOUD, TABLES_FIGEES_SUPPRESSION_EXTRA_OWNCLOUD)

        segmentsBlocage = []
        segmentsBlocage += construireSegmentsBlocage(evenementsParTableOwnCloud, prefixTableSource)
        if evenementsParTableExtra:
            segmentsBlocage.append('-- TABLES EXTRA-OWNCLOUD (SANS PRÉFIXE, AUTRE APPLICATION PARTAGEANT CETTE BASE)\n\n')
            segmentsBlocage += construireSegmentsBlocage(evenementsParTableExtra, '')

        contenuBlocageTables = ''.join(segmentsBlocage)

        # NETTOYAGE PRÉALABLE IDENTIQUE AU MÉCANISME JOOMLA/LIMESURVEY : TOUS LES TRIGGERS "bloquer_*" RÉELLEMENT PRÉSENTS
        # DANS CETTE BASE SONT DÉCOUVERTS DYNAMIQUEMENT ET AJOUTÉS EN DROP TRIGGER IF EXISTS EN TÊTE DU FICHIER AVANT TOUT CREATE TRIGGER.
        requeteTriggersExistants = text("SELECT TRIGGER_NAME FROM INFORMATION_SCHEMA.TRIGGERS WHERE TRIGGER_SCHEMA = :base AND TRIGGER_NAME LIKE 'bloquer\\_%' ORDER BY TRIGGER_NAME ;")
        try:
            dfTriggersExistants = pd.read_sql_query(requeteTriggersExistants, engine, params={'base': nameDbSource})
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de la découverte des triggers "bloquer_*" existants : ' + str(erreur), 'red'))
            entetesSuppressionTriggers = ''
        else:
            entetesSuppressionTriggers = '-- SUPPRESSION PRÉALABLE DE TOUS LES TRIGGERS "bloquer_*" EXISTANT RÉELLEMENT EN BASE (' + str(dfTriggersExistants.shape[0]) + ' TROUVÉ(S)), AVANT RECRÉATION CI-DESSOUS\n'
            for nomTriggerExistant in dfTriggersExistants['TRIGGER_NAME'].tolist():
                entetesSuppressionTriggers += 'DROP TRIGGER IF EXISTS `' + nomTriggerExistant + '` ;\n'
            entetesSuppressionTriggers += '\n'

        contenuBlocageTables = entetesSuppressionTriggers + contenuBlocageTables
        cheminBlocageTables.write_text(contenuBlocageTables, encoding='utf-8')
        print(colored('Script de blocage généré pour ' + str(len(evenementsParTableOwnCloud) + len(evenementsParTableExtra)) + ' table(s) : ' + str(cheminBlocageTables), 'green'))

        rapportSection('ANALYSE AVANCÉE')

        # LISTER TOUTES LES TABLES ET COLONNES DE LA BASE
        sql = text('SELECT TABLE_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base')
        dfStructure = pd.read_sql_query(sql, engine, params={'base': nameDbSource})
        print('\n' + str(dfStructure['TABLE_NAME'].nunique()) + ' table(s), ' + str(dfStructure.shape[0]) + ' colonne(s) :')
        print(tab(dfStructure.head(10), headers='keys', tablefmt='psql', showindex=False))
        print('')

        # DÉCOUVERTE DES CLÉS PRIMAIRES RÉELLES ET PRÉVALIDATION UNIQUE DES REGEX
        clesPrimaires = decouvrirClesPrimaires(engine, nameDbSource)
        motifsValides, motifsInvalides = preValiderMotifs(engine, chainesSuspectsBdd)
        for motif, erreur in motifsInvalides:
            print(colored('\nATTENTION : le motif "' + motif + '" a été rejeté par le moteur REGEXP de ce serveur (' + erreur + ') - il sera ignoré pendant toute cette analyse.', 'red'))
        print(colored('\nMotifs REGEXP valides : ' + str(len(motifsValides)) + '/' + str(len(chainesSuspectsBdd)), 'cyan'))

        # FABRIQUER LES REQUÊTES, EN ÉCARTANT LES TABLES EXCLUES
        Assemblage = AssemblageColonnes(dfStructure, configuration)

        # COMPTEUR DE REQUÊTES DE CORRECTION CIBLÉES EXPORTÉES
        compteurRequetesCorrection = 0

        for SearchWord in motifsValides:
            for a, b in Assemblage:
                clesTable = clesPrimaires.get(a, [])
                projectionCles = ', '.join('`' + cle + '` AS `__cle' + str(index) + '`' for index, cle in enumerate(clesTable))
                projection = (projectionCles + ', ' if projectionCles else '') + '`' + b + '` AS `__valeur`'
                sql = text('SELECT ' + projection + ' FROM `' + a + '` WHERE `' + b + '` REGEXP :motif ;')
                try:
                    df = pd.read_sql_query(sql, engine, params={'motif': SearchWord})
                except Exception as erreurRequete:
                    erreursAnalyse.append(type(erreurRequete).__name__)
                    print(colored('\nÉchec de lecture table "' + a + '", colonne "' + b + '" : ' + str(erreurRequete), 'red'))
                    continue
                if df.shape[0] == 0:
                    continue

                print(colored('\nAttention table "' + a + '", colonne "' + b + '", ' + str(df.shape[0]) + ' ligne(s) à surveiller :', 'red'))
                print(tab(RetirerSecrets(df.head(10), colonneValeur=b), headers='keys', tablefmt='psql', showindex=False))
                indicesForensic.append({'Source': a + '.' + b, 'Indice': 'REGEXP : ' + SearchWord, 'Nombre': len(df)})
                rapportLigne('Motif : ' + SearchWord)
                colonneSensible = b in COLONNES_CONFIGURATION_SENSIBLES
                motifEchappe = echapperPourSql(SearchWord)
                fichierExport.write('-- Table ' + a + ', colonne ' + b + ', motif "' + SearchWord + '", ' + str(df.shape[0]) + ' ligne(s) trouvée(s)\n')

                for _, ligne in df.iterrows():
                    fichierExport.write('-- Valeur d\'origine : ' + tronquerValeur(ligne['__valeur'], b) + '\n')
                    if not clesTable:
                        continue
                    conditionsCles = []
                    for index, cle in enumerate(clesTable):
                        valeurCle = ligne['__cle' + str(index)]
                        if pd.isna(valeurCle):
                            conditionsCles.append('`' + cle + '` IS NULL')
                        else:
                            conditionsCles.append('`' + cle + '` = ' + valeurPourSql(valeurCle))
                    conditionLigne = ' AND '.join(conditionsCles)
                    if colonneSensible:
                        requeteInspection = 'SELECT * FROM `' + a + '` WHERE ' + conditionLigne + ' ;'
                        fichierExport.write('-- Colonne de configuration sensible : correction manuelle uniquement\n')
                        fichierExport.write(requeteInspection + '\n')
                    else:
                        requeteCorrection = 'UPDATE `' + a + '` SET `' + b + '` = \'\' WHERE ' + conditionLigne + ' AND `' + b + '` REGEXP \'' + motifEchappe + '\' ;'
                        fichierExport.write(requeteCorrection + '\n')
                        compteurRequetesCorrection += 1
                if not clesTable:
                    requeteInspection = 'SELECT * FROM `' + a + '` WHERE `' + b + '` REGEXP \'' + motifEchappe + '\' ;'
                    fichierExport.write('-- ATTENTION : aucune clé primaire détectée, aucune correction UPDATE n\'est proposée automatiquement\n')
                    fichierExport.write(requeteInspection + '\n')
                fichierExport.write('\n')
                fichierExport.flush()

        fichierExport.close()
        if compteurRequetesCorrection > 0:
            print(colored('\n' + str(compteurRequetesCorrection) + ' requête(s) de correction ciblée(s) exportée(s) : ' + str(cheminRequetesCorrection), 'green'))
        else:
            cheminRequetesCorrection.unlink(missing_ok=True)
            print(colored('\nAucune correction réelle : fichier SQL de correction supprimé.', 'green'))

        rapportSection('OBJETS SQL DE PERSISTANCE')
        # AUDIT DES OBJETS SQL DE PERSISTANCE AVEC LES MOTIFS REGEXP VALIDES
        cheminAuditObjetsSql = cheminRacinePiratage / 'SQL_0_AuditObjetsSqlOc.sql'
        nombreObjetsSuspects = auditerObjetsSql(engine, nameDbSource, motifsValides, cheminAuditObjetsSql)
        print(colored('Audit des objets SQL exporté : ' + str(cheminAuditObjetsSql) + ' (' + str(nombreObjetsSuspects) + ' objet(s) suspect(s))', 'green'))


        # REQUÊTE D'AUDIT DES COMPTES UTILISATEURS : DERNIÈRE CONNEXION DE PLUS DE 12 MOIS
        # C'EST UN SIMPLE SELECT SANS RISQUE, EXÉCUTÉ DIRECTEMENT PLUTÔT QU'EXPORTÉ SEUL POUR RELECTURE
        # OWNCLOUD 10 NE STOCKE AUCUNE DATE DE RÉINITIALISATION/MODIFICATION DU MOT DE PASSE EN BASE (BCRYPT SANS MÉTADONNÉE DE DATE) :
        # LES 2 REQUÊTES CORRESPONDANTES NE SONT DONC PAS PROPOSÉES ICI, CONTRAIREMENT À JOOMLA/LIMESURVEY. POUR UN COMPTE SUSPECT,
        # FORCEZ LA RÉINITIALISATION VIA "php occ user:resetpassword <uid>" EN SSH PLUTÔT QUE DE CHERCHER CETTE INFORMATION EN BASE
        # DE MÊME, oc_users NE STOCKE AUCUNE DATE DE CRÉATION DE COMPTE : LA COLONNE N'EXISTE PAS EN CORE OWNCLOUD 10, ELLE NE PEUT
        # DONC PAS ÊTRE AJOUTÉE À LA REQUÊTE CI-DESSOUS, CONTRAIREMENT À registerDate (JOOMLA) ET created (LIMESURVEY)
        cheminRequetesComptes = cheminRacinePiratage / 'SQL_0_AuditComptesOc.sql'

        # LE GROUPE ADMINISTRATEUR EST ÉCARTÉ VIA L'APPARTENANCE AU GROUPE RÉSERVÉ 'admin' (NOM FIXE, NON RENOMMABLE, COMMUN À OWNCLOUD ET NEXTCLOUD)
        SOUS_REQUETE_ADMIN_OWNCLOUD = 'uid NOT IN (SELECT uid FROM ' + prefixTableSource + 'group_user WHERE gid = \'' + echapperPourSql(configuration.BDD_GROUPE_ADMIN) + '\')'

        # UN COMPTE DÉJÀ DÉSACTIVÉ (MÊME MÉCANISME QUE LA DÉSACTIVATION PROPOSÉE PLUS BAS : LIGNE preferences appid='core'/configkey='enabled'/configvalue='false')
        # EST DÉJÀ INOFFENSIF : ÉCARTÉ DE LA REQUÊTE
        CONDITION_DEJA_DESACTIVE_OWNCLOUD = 'u.uid NOT IN (SELECT userid FROM ' + prefixTableSource + 'preferences WHERE appid = \'core\' AND configkey = \'enabled\' AND configvalue = \'false\')'

        # lastLogin N'EST PAS DANS LA TABLE users MAIS DANS LA TABLE account (COLONNE last_login), RELIÉE À users VIA
        # users.uid = account.user_id (CONSTATÉ SUR CE SITE, DIFFÉRENT DE LA STRUCTURE ATTENDUE PAR DÉFAUT)
        # CROISÉ AVEC authtoken.last_check (DERNIÈRE ACTIVITÉ DE CHAQUE JETON : CLIENT DESKTOP, MOBILE, WebDAV, SESSION NAVIGATEUR),
        # CONFIRMÉ SUR CE SITE COMME UNE VRAIE SOURCE PEUPLÉE, SOUVENT PLUS À JOUR QUE account.last_login SEUL POUR UN COMPTE
        # RESTÉ CONNECTÉ VIA UN CLIENT SYNCHRONISÉ SANS NOUVELLE CONNEXION WEB EXPLICITE. LES 2 SONT AFFICHÉS SÉPARÉMENT POUR
        # LA RELECTURE (WHERE/ORDER BY UTILISENT LE PLUS RÉCENT DES 2 VIA GREATEST, MAIS LE CHOIX RESTE VISIBLE COMPTE PAR COMPTE)
        # LEFT JOIN CONSERVÉ POUR NE PAS PERDRE UN COMPTE SANS LIGNE account OU authtoken (ALORS TRAITÉ COMME "JAMAIS CONNECTÉ")

        # NOMS D'ONGLET EXCEL, DANS LE MÊME ORDRE QUE REQUETES_AUDIT_COMPTES_OWNCLOUD CI-DESSOUS (UNE SEULE ENTRÉE ICI, PAS DE SUIVI DU MOT DE PASSE POSSIBLE)
        ONGLETS_AUDIT_COMPTES_OWNCLOUD = ['NonConnectéDepuis' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois']

        # LA TABLE account (COLONNE last_login) N'EXISTE PAS SUR TOUTES LES INSTALLATIONS/VERSIONS OWNCLOUD (CONSTATÉE ABSENTE ICI ALORS
        # QU'ELLE ÉTAIT PRÉSENTE SUR UNE AUTRE BASE TESTÉE PRÉCÉDEMMENT) : VÉRIFIÉE DYNAMIQUEMENT, LES 2 REQUÊTES CI-DESSOUS SE REPLIENT
        # SUR authtoken SEUL (SIGNAL DÉGRADÉ MAIS FONCTIONNEL) SI ELLE EST ABSENTE, PLUTÔT QUE D'ÉCHOUER
        ACCOUNT_EXISTE_OWNCLOUD = tableExiste(engine, prefixTableSource + 'account')
        if not ACCOUNT_EXISTE_OWNCLOUD:
            print(colored('\nATTENTION : la table ' + prefixTableSource + 'account est absente sur cette base - dernière connexion web indisponible, repli sur la seule activité de jeton (authtoken)', 'yellow'))

        PROJECTION_CONNEXION_OWNCLOUD = ', FROM_UNIXTIME(a.last_login) AS `Dernière connexion web`' if ACCOUNT_EXISTE_OWNCLOUD else ''
        JOINTURE_ACCOUNT_OWNCLOUD = ' LEFT JOIN ' + prefixTableSource + 'account a ON u.uid = a.user_id' if ACCOUNT_EXISTE_OWNCLOUD else ''
        CONDITION_ACTIVITE_OWNCLOUD = 'GREATEST(COALESCE(a.last_login, 0), COALESCE(j.dernierJeton, 0))' if ACCOUNT_EXISTE_OWNCLOUD else 'COALESCE(j.dernierJeton, 0)'

        REQUETES_AUDIT_COMPTES_OWNCLOUD = [('Comptes non connectés depuis plus de ' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, ou jamais connectés, en combinant la dernière connexion web (si disponible) et la dernière activité de jeton (client desktop/mobile/WebDAV) (hors groupe admin et comptes déjà désactivés)', 'SELECT u.uid AS `ID`, u.displayname AS `Nom affiché`' + PROJECTION_CONNEXION_OWNCLOUD + ', FROM_UNIXTIME(j.dernierJeton) AS `Dernière activité jeton` FROM ' + prefixTableSource + 'users u' + JOINTURE_ACCOUNT_OWNCLOUD + ' LEFT JOIN (SELECT uid, MAX(last_check) AS dernierJeton FROM ' + prefixTableSource + 'authtoken GROUP BY uid) j ON u.uid = j.uid WHERE ' + CONDITION_ACTIVITE_OWNCLOUD + ' < UNIX_TIMESTAMP(DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH)) AND ' + CONDITION_DEJA_DESACTIVE_OWNCLOUD + ' AND u.' + SOUS_REQUETE_ADMIN_OWNCLOUD + ' ORDER BY ' + CONDITION_ACTIVITE_OWNCLOUD + ' ;')]

        rapportSection('COMPTES, PRIVILÈGES ET JOURNAUX')
        fichierComptes = open(cheminRequetesComptes, 'w', encoding='utf-8')
        fichierComptes.write('-- REQUÊTES D\'AUDIT DES COMPTES UTILISATEURS OWNCLOUD (' + prefixTableSource + 'users), SIMPLES SELECT SANS RISQUE\n')
        fichierComptes.write('-- AUCUNE DATE DE RÉINITIALISATION/MODIFICATION DE MOT DE PASSE N\'EST STOCKÉE EN BASE PAR OWNCLOUD 10\n')
        fichierComptes.write('-- POUR UN COMPTE SUSPECT, FORCEZ LA RÉINITIALISATION VIA "php occ user:resetpassword <uid>" EN SSH\n')
        fichierComptes.write('-- CHAQUE BLOC EST SUIVI D\'UNE PROPOSITION DE DÉSACTIVATION PAR COMPTE TROUVÉ, À RELIRE AVANT EXÉCUTION COMME LE FICHIER DE CORRECTION\n')
        fichierComptes.write('-- OWNCLOUD N\'A PAS DE COLONNE "ACTIF/BLOQUÉ" DANS ' + prefixTableSource + 'users : LA DÉSACTIVATION PASSE PAR UN ENREGISTREMENT DANS ' + prefixTableSource + 'preferences\n')
        fichierComptes.write('-- "php occ user:disable <uid>" EN SSH RESTE PRÉFÉRABLE À CET INSERT DIRECT : IL INVALIDE AUSSI LES SESSIONS/JETONS ACTIFS DE L\'UTILISATEUR\n\n')

        # DATAFRAMES COLLECTÉS POUR L'EXPORT EXCEL, UN ONGLET PAR REQUÊTE RÉUSSIE
        feuillesComptesOwncloud = {}

        for onglet, (libelle, requeteAudit) in zip(ONGLETS_AUDIT_COMPTES_OWNCLOUD, REQUETES_AUDIT_COMPTES_OWNCLOUD):
            try:
                df = pd.read_sql_query(requeteAudit, engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print(colored('\nÉchec de la requête "' + libelle + '" : ' + str(erreur), 'red'))
                fichierComptes.write('-- ÉCHEC : ' + libelle + ' (' + str(erreur) + ')\n\n')
                continue

            print(colored('\n' + str(df.shape[0]) + ' compte(s) : ' + libelle, 'cyan'))
            print(tab(df.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- ' + libelle + ' (' + str(df.shape[0]) + ' compte(s))\n')
            fichierComptes.write(requeteAudit + '\n\n')

            # UNE PROPOSITION DE DÉSACTIVATION PAR COMPTE TROUVÉ, À LA SUITE DE LA REQUÊTE DE CONSULTATION CI-DESSUS
            # INSERT ... ON DUPLICATE KEY UPDATE PLUTÔT QU'UN SIMPLE UPDATE : LA LIGNE (userid, appid='core', configkey='enabled')
            # N'EXISTE PAS FORCÉMENT DÉJÀ POUR CET UTILISATEUR DANS LA TABLE preferences
            for idUtilisateur in df['ID'].tolist():
                uidEchappe = echapperPourSql(str(idUtilisateur))
                fichierComptes.write('INSERT INTO ' + prefixTableSource + 'preferences (userid, appid, configkey, configvalue) VALUES (\'' + uidEchappe + '\', \'core\', \'enabled\', \'false\') ON DUPLICATE KEY UPDATE configvalue = \'false\' ;\n')
            fichierComptes.write('\n')

            feuillesComptesOwncloud[onglet] = df


        # AUDIT SÉPARÉ DES MEMBRES DU GROUPE ADMIN : INFORMATIF UNIQUEMENT, AUCUNE DÉSACTIVATION PROPOSÉE
        PROJECTION_EMAIL_CONNEXION_OWNCLOUD = ', a.email AS `Email`, FROM_UNIXTIME(a.last_login) AS `Dernière connexion web`' if ACCOUNT_EXISTE_OWNCLOUD else ''
        JOINTURE_ACCOUNT_PRIV_OWNCLOUD = ' LEFT JOIN ' + prefixTableSource + 'account a ON a.user_id = u.uid' if ACCOUNT_EXISTE_OWNCLOUD else ''
        REQUETE_COMPTES_PRIVILEGIES_OWNCLOUD = 'SELECT u.uid AS `ID`, u.displayname AS `Nom affiché`' + PROJECTION_EMAIL_CONNEXION_OWNCLOUD + ' FROM ' + prefixTableSource + 'group_user g JOIN ' + prefixTableSource + 'users u ON u.uid = g.uid' + JOINTURE_ACCOUNT_PRIV_OWNCLOUD + ' WHERE g.gid = \'' + echapperPourSql(configuration.BDD_GROUPE_ADMIN) + '\' AND ' + CONDITION_DEJA_DESACTIVE_OWNCLOUD + ' ORDER BY u.uid ;'
        try:
            dfPrivilegies = pd.read_sql_query(REQUETE_COMPTES_PRIVILEGIES_OWNCLOUD, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des administrateurs OwnCloud : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des administrateurs OwnCloud (' + str(erreur) + ')\n\n')
        else:
            print(colored('\nAdministrateurs OwnCloud : ' + str(dfPrivilegies.shape[0]) + ' compte(s)', 'cyan'))
            print(tab(dfPrivilegies.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- AUDIT INFORMATIF DES MEMBRES DU GROUPE ADMIN OWNCLOUD, AUCUNE DÉSACTIVATION PROPOSÉE\n')
            fichierComptes.write(REQUETE_COMPTES_PRIVILEGIES_OWNCLOUD + '\n\n')
            feuillesComptesOwncloud['ComptesPrivilégiés'] = dfPrivilegies

        # AUDIT DE TOUTES LES APPARTENANCES AUX GROUPES POUR REPÉRER UNE ÉLÉVATION DE PRIVILÈGES
        REQUETE_AFFECTATIONS_GROUPES_OWNCLOUD = 'SELECT u.uid AS `ID`, u.displayname AS `Nom affiché`, g.gid AS `Groupe` FROM ' + prefixTableSource + 'group_user g JOIN ' + prefixTableSource + 'users u ON u.uid = g.uid ORDER BY g.gid, u.uid ;'
        try:
            dfGroupes = pd.read_sql_query(REQUETE_AFFECTATIONS_GROUPES_OWNCLOUD, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des groupes OwnCloud : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des groupes OwnCloud (' + str(erreur) + ')\n\n')
        else:
            fichierComptes.write('-- AUDIT INFORMATIF DES APPARTENANCES AUX GROUPES OWNCLOUD\n')
            fichierComptes.write(REQUETE_AFFECTATIONS_GROUPES_OWNCLOUD + '\n\n')
            feuillesComptesOwncloud['AffectationsGroupes'] = dfGroupes

        # SIGNAL COMPLÉMENTAIRE : TABLE BRUTEFORCE_ATTEMPTS, SCHÉMA VARIABLE SELON LA VERSION
        dfEchecs = None
        try:
            dfEchecs, requeteEchecs = auditerTableJournal(engine, prefixTableSource + 'bruteforce_attempts', ['occurred', 'attempted_at', 'created_at', 'id'])
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit bruteforce_attempts OwnCloud : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit bruteforce_attempts OwnCloud (' + str(erreur) + ')\n\n')
        else:
            if dfEchecs is not None:
                print(colored('\nTentatives de force brute OwnCloud : ' + str(dfEchecs.shape[0]) + ' ligne(s) consultée(s)', 'cyan'))
                fichierComptes.write('-- AUDIT INFORMATIF DES TENTATIVES DE FORCE BRUTE OWNCLOUD, 1000 LIGNES MAXIMUM\n')
                fichierComptes.write(requeteEchecs + '\n\n')
                feuillesAnalyse['TentativesForceBrute'] = dfEchecs


        fichierComptes.close()
        print(colored('\nRequêtes d\'audit des comptes exportées : ' + str(cheminRequetesComptes), 'green'))

        rapportSection('FORENSIC OwnCloud')
        if dfEchecs is not None:
            feuillesComptesOwncloud['Synthèse échecs (1000 max)'] = synthetiserEchecs(dfEchecs)
            indicesForensic.append({'Source': 'Tentatives de connexion', 'Indice': 'Traces disponibles, échantillon limité à 1000 lignes', 'Nombre': len(dfEchecs)})

        dfJetons = lireForensic('authtoken', 'Authtoken')
        try:
            colonnesGroupes = colonnesTable(engine, prefixTableSource + 'group_user')
            if {'uid', 'gid'}.issubset(colonnesGroupes):
                filtre = "uid IN (SELECT uid FROM " + identifiantSql(prefixTableSource + 'group_user') + " WHERE gid = :groupe)"
                dfAdmins = lireForensic('users', 'ComptesPrivForensic', filtre, {'groupe': configuration.BDD_GROUPE_ADMIN})
                if dfAdmins is not None and 'uid' in dfAdmins:
                    comptes = lireForensic('account', 'ComptesAdminDétails', "user_id IN (SELECT uid FROM " + identifiantSql(prefixTableSource + 'group_user') + " WHERE gid = :groupe)", {'groupe': configuration.BDD_GROUPE_ADMIN})
                    if comptes is not None and {'user_id', 'last_login'}.issubset(comptes.columns):
                        dfAdmins = dfAdmins.merge(comptes[['user_id', 'last_login']], left_on='uid', right_on='user_id', how='left')
                    if dfJetons is not None and {'uid', 'last_check'}.issubset(dfJetons.columns):
                        resume = dfJetons.groupby('uid')['last_check'].agg(['max', 'size']).rename(columns={'max': 'Dernière activité jeton', 'size': 'Nombre de jetons (validité non déduite)'})
                        dfAdmins = dfAdmins.merge(resume, left_on='uid', right_index=True, how='left')
                    feuillesAnalyse['ComptesPrivForensic'] = dfAdmins
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print('ÉCHEC enrichissement administrateurs : ' + str(erreur))

        if 'ComptesPrivForensic' in feuillesAnalyse:
            indicesForensic.append({'Source': 'Comptes privilégiés', 'Indice': 'Comptes à contrôler, présence non suspecte en soi', 'Nombre': len(feuillesAnalyse['ComptesPrivForensic'])})
        if nombreObjetsSuspects:
            indicesForensic.append({'Source': 'Objets SQL', 'Indice': 'Définitions correspondant aux REGEXP, voir audit SQL', 'Nombre': nombreObjetsSuspects})
        feuillesAnalyse['Indices Forensic'] = pd.DataFrame(indicesForensic, columns=['Source', 'Indice', 'Nombre'])
        # LE DICT N'EST JAMAIS VIDE (Indices Forensic Y EST TOUJOURS AJOUTÉ), DONC ON VÉRIFIE QU'AU MOINS UN ONGLET A DES LIGNES RÉELLES
        if any(not df.empty for df in feuillesAnalyse.values()):
            cheminExcelAnalyse = cheminRacinePiratage / 'Audit Comptes Analyse Oc.xlsx'
            exporterExcelMisEnForme(cheminExcelAnalyse, feuillesAnalyse)
            print('Classeur forensic exporté : ' + str(cheminExcelAnalyse))
        else:
            print('Aucun indice forensique à exporter : classeur Analyse non créé.')
        # EXPORT EXCEL MULTI-ONGLETS DES MÊMES RÉSULTATS, POUR CONSULTATION SANS REPASSER PAR LA BASE
        if feuillesComptesOwncloud:
            cheminExcelComptes = cheminRacinePiratage / 'Audit Comptes NonBloqués Oc.xlsx'
            exporterExcelMisEnForme(cheminExcelComptes, feuillesComptesOwncloud)
            print(colored('Classeur Excel d\'audit des comptes exporté : ' + str(cheminExcelComptes), 'green'))

        rapportSection('RÉSUMÉ FINAL')
        rapportLigne('Signalements (des recoupements sont possibles) : ' + str(len(indicesForensic)))
        rapportLigne('Requêtes de correction proposées : ' + str(compteurRequetesCorrection))
        rapportLigne('Objets SQL suspects : ' + str(nombreObjetsSuspects))
        for nom in ('SQL_0_FixBddOc.sql', 'SQL_0_BlocageTablesOc.sql', 'SQL_0_AuditComptesOc.sql', 'SQL_0_AuditObjetsSqlOc.sql', 'Audit Comptes NonBloqués Oc.xlsx', 'Audit Comptes Analyse Oc.xlsx', 'Rapport Analyse BDD - Oc.txt'):
            chemin = cheminRacinePiratage / nom
            rapportLigne(('Produit : ' if chemin.exists() else 'Non produit : ') + nom)
        rapportLigne('Analyse terminée — aucune modification exécutée en base.')
        rapportLigne('Erreurs de lecture rencontrées : ' + str(len(erreursAnalyse)) + ' ; consulter les sections en échec avant de conclure.')
        rapportBdd.close()
    finally:
        for NomRessource in ('fichierExport', 'fichierComptes', 'rapportBdd'):
            Ressource = locals().get(NomRessource)
            if Ressource is not None and not Ressource.closed:
                Ressource.close()
        Moteur = locals().get('engine')
        if Moteur is not None:
            Moteur.dispose()


if __name__ == '__main__':
    try:
        analyser()
    except ValueError as erreur:
        print('ERREUR : ' + str(erreur))
        raise SystemExit(1)
    except Exception:
        # Ne jamais diffuser un mot de passe via l'erreur d'un pilote ou d'une requête.
        print('ERREUR : analyse BDD interrompue. Vérifiez la configuration, les dépendances et les messages du rapport.')
        raise SystemExit(1)
