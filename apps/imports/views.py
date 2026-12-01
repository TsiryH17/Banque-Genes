from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.core.models import JournalAudit, Role
from apps.core.permissions import DroitsParRole
from apps.imports.models import ImportFichier, LigneRejetee
from apps.imports.serializers import ImportFichierListeSerializer, ImportFichierSerializer
from apps.imports.services import importer_accessions, importer_stocks

IMPORTEURS = {
    ImportFichier.TypeImport.ACCESSIONS: importer_accessions,
    ImportFichier.TypeImport.STOCKS: importer_stocks,
}


class ImportFichierViewSet(viewsets.ModelViewSet):
    """Dépôt d'un gabarit de collecte rempli par un département.

    Passer `simulation=1` dans le formulaire pour contrôler le fichier sans rien
    enregistrer : le rapport et les lignes rejetées sont renvoyés à l'identique.
    """
    queryset = ImportFichier.objects.select_related("utilisateur").prefetch_related("rejets")
    serializer_class = ImportFichierSerializer
    permission_classes = [DroitsParRole]
    roles_lecture = [Role.ADMIN, Role.DIRECTION, Role.CURATEUR, Role.TECHNICIEN]
    roles_ecriture = [Role.CURATEUR, Role.TECHNICIEN]
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["type_import", "statut", "departement"]

    @action(detail=False, methods=["get"])
    def gabarit(self, request):
        """Télécharge le gabarit de collecte vierge à envoyer aux départements."""
        fichier = settings.BASE_DIR / "docs" / "Gabarit_Collecte_BanqueGenes_FOFIFA.xlsx"
        if not fichier.exists():
            raise Http404("Le gabarit de collecte est introuvable sur le serveur.")
        return FileResponse(open(fichier, "rb"), as_attachment=True,
                            filename=fichier.name)

    def get_serializer_class(self):
        if self.action == "list":
            return ImportFichierListeSerializer
        return ImportFichierSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        telecharge = request.FILES.get("fichier")
        instance = serializer.save(
            utilisateur=request.user,
            nom_original=getattr(telecharge, "name", ""))

        simulation = str(request.data.get("simulation", "")) in ("1", "true", "True")
        importeur = IMPORTEURS.get(instance.type_import)
        if importeur is None:
            instance.statut = ImportFichier.Statut.ECHEC
            instance.rapport = {"erreur": "Type d'import non pris en charge pour l'instant."}
            instance.save()
            raise ValidationError(instance.rapport["erreur"])

        try:
            rapport = importeur(instance.fichier.path, utilisateur=request.user,
                                simulation=simulation)
        except Exception as erreur:  # fichier illisible ou gabarit non conforme
            instance.statut = ImportFichier.Statut.ECHEC
            instance.rapport = {"erreur": str(erreur)}
            instance.save()
            raise ValidationError({"fichier": str(erreur)})

        instance.lignes_total = rapport.lignes_lues
        instance.lignes_acceptees = rapport.acceptes
        instance.lignes_rejetees = len(rapport.rejets)
        instance.rapport = rapport.en_dictionnaire()
        instance.statut = (ImportFichier.Statut.SIMULATION if simulation
                           else ImportFichier.Statut.TERMINE)
        instance.save()

        LigneRejetee.objects.bulk_create([
            LigneRejetee(import_fichier=instance, numero_ligne=rejet["ligne"],
                         donnees=rejet["donnees"], erreurs=rejet["erreurs"])
            for rejet in rapport.rejets])

        JournalAudit.tracer(request.user, JournalAudit.Action.IMPORT, instance,
                            libelle=f"Import {instance.get_type_import_display()}",
                            **instance.rapport)
        return Response(ImportFichierSerializer(instance).data,
                        status=status.HTTP_201_CREATED)
