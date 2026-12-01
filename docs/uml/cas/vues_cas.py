# -*- coding: utf-8 -*-
"""Les trois vues du diagramme de cas d'utilisation.

Même découpage que le diagramme de classes : espace public, conservation,
ventes et administration. Les acteurs sont hors de la frontière du système,
les cas d'utilisation dedans.
"""
import sys
sys.path.insert(0, "/home/claude/uml/cas")

from formes import Acteur, Cas, controler

ASSOC, INCLUDE, EXTEND, GENER = "association", "include", "extend", "generalisation"


def monter(vue):
    elements = {}
    for nom, (x, y, sous) in vue["acteurs"].items():
        elements[nom] = Acteur(nom, x, y, sous)
    for nom, (cx, cy) in vue["cas"].items():
        elements[nom] = Cas(nom, cx, cy)

    liens = []
    for ident, source, cible, type_ in vue["liens"]:
        a, b = elements[source], elements[cible]
        if isinstance(a, Acteur) and isinstance(b, Acteur):
            # Généralisation entre acteurs : trait vertical entre les deux
            # bonshommes, pointe du côté de l'acteur général.
            haut, bas = (b, a) if b.y < a.y else (a, b)
            p1 = (bas.x, bas.y - 6)
            p2 = (haut.x, haut.y + Acteur.HAUTEUR + 22)
            if a is haut:
                p1, p2 = p2, p1
        elif isinstance(a, Acteur):
            cote = "d" if b.cx > a.x else "g"
            p1 = a.ancre(cote)
            p2 = b.bord(p1)
        elif isinstance(b, Acteur):
            cote = "d" if a.cx > b.x else "g"
            p2 = b.ancre(cote)
            p1 = a.bord(p2)
        else:
            p1 = a.bord((b.cx, b.cy))
            p2 = b.bord((a.cx, a.cy))
        liens.append(dict(id=ident, source=source, cible=cible, type=type_,
                          points=[p1, p2]))
    return elements, liens, controler(liens, elements)


# ---------------------------------------------------------------------------
VUE_PUBLIC = dict(
    titre="Cas d'utilisation — espace public",
    canevas=(2180, 1520),
    frontiere=(600, 120, 1120, 1180, "Plateforme — site public"),
    acteurs={
        "Client":    (300, 380, "acheteur"),
        "Chercheur": (300, 940, "externe"),
        "Passerelle SMS / courriel": (1930, 600, ""),
        "Gestionnaire\nde collection": (1930, 1290, ""),
    },
    cas={
        "Parcourir la boutique":            (900, 230),
        "Consulter la fiche variété":       (1300, 310),
        "Partager un produit":              (1300, 430),
        "Passer une commande":              (900, 600),
        "Suivre sa commande":               (900, 790),
        "Télécharger la facture":           (1300, 870),
        "Consulter le catalogue scientifique": (900, 1000),
        "Demander du matériel génétique":   (900, 1180),
        "Déterminer le régime d'accord":    (1380, 1180),
    },
    liens=[
        ("P1", "Client", "Parcourir la boutique", ASSOC),
        ("P2", "Client", "Passer une commande", ASSOC),
        ("P3", "Client", "Suivre sa commande", ASSOC),
        ("P4", "Consulter la fiche variété", "Parcourir la boutique", EXTEND),
        ("P5", "Partager un produit", "Consulter la fiche variété", EXTEND),
        ("P6", "Télécharger la facture", "Suivre sa commande", EXTEND),
        ("P7", "Chercheur", "Consulter le catalogue scientifique", ASSOC),
        ("P8", "Chercheur", "Demander du matériel génétique", ASSOC),
        ("P9", "Demander du matériel génétique", "Déterminer le régime d'accord", INCLUDE),
        ("P10", "Passer une commande", "Passerelle SMS / courriel", ASSOC),
        ("P11", "Demander du matériel génétique", "Gestionnaire\nde collection", ASSOC),
    ],
)

# ---------------------------------------------------------------------------
VUE_CONSERVATION = dict(
    titre="Cas d'utilisation — conservation",
    canevas=(2260, 1740),
    legende=(40, 1570),
    frontiere=(620, 120, 1180, 1400, "Plateforme — espace interne"),
    acteurs={
        "Technicien":   (300, 300, ""),
        "Gestionnaire de collection": (300, 760, "« curateur »"),
        "Direction":    (300, 1400, ""),
        "Imprimante":   (2030, 1090, ""),
    },
    cas={
        "Importer un fichier Excel":        (920, 230),
        "Vérifier sans enregistrer":        (1420, 230),
        "Saisir un lot":                    (920, 390),
        "Saisir un test de viabilité":      (920, 540),
        "Bloquer le lot sous le seuil":     (1430, 540),
        "Saisir une observation":           (920, 690),
        "Scanner une étiquette":            (920, 840),
        "Créer une accession":              (920, 990),
        "Imprimer une étiquette":           (1430, 1090),
        "Sortir du matériel":               (920, 1140),
        "Planifier une régénération":       (920, 1290),
        "Consulter le journal d'audit":     (920, 1440),
    },
    liens=[
        ("C1", "Technicien", "Importer un fichier Excel", ASSOC),
        ("C2", "Technicien", "Saisir un lot", ASSOC),
        ("C3", "Technicien", "Saisir un test de viabilité", ASSOC),
        ("C4", "Technicien", "Saisir une observation", ASSOC),
        ("C5", "Technicien", "Scanner une étiquette", ASSOC),
        ("C6", "Importer un fichier Excel", "Vérifier sans enregistrer", INCLUDE),
        ("C7", "Bloquer le lot sous le seuil", "Saisir un test de viabilité", EXTEND),
        ("C8", "Gestionnaire de collection", "Technicien", GENER),
        ("C9", "Gestionnaire de collection", "Créer une accession", ASSOC),
        ("C10", "Gestionnaire de collection", "Sortir du matériel", ASSOC),
        ("C11", "Gestionnaire de collection", "Planifier une régénération", ASSOC),
        ("C12", "Créer une accession", "Imprimer une étiquette", INCLUDE),
        ("C13", "Imprimer une étiquette", "Imprimante", ASSOC),
        ("C14", "Direction", "Consulter le journal d'audit", ASSOC),
    ],
)

# ---------------------------------------------------------------------------
VUE_VENTES = dict(
    titre="Cas d'utilisation — ventes et administration",
    canevas=(2320, 1740),
    legende=(40, 1570),
    frontiere=(620, 120, 1200, 1310, "Plateforme — espace interne"),
    acteurs={
        "Responsable commercial": (300, 330, ""),
        "Administrateur":         (300, 880, ""),
        "Direction":              (300, 1290, ""),
        "Tâche planifiée":        (2080, 1270, "« temps »"),
        "Passerelle SMS / courriel": (2080, 420, ""),
    },
    cas={
        "Publier un produit":              (930, 230),
        "Gérer les zones de livraison":    (930, 380),
        "Enregistrer un paiement":         (930, 530),
        "Préparer une commande":           (930, 680),
        "Décompter le stock":              (1450, 680),
        "Ouvrir un compte":                (930, 840),
        "Générer un mot de passe provisoire": (1470, 840),
        "Valider une demande d'accès":     (930, 1000),
        "Choisir le rôle et le périmètre": (1470, 1000),
        "Gérer les référentiels":          (930, 1150),
        "Envoyer les alertes du lundi":    (1450, 1270),
        "Consulter les statistiques":      (930, 1290),
    },
    liens=[
        ("S1", "Responsable commercial", "Publier un produit", ASSOC),
        ("S2", "Responsable commercial", "Gérer les zones de livraison", ASSOC),
        ("S3", "Responsable commercial", "Enregistrer un paiement", ASSOC),
        ("S4", "Responsable commercial", "Préparer une commande", ASSOC),
        ("S5", "Préparer une commande", "Décompter le stock", INCLUDE),
        ("S6", "Préparer une commande", "Passerelle SMS / courriel", ASSOC),
        ("S7", "Administrateur", "Ouvrir un compte", ASSOC),
        ("S8", "Ouvrir un compte", "Générer un mot de passe provisoire", INCLUDE),
        ("S9", "Administrateur", "Valider une demande d'accès", ASSOC),
        ("S10", "Valider une demande d'accès", "Choisir le rôle et le périmètre", INCLUDE),
        ("S11", "Administrateur", "Gérer les référentiels", ASSOC),
        ("S12", "Direction", "Consulter les statistiques", ASSOC),
        ("S13", "Tâche planifiée", "Envoyer les alertes du lundi", ASSOC),
        ("S14", "Envoyer les alertes du lundi", "Passerelle SMS / courriel", ASSOC),
    ],
)

VUES = [VUE_PUBLIC, VUE_CONSERVATION, VUE_VENTES]

if __name__ == "__main__":
    for vue in VUES:
        elements, liens, defauts = monter(vue)
        etat = "OK" if not defauts else "À CORRIGER"
        print(f"[{etat}] {vue['titre']} : "
              f"{sum(1 for e in elements.values() if isinstance(e, Acteur))} acteurs, "
              f"{sum(1 for e in elements.values() if isinstance(e, Cas))} cas, "
              f"{len(liens)} liens")
        for d in defauts[:12]:
            print("   ", d)
