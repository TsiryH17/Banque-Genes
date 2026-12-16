from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import Count, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import (FormParser, JSONParser,
                                    MultiPartParser)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.core.models import JournalAudit, Role
from apps.core.permissions import DroitsParRole
from apps.ventes import notifications
from apps.ventes.documents import facture_commande
from apps.ventes.models import (Client, Commande, NumeroPaiement, Paiement, Produit,
                                ZoneLivraison)
from apps.referentiels.models import Site
from apps.ventes.serializers import (ClientSerializer, CommandeListeSerializer,
                                     CommandePubliqueSerializer, CommandeSerializer,
                                     ConfirmationSerializer, DecisionPaiementSerializer,
                                     DeclarationPaiementSerializer,
                                     NumeroPaiementSerializer, PaiementSerializer,
                                     ProduitBoutiqueSerializer, ProduitSerializer,
                                     ZoneLivraisonSerializer)


def en_erreur(erreur):
    return ValidationError(getattr(erreur, "messages", [str(erreur)]))


class DebitDeclarationPaiement(SimpleRateThrottle):
    """Limite les déclarations de paiement par adresse.

    Portée fixe plutôt que `throttle_scope` sur la vue : ScopedRateThrottle
    étant la classe par défaut du projet, un attribut sur le ViewSet
    limiterait aussi la simple consultation du catalogue.
    """
    scope = "declarer_paiement"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope,
                                    "ident": self.get_ident(request)}


class ProduitViewSet(viewsets.ModelViewSet):
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = Produit.objects.select_related("accession", "lot", "site_retrait")
    serializer_class = ProduitSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.COMMERCIAL]
    filterset_fields = ["categorie", "domaine", "publie", "precommande",
                        "site_retrait", "accession__taxon__filiere"]
    search_fields = ["nom", "description", "accession__numero"]
    ordering_fields = ["nom", "prix"]

    def perform_create(self, serializer):
        produit = serializer.save(cree_par=self.request.user, modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, produit)

    def perform_update(self, serializer):
        produit = serializer.save(modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.MODIFICATION, produit)


class ClientViewSet(viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.COMMERCIAL, Role.DIRECTION]
    roles_ecriture = [Role.COMMERCIAL]
    filterset_fields = ["type", "region"]
    search_fields = ["nom", "telephone", "email"]


class CommandeViewSet(viewsets.ModelViewSet):
    queryset = (Commande.objects.select_related("client", "site_retrait")
                .prefetch_related("lignes__produit", "paiements"))
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.COMMERCIAL, Role.DIRECTION]
    roles_ecriture = [Role.COMMERCIAL]
    actions_validation = ("preparer", "paiement", "marquer")
    roles_validation = [Role.COMMERCIAL]
    filterset_fields = ["statut", "mode_retrait", "client", "site_retrait"]
    search_fields = ["numero", "client__nom"]
    ordering_fields = ["date", "numero"]

    def get_serializer_class(self):
        return CommandeListeSerializer if self.action == "list" else CommandeSerializer

    @action(detail=True, methods=["post"])
    def paiement(self, request, pk=None):
        """Enregistre un encaissement. Aucune donnée bancaire n'est conservée."""
        commande = self.get_object()
        try:
            paiement = commande.enregistrer_paiement(
                mode=request.data.get("mode"),
                montant=request.data.get("montant"),
                reference=request.data.get("reference", ""),
                utilisateur=request.user)
        except (DjangoValidationError, TypeError, ValueError) as erreur:
            raise en_erreur(erreur)
        JournalAudit.tracer(request.user, JournalAudit.Action.VALIDATION, commande,
                            libelle=f"Paiement {commande.numero}",
                            mode=paiement.mode, montant=str(paiement.montant))
        return Response(PaiementSerializer(paiement).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def preparer(self, request, pk=None):
        """Sort du stock commercial ce que la commande consomme."""
        commande = self.get_object()
        try:
            commande.preparer(utilisateur=request.user)
        except DjangoValidationError as erreur:
            raise en_erreur(erreur)
        JournalAudit.tracer(request.user, JournalAudit.Action.SORTIE, commande,
                            libelle=f"Préparation {commande.numero}")
        return Response(CommandeSerializer(commande).data)

    @action(detail=True, methods=["get"])
    def facture(self, request, pk=None):
        """Facture PDF de la commande, acquittée seulement si tout est encaissé."""
        commande = self.get_object()
        pdf = facture_commande(commande)
        reponse = HttpResponse(pdf.read(), content_type="application/pdf")
        reponse["Content-Disposition"] = (
            f'attachment; filename="facture_{commande.numero}.pdf"')
        return reponse

    @action(detail=True, methods=["post"])
    def marquer(self, request, pk=None):
        """Fait avancer la commande : prête, retirée ou annulée."""
        commande = self.get_object()
        statut = request.data.get("statut")
        autorises = {Commande.Statut.PRETE, Commande.Statut.RETIREE, Commande.Statut.ANNULEE}
        if statut not in autorises:
            raise ValidationError(
                {"statut": f"Statut attendu : {', '.join(sorted(autorises))}."})
        commande.marquer(statut, utilisateur=request.user)
        if statut == Commande.Statut.PRETE:
            notifications.commande_prete(commande)
        return Response(CommandeSerializer(commande).data)


class BoutiqueViewSet(viewsets.ReadOnlyModelViewSet):
    """Catalogue de la boutique, ouvert sans compte."""
    serializer_class = ProduitBoutiqueSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    filterset_fields = ["categorie", "domaine", "precommande",
                        "accession__taxon__filiere"]
    search_fields = ["nom", "description"]
    ordering_fields = ["nom", "prix"]

    def get_queryset(self):
        """Filtre sur ce qui décide d'un achat : l'altitude du terrain, la
        durée du cycle, la région de retrait. Le domaine ne dit rien à un
        paysan qui cherche une variété pour son champ."""
        qs = (Produit.objects.filter(publie=True)
              .select_related("accession", "lot", "site_retrait")
              .prefetch_related("lot__tests").order_by("nom"))
        params = self.request.query_params

        altitude = params.get("altitude")
        if altitude and altitude.isdigit():
            metres = int(altitude)
            qs = qs.filter(accession__altitude_min_m__lte=metres,
                           accession__altitude_max_m__gte=metres)

        cycle_max = params.get("cycle_max")
        if cycle_max and cycle_max.isdigit():
            qs = qs.filter(accession__cycle_jours__lte=int(cycle_max))

        region = (params.get("region") or "").strip()
        if region:
            qs = qs.filter(site_retrait__region__icontains=region)

        # « Je cherche… » : un mot-clé cherché dans les atouts et tolérances
        # renseignés par les chercheurs, plutôt qu'une case à cocher inventée.
        critere = (params.get("critere") or "").strip()
        if critere:
            qs = qs.filter(
                models.Q(accession__atouts__icontains=critere)
                | models.Q(accession__tolerances__icontains=critere)
                | models.Q(accession__rendement__icontains=critere))

        if params.get("au_poids") in ("1", "true"):
            qs = qs.filter(vente_au_poids=True)
        return qs

    @action(detail=False, methods=["get"], url_path="points-de-retrait")
    def points_de_retrait(self, request):
        """Stations où le visiteur peut venir chercher sa commande."""
        sites = Site.objects.filter(point_de_retrait=True, actif=True).order_by("nom")
        return Response([{"id": site.pk, "nom": site.nom, "region": site.region}
                         for site in sites])

    @action(detail=False, methods=["get"], url_path="zones-livraison")
    def zones_livraison(self, request):
        """Barème de livraison proposé au visiteur."""
        zones = ZoneLivraison.objects.filter(active=True)
        return Response(ZoneLivraisonSerializer(zones, many=True).data)

    @action(detail=False, methods=["post"])
    def commander(self, request):
        """Passe une commande depuis la boutique, sans compte."""
        serializer = CommandePubliqueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        commande = serializer.save()
        JournalAudit.objects.create(
            action=JournalAudit.Action.CREATION, modele="Commande",
            objet_id=str(commande.pk),
            libelle=f"Commande boutique {commande.numero}",
            details={"total": str(commande.total), "client": commande.client.nom})
        notifications.commande_enregistree(commande)
        return Response(ConfirmationSerializer(commande).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="numeros-paiement")
    def numeros_paiement(self, request):
        """Comptes sur lesquels le client règle sa commande."""
        numeros = NumeroPaiement.objects.filter(actif=True)
        return Response(NumeroPaiementSerializer(numeros, many=True).data)

    @action(detail=False, methods=["post"], url_path="declarer-paiement",
            throttle_classes=[DebitDeclarationPaiement],
            parser_classes=[MultiPartParser, FormParser, JSONParser])
    def declarer_paiement(self, request):
        """Le client dit qu'il a payé et joint sa preuve. Rien n'avance tant
        qu'un agent n'a pas vérifié."""
        serializer = DeclarationPaiementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            paiement = serializer.save()
        except DjangoValidationError as erreur:
            raise en_erreur(erreur)
        JournalAudit.objects.create(
            action=JournalAudit.Action.MODIFICATION, modele="Paiement",
            objet_id=str(paiement.pk),
            libelle=f"Paiement déclaré pour {paiement.commande.numero}",
            details={"mode": paiement.mode, "reference": paiement.reference,
                     "capture": bool(paiement.capture)})
        return Response(
            {"detail": "Votre déclaration est enregistrée. Nous vérifions le "
                       "transfert et vous recevrez un SMS.",
             "numero": paiement.commande.numero,
             "statut": paiement.commande.statut},
            status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path=r"suivi/(?P<numero>BC-[0-9-]+)")
    def suivi(self, request, numero=None):
        """Suivi d'une commande par son numéro et le téléphone du client."""
        telephone = (request.query_params.get("telephone") or "").strip()
        if not telephone:
            return Response({"detail": "Indiquez le téléphone utilisé pour la commande."},
                            status=status.HTTP_400_BAD_REQUEST)
        commande = (Commande.objects.filter(numero=numero, client__telephone=telephone)
                    .select_related("client", "site_retrait")
                    .prefetch_related("lignes__produit").first())
        if not commande:
            return Response({"detail": "Aucune commande ne correspond."},
                            status=status.HTTP_404_NOT_FOUND)
        # Attention : ne pas nommer ce paramètre « format », réservé par DRF
        # pour la négociation de contenu (il répondrait 404).
        if request.query_params.get("pdf") in ("1", "true"):
            pdf = facture_commande(commande)
            reponse = HttpResponse(pdf.read(), content_type="application/pdf")
            reponse["Content-Disposition"] = (
                f'attachment; filename="facture_{commande.numero}.pdf"')
            return reponse
        return Response(ConfirmationSerializer(commande).data)


class NumeroPaiementViewSet(viewsets.ModelViewSet):
    """Comptes sur lesquels les clients paient. Modifiables sans mise en
    production : un numéro change plus souvent qu'une version du logiciel."""
    queryset = NumeroPaiement.objects.all()
    serializer_class = NumeroPaiementSerializer
    permission_classes = [DroitsParRole]
    roles_ecriture = [Role.ADMIN]
    filterset_fields = ["mode", "actif"]

    def perform_create(self, serializer):
        numero = serializer.save(cree_par=self.request.user)
        JournalAudit.objects.create(
            action=JournalAudit.Action.CREATION, modele="NumeroPaiement",
            objet_id=str(numero.pk), libelle=f"Numéro de paiement {numero}",
            utilisateur=self.request.user)

    def perform_update(self, serializer):
        numero = serializer.save(modifie_par=self.request.user)
        JournalAudit.objects.create(
            action=JournalAudit.Action.MODIFICATION, modele="NumeroPaiement",
            objet_id=str(numero.pk), libelle=f"Numéro de paiement {numero}",
            utilisateur=self.request.user)


class PaiementViewSet(viewsets.ReadOnlyModelViewSet):
    """File des paiements déclarés, et décision de l'agent."""
    queryset = Paiement.objects.select_related(
        "commande__client", "verifie_par").order_by("date")
    serializer_class = PaiementSerializer
    permission_classes = [DroitsParRole]
    filterset_fields = ["statut", "mode", "declare_par_client"]
    search_fields = ["commande__numero", "reference", "commande__client__nom"]
    ordering_fields = ["date", "montant"]
    roles_lecture = [Role.ADMIN, Role.COMMERCIAL, Role.DIRECTION]
    roles_ecriture = [Role.ADMIN, Role.COMMERCIAL]
    roles_validation = [Role.ADMIN, Role.COMMERCIAL]
    actions_validation = ("valider", "refuser")

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        if self.request.query_params.get("a_verifier") == "1":
            return qs.filter(statut=Paiement.Statut.ATTENTE, declare_par_client=True)
        return qs

    def _journaliser(self, paiement, libelle, details=None):
        JournalAudit.objects.create(
            action=JournalAudit.Action.MODIFICATION, modele="Paiement",
            objet_id=str(paiement.pk), libelle=libelle,
            utilisateur=self.request.user, details=details or {})

    @action(detail=True, methods=["post"])
    def valider(self, request, pk=None):
        paiement = self.get_object()
        try:
            paiement.valider(utilisateur=request.user)
        except DjangoValidationError as erreur:
            raise en_erreur(erreur)
        self._journaliser(paiement, f"Paiement validé pour {paiement.commande.numero}",
                          {"montant": str(paiement.montant)})
        notifications.commande_enregistree(paiement.commande)
        return Response(PaiementSerializer(paiement).data)

    @action(detail=True, methods=["post"])
    def refuser(self, request, pk=None):
        """Refus du paiement : la commande est annulée, ou rendue au client
        pour correction si l'erreur est rattrapable."""
        paiement = self.get_object()
        serializer = DecisionPaiementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        annuler = serializer.validated_data["annuler_commande"]
        try:
            paiement.refuser(serializer.validated_data.get("motif", ""),
                             utilisateur=request.user, annuler_commande=annuler)
        except DjangoValidationError as erreur:
            raise en_erreur(erreur)
        self._journaliser(
            paiement,
            f"Paiement refusé pour {paiement.commande.numero}",
            {"motif": paiement.motif, "commande_annulee": annuler})
        return Response(PaiementSerializer(paiement).data)


class TableauDeBordVentesView(APIView):
    """Chiffres de l'écran « Ventes » du back office."""
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.COMMERCIAL, Role.DIRECTION]

    def get(self, request):
        commandes = Commande.objects.exclude(statut=Commande.Statut.ANNULEE)
        a_preparer = commandes.filter(statut=Commande.Statut.PAYEE)
        produits = Produit.objects.all()
        ruptures = [p.nom for p in produits.filter(publie=True)
                    .select_related("lot") if not p.en_stock]
        return Response({
            "commandes": commandes.count(),
            "a_preparer": a_preparer.count(),
            "pretes": commandes.filter(statut=Commande.Statut.PRETE).count(),
            "produits_publies": produits.filter(publie=True).count(),
            "clients": Client.objects.count(),
            "ruptures": ruptures,
            "par_statut": [
                {"statut": code, "libelle": libelle,
                 "nombre": commandes.filter(statut=code).count()}
                for code, libelle in Commande.Statut.choices
                if code != Commande.Statut.ANNULEE
            ],
            "encaisse": Paiement.objects.filter(statut=Paiement.Statut.CONFIRME)
                        .aggregate(total=Sum("montant"))["total"] or 0,
        })


class ZoneLivraisonViewSet(viewsets.ModelViewSet):
    """Barème de livraison, tenu par le responsable commercial."""
    queryset = ZoneLivraison.objects.all()
    serializer_class = ZoneLivraisonSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.COMMERCIAL, Role.DIRECTION]
    filterset_fields = ["active"]
    search_fields = ["nom"]
