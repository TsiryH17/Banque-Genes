"""Géométrie de terrain : distances et appartenance à une parcelle.

Pas de GeoDjango ici, volontairement. Il exige PostGIS et la bibliothèque
GEOS sur le serveur, ce qui transforme une installation de deux commandes en
chantier d'après-midi. Les deux seules questions posées par le suivi des
parcelles — « à quelle distance ? » et « dedans ou dehors ? » — se répondent
en vingt lignes, exactement, pour des parcelles de quelques hectares.

Les coordonnées circulent partout dans l'ordre (latitude, longitude), comme
sur un GPS de téléphone et comme dans les champs du modèle. Le GeoJSON, lui,
écrit l'inverse : la conversion se fait au seul endroit qui exporte.
"""
import math

# Rayon moyen terrestre (IUGG). Sur quelques kilomètres, la formule de
# haversine sur une sphère se trompe de moins d'un mètre : largement en
# dessous de la précision d'un GPS de téléphone, qui donne 5 à 20 m.
RAYON_TERRE_M = 6371008.8


def distance_m(lat1, lon1, lat2, lon2):
    """Distance en mètres entre deux points, arrondie au mètre."""
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = phi2 - phi1
    dlambda = math.radians(float(lon2) - float(lon1))
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    return round(2 * RAYON_TERRE_M * math.asin(min(1.0, math.sqrt(a))))


def contour_valide(contour):
    """Vrai si le contour est une liste utilisable de points (lat, lon).

    Trois sommets au minimum : avec deux, on a un segment, pas un champ.
    """
    if not isinstance(contour, (list, tuple)) or len(contour) < 3:
        return False
    for point in contour:
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            return False
        try:
            latitude, longitude = float(point[0]), float(point[1])
        except (TypeError, ValueError):
            return False
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return False
    return True


def dans_contour(contour, latitude, longitude):
    """Point dans le polygone, par lancer de rayon.

    On compte les côtés traversés par un rayon parti du point vers l'est :
    nombre impair, le point est dedans. Le calcul se fait en degrés, ce qui
    est juste tant que la parcelle ne chevauche pas le méridien 180° — aucun
    terrain malgache ne le fait.
    """
    if not contour_valide(contour):
        return False
    latitude, longitude = float(latitude), float(longitude)
    dedans = False
    nombre = len(contour)
    for indice in range(nombre):
        lat_a, lon_a = float(contour[indice][0]), float(contour[indice][1])
        lat_b, lon_b = float(contour[indice - 1][0]), float(contour[indice - 1][1])
        # Le côté coupe-t-il la latitude du point ? Comparaisons strictes d'un
        # côté, larges de l'autre, pour ne pas compter deux fois un sommet.
        if (lat_a > latitude) == (lat_b > latitude):
            continue
        # Longitude du croisement, par interpolation sur le côté.
        coupure = lon_a + (latitude - lat_a) * (lon_b - lon_a) / (lat_b - lat_a)
        if longitude < coupure:
            dedans = not dedans
    return dedans


def centre_du_contour(contour):
    """Centre du polygone, pour poser un repère sur la carte.

    Moyenne des sommets plutôt que centroïde pondéré par les aires : sur une
    parcelle à peu près convexe, l'écart ne se voit pas, et la formule ne
    s'effondre pas sur un contour mal saisi.
    """
    if not contour_valide(contour):
        return None
    latitudes = [float(point[0]) for point in contour]
    longitudes = [float(point[1]) for point in contour]
    return (round(sum(latitudes) / len(latitudes), 5),
            round(sum(longitudes) / len(longitudes), 5))


def en_geojson(contour):
    """Polygone GeoJSON, pour les outils cartographiques (ordre lon, lat)."""
    if not contour_valide(contour):
        return None
    anneau = [[float(point[1]), float(point[0])] for point in contour]
    if anneau[0] != anneau[-1]:
        anneau.append(anneau[0])
    return {"type": "Polygon", "coordinates": [anneau]}


def surface_ha(contour):
    """Surface d'un contour [[latitude, longitude], …], en hectares.

    Formule de l'excès sphérique, celle qu'emploient les outils de
    cartographie web : à l'échelle d'un champ, l'écart avec une mesure au
    sol tient dans la précision du GPS qui a servi à tracer. Renvoie None
    pour un contour invalide.
    """
    if not contour_valide(contour):
        return None
    points = [(math.radians(float(la)), math.radians(float(lo))) for la, lo in contour]
    if points[0] != points[-1]:
        points.append(points[0])
    total = 0.0
    for (la1, lo1), (la2, lo2) in zip(points, points[1:]):
        total += (lo2 - lo1) * (2 + math.sin(la1) + math.sin(la2))
    aire_m2 = abs(total) * RAYON_TERRE_M ** 2 / 2
    return aire_m2 / 10_000
