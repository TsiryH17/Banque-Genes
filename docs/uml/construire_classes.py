# -*- coding: utf-8 -*-
"""Construit les trois vues du diagramme de classes.

    python3 construire_classes.py [dossier]   # écrit les trois SVG

Le routeur garantit qu'aucune ligne n'en croise une autre : le script sort en
erreur dès qu'un lien n'est pas routable ou qu'un défaut subsiste.
"""
import pathlib
import sys

from svg import document
from vues import VUES, monter

RACINE = pathlib.Path(__file__).resolve().parent
SORTIE = (pathlib.Path(sys.argv[1]) if len(sys.argv) > 1
          else (RACINE / "sortie" if (RACINE / "sortie").is_dir() else RACINE))
NOMS = ["Diagramme-de-classes-01-conservation-distribution",
        "Diagramme-de-classes-02-ventes",
        "Diagramme-de-classes-03-noyau"]


def construire():
    SORTIE.mkdir(exist_ok=True)
    defaillant = False
    for vue, nom in zip(VUES, NOMS):
        boites, liens, echecs, defauts = monter(vue)
        etat = "OK" if not (echecs or defauts) else "DÉFAUTS"
        print(f"[{etat}] {vue['titre']} : {len(boites)} classes, {len(liens)} liens")
        for d in (list(echecs) + defauts)[:10]:
            print("   ", d)
        defaillant = defaillant or bool(echecs or defauts)
        (SORTIE / f"{nom}.svg").write_text(document(vue, boites, liens),
                                           encoding="utf-8")
    return 1 if defaillant else 0


if __name__ == "__main__":
    sys.exit(construire())
