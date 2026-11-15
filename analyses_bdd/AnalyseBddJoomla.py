"""Analyse BDD Joomla, configurée dans configs/ScanJoomla_Config.py."""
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

from configs import ScanJoomla_Config as configuration
from modules.connexion_bdd import CheminAnalyse, PreparerAnalyse, AssemblageColonnes
cheminRacinePiratage = CheminAnalyse(configuration)

from modules.motifs_recherche import chainesSuspectsBdd
from configs.ScanJoomla_Config import (
    BDD_TABLES_CHAMPS_SENSIBLES as TABLES_CHAMPS_SENSIBLES_JOOMLA,
    BDD_MOTIFS_CHAMPS_SENSIBLES as MOTIFS_CHAMPS_SENSIBLES_JOOMLA,
    BDD_TABLES_FIGEES_TOTALEMENT as TABLES_FIGEES_TOTALEMENT_JOOMLA,
    BDD_TABLES_FIGEES_INSERTION as TABLES_FIGEES_INSERTION_JOOMLA,
    BDD_TABLES_FIGEES_ECRITURE as TABLES_FIGEES_ECRITURE_JOOMLA,
    BDD_TABLES_FIGEES_SUPPRESSION as TABLES_FIGEES_SUPPRESSION_JOOMLA,
    BDD_TABLES_FIGEES_TOTALEMENT_EXTRA as TABLES_FIGEES_TOTALEMENT_EXTRA_JOOMLA,
    BDD_TABLES_FIGEES_INSERTION_EXTRA as TABLES_FIGEES_INSERTION_EXTRA_JOOMLA,
    BDD_TABLES_FIGEES_ECRITURE_EXTRA as TABLES_FIGEES_ECRITURE_EXTRA_JOOMLA,
    BDD_TABLES_FIGEES_SUPPRESSION_EXTRA as TABLES_FIGEES_SUPPRESSION_EXTRA_JOOMLA
)

# SUPPRESSION DES SORTIES D'UN RUN PRÉCÉDENT DÈS LE DÉPART : ÉVITE QU'UN FICHIER ANCIEN, LAISSÉ PAR UN RUN INTERROMPU EN COURS DE ROUTE,
# SOIT PRIS PAR ERREUR POUR LE RÉSULTAT DE CE RUN-CI SI CELUI-CI ÉCHOUE AVANT DE RÉGÉNÉRER CE MÊME FICHIER

from modules.audit_bdd import RetirerSecrets, ValeurAudit, ScriptsExternes, MOTIF_SECRET
from configs.ScanJoomla_Config import DOMAINES_SCRIPTS_AUTORISES

# PROTÈGE LES EXPORTS ET LEURS RÉSUMÉS SANS MODIFIER LES DONNÉES ANALYSÉES.
from modules.audit_bdd import ExporterAudit as exporterExcelMisEnForme

# LES TABLEAUX CONSOLE NE DOIVENT PAS DIFFUSER LES SECRETS DES COLONNES.
def tab(Donnees, **Options):
    return tabBrut(RetirerSecrets(Donnees), **Options)

# LANCE L’ANALYSE UNIQUEMENT SUR APPEL EXPLICITE, JAMAIS À L’IMPORT.
def analyser():
    Acces = PreparerAnalyse(configuration, 'joomla')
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
        for nomFichierPrecedent in ('SQL_0_FixBddJoo.sql', 'SQL_0_BlocageTablesJoo.sql', 'SQL_0_AuditComptesJoo.sql', 'SQL_0_AuditObjetsSqlJoo.sql', 'Audit Comptes NonBloqués Joo.xlsx', 'Audit Comptes Analyse Joo.xlsx', 'Rapport Analyse BDD - Joo.txt'):
            (cheminRacinePiratage / nomFichierPrecedent).unlink(missing_ok=True)

        # VÉRIFICATION DE COHÉRENCE DES LISTES DE BLOCAGE : TABLES_FIGEES_TOTALEMENT_JOOMLA(_EXTRA) NE DOIT JAMAIS SE CROISER AVEC AUCUNE DES 3 LISTES
        # PARTIELLES DE SA PROPRE FAMILLE (INSERTION/ECRITURE/SUPPRESSION) - REDONDANT/CONTRADICTOIRE AVEC LE "TOTALEMENT". EN REVANCHE LES 3
        # LISTES PARTIELLES PEUVENT SE CROISER ENTRE ELLES SANS PROBLÈME (EX. UNE TABLE BLOQUÉE EN INSERT ET EN DELETE, UPDATE RESTANT POSSIBLE)
        # ARRÊT IMMÉDIAT SI CONFLIT, LES 2 FAMILLES (IN-JOOMLA / EXTRA) SONT VÉRIFIÉES INDÉPENDAMMENT L'UNE DE L'AUTRE
        def verifierConflitsBlocage(nomFamille, totalement, insertion, ecriture, suppression):
            partielles = insertion | ecriture | suppression
            conflits = totalement & partielles
            if conflits:
                for table in sorted(conflits):
                    print(colored('CONFLIT (' + nomFamille + ') : "' + table + '" est à la fois dans TABLES_FIGEES_TOTALEMENT_JOOMLA et dans au moins une liste partielle (INSERTION/ECRITURE/SUPPRESSION)', 'red'))
                raise SystemExit('Arrêt : conflit de configuration dans ' + nomFamille + ', corrigez configs/ScanJoomla_Config.py avant de relancer.')

        verifierConflitsBlocage('TABLES_FIGEES_* (in-Joomla)', TABLES_FIGEES_TOTALEMENT_JOOMLA, TABLES_FIGEES_INSERTION_JOOMLA, TABLES_FIGEES_ECRITURE_JOOMLA, TABLES_FIGEES_SUPPRESSION_JOOMLA)
        verifierConflitsBlocage('TABLES_FIGEES_*_EXTRA_JOOMLA', TABLES_FIGEES_TOTALEMENT_EXTRA_JOOMLA, TABLES_FIGEES_INSERTION_EXTRA_JOOMLA, TABLES_FIGEES_ECRITURE_EXTRA_JOOMLA, TABLES_FIGEES_SUPPRESSION_EXTRA_JOOMLA)

        # CHEMIN DU FICHIER SQL REGROUPANT TOUTES LES REQUÊTES DE CORRECTION PROPOSÉES (JAMAIS EXÉCUTÉ AUTOMATIQUEMENT)
        cheminRequetesCorrection = cheminRacinePiratage / 'SQL_0_FixBddJoo.sql'

        # LONGUEUR MAXIMALE D'UNE VALEUR D'ORIGINE AFFICHÉE EN COMMENTAIRE (ÉVITE UN FICHIER ILLISIBLE SUR UN BLOB GÉANT)
        LONGUEUR_MAX_VALEUR_AFFICHEE = configuration.BDD_LONGUEUR_MAX_VALEUR_AFFICHEE

        # COLONNES JSON STOCKANT DE LA CONFIGURATION LÉGITIME (PAS DU CONTENU ÉDITORIAL) : UN VIDAGE COMPLET FAIT PERDRE
        # DES RÉGLAGES SANS RAPPORT AVEC LE PIRATAGE, DONC ON PROPOSE UN SELECT DE CONSULTATION PLUTÔT QU'UN UPDATE DE VIDAGE
        COLONNES_JSON_SENSIBLES = configuration.BDD_COLONNES_CONFIGURATION_SENSIBLES

        # TABLES À EXCLURE DE L'ANALYSE, SANS LE PRÉFIXE : CONTENU LÉGITIME GÉNÉRANT DES FAUX POSITIFS SYSTÉMATIQUES
        # fabrik_elements STOCKE DES RÈGLES DE VALIDATION/BLOCAGE DE FORMULAIRE FABRIK, SOUVENT PROCHES DE NOS PROPRES MOTIFS
        TABLES_EXCLUES_JOOMLA = configuration.BDD_TABLES_EXCLUES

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

        # TESTE L'EXISTENCE D'UNE TABLE JOOMLA EN CONSERVANT LE PRÉFIXE DYNAMIQUE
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
        # LE CONTENU COMPLET DE action_logs RESTE DANS L'EXCEL ; LE RAPPORT N'EN CONTIENT QU'UNE SYNTHÈSE ET LES ACTIONS CIBLÉES.
        cheminRapportBdd = cheminRacinePiratage / 'Rapport Analyse BDD - Joo.txt'
        rapportBdd = open(cheminRapportBdd, 'w', encoding='utf-8')
        rapportBdd.write('RAPPORT D\'ANALYSE BDD JOOMLA - ' + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + '\n')
        rapportBdd.write('Base analysée : ' + str(nameDbSource) + '\n')
        rapportBdd.write('Hôte : ' + str(hostSource) + ':' + str(portDbSource) + '\n')
        rapportBdd.write('Préfixe dynamique Joomla : ' + str(prefixTableSource) + '\n')
        rapportBdd.write('Racine projet : ' + str(cheminRacinePiratage) + '\n\n')

        def rapportSection(titre):
            rapportBdd.write('\n=== ' + titre + ' ===\n')

        def rapportLigne(texte=''):
            rapportBdd.write(str(texte) + '\n')
            rapportBdd.flush()

        # CONSTRUCTION DE L'URL VIA URL.create : ÉCHAPPE AUTOMATIQUEMENT LES CARACTÈRES SPÉCIAUX DU MOT DE PASSE (@, :, /, %...)
        # CE QUE NE FAIT PAS UN FORMATAGE '%s' BRUT, ET QUI PROVOQUAIT L'ERREUR "Access denied ... @'localhost'"

        # OUVERTURE DU FICHIER D'EXPORT DÈS LE DÉPART, POUR CONSULTATION EN COURS DE SCAN
        cheminRequetesCorrection.parent.mkdir(parents=True, exist_ok=True)
        fichierExport = open(cheminRequetesCorrection, 'w', encoding='utf-8')
        fichierExport.write('-- REQUÊTES DE CORRECTION GÉNÉRÉES AUTOMATIQUEMENT, À RELIRE UNE PAR UNE AVANT EXÉCUTION\n')
        fichierExport.write('-- AUCUNE N\'A ÉTÉ EXÉCUTÉE PAR CE SCRIPT\n')
        fichierExport.write('-- LES MOTIFS SONT DE VRAIES REGEX (OPÉRATEUR REGEXP), PAS DE SIMPLES SOUS-CHAÎNES : LA SYNTAXE REGEXP DE MySQL/MariaDB EST PROCHE DE PCRE MAIS PAS IDENTIQUE À CELLE DE PYTHON, TESTEZ UN MOTIF AU BESOIN\n')
        fichierExport.write('-- TOUTES LES VALEURS D\'ORIGINE TROUVÉES SONT LISTÉES CI-DESSOUS (TRONQUÉES À ' + str(LONGUEUR_MAX_VALEUR_AFFICHEE) + ' CARACTÈRES) : VÉRIFIEZ SI UN VIDAGE COMPLET EST ADAPTÉ OU SI SEUL LE FRAGMENT SUSPECT DOIT ÊTRE RETIRÉ\n')
        fichierExport.write('-- POUR LES COLONNES ' + ', '.join(sorted(COLONNES_JSON_SENSIBLES)) + ' : UN SELECT DE CONSULTATION EST PROPOSÉ À LA PLACE DE L\'UPDATE, CORRECTION MANUELLE RECOMMANDÉE (VOIR EXPLICATION)\n\n')
        fichierExport.flush()

        # ANALYSE CIBLÉE DES CONTENUS SUSPECTS DANS LES TABLES STRUCTURELLES/DE CONFIGURATION (TABLES_CHAMPS_SENSIBLES_JOOMLA, configs/ScanJoomla_Config.py) :
        # RECHERCHE DE MOTIFS_CHAMPS_SENSIBLES_JOOMLA DANS LEURS COLONNES RESPECTIVES. CHAQUE REQUÊTE EST EXÉCUTÉE IMMÉDIATEMENT ; ELLE N'EST
        # AJOUTÉE À SQL_0_FixBddJoo.sql QUE SI AU MOINS UNE LIGNE EST TROUVÉE
        # DÉCOUPLÉE DU BLOCAGE PAR TRIGGERS (SECTION SUIVANTE) : UNE TABLE PEUT ÊTRE ICI SANS ÊTRE BLOQUÉE, ET VICE VERSA

        print(colored('\nANALYSE DE CONTENUS SUSPECTS', 'blue'))
        ResultatsCibles = {}
        rapportSection('ANALYSE CIBLÉE DES TABLES STRUCTURELLES / CONFIGURATION')
        for nomTableSansPrefixe, colonnesTableFigee in TABLES_CHAMPS_SENSIBLES_JOOMLA.items():
            nomTableComplet = prefixTableSource + nomTableSansPrefixe
            if not colonnesTableFigee:
                print(colored(nomTableComplet.upper() + ' : pas de colonne à inspecter', 'yellow'))
                rapportLigne(nomTableComplet + ' : pas de colonne à inspecter')
                continue
            try:
                ColonnesPresentes = colonnesTable(engine, nomTableComplet)
                colonnesTableFigee = [Colonne for Colonne in colonnesTableFigee if Colonne in ColonnesPresentes]
                if not colonnesTableFigee:
                    rapportLigne(nomTableComplet + ' : aucune colonne ciblée disponible')
                    continue
            except Exception as ErreurColonnes:
                erreursAnalyse.append(type(ErreurColonnes).__name__)
                rapportLigne(nomTableComplet + ' : métadonnées illisibles - ' + str(ErreurColonnes))
                continue
            Fragments = {'fragment' + str(Numero): '%' + Motif.lower() + '%' for Numero, Motif in enumerate(MOTIFS_CHAMPS_SENSIBLES_JOOMLA)}
            if not Fragments:
                rapportLigne(nomTableComplet + ' : aucun préfiltre ciblé configuré')
                continue
            conditionsColonnes = ' OR '.join('LOWER(CAST(' + chr(96) + Colonne + chr(96) + ' AS CHAR)) LIKE :' + Nom for Colonne in colonnesTableFigee for Nom in Fragments)
            requeteAuditTable = 'SELECT * FROM ' + chr(96) + nomTableComplet + chr(96) + ' WHERE ' + conditionsColonnes + ' ;'
            try:
                dfAuditTable = pd.read_sql_query(text(requeteAuditTable), engine, params=Fragments)
                if not dfAuditTable.empty:
                    dfAuditTable = dfAuditTable[dfAuditTable.apply(lambda Ligne: any(ScriptsExternes(Ligne[Colonne], domainSource, DOMAINES_SCRIPTS_AUTORISES) for Colonne in colonnesTableFigee), axis=1)]
            except Exception as erreurAuditTable:
                erreursAnalyse.append(type(erreurAuditTable).__name__)
                print(colored("Échec de l'analyse ciblée de la table \"" + nomTableComplet + '" : ' + str(erreurAuditTable), 'red'))
                rapportLigne(nomTableComplet + ' : ÉCHEC - ' + str(erreurAuditTable))
                continue
            print(colored(nomTableComplet.upper(), 'yellow'))
            print(requeteAuditTable)
            if dfAuditTable.shape[0] > 0:
                ResultatsCibles['Cible ' + str(len(ResultatsCibles) + 1)] = RetirerSecrets(dfAuditTable)
                print(colored(str(dfAuditTable.shape[0]) + ' ligne(s) trouvée(s) :', 'red'))
                print(tab(dfAuditTable.head(10), headers='keys', tablefmt='psql', showindex=False) + '\n')
                fichierExport.write('-- ANALYSE CIBLÉE DE CONTENUS SUSPECTS DANS LA TABLE ' + nomTableComplet + ' : ' + str(dfAuditTable.shape[0]) + ' LIGNE(S) TROUVÉE(S)\n')
                RequeteRapport = requeteAuditTable
                for Nom in sorted(Fragments, key=len, reverse=True):
                    RequeteRapport = RequeteRapport.replace(':' + Nom, valeurPourSql(Fragments[Nom]))
                fichierExport.write(RequeteRapport + '\n\n')
                fichierExport.flush()
                rapportLigne(nomTableComplet + ' : ' + str(dfAuditTable.shape[0]) + ' ligne(s) suspecte(s)')
                for _, ligneRapport in dfAuditTable.head(10).iterrows():
                    rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))
            else:
                print(colored('Aucune ligne trouvée.\n', 'green'))
                rapportLigne(nomTableComplet + ' : 0 ligne suspecte')

        # GÉNÈRE LE SCRIPT DE BLOCAGE/DÉBLOCAGE SELON 4 NIVEAUX DE RESTRICTION (TABLES_FIGEES_TOTALEMENT_JOOMLA/INSERTION/ECRITURE/SUPPRESSION,
        # configs/ScanJoomla_Config.py), SANS L'EXÉCUTER AUTOMATIQUEMENT. LE FICHIER GÉNÉRÉ COMMENCE PAR UN DROP TRIGGER IF EXISTS POUR CHAQUE TRIGGER
        # "bloquer_*" RÉELLEMENT PRÉSENT EN BASE (DÉCOUVERT DYNAMIQUEMENT, VOIR PLUS BAS) AVANT DE RECRÉER CEUX CI-DESSOUS : PERMET DE
        # RELANCER CE SCRIPT PLUSIEURS FOIS SANS ERREUR "TRIGGER ALREADY EXISTS", ET NETTOIE AUSSI LES TRIGGERS DEVENUS OBSOLÈTES SI UNE
        # TABLE A CHANGÉ DE LISTE ENTRE 2 EXÉCUTIONS (EX. TOTALEMENT -> INSERTION SEUL)
        print(colored('\nSCRIPT DE BLOCAGE/DÉBLOCAGE', 'blue'))
        cheminBlocageTables = cheminRacinePiratage / 'SQL_0_BlocageTablesJoo.sql'

        VERBE_PAR_EVENEMENT_JOOMLA = {'INSERT': 'INSERTION', 'UPDATE': 'ÉCRITURE', 'DELETE': 'SUPPRESSION'}

        # ACCUMULE LES ÉVÉNEMENTS À BLOQUER PAR TABLE (PAS UN SIMPLE REMPLACEMENT) : UNE TABLE PRÉSENTE À LA FOIS DANS INSERTION ET
        # SUPPRESSION, PAR EXEMPLE, DOIT CUMULER LES DEUX BLOCAGES SANS PERDRE LE PREMIER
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

        # CONSTRUIT LES SEGMENTS SQL POUR UN ENSEMBLE DE TABLES : préfixe VAUT prefixTableSource POUR LES TABLES JOOMLA, '' POUR LES TABLES EXTRA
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
                        + "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '" + VERBE_PAR_EVENEMENT_JOOMLA[evenement] + " BLOQUÉE VOLONTAIREMENT SUR " + nomTableComplet.upper() + "' ;\n\n"
                    )
                segment += '-- DÉBLOQUER LA TABLE ' + nomTableSansPrefixe.upper() + '\n'
                for nomTrigger in nomsTriggers:
                    segment += '-- DROP TRIGGER `' + nomTrigger + '` ;\n'
                segment += '\n'
                segments.append(segment)
            return segments

        evenementsParTableJoomla = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_JOOMLA, TABLES_FIGEES_INSERTION_JOOMLA, TABLES_FIGEES_ECRITURE_JOOMLA, TABLES_FIGEES_SUPPRESSION_JOOMLA)
        evenementsParTableExtra = construireEvenementsParTable(TABLES_FIGEES_TOTALEMENT_EXTRA_JOOMLA, TABLES_FIGEES_INSERTION_EXTRA_JOOMLA, TABLES_FIGEES_ECRITURE_EXTRA_JOOMLA, TABLES_FIGEES_SUPPRESSION_EXTRA_JOOMLA)

        segmentsBlocage = []
        segmentsBlocage += construireSegmentsBlocage(evenementsParTableJoomla, prefixTableSource)
        if evenementsParTableExtra:
            segmentsBlocage.append('-- TABLES EXTRA-JOOMLA (SANS PRÉFIXE, AUTRE APPLICATION PARTAGEANT CETTE BASE)\n\n')
            segmentsBlocage += construireSegmentsBlocage(evenementsParTableExtra, '')

        contenuBlocageTables = ''.join(segmentsBlocage)

        # NETTOYAGE PRÉALABLE : DÉCOUVERTE DYNAMIQUE (INFORMATION_SCHEMA.TRIGGERS) DE TOUS LES TRIGGERS "bloquer_*" RÉELLEMENT PRÉSENTS EN
        # BASE, PAS SEULEMENT CEUX QUE LE SCRIPT S'APPRÊTE À RECRÉER CI-DESSOUS : RÈGLE LE CAS D'UNE TABLE AYANT CHANGÉ DE LISTE ENTRE 2
        # EXÉCUTIONS (SES ANCIENS TRIGGERS DEVENUS OBSOLÈTES NE SERAIENT SINON JAMAIS SUPPRIMÉS AUTOMATIQUEMENT)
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
        print(colored('Script de blocage généré pour ' + str(len(evenementsParTableJoomla) + len(evenementsParTableExtra)) + ' table(s) : ' + str(cheminBlocageTables), 'green'))


        print(colored('\nANALYSE AVANCÉE', 'blue'))
        rapportSection('ANALYSE AVANCÉE')
        # LISTER TOUTES LES TABLES ET COLONNES DE LA BASE
        sql = text('SELECT TABLE_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :base')
        dfStructure = pd.read_sql_query(sql, engine, params={'base': nameDbSource})
        print(str(dfStructure['TABLE_NAME'].nunique()) + ' table(s), ' + str(dfStructure.shape[0]) + ' colonne(s) :')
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
                colonneSensible = b in COLONNES_JSON_SENSIBLES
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
            # AUCUNE VRAIE CORRECTION UPDATE PROPOSÉE : LE FICHIER NE CONTIENDRAIT QUE L'EN-TÊTE ET, LE CAS ÉCHÉANT, DES SECTIONS
            # "ANALYSE CIBLÉE" PUREMENT INFORMATIVES (SELECT SANS SUITE ACTIONNABLE, EX. LIKE '%src%'/'%async%' PRESQUE TOUJOURS
            # POSITIF SUR N'IMPORTE QUEL SITE JOOMLA) - SANS VISÉE RÉELLE, INUTILE DE LE PRODUIRE : SUPPRIMÉ PLUTÔT QUE LAISSÉ VIDE
            cheminRequetesCorrection.unlink(missing_ok=True)
            print(colored('\nAucune requête de correction ciblée à proposer : ' + str(cheminRequetesCorrection) + ' supprimé (sans visée réelle).', 'green'))

        # AUDIT DES OBJETS SQL DE PERSISTANCE AVEC LES MOTIFS REGEXP VALIDES
        cheminAuditObjetsSql = cheminRacinePiratage / 'SQL_0_AuditObjetsSqlJoo.sql'
        nombreObjetsSuspects = auditerObjetsSql(engine, nameDbSource, motifsValides, cheminAuditObjetsSql)
        print(colored('Audit des objets SQL exporté : ' + str(cheminAuditObjetsSql) + ' (' + str(nombreObjetsSuspects) + ' objet(s) suspect(s))', 'green'))
        rapportSection('AUDIT DES OBJETS SQL DE PERSISTANCE')
        rapportLigne('Objet(s) SQL suspect(s) détecté(s) : ' + str(nombreObjetsSuspects))
        rapportLigne('Détail : ' + str(cheminAuditObjetsSql))


        # REQUÊTES D'AUDIT DES COMPTES UTILISATEURS : MOTS DE PASSE JAMAIS RÉINITIALISÉS, RÉINITIALISÉS DEPUIS PLUS DE 12 MOIS, DERNIÈRE CONNEXION DE PLUS DE 12 MOIS
        # CE SONT DE SIMPLES SELECT SANS RISQUE (CONTRAIREMENT AUX CORRECTIONS UPDATE CI-DESSUS), EXÉCUTÉS DIRECTEMENT PLUTÔT QU'EXPORTÉS SEULS POUR RELECTURE
        cheminRequetesComptes = cheminRacinePiratage / 'SQL_0_AuditComptesJoo.sql'

        # resetCount EST LE COMPTEUR NATIF JOOMLA DE RÉINITIALISATIONS RÉUSSIES VIA "MOT DE PASSE OUBLIÉ" : IL NE COMPTABILISE PAS UN CHANGEMENT
        # MANUEL DEPUIS LE PROFIL OU PAR UN ADMINISTRATEUR, CE QUI PEUT SURESTIMER LE NOMBRE DE COMPTES "JAMAIS RÉINITIALISÉS"
        # LES GROUPES ADMIN SONT ÉCARTÉS VIA GROUPES_ADMIN_JOOMLA CI-DESSOUS : SI D'AUTRES GROUPES DISPOSENT AUSSI DE CE NIVEAU D'ACCÈS
        # SUR VOTRE SITE ET N'Y FIGURENT PAS, COMPLÉTEZ CET ENSEMBLE EN CONSÉQUENCE
        # LISTE EXHAUSTIVE DES VARIANTES DE NOM DE GROUPE ADMIN RENCONTRÉES SUR LE SITE (ORTHOGRAPHES/ESPACEMENTS FR ET EN, PLUS "Gestionnaire")
        # UN set DÉDOUBLONNE NATURELLEMENT LES ENTRÉES RÉPÉTÉES DE LA LISTE FOURNIE (Super-Utilisateurs/Super-Utilisateur, Super-Users/Super-User)
        GROUPES_ADMIN_JOOMLA = configuration.BDD_GROUPES_ADMIN
        SOUS_REQUETE_SUPER_USERS_JOOMLA = 'id NOT IN (SELECT user_id FROM ' + prefixTableSource + 'user_usergroup_map WHERE group_id IN (SELECT id FROM ' + prefixTableSource + 'usergroups WHERE title IN (\'' + '\', \''.join(echapperPourSql(groupe) for groupe in sorted(GROUPES_ADMIN_JOOMLA)) + '\')))'

        # NOMS D'ONGLET EXCEL, DANS LE MÊME ORDRE QUE REQUETES_AUDIT_COMPTES_JOOMLA CI-DESSOUS
        ONGLETS_AUDIT_COMPTES_JOOMLA = ['NonRéinitialiséConnecté-' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois', 'Réinitialisé+' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois', 'NonConnectéDepuis' + str(configuration.BDD_INACTIVITE_MOIS) + 'mois']

        # LES 3 CATÉGORIES D'ALERTE CI-DESSOUS SONT MUTUELLEMENT EXCLUSIVES : 1 ET 2 SONT RESTREINTES AUX COMPTES ACTIFS (CONNEXION DANS LES 12 DERNIERS
        # MOIS) ET SE DISTINGUENT ENTRE ELLES PAR resetCount (JAMAIS VS DÉJÀ RÉINITIALISÉ), 3 EST LE COMPLÉMENT EXACT (NON CONNECTÉ DEPUIS 12 MOIS, QUEL
        # QUE SOIT L'HISTORIQUE DE RÉINITIALISATION) : UN COMPTE DONNÉ NE PEUT DONC APPARAÎTRE QUE DANS UNE SEULE DES 3 REQUÊTES
        # PROJECTION COMMUNE AUX 3 REQUÊTES D'AUDIT, AVEC DES ALIAS EXPLICITES (ESPACES AUTORISÉS ENTRE BACKTICKS) : CE SONT CES LIBELLÉS
        # QUI APPARAISSENT COMME EN-TÊTES DE COLONNE DANS LA CONSOLE, LE FICHIER SQL EXPORTÉ ET LES ONGLETS EXCEL
        COLONNES_AUDIT_JOOMLA = "id AS `ID`, name AS `Nom complet`, username AS `Identifiant`, email AS `Email`, block AS `Compte bloqué`, registerDate AS `Date inscription`, lastvisitDate AS `Dernière connexion`, lastResetTime AS `Dernière réinitialisation mot de passe`"
        REQUETES_AUDIT_COMPTES_JOOMLA = [('Comptes n\'ayant jamais réinitialisé leur mot de passe et connectés dans les ' + str(configuration.BDD_INACTIVITE_MOIS) + ' derniers mois (hors groupes admin et comptes déjà bloqués)', 'SELECT ' + COLONNES_AUDIT_JOOMLA + ' FROM ' + prefixTableSource + 'users WHERE resetCount = 0 AND lastvisitDate >= DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND block = 0 AND ' + SOUS_REQUETE_SUPER_USERS_JOOMLA + ' ORDER BY lastvisitDate DESC ;', 'avec le MDP jamais réinitialisé et connectés dans -' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois'), ('Comptes ayant réinitialisé leur mot de passe il y a plus de ' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, toujours connectés dans les ' + str(configuration.BDD_INACTIVITE_MOIS) + ' derniers mois (hors groupes admin et comptes déjà bloqués)', 'SELECT ' + COLONNES_AUDIT_JOOMLA + ' FROM ' + prefixTableSource + 'users WHERE resetCount > 0 AND lastResetTime < DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND lastvisitDate >= DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH) AND block = 0 AND ' + SOUS_REQUETE_SUPER_USERS_JOOMLA + ' ORDER BY lastResetTime DESC ;', 'ayant réinitialisé leur MDP il y a +' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois et connectés dans -' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois'), ('Comptes non connectés depuis plus de ' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, ou jamais connectés, quel que soit l\'historique de réinitialisation (hors groupes admin et comptes déjà bloqués)', 'SELECT ' + COLONNES_AUDIT_JOOMLA + ' FROM ' + prefixTableSource + 'users WHERE (lastvisitDate IS NULL OR lastvisitDate = \'0000-00-00 00:00:00\' OR lastvisitDate < DATE_SUB(NOW(), INTERVAL ' + str(configuration.BDD_INACTIVITE_MOIS) + ' MONTH)) AND block = 0 AND ' + SOUS_REQUETE_SUPER_USERS_JOOMLA + ' ORDER BY lastvisitDate DESC ;', 'non connectés depuis +' + str(configuration.BDD_INACTIVITE_MOIS) + ' mois, ou jamais connectés')]

        rapportSection('AUDIT DES COMPTES JOOMLA')
        fichierComptes = open(cheminRequetesComptes, 'w', encoding='utf-8')
        fichierComptes.write('-- REQUÊTES D\'AUDIT DES COMPTES UTILISATEURS JOOMLA (' + prefixTableSource + 'users), SIMPLES SELECT SANS RISQUE\n')
        fichierComptes.write('-- CHAQUE BLOC EST SUIVI D\'UNE PROPOSITION DE DÉSACTIVATION (block = 1) PAR COMPTE TROUVÉ, À RELIRE AVANT EXÉCUTION COMME LE FICHIER DE CORRECTION\n\n')

        # DATAFRAMES COLLECTÉS POUR L'EXPORT EXCEL, UN ONGLET PAR REQUÊTE RÉUSSIE
        feuillesComptesJoomla = {}

        # ONGLETS FORENSIQUES APPROFONDIS (ComptesPrivForensic, SessionsPrivilégiées, UserKeys, ApiTokens, Indices Forensic) : DÉPLACÉS
        # DANS UN CLASSEUR EXCEL SÉPARÉ "Audit Comptes Analyse Joo.xlsx" POUR NE PAS ALOURDIR LE CLASSEUR PRINCIPAL
        feuillesAnalyseJoomla = {}
        feuillesAnalyseJoomla.update(ResultatsCibles)

        for onglet, (libelle, requeteAudit, libelleConsole) in zip(ONGLETS_AUDIT_COMPTES_JOOMLA, REQUETES_AUDIT_COMPTES_JOOMLA):
            try:
                df = pd.read_sql_query(requeteAudit, engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print(colored('\nÉchec de la requête "' + libelle + '" : ' + str(erreur), 'red'))
                fichierComptes.write('-- ÉCHEC : ' + libelle + ' (' + str(erreur) + ')\n\n')
                continue

            print(colored('\n' + str(df.shape[0]) + ' compte(s) ' + libelleConsole, 'cyan'))
            print(tab(df.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- ' + libelle + ' (' + str(df.shape[0]) + ' compte(s))\n')
            fichierComptes.write(requeteAudit + '\n\n')

            # UNE PROPOSITION DE DÉSACTIVATION PAR COMPTE TROUVÉ, À LA SUITE DE LA REQUÊTE DE CONSULTATION CI-DESSUS
            for idUtilisateur in df['ID'].tolist():
                fichierComptes.write('UPDATE ' + prefixTableSource + 'users SET block = 1 WHERE id = ' + str(idUtilisateur) + ' ;\n')
            fichierComptes.write('\n')

            feuillesComptesJoomla[onglet] = df
            rapportLigne(onglet + ' : ' + str(df.shape[0]) + ' compte(s)')
            for _, ligneRapport in df.head(20).iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))

        # SIGNAL COMPLÉMENTAIRE, HORS PARTITION DES 3 REQUÊTES CI-DESSUS : LES COMPTES CIBLÉS PAR DES TENTATIVES DE CONNEXION ÉCHOUÉES,
        # VIA LE JOURNAL D'ACTIONS JOOMLA (TABLE action_logs, ÉVÉNEMENT PLG_ACTIONLOG_JOOMLA_USER_LOGIN_FAILED). LE GROUP BY AGRÈGE TOUTES
        # LES TENTATIVES D'UN MÊME COMPTE EN UNE SEULE LIGNE (COUNT(*) = NOMBRE D'ÉCHECS, MAX(log_date) = LE PLUS RÉCENT) : UN COMPTE NE PEUT
        # DONC PAS APPARAÎTRE PLUSIEURS FOIS AVEC DES STATUTS DIFFÉRENTS, "Compte bloqué" REFLÈTE SON ÉTAT ACTUEL AU MOMENT DU SCAN, PAS SON
        # ÉTAT AU MOMENT DE CHAQUE TENTATIVE. LES COMPTES DÉJÀ BLOQUÉS SONT EXCLUS (DÉJÀ INOFFENSIFS, RIEN À FAIRE DE PLUS DESSUS)
        # NI SUIVI D'UNE PROPOSITION DE DÉSACTIVATION (ÊTRE CIBLÉ NE SIGNIFIE PAS QUE LE COMPTE EST COMPROMIS) - PUREMENT INFORMATIF
        ONGLET_ECHECS_CONNEXION_JOOMLA = 'TentativesConnexionÉchouées'
        REQUETE_ECHECS_CONNEXION_JOOMLA = 'SELECT a.user_id AS `ID`, u.username AS `Identifiant`, u.email AS `Email`, u.block AS `Compte bloqué`, u.lastvisitDate AS `Dernière connexion`, COUNT(*) AS `Nombre échecs`, MAX(a.log_date) AS `DerniereConnexionEchouee` FROM ' + prefixTableSource + 'action_logs a JOIN ' + prefixTableSource + 'users u ON u.id = a.user_id WHERE a.message_language_key = \'PLG_ACTIONLOG_JOOMLA_USER_LOGIN_FAILED\' AND a.user_id IS NOT NULL AND a.user_id != 0 AND u.block = 0 GROUP BY a.user_id, u.username, u.email, u.block, u.lastvisitDate ORDER BY DerniereConnexionEchouee DESC ;'

        try:
            dfEchecs = pd.read_sql_query(REQUETE_ECHECS_CONNEXION_JOOMLA, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de la requête "Tentatives de connexion échouées" : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : Tentatives de connexion échouées (' + str(erreur) + ')\n\n')
        else:
            print(colored('\n' + str(dfEchecs.shape[0]) + ' compte(s) ciblé(s) par des tentatives de connexion échouées', 'cyan'))
            print(tab(dfEchecs.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- Tentatives de connexion échouées, comptes ciblés (' + str(dfEchecs.shape[0]) + ' compte(s)), informatif, pas de désactivation proposée\n')
            fichierComptes.write(REQUETE_ECHECS_CONNEXION_JOOMLA + '\n\n')
            feuillesComptesJoomla[ONGLET_ECHECS_CONNEXION_JOOMLA] = dfEchecs
            rapportLigne('Tentatives de connexion échouées : ' + str(dfEchecs.shape[0]) + ' compte(s) ciblé(s)')
            for _, ligneRapport in dfEchecs.head(30).iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))


        # AUDIT SÉPARÉ DES COMPTES PRIVILÉGIÉS : INFORMATIF UNIQUEMENT, AUCUNE DÉSACTIVATION PROPOSÉE
        REQUETE_COMPTES_PRIVILEGIES_JOOMLA = 'SELECT u.id AS `ID`, u.name AS `Nom complet`, u.username AS `Identifiant`, u.email AS `Email`, u.block AS `Compte bloqué`, u.lastvisitDate AS `Dernière connexion`, GROUP_CONCAT(DISTINCT g.title ORDER BY g.title SEPARATOR \", \") AS `Groupes privilégiés` FROM ' + prefixTableSource + 'users u JOIN ' + prefixTableSource + 'user_usergroup_map m ON m.user_id = u.id JOIN ' + prefixTableSource + 'usergroups g ON g.id = m.group_id WHERE g.title IN (\'' + '\', \''.join(echapperPourSql(groupe) for groupe in sorted(GROUPES_ADMIN_JOOMLA)) + '\') AND u.block = 0 GROUP BY u.id, u.name, u.username, u.email, u.block, u.lastvisitDate ORDER BY u.lastvisitDate DESC ;'
        try:
            dfPrivilegies = pd.read_sql_query(REQUETE_COMPTES_PRIVILEGIES_JOOMLA, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des comptes privilégiés Joomla : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des comptes privilégiés Joomla (' + str(erreur) + ')\n\n')
        else:
            print(colored('\n' + str(dfPrivilegies.shape[0]) + ' compte(s) privilégié(s) Joomla', 'cyan'))
            print(tab(dfPrivilegies.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- AUDIT INFORMATIF DES COMPTES PRIVILÉGIÉS JOOMLA, AUCUNE DÉSACTIVATION PROPOSÉE\n')
            fichierComptes.write(REQUETE_COMPTES_PRIVILEGIES_JOOMLA + '\n\n')
            feuillesComptesJoomla['ComptesPrivilégiés'] = dfPrivilegies
            rapportLigne('Comptes privilégiés : ' + str(dfPrivilegies.shape[0]))
            for _, ligneRapport in dfPrivilegies.iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))

        # INDICES FORENSIQUES COMPLÉMENTAIRES SUR LES COMPTES PRIVILÉGIÉS
        # OBJECTIF : FOURNIR À L'ANALYSE ULTÉRIEURE LES MÉTADONNÉES DE COMPTE, GROUPES, SESSIONS ET JETONS DISPONIBLES,
        # SANS SUPPOSER QU'UNE TABLE OU UNE COLONNE OPTIONNELLE EXISTE SUR CETTE VERSION DE JOOMLA.
        rapportSection('INDICES FORENSIQUES COMPTES PRIVILÉGIÉS')
        indicesForensic = []

        nomTableUsers = prefixTableSource + 'users'
        colonnesUsers = colonnesTable(engine, nomTableUsers)
        colonnesPrivForensicSouhaitees = [
            ('id', 'ID'), ('name', 'Nom complet'), ('username', 'Identifiant'), ('email', 'Email'),
            ('block', 'Compte bloqué'), ('sendEmail', 'Envoi emails système'), ('registerDate', 'Date inscription'),
            ('lastvisitDate', 'Dernière connexion'), ('lastResetTime', 'Dernière réinitialisation mot de passe'),
            ('resetCount', 'Nombre réinitialisations'), ('requireReset', 'Réinitialisation requise'), ('params', 'Paramètres')
        ]
        projectionPrivForensic = ', '.join(
            'u.`' + colonne + '` AS `' + alias + '`'
            for colonne, alias in colonnesPrivForensicSouhaitees if colonne in colonnesUsers
        )
        if projectionPrivForensic:
            REQUETE_PRIVILEGIES_FORENSIC_JOOMLA = (
                'SELECT ' + projectionPrivForensic + ', '
                'GROUP_CONCAT(DISTINCT g.title ORDER BY g.title SEPARATOR ", ") AS `Groupes privilégiés` '
                'FROM ' + nomTableUsers + ' u '
                'JOIN ' + prefixTableSource + 'user_usergroup_map m ON m.user_id = u.id '
                'JOIN ' + prefixTableSource + 'usergroups g ON g.id = m.group_id '
                'WHERE g.title IN (\'' + '\', \''.join(echapperPourSql(groupe) for groupe in sorted(GROUPES_ADMIN_JOOMLA)) + '\') '
                'GROUP BY ' + ', '.join('u.`' + colonne + '`' for colonne, _ in colonnesPrivForensicSouhaitees if colonne in colonnesUsers) + ' '
                'ORDER BY u.username ;'
            )
            try:
                dfPrivForensic = pd.read_sql_query(REQUETE_PRIVILEGIES_FORENSIC_JOOMLA, engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                print(colored('\nÉchec de l\'audit forensique enrichi des comptes privilégiés : ' + str(erreur), 'red'))
                rapportLigne('Comptes privilégiés enrichis : ÉCHEC - ' + str(erreur))
            else:
                feuillesAnalyseJoomla['ComptesPrivForensic'] = dfPrivForensic
                rapportLigne('Comptes privilégiés enrichis : ' + str(dfPrivForensic.shape[0]) + ' compte(s)')
                for _, ligneRapport in dfPrivForensic.iterrows():
                    rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))
                for _, ligne in dfPrivForensic.iterrows():
                    indicesForensic.append({'Type indice': 'Compte privilégié', 'Résumé': tronquerValeur(dict(ligne))})

        # SESSIONS ACTUELLEMENT PRÉSENTES : LEUR ABSENCE N'EST PAS ANORMALE, JOOMLA LES PURGE RÉGULIÈREMENT
        nomTableSession = prefixTableSource + 'session'
        if tableExiste(engine, nomTableSession):
            colonnesSession = colonnesTable(engine, nomTableSession)
            colonnesSessionUtiles = [c for c in ['session_id', 'client_id', 'guest', 'time', 'userid', 'username'] if c in colonnesSession]
            if colonnesSessionUtiles:
                projectionSession = ', '.join('s.`' + c + '`' for c in colonnesSessionUtiles)
                conditionSession = 's.`userid` IN (' + ','.join(str(int(x)) for x in dfPrivilegies['ID'].tolist()) + ')' if 'userid' in colonnesSession and 'dfPrivilegies' in locals() and not dfPrivilegies.empty else '1=0'
                REQUETE_SESSIONS_PRIVILEGIEES_JOOMLA = 'SELECT ' + projectionSession + ' FROM `' + nomTableSession + '` s WHERE ' + conditionSession + ' ORDER BY ' + ('s.`time` DESC' if 'time' in colonnesSession else '1') + ' ;'
                try:
                    dfSessionsPriv = pd.read_sql_query(REQUETE_SESSIONS_PRIVILEGIEES_JOOMLA, engine)
                except Exception as erreur:
                    erreursAnalyse.append(type(erreur).__name__)
                    rapportLigne('Sessions privilégiées : ÉCHEC - ' + str(erreur))
                else:
                    feuillesAnalyseJoomla['SessionsPrivilégiées'] = dfSessionsPriv
                    rapportLigne('Sessions privilégiées actuellement présentes : ' + str(dfSessionsPriv.shape[0]))
                    for _, ligne in dfSessionsPriv.head(100).iterrows():
                        indicesForensic.append({'Type indice': 'Session privilégiée', 'Résumé': tronquerValeur(dict(ligne))})
        else:
            rapportLigne('Table sessions : absente (' + nomTableSession + ')')

        # TABLES DE CLÉS / JETONS ÉVENTUELLES : EXPORT BRUT LIMITÉ AUX TABLES PRÉSENTES, POUR INSPECTION MANUELLE.
        # ON NE CODE AUCUN PRÉFIXE EN DUR ET ON N'ÉCHOUE PAS SI UNE TABLE N'EXISTE PAS.
        for suffixeTable, ongletJetons in [('user_keys', 'UserKeys'), ('api_tokens', 'ApiTokens')]:
            nomTableJetons = prefixTableSource + suffixeTable
            if not tableExiste(engine, nomTableJetons):
                rapportLigne('Table ' + suffixeTable + ' : absente')
                continue
            try:
                ColonnesJetons = colonnesTable(engine, nomTableJetons)
                ColonnesPubliques = [Colonne for Colonne in ColonnesJetons if not MOTIF_SECRET.search(Colonne)]
                rapportLigne(nomTableJetons + ' : échantillon limité à 5000 lignes ; résumés limités à 100 ; colonnes d’authentification omises')
                if not ColonnesPubliques:
                    rapportLigne(nomTableJetons + ' : aucune colonne exportable')
                    continue
                Projection = ', '.join(chr(96) + Colonne.replace(chr(96), chr(96) * 2) + chr(96) for Colonne in ColonnesPubliques)
                dfJetons = pd.read_sql_query('SELECT ' + Projection + ' FROM ' + chr(96) + nomTableJetons + chr(96) + ' LIMIT ' + str(configuration.BDD_LIMITE_JETONS) + ' ;', engine)
            except Exception as erreur:
                erreursAnalyse.append(type(erreur).__name__)
                rapportLigne('Table ' + suffixeTable + ' : ÉCHEC - ' + str(erreur))
                continue
            dfJetons = RetirerSecrets(dfJetons)
            feuillesAnalyseJoomla[ongletJetons] = dfJetons
            rapportLigne('Table ' + suffixeTable + ' : ' + str(dfJetons.shape[0]) + ' ligne(s) exportée(s)')
            for _, ligne in dfJetons.head(100).iterrows():
                indicesForensic.append({'Type indice': suffixeTable, 'Résumé': tronquerValeur(dict(ligne))})

        # ONGLET DE SYNTHÈSE UNIQUE, PRATIQUE À TRANSMETTRE/CONSULTER RAPIDEMENT ; LES ONGLETS DÉTAILLÉS RESTENT CONSERVÉS.
        if indicesForensic:
            feuillesAnalyseJoomla['Indices Forensic'] = pd.DataFrame(indicesForensic)

        # AUDIT DES AFFECTATIONS DE GROUPES POUR REPÉRER UNE ÉLÉVATION DE PRIVILÈGES OU UNE APPARTENANCE INATTENDUE
        REQUETE_AFFECTATIONS_GROUPES_JOOMLA = 'SELECT u.id AS `ID`, u.username AS `Identifiant`, u.email AS `Email`, g.id AS `ID groupe`, g.title AS `Groupe` FROM ' + prefixTableSource + 'user_usergroup_map m JOIN ' + prefixTableSource + 'users u ON u.id = m.user_id JOIN ' + prefixTableSource + 'usergroups g ON g.id = m.group_id ORDER BY g.title, u.username ;'
        try:
            dfGroupes = pd.read_sql_query(REQUETE_AFFECTATIONS_GROUPES_JOOMLA, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored('\nÉchec de l\'audit des affectations de groupes Joomla : ' + str(erreur), 'red'))
            fichierComptes.write('-- ÉCHEC : audit des affectations de groupes Joomla (' + str(erreur) + ')\n\n')
        else:
            print(colored('\n' + str(dfGroupes.shape[0]) + ' affectation(s) de groupes Joomla', 'cyan'))
            print(tab(dfGroupes.head(10), headers='keys', tablefmt='psql', showindex=False))
            fichierComptes.write('-- AUDIT INFORMATIF DES AFFECTATIONS DE GROUPES JOOMLA\n')
            fichierComptes.write(REQUETE_AFFECTATIONS_GROUPES_JOOMLA + '\n\n')
            feuillesComptesJoomla['AffectationsGroupes'] = dfGroupes


        # CONNEXIONS RÉUSSIES DES COMPTES PRIVILÉGIÉS JOOMLA
        # OBJECTIF FORENSIQUE : CORRÉLER LES CONNEXIONS ADMIN AVEC LES MODIFICATIONS DE MENU / EXTENSIONS / UTILISATEURS
        # AUCUNE ACTION CORRECTIVE : EXPORT INFORMATIF UNIQUEMENT

        REQUETE_CONNEXIONS_PRIVILEGIEES_JOOMLA = (
            'SELECT '
            'a.id AS `ID log`, '
            'a.log_date AS `Date`, '
            'a.user_id AS `ID utilisateur`, '
            'u.name AS `Nom complet`, '
            'u.username AS `Identifiant`, '
            'u.email AS `Email`, '
            'u.block AS `Compte bloqué`, '
            'GROUP_CONCAT(DISTINCT g.title ORDER BY g.title SEPARATOR ", ") AS `Groupes privilégiés`, '
            'a.ip_address AS `Adresse IP`, '
            'a.message_language_key AS `Événement`, '
            'a.message AS `Message` '
            'FROM ' + prefixTableSource + 'action_logs a '
            'JOIN ' + prefixTableSource + 'users u ON u.id = a.user_id '
            'JOIN ' + prefixTableSource + 'user_usergroup_map m ON m.user_id = u.id '
            'JOIN ' + prefixTableSource + 'usergroups g ON g.id = m.group_id '
            'WHERE g.title IN (\'' + '\', \''.join(echapperPourSql(groupe) for groupe in sorted(GROUPES_ADMIN_JOOMLA)) + '\') '
            'AND a.message_language_key = \'PLG_ACTIONLOG_JOOMLA_USER_LOGGED_IN\' '
            'GROUP BY '
            'a.id, a.log_date, a.user_id, '
            'u.name, u.username, u.email, u.block, '
            'a.ip_address, a.message_language_key, a.message '
            'ORDER BY a.log_date DESC ;'
        )

        try:
            dfConnexionsPrivilegiees = pd.read_sql_query(REQUETE_CONNEXIONS_PRIVILEGIEES_JOOMLA, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored(
                '\nÉchec de l\'audit des connexions réussies des comptes privilégiés Joomla : '
                + str(erreur),
                'red'
            ))
            fichierComptes.write(
                '-- ÉCHEC : connexions réussies des comptes privilégiés Joomla ('
                + str(erreur)
                + ')\n\n'
            )
        else:
            print(colored(
                '\n'
                + str(dfConnexionsPrivilegiees.shape[0])
                + ' événement(s) de connexions réussies des comptes privilégiés Joomla',
                'cyan'
            ))
            print(tab(
                dfConnexionsPrivilegiees.head(10),
                headers='keys',
                tablefmt='psql',
                showindex=False
            ))

            fichierComptes.write(
                '-- CONNEXIONS RÉUSSIES DES COMPTES PRIVILÉGIÉS JOOMLA\n'
            )
            fichierComptes.write(REQUETE_CONNEXIONS_PRIVILEGIEES_JOOMLA + '\n\n')

            feuillesComptesJoomla['ConnexionsPrivilégiées'] = dfConnexionsPrivilegiees
            rapportSection('CONNEXIONS RÉUSSIES DES COMPTES PRIVILÉGIÉS')
            rapportLigne('Événement(s) : ' + str(dfConnexionsPrivilegiees.shape[0]))
            for _, ligneRapport in dfConnexionsPrivilegiees.head(100).iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))


        # EXPORT FORENSIQUE COMPLET DU JOURNAL D'ACTIONS JOOMLA
        # CONSERVE LES DONNÉES BRUTES UTILES POUR RECHERCHER :
        # - MODIFICATIONS DE MENUS
        # - MODIFICATIONS D'UTILISATEURS
        # - INSTALLATIONS / MODIFICATIONS D'EXTENSIONS
        # - CONNEXIONS
        # - ACTIONS ADMINISTRATIVES DIVERSES

        REQUETE_ACTION_LOGS_JOOMLA = (
            'SELECT '
            'a.id AS `ID log`, '
            'a.log_date AS `Date`, '
            'a.user_id AS `ID utilisateur`, '
            'u.username AS `Identifiant`, '
            'u.email AS `Email`, '
            'a.ip_address AS `Adresse IP`, '
            'a.extension AS `Extension`, '
            'a.message_language_key AS `Événement`, '
            'a.item_id AS `ID objet`, '
            'a.message AS `Message` '
            'FROM ' + prefixTableSource + 'action_logs a '
            'LEFT JOIN ' + prefixTableSource + 'users u ON u.id = a.user_id '
            'ORDER BY a.log_date DESC, a.id DESC ;'
        )

        try:
            dfActionLogs = pd.read_sql_query(REQUETE_ACTION_LOGS_JOOMLA, engine)
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored(
                '\nÉchec de l\'export complet du journal d\'actions Joomla : '
                + str(erreur),
                'red'
            ))
            fichierComptes.write(
                '-- ÉCHEC : export complet action_logs Joomla ('
                + str(erreur)
                + ')\n\n'
            )
        else:
            print(colored(
                '\n'
                + str(dfActionLogs.shape[0])
                + ' événement(s) du journal d\'actions Joomla',
                'cyan'
            ))
            print(tab(
                dfActionLogs.head(10),
                headers='keys',
                tablefmt='psql',
                showindex=False
            ))

            fichierComptes.write(
                '-- EXPORT FORENSIQUE COMPLET DU JOURNAL D\'ACTIONS JOOMLA\n'
            )
            fichierComptes.write(REQUETE_ACTION_LOGS_JOOMLA + '\n\n')

            feuillesComptesJoomla['ActionLogs'] = dfActionLogs
            rapportSection('JOURNAL ACTION_LOGS - SYNTHÈSE')
            rapportLigne("Nombre total d'événements exportés dans Excel : " + str(dfActionLogs.shape[0]))
            if dfActionLogs.shape[0] > 0:
                rapportLigne('Entrée la plus récente : ' + str(dfActionLogs.iloc[0]['Date']))
                rapportLigne('Entrée la plus ancienne : ' + str(dfActionLogs.iloc[-1]['Date']))
            rapportLigne('Contenu intégral : Audit Comptes NonBloqués Joo.xlsx / onglet ActionLogs')

        REQUETE_ACTION_LOGS_SENSIBLES_JOOMLA = (
            'SELECT '
            'a.id AS `ID log`, '
            'a.log_date AS `Date`, '
            'a.user_id AS `ID utilisateur`, '
            'u.username AS `Identifiant`, '
            'a.ip_address AS `Adresse IP`, '
            'a.extension AS `Extension`, '
            'a.message_language_key AS `Événement`, '
            'a.item_id AS `ID objet`, '
            'a.message AS `Message` '
            'FROM ' + prefixTableSource + 'action_logs a '
            'LEFT JOIN ' + prefixTableSource + 'users u ON u.id = a.user_id '
            'WHERE '
            'LOWER(COALESCE(a.extension, \'\')) REGEXP '
            '\'menu|module|extension|plugin|template\' '
            'OR LOWER(COALESCE(a.message_language_key, \'\')) REGEXP '
            '\'menu|module|extension|plugin|template|user_(added|deleted|updated)|content_(added|deleted|updated)\' '
            'OR LOWER(COALESCE(a.message, \'\')) REGEXP '
            '\'menu|module|extension|plugin|template\' '
            'ORDER BY a.log_date DESC, a.id DESC ;'
        )

        try:
            dfActionLogsSensibles = pd.read_sql_query(
                REQUETE_ACTION_LOGS_SENSIBLES_JOOMLA,
                engine
            )
        except Exception as erreur:
            erreursAnalyse.append(type(erreur).__name__)
            print(colored(
                '\nÉchec de l\'audit ciblé des actions sensibles Joomla : '
                + str(erreur),
                'red'
            ))
        else:
            print(colored(
                '\n'
                + str(dfActionLogsSensibles.shape[0])
                + ' événement(s) d\'actions Joomla potentiellement sensibles',
                'cyan'
            ))

            feuillesComptesJoomla['ActionsSensibles'] = dfActionLogsSensibles
            rapportSection('ACTIONS SENSIBLES EXTRAITES DE ACTION_LOGS')
            rapportLigne('Événement(s) ciblé(s) : ' + str(dfActionLogsSensibles.shape[0]))
            for _, ligneRapport in dfActionLogsSensibles.head(200).iterrows():
                rapportLigne('  - ' + tronquerValeur(dict(ligneRapport)))

        fichierComptes.close()
        print(colored('\nRequêtes d\'audit des comptes exportées : ' + str(cheminRequetesComptes), 'green'))

        # EXPORT EXCEL MULTI-ONGLETS DES MÊMES RÉSULTATS, POUR CONSULTATION SANS REPASSER PAR LA BASE
        if feuillesComptesJoomla:
            cheminExcelComptes = cheminRacinePiratage / 'Audit Comptes NonBloqués Joo.xlsx'
            exporterExcelMisEnForme(cheminExcelComptes, feuillesComptesJoomla)
            print(colored('Classeur Excel d\'audit des comptes exporté : ' + str(cheminExcelComptes), 'green'))

        # CLASSEUR EXCEL SÉPARÉ POUR LES ONGLETS FORENSIQUES APPROFONDIS (VOIR feuillesAnalyseJoomla PLUS HAUT)
        # LE DICT N'EST JAMAIS VIDE (Indices Forensic Y EST TOUJOURS AJOUTÉ), DONC ON VÉRIFIE QU'AU MOINS UN ONGLET A DES LIGNES RÉELLES
        if any(not df.empty for df in feuillesAnalyseJoomla.values()):
            cheminExcelAnalyse = cheminRacinePiratage / 'Audit Comptes Analyse Joo.xlsx'
            exporterExcelMisEnForme(cheminExcelAnalyse, feuillesAnalyseJoomla)
            print(colored('Classeur Excel d\'analyse forensique exporté : ' + str(cheminExcelAnalyse), 'green'))
        else:
            print(colored('Aucun indice forensique à exporter : classeur Analyse non créé.', 'green'))

        rapportSection('RÉSUMÉ FINAL')
        rapportLigne('Préfixe Joomla utilisé : ' + str(prefixTableSource))
        rapportLigne('Requêtes de correction ciblées proposées : ' + str(compteurRequetesCorrection))
        rapportLigne('Objets SQL suspects : ' + str(nombreObjetsSuspects))
        rapportLigne('Fichier SQL corrections : ' + (str(cheminRequetesCorrection) if cheminRequetesCorrection.exists() else 'non généré'))
        rapportLigne('Fichier blocage tables : ' + str(cheminBlocageTables))
        rapportLigne('Fichier audit objets SQL : ' + str(cheminAuditObjetsSql))
        rapportLigne('Fichier audit comptes SQL : ' + str(cheminRequetesComptes))
        rapportLigne('Classeur Excel principal : ' + str(cheminRacinePiratage / 'Audit Comptes NonBloqués Joo.xlsx'))
        rapportLigne('Classeur Excel analyse forensique : ' + str(cheminRacinePiratage / 'Audit Comptes Analyse Joo.xlsx') + ' (onglets ComptesPrivForensic, SessionsPrivilégiées, UserKeys, ApiTokens, Indices Forensic)')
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
