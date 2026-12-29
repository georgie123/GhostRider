"""Pourcentage et temps restant d'une opération, calculés d'après sa vitesse mesurée."""
from collections import deque
import json
import math
import time

from interface.langues import t

# Part du temps total que représente le début de chaque étape du scan de fichiers, et sa durée.
ETAPES_FICHIERS = dict(preparation=(0, 0), analyse=(0, .87), correlation=(.87, .11), finalisation=(.98, 0))
DELAI, PART_MINIMALE = 5, .02
FENETRE = 60


def part_fichiers(etape, fait, total):
    """Part accomplie du scan de fichiers, ou None si elle est inconnue."""
    debut, duree = ETAPES_FICHIERS[etape]
    if etape == 'preparation' or (etape == 'analyse' and not total):
        return None
    return debut + (duree * min(1, fait / total) if total else 0)


def lire_dernier(fichier, position):
    """Dernière ligne complète ajoutée au suivi, et position à reprendre ensuite."""
    try:
        with fichier.open('rb') as suivi:
            suivi.seek(position)
            donnees = suivi.read()
    except OSError:
        return None, position
    fin = donnees.rfind(b'\n') + 1
    if not fin:
        return None, position
    return json.loads(donnees[:fin].splitlines()[-1]), position + fin


def duree_ecoulee(secondes):
    secondes = max(0, round(secondes))
    if secondes < 60:
        return t('{secondes} s', secondes=secondes)
    minutes, reste = divmod(secondes, 60)
    if minutes < 60:
        return t('{minutes} min {secondes} s', minutes=minutes, secondes=reste) if reste else t('{minutes} min', minutes=minutes)
    return t('{heures} h {minutes} min', heures=minutes // 60, minutes=minutes % 60)


def duree_restante(secondes):
    """Durée arrondie à la minute, puis aux cinq minutes au-delà d'une demi-heure."""
    if secondes < 60:
        return t('moins d’une minute restante')
    minutes = math.ceil(secondes / 60 - .25)
    if minutes > 30:
        minutes = 5 * round(minutes / 5)
    if minutes < 60:
        return t('environ {minutes} min restantes', minutes=minutes)
    return t('environ {heures} h {minutes} min restantes', heures=minutes // 60, minutes=minutes % 60)


class Estimation:
    """Le pourcentage ne recule jamais et n'atteint pas 100 % avant la fin réelle."""
    def __init__(self, horloge=time.monotonic):
        self.horloge, self.debut = horloge, horloge()
        self.part, self.depart, self.reste, self.instant = None, None, None, None
        self.mesures = deque()

    def ecoule(self):
        return self.horloge() - self.debut

    def suivre(self, part):
        """Une part inconnue laisse l'estimation inchangée."""
        if part is None:
            return
        maintenant = self.horloge()
        self.part = max(self.part or 0, min(.99, part))
        if self.depart is None:
            self.depart = (maintenant, self.part)
        self.mesures.append((maintenant, self.part))
        while maintenant - self.mesures[0][0] > FENETRE and len(self.mesures) > 2:
            self.mesures.popleft()
        self._estimer(maintenant)

    def _estimer(self, maintenant):
        def restant(depuis):
            duree, part = maintenant - depuis[0], self.part - depuis[1]
            return duree * (1 - self.part) / part if part > 0 else None
        if maintenant - self.depart[0] < DELAI or self.part - self.depart[1] < PART_MINIMALE:
            return
        # La vitesse récente corrige la moyenne lorsque la nature des fichiers change.
        mesures = [r for r in (restant(self.depart), restant(self.mesures[0])) if r is not None]
        brut = sum(mesures) / len(mesures)
        if self.reste is None:
            self.reste = brut
        else:
            passe = maintenant - self.instant
            attendu, poids = max(0, self.reste - passe), 1 - math.exp(-passe / 10)
            self.reste = attendu + (brut - attendu) * poids
        self.instant = maintenant

    def pourcentage(self):
        return None if self.part is None else math.floor(self.part * 100)

    def phrase(self):
        if self.part is None:
            return t('Durée écoulée\u00a0: {duree}', duree=duree_ecoulee(self.ecoule()))
        reste = None if self.reste is None else max(0, self.reste - (self.horloge() - self.instant))
        return t('{pourcentage} % · {reste}', pourcentage=self.pourcentage(),
                 reste=t('estimation en cours…') if reste is None else duree_restante(reste))
