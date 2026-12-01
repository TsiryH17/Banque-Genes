# -*- coding: utf-8 -*-
"""Routeur orthogonal : un chemin par lien, qui n'en croise aucun autre.

Principe : une grille de 10 px, où l'on marque comme interdits l'intérieur des
classes puis, au fur et à mesure, les cases déjà prises par un lien posé. Un
A* cherche le chemin le moins coûteux, avec une pénalité de virage pour que le
tracé reste lisible. Les liens les plus contraints passent en premier.

Les lignes ne peuvent donc pas se croiser : la case d'un lien devient un
obstacle pour les suivants.
"""
import heapq

PAS = 10
MARGE = 8        # dégagement autour des classes
ECART = 1        # cases libres exigées entre deux liens (10 px)


class Grille:
    def __init__(self, largeur, hauteur, boites):
        self.nc = largeur // PAS + 1
        self.nl = hauteur // PAS + 1
        self.bloque = [[False] * self.nl for _ in range(self.nc)]
        self.pris = [[None] * self.nl for _ in range(self.nc)]
        for nom, b in boites.items():
            for c in range(max(0, int((b.x - MARGE) // PAS)),
                           min(self.nc, int((b.x2 + MARGE) // PAS) + 1)):
                for l in range(max(0, int((b.y - MARGE) // PAS)),
                               min(self.nl, int((b.y2 + MARGE) // PAS) + 1)):
                    self.bloque[c][l] = nom

    def libre(self, c, l, ident, cibles):
        if not (0 <= c < self.nc and 0 <= l < self.nl):
            return False
        obstacle = self.bloque[c][l]
        if obstacle and obstacle not in cibles:
            return False
        for dc in range(-ECART, ECART + 1):
            for dl in range(-ECART, ECART + 1):
                cc, ll = c + dc, l + dl
                if 0 <= cc < self.nc and 0 <= ll < self.nl:
                    autre = self.pris[cc][ll]
                    if autre is not None and autre != ident:
                        return False
        return True

    def reserver(self, points, ident):
        for i in range(len(points) - 1):
            (x1, y1), (x2, y2) = points[i], points[i + 1]
            c1, l1 = int(x1 // PAS), int(y1 // PAS)
            c2, l2 = int(x2 // PAS), int(y2 // PAS)
            pas_c = (c2 > c1) - (c2 < c1)
            pas_l = (l2 > l1) - (l2 < l1)
            c, l = c1, l1
            while True:
                if 0 <= c < self.nc and 0 <= l < self.nl:
                    self.pris[c][l] = ident
                if (c, l) == (c2, l2):
                    break
                c += pas_c
                l += pas_l


DIRECTIONS = {"g": (-1, 0), "d": (1, 0), "h": (0, -1), "b": (0, 1)}


def router(grille, depart, cote_depart, arrivee, cote_arrivee, ident, cibles):
    """A* entre deux ancres, en sortant perpendiculairement à chaque côté."""
    dc, dl = DIRECTIONS[cote_depart]
    c0 = int(depart[0] // PAS) + dc * 2
    l0 = int(depart[1] // PAS) + dl * 2
    ac, al = DIRECTIONS[cote_arrivee]
    cf = int(arrivee[0] // PAS) + ac * 2
    lf = int(arrivee[1] // PAS) + al * 2

    debut = (c0, l0, cote_depart)
    file = [(0, debut)]
    cout = {debut: 0}
    pere = {debut: None}
    vus = set()

    while file:
        _, etat = heapq.heappop(file)
        if etat in vus:
            continue
        vus.add(etat)
        c, l, direction = etat
        if (c, l) == (cf, lf):
            chemin = []
            while etat:
                chemin.append((etat[0], etat[1]))
                etat = pere[etat]
            return list(reversed(chemin))
        for nom_dir, (vc, vl) in DIRECTIONS.items():
            nc, nl = c + vc, l + vl
            if not grille.libre(nc, nl, ident, cibles):
                continue
            suivant = (nc, nl, nom_dir)
            nouveau = cout[etat] + 1 + (14 if nom_dir != direction else 0)
            if nouveau < cout.get(suivant, 10 ** 9):
                cout[suivant] = nouveau
                pere[suivant] = etat
                h = abs(nc - cf) + abs(nl - lf)
                heapq.heappush(file, (nouveau + h, suivant))
    return None


def simplifier(cases):
    """Supprime les points alignés : on ne garde que les coins."""
    points = [(c * PAS + PAS // 2, l * PAS + PAS // 2) for c, l in cases]
    sortie = [points[0]]
    for i in range(1, len(points) - 1):
        (ax, ay), (bx, by), (cx, cy) = points[i - 1], points[i], points[i + 1]
        if (ax == bx == cx) or (ay == by == cy):
            continue
        sortie.append((bx, by))
    sortie.append(points[-1])
    return sortie
