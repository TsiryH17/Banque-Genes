from decimal import Decimal

from rest_framework import serializers

from apps.referentiels.models import Site
from apps.ventes.models import (Client, Commande, LigneCommande, NumeroPaiement,
                                Paiement, Produit, ZoneLivraison)


class ProduitSerializer(serializers.ModelSerializer):
    categorie_libelle = serializers.CharField(source="get_categorie_display", read_only=True)
    accession_numero = serializers.CharField(source="accession.numero", read_only=True)
    lot_code = serializers.CharField(source="lot.code", read_only=True)
    site_retrait_nom = serializers.CharField(source="site_retrait.nom", read_only=True)
    stock_disponible = serializers.IntegerField(read_only=True)
    en_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Produit
        fields = ["id", "nom", "categorie", "categorie_libelle", "domaine", "description",
                  "accession", "accession_numero", "lot", "lot_code", "conditionnement",
                  "quantite_par_unite", "prix", "photo", "site_retrait", "site_retrait_nom",
                  "saison", "publie", "precommande", "stock_disponible", "en_stock"]

    def validate(self, donnees):
        """Les règles du modèle valent aussi pour l'API."""
        instance = Produit(**{**self._champs_actuels(), **donnees})
        instance.pk = self.instance.pk if self.instance else None
        instance.clean()
        return donnees

    def _champs_actuels(self):
        if not self.instance:
            return {}
        return {champ: getattr(self.instance, champ)
                for champ in ("nom", "categorie", "domaine", "description", "accession",
                              "lot", "conditionnement", "quantite_par_unite", "prix",
                              "site_retrait", "saison", "publie", "precommande")}

    def _photo_absente(self):
        return not (self.instance and self.instance.photo)


class ProduitBoutiqueSerializer(serializers.ModelSerializer):
    """Vue publique : ni le lot, ni l'emplacement, ni les quantités exactes."""
    categorie_libelle = serializers.CharField(source="get_categorie_display", read_only=True)
    origine = serializers.CharField(source="accession.numero", read_only=True)
    retrait = serializers.CharField(source="site_retrait.nom", read_only=True)
    en_stock = serializers.BooleanField(read_only=True)
    # Conduite culturale : elle appartient à la variété, pas au conditionnement.
    # Deux sachets de tailles différentes partagent la même fiche.
    variete = serializers.SerializerMethodField()
    # Ce qui décide de l'achat doit être lisible sur la carte, pas seulement
    # dans la fiche : cycle, altitude, germination, prix au kilo.
    resume = serializers.SerializerMethodField()
    germination = serializers.SerializerMethodField()
    prix_kilo = serializers.SerializerMethodField()
    # Une variété, une photo. Un sac de 5 kg et un sac de 10 kg sont deux
    # produits mais la même plante : à défaut de photo propre, celle de
    # l'accession fait l'affaire, et le curateur n'a pas à la reverser.
    photo = serializers.SerializerMethodField()
    photo_origine = serializers.SerializerMethodField()

    class Meta:
        model = Produit
        fields = ["id", "nom", "categorie", "categorie_libelle", "domaine", "description",
                  "conditionnement", "quantite_par_unite", "prix", "photo",
                  "photo_origine", "saison",
                  "origine", "retrait", "en_stock", "precommande",
                  "vente_au_poids", "prix_kilo", "quantite_min_g", "pas_g",
                  "resume", "germination", "variete"]

    def _url(self, fichier):
        if not fichier:
            return None
        requete = self.context.get("request")
        return requete.build_absolute_uri(fichier.url) if requete else fichier.url

    def get_photo(self, produit):
        return self._url(produit.photo) or self._url(
            produit.accession.photo if produit.accession else None)

    def get_photo_origine(self, produit):
        """D'où vient l'image affichée : du produit, ou reprise de l'accession."""
        if produit.photo:
            return "produit"
        if produit.accession and produit.accession.photo:
            return "accession"
        return None

    def get_prix_kilo(self, produit):
        tarif = produit.prix_kilo
        return str(tarif) if tarif is not None else None

    def get_germination(self, produit):
        """Dernier test de viabilité du lot vendu : l'argument le plus fort."""
        if not produit.lot:
            return None
        test = produit.lot.tests.order_by("-date").first()
        if not test:
            return None
        return {"taux": test.taux_germination, "date": test.date}

    def get_resume(self, produit):
        """Les trois pastilles de la carte produit."""
        accession = produit.accession
        if not accession:
            return []
        pastilles = []
        if accession.cycle_jours:
            pastilles.append(f"{accession.cycle_jours} jours")
        if accession.altitude_min_m and accession.altitude_max_m:
            pastilles.append(f"{accession.altitude_min_m}–{accession.altitude_max_m} m")
        elif accession.zones_adaptees:
            pastilles.append(accession.zones_adaptees.split(",")[0].strip())
        if accession.atouts:
            pastilles.append(accession.atouts.split(",")[0].strip())
        return pastilles[:3]

    def get_variete(self, produit):
        accession = produit.accession
        if not accession or not accession.fiche_renseignee:
            return None
        return {
            "nom": accession.nom_accession or "",
            "cycle_jours": accession.cycle_jours,
            "dose_par_hectare": (str(accession.dose_par_hectare)
                                 if accession.dose_par_hectare is not None else None),
            "altitude_min_m": accession.altitude_min_m,
            "altitude_max_m": accession.altitude_max_m,
            "lieu_collecte": accession.lieu_collecte,
            "annee_collecte": (accession.date_acquisition.year
                               if accession.date_acquisition else None),
            "rendement": accession.rendement,
            "zones_adaptees": accession.zones_adaptees,
            "atouts": accession.atouts,
            "tolerances": accession.tolerances,
            "conseils_culture": accession.conseils_culture,
        }


class ClientSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    nombre_commandes = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = ["id", "nom", "type", "type_libelle", "telephone", "email", "region",
                  "adresse", "nombre_commandes"]

    def get_nombre_commandes(self, obj):
        return obj.commandes.count()


class LigneCommandeSerializer(serializers.ModelSerializer):
    produit_nom = serializers.CharField(source="produit.nom", read_only=True)
    conditionnement = serializers.CharField(source="produit.conditionnement", read_only=True)
    montant = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = LigneCommande
        fields = ["id", "produit", "produit_nom", "conditionnement", "quantite",
                  "au_poids", "grammes", "prix_unitaire", "montant"]
        extra_kwargs = {"prix_unitaire": {"required": False}}


class PaiementSerializer(serializers.ModelSerializer):
    mode_libelle = serializers.CharField(source="get_mode_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    commande_numero = serializers.CharField(source="commande.numero", read_only=True)
    client_nom = serializers.CharField(source="commande.client.nom", read_only=True)
    client_telephone = serializers.CharField(source="commande.client.telephone", read_only=True)
    montant_attendu = serializers.DecimalField(source="commande.total", max_digits=14,
                                               decimal_places=2, read_only=True)
    ecart = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    verifie_par_nom = serializers.CharField(source="verifie_par.get_full_name",
                                            read_only=True)

    class Meta:
        model = Paiement
        fields = ["id", "commande", "commande_numero", "client_nom", "client_telephone",
                  "mode", "mode_libelle", "montant", "montant_attendu", "ecart",
                  "reference", "numero_payeur", "capture", "declare_par_client",
                  "statut", "statut_libelle", "date", "date_verification",
                  "verifie_par_nom", "motif"]
        read_only_fields = ["statut", "date_verification", "verifie_par_nom", "motif"]


class NumeroPaiementSerializer(serializers.ModelSerializer):
    mode_libelle = serializers.CharField(source="get_mode_display", read_only=True)

    class Meta:
        model = NumeroPaiement
        fields = ["id", "mode", "mode_libelle", "numero", "titulaire", "actif", "ordre"]


class DeclarationPaiementSerializer(serializers.Serializer):
    """Ce que le client envoie depuis la boutique après avoir payé.

    La commande est retrouvée par son numéro ET le téléphone qui l'a passée :
    sans le second, n'importe qui pourrait déclarer sur la commande d'un autre.
    """
    numero = serializers.CharField(max_length=20)
    telephone = serializers.CharField(max_length=30)
    mode = serializers.ChoiceField(choices=Paiement.Mode.choices)
    reference = serializers.CharField(max_length=100, required=False, allow_blank=True)
    numero_payeur = serializers.CharField(max_length=40, required=False, allow_blank=True)
    capture = serializers.ImageField(required=False, allow_null=True)

    TAILLE_MAX = 5 * 1024 * 1024

    def validate_capture(self, fichier):
        if fichier and fichier.size > self.TAILLE_MAX:
            raise serializers.ValidationError(
                "Image trop lourde : 5 Mo au maximum.")
        return fichier

    def validate(self, donnees):
        if not (donnees.get("reference", "").strip() or donnees.get("capture")):
            raise serializers.ValidationError(
                "Donnez la référence de la transaction ou la capture d'écran.")
        commande = Commande.objects.filter(
            numero=donnees["numero"].strip(),
            client__telephone=donnees["telephone"].strip()).first()
        if not commande:
            raise serializers.ValidationError(
                "Aucune commande ne correspond à ce numéro et à ce téléphone.")
        donnees["commande"] = commande
        return donnees

    def create(self, donnees):
        commande = donnees["commande"]
        return commande.declarer_paiement(
            mode=donnees["mode"], montant=commande.total,
            reference=donnees.get("reference", "").strip(),
            numero_payeur=donnees.get("numero_payeur", "").strip(),
            capture=donnees.get("capture"))


class DecisionPaiementSerializer(serializers.Serializer):
    """Ce que l'agent décide : valider, demander une correction, ou annuler."""
    motif = serializers.CharField(required=False, allow_blank=True)
    annuler_commande = serializers.BooleanField(default=True)


class CommandeSerializer(serializers.ModelSerializer):
    lignes = LigneCommandeSerializer(many=True)
    paiements = PaiementSerializer(many=True, read_only=True)
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    sous_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    montant_paye = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Commande
        fields = ["id", "numero", "client", "client_nom", "statut", "statut_libelle",
                  "mode_retrait", "site_retrait", "adresse_livraison", "zone_livraison",
                  "frais_livraison", "date", "remarques", "lignes", "paiements",
                  "sous_total", "total", "montant_paye"]
        read_only_fields = ["numero", "statut"]

    def validate_lignes(self, lignes):
        if not lignes:
            raise serializers.ValidationError("Une commande doit contenir au moins un article.")
        return lignes

    def create(self, donnees):
        lignes = donnees.pop("lignes")
        commande = Commande.objects.create(**donnees)
        for ligne in lignes:
            LigneCommande.objects.create(commande=commande, **ligne)
        return commande

    def update(self, instance, donnees):
        lignes = donnees.pop("lignes", None)
        for champ, valeur in donnees.items():
            setattr(instance, champ, valeur)
        instance.save()
        if lignes is not None:
            instance.lignes.all().delete()
            for ligne in lignes:
                LigneCommande.objects.create(commande=instance, **ligne)
        return instance


class CommandeListeSerializer(serializers.ModelSerializer):
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    nombre_articles = serializers.SerializerMethodField()

    class Meta:
        model = Commande
        fields = ["id", "numero", "client", "client_nom", "statut", "statut_libelle",
                  "mode_retrait", "date", "total", "nombre_articles"]

    def get_nombre_articles(self, obj):
        return obj.lignes.count()


class LignePubliqueSerializer(serializers.Serializer):
    """Une ligne du panier d'un visiteur : des conditionnements, ou un poids."""
    produit = serializers.PrimaryKeyRelatedField(
        queryset=Produit.objects.filter(publie=True),
        error_messages={"does_not_exist": "Ce produit n'est plus en vente."})
    quantite = serializers.IntegerField(min_value=1, default=1)
    au_poids = serializers.BooleanField(default=False)
    grammes = serializers.IntegerField(min_value=0, default=0)

    def validate(self, donnees):
        produit = donnees["produit"]
        if not donnees["au_poids"]:
            if donnees["grammes"]:
                raise serializers.ValidationError(
                    {"grammes": "Cochez « au poids » pour commander une quantité pesée."})
            return donnees
        if not produit.vente_au_poids:
            raise serializers.ValidationError(
                {"au_poids": f"{produit.nom} n'est pas vendu au poids."})
        grammes = donnees["grammes"]
        if grammes < produit.quantite_min_g:
            raise serializers.ValidationError(
                {"grammes": f"Minimum {produit.quantite_min_g} g pour {produit.nom}."})
        if produit.pas_g and grammes % produit.pas_g:
            raise serializers.ValidationError(
                {"grammes": f"La quantité doit être un multiple de {produit.pas_g} g."})
        return donnees


class CommandePubliqueSerializer(serializers.Serializer):
    """Commande passée depuis la boutique, sans compte.

    Le client est reconnu à son numéro de téléphone : une coopérative qui
    recommande n'a pas à ressaisir ses coordonnées.
    """
    nom = serializers.CharField(max_length=200)
    telephone = serializers.CharField(max_length=30)
    email = serializers.EmailField(required=False, allow_blank=True)
    type_client = serializers.ChoiceField(choices=Client.Type.choices,
                                          default=Client.Type.PARTICULIER)
    region = serializers.CharField(max_length=100, required=False, allow_blank=True)
    mode_retrait = serializers.ChoiceField(choices=Commande.Retrait.choices,
                                           default=Commande.Retrait.STATION)
    site_retrait = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.filter(point_de_retrait=True), required=False,
        allow_null=True)
    adresse_livraison = serializers.CharField(max_length=255, required=False,
                                              allow_blank=True)
    zone_livraison = serializers.PrimaryKeyRelatedField(
        queryset=ZoneLivraison.objects.filter(active=True), required=False, allow_null=True)
    mode_paiement = serializers.ChoiceField(choices=Paiement.Mode.choices)
    remarques = serializers.CharField(required=False, allow_blank=True)
    lignes = LignePubliqueSerializer(many=True)

    def validate_lignes(self, lignes):
        if not lignes:
            raise serializers.ValidationError("Votre panier est vide.")
        vus = set()
        for ligne in lignes:
            # Un même produit peut figurer une fois en conditionnement et une
            # fois au poids : ce sont deux articles différents pour l'acheteur.
            cle = (ligne["produit"].pk, ligne["au_poids"])
            if cle in vus:
                faconnage = "au poids" if ligne["au_poids"] else "en conditionnement"
                raise serializers.ValidationError(
                    f"« {ligne['produit'].nom} » apparaît deux fois {faconnage}.")
            vus.add(cle)
        return lignes

    def validate(self, donnees):
        if donnees["mode_retrait"] == Commande.Retrait.STATION and not donnees.get("site_retrait"):
            raise serializers.ValidationError(
                {"site_retrait": "Choisissez le point de retrait."})
        if donnees["mode_retrait"] == Commande.Retrait.LIVRAISON:
            if not donnees.get("adresse_livraison"):
                raise serializers.ValidationError(
                    {"adresse_livraison": "Indiquez l'adresse de livraison."})
            if not donnees.get("zone_livraison"):
                raise serializers.ValidationError(
                    {"zone_livraison": "Choisissez la zone de livraison."})

        # Le stock est contrôlé dès la commande, pour ne pas vendre l'impossible.
        manques = []
        for ligne in donnees["lignes"]:
            produit = ligne["produit"]
            if produit.precommande:
                continue
            if ligne["au_poids"]:
                lot = produit.lot
                reste_g = Decimal("0") if not lot else (
                    lot.quantite if lot.unite == "G" else lot.quantite * Decimal("1000"))
                if Decimal(ligne["grammes"]) > reste_g:
                    manques.append(
                        f"{produit.nom} : {reste_g:.0f} g disponibles, "
                        f"{ligne['grammes']} g demandés.")
                continue
            quantite = ligne["quantite"]
            disponible = produit.stock_disponible or 0
            if quantite > disponible:
                manques.append(
                    f"{produit.nom} : {disponible} disponible(s), {quantite} demandé(s).")
        if manques:
            raise serializers.ValidationError({"lignes": manques})
        return donnees

    def create(self, donnees):
        lignes = donnees.pop("lignes")
        client, _ = Client.objects.get_or_create(
            telephone=donnees["telephone"].strip(),
            defaults={"nom": donnees["nom"], "type": donnees["type_client"],
                      "email": donnees.get("email", ""),
                      "region": donnees.get("region", "")})
        zone = donnees.get("zone_livraison")
        commande = Commande.objects.create(
            client=client,
            mode_retrait=donnees["mode_retrait"],
            site_retrait=donnees.get("site_retrait"),
            adresse_livraison=donnees.get("adresse_livraison", ""),
            zone_livraison=zone,
            frais_livraison=zone.frais if zone else Decimal("0"),
            remarques=donnees.get("remarques", ""))
        for ligne in lignes:
            LigneCommande.objects.create(
                commande=commande, produit=ligne["produit"],
                quantite=1 if ligne["au_poids"] else ligne["quantite"],
                au_poids=ligne["au_poids"], grammes=ligne["grammes"])
        # Le paiement est enregistré en attente : il reste à confirmer, soit par
        # l'opérateur mobile money, soit par le responsable commercial.
        Paiement.objects.create(commande=commande, mode=donnees["mode_paiement"],
                                montant=commande.total,
                                statut=Paiement.Statut.ATTENTE)
        return commande


class ConfirmationSerializer(serializers.ModelSerializer):
    """Ce que le visiteur voit après avoir commandé."""
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    retrait_libelle = serializers.CharField(source="get_mode_retrait_display", read_only=True)
    site_retrait_nom = serializers.CharField(source="site_retrait.nom", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    sous_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    zone_nom = serializers.CharField(source="zone_livraison.nom", read_only=True)
    lignes = LigneCommandeSerializer(many=True, read_only=True)

    class Meta:
        model = Commande
        fields = ["numero", "client_nom", "statut", "statut_libelle", "retrait_libelle",
                  "site_retrait_nom", "adresse_livraison", "zone_nom", "frais_livraison",
                  "sous_total", "date", "total", "lignes"]


class ZoneLivraisonSerializer(serializers.ModelSerializer):
    class Meta:
        model = ZoneLivraison
        fields = ["id", "nom", "regions", "frais", "delai_jours", "active"]
