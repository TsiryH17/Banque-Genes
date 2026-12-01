# -*- coding: utf-8 -*-
"""Formes du diagramme de cas d'utilisation, et contrôle des croisements.

Notation UML : acteur en bonhomme-bâton, cas d'utilisation en ellipse,
frontière du système en rectangle nommé, association en trait plein,
« include » et « extend » en flèche pointillée à pointe ouverte,
généralisation en flèche à pointe triangulaire creuse.
"""
import math

ENCRE = "#15201c"
TRAIT = "#5b6b63"


def largeur_texte(texte, police=12.5):
    etroits = sum(1 for c in texte if c in "iljtfr.,:;'| ()[]{}/1")
    larges = sum(1 for c in texte if c in "mwMW@")
    return police * (0.30 * etroits + 0.57 * (len(texte) - etroits - larges)
                     + 0.90 * larges)


class Acteur:
    """Bonhomme-bâton. Le point d'accroche est sur le côté, à hauteur d'épaules."""
    HAUTEUR = 74

    def __init__(self, nom, x, y, sous_titre=""):
        self.nom, self.x, self.y = nom, x, y
        self.sous_titre = sous_titre

    @property
    def epaules(self):
        return (self.x, self.y + 26)

    def ancre(self, cote):
        return (self.x + (16 if cote == "d" else -16), self.y + 26)

    def boite(self):
        l = max(130, largeur_texte(self.nom) + 20)
        return (self.x - l / 2, self.y - 4, l, self.HAUTEUR + 26)


class Cas:
    """Ellipse. Le texte est coupé en deux lignes au plus."""

    def __init__(self, nom, cx, cy, lignes=None):
        self.nom, self.cx, self.cy = nom, cx, cy
        self.lignes = lignes or self._couper(nom)
        plus_large = max(largeur_texte(l) for l in self.lignes)
        self.rx = max(92, plus_large / 2 + 26)
        self.ry = 34 if len(self.lignes) < 2 else 42

    @staticmethod
    def _couper(nom):
        mots = nom.split()
        if len(nom) <= 22:
            return [nom]
        milieu, courant, total = [], [], 0
        for mot in mots:
            if total + len(mot) > len(nom) / 2 and courant:
                milieu.append(" ".join(courant))
                courant, total = [], 0
            courant.append(mot)
            total += len(mot) + 1
        milieu.append(" ".join(courant))
        return milieu[:2] if len(milieu) <= 2 else [milieu[0], " ".join(milieu[1:])]

    def bord(self, vers):
        """Point du bord de l'ellipse dans la direction d'un point donné."""
        dx, dy = vers[0] - self.cx, vers[1] - self.cy
        if dx == 0 and dy == 0:
            return (self.cx, self.cy)
        t = math.atan2(dy / self.ry, dx / self.rx)
        return (self.cx + self.rx * math.cos(t), self.cy + self.ry * math.sin(t))

    def boite(self):
        return (self.cx - self.rx, self.cy - self.ry, 2 * self.rx, 2 * self.ry)


# --- Contrôle ---------------------------------------------------------------

def _intersection(a, b):
    """Deux segments quelconques se coupent-ils ailleurs qu'à une extrémité ?"""
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b
    d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(d) < 1e-9:
        return None
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
    if 0.02 < t < 0.98 and 0.02 < u < 0.98:
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


def _traverse(segment, boite, marge=6):
    """Le segment entre-t-il dans un rectangle ? (test par échantillonnage)"""
    (x1, y1), (x2, y2) = segment
    bx, by, bl, bh = boite
    bx, by, bl, bh = bx + marge, by + marge, bl - 2 * marge, bh - 2 * marge
    pas = max(2, int(math.hypot(x2 - x1, y2 - y1) / 4))
    for i in range(1, pas):
        t = i / pas
        x, y = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
        if bx < x < bx + bl and by < y < by + bh:
            return (round(x), round(y))
    return None


def controler(liens, elements):
    """liens : [{id, points, source, cible}] ; elements : {nom: forme}."""
    defauts = []
    for i, l1 in enumerate(liens):
        for l2 in liens[i + 1:]:
            for j in range(len(l1["points"]) - 1):
                for k in range(len(l2["points"]) - 1):
                    p = _intersection((l1["points"][j], l1["points"][j + 1]),
                                      (l2["points"][k], l2["points"][k + 1]))
                    if p:
                        defauts.append(("croisement", l1["id"], l2["id"],
                                        (round(p[0]), round(p[1]))))
    for lien in liens:
        for j in range(len(lien["points"]) - 1):
            seg = (lien["points"][j], lien["points"][j + 1])
            for nom, forme in elements.items():
                if nom in (lien["source"], lien["cible"]):
                    continue
                p = _traverse(seg, forme.boite())
                if p:
                    defauts.append(("traverse", lien["id"], nom, p))
    return defauts
