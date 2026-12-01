from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from apps.core.models import JournalAudit, Role, Utilisateur


class UtilisateurSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source="get_role_display", read_only=True)
    nom_complet = serializers.SerializerMethodField()
    sites_noms = serializers.SerializerMethodField()

    class Meta:
        model = Utilisateur
        fields = ["id", "username", "first_name", "last_name", "nom_complet", "email",
                  "role", "role_libelle", "fonction", "telephone", "sites", "sites_noms",
                  "domaines", "is_active", "doit_changer_mot_de_passe", "last_login",
                  "demande_en_attente", "message_demande", "date_demande"]
        read_only_fields = ["id", "doit_changer_mot_de_passe", "last_login",
                            "demande_en_attente", "message_demande", "date_demande"]

    def get_nom_complet(self, obj):
        return str(obj)

    def get_sites_noms(self, obj):
        return [site.nom for site in obj.sites.all()]

    def validate_username(self, valeur):
        """L'identifiant sert à se connecter : il ne tolère ni espace ni accent."""
        valeur = valeur.strip()
        if not valeur.replace(".", "").replace("-", "").replace("_", "").isalnum():
            raise serializers.ValidationError(
                "L'identifiant n'accepte que des lettres, des chiffres, "
                "un point, un tiret ou un souligné. Exemple : rakoto.aina")
        if not valeur.isascii():
            raise serializers.ValidationError(
                "L'identifiant ne doit pas contenir d'accent.")
        return valeur.lower()


class ChangementMotDePasseSerializer(serializers.Serializer):
    """Chacun change son propre mot de passe, en prouvant qu'il connaît l'ancien."""
    ancien = serializers.CharField(write_only=True)
    nouveau = serializers.CharField(write_only=True)

    def validate_ancien(self, valeur):
        utilisateur = self.context["request"].user
        if not utilisateur.check_password(valeur):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return valeur

    def validate_nouveau(self, valeur):
        utilisateur = self.context["request"].user
        # Les règles du projet : longueur, pas uniquement des chiffres,
        # pas un mot de passe courant, pas trop proche du nom d'utilisateur.
        validate_password(valeur, utilisateur)
        return valeur

    def validate(self, donnees):
        if donnees["ancien"] == donnees["nouveau"]:
            raise serializers.ValidationError(
                {"nouveau": "Le nouveau mot de passe doit être différent de l'ancien."})
        return donnees


class JournalAuditSerializer(serializers.ModelSerializer):
    utilisateur_nom = serializers.SerializerMethodField()
    action_libelle = serializers.CharField(source="get_action_display", read_only=True)

    def get_utilisateur_nom(self, obj):
        """Une action peut venir d'un visiteur : on renvoie alors une chaîne vide,
        pas la représentation de None."""
        return str(obj.utilisateur) if obj.utilisateur_id else ""

    class Meta:
        model = JournalAudit
        fields = ["id", "date", "utilisateur", "utilisateur_nom", "action",
                  "action_libelle", "modele", "objet_id", "libelle", "details"]


class DemandeAccesSerializer(serializers.ModelSerializer):
    """Demande d'accès déposée par un agent du FOFIFA.

    Elle crée un compte **fermé**. Rien ne s'ouvre tant qu'un administrateur
    n'a pas validé : ni rôle, ni périmètre, ni connexion possible. L'agent
    choisit son mot de passe tout de suite, pour qu'il n'y ait rien à se
    transmettre le jour de la validation.
    """
    mot_de_passe = serializers.CharField(write_only=True)

    class Meta:
        model = Utilisateur
        fields = ["username", "first_name", "last_name", "email", "telephone",
                  "fonction", "message_demande", "mot_de_passe"]
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
            "email": {"required": True, "allow_blank": False},
            "fonction": {"required": True, "allow_blank": False},
            # Sans cela, la contrainte d'unicité de Django répond avant nous,
            # avec « Un utilisateur avec ce nom existe déjà. » — exact, mais
            # qui ne dit pas quoi faire. `validate_username` s'en charge et
            # oriente vers la réinitialisation.
            "username": {"validators": []},
        }

    def validate_username(self, valeur):
        valeur = valeur.strip().lower()
        if not valeur.isascii() or not valeur.replace(".", "").replace(
                "-", "").replace("_", "").isalnum():
            raise serializers.ValidationError(
                "L'identifiant n'accepte que des lettres sans accent, des "
                "chiffres, un point, un tiret ou un souligné. Exemple : rakoto.aina")
        if Utilisateur.objects.filter(username__iexact=valeur).exists():
            raise serializers.ValidationError(
                "Cet identifiant est déjà pris. Si c'est le vôtre et que vous "
                "avez perdu votre mot de passe, demandez une réinitialisation "
                "à votre administrateur.")
        return valeur

    def validate_email(self, valeur):
        valeur = valeur.strip().lower()
        autorises = getattr(settings, "DOMAINES_COURRIEL_AUTORISES", [])
        if autorises and valeur.rsplit("@", 1)[-1] not in autorises:
            raise serializers.ValidationError(
                "Utilisez votre adresse professionnelle "
                + " ou ".join(f"@{domaine}" for domaine in autorises) + ".")
        if Utilisateur.objects.filter(email__iexact=valeur).exists():
            raise serializers.ValidationError(
                "Une demande ou un compte existe déjà avec cette adresse.")
        return valeur

    def validate_mot_de_passe(self, valeur):
        validate_password(valeur)
        return valeur

    def create(self, donnees):
        mot_de_passe = donnees.pop("mot_de_passe")
        utilisateur = Utilisateur(
            **donnees,
            is_active=False,            # aucune connexion possible
            demande_en_attente=True,
            date_demande=timezone.now(),
            role=Role.TECHNICIEN,       # provisoire : l'administrateur tranche
        )
        utilisateur.set_password(mot_de_passe)
        utilisateur.save()
        return utilisateur


class ValidationAccesSerializer(serializers.Serializer):
    """Ce que l'administrateur décide en validant : le rôle et le périmètre.

    Ils ne sont jamais repris de la demande : c'est le seul point où l'on
    pourrait laisser quelqu'un choisir ses propres droits.
    """
    role = serializers.ChoiceField(choices=Role.choices)
    sites = serializers.ListField(child=serializers.IntegerField(), required=False,
                                  default=list)
    domaines = serializers.ListField(child=serializers.CharField(), required=False,
                                     default=list)


class RefusAccesSerializer(serializers.Serializer):
    motif = serializers.CharField(allow_blank=False)
