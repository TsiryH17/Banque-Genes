# -*- coding: utf-8 -*-
"""Trois vues du même modèle.

Un diagramme de classes est une projection du modèle, pas le modèle entier :
UML l'admet, et au-delà d'une vingtaine de classes c'est la seule façon de
rester lisible. Une même classe peut figurer sur plusieurs vues.

Le découpage suit les paquets. Chaque vue est tracée séparément, et chacune
est vérifiée sans aucun croisement ni traversée.
"""
import sys
sys.path.insert(0, "/home/claude/uml")

from modele import CLASSES
from rendu import Boite, controler
from routeur import Grille, router, simplifier

A, C, G = "association", "composition", "generalisation"


def monter(vue):
    """Construit les boîtes, route les liens, contrôle la géométrie."""
    boites = {nom: Boite(nom, CLASSES[nom], *pos, largeur=vue["largeurs"].get(nom),
                         stereotype=vue.get("stereotypes", {}).get(nom))
              for nom, pos in vue["positions"].items()}
    grille = Grille(vue["canevas"][0], vue["canevas"][1], boites)

    liens, echecs = [], []
    for pose in vue.get("manuels", lambda b: [])(boites):
        grille.reserver(pose["points"], pose["id"])
        liens.append(pose)

    priorites = vue.get("priorites", {})

    def rang(spec):
        a = boites[spec[1]].ancre_abs(spec[2], spec[3])
        b = boites[spec[4]].ancre_abs(spec[5], spec[6])
        return (priorites.get(spec[0], 9), abs(a[0] - b[0]) + abs(a[1] - b[1]))

    for ident, src, cs, ds, cib, cc, dc, type_, m1, m2, role in sorted(
            vue["specs"], key=rang):
        depart = boites[src].ancre_abs(cs, ds)
        arrivee = boites[cib].ancre_abs(cc, dc)
        cases = router(grille, depart, cs, arrivee, cc, ident, {src, cib})
        if cases is None:
            echecs.append(ident)
            continue
        points = [depart] + simplifier(cases) + [arrivee]
        grille.reserver(points, ident)
        liens.append(dict(id=ident, source=src, cible=cib, type=type_,
                          m_src=m1, m_cible=m2, role=role, points=points))

    return boites, liens, echecs, controler(liens, boites)


# ---------------------------------------------------------------------------
# Vue 1 — Conservation et distribution
# ---------------------------------------------------------------------------
VUE_CONSERVATION = dict(
    titre="Conservation et distribution",
    canevas=(2500, 2150),
    legende=(1760, 780),
    largeurs={"Accession": 400, "Lot": 460, "Demande": 370},
    positions={
        "Partenaire":    (70, 170),
        "Taxon":         (430, 170),
        "Accession":     (830, 170),
        "Demande":       (1900, 170),
        "Descripteur":   (70, 420),
        "Observation":   (430, 470),
        "LigneDemande":  (1420, 620),
        "Site":          (70, 1010),
        "Emplacement":   (430, 1010),
        "Lot":           (830, 1010),
        "Mouvement":     (830, 1460),
        "TestViabilite": (830, 1670),
        "Regeneration":  (830, 1910),
    },
    specs=[
        ("V1", "Taxon", "d", 60, "Accession", "g", 60, A, "*", "1", "classée dans"),
        ("V2", "Observation", "d", 45, "Accession", "g", 330, C, "*", "1", ""),
        ("V3", "Observation", "g", 45, "Descripteur", "d", 70, A, "*", "1", "décrite par"),
        ("V4", "Site", "d", 40, "Accession", "g", 520, A, "*", "1", "site détenteur"),
        ("V5", "Emplacement", "g", 50, "Site", "d", 110, A, "*", "1", ""),
        ("V6", "Lot", "h", 50, "Accession", "b", 50, C, "*", "1", ""),
        ("V7", "Lot", "g", 90, "Emplacement", "d", 50, A, "*", "1", "rangé en"),
        ("V8", "Mouvement", "h", 50, "Lot", "b", 50, A, "*", "1", ""),
        ("V9", "TestViabilite", "d", 70, "Lot", "b", 170, C, "*", "1", ""),
        ("V10", "Regeneration", "d", 40, "Lot", "b", 270, A, "*", "1", "lot source"),
        ("V11", "Regeneration", "d", 120, "Lot", "b", 290, A, "0..1", "0..1", "lot produit"),
        ("V12", "LigneDemande", "d", 45, "Demande", "g", 320, C, "*", "1", ""),
        ("V13", "LigneDemande", "g", 45, "Accession", "d", 420, A, "*", "1", ""),
        ("V14", "LigneDemande", "b", 60, "Lot", "d", 240, A, "*", "0..1", "servie depuis"),
    ],
    priorites={"V9": 0, "V10": 1, "V11": 2, "V8": 3, "V14": 4, "V6": 5, "V7": 6},
    manuels=lambda b: [
        dict(id="V15", source="Emplacement", cible="Emplacement", type=C,
             m_src="*", m_cible="0..1", role="parent",
             points=[(b["Emplacement"].x + 70, b["Emplacement"].y),
                     (b["Emplacement"].x + 70, b["Emplacement"].y - 62),
                     (b["Emplacement"].x + 190, b["Emplacement"].y - 62),
                     (b["Emplacement"].x + 190, b["Emplacement"].y)]),
        dict(id="V16", source="Partenaire", cible="Accession", type=A,
             m_src="*", m_cible="0..1", role="collecteur",
             points=[(b["Partenaire"].x + 150, b["Partenaire"].y),
                     (b["Partenaire"].x + 150, 100), (b["Accession"].x + 170, 100),
                     (b["Accession"].x + 170, b["Accession"].y)]),
        dict(id="V17", source="Partenaire", cible="Accession", type=A,
             m_src="*", m_cible="0..1", role="donneur",
             points=[(b["Partenaire"].x + 210, b["Partenaire"].y),
                     (b["Partenaire"].x + 210, 130), (b["Accession"].x + 90, 130),
                     (b["Accession"].x + 90, b["Accession"].y)]),
        dict(id="V18", source="Demande", cible="Partenaire", type=A,
             m_src="*", m_cible="0..1", role="demandeur",
             points=[(b["Demande"].x + 120, b["Demande"].y), (b["Demande"].x + 120, 60),
                     (b["Partenaire"].x + 60, 60), (b["Partenaire"].x + 60, b["Partenaire"].y)]),
        dict(id="V19", source="Regeneration", cible="Emplacement", type=A,
             m_src="*", m_cible="0..1", role="parcelle",
             points=[(b["Regeneration"].x, b["Regeneration"].y + 60),
                     (520, b["Regeneration"].y + 60), (520, b["Emplacement"].y2)]),
    ],
)

# ---------------------------------------------------------------------------
# Vue 2 — Ventes
# ---------------------------------------------------------------------------
VUE_VENTES = dict(
    titre="Ventes",
    canevas=(2300, 1320),
    legende=(1760, 950),
    largeurs={"Commande": 540, "LigneCommande": 300, "Produit": 260},
    etiquettes={"AccessionRef2": "Accession", "LotRef": "Lot", "SiteRef2": "Site"},
    positions={
        "AccessionRef2": (70, 190),
        "LotRef":        (70, 420),
        "SiteRef2":      (70, 700),
        "Produit":       (620, 170),
        "LigneCommande": (980, 700),
        "Commande":      (1150, 170),
        "Client":        (1800, 170),
        "ZoneLivraison": (1800, 470),
        "Paiement":      (1800, 720),
    },
    specs=[
        ("W1", "Produit", "g", 60, "AccessionRef2", "d", 25, A, "*", "0..1", "origine"),
        ("W2", "Produit", "g", 220, "LotRef", "d", 25, A, "*", "0..1", "lot commercial"),
        ("W4", "LigneCommande", "g", 40, "Produit", "b", 180, A, "*", "1", ""),
        ("W5", "LigneCommande", "h", 60, "Commande", "b", 120, C, "*", "1", ""),
        ("W6", "Commande", "d", 60, "Client", "g", 60, A, "*", "1", ""),
        ("W8", "Commande", "d", 150, "ZoneLivraison", "g", 60, A, "*", "0..1", ""),
        ("W9", "Paiement", "g", 60, "Commande", "d", 240, A, "*", "1", ""),
    ],
    priorites={"W4": 0, "W5": 1},
    # Les deux liens vers le site de retrait traversent toute la vue : ils
    # passent par l'anneau du bas, voies imbriquées.
    manuels=lambda b: [
        dict(id="W3", source="Produit", cible="SiteRef2", type=A,
             m_src="*", m_cible="0..1", role="site de retrait",
             points=[(b["Produit"].x + 120, b["Produit"].y2),
                     (b["Produit"].x + 120, 1190), (40, 1190),
                     (40, b["SiteRef2"].y + 50), (b["SiteRef2"].x, b["SiteRef2"].y + 50)]),
        dict(id="W7", source="Commande", cible="SiteRef2", type=A,
             m_src="*", m_cible="0..1", role="site de retrait",
             points=[(b["Commande"].x + 340, b["Commande"].y2),
                     (b["Commande"].x + 340, 1250), (15, 1250),
                     (15, b["SiteRef2"].y + 25), (b["SiteRef2"].x, b["SiteRef2"].y + 25)]),
    ],
)

# ---------------------------------------------------------------------------
# Vue 3 — Noyau : héritage, imputation, traçabilité
# ---------------------------------------------------------------------------
# Les classes « actrices » ne sont rappelées que par leur nom : UML autorise
# une classe réduite à son compartiment de nom, et une même classe à figurer
# sur plusieurs diagrammes. On montre ici ce qu'elles doivent à l'utilisateur,
# pas ce qu'elles contiennent — leur contenu est sur les vues précédentes.
NOM_SEUL = {"attributs": [], "operations": []}
for _nom in ("AccessionRef", "TestViabiliteRef", "ObservationRef", "RegenerationRef",
             "MouvementRef", "DemandeRef", "PaiementRef", "ClientRef", "SiteRef",
             "LotRef", "SiteRef2", "AccessionRef2"):
    CLASSES[_nom] = dict(NOM_SEUL, paquet="noyau")

ETIQUETTES_COURTES = {
    "AccessionRef": "Accession", "TestViabiliteRef": "TestViabilite",
    "ObservationRef": "Observation", "RegenerationRef": "Regeneration",
    "LotRef": "Lot", "SiteRef2": "Site", "AccessionRef2": "Accession",
    "MouvementRef": "Mouvement", "DemandeRef": "Demande",
    "PaiementRef": "Paiement", "ClientRef": "Client", "SiteRef": "Site",
}

VUE_NOYAU = dict(
    titre="Noyau : héritage, imputation et traçabilité",
    canevas=(1760, 1400),
    legende=(60, 1100),
    largeurs={},
    etiquettes=ETIQUETTES_COURTES,
    positions={
        "ModeleHorodate":   (660, 90),
        "Utilisateur":      (660, 350),
        "AccessionRef":     (180, 370),
        "TestViabiliteRef": (180, 460),
        "ObservationRef":   (180, 550),
        "RegenerationRef":  (180, 640),
        "MouvementRef":     (1180, 370),
        "DemandeRef":       (1180, 460),
        "PaiementRef":      (1180, 550),
        "ClientRef":        (1180, 640),
        "SiteRef":          (60, 880),
        "JournalAudit":     (400, 880),
        "ImportFichier":    (860, 880),
        "LigneRejetee":     (1300, 1160),
    },
    specs=[
        ("N1", "ModeleHorodate", "b", 110, "Utilisateur", "h", 110, A, "*", "0..1",
         "créé / modifié par"),
        ("N2", "AccessionRef", "d", 25, "Utilisateur", "g", 40, A, "*", "0..1", "curateur"),
        ("N3", "TestViabiliteRef", "d", 25, "Utilisateur", "g", 110, A, "*", "0..1", "opérateur"),
        ("N4", "ObservationRef", "d", 25, "Utilisateur", "g", 180, A, "*", "0..1", "opérateur"),
        ("N5", "RegenerationRef", "d", 25, "Utilisateur", "g", 250, A, "*", "0..1", "responsable"),
        ("N6", "MouvementRef", "g", 25, "Utilisateur", "d", 40, A, "*", "0..1", "auteur du mouvement"),
        ("N7", "DemandeRef", "g", 25, "Utilisateur", "d", 110, A, "*", "0..1", "décideur"),
        ("N8", "PaiementRef", "g", 25, "Utilisateur", "d", 180, A, "*", "0..1", "enregistré par"),
        ("N9", "ClientRef", "g", 25, "Utilisateur", "d", 250, A, "0..1", "0..1", "compte"),
        ("N10", "SiteRef", "h", 60, "Utilisateur", "b", 40, A, "*", "*", "périmètre"),
        ("N11", "JournalAudit", "h", 60, "Utilisateur", "b", 130, A, "*", "0..1", "auteur"),
        ("N12", "ImportFichier", "h", 60, "Utilisateur", "b", 230, A, "*", "0..1", "déposé par"),
        ("N13", "LigneRejetee", "h", 60, "ImportFichier", "b", 90, C, "*", "1", ""),
    ],
    priorites={"N10": 0, "N11": 1, "N12": 2},
    notes=[dict(
        texte=("« ModeleHorodate » est abstraite : elle n'existe jamais seule.\n"
               "Quinze classes en héritent, et reçoivent ainsi leurs quatre\n"
               "attributs de traçabilité (créé le, modifié le, créé par,\n"
               "modifié par) : Taxon, Site, Emplacement, Partenaire,\n"
               "Descripteur, Accession, Lot, TestViabilite, Regeneration,\n"
               "Observation, Demande, Produit, ZoneLivraison, Client,\n"
               "Commande."),
        x=1080, y=90, ancre=("ModeleHorodate", "d", 40))],
)

VUES = [VUE_CONSERVATION, VUE_VENTES, VUE_NOYAU]

if __name__ == "__main__":
    for vue in VUES:
        boites, liens, echecs, defauts = monter(vue)
        etat = "OK" if not echecs and not defauts else "À CORRIGER"
        print(f"[{etat}] {vue['titre']} : {len(boites)} classes, {len(liens)} liens")
        if echecs:
            print("   non routés :", echecs)
        for d in defauts[:10]:
            print("   ", d)
