"""Charge le découpage complet depuis le bd100.json.gz de FOFIPATRIM.

    python manage.py importer_bd100_fofipatrim chemin/vers/bd100.json.gz

Une seule commande pour les quatre niveaux : le fichier les contient tous, et
sa hiérarchie est déjà cohérente — chaque district désigne sa région, chaque
fokontany sa commune, sans un seul parent introuvable. Rien à deviner, donc,
contrairement à un lot de shapefiles séparés : c'est tout l'intérêt de partir
du fichier que FOFIPATRIM a déjà constitué.

Les contours arrivent projetés dans le repère de la carte de FOFIPATRIM ;
`bd100_projete` les ramène en degrés. La précision héritée est d'environ
45 m sur un fokontany et 240 m sur une commune : assez pour repérer une
commune saisie de travers, pas pour arbitrer un bornage.
"""
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.referentiels import bd100, bd100_projete
from apps.referentiels.models import NiveauAdministratif, Zone
from apps.semences.models import Parcelle

# Allègement pour l'affichage, en degrés, calé sur l'échelle à laquelle
# chaque niveau est dessiné. La carte des parcelles mesure 1000 x 320 px et
# l'île y tient sur une centaine de pixels de large : un pixel y vaut environ
# 5 km, soit 0,045°. Garder les régions au demi-kilomètre près reviendrait à
# envoyer 245 Ko pour un trait de cent pixels. Les niveaux fins restent plus
# détaillés : une commune affichée seule remplit l'écran.
#
# Ces tolérances ne touchent que `contour_simplifie`. Les calculs
# d'appartenance lisent `contour`, qui reste tel qu'importé.
TOLERANCES = {
    NiveauAdministratif.REGION: 0.03,
    NiveauAdministratif.DISTRICT: 0.015,
    NiveauAdministratif.COMMUNE: 0.005,
    NiveauAdministratif.FOKONTANY: 0.002,
}

SUPERIEUR = {
    "REGION": None,
    "DISTRICT": "REGION",
    "COMMUNE": "DISTRICT",
    "FOKONTANY": "COMMUNE",
}

LOT = 500


class Command(BaseCommand):
    help = ("Importe les quatre niveaux du BD100 depuis le bd100.json.gz "
            "de FOFIPATRIM.")

    def add_arguments(self, parseur):
        parseur.add_argument("fichier", help="Chemin du bd100.json.gz.")
        parseur.add_argument(
            "--source", default=None,
            help="Nom du jeu de données ; par défaut celui inscrit dans "
                 "le fichier.")
        parseur.add_argument(
            "--sans-fokontany", action="store_true",
            help="N'importe que régions, districts et communes. Les 17 455 "
                 "fokontany pèsent l'essentiel du temps et de la place ; "
                 "la commune suffit à bien des usages.")
        parseur.add_argument(
            "--remplacer", action="store_true",
            help="Vide le découpage existant avant d'importer.")
        parseur.add_argument(
            "--essai", action="store_true",
            help="Lit et compte sans rien enregistrer.")

    def dire(self, texte, style=None):
        """N'écrit qu'au niveau de verbosité normal."""
        if self.bavard:
            self.stdout.write(style(texte) if style else texte)

    def handle(self, *args, **options):
        debut = time.monotonic()
        self.bavard = options.get("verbosity", 1) >= 1

        try:
            meta, niveaux = bd100_projete.lire(options["fichier"])
        except bd100_projete.FichierIllisible as erreur:
            raise CommandError(str(erreur)) from erreur
        except FileNotFoundError as erreur:
            raise CommandError(
                f"Fichier introuvable : {options['fichier']}") from erreur

        source = options["source"] or meta.get("source") or "BD100"
        a_importer = [n for n in bd100_projete.NIVEAUX_ATTENDUS
                      if not (options["sans_fokontany"] and n == "FOKONTANY")]

        self.dire(f"Source déclarée : {source}")
        for niveau in a_importer:
            self.dire(f"  {niveau:10} {len(niveaux[niveau]):6} entités")

        if options["essai"]:
            self.dire("\nEssai : rien n'a été enregistré.", self.style.WARNING)
            return

        with transaction.atomic():
            if options["remplacer"]:
                self._vider()
            total, par_niveau = 0, {}
            for niveau in a_importer:
                cree = self._importer_niveau(niveau, niveaux[niveau], source)
                par_niveau[niveau] = cree
                total += cree

        self.dire("")
        for niveau, cree in par_niveau.items():
            self.dire(f"  {niveau:10} {cree:6} enregistrées")
        self.dire(f"\n{total} zones importées en "
                  f"{time.monotonic() - debut:.0f} s.", self.style.SUCCESS)
        if options["sans_fokontany"]:
            self.dire("Fokontany non importés : relancez sans "
                      "--sans-fokontany pour les ajouter.")

    def _vider(self):
        """Supprime le découpage en place, en prévenant de l'effet de bord."""
        rattachees = Parcelle.objects.filter(zone__isnull=False).count()
        supprimees = Zone.objects.count()
        Zone.objects.all().delete()
        self.dire(f"\n{supprimees} zones supprimées.")
        if rattachees:
            # Parcelle.zone est en SET_NULL et les libellés région, district,
            # commune et fokontany sont recopiés sur la parcelle : l'historique
            # reste lisible, mais le contrôle de cohérence ne s'exercera plus
            # tant que les parcelles n'auront pas retrouvé une zone.
            self.dire(
                f"{rattachees} parcelles perdent leur rattachement ; leurs "
                "libellés sont conservés. À rattacher de nouveau depuis "
                "l'écran Parcelles.", self.style.WARNING)

    def _importer_niveau(self, niveau, entites, source):
        """Crée les zones d'un niveau, rattachées à celles déjà en base."""
        superieur = SUPERIEUR[niveau]
        parents = {}
        if superieur:
            parents = dict(Zone.objects.filter(niveau=superieur)
                           .values_list("code", "id"))

        tolerance = TOLERANCES[niveau]
        objets, orphelins = [], 0
        for entite in entites:
            if not entite["code"] or not entite["nom"]:
                continue
            # Le code d'un fokontany ne vaut que dans sa commune : « 001 »
            # désigne 1 576 fokontany différents. On le compose avec celui du
            # parent pour qu'il reste unique en base.
            code = (f'{entite["parent"]}-{entite["code"]}'
                    if niveau == "FOKONTANY" else entite["code"])
            parent_id = parents.get(entite["parent"]) if superieur else None
            if superieur and parent_id is None:
                orphelins += 1
                continue

            anneaux = entite["anneaux"]
            latitude, longitude = entite["latitude"], entite["longitude"]
            if latitude is None or longitude is None:
                latitude, longitude = bd100.centre(anneaux)

            objets.append(Zone(
                code=code,
                nom=entite["nom"],
                niveau=niveau,
                parent_id=parent_id,
                contour=[[[round(la, 6), round(lo, 6)] for la, lo in a]
                         for a in anneaux],
                contour_simplifie=[
                    [[round(la, 5), round(lo, 5)]
                     for la, lo in bd100.simplifier(a, tolerance)]
                    for a in anneaux],
                latitude=round(latitude, 5) if latitude is not None else None,
                longitude=round(longitude, 5) if longitude is not None else None,
                source=source,
            ))

        Zone.objects.bulk_create(objets, batch_size=LOT)
        if orphelins:
            # Jamais rattaché au hasard : une zone rangée sous le mauvais
            # parent passerait les contrôles en silence, un orphelin se voit.
            self.dire(f"  {niveau} : {orphelins} entités sans parent connu, "
                      "laissées de côté.", self.style.WARNING)
        return len(objets)
