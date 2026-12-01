# -*- coding: utf-8 -*-
"""Le modèle UML du projet : classes, attributs, opérations, associations.

Relevé sur les modèles Django, un pour un. Les types sont écrits en UML
(String, Integer, Date…) et non en noms de champs Django : un diagramme de
classes décrit le domaine, pas la bibliothèque qui le porte.
"""

PAQUETS = {
    "referentiels": ("Référentiels", "#1f7a5a"),
    "conservation": ("Conservation", "#0f766e"),
    "distribution": ("Distribution", "#7c3aed"),
    "ventes": ("Ventes", "#b45309"),
    "noyau": ("Noyau", "#334155"),
    "imports": ("Imports", "#0369a1"),
}

# (visibilité, nom, type, multiplicité)  — multiplicité omise quand c'est [1]
CLASSES = {
 "Taxon": dict(paquet="referentiels", attributs=[
    ("+", "domaine", "Domaine", ""),
    ("+", "genre", "String", ""),
    ("+", "espece", "String", "0..1"),
    ("+", "sous_taxon", "String", "0..1"),
    ("+", "nom_commun", "String", ""),
    ("+", "nom_malgache", "String", "0..1"),
    ("+", "culture", "String", "0..1"),
    ("+", "seuil_germination", "Integer", ""),
 ], operations=[]),

 "Site": dict(paquet="referentiels", attributs=[
    ("+", "code", "String", "{unique}"),
    ("+", "nom", "String", ""),
    ("+", "region", "String", "0..1"),
    ("+", "commune", "String", "0..1"),
    ("+", "latitude", "Decimal", "0..1"),
    ("+", "longitude", "Decimal", "0..1"),
    ("+", "point_de_retrait", "Boolean", ""),
    ("+", "actif", "Boolean", ""),
 ], operations=[]),

 "Emplacement": dict(paquet="referentiels", attributs=[
    ("+", "code", "String", ""),
    ("+", "libelle", "String", "0..1"),
    ("+", "type_conservation", "TypeConservation", ""),
 ], operations=[("/", "chemin", "String", "")]),

 "Partenaire": dict(paquet="referentiels", attributs=[
    ("+", "nom", "String", ""),
    ("+", "type", "TypePartenaire", ""),
    ("+", "pays", "String", ""),
    ("+", "code_wiews", "String", "0..1"),
    ("+", "contact", "String", "0..1"),
 ], operations=[]),

 "Descripteur": dict(paquet="referentiels", attributs=[
    ("+", "code", "String", "{unique}"),
    ("+", "libelle", "String", ""),
    ("+", "domaine", "Domaine", ""),
    ("+", "culture", "String", "0..1"),
    ("+", "type_valeur", "TypeValeur", ""),
    ("+", "unite", "String", "0..1"),
    ("+", "options", "String", "*"),
    ("+", "ordre", "Integer", ""),
 ], operations=[]),

 "Accession": dict(paquet="conservation", attributs=[
    ("+", "numero", "String", "{unique}"),
    ("+", "domaine", "Domaine", ""),
    ("+", "nom_accession", "String", "0..1"),
    ("+", "statut_biologique", "StatutBiologique", ""),
    ("+", "pays_origine", "String", ""),
    ("+", "lieu_collecte", "String", "0..1"),
    ("+", "latitude", "Decimal", "0..1"),
    ("+", "longitude", "Decimal", "0..1"),
    ("+", "altitude", "Integer", "0..1"),
    ("+", "date_acquisition", "Date", "0..1"),
    ("+", "numero_donneur", "String", "0..1"),
    ("+", "type_conservation", "TypeConservation", ""),
    ("+", "duplication_site", "String", "0..1"),
    ("+", "cycle_jours", "Integer", "0..1"),
    ("+", "rendement", "String", "0..1"),
    ("+", "zones_adaptees", "String", "0..1"),
    ("+", "atouts", "String", "0..1"),
    ("+", "tolerances", "String", "0..1"),
    ("+", "conseils_culture", "Text", "0..1"),
    ("+", "photo", "Image", "0..1"),
    ("+", "statut", "StatutAccession", ""),
    ("+", "visible_catalogue", "Boolean", ""),
    ("+", "disponible_distribution", "Boolean", ""),
    ("+", "sous_smta", "Boolean", ""),
    ("+", "remarques", "Text", "0..1"),
 ], operations=[
    ("/", "seuil_germination", "Integer", ""),
    ("/", "quantite_conservation", "Decimal", ""),
    ("/", "fiche_renseignee", "Boolean", ""),
    ("+", "a_alerte_viabilite()", "Boolean", ""),
    ("+", "donnees_mcpd()", "Map", ""),
    ("+", "delete()", "{jamais : passer en « historique »}", ""),
 ]),

 "Lot": dict(paquet="conservation", attributs=[
    ("+", "code", "String", ""),
    ("+", "usage", "Usage", ""),
    ("+", "quantite", "Decimal", ""),
    ("+", "unite", "Unite", ""),
    ("+", "date_entree", "Date", "0..1"),
    ("+", "dernier_taux", "Integer", "0..1"),
    ("+", "date_dernier_test", "Date", "0..1"),
    ("+", "remarques", "Text", "0..1"),
 ], operations=[
    ("/", "vendable", "Boolean", ""),
    ("/", "sous_seuil_viabilite", "Boolean", ""),
    ("/", "quantite_critique", "Boolean", ""),
    ("/", "bloque", "Boolean", ""),
    ("/", "prochain_test_du", "Date", ""),
    ("+", "sortir(quantite, motif, utilisateur, reference)", "Mouvement", ""),
    ("+", "entrer(quantite, motif, utilisateur, reference)", "Mouvement", ""),
 ]),

 "Mouvement": dict(paquet="conservation", attributs=[
    ("+", "type", "TypeMouvement", ""),
    ("+", "quantite", "Decimal", ""),
    ("+", "motif", "String", ""),
    ("+", "reference", "String", "0..1"),
    ("+", "date", "DateTime", ""),
 ], operations=[]),

 "TestViabilite": dict(paquet="conservation", attributs=[
    ("+", "date", "Date", ""),
    ("+", "taux_germination", "Integer", ""),
    ("+", "nb_graines_testees", "Integer", "0..1"),
    ("+", "humidite", "Decimal", "0..1"),
    ("+", "methode", "String", "0..1"),
 ], operations=[("+", "save()", "void", "")]),

 "Regeneration": dict(paquet="conservation", attributs=[
    ("+", "campagne", "String", ""),
    ("+", "date_semis", "Date", "0..1"),
    ("+", "date_recolte", "Date", "0..1"),
    ("+", "quantite_recoltee", "Decimal", "0..1"),
    ("+", "statut", "StatutRegeneration", ""),
    ("+", "remarques", "Text", "0..1"),
 ], operations=[("+", "clean()", "void", "")]),

 "Observation": dict(paquet="conservation", attributs=[
    ("+", "valeur", "String", ""),
    ("+", "date", "Date", "0..1"),
    ("+", "campagne", "String", "0..1"),
 ], operations=[]),

 "Demande": dict(paquet="distribution", attributs=[
    ("+", "reference", "String", "{unique}"),
    ("+", "nom_demandeur", "String", ""),
    ("+", "institution", "String", "0..1"),
    ("+", "pays", "String", ""),
    ("+", "courriel", "String", ""),
    ("+", "objet", "Text", ""),
    ("+", "usage_commercial", "Boolean", ""),
    ("+", "statut", "StatutDemande", ""),
    ("+", "type_accord", "Accord", ""),
    ("+", "numero_accord", "String", "0..1"),
    ("+", "date_depot", "DateTime", ""),
    ("+", "date_decision", "DateTime", "0..1"),
    ("+", "motif_decision", "Text", "0..1"),
    ("+", "date_expedition", "Date", "0..1"),
    ("+", "bordereau", "String", "0..1"),
 ], operations=[
    ("+", "accord_requis()", "Accord", ""),
    ("+", "accepter(utilisateur, motif)", "void", ""),
    ("+", "refuser(utilisateur, motif)", "void", ""),
    ("+", "expedier(bordereau, date)", "void", ""),
 ]),

 "LigneDemande": dict(paquet="distribution", attributs=[
    ("+", "quantite_demandee", "Decimal", ""),
    ("+", "quantite_servie", "Decimal", ""),
    ("+", "unite", "Unite", ""),
 ], operations=[("+", "clean()", "void", "")]),

 "Produit": dict(paquet="ventes", attributs=[
    ("+", "nom", "String", ""),
    ("+", "categorie", "Categorie", ""),
    ("+", "domaine", "Domaine", ""),
    ("+", "description", "Text", "0..1"),
    ("+", "conditionnement", "String", ""),
    ("+", "quantite_par_unite", "Decimal", ""),
    ("+", "prix", "Decimal", ""),
    ("+", "photo", "Image", "0..1"),
    ("+", "saison", "String", "0..1"),
    ("+", "publie", "Boolean", ""),
    ("+", "precommande", "Boolean", ""),
 ], operations=[
    ("/", "stock_disponible", "Integer", ""),
    ("/", "en_stock", "Boolean", ""),
    ("+", "clean()", "void", "{lot commercial seulement}"),
 ]),

 "ZoneLivraison": dict(paquet="ventes", attributs=[
    ("+", "nom", "String", "{unique}"),
    ("+", "regions", "String", "*"),
    ("+", "frais", "Decimal", ""),
    ("+", "delai_jours", "Integer", ""),
    ("+", "active", "Boolean", ""),
 ], operations=[]),

 "Client": dict(paquet="ventes", attributs=[
    ("+", "nom", "String", ""),
    ("+", "type", "TypeClient", ""),
    ("+", "telephone", "String", ""),
    ("+", "email", "String", "0..1"),
    ("+", "region", "String", "0..1"),
    ("+", "adresse", "String", "0..1"),
 ], operations=[]),

 "Commande": dict(paquet="ventes", attributs=[
    ("+", "numero", "String", "{unique}"),
    ("+", "statut", "StatutCommande", ""),
    ("+", "mode_retrait", "ModeRetrait", ""),
    ("+", "adresse_livraison", "String", "0..1"),
    ("+", "frais_livraison", "Decimal", ""),
    ("+", "date", "DateTime", ""),
    ("+", "remarques", "Text", "0..1"),
 ], operations=[
    ("/", "sous_total", "Decimal", ""),
    ("/", "total", "Decimal", ""),
    ("/", "montant_paye", "Decimal", ""),
    ("+", "enregistrer_paiement(mode, montant, reference, utilisateur)", "Paiement", ""),
    ("+", "preparer(utilisateur)", "void", "{tout ou rien}"),
    ("+", "marquer(statut, utilisateur)", "void", ""),
 ]),

 "LigneCommande": dict(paquet="ventes", attributs=[
    ("+", "quantite", "Integer", ""),
    ("+", "prix_unitaire", "Decimal", "{figé à la commande}"),
 ], operations=[("/", "montant", "Decimal", "")]),

 "Paiement": dict(paquet="ventes", attributs=[
    ("+", "mode", "ModePaiement", ""),
    ("+", "montant", "Decimal", ""),
    ("+", "reference", "String", "0..1"),
    ("+", "statut", "StatutPaiement", ""),
    ("+", "date", "DateTime", ""),
 ], operations=[]),

 "Utilisateur": dict(paquet="noyau", attributs=[
    ("+", "username", "String", "{unique}"),
    ("+", "first_name", "String", "0..1"),
    ("+", "last_name", "String", "0..1"),
    ("+", "email", "String", "0..1"),
    ("+", "role", "Role", ""),
    ("+", "telephone", "String", "0..1"),
    ("+", "fonction", "String", "0..1"),
    ("+", "domaines", "Domaine", "*"),
    ("+", "is_active", "Boolean", ""),
    ("+", "doit_changer_mot_de_passe", "Boolean", ""),
    ("+", "demande_en_attente", "Boolean", ""),
    ("+", "message_demande", "Text", "0..1"),
    ("+", "date_demande", "DateTime", "0..1"),
 ], operations=[
    ("/", "voit_tout", "Boolean", ""),
    ("+", "couvre_domaine(domaine)", "Boolean", ""),
    ("+", "couvre_site(site)", "Boolean", ""),
 ]),

 "ModeleHorodate": dict(paquet="noyau", abstrait=True, attributs=[
    ("+", "cree_le", "DateTime", ""),
    ("+", "modifie_le", "DateTime", ""),
 ], operations=[]),

 "JournalAudit": dict(paquet="noyau", attributs=[
    ("+", "date", "DateTime", ""),
    ("+", "action", "Action", ""),
    ("+", "modele", "String", ""),
    ("+", "objet_id", "String", "0..1"),
    ("+", "libelle", "String", "0..1"),
    ("+", "details", "Map", "0..1"),
    ("+", "adresse_ip", "String", "0..1"),
 ], operations=[
    ("+", "tracer(utilisateur, action, objet, libelle)", "JournalAudit", ""),
    ("+", "save()", "void", "{création seule}"),
 ]),

 "ImportFichier": dict(paquet="imports", attributs=[
    ("+", "fichier", "File", ""),
    ("+", "nom_original", "String", "0..1"),
    ("+", "type_import", "TypeImport", ""),
    ("+", "departement", "String", "0..1"),
    ("+", "date", "DateTime", ""),
    ("+", "statut", "StatutImport", ""),
    ("+", "lignes_total", "Integer", ""),
    ("+", "lignes_acceptees", "Integer", ""),
    ("+", "lignes_rejetees", "Integer", ""),
    ("+", "rapport", "Map", "0..1"),
 ], operations=[]),

 "LigneRejetee": dict(paquet="imports", attributs=[
    ("+", "numero_ligne", "Integer", ""),
    ("+", "donnees", "Map", ""),
    ("+", "erreurs", "String", "*"),
 ], operations=[]),
}

ENUMERATIONS = {
 "Domaine": ["VEGETAL", "FORESTIER", "ANIMAL", "AQUACOLE"],
 "Role": ["ADMIN", "CURATEUR", "TECHNICIEN", "COMMERCIAL", "DIRECTION"],
 "Usage": ["CONSERVATION", "COMMERCIAL"],
 "Accord": ["SMTA", "APA", "INTERNE"],
 "StatutCommande": ["ATTENTE_PAIEMENT", "PAYEE", "EN_PREPARATION",
                     "PRETE", "RETIREE", "ANNULEE"],
 "StatutDemande": ["DEPOSEE", "EN_INSTRUCTION", "ACCEPTEE", "REFUSEE", "EXPEDIEE"],
}
