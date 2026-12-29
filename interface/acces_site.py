"""Accès à la base lus dans la copie locale du site, comme du texte : le site peut être piraté."""
import re

from interface.analyses import chemins_site
from interface.blanchiment import verifier_chemin
from interface.langues import t
from modules.sp_params import charger_configuration
from modules.sp_scan import resoudreRepertoire

FICHIER_JOOMLA = 'configuration.php'
TAILLE_MAX = 1_000_000
TYPES = dict(mysql='mysql', mysqli='mysql', pdomysql='mysql', pgsql='postgresql', postgresql='postgresql')
SERVEURS_LOCAUX = ('localhost', '::1')


def _valeurs(contenu):
    """Propriétés de la classe JConfig écrites entre guillemets simples ou doubles, hors commentaires."""
    contenu = re.sub(r'/\*.*?\*/|^\s*(?://|#).*?$', '', contenu, flags=re.DOTALL | re.MULTILINE)
    valeurs = {}
    for nom, _, simple, double in re.findall(
            r'''\b(?:public|var)\s+\$(\w+)\s*=\s*('((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")\s*;''', contenu, re.DOTALL):
        valeur = re.sub(r"\\([\\'])", r'\1', simple) if simple else re.sub(r'\\([\\"$])', r'\1', double)
        valeurs[nom] = valeur
    return valeurs


def serveur_local(serveur):
    return serveur.casefold() in SERVEURS_LOCAUX or bool(re.match(r'127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.', serveur))


def lire_acces_joomla(identifiant, base):
    """Renvoie type, serveur, port, nom, utilisateur, mot de passe et préfixe trouvés ; rien n'est exécuté."""
    travail = chemins_site(identifiant, base)[1]
    copie = resoudreRepertoire(charger_configuration(identifiant, base).REPERTOIRE_SITE_PIRATE, travail)
    fichier = copie / FICHIER_JOOMLA
    verifier_chemin(fichier)
    if not fichier.is_file():
        raise ValueError(t('Le fichier {fichier} est absent de la copie du site.', fichier=FICHIER_JOOMLA))
    if fichier.stat().st_size > TAILLE_MAX:
        raise ValueError(t('Le fichier {fichier} est trop gros pour un fichier de configuration.', fichier=FICHIER_JOOMLA))
    valeurs = _valeurs(fichier.read_text(encoding='utf-8', errors='replace'))
    lus = dict(type_base=TYPES.get(valeurs.get('dbtype', '').casefold()), nom_base=valeurs.get('db'), utilisateur=valeurs.get('user'),
               mot_de_passe=valeurs.get('password'), prefixe_tables=valeurs.get('dbprefix'))
    serveur, port = (valeurs.get('host') or '').strip(), None
    avec_port = re.fullmatch(r'([^:]+):(\d{1,5})', serveur)
    if avec_port and 0 < int(avec_port[2]) < 65536:
        serveur, port = avec_port[1], int(avec_port[2])
    lus = {cle: valeur for cle, valeur in dict(lus, serveur=serveur, port=port).items() if valeur}
    if not {'nom_base', 'utilisateur', 'serveur'} & set(lus) or any(not str(valeur).isprintable() for valeur in lus.values()):
        raise ValueError(t('Aucun accès à une base n’a été trouvé dans {fichier}.', fichier=FICHIER_JOOMLA))
    return lus
