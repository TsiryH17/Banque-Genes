# -*- coding: utf-8 -*-
"""Rendu SVG du diagramme de cas d'utilisation."""
import html
import math

from formes import Acteur, Cas, ENCRE, TRAIT, largeur_texte

FOND_CAS = "#eaf4f3"
BORD_CAS = "#0f766e"


def e(t):
    return html.escape(str(t), quote=True)


def acteur(a):
    x, y = a.x, a.y
    s = [f'<g class="acteur" stroke="{ENCRE}" stroke-width="1.8" fill="none" '
         f'stroke-linecap="round">',
         f'<circle cx="{x}" cy="{y + 11}" r="11" fill="#ffffff"/>',
         f'<path d="M{x} {y + 22} V{y + 48}"/>',
         f'<path d="M{x - 17} {y + 31} H{x + 17}"/>',
         f'<path d="M{x} {y + 48} L{x - 14} {y + 72} M{x} {y + 48} L{x + 14} {y + 72}"/>',
         '</g>']
    lignes = a.nom.split("\n")
    for i, ligne in enumerate(lignes):
        s.append(f'<text x="{x}" y="{y + 92 + i * 16}" text-anchor="middle" '
                 f'font-size="13.5" font-weight="600" fill="{ENCRE}">{e(ligne)}</text>')
    if a.sous_titre:
        s.append(f'<text x="{x}" y="{y + 92 + len(lignes) * 16}" text-anchor="middle" '
                 f'font-size="11.5" font-style="italic" fill="{TRAIT}">'
                 f'{e(a.sous_titre)}</text>')
    return "".join(s)


def cas(c):
    s = [f'<ellipse cx="{c.cx}" cy="{c.cy}" rx="{c.rx:.0f}" ry="{c.ry}" '
         f'fill="{FOND_CAS}" stroke="{BORD_CAS}" stroke-width="1.6"/>']
    depart = c.cy + 5 - (len(c.lignes) - 1) * 9
    for i, ligne in enumerate(c.lignes):
        s.append(f'<text x="{c.cx}" y="{depart + i * 18:.0f}" text-anchor="middle" '
                 f'font-size="12.5" fill="{ENCRE}">{e(ligne)}</text>')
    return "".join(s)


def _pointe(p, direction, creuse):
    """Pointe de flèche : ouverte pour include/extend, triangle creux pour
    la généralisation."""
    dx, dy = direction
    n = math.hypot(dx, dy) or 1
    dx, dy = dx / n, dy / n
    px, py = -dy, dx
    if creuse:
        L, l = 15, 8
        a = (p[0] - dx * L + px * l, p[1] - dy * L + py * l)
        b = (p[0] - dx * L - px * l, p[1] - dy * L - py * l)
        return (f'<polygon points="{p[0]:.0f},{p[1]:.0f} {a[0]:.0f},{a[1]:.0f} '
                f'{b[0]:.0f},{b[1]:.0f}" fill="#ffffff" stroke="{ENCRE}" '
                f'stroke-width="1.6"/>')
    L, l = 13, 6
    a = (p[0] - dx * L + px * l, p[1] - dy * L + py * l)
    b = (p[0] - dx * L - px * l, p[1] - dy * L - py * l)
    return (f'<path d="M{a[0]:.0f} {a[1]:.0f} L{p[0]:.0f} {p[1]:.0f} '
            f'L{b[0]:.0f} {b[1]:.0f}" fill="none" stroke="{ENCRE}" '
            f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')


def lien(l):
    (x1, y1), (x2, y2) = l["points"]
    pointille = l["type"] in ("include", "extend")
    s = [f'<path d="M{x1:.0f} {y1:.0f} L{x2:.0f} {y2:.0f}" fill="none" '
         f'stroke="{ENCRE}" stroke-width="1.5"'
         + (' stroke-dasharray="7 5"' if pointille else "") + '/>']
    if l["type"] in ("include", "extend"):
        s.append(_pointe((x2, y2), (x2 - x1, y2 - y1), creuse=False))
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        texte = "« include »" if l["type"] == "include" else "« extend »"
        largeur = largeur_texte(texte, 11.5) + 10
        s.append(f'<rect x="{mx - largeur / 2:.0f}" y="{my - 17:.0f}" '
                 f'width="{largeur:.0f}" height="17" fill="#ffffff" opacity="0.92"/>')
        s.append(f'<text x="{mx:.0f}" y="{my - 5:.0f}" text-anchor="middle" '
                 f'font-size="11.5" fill="{TRAIT}">{e(texte)}</text>')
    elif l["type"] == "generalisation":
        s.append(_pointe((x2, y2), (x2 - x1, y2 - y1), creuse=True))
    return "".join(s)


def legende(x, y):
    l, h = 430, 150
    s = [f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="3" fill="#fafaf7" '
         f'stroke="{TRAIT}" stroke-width="1.2"/>',
         f'<text x="{x + 14}" y="{y + 24}" font-size="13" font-weight="700" '
         f'fill="{ENCRE}">Notation</text>']
    ly = y + 48
    entrees = [
        ("plein", "association : l'acteur participe au cas"),
        ("pointille", "« include » : le cas en appelle toujours un autre"),
        ("pointille", "« extend » : le cas en prolonge un autre, sous condition"),
        ("triangle", "généralisation : l'acteur hérite des cas de l'autre"),
    ]
    for genre, texte in entrees:
        if genre == "pointille":
            s.append(f'<path d="M{x + 16} {ly - 4} h44" stroke="{ENCRE}" '
                     f'stroke-width="1.5" stroke-dasharray="7 5"/>')
            s.append(_pointe((x + 60, ly - 4), (1, 0), creuse=False))
        elif genre == "triangle":
            s.append(f'<path d="M{x + 16} {ly - 4} h44" stroke="{ENCRE}" stroke-width="1.5"/>')
            s.append(_pointe((x + 60, ly - 4), (1, 0), creuse=True))
        else:
            s.append(f'<path d="M{x + 16} {ly - 4} h50" stroke="{ENCRE}" stroke-width="1.5"/>')
        s.append(f'<text x="{x + 80}" y="{ly}" font-size="11.5" fill="{ENCRE}">'
                 f'{e(texte)}</text>')
        ly += 24
    return "".join(s)


def document(vue, elements, liens):
    L, H = vue["canevas"]
    fx, fy, fl, fh, nom = vue["frontiere"]
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {L} {H}" '
         f'width="{L}" height="{H}" font-family="DejaVu Sans, Verdana, sans-serif">',
         f'<rect width="{L}" height="{H}" fill="#ffffff"/>',
         f'<text x="40" y="48" font-size="22" font-weight="700" fill="{ENCRE}">'
         f'{e(vue["titre"])}</text>',
         f'<rect x="{fx}" y="{fy}" width="{fl}" height="{fh}" fill="none" '
         f'stroke="{TRAIT}" stroke-width="1.6"/>',
         f'<text x="{fx + fl / 2:.0f}" y="{fy + 30}" text-anchor="middle" '
         f'font-size="15" font-weight="700" fill="{TRAIT}">{e(nom)}</text>']
    for l in liens:
        s.append(lien(l))
    for element in elements.values():
        s.append(cas(element) if isinstance(element, Cas) else acteur(element))
    lx, ly = vue.get("legende", (40, H - 190))
    s.append(legende(lx, ly))
    s.append("</svg>")
    return "\n".join(s)
