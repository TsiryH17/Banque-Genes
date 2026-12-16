import csv
from decimal import InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import (FormParser, JSONParser,
                                    MultiPartParser)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.conservation.alertes import alertes_de
from apps.conservation.statistiques import (annees_disponibles, en_lignes_csv,
                                            statistiques)
from apps.conservation.etiquettes import etiquette_accession
from apps.conservation.models import (Accession, Lot, Mouvement, Observation, Regeneration,
                                      TestViabilite)
from apps.conservation.serializers import (AccessionDetailSerializer,
                                           AccessionPubliqueSerializer, AccessionSerializer,
                                           LotSerializer, MouvementSerializer,
                                           ObservationSerializer, RegenerationSerializer,
                                           TestViabiliteSerializer)
from apps.core.models import Domaine, JournalAudit, Role
from apps.core.permissions import DroitsParRole
from apps.referentiels.models import Partenaire

CHAMPS_MCPD = ["ACCENUMB", "GENUS", "SPECIES", "SUBTAXA", "CROPNAME", "ACCENAME",
               "SAMPSTAT", "ORIGCTY", "COLLSITE", "DECLATITUDE", "DECLONGITUDE",
               "ELEVATION", "ACQDATE", "COLLNAME", "DONORNAME", "DONORNUMB",
               "STORAGE", "DUPLSITE", "INSTCODE", "REMARKS"]


class VueTracee(viewsets.ModelViewSet):
    """Enregistre l'auteur et alimente le journal d'audit à chaque écriture."""

    def perform_create(self, serializer):
        instance = serializer.save(cree_par=self.request.user, modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.CREATION, instance)

    def perform_update(self, serializer):
        instance = serializer.save(modifie_par=self.request.user)
        JournalAudit.tracer(self.request.user, JournalAudit.Action.MODIFICATION, instance)


class AccessionViewSet(VueTracee):
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = (Accession.objects.select_related("taxon", "site_detenteur", "curateur")
                .prefetch_related("lots"))
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR]
    filterset_fields = ["domaine", "taxon__filiere", "statut", "site_detenteur", "taxon",
                        "curateur",
                        "visible_catalogue", "disponible_distribution", "sous_smta",
                        "type_conservation"]
    search_fields = ["numero", "nom_accession", "taxon__genre", "taxon__espece",
                     "taxon__nom_commun", "taxon__nom_malgache"]
    ordering_fields = ["numero", "date_acquisition", "cree_le"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return AccessionDetailSerializer
        return AccessionSerializer

    def get_queryset(self):
        """Un curateur ne voit que ses domaines et ses sites."""
        qs = super().get_queryset()
        utilisateur = self.request.user
        if utilisateur.voit_tout:
            return qs
        if utilisateur.domaines:
            qs = qs.filter(domaine__in=utilisateur.domaines)
        sites = list(utilisateur.sites.values_list("pk", flat=True))
        if sites:
            qs = qs.filter(site_detenteur__in=sites)
        return qs

    def destroy(self, request, *args, **kwargs):
        return Response(
            {"detail": "Une accession ne se supprime pas. Passez son statut à "
                       "« historique » pour que son numéro ne soit jamais réutilisé."},
            status=status.HTTP_409_CONFLICT)

    @action(detail=True, methods=["get"])
    def etiquette(self, request, pk=None):
        """Étiquette PDF à coller sur la boîte, avec QR code du numéro."""
        accession = self.get_object()
        try:
            copies = max(1, min(24, int(request.query_params.get("copies", 1))))
        except (TypeError, ValueError):
            copies = 1
        pdf = etiquette_accession(
            accession,
            lots=accession.lots.select_related("emplacement__site").order_by("usage"),
            copies=copies)
        reponse = HttpResponse(pdf.read(), content_type="application/pdf")
        reponse["Content-Disposition"] = (
            f'attachment; filename="etiquette_{accession.numero}.pdf"')
        return reponse

    @action(detail=False, methods=["get"], url_path="export-mcpd")
    def export_mcpd(self, request):
        """Export au format FAO/Bioversity, prêt pour Genesys."""
        reponse = HttpResponse(content_type="text/csv; charset=utf-8")
        reponse["Content-Disposition"] = 'attachment; filename="accessions_mcpd.csv"'
        reponse.write("﻿")
        ecrivain = csv.DictWriter(reponse, fieldnames=CHAMPS_MCPD, delimiter=";")
        ecrivain.writeheader()
        for accession in self.filter_queryset(self.get_queryset()):
            ecrivain.writerow(accession.donnees_mcpd())
        JournalAudit.objects.create(
            utilisateur=request.user, action=JournalAudit.Action.MODIFICATION,
            modele="Accession", libelle="Export MCPD")
        return reponse


class LotViewSet(VueTracee):
    queryset = Lot.objects.select_related("accession__taxon", "emplacement__site")
    serializer_class = LotSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    actions_validation = ("sortir",)
    roles_validation = [Role.CURATEUR]
    filterset_fields = ["accession", "usage", "unite", "emplacement",
                        "emplacement__site", "accession__domaine"]
    search_fields = ["code", "accession__numero", "accession__nom_accession"]
    ordering_fields = ["code", "quantite", "dernier_taux", "date_dernier_test",
                       "accession__numero"]

    def get_queryset(self):
        qs = super().get_queryset()
        parametres = self.request.query_params
        if parametres.get("bloques") == "1":
            qs = qs.filter(
                Q(dernier_taux__lt=settings.SEUIL_GERMINATION_DEFAUT)
                | Q(quantite__lt=settings.SEUIL_QUANTITE_CRITIQUE,
                    unite__in=[Lot.Unite.GRAINES, Lot.Unite.PLANTS, Lot.Unite.VITROPLANTS,
                               Lot.Unite.BOUTURES, Lot.Unite.TETES, Lot.Unite.GENITEURS]))
        if parametres.get("vendables") == "1":
            qs = qs.filter(usage=Lot.Usage.COMMERCIAL)
        return qs

    @action(detail=True, methods=["post"])
    def sortir(self, request, pk=None):
        """Sortie de matériel : réservée au curateur, refusée si le lot est bloqué.

        Le destinataire est obligatoire. C'est la réponse au problème des
        sorties qui n'apparaissent nulle part : six mois plus tard, une ligne
        « sortie de matériel · 12 kg » sans destinataire ne permet ni de
        retrouver la semence, ni de demander des comptes.
        """
        lot = self.get_object()
        beneficiaire_id = request.data.get("beneficiaire")
        destination = (request.data.get("destination") or "").strip()
        reference = (request.data.get("reference") or "").strip()
        if not (beneficiaire_id or destination or reference):
            raise ValidationError({"destination": (
                "Indiquez qui reçoit la semence — partenaire, service, projet — "
                "ou la référence de la pièce (demande, bordereau, commande).")})
        beneficiaire = None
        if beneficiaire_id:
            beneficiaire = Partenaire.objects.filter(pk=beneficiaire_id).first()
            if beneficiaire is None:
                raise ValidationError({"beneficiaire": "Partenaire inconnu."})
        try:
            mouvement = lot.sortir(
                quantite=request.data.get("quantite"),
                motif=request.data.get("motif", "Sortie de matériel"),
                utilisateur=request.user, reference=reference,
                beneficiaire=beneficiaire, destination=destination)
        except (DjangoValidationError, TypeError, ValueError) as erreur:
            raise ValidationError(getattr(erreur, "messages", [str(erreur)]))
        JournalAudit.tracer(request.user, JournalAudit.Action.SORTIE, lot,
                            quantite=str(mouvement.quantite), motif=mouvement.motif,
                            destination=destination or (beneficiaire.nom if beneficiaire
                                                        else reference))
        return Response(MouvementSerializer(mouvement).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def entrer(self, request, pk=None):
        lot = self.get_object()
        try:
            mouvement = lot.entrer(
                quantite=request.data.get("quantite"),
                motif=request.data.get("motif", "Entrée de matériel"),
                utilisateur=request.user,
                reference=(request.data.get("reference") or "").strip(),
                destination=(request.data.get("provenance") or "").strip())
        except (DjangoValidationError, TypeError, ValueError) as erreur:
            raise ValidationError(getattr(erreur, "messages", [str(erreur)]))
        return Response(MouvementSerializer(mouvement).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def ajuster(self, request, pk=None):
        """Correction d'inventaire, motif obligatoire, inscrite au journal."""
        lot = self.get_object()
        try:
            mouvement = lot.ajuster(
                nouvelle_quantite=request.data.get("quantite"),
                motif=(request.data.get("motif") or "").strip(),
                utilisateur=request.user,
                reference=(request.data.get("reference") or "").strip())
        except (DjangoValidationError, TypeError, ValueError, InvalidOperation) as erreur:
            raise ValidationError(getattr(erreur, "messages", [str(erreur)]))
        if mouvement is None:
            return Response({"detail": "La quantité est inchangée."},
                            status=status.HTTP_200_OK)
        JournalAudit.tracer(request.user, JournalAudit.Action.MODIFICATION, lot,
                            libelle=f"Ajustement d'inventaire {lot.code}",
                            ecart=str(mouvement.quantite), motif=mouvement.motif)
        return Response(MouvementSerializer(mouvement).data,
                        status=status.HTTP_201_CREATED)


class TestViabiliteViewSet(VueTracee):
    queryset = TestViabilite.objects.select_related("lot__accession")
    serializer_class = TestViabiliteSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    filterset_fields = ["lot", "lot__accession"]
    ordering_fields = ["date", "taux_germination"]


class MouvementViewSet(viewsets.ReadOnlyModelViewSet):
    """Journal des entrées et sorties. Les lignes se créent par les actions
    « sortir », « entrer » et « ajuster », jamais à la main : c'est ce qui en
    fait une pièce de contrôle et non un cahier qu'on remplit après coup."""
    queryset = Mouvement.objects.select_related(
        "lot__accession", "lot__emplacement__site", "utilisateur", "beneficiaire",
        "etape__plan")
    serializer_class = MouvementSerializer
    permission_classes = [DroitsParRole]
    filterset_fields = ["lot", "type", "lot__accession", "utilisateur",
                        "beneficiaire", "lot__usage", "lot__emplacement__site",
                        "etape", "etape__plan"]
    search_fields = ["motif", "reference", "destination", "lot__code",
                     "lot__accession__numero"]
    ordering_fields = ["date", "quantite"]

    def get_queryset(self):
        qs = super().get_queryset()
        parametres = self.request.query_params
        depuis, jusqu_a = parametres.get("depuis"), parametres.get("jusqu_a")
        if depuis:
            qs = qs.filter(date__date__gte=depuis)
        if jusqu_a:
            qs = qs.filter(date__date__lte=jusqu_a)
        # Les sorties dont on ne saurait pas, dans six mois, dire où est
        # passée la semence : ni pièce, ni bénéficiaire, ni destination.
        if parametres.get("non_justifies") == "1":
            qs = qs.filter(type=Mouvement.Type.SORTIE, reference="",
                           beneficiaire__isnull=True, destination="")
        return qs

    @action(detail=False, methods=["get"])
    def export(self, request):
        """Journal en CSV, pour le contrôle interne et les audits."""
        reponse = HttpResponse(content_type="text/csv; charset=utf-8")
        reponse["Content-Disposition"] = 'attachment; filename="mouvements_stock.csv"'
        reponse.write("\ufeff")
        colonnes = ["date", "type", "accession", "lot", "emplacement", "quantite",
                    "unite", "solde_apres", "motif", "reference", "beneficiaire",
                    "destination", "plan", "agent", "justifie"]
        ecrivain = csv.writer(reponse, delimiter=";")
        ecrivain.writerow(colonnes)
        for mouvement in self.filter_queryset(self.get_queryset()):
            ecrivain.writerow([
                mouvement.date.strftime("%d/%m/%Y %H:%M"),
                mouvement.get_type_display(),
                mouvement.lot.accession.numero,
                mouvement.lot.code,
                mouvement.lot.emplacement.chemin(),
                mouvement.quantite,
                mouvement.lot.get_unite_display(),
                mouvement.solde_apres if mouvement.solde_apres is not None else "",
                mouvement.motif,
                mouvement.reference,
                mouvement.beneficiaire.nom if mouvement.beneficiaire_id else "",
                mouvement.destination,
                mouvement.etape.plan.numero if mouvement.etape_id else "",
                str(mouvement.utilisateur) if mouvement.utilisateur_id
                else "— non identifié —",
                "oui" if mouvement.justifie else "NON",
            ])
        JournalAudit.objects.create(
            utilisateur=request.user, action=JournalAudit.Action.MODIFICATION,
            modele="Mouvement", libelle="Export du journal des mouvements")
        return reponse


class RegenerationViewSet(VueTracee):
    queryset = Regeneration.objects.select_related("lot_source__accession", "parcelle")
    serializer_class = RegenerationSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    filterset_fields = ["statut", "campagne", "lot_source"]


class ObservationViewSet(VueTracee):
    queryset = Observation.objects.select_related("accession", "descripteur")
    serializer_class = ObservationSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [r.value for r in Role]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    filterset_fields = ["accession", "descripteur", "campagne"]


class CataloguePublicViewSet(viewsets.ReadOnlyModelViewSet):
    """Catalogue ouvert : uniquement les accessions publiées, sans lieu de collecte."""
    serializer_class = AccessionPubliqueSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    lookup_field = "numero"
    filterset_fields = ["domaine", "disponible_distribution", "sous_smta",
                        "taxon__filiere"]
    search_fields = ["numero", "nom_accession", "taxon__nom_commun", "taxon__nom_malgache"]

    def get_queryset(self):
        # Les produits sont préchargés : sans cela, une page de 24 accessions
        # déclencherait 24 requêtes de plus pour afficher « commander ».
        return (Accession.objects
                .filter(visible_catalogue=True, statut=Accession.Statut.ACTIVE)
                .select_related("taxon")
                .prefetch_related("produits__lot")
                .order_by("numero"))


class TableauDeBordView(APIView):
    """Chiffres de l'écran d'accueil du back office."""
    permission_classes = [DroitsParRole]

    def get(self, request):
        # Import local : la conservation ne dépend pas des ventes au chargement
        # du module, et ce compteur est le seul lien entre les deux.
        from apps.ventes.models import Paiement

        accessions = Accession.objects.filter(statut=Accession.Statut.ACTIVE)
        lots = Lot.objects.all()
        bloques = [lot for lot in lots.select_related("accession__taxon") if lot.bloque]

        par_domaine = [
            {"domaine": code, "libelle": libelle,
             "accessions": accessions.filter(domaine=code).count()}
            for code, libelle in Domaine.choices
        ]
        return Response({
            "accessions": accessions.count(),
            "accessions_publiees": accessions.filter(visible_catalogue=True).count(),
            "lots": lots.count(),
            "sites": accessions.values("site_detenteur").distinct().count(),
            "lots_bloques": len(bloques),
            "seuil_germination": settings.SEUIL_GERMINATION_DEFAUT,
            "par_domaine": par_domaine,
            "stock_commercial": lots.filter(usage=Lot.Usage.COMMERCIAL).aggregate(
                total=Sum("quantite"))["total"] or 0,
            # Un client qui a payé attend : le compteur doit se voir au menu.
            "paiements_a_verifier": Paiement.objects.filter(
                statut=Paiement.Statut.ATTENTE, declare_par_client=True).count(),
            "regenerations_en_cours": Regeneration.objects.filter(
                statut__in=[Regeneration.Statut.PLANIFIEE,
                            Regeneration.Statut.EN_COURS]).count(),
            "alertes": LotSerializer(
                sorted(bloques, key=lambda lot: lot.dernier_taux or 0)[:20], many=True).data,
        })


class MesAlertesView(APIView):
    """Ce qui demande une action, pour la personne connectée.

    Même source que l'envoi hebdomadaire : l'écran et le courriel du lundi ne
    doivent jamais raconter deux histoires différentes.
    """
    permission_classes = [DroitsParRole]

    def get(self, request):
        alertes = alertes_de(request.user)

        def lot_en_bref(lot):
            return {
                "id": lot.pk, "code": lot.code,
                "accession": lot.accession.numero,
                "nom": lot.accession.nom_accession or "",
                "emplacement": str(lot.emplacement) if lot.emplacement_id else "",
                "taux": lot.dernier_taux,
                "date_dernier_test": lot.date_dernier_test,
                "quantite": lot.quantite,
                "unite": lot.get_unite_display(),
                "usage": lot.get_usage_display(),
            }

        return Response({
            "total": alertes["total"],
            "lots_bloques": [lot_en_bref(l) for l in alertes["lots_bloques"][:50]],
            "lots_a_tester": [lot_en_bref(l) for l in alertes["lots_a_tester"][:50]],
            "regenerations_en_retard": [{
                "id": r.pk,
                "lot": r.lot_source.code,
                "accession": r.lot_source.accession.numero,
                "campagne": r.campagne,
                "statut": r.get_statut_display(),
                "date": r.date_recolte or r.date_semis,
            } for r in alertes["regenerations_en_retard"][:50]],
        })


class StatistiquesView(APIView):
    """Indicateurs d'une année, pour les rapports.

    `?annee=2026` choisit l'année, `?csv=1` renvoie le même contenu en tableau.
    Le paramètre s'appelle `csv` et non `format` : `format` est réservé par
    Django REST pour la négociation de contenu.
    """
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.ADMIN, Role.DIRECTION, Role.CURATEUR, Role.COMMERCIAL]

    def get(self, request):
        annee = request.query_params.get("annee")
        stats = statistiques(annee, request.user)

        if request.query_params.get("csv") == "1":
            reponse = HttpResponse(content_type="text/csv; charset=utf-8")
            reponse["Content-Disposition"] = (
                f'attachment; filename="statistiques_{stats["annee"]}.csv"')
            # Marqueur d'encodage écrit une seule fois : sans lui, Excel sous
            # Windows massacre les accents ; déclaré dans le type de contenu,
            # Django le réécrirait à chaque ligne.
            reponse.write("\ufeff")
            graveur = csv.writer(reponse, delimiter=";")
            for ligne in en_lignes_csv(stats):
                graveur.writerow(ligne)
            return reponse

        stats["annees"] = annees_disponibles()
        return Response(stats)


class RechercheCodeView(APIView):
    """Résout un code scanné sur une étiquette.

    L'étiquette porte le numéro d'accession, mais les équipes écrivent aussi
    des codes de lot à la main : on accepte les deux et on dit où aller.
    Le périmètre de la personne s'applique — scanner n'ouvre pas une porte
    que les écrans tiennent fermée.
    """
    permission_classes = [DroitsParRole]

    def get(self, request):
        code = (request.query_params.get("code") or "").strip()
        if not code:
            return Response({"detail": "Aucun code transmis."},
                            status=status.HTTP_400_BAD_REQUEST)

        utilisateur = request.user
        accessions = Accession.objects.select_related("taxon")
        lots = Lot.objects.select_related("accession__taxon", "emplacement")
        if not utilisateur.voit_tout:
            if utilisateur.domaines:
                accessions = accessions.filter(domaine__in=utilisateur.domaines)
                lots = lots.filter(accession__domaine__in=utilisateur.domaines)
            sites = list(utilisateur.sites.values_list("pk", flat=True))
            if sites:
                accessions = accessions.filter(site_detenteur__in=sites)
                lots = lots.filter(emplacement__site__in=sites)

        accession = accessions.filter(numero__iexact=code).first()
        if accession:
            return Response({"type": "accession", "id": accession.pk,
                             "numero": accession.numero,
                             "libelle": accession.nom_accession or str(accession.taxon)})

        lot = lots.filter(code__iexact=code).first()
        if lot:
            return Response({"type": "lot", "id": lot.pk, "code": lot.code,
                             "accession_id": lot.accession_id,
                             "numero": lot.accession.numero,
                             "libelle": f"{lot.code} · {lot.accession.numero}",
                             "bloque": lot.bloque})

        return Response({"detail": f"Aucune accession ni lot ne porte le code « {code} ». "
                                   "Il peut appartenir à un autre site que le vôtre."},
                        status=status.HTTP_404_NOT_FOUND)
