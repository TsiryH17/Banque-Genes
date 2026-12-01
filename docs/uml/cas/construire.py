# -*- coding: utf-8 -*-
"""Construit les trois vues du diagramme de cas d'utilisation.

    python3 construire.py [dossier]   # écrit les trois SVG

Chaque vue est contrôlée géométriquement : le script sort en erreur dès
qu'une ligne en croise une autre ou traverse une ellipse.
"""
import pathlib
import sys

from formes import Acteur
from svg_cas import document
from vues_cas import VUES, monter

_BASE = pathlib.Path(__file__).resolve().parent.parent
SORTIE = (pathlib.Path(sys.argv[1]) if len(sys.argv) > 1
          else (_BASE / "sortie" if (_BASE / "sortie").is_dir() else _BASE))
NOMS = ["Cas-utilisation-01-espace-public",
        "Cas-utilisation-02-conservation",
        "Cas-utilisation-03-ventes-administration"]


def construire():
    SORTIE.mkdir(exist_ok=True)
    defaillant = False
    for vue, nom in zip(VUES, NOMS):
        elements, liens, defauts = monter(vue)
        acteurs = sum(1 for v in elements.values() if isinstance(v, Acteur))
        etat = "OK" if not defauts else "DÉFAUTS"
        print(f"[{etat}] {vue['titre']} : {acteurs} acteurs, "
              f"{len(elements) - acteurs} cas, {len(liens)} liens")
        for d in defauts[:10]:
            print("   ", d)
        defaillant = defaillant or bool(defauts)
        (SORTIE / f"{nom}.svg").write_text(document(vue, elements, liens),
                                           encoding="utf-8")
    return 1 if defaillant else 0


if __name__ == "__main__":
    sys.exit(construire())
