# Modèle anonymisé : copier ce fichier puis retirer le suffixe _Modele du nom.
# Renseigner les chemins et accès de votre environnement avant utilisation.
# La configuration active *_Config.py est ignorée par Git.

# Chemin absolu, ou relatif au dossier contenant ce fichier.
ZONE_FANTOME = 'C:\\Analyses\\_Zone fantôme'

# Chemins relatifs à ZONE_FANTOME : à assembler avec cette zone dans le moteur.
REPERTOIRE_SITE_PIRATE = '_Site Joomla à analyser'
REPERTOIRE_BLANCHIS = '_Fichiers blanchis'

# Référence Joomla saine : chemin relatif à ZONE_FANTOME.
REPERTOIRE_SITE_SAIN = '_Référence Joomla'

# Domaine du site sans protocole ni chemin, à renseigner.
# Le chemin serveur prévu est sites/<DOMAINE_SITE>.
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
BDD_TABLES_CHAMPS_SENSIBLES = {'menu': ['link', 'params'], 'modules': ['params', 'content'], 'extensions': ['manifest_cache', 'params'], 'template_styles': ['params'], 'usergroups': ['title'], 'viewlevels': ['rules'], 'fields': ['params', 'fieldparams'], 'fields_groups': ['params'], 'workflow_transitions': ['options'], 'update_sites': ['extra_query'], 'categories': ['params']}
BDD_MOTIFS_CHAMPS_SENSIBLES = ['<script']
BDD_TABLES_FIGEES_TOTALEMENT = {'menu', 'modules', 'extensions', 'template_styles', 'usergroups', 'viewlevels', 'fields', 'fields_groups', 'workflow_transitions', 'update_sites', 'categories', 'action_log_config', 'action_logs_extensions', 'akeebabackup_profiles', 'banner_clients', 'banner_tracks', 'banners', 'content_types', 'fabrik_formgroup', 'fabrik_forms', 'fabrik_groups', 'fabrik_joins', 'fabrik_jsactions', 'fabrik_validations', 'fabrik_visualizations', 'fields_categories', 'kunena_aliases', 'kunena_configuration', 'kunena_version', 'languages', 'mail_templates', 'menu_types', 'messages_cfg', 'modules_menu', 'overrider', 'schemas', 'sppagebuilder_colors', 'sppagebuilder_fonts', 'sppagebuilder_image_shapes', 'sppagebuilder_integrations', 'sppagebuilder_languages', 'sppagebuilder_presets', 'sppagebuilder_typography', 'template_overrides', 'update_sites_extensions', 'wf_profiles', 'workflow_stages', 'workflows'}
BDD_TABLES_FIGEES_INSERTION = {'fabrik_lists', 'kunena_categories'}
BDD_TABLES_FIGEES_ECRITURE = set()
BDD_TABLES_FIGEES_SUPPRESSION = {'fabrik_lists', 'kunena_categories'}
BDD_TABLES_FIGEES_TOTALEMENT_EXTRA = set()
BDD_TABLES_FIGEES_INSERTION_EXTRA = set()
BDD_TABLES_FIGEES_ECRITURE_EXTRA = set()
BDD_TABLES_FIGEES_SUPPRESSION_EXTRA = set()
BDD_COLONNES_CONFIGURATION_SENSIBLES = {'params', 'attribs'}
BDD_TABLES_EXCLUES = {'fabrik_elements'}
BDD_GROUPES_ADMIN = {'Gestionnaire', 'Super Utilisateurs', 'Super Utilisateur', 'SuperUtilisateurs', 'SuperUtilisateur', 'Super-Utilisateurs', 'Super-Utilisateur', 'Super Users', 'Super User', 'SuperUsers', 'SuperUser', 'Super-Users', 'Super-User'}

