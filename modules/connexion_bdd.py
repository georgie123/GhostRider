"""Préparation commune des analyses, sans réglages de site ni écriture SQL."""
import re
from pathlib import Path
from types import SimpleNamespace


def ResoudreRepertoire(valeur, base):
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError('Un chemin de configuration est vide ou non textuel.')
    chemin = Path(valeur).expanduser()
    return (chemin if chemin.is_absolute() else base / chemin).resolve()


def CheminAnalyse(configuration):
    travail = ResoudreRepertoire(configuration.ZONE_FANTOME, Path(configuration.__file__).resolve().parent)
    site = ResoudreRepertoire(configuration.REPERTOIRE_SITE_PIRATE, travail)
    return travail / (site.name + ' - Diagnostics')


def ValiderConfiguration(configuration, cms):
    """Vérifier les valeurs, destinations et règles sans créer de fichiers."""
    for nom in ('BDD_HOTE', 'BDD_UTILISATEUR', 'BDD_NOM'):
        valeur = getattr(configuration, nom, None)
        if not isinstance(valeur, str) or not valeur.strip():
            raise ValueError(nom + ' est à renseigner dans ' + Path(configuration.__file__).name + '.')
    if not isinstance(configuration.BDD_MOT_DE_PASSE, str):
        raise ValueError('BDD_MOT_DE_PASSE doit être une chaîne (éventuellement vide).')
    if type(configuration.BDD_PORT) is not int or not 1 <= configuration.BDD_PORT <= 65535:
        raise ValueError('BDD_PORT doit être un entier compris entre 1 et 65535.')
    if not re.fullmatch(r'[A-Za-z0-9_]+', configuration.BDD_NOM):
        raise ValueError('BDD_NOM doit contenir uniquement lettres, chiffres et underscores.')
    if not isinstance(configuration.BDD_PREFIXE_TABLES, str) or not re.fullmatch(r'[A-Za-z0-9_]*', configuration.BDD_PREFIXE_TABLES):
        raise ValueError('BDD_PREFIXE_TABLES doit être un préfixe SQL valide, éventuellement vide.')
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', configuration.DOMAINE_SITE):
        raise ValueError('DOMAINE_SITE doit contenir un domaine sans protocole, chemin ni espace.')
    if not isinstance(configuration.DOMAINES_SCRIPTS_AUTORISES, (tuple, list, set)):
        raise ValueError('DOMAINES_SCRIPTS_AUTORISES doit être une liste, un tuple ou un ensemble de domaines.')
    for domaine in configuration.DOMAINES_SCRIPTS_AUTORISES:
        if not isinstance(domaine, str) or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', domaine):
            raise ValueError('Un domaine de DOMAINES_SCRIPTS_AUTORISES est invalide.')
    for nom in ('BDD_LONGUEUR_MAX_VALEUR_AFFICHEE', 'BDD_INACTIVITE_MOIS', 'BDD_LIMITE_JOURNAUX', 'BDD_LIMITE_JETONS', 'BDD_DELAI_CONNEXION'):
        if type(getattr(configuration, nom)) is not int or getattr(configuration, nom) <= 0:
            raise ValueError(nom + ' doit être un entier strictement positif.')
    if type(configuration.BDD_LIMITER_AU_PREFIXE) is not bool:
        raise ValueError('BDD_LIMITER_AU_PREFIXE doit être un booléen.')
    for famille in ('', '_EXTRA'):
        noms = ['BDD_TABLES_FIGEES_' + niveau + famille for niveau in ('TOTALEMENT', 'INSERTION', 'ECRITURE', 'SUPPRESSION')]
        ensembles = []
        for nom in noms:
            ensemble = getattr(configuration, nom)
            if not isinstance(ensemble, (set, frozenset)):
                raise ValueError(nom + ' doit être un ensemble de noms de tables.')
            ensembles.append(ensemble)
        if ensembles[0] & (ensembles[1] | ensembles[2] | ensembles[3]):
            raise ValueError('Conflit entre blocage total et partiel dans les règles BDD' + famille + '.')
        for table in set().union(*ensembles):
            if not isinstance(table, str) or not re.fullmatch(r'[A-Za-z0-9_]+', table):
                raise ValueError('Un nom de table de blocage est invalide.')
    if not isinstance(configuration.BDD_TABLES_CHAMPS_SENSIBLES, dict):
        raise ValueError('BDD_TABLES_CHAMPS_SENSIBLES doit être un dictionnaire.')
    for table, colonnes in configuration.BDD_TABLES_CHAMPS_SENSIBLES.items():
        if not isinstance(colonnes, (list, tuple, set)):
            raise ValueError('Les colonnes de BDD_TABLES_CHAMPS_SENSIBLES doivent former une liste.')
        for identifiant in (table, *colonnes):
            if not isinstance(identifiant, str) or not re.fullmatch(r'[A-Za-z0-9_]+', identifiant):
                raise ValueError('Une table ou colonne de BDD_TABLES_CHAMPS_SENSIBLES est invalide.')
    for nom in ('BDD_TABLES_EXCLUES', 'BDD_COLONNES_CONFIGURATION_SENSIBLES'):
        valeurs = getattr(configuration, nom)
        if not isinstance(valeurs, (set, frozenset, list, tuple)) or not all(isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9_]+', v) for v in valeurs):
            raise ValueError(nom + ' doit contenir une collection de noms SQL valides.')
    if not isinstance(configuration.BDD_MOTIFS_CHAMPS_SENSIBLES, (list, tuple)) or not all(isinstance(m, str) for m in configuration.BDD_MOTIFS_CHAMPS_SENSIBLES):
        raise ValueError('BDD_MOTIFS_CHAMPS_SENSIBLES doit contenir une liste de fragments textuels.')
    travail = ResoudreRepertoire(configuration.ZONE_FANTOME, Path(configuration.__file__).resolve().parent)
    if not travail.is_dir():
        raise ValueError('ZONE_FANTOME introuvable : ' + str(travail))
    sortie = CheminAnalyse(configuration)
    if (sortie.is_symlink() or getattr(sortie, 'is_junction', lambda: False)()
            or sortie.resolve().parent != travail
            or (sortie.exists() and not sortie.is_dir())):
        raise ValueError('Répertoire de sortie BDD non valide.')
    for nom in ('REPERTOIRE_SITE_PIRATE', 'REPERTOIRE_SITE_SAIN', 'REPERTOIRE_BLANCHIS'):
        if nom != 'REPERTOIRE_SITE_PIRATE' and not getattr(configuration, nom, ''):
            continue
        entree = ResoudreRepertoire(getattr(configuration, nom), travail)
        if entree.is_relative_to(sortie.resolve()) or sortie.resolve().is_relative_to(entree):
            raise ValueError('La sortie BDD et les répertoires configurés doivent être distincts et non imbriqués.')
    # Les entrées locales et la référence saine ne sont pas requises en mode BDD.
    if cms == 'joomla' and (not isinstance(configuration.BDD_GROUPES_ADMIN, (set, list, tuple))
                            or not all(isinstance(n, str) and n.strip() for n in configuration.BDD_GROUPES_ADMIN)):
        raise ValueError('BDD_GROUPES_ADMIN doit contenir des noms de groupes.')
    if cms == 'owncloud' and (not isinstance(configuration.BDD_GROUPE_ADMIN, str) or not configuration.BDD_GROUPE_ADMIN.strip()):
        raise ValueError('BDD_GROUPE_ADMIN doit être un nom de groupe renseigné.')


def PreparerAnalyse(configuration, cms):
    """Tester la connexion et le schéma du CMS avant de toucher aux sorties."""
    ValiderConfiguration(configuration, cms)
    try:
        from sqlalchemy import create_engine, text
        from sqlalchemy.engine import URL
        import MySQLdb  # noqa: F401 : contrôle du pilote avant tout nettoyage.
    except ImportError:
        raise ValueError('Dépendances BDD manquantes : SQLAlchemy et mysqlclient sont nécessaires.') from None
    moteur = None
    try:
        url = URL.create('mysql+mysqldb', username=configuration.BDD_UTILISATEUR,
                         password=configuration.BDD_MOT_DE_PASSE, host=configuration.BDD_HOTE,
                         port=configuration.BDD_PORT, database=configuration.BDD_NOM)
        moteur = create_engine(url, connect_args={'connect_timeout': configuration.BDD_DELAI_CONNEXION}, hide_parameters=True)
        with moteur.connect() as connexion:
            connexion.execute(text('SELECT 1')).scalar()
            # Chaque outil utilise sa table users ; refuser un schéma manifestement erroné.
            existe = connexion.execute(text('SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :base AND TABLE_NAME = :table'),
                                       {'base': configuration.BDD_NOM, 'table': configuration.BDD_PREFIXE_TABLES + 'users'}).scalar()
            if not existe:
                raise ValueError('La table users correspondant au préfixe configuré est absente de la base.')
    except ValueError:
        if moteur is not None:
            moteur.dispose()
        raise
    except Exception:
        if moteur is not None:
            moteur.dispose()
        # Une erreur du pilote peut contenir des informations d'authentification.
        raise ValueError('Connexion BDD impossible : vérifier les accès, la base, le port et les droits. Aucune sortie précédente n’a été supprimée.') from None
    return SimpleNamespace(domainSource=configuration.DOMAINE_SITE, hostSource=configuration.BDD_HOTE,
                           portDbSource=configuration.BDD_PORT, userDbSource=configuration.BDD_UTILISATEUR,
                           nameDbSource=configuration.BDD_NOM, pwdDbSource=configuration.BDD_MOT_DE_PASSE,
                           prefixTableSource=configuration.BDD_PREFIXE_TABLES, moteur=moteur)


def AssemblageColonnes(structure, configuration):
    resultat = []
    prefixe = configuration.BDD_PREFIXE_TABLES
    for table, colonne in zip(structure['TABLE_NAME'], structure['COLUMN_NAME']):
        if configuration.BDD_LIMITER_AU_PREFIXE and not table.startswith(prefixe):
            continue
        suffixe = table[len(prefixe):] if table.startswith(prefixe) else table
        if suffixe not in configuration.BDD_TABLES_EXCLUES:
            resultat.append((table, colonne))
    return resultat
