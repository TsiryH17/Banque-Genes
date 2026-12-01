# -*- coding: utf-8 -*-
"""Écriture du SVG, en notation UML.

Conventions respectées : trois compartiments, visibilité (+ public, / dérivé),
type après deux-points, multiplicité entre crochets, losange plein pour la
composition, multiplicités aux deux extrémités, nom de rôle près de son
extrémité, classe abstraite en italique avec {abstract}.
"""
import html

from rendu import ENTETE, LIGNE, MARGE_COMP, POLICE

TEINTES = {
    "referentiels": ("#eef6f2", "#1f7a5a"),
    "conservation": ("#eaf4f3", "#0f766e"),
    "distribution": ("#f3eefb", "#6d28d9"),
    "ventes":       ("#fdf3e3", "#b45309"),
    "noyau":        ("#eef1f5", "#334155"),
    "imports":      ("#e9f2fa", "#0369a1"),
}
ENCRE = "#15201c"
TRAIT = "#5b6b63"


def e(texte):
    return html.escape(str(texte), quote=True)


def classe(b, etiquette=None):
    fond, bord = TEINTES[b.donnees["paquet"]]
    nom = etiquette or b.nom
    s = [f'<g class="classe">']
    s.append(f'<rect x="{b.x}" y="{b.y}" width="{b.w:.0f}" height="{b.h:.0f}" '
             f'rx="3" fill="{fond}" stroke="{bord}" stroke-width="1.6"/>')
    # bandeau du nom
    s.append(f'<path d="M{b.x} {b.y + ENTETE} H{b.x + b.w:.0f}" stroke="{bord}" '
             f'stroke-width="1.2"/>' if b.attributs or b.operations else "")
    style = ' font-style="italic"' if b.abstrait else ""
    titre = nom + (" {abstract}" if b.abstrait else "")
    y = b.y + 22
    if b.stereotype:
        s.append(f'<text x="{b.x + b.w / 2:.0f}" y="{b.y + 16}" text-anchor="middle" '
                 f'font-size="11" fill="{bord}">&#171;{e(b.stereotype)}&#187;</text>')
        y += 15
    s.append(f'<text x="{b.x + b.w / 2:.0f}" y="{y:.0f}" text-anchor="middle" '
             f'font-size="14.5" font-weight="700" fill="{ENCRE}"{style}>{e(titre)}</text>')

    ligne_y = b.y + ENTETE + (15 if b.stereotype else 0)
    if b.attributs:
        for i, texte in enumerate(b.attributs):
            s.append(f'<text x="{b.x + 10}" y="{ligne_y + 13 + i * LIGNE:.1f}" '
                     f'font-size="{POLICE}" fill="{ENCRE}">{e(texte)}</text>')
        ligne_y += len(b.attributs) * LIGNE + MARGE_COMP
        if b.operations:
            s.append(f'<path d="M{b.x} {ligne_y:.1f} H{b.x + b.w:.0f}" '
                     f'stroke="{bord}" stroke-width="1.2"/>')
    for i, texte in enumerate(b.operations):
        s.append(f'<text x="{b.x + 10}" y="{ligne_y + 13 + i * LIGNE:.1f}" '
                 f'font-size="{POLICE}" fill="{ENCRE}">{e(texte)}</text>')
    s.append("</g>")
    return "".join(x for x in s if x)


def _direction(p1, p2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    if abs(dx) > abs(dy):
        return (1 if dx > 0 else -1, 0)
    return (0, 1 if dy > 0 else -1)


def losange(point, direction, rempli=True):
    """Losange de composition, posé sur l'extrémité « tout »."""
    dx, dy = direction
    L, l = 15, 6
    x, y = point
    cx, cy = x + dx * L / 2, y + dy * L / 2
    if dx:
        pts = f"{x},{y} {cx},{cy - l} {x + dx * L},{y} {cx},{cy + l}"
    else:
        pts = f"{x},{y} {cx - l},{cy} {x},{y + dy * L} {cx + l},{cy}"
    remplissage = ENCRE if rempli else "#ffffff"
    return (f'<polygon points="{pts}" fill="{remplissage}" stroke="{ENCRE}" '
            f'stroke-width="1.4"/>')


def lien(l, boites, etiquettes=None):
    points = l["points"]
    chemin = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in points)
    s = [f'<path d="{chemin}" fill="none" stroke="{ENCRE}" stroke-width="1.5" '
         f'stroke-linejoin="round"/>']

    if l["type"] == "composition":
        # Le losange marque le « tout », c'est-à-dire la cible du lien.
        fin, avant = points[-1], points[-2]
        s.append(losange(fin, _direction(fin, avant)))

    # Multiplicités, près de chaque extrémité
    def pose(p_bout, p_voisin, texte, decale=0):
        if not texte:
            return ""
        dx, dy = _direction(p_bout, p_voisin)
        x = p_bout[0] + dx * 20 + (0 if dx else 7)
        y = p_bout[1] + dy * 20 + (-6 if dy else -7) + decale
        ancre = "start" if dx >= 0 else "end"
        if dx == 0:
            ancre = "start"
        return (f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="{ancre}" font-size="11.5" '
                f'fill="{TRAIT}">{e(texte)}</text>')

    s.append(pose(points[0], points[1], l["m_src"]))
    s.append(pose(points[-1], points[-2], l["m_cible"], decale=0))

    if l["role"]:
        # Le nom de rôle se pose au milieu du plus long segment, pour ne pas
        # tomber sur un coin.
        meilleur, longueur = None, -1
        for i in range(len(points) - 1):
            (x1, y1), (x2, y2) = points[i], points[i + 1]
            lg = abs(x2 - x1) + abs(y2 - y1)
            if lg > longueur:
                longueur, meilleur = lg, ((x1 + x2) / 2, (y1 + y2) / 2, x1 == x2)
        mx, my, vertical = meilleur
        # Sur un segment vertical, le texte est décalé à droite : centré, il
        # serait barré par la ligne.
        if vertical:
            s.append(f'<text x="{mx + 8:.0f}" y="{my:.0f}" text-anchor="start" '
                     f'font-size="11.5" font-style="italic" fill="{TRAIT}">'
                     f'{e(l["role"])}</text>')
        else:
            s.append(f'<text x="{mx:.0f}" y="{my - 7:.0f}" text-anchor="middle" '
                     f'font-size="11.5" font-style="italic" fill="{TRAIT}">'
                     f'{e(l["role"])}</text>')
    return "".join(x for x in s if x)


def note(n, boites):
    lignes = n["texte"].split("\n")
    largeur = max(len(x) for x in lignes) * 6.3 + 24
    hauteur = len(lignes) * 16 + 20
    x, y = n["x"], n["y"]
    coin = 14
    s = [f'<path d="M{x} {y} H{x + largeur - coin:.0f} L{x + largeur:.0f} {y + coin} '
         f'V{y + hauteur:.0f} H{x} Z" fill="#fffdf2" stroke="{TRAIT}" '
         f'stroke-width="1.2"/>',
         f'<path d="M{x + largeur - coin:.0f} {y} v{coin} h{coin}" fill="none" '
         f'stroke="{TRAIT}" stroke-width="1.2"/>']
    for i, ligne in enumerate(lignes):
        s.append(f'<text x="{x + 12}" y="{y + 20 + i * 16}" font-size="11.5" '
                 f'fill="{ENCRE}">{e(ligne)}</text>')
    nom, cote, decalage = n["ancre"]
    bx, by = boites[nom].ancre_abs(cote, decalage)
    s.append(f'<path d="M{bx:.0f} {by:.0f} L{x} {y + 30}" stroke="{TRAIT}" '
             f'stroke-width="1.1" stroke-dasharray="5 4" fill="none"/>')
    return "".join(s)


def legende(x, y):
    """Rappel de la notation employée, en bas de chaque vue."""
    l, h = 470, 196
    s = [f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="3" fill="#fafaf7" '
         f'stroke="{TRAIT}" stroke-width="1.2"/>',
         f'<text x="{x + 14}" y="{y + 24}" font-size="13" font-weight="700" '
         f'fill="{ENCRE}">Notation</text>']
    lignes = [
        ("association", "association : les deux classes se connaissent"),
        ("composition", "composition : la partie ne vit pas sans le tout"),
        (None, "1   0..1   *   multiplicité, à chaque extrémité"),
        (None, "+ nom : Type [mult]   attribut"),
        (None, "/ nom : Type   attribut dérivé, calculé"),
        (None, "nom() : Type   opération"),
        (None, "{abstract}   classe abstraite, jamais instanciée"),
    ]
    ly = y + 46
    for genre, texte in lignes:
        if genre == "association":
            s.append(f'<path d="M{x + 16} {ly - 4} h46" stroke="{ENCRE}" stroke-width="1.5"/>')
        elif genre == "composition":
            s.append(f'<path d="M{x + 16} {ly - 4} h46" stroke="{ENCRE}" stroke-width="1.5"/>')
            s.append(losange((x + 62, ly - 4), (-1, 0)))
        if genre:
            s.append(f'<text x="{x + 76}" y="{ly}" font-size="11.5" fill="{ENCRE}">'
                     f'{e(texte)}</text>')
        else:
            s.append(f'<text x="{x + 16}" y="{ly}" font-size="11.5" fill="{ENCRE}">'
                     f'{e(texte)}</text>')
        ly += 21
    return "".join(s)


def document(vue, boites, liens, titre_general=None):
    l_can, h_can = vue["canevas"]
    etiquettes = vue.get("etiquettes", {})
    corps = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l_can} {h_can}" '
        f'width="{l_can}" height="{h_can}" font-family="DejaVu Sans, Verdana, sans-serif">',
        f'<rect width="{l_can}" height="{h_can}" fill="#ffffff"/>',
        f'<text x="40" y="46" font-size="22" font-weight="700" fill="{ENCRE}">'
        f'{e(vue["titre"])}</text>',
    ]
    for l in liens:
        corps.append(lien(l, boites, etiquettes))
    for nom, b in boites.items():
        corps.append(classe(b, etiquettes.get(nom)))
    for n in vue.get("notes", []):
        corps.append(note(n, boites))
    lx, ly = vue.get("legende", (40, h_can - 236))
    corps.append(legende(lx, ly))
    corps.append("</svg>")
    return "\n".join(corps)
