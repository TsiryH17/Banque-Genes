"""Charge le découpage administratif depuis le BD100 du FTM.

Une couche à la fois, de la plus large à la plus fine :

    python manage.py importer_bd100 regions.shp --niveau REGION
    python manage.py importer_bd100 districts.shp --niveau DISTRICT
    python manage.py importer_bd100 communes.shp --niveau COMMUNE
    python manage.py importer_bd100 fokontany.shp --niveau FOKONTANY

Le rattachement au niveau supérieur se déduit de la couche : une commune
porte presque toujours le nom ou le code de son district. Quand ce n'est pas
le cas, l'import le signale et laisse la zone sans parent plutôt que de la
raccrocher au hasard — un fokontany rangé sous la mauvaise commune serait pire
qu'un fokontany orphelin, parce qu'il passerait les contrôles.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.referentiels import bd100
from apps.referentiels.models import NiveauAdministratif, Zone

PARENTS = {
    NiveauAdministratif.REGION: None,
    NiveauAdministratif.DISTRICT: NiveauAdministratif.REGION,
    NiveauAdministratif.COMMUNE: NiveauAdministratif.DISTRICT,
    NiveauAdministratif.FOKONTANY: NiveauAdministratif.COMMUNE,
}


def cle(texte):
    """Clé de comparaison : sans accents, sans casse, sans ponctuation.

    « Vakinankaratra », « VAKINANKARATRA » et « Vakinankaratra » rapprochés
    d'un fichier à l'autre doivent se reconnaître. slugify s'en charge, et
    c'est tout ce qu'il faut : on compare des noms de la même source.
    """
    return slugify(texte or "")


class Command(BaseCommand):
    help = "Importe une couche du BD100 (shapefile ou GeoJSON)."

    def add_arguments(self, parseur):
        parseur.add_argument("fichier", help="Chemin du .shp ou .geojson.")
        parseur.add_argument("--niveau", required=True,
                             choices=[n.value for n in NiveauAdministratif],
                             help="Échelon administratif de la couche.")
        parseur.add_argument("--champ-nom", default=None,
                             help="Colonne du nom, si la détection échoue.")
        parseur.add_argument("--champ-code", default=None,
                             help="Colonne du code, si la détection échoue.")
        parseur.add_argument("--champ-parent", default=None,
                             help="Colonne qui désigne la zone supérieure.")
        parseur.add_argument("--source", default="BD100",
                             help="Nom et version du jeu de données.")
        parseur.add_argument("--tolerance", type=float, default=0.002,
                             help="Allègement des contours, en degrés "
                                  "(0.002 ≈ 200 m). 0 pour ne pas alléger.")
        parseur.add_argument("--remplacer", action="store_true",
                             help="Vide ce niveau avant d'importer.")
        parseur.add_argument("--essai", action="store_true",
                             help="Lit et compte sans rien enregistrer.")

    def handle(self, *args, **options):
        niveau = options["niveau"]
        try:
            entites = list(bd100.lire(options["fichier"]))
        except bd100.BD100Illisible as erreur:
            raise CommandError(str(erreur))
        if not entites:
            raise CommandError("Le fichier ne contient aucune entité.")

        colonnes = sorted(entites[0][0].keys())
        self.stdout.write(f"{len(entites)} entités · colonnes : "
                          f"{', '.join(colonnes[:12])}"
                          + (" …" if len(colonnes) > 12 else ""))

        niveau_parent = PARENTS[NiveauAdministratif(niveau)]
        index_parent = {}
        if niveau_parent:
            index_parent = {cle(zone.nom): zone
                            for zone in Zone.objects.filter(niveau=niveau_parent)}
            index_parent.update({cle(zone.code): zone
                                 for zone in Zone.objects.filter(niveau=niveau_parent)})
            if not index_parent:
                self.stdout.write(self.style.WARNING(
                    f"Aucune zone de niveau {niveau_parent} en base : importez "
                    "d'abord la couche supérieure, sinon rien ne pourra être "
                    "rattaché."))

        prepares, sans_nom, sans_contour, orphelines = [], 0, 0, []
        for proprietes, anneaux in entites:
            nom = bd100.premier_champ(proprietes, bd100.CHAMPS_NOM,
                                      options["champ_nom"])
            if not nom:
                sans_nom += 1
                continue
            if not anneaux:
                sans_contour += 1

            code = bd100.premier_champ(proprietes, bd100.CHAMPS_CODE,
                                       options["champ_code"])
            parent = None
            if niveau_parent:
                reference = bd100.premier_champ(proprietes, bd100.CHAMPS_PARENT,
                                                options["champ_parent"])
                parent = index_parent.get(cle(reference)) if reference else None
                if parent is None:
                    orphelines.append(nom)

            tolerance = options["tolerance"]
            simplifie = ([bd100.simplifier(anneau, tolerance) for anneau in anneaux]
                         if tolerance > 0 else anneaux)
            repere = bd100.centre(anneaux)
            prepares.append({
                "code": code or f"{niveau[:3]}-{cle(nom)}"[:30],
                "nom": nom, "niveau": niveau, "parent": parent,
                "contour": anneaux, "contour_simplifie": simplifie,
                "latitude": repere[0] if repere else None,
                "longitude": repere[1] if repere else None,
                "source": options["source"],
            })

        poids = sum(len(point) for zone in prepares
                    for anneau in zone["contour"] for point in anneau)
        allege = sum(len(point) for zone in prepares
                     for anneau in zone["contour_simplifie"] for point in anneau)
        self.stdout.write(
            f"{len(prepares)} zones prêtes · contours {poids} points → "
            f"{allege} après allègement"
            + (f" · {sans_nom} sans nom (ignorées)" if sans_nom else "")
            + (f" · {sans_contour} sans contour" if sans_contour else ""))
        if orphelines:
            self.stdout.write(self.style.WARNING(
                f"{len(orphelines)} zones sans rattachement, dont "
                f"{', '.join(orphelines[:5])}. Précisez --champ-parent si la "
                "colonne du niveau supérieur porte un nom inhabituel."))

        if options["essai"]:
            self.stdout.write(self.style.SUCCESS("Essai : rien enregistré."))
            return

        with transaction.atomic():
            if options["remplacer"]:
                supprimees, _ = Zone.objects.filter(niveau=niveau).delete()
                self.stdout.write(f"{supprimees} zones remplacées.")
            crees = modifiees = 0
            for donnees in prepares:
                _, cree = Zone.objects.update_or_create(
                    code=donnees.pop("code"), defaults=donnees)
                crees, modifiees = (crees + 1, modifiees) if cree \
                    else (crees, modifiees + 1)

        self.stdout.write(self.style.SUCCESS(
            f"{crees} zones créées, {modifiees} mises à jour "
            f"({Zone.objects.filter(niveau=niveau).count()} au total à ce niveau)."))
