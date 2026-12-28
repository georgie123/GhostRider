# Modèle anonymisé du test d’interface.
# Copier ce fichier, retirer le suffixe _Modele du nom, puis renseigner les valeurs.
# La copie test_interface_1_Config.py est ignorée par Git : ne pas la publier.
#
# ATTENTION : le test supprime puis remplace le dossier « /sites/_Site de test » du
# serveur, et met à la corbeille les copies de test de « _Fichiers blanchis ».
# Utiliser uniquement un serveur et une zone fantôme réservés aux essais.

# Nom exact du site dans le gestionnaire de sites de FileZilla, sans « / » ni « \ ».
SITE_FILEZILLA = 'Nom du site de test'

# Chemin absolu de la zone fantôme enregistrée dans GhostRider. Elle contient « _Site de test ».
ZONE_FANTOME = 'C:\\Analyses\\_Zone fantôme'

# Emplacement de FileZilla, à modifier seulement s’il est installé ailleurs.
FILEZILLA = 'C:\\Program Files\\FileZilla FTP Client\\filezilla.exe'

# Facultatif, pour GhostRider-Dev seulement : nom affiché, dans la page Scan BDD, de la base réservée aux essais.
# Vide : la page Scan BDD n’est pas testée.
BASE_SCAN_BDD = ''
