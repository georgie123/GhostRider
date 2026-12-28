import re

# MOTIFS SOUVENT PRÉSENTS DANS DES WEBSHELLS OU BACKDOORS PHP (SIGNAL FORT : QUASI JAMAIS UN FAUX POSITIF DANS DU CODE JOOMLA PROPRE)
# TOUS LES APPELS DE FONCTION SONT ANCRÉS PAR \b ET PRÉCÉDÉS D'UN LOOKBEHIND EXCLUANT '.', '>' ET ':' POUR NE PAS MATCHER
# UN APPEL DE MÉTHODE/STATIQUE LÉGITIME (EX. Php::Eval(, FabrikWorker::clearEval(), $this->getFileSystem()) NI UNE SOUS-CHAÎNE
# DE MOT (EX. "filesystem" DANS "getFileSystem"). CONFIRMÉ SUR UN VRAI RAPPORT : SUPPRIME ~79% DES FAUX POSITIFS SUR eval,
# ~96% SUR system, SANS PERDRE UN SEUL VRAI CAS DE BACKDOOR CONNU (eval("?>".$decoded), eval(base64_decode(...)), ETC.)
# LES 3 MOTIFS SUIVANTS CIBLENT DES TECHNIQUES CLASSIQUES VIA .htaccess : ENREGISTRER UNE EXTENSION NON-PHP (IMAGE, TXT...)
# COMME EXÉCUTABLE PHP (AddType/AddHandler - EXCLUT EXPLICITEMENT LA DÉCLARATION LÉGITIME DE VERSION PHP SUR .php/.phtml/.phar,
# COURANTE CHEZ LES HÉBERGEURS MUTUALISÉS), ET L'INJECTION DE CODE VIA auto_prepend_file/auto_append_file (PERSISTANCE)
# base64_decode/gzinflate/gzuncompress/str_rot13 SEULS ONT ÉTÉ RETIRÉS : CONFIRMÉ SUR UN VRAI FICHIER JOOMLA CORE
# (administrator/components/com_templates/src/Model/TemplateModel.php) QUE base64_decode SEUL EST UN USAGE LÉGITIME COURANT
# (DÉCODAGE DE CHEMIN DE FICHIER DANS L'ÉDITEUR DE TEMPLATES, ENCODAGE JSON, DATA URI...). UNE VRAIE BACKDOOR NE SE CONTENTE
# JAMAIS DE DÉCODER : ELLE DÉCODE PUIS EXÉCUTE IMMÉDIATEMENT - D'OÙ LE MOTIF COMBINÉ CI-DESSOUS, BEAUCOUP PLUS FIABLE
# (eval(base64_decode(...)), eval(gzinflate(base64_decode(...))), assert(str_rot13(...)), system(base64_decode(...)), ETC.)
# get_current_user() A ÉTÉ RETIRÉ ÉGALEMENT : CONFIRMÉ SUR LE MÊME FICHIER, USAGE LÉGITIME JUSTE AVANT UN chown() POUR
# RESTAURER LE PROPRIÉTAIRE D'UN FICHIER ÉCRIT PAR JOOMLA - SIGNAL TROP FAIBLE POUR DISTINGUER RECONNAISSANCE MALVEILLANTE
# ET GESTION DE PERMISSIONS LÉGITIME
# 'wper.php' : NOM DE FICHIER TROUVÉ EXPLICITEMENT AUTORISÉ (Allow from all) DANS UN .htaccess MALVEILLANT RÉEL, AUX CÔTÉS
# DE wp-loiin.php/wp-crrm.php/wp-haader.php/wp-conffg.php (DÉJÀ COUVERTS PAR wp-[a-z]+\.php CI-DESSOUS) : MÊME SIGNAL FORT
# (NOM DE WEBSHELL EXPLICITEMENT PROTÉGÉ PAR L'ATTAQUANT), MAIS ASSEZ RARE POUR NE PAS RISQUER DE FAUX POSITIF, CONTRAIREMENT
# AUX AUTRES NOMS TROUVÉS DANS LE MÊME .htaccess (lock.php, temp.php, about.php, radio.php, content.php - TROP GÉNÉRIQUES,
# VOLONTAIREMENT NON AJOUTÉS ICI)
# assert\s*\( A ÉTÉ RESTREINT À UN PREMIER ARGUMENT CHAÎNE (assert('...')) : C'EST LA SEULE FORME DANGEREUSE (PHP < 8
# ÉVALUE LA CHAÎNE COMME DU CODE, ÉQUIVALENT À eval) - assert($expression_booleenne) EST LA FORME MODERNE, SÛRE ET TRÈS
# COURANTE EN PROGRAMMATION DÉFENSIVE DANS LES BIBLIOTHÈQUES TIERCES (CONFIRMÉ SUR UN VRAI FICHIER VENDOR, scssphp/
# Compiler.php : 40 APPELS assert($condition), TOUS LÉGITIMES, ZÉRO FORME CHAÎNE). LA FORME COMBINÉE assert(base64_decode(
# ...)) CI-DESSOUS RESTE INCHANGÉE ET CONTINUE DE CAPTER LE VRAI CAS DANGEREUX (assert(str_rot13(...)), ETC.)
# system() EST RECHERCHÉ EN MINUSCULE UNIQUEMENT (?-i:\bsystem) MAIS AVEC ESPACES ET COMMENTAIRES PHP AUTORISÉS AVANT LA
# PARENTHÈSE, COMME LES AUTRES MOTIFS : CELA COUVRE system(...), system (...) ET system/**/(...) TOUT EN ÉCARTANT LA PROSE
# ANGLAISE "Operating System (reported by PHP)" (GABARIT D'ERREUR AKEEBA), QUI ÉCRIT "System" AVEC UNE MAJUSCULE.
# UNE VERSION ANTÉRIEURE INTERDISAIT L'ESPACE AU LIEU DE S'APPUYER SUR LA CASSE : ELLE LAISSAIT PASSER system ($_GET['cmd']);
# AVEC UN VRAI ESPACE, POURTANT DU PHP PARFAITEMENT VALIDE - ANGLE MORT CONFIRMÉ PAR TEST PUIS CORRIGÉ
# \bFilesMan\b : FRONTIÈRE DE MOT AJOUTÉE DES DEUX CÔTÉS (LE MOTIF NON ANCRÉ MATCHAIT "FilesMan" EN SOUS-CHAÎNE DE
# "showImgFilesManageProfile", UNE OPTION DE CONFIGURATION KUNENA LÉGITIME - CONFIRMÉ SUR UN VRAI RAPPORT, 6 OCCURRENCES
# DANS DIFFÉRENTS FICHIERS KUNENA). LE VRAI NOM DE WEBSHELL "FilesMan" N'EST JAMAIS COLLÉ À D'AUTRES LETTRES DE PART ET
# D'AUTRE (EX. filesman.php, "FilesMan v2.0"), LA FRONTIÈRE DE MOT NE PERD DONC AUCUNE DÉTECTION RÉELLE CONNUE
# LOOKBEHIND (?<!function ) AJOUTÉ SUR CES 9 MOTIFS : UNE DÉFINITION DE MÉTHODE/FONCTION PORTANT LE MÊME NOM QU'UNE
# FONCTION DANGEREUSE (EX. "public function exec($columns)" DANS UN CONSTRUCTEUR DE REQUÊTE SQL FLUENT COMME Akeeba
# Query\Base.php) N'EST PAS UN APPEL DANGEREUX - CONFIRMÉ SUR UN VRAI CAS RÉEL. LES FORMES COMBINÉES (base64_decode
# IMBRIQUÉ) ET LES AUTRES MOTIFS RESTENT INCHANGÉS, CE LOOKBEHIND NE PROTÈGE QUE LA LIGNE DE DÉFINITION ELLE-MÊME
# $GLOBALS EST DÉSORMAIS SENSIBLE À LA CASSE (?-i:...) MALGRÉ re.IGNORECASE APPLIQUÉ GLOBALEMENT AUX AUTRES MOTIFS :
# PHP DISTINGUE $GLOBALS (SUPERGLOBAL) DE $globals (VARIABLE LOCALE ORDINAIRE, TRÈS COURANTE, EX. ParseIni.php D'AKEEBA
# ENGINE) - CONFIRMÉ SUR UN VRAI FAUX POSITIF (LE MOTIF MATCHAIT $globals[$key] SANS RAPPORT AVEC LE SUPERGLOBAL)
# 'PHPkoru' : SIGNATURE D'AUTO-IDENTIFICATION DE L'OBFUSCATEUR PHP EN LIGNE phpkoru.com, TROUVÉE DANS UN BLOC
# [PHPkoru_Info]...[/PHPkoru_Info] ENCADRANT LA CHARGE UTILE RÉELLE DANS [PHPkoru_Code]...[/PHPkoru_Code] (CAS RÉEL
# CONFIRMÉ : BACKDOOR gxPVmKZ.php DE 1,2 Mo). CET OUTIL SERT LÉGITIMEMENT À PROTÉGER DU CODE COMMERCIAL, MAIS SA
# PRÉSENCE SUR UN SITE JOOMLA COMPROMIS EST UN SIGNAL QUASI CERTAIN D'UN WEBSHELL DÉLIBÉRÉMENT OBFUSQUÉ POUR ÉCHAPPER
# AUX SCANNERS - MÊME CATÉGORIE QUE FilesMan/c99shell/r57shell/wso shell CI-DESSUS
# CAS RÉEL CONFIRMÉ (xSXFzLuk.php) : eval/****/( CONTOURNAIT TOUS LES MOTIFS DE FONCTION CI-DESSOUS - PHP STRIPPE LES COMMENTAIRES
# /* ... */ AVANT EXÉCUTION, DONC eval/****/( ÉQUIVAUT STRICTEMENT À eval(. SEPARATEUR_COMMENTAIRE_PHP TOLÈRE CE CONTOURNEMENT
# (ESPACE OU COMMENTAIRE, RÉPÉTÉS) ENTRE UN NOM DE FONCTION ET SA PARENTHÈSE, POUR TOUS LES MOTIFS DE FONCTION, system( COMPRIS
# UN SÉPARATEUR SANS L'ESPACE SEUL A EXISTÉ ICI : IL SERVAIT À EXCLURE "System (" EN PROSE ANGLAISE EN INTERDISANT
# L'ESPACE AVANT LA PARENTHÈSE, MAIS CETTE RESTRICTION CRÉAIT UN ANGLE MORT RÉEL (system ($_GET['cmd']); AVEC UN VRAI ESPACE EST
# DU PHP VALIDE ET N'ÉTAIT DÉTECTÉ NULLE PART). LA SENSIBILITÉ À LA CASSE (?-i:\bsystem) SUFFIT SEULE À ÉCARTER LA PROSE ANGLAISE,
# QUI ÉCRIT "System" AVEC UNE MAJUSCULE - VÉRIFIÉ PAR TEST SUR LES TROIS CAS (SANS ESPACE, AVEC ESPACE, PROSE)
# LE LOOKAHEAD TEMPÉRÉ (?!\*/) BORNE CHAQUE COMMENTAIRE SUR SON PROPRE */ : SANS LUI, UN */ D'UN COMMENTAIRE PLUS LOIN DANS LE CODE
# POURRAIT SERVIR À PONTER ABUSIVEMENT AU-DESSUS DE CODE NON COMMENTÉ ENTRE DEUX COMMENTAIRES DISTINCTS (TESTÉ ET ÉCARTÉ)
# 2 MOTIFS FUSIONNÉS DEPUIS UNE AUTRE CONVERSATION AYANT TRAITÉ LE MÊME xSXFzLuk.php EN PARALLÈLE, RECONSTRUITS AVEC LE SÉPARATEUR
# TEMPÉRÉ CI-DESSUS (LEUR VERSION D'ORIGINE UTILISAIT (?:\s|/\*.*?\*/)*, SUJETTE AU MÊME PONTAGE ABUSIF QUE CI-DESSUS) :
# file_get_contents|fopen|curl_exec|fsockopen(...decodeur(...)) CIBLE LA RÉCUPÉRATION D'UNE CHARGE UTILE DISTANTE DONT L'URL EST
# ENCODÉE, INDÉPENDAMMENT DE CE QUI EST FAIT DU RÉSULTAT ENSUITE (CAS RÉEL : file_get_contents(str_rot13(url)) DANS xSXFzLuk.php)
# 'GIF89;a' (AVEC POINT-VIRGULE, PAS LE VRAI EN-TÊTE GIF89a) : SIGNATURE STYLISTIQUE RENCONTRÉE DANS xSXFzLuk.php EN COMMENTAIRE
# HTML EN DÉBUT DE FICHIER - UN SEUL ÉCHANTILLON CONFIRMÉ POUR L'INSTANT, À SURVEILLER SI RETROUVÉ AILLEURS
SEPARATEUR_COMMENTAIRE_PHP = r'(?:\s|/\*(?:(?!\*/)[\s\S])*\*/)*'

# 5 TECHNIQUES SUPPLÉMENTAIRES AJOUTÉES SUITE À UNE REVUE DE COUVERTURE, ZÉRO FAUX POSITIF CONFIRMÉ SUR 47 FICHIERS
# LÉGITIMES DÉJÀ VALIDÉS DANS CE PROJET (Base.php, ParseIni.php, Fabrik JS, AWS SDK, Kunena, SP Page Builder, getID3...) :
# 1. LFI/RFI PAR include/require SUR UN SUPERGLOBAL DIRECT (include($_GET['page'])) : AUSSI DANGEREUX QU'eval(), RIEN
#    NE LE DÉTECTAIT JUSQU'ICI. RESTREINT À L'ARGUMENT DIRECT (PAS DE CONCATÉNATION TOLÉRÉE, EX. "lang/".$_GET['x'].".php"
#    RESTE IGNORÉ) POUR NE PAS SIGNALER LA SÉLECTION DE FICHIER PAR CONCATÉNATION, COURANTE ET SOUVENT LÉGITIME
# 2. assert() AVEC UN SUPERGLOBAL DIRECT EN ARGUMENT (assert($_POST['x'])) : LE MOTIF EXISTANT NE COUVRAIT QUE LA FORME
#    CHAÎNE LITTÉRALE (assert('...')), PAS CETTE FORME TOUT AUSSI DANGEREUSE SUR PHP < 8
# 3. move_uploaded_file() DONT UN ARGUMENT EST UN SUPERGLOBAL (SIGNE D'UNE DESTINATION CONTRÔLÉE PAR L'ATTAQUANT, PAS
#    move_uploaded_file() SEUL QUI EST TRÈS COURANT ET LÉGITIME - LA DESTINATION EST NORMALEMENT UN CHEMIN CALCULÉ CÔTÉ
#    SERVEUR, JAMAIS UNE VALEUR $_GET/$_POST/$_REQUEST/$_COOKIE BRUTE)
# 4. ini_set('disable_functions'/'open_basedir', ...) : TENTATIVE DE CONTOURNEMENT DES RESTRICTIONS D'HÉBERGEMENT.
#    disable_functions EST PHP_INI_SYSTEM (ini_set N'A TECHNIQUEMENT AUCUN EFFET DESSUS), MAIS LA SEULE PRÉSENCE DE CETTE
#    TENTATIVE EST UN SIGNAL QUASI CERTAIN D'INTENTION MALVEILLANTE, INDÉPENDAMMENT DE SON EFFICACITÉ RÉELLE
# 5. NOM DE FONCTION RECONSTRUIT PAR CONCATÉNATION DE COURTS FRAGMENTS ('ev'.'al') : CONTOURNE TOUTE RECHERCHE LITTÉRALE
#    DE eval/system/etc. DEUX FORMES : 5a (BACKDOORSSUSPECTS, SIGNAL FORT) LE RÉSULTAT EST IMMÉDIATEMENT INVOQUÉ SUR LA
#    MÊME LIGNE (('ev'.'al')($code)) - AUCUN CODE LÉGITIME NE CONSTRUIT ET APPELLE AINSI UN NOM DE FONCTION DYNAMIQUE.
#    5b (chainesSuspects, SIGNAL FAIBLE) LE RÉSULTAT EST SEULEMENT AFFECTÉ À UNE VARIABLE ($f = 'ev'.'al';), SANS PREUVE
#    D'INVOCATION IMMÉDIATE SUR LA MÊME LIGNE (LIMITE CONNUE : LA FORME "$f = ...; $f($code);" SUR DEUX INSTRUCTIONS
#    DISTINCTES N'EST DÉTECTÉE QUE PAR CETTE FORME FAIBLE, LE SCANNER ÉTANT LIGNE PAR LIGNE)
# FRAGMENTS LIMITÉS À 1-6 CARACTÈRES [A-Za-z_] : UN MOT LÉGITIME CONCATÉNÉ (EX. 'Bonjour'.'le monde') FAIT RAREMENT MOINS
# DE 6 CARACTÈRES PAR FRAGMENT ET CONTIENT SOUVENT DES CARACTÈRES HORS [A-Za-z_] (ESPACES, PONCTUATION), CE QUI ÉCARTE
# NATURELLEMENT LA PROSE NORMALE SANS LISTE D'EXCLUSION DÉDIÉE - CONFIRMÉ SUR LE MÊME CORPUS DE 47 FICHIERS
# 6. extract($_POST)/extract($_GET) AVEC UN SUPERGLOBAL DIRECT : INJECTE TOUTES LES CLÉS DU TABLEAU COMME VARIABLES PHP
#    DANS LE CONTEXTE COURANT, CLASSIQUE POUR CONTOURNER DES VÉRIFICATIONS DE VARIABLES QUI SUIVENT DANS LE CODE.
#    RESTREINT AU SUPERGLOBAL DIRECT (PAS extract($tableauControleCoteServeur), DÉCONSEILLÉ MAIS PARFOIS RENCONTRÉ EN
#    CODE LÉGITIME, NOTAMMENT ANCIEN)
# LIMITE RÉSIDUELLE ACCEPTÉE SUR system() (VOIR SON COMMENTAIRE PLUS HAUT) : UN APPEL VOLONTAIREMENT ÉCRIT "SYSTEM(...)"
# OU "System(...)" RESTERAIT VALIDE EN PHP (LES NOMS DE FONCTION Y SONT INSENSIBLES À LA CASSE) ET ÉCHAPPERAIT À CE MOTIF
# SPÉCIFIQUE - CAS TRÈS RARE EN PRATIQUE, STYLE D'ÉCRITURE QUASI INEXISTANT, ET LA FORME COMBINÉE AVEC UN DÉCODEUR
# (system(base64_decode(...)) ET SIMILAIRES) RESTE DE TOUTE FAÇON COUVERTE PAR LE MOTIF COMBINÉ, LUI INSENSIBLE À LA CASSE
# GESTIONNAIRE DE FICHIERS MALVEILLANT : UNE FONCTION DU SYSTÈME DE FICHIERS RECEVANT DIRECTEMENT UNE SUPERGLOBALE.
# LACUNE RÉELLE CONFIRMÉE ET COMBLÉE : UN WEBSHELL DE TYPE "FILE MANAGER" (FAMILLE INDONÉSIENNE TRÈS RÉPANDUE, TROUVÉ SUR
# CE PROJET SOUS LE NOM 66dbb0975findex.php) N'UTILISE NI eval, NI system, NI base64 - RIEN QUE DES FONCTIONS PHP
# ORDINAIRES (copy, unlink, rename, chmod, fopen, file_get_contents) PILOTÉES PAR $_GET/$_POST/$_FILES. IL PASSAIT DONC
# TOTALEMENT INAPERÇU : ZÉRO MOTIF DÉCLENCHÉ AVANT CET AJOUT. DU CODE LÉGITIME NE PASSE JAMAIS UNE SUPERGLOBALE BRUTE À
# CES FONCTIONS (LE CHEMIN EST TOUJOURS CALCULÉ ET VALIDÉ CÔTÉ SERVEUR) - ZÉRO FAUX POSITIF SUR LES 47 FICHIERS DE
# RÉFÉRENCE. LE SECOND MOTIF COUVRE LA DESTINATION EN 2e ARGUMENT : copy($source, $_POST['dest'])
backdoorsSuspects = [r'(?<![.>:])(?<!function )\beval' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )(?-i:\bsystem)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bexec' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bshell_exec' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bpassthru' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bproc_open' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bpopen' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])(?<!function )\bassert' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'[\'"]', r'(?<![.>:])(?<!function )\bcreate_function' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?<![.>:])\b(?:eval|assert|create_function|system|exec|shell_exec|passthru|proc_open|popen)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'(?:[\w:]+' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r')*(?:base64_decode|gzinflate|gzuncompress|str_rot13|gzdecode)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'\b(?:file_get_contents|fopen|curl_exec|fsockopen)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'(?:[\w:]+' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r')*(?:base64_decode|gzinflate|gzuncompress|str_rot13|gzdecode)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'preg_replace' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'[\'"][^\'"]*\/e[\'"]', r'\$_POST' + SEPARATEUR_COMMENTAIRE_PHP + r'\[[^\]]{0,40}\]' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'\$_GET' + SEPARATEUR_COMMENTAIRE_PHP + r'\[[^\]]{0,40}\]' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'\$_REQUEST' + SEPARATEUR_COMMENTAIRE_PHP + r'\[[^\]]{0,40}\]' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'(?-i:\$GLOBALS\s*\[)', r'\bFilesMan\b', r'c99shell', r'wso\s*shell', r'r57shell', r'phpspy', r'PHPkoru', r'GIF89;a', r'wper\.php', r'ini_set' + SEPARATEUR_COMMENTAIRE_PHP + r'\(\s*[\'"]memory_limit[\'"]\s*,\s*[\'"]-1[\'"]', r'goto\s+\w+\s*;', r'wp-[a-z]+\.php', r'wp-blog-header', r'WP_USE_THEMES', r'Add(?:Type|Handler)\s+application\/x-httpd-php\d*\s+["\']?\.(?!php(?:["\'\s]|$)|phtml(?:["\'\s]|$)|phar(?:["\'\s]|$))\w+', r'php_value\s+auto_prepend_file', r'php_value\s+auto_append_file', r'\b(?:include|include_once|require|require_once)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(?' + SEPARATEUR_COMMENTAIRE_PHP + r'\$_(?:GET|POST|REQUEST|COOKIE)' + SEPARATEUR_COMMENTAIRE_PHP + r'\[', r'(?<![.>:])(?<!function )\bassert' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'\$_(?:GET|POST|REQUEST|COOKIE)\b', r'\bmove_uploaded_file' + SEPARATEUR_COMMENTAIRE_PHP + r'\([^)]*\$_(?:GET|POST|REQUEST|COOKIE)\b', r'\bini_set' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'[\'"]disable_functions[\'"]', r'\bini_set' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'[\'"]open_basedir[\'"]', r'\bextract' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'\$_(?:GET|POST|REQUEST|COOKIE)\b', r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'(?:[\'"][A-Za-z_]{1,6}[\'"]' + SEPARATEUR_COMMENTAIRE_PHP + r'\.' + SEPARATEUR_COMMENTAIRE_PHP + r'){1,4}[\'"][A-Za-z_]{1,6}[\'"]' + SEPARATEUR_COMMENTAIRE_PHP + r'\)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', r'\b(?:copy|unlink|rmdir|rename|chmod|chown|touch|mkdir|symlink|link|fopen|file_get_contents|file_put_contents|scandir|opendir|readfile)' + SEPARATEUR_COMMENTAIRE_PHP + r'\(' + SEPARATEUR_COMMENTAIRE_PHP + r'\$_(?:GET|POST|REQUEST|COOKIE|FILES)\b', r'\b(?:copy|rename|file_put_contents)' + SEPARATEUR_COMMENTAIRE_PHP + r'\([^)]*\$_(?:GET|POST|REQUEST|COOKIE|FILES)\b']

# CHAINES DE TEXTE SOUVENT PRÉSENTES CHEZ DES ATTAQUANTS (SIGNAL PLUS FAIBLE : SPAM SEO / INJECTION DE CONTENU, PLUS SUJET AU FAUX POSITIF)
# UTILISÉE POUR L'ANALYSE DE FICHIERS (analyser_piratage.py) : UNE URL C2 EN DUR DANS UN FICHIER SOURCE EST UN SIGNAL QUASI CERTAIN
# '\.top' A ÉTÉ RESTREINT AUX URLS http(s):// COMPLÈTES SE TERMINANT EN .top (DOMAINE C2 CONNU) : L'ANCIENNE VERSION
# MATCHAIT AUSSI DES SÉLECTEURS CSS COURANTS (.top-part, div.top, &.top{...}) SANS AUCUN RAPPORT AVEC UN NOM DE DOMAINE
# 'available' A ÉTÉ RETIRÉ DÉFINITIVEMENT : CONFIRMÉ SUR UN VRAI RAPPORT, 100% DE FAUX POSITIFS (COMMENTAIRES DE CODE,
# TEXTES D'INTERFACE .ini). 'click here' EST CONSERVÉ ICI MAIS EXCLU SPÉCIFIQUEMENT DANS LES FICHIERS DE LANGUE/TRADUCTION
# (VOIR MOTIFS_EXCLUS_FICHIERS_LANGUE CI-DESSOUS) : TROP FRÉQUENT EN LIBELLÉ UI LÉGITIME LÀ, MAIS UN SIGNAL VALABLE PARTOUT
# AILLEURS (PAGE INJECTÉE PAR UN ATTAQUANT). 'crypto' A ÉTÉ RETIRÉ DÉFINITIVEMENT : TROP UTILISÉ LÉGITIMEMENT (LIBRAIRIES
# DE CRYPTOGRAPHIE, WebCrypto API, CLASSES/VARIABLES NOMMÉES "Crypto"...), MÊME AVEC LE LOOKAHEAD (?!gra) TENTÉ AUPARAVANT
# 'suspected' : RENCONTRÉ DANS UN .htaccess RÉEL, BLOQUANT L'EXÉCUTION DE TOUTES LES VARIANTES DE CASSE DE .php EN PLUS
# D'UNE EXTENSION LITTÉRALE ".suspected" - TECHNIQUE CONNUE POUR NEUTRALISER LA MISE EN QUARANTAINE D'UN AUTRE OUTIL
# (RENOMMAGE .suspected) OU BLOQUER UN SHELL CONCURRENT. SIGNAL FAIBLE (MOT COURANT EN ANGLAIS), MAIS RARE HORS CE CONTEXTE
# 'Berhasil'/'Gagal' : MOTS INDONÉSIENS (RÉUSSI / ÉCHOUÉ) OMNIPRÉSENTS DANS LA FAMILLE DE WEBSHELLS "FILE MANAGER"
# LA PLUS RÉPANDUE, DONT UN EXEMPLAIRE A ÉTÉ TROUVÉ SUR CE PROJET. AUCUN MOT FRANÇAIS NI ANGLAIS NE LEUR RESSEMBLE,
# DONC SIGNAL TRÈS DISCRIMINANT MALGRÉ SON APPARENCE ANODINE - ZÉRO FAUX POSITIF SUR LE CORPUS DE RÉFÉRENCE
# 'bitcoin' : LOOKBEHIND (?<!fa-) AJOUTÉ - CONFIRMÉ SUR UN VRAI RAPPORT, CE SONT DE VRAIS NOMS D'ICÔNES Font Awesome
# (fa-bitcoin) DANS TOUTE EXTENSION LISTANT LES ICÔNES DISPONIBLES (SP Page Builder, Helix Ultimate...) : FAUX POSITIF
# SYSTÉMATIQUE SANS RAPPORT AVEC DU SPAM. 'shipping' A ÉTÉ RETIRÉ DÉFINITIVEMENT (MÊME MOTIF QUE 'available'/'crypto') :
# CONFIRMÉ SUR UN VRAI RAPPORT, ZÉRO VRAI POSITIF SUR UN SITE ENTIER MALGRÉ LE LOOKBEHIND fa- ET L'EXCLUSION DES FICHIERS
# DE DOCUMENTATION - FAUX POSITIFS RESTANTS : DOCBLOCKS AWS SDK (describeReturnShippingLabel...), CHAMPS WSDL SALESFORCE
# (NONUNIQUE_SHIPPING_ADDRESS), CHAMP CACHÉ DE FORMULAIRE PAYPAL (no_shipping)
# 'naked' RETIRÉ SUR DEMANDE : SIGNAL TROP FAIBLE (MOT COURANT ANGLAIS, TROUVÉ NOTAMMENT DANS DES LISTES DE MOTS DE PASSE
# FAIBLES POUR LA VÉRIFICATION DE ROBUSTESSE, EX. Complexify.php D'AKEEBA - ZÉRO VRAI POSITIF CONFIRMÉ JUSQU'ICI)
chainesSuspects = [r'pergolamimosa', r'hornbeamcairn', r'umbergalleon', r'https?:\/\/[^\s\'"]*\.top\b', r'xxx\.com', r'click here', r'simple click', r'web visitors', r'free traffic', r'lead conversion', r'(?<!fa-)bitcoin', r'we have hacked', r'pleasure', r' sex ', r'\bsuspected\b', r'\$\w+\s*=\s*(?:[\'"][A-Za-z_]{1,6}[\'"]\s*\.\s*){1,4}[\'"][A-Za-z_]{1,6}[\'"]\s*;', r'\b(?:Berhasil|Gagal)\b']

# MOTIFS DE chainesSuspects À NE PAS RECHERCHER DANS UN FICHIER DE LANGUE/TRADUCTION (.ini SOUS UN DOSSIER language/,
# EX. language/fr-FR/xxx.ini, administrator/language/en-GB/xxx.ini) : 'click here' Y EST UN LIBELLÉ DE BOUTON UI STANDARD,
# FOURNI PAR L'EXTENSION ELLE-MÊME (KUNENA, AKEEBA...), PAS DU CONTENU SUSPECT. VOIR estFichierLangueOuTraduction()
# DANS _3_AnalyserFichiersJoomla.py POUR LE CRITÈRE DE DÉTECTION DE CES FICHIERS
MOTIFS_EXCLUS_FICHIERS_LANGUE = {r'click here'}

# MÊME LISTE, POUR L'ANALYSE GÉNÉRIQUE EN BASE DE DONNÉES (_1_AnalyserBdd*.py) : CES MOTIFS EN SONT EXCLUS CAR TROP SUJETS AU FAUX POSITIF
# SUR UN CHAMP BDD (CONTRAIREMENT À UN FICHIER SOURCE, BEAUCOUP PLUS RAREMENT LÉGITIME) : .top PEUT APPARAÎTRE DANS UNE ADRESSE EMAIL OU
# UNE URL SAISIE PAR UN UTILISATEUR, "click here"/"simple click" DANS UN LIBELLÉ DE QUESTION OU DE BOUTON LÉGITIME (LIMESURVEY...)
# LE MOTIF DE CONCATÉNATION PHP (\$var = 'ev'.'al';) EST EXCLU POUR UNE AUTRE RAISON, TECHNIQUE CETTE FOIS : IL UTILISE
# DES CONSTRUCTIONS ({1,4}, GROUPES NON-CAPTURANTS (?:...)) JAMAIS TESTÉES CONTRE LE MOTEUR REGEXP DE MySQL/MariaDB,
# CONTRAIREMENT AUX AUTRES MOTIFS DE chainesSuspects. _1_AnalyserBdd*.py N'A AUCUNE GESTION D'ERREUR AUTOUR DE SA
# REQUÊTE DE RECHERCHE PRINCIPALE : UNE SYNTAXE REGEXP REJETÉE PAR LE SERVEUR (ERREUR 1139) FERAIT PLANTER TOUT LE
# SCRIPT EN COURS DE ROUTE, PAS SEULEMENT CETTE RECHERCHE PRÉCISE - PAR PRUDENCE, EXCLU PLUTÔT QUE RISQUÉ SANS TEST
# RÉEL CONTRE UNE INSTANCE MySQL/MariaDB. CE MOTIF CIBLE DE TOUTE FAÇON DE LA SYNTAXE PHP (\$var = ...;), PAS UN TYPE
# DE CONTENU ATTENDU DANS UN CHAMP DE BASE DE DONNÉES (TEXTE, JSON) - SA VALEUR AJOUTÉE CÔTÉ BDD ÉTAIT DE TOUTE FAÇON
# INCERTAINE, CONTRAIREMENT À L'ANALYSE DE FICHIERS OÙ IL A UNE VRAIE JUSTIFICATION (ÉVASION DE SCANNER PAR RECONSTRUCTION)
MOTIFS_EXCLUS_BDD = {r'https?:\/\/[^\s\'"]*\.top\b', r'click here', r'simple click', r'\$\w+\s*=\s*(?:[\'"][A-Za-z_]{1,6}[\'"]\s*\.\s*){1,4}[\'"][A-Za-z_]{1,6}[\'"]\s*;'}

# CERTAINS MOTIFS DE chainesSuspects UTILISENT DES LOOKAROUND ((?<!...), (?!...)...), NON SUPPORTÉS PAR LE MOTEUR REGEXP DE MySQL/MariaDB
# (ERREUR 1139 "repetition-operator operand invalid"), CONTRAIREMENT AU MODULE re DE PYTHON UTILISÉ POUR L'ANALYSE DE FICHIERS.
# ILS SONT REMPLACÉS ICI PAR UNE VERSION SIMPLE COMPATIBLE PLUTÔT QU'EXCLUS, LE CAS D'USAGE DU LOOKBEHIND (CLASSE CSS fa-bitcoin) N'AYANT
# DE TOUTE FAÇON PAS LIEU D'ÊTRE DANS UN CONTENU ÉDITORIAL EN BASE
MOTIFS_REMPLACES_BDD = {r'(?<!fa-)bitcoin': r'bitcoin'}

chainesSuspectsBdd = [MOTIFS_REMPLACES_BDD.get(motif, motif) for motif in chainesSuspects if motif not in MOTIFS_EXCLUS_BDD]

# MOTIFS RÉSERVÉS AUX FICHIERS .htaccess, À UTILISER À LA PLACE DE backdoorsSuspects/chainesSuspects POUR CES FICHIERS.
# UN .htaccess N'EXÉCUTE PAS DE CODE : IL CONFIGURE APACHE. LUI APPLIQUER LES MOTIFS PRÉVUS POUR DU PHP PRODUIT UN BRUIT
# MASSIF - CAS RÉEL CONFIRMÉ : 1148 .htaccess DE PROTECTION DÉPOSÉS SUR UN SITE ONT TOUS DÉCLENCHÉ 'suspected', NOYANT
# TROIS VRAIS BACKDOORS DANS PRÈS DE 3000 LIGNES D'ALERTES. PIRE, CES FICHIERS *BLOQUAIENT* L'EXÉCUTION DE PHP : ILS
# FAISAIENT EXACTEMENT CE QUE FONT NOS PROPRES GABARITS DE VERROUILLAGE, ET ÉTAIENT SIGNALÉS COMME MALVEILLANTS.
# ON NE RETIENT DONC QUE LES DIRECTIVES QUI *EXÉCUTENT* OU *DÉTOURNENT*, JAMAIS CELLES QUI BLOQUENT OU RESTREIGNENT :
# - auto_prepend_file / auto_append_file : INJECTE UN FICHIER PHP AVANT/APRÈS CHAQUE PAGE DU RÉPERTOIRE, PERSISTANCE
#   CLASSIQUE QUI SURVIT À LA SUPPRESSION DU SHELL LUI-MÊME
# - AddType/AddHandler/SetHandler VERS PHP SUR UNE EXTENSION INATTENDUE : REND EXÉCUTABLE UN .jpg, .txt, .log...
# - engine on / php_flag engine 1 : RÉACTIVE PHP LÀ OÙ UNE PROTECTION L'AVAIT COUPÉ
# - RewriteRule / Redirect / ErrorDocument VERS UN DOMAINE EXTERNE : DÉTOURNEMENT DU TRAFIC (SPAM SEO, HAMEÇONNAGE)
# - Options +ExecCGI / +FollowSymLinks AJOUTÉS : ÉLARGIT LES DROITS D'EXÉCUTION AU LIEU DE LES RESTREINDRE
MOTIFS_HTACCESS_OFFENSIFS = [
    r'php_value\s+auto_prepend_file',
    r'php_value\s+auto_append_file',
    r'auto_prepend_file\s*=',
    r'auto_append_file\s*=',
    r'Add(?:Type|Handler)\s+application\/x-httpd-php\d*\s+["\']?\.(?!php(?:["\'\s]|$)|phtml(?:["\'\s]|$)|phar(?:["\'\s]|$))\w+',
    r'SetHandler\s+application\/x-httpd-php',
    r'php_flag\s+engine\s+(?:on|1)\b',
    r'php_value\s+engine\s+(?:on|1)\b',
    r'(?:RewriteRule|Redirect(?:Match|Permanent|Temp)?)\s+\S+\s+https?:\/\/(?!(?:www\.)?%s)',
    r'ErrorDocument\s+\d{3}\s+https?:\/\/',
    r'Options\s+[^\n]*\+ExecCGI',
]

# RECHERCHE DE CONTENUS SUSPECTS DEPUIS LA PAGE SCAN BDD (interface/fragments_bdd.py). LA RECHERCHE SE FAIT EN PYTHON, PAS SUR LE SERVEUR :
# LES LOOKAROUND SONT DONC PERMIS. LES LISTES CI-DESSUS RESTENT INCHANGÉES, ELLES SERVENT AU MODE AUTONOME ET AU SCAN DES FICHIERS.
# CHAQUE LIGNE : FAMILLE, CATÉGORIE, FORCE. L'ORDRE EST CELUI DU CHANTIER.
FAMILLES_FRAGMENTS_BDD = (
    ('Code PHP', 'BACKDOOR', 'Forte'),
    ('Script externe', 'SCRIPT SUSPECT', 'Forte'),
    ('Script codé', 'SCRIPT SUSPECT', 'Forte'),
    ('Cadre caché', 'SCRIPT SUSPECT', 'Forte'),
    ('Action dans une balise', 'SCRIPT SUSPECT', 'Moyenne'),
    ('Script intégré', 'SCRIPT SUSPECT', 'Moyenne'),
    ('Redirection', 'SCRIPT SUSPECT', 'Moyenne'),
    ('Contenu caché', 'SPAM SEO', 'Moyenne'),
    ('Vocabulaire de spam', 'SPAM SEO', 'Faible'),
    ('Signature connue', 'BACKDOOR', 'Forte'),
)

# MOTIFS DE backdoorsSuspects PROPRES AUX FICHIERS : NOMS DE FICHIERS WORDPRESS, DIRECTIVES .htaccess ET RÉGLAGES PHP COURANTS
MARQUES_PROPRES_AUX_FICHIERS = ('wp-', 'WP_USE_THEMES', 'AddType', 'Add(?:Type', 'php_value', r'goto\s', 'memory_limit')
SIGNATURES_BDD = {r'\bFilesMan\b': ('filesman',), 'c99shell': ('c99shell',), r'wso\s*shell': ('wso',), 'r57shell': ('r57shell',),
                  'phpspy': ('phpspy',), 'PHPkoru': ('phpkoru',), 'GIF89;a': ('gif89;a',), r'wper\.php': ('wper.php',),
                  'pergolamimosa': ('pergolamimosa',), 'hornbeamcairn': ('hornbeamcairn',), 'umbergalleon': ('umbergalleon',),
                  'we have hacked': ('we have hacked',), r'\b(?:Berhasil|Gagal)\b': ('berhasil', 'gagal')}
# DANS UN ARTICLE, "exec (" OU "system (" PEUT ÊTRE DE LA PROSE : EXIGER UN ARGUMENT DE CODE APRÈS LA PARENTHÈSE
ARGUMENT_DE_CODE_BDD = r'''\s*(?:\$|["'`]|&quot;|&\#0?39;|[a-z_]\w*\s*\()'''


# UNE VALEUR PIÉGÉE, COMME DES MILLIERS DE "eval/*", RENDRAIT CES MOTIFS INTERMINABLES : LEURS RÉPÉTITIONS SONT BORNÉES
BORNES_BDD = ((SEPARATEUR_COMMENTAIRE_PHP, r'(?:\s|/\*(?:(?!\*/)[\s\S]){0,200}\*/){0,20}'), ('[^)]*', '[^)]{0,300}'), ('[^\'"]*', '[^\'"]{0,300}'),
              (r'(?:[\w:]+', r'(?:[\w:]{1,60}'))


def _borner(motif):
    for libre, borne in BORNES_BDD:
        motif = motif.replace(libre, borne)
    return motif.replace(r'\()*', r'\(){0,8}')


def _motifsPhpBdd():
    for motif in backdoorsSuspects:
        if motif in SIGNATURES_BDD or any(marque in motif for marque in MARQUES_PROPRES_AUX_FICHIERS):
            continue
        fonction = re.match(r'(?:\(\?<!.*?\))*(?:\(\?-i:)?(?:\\b)?(\w+)\)?' + re.escape(SEPARATEUR_COMMENTAIRE_PHP), motif)
        # LE TEXTE EXIGÉ ÉVITE DE LANCER UN MOTIF QUI NE PEUT PAS CORRESPONDRE
        if r'\$_' in motif or r'\$GLOBALS' in motif:
            exiges = ('$_', '$globals')
        elif fonction:
            exiges = (fonction[1].lower(),)
        elif 'base64_decode' in motif:
            exiges = ('base64_decode', 'gzinflate', 'gzuncompress', 'str_rot13', 'gzdecode')
        else:
            # NOM DE FONCTION RECONSTRUIT PAR CONCATÉNATION : AUCUN MOT FIXE, MAIS TOUJOURS UNE PARENTHÈSE
            exiges = ('(',)
        appelSimple = motif.startswith('(?<![.>:])(?<!function )') and motif.endswith(SEPARATEUR_COMMENTAIRE_PHP + r'\(')
        yield _borner(motif + ARGUMENT_DE_CODE_BDD if appelSimple else motif), exiges


# (FAMILLE, MOTIF, TEXTES EN MINUSCULES DONT L'UN AU MOINS EST PRÉSENT QUAND LE MOTIF PEUT CORRESPONDRE ; VIDE : TOUJOURS CHERCHER)
MOTIFS_BDD = (
    *(('Code PHP', motif, exiges) for motif, exiges in _motifsPhpBdd()),
    ('Code PHP', r'<\?(?:php\b|=)', ('<?php', '<?=')),
    ('Code PHP', r'\bbase64_decode' + SEPARATEUR_COMMENTAIRE_PHP + r'\(', ('base64_decode',)),
    ('Code PHP', r'\$_(?:GET|POST|REQUEST|COOKIE|FILES)\s*\[', ('$_',)),
    ('Script codé', r'\beval\s*\(\s*(?:window\.)?(?:atob|unescape|decodeURIComponent|String\.fromCharCode)\b', ('eval',)),
    ('Script codé', r'\beval\s*\(\s*function\s*\(\s*p\s*,\s*a\s*,\s*c\s*,\s*k\b', ('eval',)),
    ('Script codé', r'\bString\s*\.\s*fromCharCode\s*\(\s*(?:0x[0-9a-f]+|\d+)(?:\s*,\s*(?:0x[0-9a-f]+|\d+)){7}', ('fromcharcode',)),
    ('Script codé', r'\batob\s*\(\s*["\'][a-z0-9+/=]{16}', ('atob',)),
    ('Script codé', r'\bunescape\s*\(\s*["\'](?:%u?[0-9a-f]{2,4}){6}', ('unescape',)),
    ('Script codé', r'(?:\\x[0-9a-f]{2}){10}', ('\\x',)),
    # SEULS LES CARACTÈRES ASCII SONT CIBLÉS : UN TEXTE RUSSE OU ARABE CODÉ EN \uXXXX EST LÉGITIME DANS DU JSON
    ('Script codé', r'(?:\\u00[2-7][0-9a-f]){8}', ('\\u00',)),
    ('Script codé', r'\b_0x[0-9a-f]{4,6}\b', ('_0x',)),
    ('Script codé', r'\bdata:(?:text/html|text/javascript|application/(?:x-)?javascript)[^,"\'\s]{0,40};base64,', (';base64,',)),
    ('Redirection', r'\bheader\s*\(\s*["\']location\s*:', ('location',)),
    *(('Signature connue', motif, exiges) for motif, exiges in SIGNATURES_BDD.items()),
)

def _texteExige(motif):
    texte = motif.replace(r'\b', '').replace(r'\.', '.').lower()
    return (texte,) if re.fullmatch(r'[a-z .]+', texte) and (r'\.' in motif or '.' not in motif) else ()


# UN MOT ISOLÉ NE PROUVE RIEN : IL FAUT PLUSIEURS MOTS DIFFÉRENTS DANS LA MÊME VALEUR
MOTS_DE_SPAM_DIFFERENTS_BDD = 2
MOTS_DE_SPAM_BDD = (
    *((motif, _texteExige(motif)) for motif in chainesSuspectsBdd if motif not in SIGNATURES_BDD),
    (r'\bcasinos?\b', ('casino',)), (r'\bpoker\b', ('poker',)), (r'\bblackjack\b', ('blackjack',)), (r'\bjackpot\b', ('jackpot',)),
    (r'\bslot\s+(?:gacor|online|machines?)\b', ('slot',)), (r'\bjudi\s+online\b', ('judi',)), (r'\btogel\b', ('togel',)),
    (r'\bsports?\s*betting\b', ('betting',)), (r'\bparis\s+sportifs?\b', ('sportif',)), (r'\bviagra\b', ('viagra',)),
    (r'\bcialis\b', ('cialis',)), (r'\blevitra\b', ('levitra',)), (r'\bkamagra\b', ('kamagra',)),
    (r'\bonline\s+pharmacy\b', ('pharmacy',)), (r'\bpayday\s+loans?\b', ('payday',)),
    (r'\b(?:cr[ée]dit|pr[êe]t)s?\s+(?:rapides?|sans\s+justificatif)\b', ('rapide', 'justificatif')),
    (r'\breplica\s+(?:watch(?:es)?|handbags?)\b', ('replica',)), (r'\bcheap\s+(?:jerseys?|nike|handbags?)\b', ('cheap',)),
    (r'\bporno?\b', ('porn',)), (r'\bescort\s+(?:girls?|services?)\b', ('escort',)), (r'\bessay\s+writing\b', ('essay',)),
)


# CODE ENREGISTRÉ DANS LA BASE (interface/code_bdd.py) : DÉCLENCHEURS, ÉVÉNEMENTS, PROCÉDURES, FONCTIONS, RÈGLES ET VUES.
# CES SIGNES S'AJOUTENT AUX FRAGMENTS CI-DESSUS. LES COMMENTAIRES SQL SONT DÉJÀ RETIRÉS ET LES TEXTES CODÉS DÉJÀ DÉCODÉS.
SIGNE_COMPTES_SQL, SIGNE_LANGAGE_SQL, SIGNE_TEXTE_CODE_SQL = 'Écriture dans les comptes ou les droits', 'Langage sans restriction', 'Texte codé'
SIGNES_CODE_SQL = (
    (SIGNE_COMPTES_SQL, 'Forte'),
    ('Fichier du serveur', 'Forte'),
    ('Commande du système', 'Forte'),
    ('Accès à un autre serveur', 'Moyenne'),
    (SIGNE_LANGAGE_SQL, 'Moyenne'),
    ('Requête construite pendant l’exécution', 'Faible'),
    (SIGNE_TEXTE_CODE_SQL, 'Faible'),
)
# TABLES RECONNUES À LA FIN DE LEUR NOM, SANS TENIR COMPTE DU PRÉFIXE NI DE L'OUTIL
TABLES_DE_COMPTES_SQL = r'(?:users|user_usergroup_map|usergroups|usermeta|permissions|user_groups|user_in_groups|group_user|authtoken)'
PARTIE_DE_NOM_SQL = r'(?:`[^`]{1,64}`|"[^"]{1,64}"|[\w$%]{1,64})'
TABLE_DE_COMPTES_SQL = (r'(?:' + PARTIE_DE_NOM_SQL + r'\s*\.\s*)?(?:`[^`]{0,60}' + TABLES_DE_COMPTES_SQL + r'`|"[^"]{0,60}' + TABLES_DE_COMPTES_SQL
                        + r'"|[\w$]{0,60}' + TABLES_DE_COMPTES_SQL + r'(?![\w$]))')
OPTIONS_ECRITURE_SQL = r'(?:\s+(?:LOW_PRIORITY|HIGH_PRIORITY|DELAYED|QUICK|IGNORE|ONLY)){0,3}'
# SEULE UNE ÉCRITURE EST SIGNALÉE : LIRE LA TABLE DES COMPTES EST COURANT
MOTIFS_CODE_SQL = (
    (SIGNE_COMPTES_SQL, r'\b(?:INSERT|REPLACE|MERGE)' + OPTIONS_ECRITURE_SQL + r'\s+INTO\s+' + TABLE_DE_COMPTES_SQL),
    (SIGNE_COMPTES_SQL, r'\b(?:INSERT|REPLACE)' + OPTIONS_ECRITURE_SQL + r'\s+' + TABLE_DE_COMPTES_SQL + r'\s*(?:\(|VALUES?\b|SELECT\b|SET\b)'),
    (SIGNE_COMPTES_SQL, r'\bUPDATE' + OPTIONS_ECRITURE_SQL + r'\s+' + TABLE_DE_COMPTES_SQL + r'[^;]{0,300}?\bSET\b'),
    (SIGNE_COMPTES_SQL, r'\bDELETE' + OPTIONS_ECRITURE_SQL + r'\s+FROM\s+(?:ONLY\s+)?' + TABLE_DE_COMPTES_SQL),
    (SIGNE_COMPTES_SQL, r'\bTRUNCATE(?:\s+TABLE)?\s+(?:ONLY\s+)?' + TABLE_DE_COMPTES_SQL),
    # COMPTES ET DROITS DU SERVEUR LUI-MÊME
    (SIGNE_COMPTES_SQL, r'\b(?:CREATE|ALTER)\s+(?:USER|ROLE)\b'),
    (SIGNE_COMPTES_SQL, r'\bGRANT\s+(?:ALL|SELECT|INSERT|UPDATE|DELETE|EXECUTE|SUPER|FILE|USAGE)\b[^;]{0,300}?\bTO\b'),
    ('Fichier du serveur', r'\bINTO\s+(?:OUTFILE|DUMPFILE)\b'),
    ('Fichier du serveur', r'\b(?:LOAD_FILE|lo_export|lo_import|pg_read_file|pg_read_binary_file|pg_file_write)\s*\('),
    ('Fichier du serveur', r'\bCOPY\b[^;]{1,500}?\b(?:TO|FROM)\s+E?\''),
    ('Commande du système', r'\bsys_(?:exec|eval)\s*\('),
    ('Commande du système', r'\b(?:TO|FROM)\s+PROGRAM\s+(?:E?\'|\$)'),
    ('Accès à un autre serveur', r'\bdblink\w{0,30}\s*\('),
    ('Accès à un autre serveur', r'\bhttp_(?:get|post|put|patch|delete|head)\s*\('),
    ('Requête construite pendant l’exécution', r'\bPREPARE\s+' + PARTIE_DE_NOM_SQL + r'\s+FROM\b'),
    ('Requête construite pendant l’exécution', r'\bEXECUTE\s+(?!(?:FUNCTION|PROCEDURE|ON)\b)[\w\'"$(]'),
    (SIGNE_TEXTE_CODE_SQL, r'\bFROM_BASE64\s*\('),
    (SIGNE_TEXTE_CODE_SQL, r'\bdecode\s*\([^;]{1,2000}?,\s*\'base64\'\s*\)'),
)
# UN DÉCLENCHEUR PLACÉ SUR UNE TABLE DE COMPTES PEUT CHANGER LA LIGNE EN COURS SANS AUCUN INSERT NI UPDATE. LES DATES DE SUIVI SONT ADMISES
CHAMP_SENSIBLE_SQL = r'\bNEW\s*\.\s*[`"]?(?!\w{0,40}(?:date|time|modif|updat|creat|_at\b))\w{1,64}[`"]?\s*:?='
MOTIFS_LIGNE_DE_COMPTE_SQL = (r'\bSET\b(?:(?!\b(?:WHERE|SELECT|THEN)\b)[^;]){0,500}?' + CHAMP_SENSIBLE_SQL, r'(?:;|\bBEGIN|\bTHEN|\bELSE|\bLOOP)\s*' + CHAMP_SENSIBLE_SQL)
