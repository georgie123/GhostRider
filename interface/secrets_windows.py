"""Protection des mots de passe par Windows (DPAPI), liée à la session de l'utilisateur."""
import ctypes
from ctypes import wintypes
import sys

from interface.langues import t

SANS_FENETRE = 0x1


class Donnees(ctypes.Structure):
    _fields_ = [('taille', wintypes.DWORD), ('contenu', ctypes.POINTER(ctypes.c_ubyte))]


def _appeler(fonction, contenu):
    if sys.platform != 'win32':
        raise OSError('DPAPI indisponible')
    tampon = (ctypes.c_ubyte * max(1, len(contenu))).from_buffer_copy(contenu or b'\0')
    entree, sortie = Donnees(len(contenu), tampon), Donnees()
    appel = getattr(ctypes.WinDLL('crypt32', use_last_error=True), fonction)
    appel.argtypes = [ctypes.POINTER(Donnees), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                      wintypes.DWORD, ctypes.POINTER(Donnees)]
    appel.restype = wintypes.BOOL
    if not appel(ctypes.byref(entree), None, None, None, None, SANS_FENETRE, ctypes.byref(sortie)):
        raise ctypes.WinError(ctypes.get_last_error())
    liberer = ctypes.WinDLL('kernel32').LocalFree
    liberer.argtypes, liberer.restype = [ctypes.c_void_p], ctypes.c_void_p
    try:
        return ctypes.string_at(sortie.contenu, sortie.taille)
    finally:
        liberer(sortie.contenu)


def chiffrer(mot_de_passe):
    try:
        return _appeler('CryptProtectData', mot_de_passe.encode('utf-8'))
    except OSError:
        # Ne jamais se rabattre sur un enregistrement en clair.
        raise ValueError(t('Windows n’a pas pu chiffrer le mot de passe. Il n’est pas enregistré.')) from None


def dechiffrer(contenu):
    """Mot de passe en clair, ou None s'il vient d'un autre PC ou d'une autre session."""
    try:
        return _appeler('CryptUnprotectData', bytes(contenu)).decode('utf-8')
    except (OSError, UnicodeError):
        return None
