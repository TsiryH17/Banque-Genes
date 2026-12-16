"""API du module semences : demandes, plans, parcelles, suivi."""
import csv
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.conservation.models import Accession, Lot
from apps.core.models import JournalAudit, Role
from apps.core.permissions import DroitsParRole
from apps.referentiels.models import Emplacement, Filiere
from apps.semences import alertes as service_alertes
from apps.semences import plan as service_plan
from apps.semences import rente as service_rente
from apps.semences.models import (BaremeMultiplication, DemandeSemence,
                                   EtapeMultiplication, Incident, Parcelle,
                                   PlanMultiplication, ReleveTerrain)
from apps.semences.serializers import (ApercuPlanSerializer, BaremeSerializer,
                                        DemandeSerializer, EtapeSerializer,
                                        IncidentSerializer, ParcelleSerializer,
                                        PlanListeSerializer, PlanSerializer,
                                        RecolteSerializer, ReleveSerializer,
                                        SemisSerializer)

ECRITURE = [Role.CURATEUR, Role.TECHNICIEN]


def en_erreur(erreur):
    return ValidationError(getattr(erreur, "messages", [str(erreur)]))


class VueTracee(viewsets.ModelViewSet):
    """Auteur enregistré et journal d'audit alimenté à chaque écriture."""

    def perform_create(self, serializer):
        instance = serializer.save(cree_par=self.request.user,
                                   modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, instance)

    def perform_update(self, serializer):
        instance = serializer.save(modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.MODIFICATION, instance)


class BaremeViewSet(VueTracee):
    """Doses de semis et rendements : la matière du calcul de plan."""
    queryset = BaremeMultiplication.objects.select_related("accession", "taxon")
    serializer_class = BaremeSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR]
    filterset_fields = ["accession", "taxon"]
    search_fields = ["accession__numero", "taxon__nom_commun", "taxon__genre"]


class DemandeViewSet(VueTracee):
    queryset = (DemandeSemence.objects
                .select_related("accession__taxon", "site", "plan"))
    serializer_class = DemandeSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE + [Role.COMMERCIAL]
    actions_validation = ("planifier",)
    roles_validation = [Role.CURATEUR]
    filterset_fields = ["statut", "campagne", "priorite", "accession", "site"]
    search_fields = ["numero", "demandeur", "organisme", "accession__numero"]
    ordering_fields = ["cree_le", "quantite_kg", "date_livraison_souhaitee"]

    @action(detail=True, methods=["post"])
    def planifier(self, request, pk=None):
        """Crée le plan de multiplication qui satisfait la demande."""
        demande = self.get_object()
        if hasattr(demande, "plan"):
            raise ValidationError(
                f"La demande {demande.numero} a déjà le plan "
                f"{demande.plan.numero}. Modifiez-le plutôt que d'en créer un second.")
        plan = PlanMultiplication.objects.create(
            demande=demande, accession=demande.accession,
            objectif_kg=demande.quantite_kg, campagne=demande.campagne,
            date_livraison=demande.date_livraison_souhaitee,
            responsable=request.user, cree_par=request.user, modifie_par=request.user)
        try:
            service_plan.construire(
                plan, cycles=request.data.get("cycles"),
                pre_base_disponible_kg=request.data.get("pre_base_disponible_kg"))
        except (ValueError, DjangoValidationError) as erreur:
            plan.delete()
            raise en_erreur(erreur)
        demande.statut = DemandeSemence.Statut.PLANIFIEE
        demande.save(update_fields=["statut", "modifie_le"])
        JournalAudit.tracer(request.user, JournalAudit.Action.CREATION, plan,
                            libelle=f"Plan {plan.numero} pour {demande.numero}")
        return Response(PlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class PlanViewSet(VueTracee):
    queryset = (PlanMultiplication.objects
                .select_related("accession__taxon", "demande", "responsable")
                .prefetch_related("etapes__incidents", "etapes__parcelle",
                                  "etapes__multiplicateur", "etapes__lot_source"))
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE
    actions_validation = ("valider", "calculer")
    roles_validation = [Role.CURATEUR]
    actions_consultation = ("apercu", "projection")
    filterset_fields = ["statut", "campagne", "accession"]
    search_fields = ["numero", "accession__numero"]
    ordering_fields = ["cree_le", "objectif_kg", "date_livraison"]

    def get_serializer_class(self):
        return PlanListeSerializer if self.action == "list" else PlanSerializer

    @action(detail=False, methods=["post"], url_path="apercu")
    def apercu(self, request):
        """Simulation : combien de pré-base, quelle surface, quelles dates.

        Aucune écriture. C'est l'écran qui répond à « on me demande dix tonnes
        pour 2027, est-ce que c'est jouable ? » avant d'engager quoi que ce soit.
        """
        entree = ApercuPlanSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        donnees = entree.validated_data
        accession = Accession.objects.filter(pk=donnees["accession"]).first()
        if accession is None:
            raise ValidationError({"accession": "Accession inconnue."})
        resultat = service_plan.apercu(
            accession, donnees["objectif_kg"],
            cycles=donnees.get("cycles"),
            pre_base_disponible_kg=donnees.get("pre_base_disponible_kg"),
            date_livraison=donnees.get("date_livraison"))
        resultat["accession"] = {"id": accession.pk, "numero": accession.numero,
                                 "nom": accession.nom_accession}
        resultat["stock_pre_base_kg"] = str(stock_disponible_kg(accession))
        return Response(resultat)

    @action(detail=True, methods=["post"])
    def calculer(self, request, pk=None):
        """Refait les étapes d'un plan encore en brouillon."""
        plan = self.get_object()
        try:
            service_plan.construire(
                plan, cycles=request.data.get("cycles"),
                pre_base_disponible_kg=request.data.get("pre_base_disponible_kg"))
        except (ValueError, DjangoValidationError) as erreur:
            raise en_erreur(erreur)
        return Response(PlanSerializer(plan).data)

    @action(detail=True, methods=["post"])
    def valider(self, request, pk=None):
        """Fige le plan : les étapes deviennent un engagement de campagne."""
        plan = self.get_object()
        if not plan.etapes.exists():
            raise ValidationError("Lancez le calcul avant de valider le plan.")
        plan.statut = PlanMultiplication.Statut.VALIDE
        plan.save(update_fields=["statut", "modifie_le"])
        JournalAudit.tracer(request.user, JournalAudit.Action.VALIDATION, plan,
                            libelle=f"Plan validé {plan.numero}")
        return Response(PlanSerializer(plan).data)

    @action(detail=True, methods=["get"])
    def projection(self, request, pk=None):
        """Où l'on arrive si rien ne change, et combien il manquera."""
        return Response(service_plan.projection(self.get_object()))


def stock_disponible_kg(accession):
    """Semence de cette accession utilisable pour semer, en kilos.

    Les lots comptés en graines ou en plants sont ignorés : on ne convertit
    pas un nombre de graines en kilos sans connaître le poids de mille grains,
    et deviner ici produirait un plan faux.
    """
    total = Decimal("0")
    lots = accession.lots.filter(
        usage__in=[Lot.Usage.CONSERVATION, Lot.Usage.MULTIPLICATION])
    for lot in lots:
        if lot.unite == Lot.Unite.KG:
            total += lot.quantite
        elif lot.unite == Lot.Unite.G:
            total += lot.quantite / Decimal("1000")
    return total.quantize(Decimal("0.01"))


class EtapeViewSet(viewsets.ModelViewSet):
    """Les étapes se créent par le calcul du plan, jamais à la main.

    Ce qui se saisit ici, c'est la réalité : parcelle retenue, semis fait,
    récolte pesée.
    """
    queryset = (EtapeMultiplication.objects
                .select_related("plan__accession", "parcelle", "multiplicateur",
                                "lot_source", "lot_produit")
                .prefetch_related("incidents"))
    serializer_class = EtapeSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE
    http_method_names = ["get", "patch", "post", "head", "options"]
    filterset_fields = ["plan", "statut", "parcelle", "multiplicateur", "rang"]
    ordering_fields = ["date_semis_prevue", "rang"]

    def perform_update(self, serializer):
        instance = serializer.save(modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.MODIFICATION, instance)

    @action(detail=True, methods=["post"])
    def semer(self, request, pk=None):
        """Enregistre le semis, et sort du stock la semence employée.

        La sortie passe par le lot, donc par le journal des mouvements : une
        multiplication qui démarre laisse la même trace qu'une vente.
        """
        etape = self.get_object()
        entree = SemisSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        donnees = entree.validated_data

        if etape.date_semis_reelle:
            raise ValidationError(
                f"Le semis du rang {etape.rang} est déjà enregistré au "
                f"{etape.date_semis_reelle:%d/%m/%Y}.")

        quantite = donnees.get("quantite_kg") or etape.quantite_semee_kg
        lot_id = donnees.get("lot_source") or etape.lot_source_id
        mouvement = None
        if lot_id:
            lot = Lot.objects.filter(pk=lot_id).first()
            if lot is None:
                raise ValidationError({"lot_source": "Lot inconnu."})
            if lot.accession_id != etape.plan.accession_id:
                raise ValidationError({"lot_source": (
                    "Ce lot appartient à une autre accession que celle du plan.")})
            sortie = quantite if lot.unite == Lot.Unite.KG else quantite * Decimal("1000")
            try:
                mouvement = lot.sortir(
                    quantite=sortie,
                    motif=f"Semis {etape.plan.numero} rang {etape.rang}",
                    utilisateur=request.user, reference=etape.plan.numero,
                    destination=(etape.parcelle.code if etape.parcelle_id
                                 else "parcelle non renseignée"),
                    beneficiaire=etape.multiplicateur, etape=etape)
            except DjangoValidationError as erreur:
                raise en_erreur(erreur)
            etape.lot_source = lot

        etape.date_semis_reelle = donnees.get("date") or timezone.localdate()
        etape.statut = EtapeMultiplication.Statut.SEMEE
        etape.modifie_par = request.user
        etape.save(update_fields=["date_semis_reelle", "statut", "lot_source",
                                  "modifie_par", "modifie_le"])
        if etape.plan.statut == PlanMultiplication.Statut.VALIDE:
            etape.plan.statut = PlanMultiplication.Statut.EN_COURS
            etape.plan.save(update_fields=["statut", "modifie_le"])
        JournalAudit.tracer(request.user, JournalAudit.Action.SORTIE, etape,
                            libelle=f"Semis {etape.plan.numero} rang {etape.rang}",
                            quantite=str(quantite))
        return Response({"etape": EtapeSerializer(etape).data,
                         "mouvement": mouvement.pk if mouvement else None})

    @action(detail=True, methods=["post"])
    def recolter(self, request, pk=None):
        """Enregistre la récolte et crée le lot qui en sort."""
        etape = self.get_object()
        entree = RecolteSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        donnees = entree.validated_data

        if etape.quantite_recoltee_kg is not None:
            raise ValidationError(
                f"La récolte du rang {etape.rang} est déjà enregistrée "
                f"({etape.quantite_recoltee_kg} kg).")
        if not etape.date_semis_reelle:
            raise ValidationError(
                "Enregistrez d'abord le semis : une récolte sans semis fausse "
                "le calendrier et la projection.")

        quantite = donnees["quantite_kg"]
        etape.quantite_recoltee_kg = quantite
        etape.date_recolte_reelle = donnees.get("date") or timezone.localdate()
        etape.statut = (EtapeMultiplication.Statut.ECHEC if quantite == 0
                        else EtapeMultiplication.Statut.RECOLTEE)

        lot = None
        emplacement_id = donnees.get("emplacement")
        if quantite > 0 and emplacement_id:
            emplacement = Emplacement.objects.filter(pk=emplacement_id).first()
            if emplacement is None:
                raise ValidationError({"emplacement": "Emplacement inconnu."})
            code = (donnees.get("code_lot")
                    or f"{etape.plan.numero}-R{etape.rang}")
            if Lot.objects.filter(accession=etape.plan.accession, code=code).exists():
                raise ValidationError({"code_lot": (
                    f"Le lot « {code} » existe déjà pour cette accession.")})
            lot = Lot.objects.create(
                accession=etape.plan.accession, code=code, emplacement=emplacement,
                usage=Lot.Usage.MULTIPLICATION, quantite=quantite, unite=Lot.Unite.KG,
                date_entree=etape.date_recolte_reelle,
                remarques=(f"Récolte {etape.plan.numero} rang {etape.rang} "
                           f"({etape.get_generation_produite_display()})"),
                cree_par=request.user, modifie_par=request.user)
            from apps.conservation.models import Mouvement
            Mouvement.objects.create(
                lot=lot, type=Mouvement.Type.ENTREE, quantite=quantite,
                motif=f"Récolte {etape.plan.numero} rang {etape.rang}",
                reference=etape.plan.numero, utilisateur=request.user,
                etape=etape, solde_apres=lot.quantite)
            etape.lot_produit = lot

        etape.modifie_par = request.user
        etape.save()
        JournalAudit.tracer(request.user, JournalAudit.Action.VALIDATION, etape,
                            libelle=f"Récolte {etape.plan.numero} rang {etape.rang}",
                            quantite=str(quantite))

        # Dernier rang récolté : le plan est terminé, et la demande sait ce
        # qu'elle a reçu.
        dernier = etape.plan.etapes.order_by("-rang").first()
        if dernier and dernier.pk == etape.pk:
            etape.plan.statut = PlanMultiplication.Statut.TERMINE
            etape.plan.save(update_fields=["statut", "modifie_le"])
            demande = getattr(etape.plan, "demande", None)
            if demande:
                demande.quantite_livree_kg = quantite
                demande.statut = (DemandeSemence.Statut.LIVREE
                                  if quantite >= demande.quantite_kg
                                  else DemandeSemence.Statut.PARTIELLE)
                demande.save(update_fields=["quantite_livree_kg", "statut", "modifie_le"])
        return Response({"etape": EtapeSerializer(etape).data,
                         "lot": lot.pk if lot else None})


class ParcelleViewSet(VueTracee):
    queryset = (Parcelle.objects.select_related("site", "multiplicateur", "zone")
                .prefetch_related("releves", "etapes__plan"))
    serializer_class = ParcelleSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE
    filterset_fields = ["statut", "region", "site", "multiplicateur"]
    search_fields = ["code", "nom", "commune", "fokontany", "multiplicateur__nom"]
    ordering_fields = ["code", "surface_ha"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("sans_position") == "1":
            qs = qs.filter(contour=[], latitude__isnull=True)
        if self.request.query_params.get("suspectes") == "1":
            qs = qs.filter(releves__hors_parcelle=True).distinct()
        if self.request.query_params.get("disponibles") == "1":
            # Libre aujourd'hui, même si un rang y est réservé plus tard : la
            # date de réservation est affichée avec la parcelle.
            ids = [p.pk for p in qs.prefetch_related("etapes__plan")
                   if p.disponibilite()["code"] in ("LIBRE", "RESERVEE")]
            qs = qs.filter(pk__in=ids)
        return qs

    @action(detail=False, methods=["get"])
    def carte(self, request):
        """Points et contours des parcelles, pour l'affichage cartographique."""
        parcelles = self.filter_queryset(self.get_queryset())
        traits = []
        for parcelle in parcelles:
            point = parcelle.point
            if point is None:
                continue
            traits.append({
                "id": parcelle.pk, "code": parcelle.code, "nom": parcelle.nom,
                "latitude": point[0], "longitude": point[1],
                "surface_ha": str(parcelle.surface_ha),
                "statut": parcelle.statut,
                "commune": parcelle.commune,
                "multiplicateur": (parcelle.multiplicateur.nom
                                   if parcelle.multiplicateur_id else None),
                "contour": parcelle.contour or None,
                # Le rayon sert à tracer la tolérance admise autour du point
                # dès qu'on zoome : un écart ne se juge pas dans l'absolu.
                "rayon_tolerance_m": parcelle.rayon_tolerance_m,
                # La zone déclarée voyage avec la parcelle : le fond de carte
                # et le repère viennent alors du même appel, et ne peuvent pas
                # se contredire à l'affichage.
                "zone": ({"id": parcelle.zone_id, "nom": parcelle.zone.nom,
                          "chemin": parcelle.zone.chemin,
                          "anneaux": (parcelle.zone.contour_simplifie
                                      or parcelle.zone.contour or None)}
                         if parcelle.zone_id else None),
                "coherente_avec_zone": parcelle.coherente_avec_zone,
                "hors_parcelle": parcelle.releves.filter(hors_parcelle=True).count(),
                "disponibilite": parcelle.disponibilite(),
                "en_culture": parcelle.etapes.filter(
                    statut__in=[EtapeMultiplication.Statut.SEMEE,
                                EtapeMultiplication.Statut.EN_CULTURE]).count(),
            })
        return Response({
            "parcelles": traits,
            "sans_position": sum(1 for p in parcelles if not p.localisee),
            "hors_zone": sum(1 for p in parcelles
                             if p.coherente_avec_zone is False)})


class ReleveViewSet(viewsets.ModelViewSet):
    """Relevés de terrain. Ils ne se modifient pas : un constat daté se
    corrige en en faisant un autre, pas en réécrivant le premier."""
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = (ReleveTerrain.objects
                .select_related("parcelle", "agent", "etape__plan"))
    serializer_class = ReleveSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["parcelle", "etape", "stade", "hors_parcelle", "agent"]
    ordering_fields = ["date", "distance_parcelle_m"]

    def perform_create(self, serializer):
        releve = serializer.save(agent=self.request.user, cree_par=self.request.user,
                                 modifie_par=self.request.user)
        JournalAudit.tracer(
            self.request.user, JournalAudit.Action.CREATION, releve,
            libelle=f"Relevé {releve.parcelle.code}",
            hors_parcelle=releve.hors_parcelle,
            distance_m=releve.distance_parcelle_m)
        # Un relevé hors parcelle ouvre un incident de lui-même : sans cela,
        # l'écart reste une ligne dans un journal que personne ne relit.
        if releve.hors_parcelle and releve.etape_id:
            Incident.objects.get_or_create(
                etape=releve.etape, parcelle=releve.parcelle,
                type=Incident.Type.HORS_PARCELLE,
                date=releve.date.date(),
                defaults={
                    "gravite": Incident.Gravite.GRAVE,
                    "description": (
                        f"Relevé du {releve.date:%d/%m/%Y} à "
                        f"{releve.distance_parcelle_m} m de la parcelle "
                        f"{releve.parcelle.code} déclarée. Culture à vérifier."),
                    "latitude": releve.latitude, "longitude": releve.longitude,
                    "signale_par": self.request.user,
                    "cree_par": self.request.user, "modifie_par": self.request.user,
                })


class IncidentViewSet(VueTracee):
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = (Incident.objects
                .select_related("parcelle", "etape__plan__accession", "signale_par"))
    serializer_class = IncidentSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = ECRITURE
    filterset_fields = ["type", "gravite", "statut", "parcelle", "etape",
                        "etape__plan"]
    search_fields = ["description", "parcelle__code", "etape__plan__numero"]
    ordering_fields = ["date", "perte_estimee_pourcent"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("ouverts") == "1":
            qs = qs.filter(statut__in=[Incident.Statut.SIGNALE,
                                       Incident.Statut.EN_TRAITEMENT])
        return qs

    def perform_create(self, serializer):
        incident = serializer.save(signale_par=self.request.user,
                                   cree_par=self.request.user,
                                   modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, incident)


class AlertesSemencesView(APIView):
    """Tout ce qui menace une campagne, le plus grave d'abord."""
    permission_classes = [DroitsParRole]

    def get(self, request):
        return Response(service_alertes.toutes())


class TableauSemencesView(APIView):
    """Chiffres de l'accueil de l'espace semences."""
    permission_classes = [DroitsParRole]

    def get(self, request):
        from apps.conservation.models import Mouvement

        etapes_actives = EtapeMultiplication.objects.filter(
            statut__in=[EtapeMultiplication.Statut.SEMEE,
                        EtapeMultiplication.Statut.EN_CULTURE])
        demandes = DemandeSemence.objects.all()
        plans = PlanMultiplication.objects.all()
        alertes = service_alertes.toutes()
        sorties = Mouvement.objects.filter(type=Mouvement.Type.SORTIE)
        non_justifiees = sorties.filter(reference="", beneficiaire__isnull=True,
                                        destination="")
        return Response({
            "demandes_a_traiter": demandes.filter(
                statut__in=[DemandeSemence.Statut.RECUE,
                            DemandeSemence.Statut.ETUDE]).count(),
            "demandes_en_cours": demandes.filter(
                statut__in=[DemandeSemence.Statut.PLANIFIEE,
                            DemandeSemence.Statut.EN_COURS]).count(),
            "volume_demande_kg": str(demandes.exclude(
                statut__in=[DemandeSemence.Statut.REFUSEE,
                            DemandeSemence.Statut.ABANDONNEE,
                            DemandeSemence.Statut.LIVREE]).aggregate(
                total=Sum("quantite_kg"))["total"] or 0),
            "plans_en_cours": plans.filter(
                statut__in=[PlanMultiplication.Statut.VALIDE,
                            PlanMultiplication.Statut.EN_COURS]).count(),
            "cultures_en_cours": etapes_actives.count(),
            "surface_en_culture_ha": str(etapes_actives.aggregate(
                total=Sum("surface_ha"))["total"] or 0),
            "parcelles": Parcelle.objects.filter(
                statut=Parcelle.Statut.ACTIVE).count(),
            "parcelles_sans_position": Parcelle.objects.filter(
                contour=[], latitude__isnull=True).count(),
            "releves_hors_parcelle": ReleveTerrain.objects.filter(
                hors_parcelle=True).count(),
            "incidents_ouverts": Incident.objects.filter(
                statut__in=[Incident.Statut.SIGNALE,
                            Incident.Statut.EN_TRAITEMENT]).count(),
            "sorties_non_justifiees": non_justifiees.count(),
            "alertes_semences": alertes["total"],
            "alertes_critiques": alertes["critiques"],
        })


class TracabiliteView(APIView):
    """Qui a sorti quoi : totaux par agent, et lignes sans justificatif.

    Le journal des mouvements répond déjà au détail. Cette vue répond à la
    question qu'on se pose en amont : vers qui regarder.
    """
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]

    def get(self, request):
        from apps.conservation.models import Mouvement

        mouvements = Mouvement.objects.all()
        depuis, jusqu_a = request.query_params.get("depuis"), request.query_params.get("jusqu_a")
        if depuis:
            mouvements = mouvements.filter(date__date__gte=depuis)
        if jusqu_a:
            mouvements = mouvements.filter(date__date__lte=jusqu_a)

        sorties = mouvements.filter(type=Mouvement.Type.SORTIE)
        par_agent = (sorties.values("utilisateur", "utilisateur__first_name",
                                    "utilisateur__last_name", "utilisateur__username")
                     .annotate(nombre=Count("id"), total=Sum("quantite"))
                     .order_by("-nombre"))
        sans_justificatif = sorties.filter(
            reference="", beneficiaire__isnull=True, destination="")
        return Response({
            "periode": {"depuis": depuis, "jusqu_a": jusqu_a},
            "sorties": sorties.count(),
            "ajustements": mouvements.filter(
                type=Mouvement.Type.AJUSTEMENT).count(),
            "sans_justificatif": sans_justificatif.count(),
            # Un agent supprimé du personnel laisse un utilisateur nul : les
            # champs joints valent None, et « None None » s'affichait à la
            # place du nom. Ces lignes-là comptent pourtant plus que les
            # autres, puisque personne ne peut en répondre.
            "par_agent": [{
                "id": ligne["utilisateur"],
                "nom": " ".join(part for part in
                                [ligne["utilisateur__first_name"],
                                 ligne["utilisateur__last_name"]] if part).strip()
                       or ligne["utilisateur__username"] or "— non identifié —",
                "sorties": ligne["nombre"],
                "quantite": str(ligne["total"] or 0),
            } for ligne in par_agent],
        })


class SuiviVentesView(APIView):
    """Stock disponible, ventes de la période et détail des transactions.

    Un seul appel sert tout l'écran. Deux appels séparés — les totaux d'un
    côté, les lignes de l'autre — se seraient désynchronisés dès qu'une
    commande tombe entre les deux, et l'écran aurait affiché des totaux que
    ses propres lignes contredisent.
    """
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]

    def get(self, request):
        parametres = request.query_params
        filiere = parametres.get("filiere", Filiere.RENTE)
        if filiere not in dict(Filiere.choices) and filiere != "":
            raise ValidationError({"filiere": (
                "Filière inconnue : attendu SEMENCE, RENTE, ou vide pour tout.")})
        depuis = self._date(parametres.get("depuis"), "depuis")
        jusqu_a = self._date(parametres.get("jusqu_a"), "jusqu_a")
        if depuis and jusqu_a and jusqu_a < depuis:
            raise ValidationError({"jusqu_a": "La fin de période précède son début."})
        return Response(service_rente.suivi(filiere or None, depuis, jusqu_a))

    @staticmethod
    def _date(valeur, champ):
        if not valeur:
            return None
        from datetime import date
        try:
            return date.fromisoformat(valeur)
        except ValueError:
            raise ValidationError({champ: "Date attendue au format AAAA-MM-JJ."})


class PublicationProduitView(APIView):
    """Met un produit de rente en vente, ou l'en retire.

    Le geste de marketing le plus fréquent sur ces cultures : la récolte
    arrive, on publie ; le stock s'épuise, on retire. Passer par l'écran
    complet du produit pour une case à cocher faisait perdre le fil.
    """
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.COMMERCIAL, Role.CURATEUR]

    def post(self, request, pk):
        from apps.ventes.models import Produit

        produit = Produit.objects.filter(pk=pk).select_related("lot").first()
        if produit is None:
            raise ValidationError("Produit inconnu.")
        publie = bool(request.data.get("publie"))
        produit.publie = publie
        try:
            produit.full_clean()
        except DjangoValidationError as erreur:
            raise en_erreur(erreur)
        produit.save(update_fields=["publie", "modifie_le"])
        JournalAudit.tracer(
            request.user, JournalAudit.Action.MODIFICATION, produit,
            libelle=f"{'Publication' if publie else 'Retrait'} de {produit.nom}")
        return Response({"id": produit.pk, "publie": produit.publie,
                         "en_stock": produit.en_stock})
