"""Lecture du BD100 : shapefile ou GeoJSON, sans dépendance lourde.

Le BD100 est la base de données géographiques au 1/100 000 de la
Foiben-Taosarintanin'i Madagasikara. Il se distribue le plus souvent en
shapefiles — un jeu de fichiers .shp / .dbf / .shx par couche — et parfois en
GeoJSON. Les deux sont lus ici.

Pas de GDAL ni de GeoDjango : sur un poste Windows, les installer transforme
une mise en route de dix minutes en après-midi perdue. `pyshp` est du Python
pur et se pose avec pip ; le GeoJSON se lit avec la bibliothèque standard.

Les noms de colonnes varient d'une édition du BD100 à l'autre, et d'une
couche à l'autre : REGION, ADM1_FR, NOM, NAME… Le lecteur essaie donc une
liste de noms probables, et l'opérateur peut toujours imposer le sien.

Partout ici, un point s'écrit (latitude, longitude), comme sur un GPS et comme
dans les modèles. Le GeoJSON et le shapefile écrivent l'inverse : la
conversion se fait à la lecture, une fois, et plus personne n'y pense ensuite.
"""
import json
import math
import pathlib

# Noms de colonnes rencontrés dans les diffusions du BD100 et dans les jeux
# dérivés (découpage administratif de l'INSTAT, exports HDX, OCHA).
CHAMPS_NOM = [
    "NOM", "Nom", "nom", "NAME", "Name", "name", "LIBELLE", "Libelle",
    "REGION", "Region", "DISTRICT", "District", "COMMUNE", "Commune",
    "FOKONTANY", "Fokontany", "ADM1_FR", "ADM2_FR", "ADM3_FR", "ADM4_FR",
    "ADM1_EN", "ADM2_EN", "ADM3_EN", "ADM4_EN", "NOM_REGION", "NOM_DISTRI",
    "NOM_COMMUN", "NOM_FKT", "NOMREG", "NOMDIST", "NOMCOM",
]
CHAMPS_CODE = [
    "CODE", "Code", "code", "PCODE", "Pcode", "pcode", "ADM1_PCODE",
    "ADM2_PCODE", "ADM3_PCODE", "ADM4_PCODE", "COD_REG", "COD_DIST",
    "COD_COM", "COD_FKT", "ID", "OBJECTID",
]
CHAMPS_PARENT = [
    "PARENT", "Parent", "ADM1_FR", "ADM2_FR", "ADM3_FR", "ADM1_PCODE",
    "ADM2_PCODE", "ADM3_PCODE", "REGION", "Region", "DISTRICT", "District",
    "COMMUNE", "Commune", "NOM_REGION", "NOM_DISTRI", "NOM_COMMUN",
]


class BD100Illisible(Exception):
    """Le fichier n'a pas pu être lu, avec une raison en clair."""


def premier_champ(proprietes, candidats, impose=None):
    """Première colonne renseignée parmi les candidats, ou celle imposée."""
    if impose:
        valeur = proprietes.get(impose)
        return str(valeur).strip() if valeur not in (None, "") else None
    for nom in candidats:
        valeur = proprietes.get(nom)
        if valeur not in (None, ""):
            texte = str(valeur).strip()
            if texte:
                return texte
    return None


def _anneaux_depuis_geojson(geometrie):
    """Anneaux [(lat, lon), …] d'un Polygon ou MultiPolygon GeoJSON.

    Seuls les anneaux extérieurs sont gardés. Les trous — un lac au milieu
    d'une commune — ne changent rien à la question posée ici, qui est de
    savoir si une parcelle tombe dans la bonne commune, et les garder
    doublerait le volume pour rien.
    """
    if not geometrie:
        return []
    type_geo = geometrie.get("type")
    coordonnees = geometrie.get("coordinates") or []
    if type_geo == "Polygon":
        polygones = [coordonnees]
    elif type_geo == "MultiPolygon":
        polygones = coordonnees
    else:
        return []
    anneaux = []
    for polygone in polygones:
        if not polygone:
            continue
        exterieur = polygone[0]
        anneau = [[float(point[1]), float(point[0])] for point in exterieur
                  if point and len(point) >= 2]
        if len(anneau) >= 3:
            anneaux.append(anneau)
    return anneaux


def lire_geojson(chemin):
    """Entités d'un fichier GeoJSON : (propriétés, anneaux)."""
    donnees = json.loads(pathlib.Path(chemin).read_text(encoding="utf-8"))
    entites = donnees.get("features") if isinstance(donnees, dict) else None
    if entites is None:
        raise BD100Illisible(
            f"{chemin} ne ressemble pas à un GeoJSON : pas de liste « features ».")
    for entite in entites:
        yield (entite.get("properties") or {},
               _anneaux_depuis_geojson(entite.get("geometry")))


def lire_shapefile(chemin):
    """Entités d'un shapefile : (propriétés, anneaux).

    Les .dbf du BD100 sont souvent encodés en latin-1 ; `pyshp` suppose de
    l'UTF-8 et s'arrête sur le premier accent. On lui demande donc de ne pas
    échouer là-dessus : un nom mal accentué se corrige, un import interrompu
    ne se corrige pas.
    """
    try:
        import shapefile
    except ImportError as erreur:
        raise BD100Illisible(
            "La lecture des shapefiles demande la bibliothèque pyshp. "
            "Installez-la avec « pip install pyshp », ou convertissez le "
            "BD100 en GeoJSON avant l'import.") from erreur

    lecteur = shapefile.Reader(str(chemin), encoding="utf-8",
                               encodingErrors="replace")
    champs = [champ[0] for champ in lecteur.fields[1:]]
    for forme, enregistrement in zip(lecteur.shapes(), lecteur.records()):
        proprietes = dict(zip(champs, list(enregistrement)))
        yield proprietes, _anneaux_depuis_forme(forme)


def _anneaux_depuis_forme(forme):
    """Anneaux d'une forme pyshp, découpés selon ses parties."""
    points = getattr(forme, "points", None)
    if not points:
        return []
    bornes = list(getattr(forme, "parts", [0])) + [len(points)]
    anneaux = []
    for debut, fin in zip(bornes, bornes[1:]):
        anneau = [[float(point[1]), float(point[0])] for point in points[debut:fin]]
        if len(anneau) >= 3:
            anneaux.append(anneau)
    return anneaux


def lire(chemin):
    """Lit un fichier BD100, quel que soit son format."""
    chemin = pathlib.Path(chemin)
    if not chemin.exists():
        raise BD100Illisible(f"Fichier introuvable : {chemin}")
    suffixe = chemin.suffix.lower()
    if suffixe in (".geojson", ".json"):
        return lire_geojson(chemin)
    if suffixe == ".shp":
        return lire_shapefile(chemin)
    raise BD100Illisible(
        f"Format non reconnu : {suffixe or 'sans extension'}. "
        "Attendu : .shp, .geojson ou .json.")


# -- Allègement des contours ------------------------------------------------

def simplifier(anneau, tolerance_degres=0.002):
    """Ramène un anneau à ses points significatifs (Douglas-Peucker).

    Une commune du BD100 peut compter plusieurs milliers de sommets. Tracée
    sur quelques centimètres d'écran, elle en demande quelques dizaines. La
    tolérance par défaut, deux millièmes de degré, vaut environ deux cents
    mètres : invisible à l'échelle d'une carte régionale, et sans effet sur le
    calcul d'appartenance, qui lui travaille sur le contour d'origine.
    """
    if len(anneau) <= 4:
        return anneau

    def distance_au_segment(point, debut, fin):
        (y, x), (y1, x1), (y2, x2) = point, debut, fin
        dy, dx = y2 - y1, x2 - x1
        if dy == 0 and dx == 0:
            return math.hypot(y - y1, x - x1)
        # Distance perpendiculaire du point à la droite (début, fin).
        return abs(dx * (y1 - y) - (x1 - x) * dy) / math.hypot(dy, dx)

    def recurse(points):
        if len(points) < 3:
            return points
        debut, fin = points[0], points[-1]
        pire, indice = 0.0, 0
        for position in range(1, len(points) - 1):
            ecart = distance_au_segment(points[position], debut, fin)
            if ecart > pire:
                pire, indice = ecart, position
        if pire <= tolerance_degres:
            return [debut, fin]
        gauche = recurse(points[:indice + 1])
        droite = recurse(points[indice:])
        return gauche[:-1] + droite

    # L'anneau est traité comme une ligne ouverte, puis refermé.
    ouvert = anneau[:-1] if anneau[0] == anneau[-1] else anneau
    allege = recurse(ouvert)
    return allege if len(allege) >= 3 else anneau


def centre(anneaux):
    """Centre approché d'un ensemble d'anneaux, pour poser une étiquette."""
    points = [point for anneau in anneaux for point in anneau]
    if not points:
        return None
    latitudes = [point[0] for point in points]
    longitudes = [point[1] for point in points]
    return (round(sum(latitudes) / len(latitudes), 5),
            round(sum(longitudes) / len(longitudes), 5))


def dans_anneaux(anneaux, latitude, longitude):
    """Le point tombe-t-il dans l'un des anneaux ? (lancer de rayon)"""
    from apps.semences.geo import dans_contour

    return any(dans_contour(anneau, latitude, longitude) for anneau in anneaux)
