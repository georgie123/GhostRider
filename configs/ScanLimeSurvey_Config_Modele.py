# Modèle anonymisé : copier ce fichier puis retirer le suffixe _Modele du nom.
# Renseigner les chemins et accès de votre environnement avant utilisation.
# La configuration active *_Config.py est ignorée par Git.

# Chemin absolu, ou relatif au dossier contenant ce fichier.
ZONE_FANTOME = 'C:\\Analyses\\_Zone fantôme'

# Chemins relatifs à ZONE_FANTOME, à adapter au site à analyser.
REPERTOIRE_SITE_PIRATE = '_Site LimeSurvey à analyser'
REPERTOIRE_BLANCHIS = '_Fichiers blanchis'

# Racine de la référence LimeSurvey décompressée, relative à ZONE_FANTOME.
REPERTOIRE_SITE_SAIN = '_Référence LimeSurvey'

# Domaine sans protocole ni chemin, à renseigner. Chemin serveur : sites/<DOMAINE_SITE>.
DOMAINE_SITE = 'example.org'


# =============================================================================
# ACCÈS BDD — à renseigner avant une analyse BDD ; inutilisés par le scan de fichiers.
# Le mot de passe reste ici, dans la configuration unique de cet outil.
# Ne pas publier ce fichier une fois les accès réels renseignés.
# =============================================================================
BDD_HOTE = ''
BDD_PORT = 3306
BDD_UTILISATEUR = ''
BDD_NOM = ''
BDD_MOT_DE_PASSE = ''
BDD_PREFIXE_TABLES = ''
BDD_DELAI_CONNEXION = 10

# Scripts externes légitimes (qualification HTML utilisée par Joomla).
DOMAINES_SCRIPTS_AUTORISES = ()

# Même couverture que l'ancien analyseur : toute la base par défaut.
# True limite l'analyse générique aux tables portant BDD_PREFIXE_TABLES.
BDD_LIMITER_AU_PREFIXE = False
BDD_INACTIVITE_MOIS = 12
BDD_LIMITE_JOURNAUX = 1000
BDD_LIMITE_JETONS = 5000
BDD_LONGUEUR_MAX_VALEUR_AFFICHEE = 300

# =============================================================================
# RÈGLES BDD DU CMS — conservées depuis les analyseurs et règles d'origine.
# Tables sans préfixe ; les tables EXTRA gardent leur nom complet, sans préfixe CMS.
# Un blocage TOTAL ne doit pas aussi figurer dans une liste partielle de sa famille.
# Ces blocages génèrent seulement des propositions SQL, jamais exécutées par Python.
# =============================================================================
BDD_TABLES_CHAMPS_SENSIBLES = {
    'users': ['users_name', 'email'],
    'permissions': ['entity', 'permission'],
    'user_groups': ['name'],
}
BDD_MOTIFS_CHAMPS_SENSIBLES = ['<script', '<?php', 'javascript:']
BDD_TABLES_FIGEES_TOTALEMENT = {
    'settings_global',
    'plugins',
    'templates', 'question_themes',
    'boxes',
}
BDD_TABLES_FIGEES_INSERTION = set()
BDD_TABLES_FIGEES_ECRITURE = set()
BDD_TABLES_FIGEES_SUPPRESSION = set()
BDD_TABLES_FIGEES_TOTALEMENT_EXTRA = set()
BDD_TABLES_FIGEES_INSERTION_EXTRA = set()
BDD_TABLES_FIGEES_ECRITURE_EXTRA = set()
BDD_TABLES_FIGEES_SUPPRESSION_EXTRA = set()
BDD_COLONNES_CONFIGURATION_SENSIBLES = {'attributes', 'attributedescriptions', 'permissions', 'value', 'options', 'params', 'settings'}
BDD_TABLES_EXCLUES = set()
