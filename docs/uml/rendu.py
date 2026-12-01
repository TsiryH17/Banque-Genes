# -*- coding: utf-8 -*-
"""Rendu SVG du diagramme de classes, et contrôle des croisements.

Le tracé est orthogonal : chaque lien suit des segments horizontaux et
verticaux, par des couloirs réservés. Rien n'est laissé à un moteur de
disposition automatique, parce qu'aucun ne garantit l'absence de croisement.
"""
import html

GRILLE = 1
ENTETE = 34
LIGNE = 17.5
MARGE_COMP = 9
POLICE = 12.3


def largeur_texte(texte, police=POLICE):
    """Largeur approchée en police proportionnelle (DejaVu Sans ~0.56 em)."""
    etroits = sum(1 for c in texte if c in "iljtfr.,:;'| ()[]{}/1")
    larges = sum(1 for c in texte if c in "mwMW@")
    normaux = len(texte) - etroits - larges
    return police * (0.30 * etroits + 0.56 * normaux + 0.88 * larges)


def ligne_attribut(v, nom, type_, mult):
    texte = f"{v} {nom}"
    if type_:
        texte += f" : {type_}"
    if mult:
        texte += f" [{mult}]" if mult[0] not in "{" else f" {mult}"
    return texte


class Boite:
    def __init__(self, nom, donnees, x, y, largeur=None, stereotype=None):
        self.nom = nom
        self.donnees = donnees
        self.x, self.y = x, y
        self.abstrait = donnees.get("abstrait", False)
        self.stereotype = stereotype
        self.attributs = [ligne_attribut(*a) for a in donnees["attributs"]]
        self.operations = [ligne_attribut(*o) for o in donnees.get("operations", [])]
        contenu = self.attributs + self.operations + [nom]
        self.w = largeur or max(230, min(600, max(largeur_texte(t) for t in contenu) + 36))
        self.h = (ENTETE
                  + (len(self.attributs) * LIGNE + MARGE_COMP if self.attributs else 6)
                  + (len(self.operations) * LIGNE + MARGE_COMP if self.operations else 0))
        if self.stereotype:
            self.h += 15

    @property
    def x2(self): return self.x + self.w

    @property
    def y2(self): return self.y + self.h

    def ancre(self, cote, t=0.5):
        """Point sur un côté ; t va de 0 à 1 le long de ce côté."""
        if cote == "g":  return (self.x, self.y + self.h * t)
        if cote == "d":  return (self.x2, self.y + self.h * t)
        if cote == "h":  return (self.x + self.w * t, self.y)
        if cote == "b":  return (self.x + self.w * t, self.y2)
        raise ValueError(cote)

    def ancre_abs(self, cote, decalage):
        """Point sur un côté, à une distance absolue du coin haut/gauche."""
        if cote in ("g", "d"):
            return self.ancre(cote, decalage / self.h)
        return self.ancre(cote, decalage / self.w)


# --- Contrôle géométrique ---------------------------------------------------

def _segments(points):
    return [(points[i], points[i + 1]) for i in range(len(points) - 1)]


def _croisent(a, b):
    """Deux segments orthogonaux se croisent-ils ailleurs qu'à une extrémité ?"""
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    a_horiz = abs(ay1 - ay2) < 0.01
    b_horiz = abs(by1 - by2) < 0.01

    if a_horiz != b_horiz:
        h, v = (a, b) if a_horiz else (b, a)
        (hx1, hy), (hx2, _) = h
        (vx, vy1), (_, vy2) = v
        if min(hx1, hx2) + 0.01 < vx < max(hx1, hx2) - 0.01 \
           and min(vy1, vy2) + 0.01 < hy < max(vy1, vy2) - 0.01:
            return (vx, hy)
        return None

    # Deux segments parallèles : ils se superposent s'ils partagent la ligne
    # et se recouvrent. C'est le défaut qu'on voit le plus à l'écran.
    if a_horiz:
        if abs(ay1 - by1) > 0.01:
            return None
        d = (max(min(ax1, ax2), min(bx1, bx2)), min(max(ax1, ax2), max(bx1, bx2)))
    else:
        if abs(ax1 - bx1) > 0.01:
            return None
        d = (max(min(ay1, ay2), min(by1, by2)), min(max(ay1, ay2), max(by1, by2)))
    if d[1] - d[0] > 1.5:
        return (ax1 if not a_horiz else d[0], ay1 if a_horiz else d[0])
    return None


def controler(liens, boites):
    """Renvoie la liste des défauts : croisements et traversées de classes."""
    defauts = []
    for i, l1 in enumerate(liens):
        for l2 in liens[i + 1:]:
            for s1 in _segments(l1["points"]):
                for s2 in _segments(l2["points"]):
                    point = _croisent(s1, s2)
                    if point:
                        defauts.append(("croisement", l1["id"], l2["id"],
                                        (round(point[0]), round(point[1]))))
    for lien in liens:
        for (x1, y1), (x2, y2) in _segments(lien["points"]):
            for nom, b in boites.items():
                if nom in (lien["source"], lien["cible"]):
                    continue
                # Le segment entre-t-il dans la boîte (marge de 3 px) ?
                if abs(y1 - y2) < 0.01:
                    if b.y + 3 < y1 < b.y2 - 3 and \
                       min(x1, x2) < b.x2 - 3 and max(x1, x2) > b.x + 3:
                        defauts.append(("traverse", lien["id"], nom,
                                        (round(min(x1, x2)), round(y1))))
                else:
                    if b.x + 3 < x1 < b.x2 - 3 and \
                       min(y1, y2) < b.y2 - 3 and max(y1, y2) > b.y + 3:
                        defauts.append(("traverse", lien["id"], nom,
                                        (round(x1), round(min(y1, y2)))))
    return defauts
