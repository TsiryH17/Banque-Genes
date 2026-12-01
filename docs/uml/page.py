# -*- coding: utf-8 -*-
"""Assemble les six vues UML en une page HTML consultable hors ligne.

    python3 page.py [dossier]   # écrit diagrammes-uml.html
"""
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parent
SORTIE = (pathlib.Path(sys.argv[1]) if len(sys.argv) > 1
          else (RACINE / "sortie" if (RACINE / "sortie").is_dir() else RACINE))

VUES = [
    ("Cas d'utilisation", [
        ("cas-public", "Espace public", "Cas-utilisation-01-espace-public.svg"),
        ("cas-conservation", "Conservation", "Cas-utilisation-02-conservation.svg"),
        ("cas-ventes", "Ventes et administration",
         "Cas-utilisation-03-ventes-administration.svg"),
    ]),
    ("Classes", [
        ("cls-conservation", "Conservation et distribution",
         "Diagramme-de-classes-01-conservation-distribution.svg"),
        ("cls-ventes", "Ventes", "Diagramme-de-classes-02-ventes.svg"),
        ("cls-noyau", "Noyau", "Diagramme-de-classes-03-noyau.svg"),
    ]),
]

GABARIT = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Diagrammes UML — Banque de gènes FOFIFA</title>
<style>
  :root {{ --encre:#14120e; --panneau:#1b2620; --trait:#2a3730;
          --texte:#eef3ee; --faible:#8ea096; --ambre:#ffa73c; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--encre); color:var(--texte);
         font-family:"Hanken Grotesk",Arial,sans-serif; }}
  header {{ padding:22px 28px 0; }}
  h1 {{ margin:0; font-size:24px; letter-spacing:-0.02em; }}
  .sous {{ color:var(--faible); font-size:14px; margin:6px 0 0; max-width:820px;
          line-height:1.5; }}
  .barre {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center;
           padding:18px 28px 0; }}
  .groupe {{ color:var(--faible); font-size:11.5px; letter-spacing:0.09em;
            text-transform:uppercase; margin-left:8px; }}
  .groupe:first-child {{ margin-left:0; }}
  .onglet {{ border:1px solid var(--trait); background:var(--panneau);
            color:var(--texte); font:inherit; font-size:14px; padding:9px 16px;
            border-radius:999px; cursor:pointer; }}
  .onglet:hover {{ border-color:var(--ambre); }}
  .onglet.actif {{ background:var(--ambre); color:#2a1703; font-weight:700;
                  border-color:var(--ambre); }}
  .outils {{ display:flex; gap:10px; align-items:center; padding:14px 28px 0;
            color:var(--faible); font-size:13px; }}
  .outils button {{ border:1px solid var(--trait); background:var(--panneau);
                   color:var(--texte); font:inherit; width:34px; height:34px;
                   border-radius:10px; cursor:pointer; font-size:16px; }}
  .cadre {{ margin:14px 28px 28px; border:1px solid var(--trait);
           border-radius:18px 18px 18px 6px; background:#ffffff;
           overflow:auto; height:calc(100vh - 250px); }}
  .vue {{ display:none; }}
  .vue.actif {{ display:block; }}
  .toile {{ transform-origin:0 0; }}
  .toile svg {{ display:block; }}
  @media print {{
    body {{ background:#fff; color:#000; }}
    header, .barre, .outils {{ display:none; }}
    .cadre {{ height:auto; border:0; margin:0; overflow:visible; }}
    .vue {{ display:block !important; page-break-after:always; }}
  }}
</style>
</head>
<body>
<header>
  <h1>Diagrammes UML — Banque de gènes FOFIFA</h1>
  <p class="sous">Relevés sur le code de l'application. Chaque famille est
  découpée en trois vues par paquet : au-delà d'une vingtaine d'éléments, un
  seul canevas impose des croisements. Une même classe ou un même acteur peut
  figurer sur plusieurs vues. Aucune ligne n'en croise une autre.</p>
</header>
<div class="barre">{barre}</div>
<div class="outils">
  <button id="moins" title="Réduire">−</button>
  <button id="plus" title="Agrandir">+</button>
  <button id="ajuster" title="Ajuster à la largeur">◻</button>
  <span id="niveau">100 %</span>
</div>
<div class="cadre" id="cadre">{toiles}</div>
<script>
  var echelle = 1;
  function appliquer() {{
    document.querySelectorAll('.toile').forEach(function (t) {{
      t.style.transform = 'scale(' + echelle + ')';
      var svg = t.querySelector('svg');
      if (svg) {{
        var vb = svg.getAttribute('viewBox').split(' ');
        t.style.width = (vb[2] * echelle) + 'px';
        t.style.height = (vb[3] * echelle) + 'px';
      }}
    }});
    document.getElementById('niveau').textContent = Math.round(echelle * 100) + ' %';
  }}
  function ajuster() {{
    var vue = document.querySelector('.vue.actif svg');
    if (!vue) return;
    echelle = (document.getElementById('cadre').clientWidth - 24)
              / vue.getAttribute('viewBox').split(' ')[2];
    appliquer();
  }}
  document.getElementById('plus').onclick = function () {{
    echelle = Math.min(3, echelle * 1.25); appliquer(); }};
  document.getElementById('moins').onclick = function () {{
    echelle = Math.max(0.1, echelle / 1.25); appliquer(); }};
  document.getElementById('ajuster').onclick = ajuster;
  document.querySelectorAll('.onglet').forEach(function (b) {{
    b.onclick = function () {{
      document.querySelectorAll('.onglet').forEach(function (x) {{
        x.classList.remove('actif'); }});
      document.querySelectorAll('.vue').forEach(function (x) {{
        x.classList.remove('actif'); }});
      b.classList.add('actif');
      document.getElementById(b.dataset.vue).classList.add('actif');
      ajuster();
    }};
  }});
  window.addEventListener('load', ajuster);
  window.addEventListener('resize', ajuster);
</script>
</body>
</html>
"""


def _svg(fichier):
    t = (SORTIE / fichier).read_text(encoding="utf-8")
    t = t[t.index("<svg"):]
    # La page gère elle-même les dimensions : on ne garde que le viewBox.
    return re.sub(r'\s(?:width|height)="[\d.]+"', "", t, count=2)


def construire():
    barre, toiles, premier = [], [], True
    for groupe, entrees in VUES:
        barre.append(f'<span class="groupe">{groupe.replace(chr(39), "&#x27;")}</span>')
        for ident, etiquette, fichier in entrees:
            actif = " actif" if premier else ""
            barre.append(f'<button class="onglet{actif}" data-vue="{ident}">'
                         f'{etiquette}</button>')
            toiles.append(f'<div class="vue{actif}" id="{ident}">'
                          f'<div class="toile">{_svg(fichier)}</div></div>')
            premier = False
    page = GABARIT.format(barre="".join(barre), toiles="".join(toiles))
    cible = SORTIE / "diagrammes-uml.html"
    cible.write_text(page, encoding="utf-8")
    print(f"{cible.name} : {len(page.encode('utf-8'))} octets, "
          f"{sum(len(e) for _, e in VUES)} vues")


if __name__ == "__main__":
    construire()
