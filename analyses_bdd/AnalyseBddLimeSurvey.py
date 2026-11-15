"""Analyse BDD LimeSurvey, configurée dans configs/ScanLimeSurvey_Config.py."""
import sys
from pathlib import Path
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tabulate import tabulate as tabBrut
import pandas as pd
try:
    from termcolor import colored
except ImportError:
    def colored(texte, *args, **kwargs):
        return texte
from datetime import datetime

from configs import ScanLimeSurvey_Config as configuration
from modules.connexion_bdd import CheminAnalyse, PreparerAnalyse, AssemblageColonnes
cheminRacinePiratage = CheminAnalyse(configuration)

from modules.motifs_recherche import chainesSuspectsBdd
from configs.ScanLimeSurvey_Config import (
    BDD_TABLES_CHAMPS_SENSIBLES as TABLES_CHAMPS_SENSIBLES_LIMESURVEY,
    BDD_MOTIFS_CHAMPS_SENSIBLES as MOTIFS_CHAMPS_SENSIBLES_LIMESURVEY,
    BDD_TABLES_FIGEES_TOTALEMENT as TABLES_FIGEES_TOTALEMENT_LIMESURVEY,
    BDD_TABLES_FIGEES_INSERTION as TABLES_FIGEES_INSERTION_LIMESURVEY,
    BDD_TABLES_FIGEES_ECRITURE as TABLES_FIGEES_ECRITURE_LIMESURVEY,
    BDD_TABLES_FIGEES_SUPPRESSION as TABLES_FIGEES_SUPPRESSION_LIMESURVEY,
    BDD_TABLES_FIGEES_TOTALEMENT_EXTRA as TABLES_FIGEES_TOTALEMENT_EXTRA_LIMESURVEY,
    BDD_TABLES_FIGEES_INSERTION_EXTRA as TABLES_FIGEES_INSERTION_EXTRA_LIMESURVEY,
    BDD_TABLES_FIGEES_ECRITURE_EXTRA as TABLES_FIGEES_ECRITURE_EXTRA_LIMESURVEY,
    BDD_TABLES_FIGEES_SUPPRESSION_EXTRA as TABLES_FIGEES_SUPPRESSION_EXTRA_LIMESURVEY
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
    Acces = PreparerAnalyse(configuration, 'limesurvey')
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
        for nomFichierPrecedent in ('SQL_0_FixBddLs.sql', 'SQL_0_BlocageTablesLs.sql', 'SQL_0_AuditComptesLs.sql', 'SQL_0_AuditObjetsSqlLs.sql', 'Audit Comptes NonBloqués- Ls.xlsx', 'Audit Comptes Analyse Ls.xlsx', 'Rapport Analyse BDD - Ls.txt'):
            (cheminRacinePiratage / nomFichierPrecedent).unlink(missing_ok=True)

        # VÉRIFICATION DE COHÉRENCE DES LISTES DE BLOCAGE : TABLES_FIGEES_TOTALEMENT_LIMESURVEY(_EXTRA) NE DOIT JAMAIS SE CROISER
        # AVEC AUCUNE DES 3 LISTES PARTIELLES DE SA PROPRE FAMILLE (INSERTION/ECRITURE/SUPPRESSION). EN REVANCHE LES 3 LISTES
        # PARTIELLES PEUVENT SE CROISER ENTRE ELLES (EX. INSERT + DELETE BLOQUÉS, UPDATE AUTORISÉ).
        def verifierConflitsBlocage(nomFamille, totalement, insertion, ecriture, suppression):
            partielles = insertion | ecriture | suppression
            conflits = totalement & partielles
            if conflits:
                for table in sorted(conflits):
                    print(colored('CONFLIT (' + nomFamille + ') : "' + table + '" est à la fois dans TABLES_FIGEES_TOTALEMENT_LIMESURVEY et dans au moins une liste partielle (INSERTION/ECRITURE/SUPPRESSION)', 'red'))
                raise SystemExit('Arrêt : conflit de configuration dans ' + nomFamille + ', corrigez configs/ScanLimeSurvey_Config.py avant de relancer.')

        verifierConflitsBlocage('TABLES_FIGEES_* (in-LimeSurvey)', TABLES_FIGEES_TOTALEMENT_LIMESURVEY, TABLES_FIGEES_INSERTION_LIMESURVEY, TABLES_FIGEES_ECRITURE_LIMESURVEY, TABLES_FIGEES_SUPPRESSION_LIMESURVEY)
        verifierConflitsBlocage('TABLES_FIGEES_*_EXTRA_LIMESURVEY', TABLES_FIGEES_TOTALEMENT_EXTRA_LIMESURVEY, TABLES_FIGEES_INSERTION_EXTRA_LIMESURVEY, TABLES_FIGEES_ECRITURE_EXTRA_LIMESURVEY, TABLES_FIGEES_SUPPRESSION_EXTRA_LIMESURVEY)

        # CHEMIN DU FICHIER SQL REGROUPANT TOUTES LES REQUÊTES DE CORRECTION PROPOSÉES (JAMAIS EXÉCUTÉ AUTOMATIQUEMENT)
        cheminRequetesCorrection = cheminRacinePiratage / 'SQL_0_FixBddLs.sql'

        # LONGUEUR MAXIMALE D'UNE VALEUR D'ORIGINE AFFICHÉE EN COMMENTAIRE (ÉVITE UN FICHIER ILLISIBLE SUR UN BLOB GÉANT)
        LONGUEUR_MAX_VALEUR_AFFICHEE = configuration.BDD_LONGUEUR_MAX_VALEUR_AFFICHEE

        # COLONNES STOCKANT DE LA CONFIGURATION LÉGITIME (JSON OU SÉRIALISATION PHP), PAS DU CONTENU ÉDITORIAL : UN VIDAGE COMPLET
        # FAIT PERDRE DES RÉGLAGES SANS RAPPORT AVEC LE PIRATAGE, DONC ON PROPOSE UN SELECT DE CONSULTATION PLUTÔT QU'UN UPDATE DE VIDAGE
        # NON EXHAUSTIF : À COMPLÉTER SELON VOTRE VERSION LIMESURVEY (LES CHAMPS "attributes" EXISTENT SUR PLUSIEURS TABLES)
        COLONNES_CONFIGURATION_SENSIBLES = configuration.BDD_COLONNES_CONFIGURATION_SENSIBLES

        # TABLES À EXCLURE DE L'ANALYSE, SANS LE PRÉFIXE : AUCUNE CONNUE POUR L'INSTANT CÔTÉ LIMESURVEY (MÊME MÉCANISME QUE fabrik_elements
        # CÔTÉ JOOMLA) - À COMPLÉTER SI UNE TABLE GÉNÈRE DES FAUX POSITIFS SYSTÉMATIQUES (EX. UNE TABLE DE RÈGLES DE VALIDATION)
        TABLES_EXCLUES_LIMESURVEY = configuration.BDD_TABLES_EXCLUES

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

        # TESTE L'EXISTENCE D'UNE TABLE LIMESURVEY EN CONSERVANT LE PRÉFIXE DYNAMIQUE
        def tableExiste(engine, nomTable):
            requeteExiste = text('SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table ;')
            with engine.connect() as connexion:
                return bool(connexion.execute(requeteExiste, {'base': nameDbSource, 'table': nomTable}).scalar())

        # RETOURNE LES COLONNES RÉELLEMENT PRÉSENTES DANS UNE TABLE
        def colonnesTable(engine, nomTable):
            if not tableExiste(engine, nomTable):
                return []
            dfColonnes = pd.read_sql_query(
                text('SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table ORDER BY ORDINAL_POSITION ;'),
                engine,
                params={'base': nameDbSource, 'table': nomTable}
            )
            return dfColonnes['COLUMN_NAME'].tolist()

        # RAPPORT TEXTE SYNTHÉTIQUE POUR ANALYSE FORENSIQUE ULTÉRIEURE
        cheminRapportBdd = cheminRacinePiratage / 'Rapport Analyse BDD - Ls.txt'
        rapportBdd = open(cheminRapportBdd, 'w', encoding='utf-8')
        rapportBdd.write('RAPPORT D\'ANALYSE BDD LIMESURVEY - ' + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + '\n')
        rapportBdd.write('Base analysée : ' + str(nameDbSource) + '\n')
        rapportBdd.write('Hôte : ' + str(hostSource) + ':' + str(portDbSource) + '\n')
        rapportBdd.write('Préfixe dynamique LimeSurvey : ' + str(prefixTableSource) + '\n')
        rapportBdd.write('Racine projet : ' + str(cheminRacinePiratage) + '\n\n')

        def rapportSection(titre):
            rapportBdd.write('\n=== ' + titre + ' ===\n')

        def rapportLigne(texte=''):
            rapportBdd.write(str(texte) + '\n')
            rapportBdd.flush()

        # CONSTRUCTION DE L'URL VIA URL.create : ÉCHAPPE AUTOMATIQUEMENT LES CARACTÈRES SPÉCIAUX DU MOT DE PASSE (@, :, /, %...)

        # OUVERTURE DU FICHIER D'EXPORT DÈS LE DÉPART, POUR CONSULTATION EN COURS DE SCAN
        cheminRequetesCorrection.parent.mkdir(parents=True, exist_ok=True)
        fichierExport = open(cheminRequetesCorrection, 'w', encoding='utf-8')
        fichierExport.write('-- REQUÊTES DE CORRECTION GÉNÉRÉES AUTOMATIQUEMENT, À RELIRE UNE PAR UNE AVANT EXÉCUTION\n')
        fichierExport.write('-- AUCUNE N\'A ÉTÉ EXÉCUTÉE PAR CE SCRIPT\n')
        fichierExport.write('-- LES MOTIFS SONT DE VRAIES REGEX (OPÉRATEUR REGEXP), PAS DE SIMPLES SOUS-CHAÎNES : LA SYNTAXE REGEXP DE MySQL/MariaDB EST PROCHE DE PCRE MAIS PAS IDENTIQUE À CELLE DE PYTHON, TESTEZ UN MOTIF AU BESOIN\n')
        fichierExport.write('-- TOUTES LES VALEURS D\'ORIGINE TROUVÉES SONT LISTÉES CI-DESSOUS (TRONQUÉES À ' + str(LONGUEUR_MAX_VALEUR_AFFICHEE) + ' CARACTÈRES) : VÉRIFIEZ SI UN VIDAGE COMPLET EST ADAPTÉ OU SI SEUL LE FRAGMENT SUSPECT DOIT ÊTRE RETIRÉ\n')
        fichierExport.write('-- POUR LES COLONNES ' + ', '.join(sorted(COLONNES_CONFIGURATION_SENSIBLES)) + ' : UN SELECT DE CONSULTATION EST PROPOSÉ À LA PLACE DE L\'UPDATE, CORRECTION MANUELLE RECOMMANDÉE (VOIR EXPLICATION)\n\n')
        fichierExport.flush()

        # ANALYSE CIBLÉE DES TABLES STRUCTURELLES / DE CONFIGURATION, INDÉPENDANTE DU BLOCAGE PAR TRIGGERS
        print(colored('\nANALYSE DE CONTENUS SUSPECTS', 'blue'))
        rapportSection('ANALYSE CIBLÉE DES TABLES STRUCTURELLES / CONFIGURATION')
        for nomTableSansPrefixe, colonnesAInspecter in TABLES_CHAMPS_SENSIBLES_LIMESURVEY.items():
            nomTableComplet = prefixTableSource + nomTableSansPrefixe
            colonnesReelles = set(colonnesTable(engine, nomTableComplet))
            colonnesValides = [colonne for colonne in colonnesAInspecter if colonne in colonnesReelles]
            if not colonnesValides:
                print(colored(nomTableComplet.upper() + ' : aucune colonne configurée présente', 'yellow'))
                rapportLigne(nomTableComplet + ' : aucune colonne configurée présente')
                continue
            conditionsColonnes = ' OR '.join(
                '`' + colonne + '` LIKE \'%' + echapperPourSql(motif) + '%\''
                for colonne in colonnesValides
                for motif in MOTIFS_CHAMPS_SENSIBLES_LIMESURVEY
            )
            requeteAuditTable = 'SELECT * FROM `' + nomTableComplet + '` WHERE ' + conditionsColonnes + ' ;'
            try:
                dfAuditTable = pd.read_sql_query(text(requeteAuditTable), engine)
            except Exception as erreurAuditTable:
                erreursAnalyse.append(type(erreurAuditTable).__name__)
                print(colored("Échec de l'analyse ciblée de la table \"" + nomTableComplet + '" : ' + str(erreurAuditTable), 'red'))
                rapportLigne(nomTableComplet + ' : ÉCHEC - ' + str(erreurAuditTable))
                continue
            print(colored(nomTableComplet.upper(), 'yellow'))
            print(requeteAuditTable)
            if dfAuditTable.shape[0] > 0:
                print(colored(str(dfAuditTable.shape[0]) + ' ligne(s) trouvée(s) :', 'red'))
                print(tab(dfAuditTable.head(10), headers='keys', tablefmt='psql', showindex=False) + '\n')
                fichierExport.write('-- ANALYSE CIBLÉE DE CONTENUS SUSPECTS DANS LA TABLE ' + nomTableComplet + ' : ' + str(dfAuditTable.shape[0]) + ' LIGNE(S) TROUVÉE(S)\n')
                fichierExport.write(requeteAuditTable + '\n\n')
                fichierExport.flush()
                rapportLigne(nomTableComplet + ' : ' + str(dfAuditTable.shape[0]) + ' ligne(s) suspecte(s)')
                for _, ligneRapport in dfAuditTable.head(10).iterrows():
                    rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))
            else:
                print(colored('Aucune ligne trouvée.\n', 'green'))
                rapportLigne(nomTableComplet + ' : 0 ligne suspecte')

        # GÉNÈRE LE SCRIPT DE BLOCAGE/DÉBLOCAGE SELON LES 4 NIVEAUX DE RESTRICTION LIMESURVEY, SANS L'EXÉCUTER AUTOMATIQUEMENT.
        # COMME POUR JOOMLA, LE FICHIER COMMENCE PAR SUPPRIMER TOUS LES TRIGGERS "bloquer_*" RÉELLEMENT PRÉSENTS EN BASE AVANT
        # DE RECRÉER CEUX DÉCRITS PAR configs/ScanLimeSurvey_Config.py. UNE TABLE RETIRÉE OU DÉPLACÉE D'UNE LISTE NE CONSERVE DONC PAS UN ANCIEN
        # TRIGGER OBSOLÈTE ET LE SCRIPT PEUT ÊTRE RELANCÉ SANS ERREUR "TRIGGER ALREADY EXISTS".
        print(colored('\nSCRIPT DE BLOCAGE/DÉBLOCAGE', 'blue'))
        cheminBlocageTables = cheminRacinePiratage / 'SQL_0_BlocageTablesLs.sql'

        VERBE_PAR_EVENEMENT_LIMESURVEY = {'INSERT': 'INSERTION', 'UPDATE': 'ÉCRITURE', 'DELETE': 'SUPPRESSION'}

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

        # CONSTRUIT LES CREATE TRIGGER ET LES COMMANDES DE DÉBLOCAGE COMMENTÉES ; prefixe VAUT prefixTableSource POUR LIMESURVEY,
        # ET '' POUR UNE ÉVENTUELLE TABLE EXTRA-LIMESURVEY SANS PRÉFIXE.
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
                        + "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '" + VERBE_PAR_EVENEMENT_LIMESURVEY[evenement] + " BLOQUÉE VOLONTAIREMENT SUR " + nomTableComplet.upper() + "' ;\n\n"
                    )
                segment += '-- DÉBLOQUER LA TABLE ' + nomTableSansPrefixe.upper() + '\n'
                for nomTrigger in nomsTriggers:
                    segment += '-- DROP TRIGGER `' + nomTrigger + '` ;\n'
                segment += '\n'
                segments.append(segment)
            return segments

        evenementsParTableLimeSurvey = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_LIMESURVEY, TABLES_FIGEES_INSERTION_LIMESURVEY, TABLES_FIGEES_ECRITURE_LIMESURVEY, TABLES_FIGEES_SUPPRESSION_LIMESURVEY)
        evenementsParTableExtra = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_EXTRA_LIMESURVEY, TABLES_FIGEES_INSERTION_EXTRA_LIMESURVEY, TABLES_FIGEES_ECRITURE_EXTRA_LIMESURVEY, TABLES_FIGEES_SUPPRESSION_EXTRA_LIMESURVEY)

        segmentsBlocage = []
        segmentsBlocage += construireSegmentsBlocage(evenementsParTableLimeSurvey, prefixTableSource)
        if evenementsParTableExtra:
            segmentsBlocage.append('-- TABLES EXTRA-LIMESURVEY (SANS PRÉFIXE, AUTRE APPLICATION PARTAGEANT CETTE BASE)\n\n')
            segmentsBlocage += construireSegmentsBlocage(evenementsParTableExtra, '')

        contenuBlocageTables = ''.join(segmentsBlocage)

        # NETTOYAGE PRÉALABLE IDENTIQUE AU MÉCANISME JOOMLA : TOUS LES TRIGGERS "bloquer_*" RÉELLEMENT PRÉSENTS DANS CETTE BASE
        # SONT DÉCOUVERTS DYNAMIQUEMENT ET AJOUTÉS EN DROP TRIGGER IF EXISTS EN TÊTE DU FICHIER AVANT TOUT CREATE TRIGGER.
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
        print(colored('Script de blocage généré pour ' + str(len(evenementsParTableLimeSurvey) + len(evenementsParTableExtra)) + ' table(s) : ' + str(cheminBlocageTables), 'green'))

        print(colored('\nANALYSE AVANCÉE', 'blue'))
        rapportSection('ANALYSE AVANCÉE')
        # LISTER TOUTES LES TABLES ET COLONNES DE LA BASE
        sql = text('SELECT TABLE_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base')
        dfStructure = pd.read_sql_query(sql, engine, params={'base': nameDbSource})
        print('\n' + str(dfStructure['TABLE_NAME'].nunique()) + ' table(s), ' + str(dfStructure.shape[0]) + ' colonne(s) :')
        print(tab(dfStructure.head(5), headers='keys', tablefmt='psql', showindex=False))
        rapportLigne('Structure : ' + str(dfStructure['TABLE_NAME'].nunique()) + ' table(s), ' + str(dfStructure.shape[0]) + ' colonne(s)')

        # DÉCOUVERTE DES CLÉS PRIMAIRES RÉELLES ET PRÉVALIDATION UNIQUE DES REGEX
        clesPrimaires = decouvrirClesPrimaires(engine, nameDbSource)
        motifsValides, motifsInvalides = preValiderMotifs(engine, chainesSuspectsBdd)
        for motif, erreur in motifsInvalides:
            print(colored('\nATTENTION : le motif "' + motif + '" a été rejeté par le moteur REGEXP de ce serveur (' + erreur + ') - il sera ignoré pendant toute cette analyse.', 'red'))
        print(colored('\nMotifs REGEXP valides : ' + str(len(motifsValides)) + '/' + str(len(chainesSuspectsBdd)), 'cyan'))
        rapportLigne('Motifs REGEXP valides : ' + str(len(motifsValides)) + '/' + str(len(chainesSuspectsBdd)))
        if motifsInvalides:
            rapportLigne('Motifs REGEXP invalides : ' + str(len(motifsInvalides)))
            for motifRapport, erreurRapport in motifsInvalides:
                rapportLigne('  - ' + motifRapport + ' :: ' + tronquerValeur(erreurRapport))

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
                print(tab(RetirerSecrets(df.head(5), colonneValeur=b), headers='keys', tablefmt='psql', showindex=False))
                rapportLigne('ALERTE : table=' + a + ' | colonne=' + b + ' | motif=' + SearchWord + ' | lignes=' + str(df.shape[0]))
                for _, ligneRapport in df.head(5).iterrows():
                    rapportLigne('  - valeur=' + tronquerValeur(ligneRapport['__valeur'], b))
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
            print(colored('\nAucune requête de correction ciblée à proposer : ' + str(cheminRequetesCorrection) + ' supprimé (sans visée réelle).', 'green'))

        # AUDIT DES OBJETS SQL DE PERSISTANCE AVEC LES MOTIFS REGEXP VALIDES
        cheminAuditObjetsSql = cheminRacinePiratage / 'SQL_0_AuditObjetsSqlLs.sql'
        nombreObjetsSuspects = auditerObjetsSql(engine, nameDbSource, motifsValides, cheminAuditObjetsSql)
        print(colored('Audit des objets SQL exporté : ' + str(cheminAuditObjetsSql) + ' (' + str(nombreObjetsSuspects) + ' objet(s) suspect(s))', 'green'))
        rapportSection('AUDIT DES OBJETS SQL DE PERSISTANCE')
        rapportLigne('Objet(s) SQL suspect(s) détecté(s) : ' + str(nombreObjetsSuspects))
        rapportLigne('Détail : ' + str(cheminAuditObjetsSql))


        # REQUÊTES D'AUDIT DES COMPTES UTILISATEURS : MOTS DE PASSE JAMAIS/ANCIENNEMENT MODIFIÉS, DERNIÈRE CONNEXION DE PLUS DE 12 MOIS
        # CE SONT DE SIMPLES SELECT SANS RISQUE, EXÉCUTÉS DIRECTEMENT PLUTÔT QU'EXPORTÉS SEULS POUR RELECTURE
        # LIMESURVEY NE TRACE PAS SPÉCIFIQUEMENT LA DATE DE RÉINITIALISATION DU MOT DE PASSE : "modified" EST UNE APPROXIMATION
        # (TOUTE MODIFICATION DE FICHE UTILISATEUR, PAS SEULEMENT LE MOT DE PASSE). LA COLONNE "last_login" N'EXISTE QUE DANS LES
        # VERSIONS RÉCENTES : SI last_login N'EXISTE PAS, LES 3 REQUÊTES QUI L'UTILISENT ÉCHOUENT PROPREMENT ; VÉRIFIEZ AVEC SHOW COLUMNS FROM <prefixe>users LIKE 'last_login' ;
        cheminRequetesComptes = cheminRacinePiratage / 'SQL_0_AuditComptesLs.sql'

        # LES SUPERADMINS SONT ÉCARTÉS VIA LA LIGNE DE PERMISSION GLOBALE 'superadmin' DANS <prefixe>permissions (SCHÉMA STANDARD
        # LIMESURVEY 3+) : SI VOTRE VERSION UTILISE DES NOMS DE COLONNE DIFFÉRENTS (read_p PARFOIS NOMMÉ read), VÉRIFIEZ AVEC
        # SHOW COLUMNS FROM <prefixe>permissions ;
        SOUS_REQUETE_SUPERADMIN_LIMESURVEY = 'uid NOT IN (SELECT uid FROM ' + prefixTableSource + 'permissions WHERE entity = \'global\' AND permission = \'superadmin\' AND read_p = 1)'

        # NOMS D'ONGLET EXCEL, DANS LE MÊME ORDRE QUE REQUETES_AUDIT_COMPTES_LIMESURVEY CI-DESSOUS
        ONGLETS_AUDIT_COMPTES_LIMESURVEY = ['NonRéinitialiséConnecté-' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois', 'Réinitialisé+' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois', 'NonConnectéDepuis' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois']
        # UN COMPTE DONT expires EST DÉJÀ DANS LE PASSÉ EST DÉJÀ INOFFENSIF (MÊME MÉCANISME QUE LA DÉSACTIVATION PROPOSÉE PLUS BAS) : ÉCARTÉ DES 3 REQUÊTES
        CONDITION_DEJA_DESACTIVE_LIMESURVEY = '(expires IS NULL OR expires >= NOW())'
        # MÊMES CATÉGORIES D'ALERTE MUTUELLEMENT EXCLUSIVES QUE JOOMLA, RÉALISABLES ICI GRÂCE À last_login : 1 ET 2 RESTREINTES AUX COMPTES ACTIFS (CONNEXION DANS LES 12 DERNIERS
        # MOIS) ; 2 EXCLUT MODIFIED = CREATED, DÉJÀ CLASSÉ EN 1, SANS ÉCARTER CREATED NULL.
        # 3 VISE L'INACTIVITÉ (< AU SEUIL) OU L'ABSENCE DE CONNEXION. LES COMPTES ACTIFS MODIFIÉS RÉCEMMENT RESTENT HORS ALERTE.
        # PROJECTION COMMUNE AUX 3 REQUÊTES D'AUDIT, AVEC DES ALIAS EXPLICITES (ESPACES AUTORISÉS ENTRE BACKTICKS)
        COLONNES_AUDIT_LIMESURVEY = 'uid AS `ID`, users_name AS `Identifiant`, email AS `Email`, created AS `Date de création`, last_login AS `Dernière connexion`, modified AS `Dernière modification (approximation réinitialisation)`'
        REQUETES_AUDIT_COMPTES_LIMESURVEY = [('Comptes jamais modifiés depuis leur création et connectés dans les ' + str(configuration.BDD_INACTIVITE_MOIS) + ' derniers mois (approximation : mot de passe probablement jamais changé, hors superadmins et comptes déjà désactivés)', 'SELECT ' + COLONNES_AUDIT_LIMESURVEY + ' FROM ' + prefixTableSource + 'users WHERE (modified IS NULL OR modified = created) AND last_login >= DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND ' + CONDITION_DEJA_DESACTIVE_LIMESURVEY + ' AND ' + SOUS_REQUETE_SUPERADMIN_LIMESURVEY + ' ORDER BY created ;'), ('Comptes modifiés pour la dernière fois il y a plus de ' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, toujours connectés dans les ' + str(configuration.BDD_INACTIVITE_MOIS) + ' derniers mois (approximation, "modified" couvre tout changement de fiche, hors superadmins et comptes déjà désactivés)', 'SELECT ' + COLONNES_AUDIT_LIMESURVEY + ' FROM ' + prefixTableSource + 'users WHERE (created IS NULL OR modified <> created) AND modified < DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND last_login >= DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND ' + CONDITION_DEJA_DESACTIVE_LIMESURVEY + ' AND ' + SOUS_REQUETE_SUPERADMIN_LIMESURVEY + ' ORDER BY modified ;'), ('Comptes non connectés depuis plus de ' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, quel que soit l\'historique de modification, colonne last_login à vérifier selon votre version (hors superadmins et comptes déjà désactivés)', 'SELECT ' + COLONNES_AUDIT_LIMESURVEY + ' FROM ' + prefixTableSource + 'users WHERE (last_login IS NULL OR last_login < DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH)) AND ' + CONDITION_DEJA_DESACTIVE_LIMESURVEY + ' AND ' + SOUS_REQUETE_SUPERADMIN_LIMESURVEY + ' ORDER BY last_login ;')]

        rapportSection('AUDIT DES COMPTES LIMESURVEY')
        fichierComptes = open(cheminRequetesComptes, 'w', encoding='utf-8')
        fichierComptes.write('-- REQUÊTES D\'AUDIT DES COMPTES UTILISATEURS LIMESURVEY (' + prefixTableSource + 'users), SIMPLES SELECT SANS RISQUE\n')
        fichierComptes.write('-- "modified" EST UNE APPROXIMATION DE LA DATE DE CHANGEMENT DE MOT DE PASSE (TOUTE MODIFICATION DE FICHE, PAS SEULEMENT LE MOT DE PASSE)\n')
        fichierComptes.write('-- SI "last_login" N\'EXISTE PAS DANS VOTRE VERSION, LA 3E REQUÊTE ÉCHOUE PROPREMENT ET EST SIGNALÉE CI-DESSOUS SANS INTERROMPRE LE SCRIPT\n')
        fichierComptes.write('-- CHAQUE BLOC EST SUIVI D\'UNE PROPOSITION DE DÉSACTIVATION PAR COMPTE TROUVÉ, À RELIRE AVANT EXÉCUTION COMME LE FICHIER DE CORRECTION\n')
        fichierComptes.write('-- LIMESURVEY N\'A PAS DE COLONNE "ACTIF/BLOQUÉ" NATIVE : ON UTILISE LE MÉCANISME STANDARD "expires" DANS LE PASSÉ, QUI EMPÊCHE LA CONNEXION SANS SUPPRIMER LE COMPTE\n\n')

        # DATAFRAMES COLLECTÉS POUR L'EXPORT EXCEL, UN ONGLET PAR REQUÊTE RÉUSSIE
        feuillesComptesLimesurvey = {}

        # ONGLETS FORENSIQUES APPROFONDIS DANS UN CLASSEUR SÉPARÉ
        feuillesAnalyseLimesurvey = {}
        indicesForensic = []

        for onglet, (libelle, requeteAudit) in zip(ONGLETS_AUDIT_COMPTES_LIMESURVEY, REQUETES_AUDIT_COMPTES_LIMESURVEY):
            try:
                df = pd.read_sql_query(requeteAudit, engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print(colored('\nÉchec de la requête "' + libelle + '" : ' + str(erreur), 'red'))
                fichierComptes.write('-- ÉCHEC : ' + libelle + ' (' + str(erreur) + ')\n\n')
                continue

            print(colored('\n' + libelle + ' : ' + str(df.shape[0]) + ' compte(s)', 'cyan'))
            print(tab(df.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- ' + libelle + ' (' + str(df.shape[0]) + ' compte(s))\n')
            fichierComptes.write(requeteAudit + '\n\n')

            # UNE PROPOSITION DE DÉSACTIVATION PAR COMPTE TROUVÉ, À LA SUITE DE LA REQUÊTE DE CONSULTATION CI-DESSUS
            for idUtilisateur in df['ID'].tolist():
                fichierComptes.write('UPDATE ' + prefixTableSource + 'users SET expires = \'2000-01-01 00:00:00\' WHERE uid = ' + str(idUtilisateur) + ' ;\n')
            fichierComptes.write('\n')

            feuillesComptesLimesurvey[onglet] = df
            rapportLigne(onglet + ' : ' + str(df.shape[0]) + ' compte(s)')
            for _, ligneRapport in df.head(20).iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))


        # AUDIT SÉPARÉ DES SUPERADMINS : INFORMATIF UNIQUEMENT, AUCUNE DÉSACTIVATION PROPOSÉE
        REQUETE_COMPTES_PRIVILEGIES_LIMESURVEY = 'SELECT u.uid AS `ID`, u.users_name AS `Identifiant`, u.email AS `Email`, u.created AS `Date de création`, u.last_login AS `Dernière connexion`, u.expires AS `Expiration` FROM ' + prefixTableSource + 'users u JOIN ' + prefixTableSource + 'permissions p ON p.uid = u.uid WHERE p.entity = \'global\' AND p.permission = \'superadmin\' AND p.read_p = 1 ORDER BY u.users_name ;'
        try:
            dfPrivilegies = pd.read_sql_query(REQUETE_COMPTES_PRIVILEGIES_LIMESURVEY, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des superadmins LimeSurvey : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des superadmins LimeSurvey (' + str(erreur) + ')\n\n')
        else:
            print(colored('\nSuperadmins LimeSurvey : ' + str(dfPrivilegies.shape[0]) + ' compte(s)', 'cyan'))
            print(tab(dfPrivilegies.head(20), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- AUDIT INFORMATIF DES SUPERADMINS LIMESURVEY, AUCUNE DÉSACTIVATION PROPOSÉE\n')
            fichierComptes.write(REQUETE_COMPTES_PRIVILEGIES_LIMESURVEY + '\n\n')
            feuillesComptesLimesurvey['ComptesPrivilégiés'] = dfPrivilegies
            rapportLigne('Superadmins LimeSurvey : ' + str(dfPrivilegies.shape[0]) + ' compte(s)')
            for _, ligneRapport in dfPrivilegies.iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))

        # INDICES FORENSIQUES COMPLÉMENTAIRES SUR LES SUPERADMINS
        rapportSection('INDICES FORENSIQUES COMPTES PRIVILÉGIÉS')
        nomTableUsers = prefixTableSource + 'users'
        colonnesUsers = colonnesTable(engine, nomTableUsers)
        colonnesPrivForensicSouhaitees = [
            ('uid', 'ID'), ('users_name', 'Identifiant'), ('full_name', 'Nom complet'), ('email', 'Email'),
            ('created', 'Date de création'), ('modified', 'Dernière modification'),
            ('last_login', 'Dernière connexion'), ('expires', 'Expiration')
        ]
        projectionPrivForensic = ', '.join(
            'u.`' + colonne + '` AS `' + alias + '`'
            for colonne, alias in colonnesPrivForensicSouhaitees if colonne in colonnesUsers
        )
        if projectionPrivForensic and tableExiste(engine, prefixTableSource + 'permissions'):
            REQUETE_PRIVILEGIES_FORENSIC_LIMESURVEY = (
                'SELECT DISTINCT ' + projectionPrivForensic + ' '
                'FROM `' + nomTableUsers + '` u '
                'JOIN `' + prefixTableSource + 'permissions` p ON p.uid = u.uid '
                'WHERE p.entity = \'global\' AND p.permission = \'superadmin\' AND p.read_p = 1 '
                'ORDER BY u.users_name ;'
            )
            try:
                dfPrivForensic = pd.read_sql_query(REQUETE_PRIVILEGIES_FORENSIC_LIMESURVEY, engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print(colored('\nÉchec de l\'audit forensique enrichi des superadmins LimeSurvey : ' + str(erreur), 'red'))
                rapportLigne('Superadmins enrichis : ÉCHEC - ' + str(erreur))
            else:
                feuillesAnalyseLimesurvey['ComptesPrivForensic'] = dfPrivForensic
                rapportLigne('Superadmins enrichis : ' + str(dfPrivForensic.shape[0]) + ' compte(s)')
                for _, ligne in dfPrivForensic.iterrows():
                    indicesForensic.append({'Type indice': 'Compte privilégié', 'Résumé': tronquerValeur(dict(ligne))})

        # AUDIT DES PERMISSIONS UTILISATEURS POUR REPÉRER UNE ÉLÉVATION DE PRIVILÈGES
        REQUETE_PERMISSIONS_LIMESURVEY = 'SELECT u.uid AS `ID`, u.users_name AS `Identifiant`, u.email AS `Email`, p.* FROM ' + prefixTableSource + 'permissions p LEFT JOIN ' + prefixTableSource + 'users u ON u.uid = p.uid ORDER BY p.uid, p.entity, p.permission ;'
        try:
            dfPermissions = pd.read_sql_query(REQUETE_PERMISSIONS_LIMESURVEY, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des permissions LimeSurvey : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des permissions LimeSurvey (' + str(erreur) + ')\n\n')
        else:
            fichierComptes.write('-- AUDIT INFORMATIF DES PERMISSIONS LIMESURVEY\n')
            fichierComptes.write(REQUETE_PERMISSIONS_LIMESURVEY + '\n\n')
            feuillesComptesLimesurvey['PermissionsUtilisateurs'] = dfPermissions
            feuillesAnalyseLimesurvey['PermissionsUtilisateurs'] = dfPermissions

        # AUDIT DES APPARTENANCES AUX GROUPES UTILISATEURS, COMPLÉMENTAIRE AUX PERMISSIONS DIRECTES
        REQUETE_GROUPES_LIMESURVEY = 'SELECT u.uid AS `ID`, u.users_name AS `Identifiant`, u.email AS `Email`, g.ugid AS `ID groupe`, g.name AS `Groupe` FROM ' + prefixTableSource + 'user_in_groups m JOIN ' + prefixTableSource + 'users u ON u.uid = m.uid JOIN ' + prefixTableSource + 'user_groups g ON g.ugid = m.ugid ORDER BY g.name, u.users_name ;'
        try:
            dfGroupes = pd.read_sql_query(REQUETE_GROUPES_LIMESURVEY, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des groupes LimeSurvey : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des groupes LimeSurvey (' + str(erreur) + ')\n\n')
        else:
            fichierComptes.write('-- AUDIT INFORMATIF DES APPARTENANCES AUX GROUPES LIMESURVEY\n')
            fichierComptes.write(REQUETE_GROUPES_LIMESURVEY + '\n\n')
            feuillesComptesLimesurvey['AffectationsGroupes'] = dfGroupes
            feuillesAnalyseLimesurvey['AffectationsGroupes'] = dfGroupes

        # SIGNAL COMPLÉMENTAIRE : TABLE DES TENTATIVES DE CONNEXION ÉCHOUÉES, SCHÉMA VARIABLE SELON LA VERSION
        try:
            dfEchecs, requeteEchecs = auditerTableJournal(engine, prefixTableSource + 'failed_login_attempts', ['last_attempt', 'attempt_time', 'created', 'id'])
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit failed_login_attempts LimeSurvey : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit failed_login_attempts LimeSurvey (' + str(erreur) + ')\n\n')
        else:
            if dfEchecs is not None:
                print(colored('\nTentatives de connexion échouées LimeSurvey : ' + str(dfEchecs.shape[0]) + ' ligne(s) consultée(s)', 'cyan'))
                fichierComptes.write('-- AUDIT INFORMATIF DES TENTATIVES DE CONNEXION ÉCHOUÉES LIMESURVEY, 1000 LIGNES MAXIMUM\n')
                fichierComptes.write(requeteEchecs + '\n\n')
                feuillesComptesLimesurvey['TentativesConnexionÉchouées'] = dfEchecs
                feuillesAnalyseLimesurvey['TentativesConnexionÉchouées'] = dfEchecs
                rapportLigne('Tentatives de connexion échouées : ' + str(dfEchecs.shape[0]) + ' ligne(s)')
                for _, ligne in dfEchecs.head(100).iterrows():
                    indicesForensic.append({'Type indice': 'Tentative connexion échouée', 'Résumé': tronquerValeur(dict(ligne))})


        if indicesForensic:
            feuillesAnalyseLimesurvey['Indices Forensic'] = pd.DataFrame(indicesForensic)

        fichierComptes.close()
        print(colored('\nRequêtes d\'audit des comptes exportées : ' + str(cheminRequetesComptes), 'green'))

        # EXPORT EXCEL MULTI-ONGLETS DES MÊMES RÉSULTATS, POUR CONSULTATION SANS REPASSER PAR LA BASE
        if feuillesComptesLimesurvey:
            cheminExcelComptes = cheminRacinePiratage / 'Audit Comptes NonBloqués- Ls.xlsx'
            exporterExcelMisEnForme(cheminExcelComptes, feuillesComptesLimesurvey)
            print(colored('Classeur Excel d\'audit des comptes exporté : ' + str(cheminExcelComptes), 'green'))

        # CLASSEUR EXCEL SÉPARÉ POUR L'ANALYSE FORENSIQUE APPROFONDIE
        if any(not df.empty for df in feuillesAnalyseLimesurvey.values()):
            cheminExcelAnalyse = cheminRacinePiratage / 'Audit Comptes Analyse Ls.xlsx'
            exporterExcelMisEnForme(cheminExcelAnalyse, feuillesAnalyseLimesurvey)
            print(colored('Classeur Excel d\'analyse forensique exporté : ' + str(cheminExcelAnalyse), 'green'))
        else:
            print(colored('Aucun indice forensique à exporter : classeur Analyse non créé.', 'green'))

        rapportSection('RÉSUMÉ FINAL')
        rapportLigne('Préfixe LimeSurvey utilisé : ' + str(prefixTableSource))
        rapportLigne('Requêtes de correction ciblées proposées : ' + str(compteurRequetesCorrection))
        rapportLigne('Objets SQL suspects : ' + str(nombreObjetsSuspects))
        rapportLigne('Fichier SQL corrections : ' + (str(cheminRequetesCorrection) if cheminRequetesCorrection.exists() else 'non généré'))
        rapportLigne('Fichier blocage tables : ' + str(cheminBlocageTables))
        rapportLigne('Fichier audit objets SQL : ' + str(cheminAuditObjetsSql))
        rapportLigne('Fichier audit comptes SQL : ' + str(cheminRequetesComptes))
        rapportLigne('Classeur Excel principal : ' + str(cheminRacinePiratage / 'Audit Comptes NonBloqués- Ls.xlsx'))
        rapportLigne('Classeur Excel analyse forensique : ' + str(cheminRacinePiratage / 'Audit Comptes Analyse Ls.xlsx'))
        rapportLigne('Rapport texte : ' + str(cheminRapportBdd))
        rapportLigne('Erreurs de lecture rencontrées : ' + str(len(erreursAnalyse)) + ' ; consulter les sections en échec avant de conclure.')
        rapportBdd.close()
        print(colored('Rapport texte d\'analyse BDD exporté : ' + str(cheminRapportBdd), 'green'))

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
