"""Lecture du BD100 déjà projeté, tel que FOFIPATRIM le conserve.

FOFIPATRIM range tout le découpage dans un seul `bd100.json.gz` : quatre
niveaux, 19 169 entités, contours écrits en chemins SVG. Mais ces contours
ne sont pas en degrés : ils ont été projetés une fois pour toutes dans le
repère 252 x 500 de la carte, par une équirectangulaire centrée sur 19,8° S.

    x = 34,45399 x longitude - 1488,2672
    y = -36,61606 x latitude  - 437,2273

C'est une affinité, donc elle s'inverse exactement — aucune approximation
n'est introduite en revenant aux degrés. Vérification faite sur les 22
régions : l'étendue obtenue est lon 43,1784 .. 50,4867 et lat -25,6070 ..
-11,9518, soit Madagascar au quatre-millième de degré près.

Ce que l'inversion ne rend pas, en revanche, c'est la précision perdue en
amont : FOFIPATRIM a simplifié les contours pour les afficher, avec une
tolérance qui dépend du niveau. Converties en mètres, ces tolérances valent
environ 45 m pour un fokontany et 240 m pour une commune. Une parcelle plus
proche que cela d'une limite peut donc être jugée du mauvais côté. C'est
acceptable pour détecter une commune saisie de travers, pas pour arbitrer un
litige de bornage ; `Zone.source` garde la trace de cette provenance.

Deux particularités du fichier :

- le code d'un fokontany est local à sa commune (« 001 » revient 1 576 fois),
  d'où un code composé `commune-fokontany` à l'import ;
- une entité peut avoir plusieurs anneaux, et le centre fourni par le fichier
  tombe parfois hors du plus grand d'entre eux. Tous les anneaux sont gardés.
"""
import gzip
import json
import re

# Coefficients de la projection de FOFIPATRIM, et leur inverse.
X_PAR_LON, X_ORIGINE = 34.45399, -1488.2672
Y_PAR_LAT, Y_ORIGINE = -36.61606, -437.2273

NIVEAUX_ATTENDUS = ("REGION", "DISTRICT", "COMMUNE", "FOKONTANY")

_NOMBRE = re.compile(r"-?\d+(?:\.\d+)?")


class FichierIllisible(Exception):
    """Le fichier n'a pas la forme attendue."""


def vers_degres(x, y):
    """Repère de la carte -> (latitude, longitude)."""
    return ((y - Y_ORIGINE) / Y_PAR_LAT, (x - X_ORIGINE) / X_PAR_LON)


def anneaux_depuis_chemin(chemin_svg):
    """Découpe un attribut `d` en anneaux de points (latitude, longitude).

    Les chemins du fichier n'emploient que M et L, avec des coordonnées
    absolues. Chaque M ouvre un anneau : une entité en plusieurs morceaux —
    une île, une commune coupée en deux — en compte plusieurs.
    """
    anneaux = []
    for morceau in (chemin_svg or "").split("M"):
        morceau = morceau.strip()
        if not morceau:
            continue
        valeurs = [float(n) for n in _NOMBRE.findall(morceau)]
        points = [vers_degres(valeurs[i], valeurs[i + 1])
                  for i in range(0, len(valeurs) - 1, 2)]
        if len(points) >= 3:
            anneaux.append(points)
    return anneaux


def ouvrir(chemin):
    """Charge le JSON, qu'il soit compressé ou non."""
    try:
        if str(chemin).endswith(".gz"):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                donnees = json.load(f)
        else:
            with open(chemin, "r", encoding="utf-8") as f:
                donnees = json.load(f)
    except OSError as erreur:
        raise FichierIllisible(f"Lecture impossible : {erreur}") from erreur
    except (json.JSONDecodeError, UnicodeDecodeError) as erreur:
        raise FichierIllisible(
            f"Ce fichier n'est pas du JSON valide : {erreur}") from erreur

    if not isinstance(donnees, dict) or "niveaux" not in donnees:
        raise FichierIllisible(
            "Fichier inattendu : il manque la clé « niveaux ». Ce lecteur "
            "attend le bd100.json.gz de FOFIPATRIM ; pour un shapefile ou un "
            "GeoJSON du FTM, utilisez plutôt « importer_bd100 ».")

    manquants = [n for n in NIVEAUX_ATTENDUS if n not in donnees["niveaux"]]
    if manquants:
        raise FichierIllisible(
            "Niveaux absents du fichier : " + ", ".join(manquants))
    return donnees


def lire(chemin):
    """Renvoie (meta, {niveau: [entités]}).

    Chaque entité : code, nom, parent, anneaux, latitude, longitude.
    """
    donnees = ouvrir(chemin)
    sortie = {}
    for niveau in NIVEAUX_ATTENDUS:
        entites = []
        for brute in donnees["niveaux"][niveau]:
            anneaux = anneaux_depuis_chemin(brute.get("d"))
            entites.append({
                "code": str(brute.get("code") or "").strip(),
                "nom": (brute.get("nom") or "").strip(),
                "parent": (str(brute["parent"]).strip()
                           if brute.get("parent") else None),
                "anneaux": anneaux,
                "latitude": brute.get("lat"),
                "longitude": brute.get("lon"),
            })
        sortie[niveau] = entites
    return donnees.get("meta", {}), sortie
