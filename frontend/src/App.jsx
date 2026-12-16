import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./api/Authentification.jsx";
import Disposition from "./composants/Disposition.jsx";
import { useApi } from "./composants/useApi.js";
import Accessions from "./pages/Accessions.jsx";
import Commandes from "./pages/Commandes.jsx";
import Comptes from "./pages/Comptes.jsx";
import Connexion from "./pages/Connexion.jsx";
import DemandeAcces from "./pages/DemandeAcces.jsx";
import Demandes from "./pages/Demandes.jsx";
import FicheAccession from "./pages/FicheAccession.jsx";
import FormulaireAccession from "./pages/FormulaireAccession.jsx";
import Imports from "./pages/Imports.jsx";
import Journal from "./pages/Journal.jsx";
import MotDePasse from "./pages/MotDePasse.jsx";
import Paiements from "./pages/Paiements.jsx";
import Pilotage from "./pages/Pilotage.jsx";
import Produits from "./pages/Produits.jsx";
import Referentiels from "./pages/Referentiels.jsx";
import Regenerations from "./pages/Regenerations.jsx";
import Scanner from "./pages/Scanner.jsx";
import Statistiques from "./pages/Statistiques.jsx";
import Stocks from "./pages/Stocks.jsx";
import Baremes from "./pages/semences/Baremes.jsx";
import Campagne from "./pages/semences/Campagne.jsx";
import CulturesRente from "./pages/semences/CulturesRente.jsx";
import DemandesSemence from "./pages/semences/DemandesSemence.jsx";
import IncidentsSemence from "./pages/semences/Incidents.jsx";
import Parcelles from "./pages/semences/Parcelles.jsx";
import Plans from "./pages/semences/Plans.jsx";
import Tracabilite from "./pages/semences/Tracabilite.jsx";
import Accueil from "./public/Accueil.jsx";
import Boutique from "./public/Boutique.jsx";
import CataloguePublic from "./public/CataloguePublic.jsx";
import FicheCatalogue from "./public/FicheCatalogue.jsx";
import Confirmation from "./public/Confirmation.jsx";
import DispositionPublique from "./public/DispositionPublique.jsx";
import Paiement from "./public/Paiement.jsx";
import Panier from "./public/Panier.jsx";
import Suivi from "./public/Suivi.jsx";
import Variete from "./public/Variete.jsx";

/* Deux espaces, deux chartes : le site public à la racine, le back office
   sous /admin, derrière la connexion. */
export default function App() {
  return (
    <Routes>
      <Route element={<DispositionPublique />}>
        <Route index element={<Accueil />} />
        <Route path="boutique" element={<Boutique />} />
        <Route path="catalogue" element={<CataloguePublic />} />
        <Route path="catalogue/:numero" element={<FicheCatalogue />} />
        <Route path="variete/:id" element={<Variete />} />
        <Route path="panier" element={<Panier />} />
        <Route path="paiement" element={<Paiement />} />
        <Route path="commande-confirmee" element={<Confirmation />} />
        <Route path="suivi" element={<Suivi />} />
      </Route>
      <Route path="/admin/*" element={<EspaceInterne />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function EspaceInterne() {
  const { utilisateur, chargement, enAttente, assurerProfil } = useAuth();

  useEffect(() => {
    assurerProfil();
  }, [assurerProfil]);

  if (chargement || enAttente) return <p className="chargement">Chargement…</p>;
  if (!utilisateur) {
    /* La demande d'accès est le seul écran du back office ouvert sans compte :
       c'est précisément pour les gens qui n'en ont pas encore. */
    return (
      <Routes>
        <Route path="demande-acces" element={<DemandeAcces />} />
        <Route path="*" element={<Connexion />} />
      </Routes>
    );
  }
  /* Un mot de passe provisoire n'ouvre qu'une porte : celle où on le remplace.
     Sans cela, il resterait en place des mois, souvent noté sur un papier. */
  if (utilisateur.doit_changer_mot_de_passe) return <ChangementImpose />;
  return <BackOffice />;
}

function ChangementImpose() {
  return (
    <Routes>
      <Route element={<Disposition compteurs={{}} menuReduit />}>
        <Route path="*" element={<MotDePasse />} />
      </Route>
    </Routes>
  );
}

function BackOffice() {
  /* Le compteur du menu vient du tableau de bord : une seule source de vérité. */
  const { donnees } = useApi("/tableau-de-bord/");

  return (
    <Routes>
      <Route element={<Disposition compteurs={donnees || {}} />}>
        <Route index element={<Pilotage />} />
        <Route path="accessions" element={<Accessions />} />
        <Route path="accessions/nouvelle" element={<FormulaireAccession />} />
        <Route path="accessions/:id" element={<FicheAccession />} />
        <Route path="accessions/:id/modifier" element={<FormulaireAccession />} />
        <Route path="viabilite" element={<Stocks seulementBloques />} />

        {/* Espace semences : magasin, multiplication, parcelles.
            Les stocks y vivent désormais ; l'ancienne adresse redirige, pour
            ne pas casser les liens déjà notés ou mis en favori. */}
        <Route path="semences" element={<Campagne />} />
        <Route path="semences/stocks" element={<Stocks />} />
        <Route path="semences/tracabilite" element={<Tracabilite />} />
        <Route path="semences/demandes" element={<DemandesSemence />} />
        <Route path="semences/plans" element={<Plans />} />
        <Route path="semences/plans/:id" element={<Plans />} />
        <Route path="semences/baremes" element={<Baremes />} />
        <Route path="semences/rente" element={<CulturesRente />} />
        <Route path="semences/parcelles" element={<Parcelles />} />
        <Route path="semences/parcelles/:id" element={<Parcelles />} />
        <Route path="semences/incidents" element={<IncidentsSemence />} />
        <Route path="stocks" element={<Navigate to="/admin/semences/stocks" replace />} />
        <Route path="regenerations" element={<Regenerations />} />
        <Route path="demandes" element={<Demandes />} />
        <Route path="imports" element={<Imports />} />
        <Route path="scanner" element={<Scanner />} />
        <Route path="statistiques" element={<Statistiques />} />
        <Route path="produits" element={<Produits />} />
        <Route path="commandes" element={<Commandes />} />
        <Route path="paiements" element={<Paiements />} />
        <Route path="referentiels" element={<Referentiels />} />
        <Route path="journal" element={<Journal />} />
        <Route path="comptes" element={<Comptes />} />
        <Route path="mot-de-passe" element={<MotDePasse />} />
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Route>
    </Routes>
  );
}
