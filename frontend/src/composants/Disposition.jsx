import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../api/Authentification.jsx";
import EtatReseau from "./EtatReseau.jsx";
import * as Icone from "./Icones.jsx";
import "./disposition.css";

const SECTIONS = [
  {
    titre: null,
    liens: [{ vers: "/admin", libelle: "Pilotage", Icone: Icone.Pilotage, exact: true }],
  },
  {
    titre: "Conserver",
    liens: [
      { vers: "/admin/accessions", libelle: "Accessions", Icone: Icone.Accession },
      { vers: "/admin/stocks", libelle: "Stocks", Icone: Icone.Stock },
      { vers: "/admin/viabilite", libelle: "Viabilité", Icone: Icone.Viabilite, compteur: "lots_bloques" },
      { vers: "/admin/regenerations", libelle: "Régénération", Icone: Icone.Regeneration },
      { vers: "/admin/demandes", libelle: "Demandes", Icone: Icone.Demande },
      { vers: "/admin/imports", libelle: "Import Excel", Icone: Icone.Import },
      { vers: "/admin/scanner", libelle: "Scanner", Icone: Icone.Scanner },
    ],
  },
  {
    titre: "Vendre",
    liens: [
      { vers: "/admin/produits", libelle: "Produits", Icone: Icone.Produit },
      { vers: "/admin/commandes", libelle: "Commandes", Icone: Icone.Commande },
      { vers: "/admin/paiements", libelle: "Paiements", Icone: Icone.Commande,
        compteur: "paiements_a_verifier" },
    ],
  },
  {
    titre: "Gérer",
    liens: [
      { vers: "/admin/statistiques", libelle: "Statistiques", Icone: Icone.Statistiques },
      { vers: "/admin/referentiels", libelle: "Référentiels", Icone: Icone.Stock },
      { vers: "/admin/comptes", libelle: "Comptes", Icone: Icone.Comptes },
      { vers: "/admin/journal", libelle: "Journal", Icone: Icone.Journal },
    ],
  },
];

export default function Disposition({ compteurs = {}, menuReduit = false }) {
  const { utilisateur, deconnecter } = useAuth();
  const initiales = (utilisateur?.nom_complet || utilisateur?.username || "?")
    .split(" ")
    .map((mot) => mot[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <div className="disposition">
      <nav className="rail" aria-label="Menu principal">
        <div className="rail-logo">
          <img src="/logo-fofifa.png" alt="FOFIFA" />
        </div>

        {(menuReduit ? [] : SECTIONS).map((section, index) => (
          <div className="rail-section" key={section.titre || index}>
            {section.titre && (
              <>
                <span className="rail-separateur" aria-hidden="true" />
                <span className="rail-titre">{section.titre}</span>
              </>
            )}
            {section.liens.map(({ vers, libelle, Icone: Dessin, exact, compteur }) => (
              <NavLink
                key={vers}
                to={vers}
                end={exact}
                className={({ isActive }) => `rail-lien${isActive ? " actif" : ""}`}
              >
                <Dessin />
                <span>{libelle}</span>
                {compteur && compteurs[compteur] > 0 && (
                  <span className="rail-compteur">{compteurs[compteur]}</span>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      <div className="zone">
        <header className="entete">
          <div className="ligne" style={{ gap: 16, flexWrap: "wrap" }}>
            <span className="etiquette">Banque de gènes · accès réservé au personnel</span>
            <Link to="/" style={{ fontSize: 13, fontWeight: 600 }}>Voir le site public →</Link>
          </div>
          <div className="entete-compte">
            <div className="avatar" aria-hidden="true">{initiales}</div>
            <div className="pile">
              <strong>{utilisateur?.nom_complet}</strong>
              {menuReduit ? (
                <span className="entete-role">{utilisateur?.role_libelle}</span>
              ) : (
                <Link to="/admin/mot-de-passe" className="entete-role">
                  {utilisateur?.role_libelle} · changer mon mot de passe
                </Link>
              )}
            </div>
            <button type="button" className="bouton bouton-secondaire" onClick={deconnecter}>
              <Icone.Deconnexion width={18} height={18} />
              Quitter
            </button>
          </div>
        </header>
        <EtatReseau />
        <main className="contenu">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
