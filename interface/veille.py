"""Empêcher la mise en veille automatique de Windows pendant un scan ; l'écran peut toujours s'éteindre."""
import sys

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def _regler(etat):
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(etat))


def empecher():
    """À appeler depuis le fil principal ; Windows lève aussi cette demande si l'application se ferme."""
    _regler(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def permettre():
    _regler(ES_CONTINUOUS)
