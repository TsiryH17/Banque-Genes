import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../api/Authentification.jsx";
import EtatReseau from "./EtatReseau.jsx";
import * as Icone from "./Icones.jsx";
import "./disposition.css";

/* Le back office couvre deux métiers qui ne se croisent presque jamais.

   D'un côté ce qui alimente le site : les accessions publiées, les fiches
   variétés, les produits, les commandes, les comptes. De l'autre le magasin
   et les champs : qui a sorti quoi, quelle demande est en multiplication, où
   sont les parcelles. Un même menu pour les deux obligeait tout le monde à
   lire quinze entrées pour en utiliser cinq.

   Le rail présente donc deux espaces. Le choix n'est pas gardé en mémoire :
   il se déduit de l'adresse, ce qui fait qu'un lien partagé ouvre toujours le
   bon espace, et qu'un retour en arrière du navigateur ne laisse pas le menu
   en désaccord avec la page. */

export const ESPACES = [
  {
    cle: "site",
    libelle: "Ressources",
    titre: "Ressources et site",
    racine: "/admin",
    Icone: Icone.Ressources,
    sections: [
      {
        titre: null,
        liens: [{ vers: "/admin", libelle: "Tableau de bord", Icone: Icone.Pilotage,
                  exact: true }],
      },
      {
        titre: "Collection",
        liens: [
          { vers: "/admin/accessions", libelle: "Accessions", Icone: Icone.Accession },
          { vers: "/admin/viabilite", libelle: "Viabilité", Icone: Icone.Viabilite,
            compteur: "lots_bloques" },
          { vers: "/admin/regenerations", libelle: "Régénération",
            Icone: Icone.Regeneration },
          { vers: "/admin/demandes", libelle: "Demandes recherche",
            Icone: Icone.Demande },
        ],
      },
      {
        titre: "Boutique",
        liens: [
          { vers: "/admin/produits", libelle: "Produits", Icone: Icone.Produit },
          { vers: "/admin/commandes", libelle: "Commandes", Icone: Icone.Commande },
          { vers: "/admin/paiements", libelle: "Paiements", Icone: Icone.Paiement,
            compteur: "paiements_a_verifier" },
        ],
      },
      {
        titre: "Outils",
        liens: [
          { vers: "/admin/imports", libelle: "Import Excel", Icone: Icone.Import },
          { vers: "/admin/scanner", libelle: "Scanner une étiquette", Icone: Icone.Scanner },
          { vers: "/admin/statistiques", libelle: "Statistiques",
            Icone: Icone.Statistiques },
        ],
      },
      {
        titre: "Administration",
        liens: [
          { vers: "/admin/referentiels", libelle: "Référentiels", Icone: Icone.Referentiel },
          { vers: "/admin/comptes", libelle: "Comptes", Icone: Icone.Comptes },
          { vers: "/admin/journal", libelle: "Journal d'audit", Icone: Icone.Journal },
        ],
      },
    ],
  },
  {
    cle: "semences",
    libelle: "Semences",
    titre: "Semences et stocks",
    racine: "/admin/semences",
    Icone: Icone.Semence,
    /* Rangées dans l'ordre du travail : une demande arrive, on la multiplie
       sur des parcelles, on suit le terrain, la récolte entre au magasin. */
    sections: [
      {
        titre: null,
        liens: [{ vers: "/admin/semences", libelle: "Campagne",
                  Icone: Icone.Pilotage, exact: true,
                  compteur: "alertes_critiques" }],
      },
      {
        titre: "Produire",
        liens: [
          { vers: "/admin/semences/demandes", libelle: "Demandes",
            Icone: Icone.Demande, compteur: "demandes_a_traiter" },
          { vers: "/admin/semences/plans", libelle: "Multiplication",
            Icone: Icone.Multiplication },
        ],
      },
      {
        titre: "Terrain",
        liens: [
          { vers: "/admin/semences/parcelles", libelle: "Parcelles",
            Icone: Icone.Parcelle, compteur: "releves_hors_parcelle" },
          { vers: "/admin/semences/incidents", libelle: "Incidents",
            Icone: Icone.Incident, compteur: "incidents_ouverts" },
        ],
      },
      {
        titre: "Magasin",
        liens: [
          { vers: "/admin/semences/stocks", libelle: "Stocks", Icone: Icone.Stock },
          { vers: "/admin/semences/tracabilite", libelle: "Traçabilité",
            Icone: Icone.Tracabilite, compteur: "sorties_non_justifiees" },
        ],
      },
      {
        titre: "Vente",
        liens: [
          { vers: "/admin/semences/rente", libelle: "Cultures de rente",
            Icone: Icone.Rente },
        ],
      },
      {
        titre: "Réglages",
        liens: [
          { vers: "/admin/semences/baremes", libelle: "Barèmes",
            Icone: Icone.Bareme },
        ],
      },
    ],
  },
];

export function espaceDe(chemin) {
  return chemin.startsWith("/admin/semences") ? ESPACES[1] : ESPACES[0];
}

export default function Disposition({ compteurs = {}, menuReduit = false }) {
  const { utilisateur, deconnecter } = useAuth();
  const { pathname } = useLocation();
  const espace = espaceDe(pathname);
  const [ouvert, setOuvert] = useState(false);
  const initiales = (utilisateur?.nom_complet || utilisateur?.username || "?")
    .split(" ")
    .map((mot) => mot[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  // Sur téléphone, le menu se referme dès qu'on a choisi une page.
  useEffect(() => { setOuvert(false); }, [pathname]);

  const pageCourante = espace.sections.flatMap((s) => s.liens)
    .filter((lien) => lien.exact ? pathname === lien.vers : pathname.startsWith(lien.vers))
    .sort((a, b) => b.vers.length - a.vers.length)[0];

  return (
    <div className="bo">
      <div className="bo-barre">
        <button type="button" className="bouton-icone" aria-label="Ouvrir le menu"
                aria-expanded={ouvert} onClick={() => setOuvert(true)}>
          <Icone.Menu size={20} />
        </button>
        <span className="menu-logo"><img src="/logo-fofifa.png" alt="" /></span>
        <span className="bo-barre-titre">{pageCourante?.libelle || espace.titre}</span>
      </div>
      {ouvert && <div className="menu-voile" onClick={() => setOuvert(false)} />}

      <aside className={`menu${ouvert ? " ouvert" : ""}`} aria-label="Menu principal">
        <div className="menu-tete">
          <span className="menu-logo"><img src="/logo-fofifa.png" alt="FOFIFA" /></span>
          <span className="menu-marque">
            <strong>Semences FOFIFA</strong>
            <span>Espace du personnel</span>
          </span>
        </div>

        {!menuReduit && (
          <div className="menu-espaces" role="group" aria-label="Espace de travail">
            {ESPACES.map(({ cle, libelle, racine, Icone: Dessin }) => (
              <Link key={cle} to={racine}
                    aria-current={espace.cle === cle ? "true" : undefined}
                    className={`menu-espace${espace.cle === cle ? " actif" : ""}`}>
                <Dessin size={17} />
                <span>{libelle}</span>
              </Link>
            ))}
          </div>
        )}

        <nav className="menu-nav" aria-label={espace.titre}>
          {(menuReduit ? [] : espace.sections).map((section, index) => (
            <div className="menu-groupe" key={section.titre || index}>
              {section.titre && <span className="menu-groupe-titre">{section.titre}</span>}
              {section.liens.map(({ vers, libelle, Icone: Dessin, exact, compteur }) => (
                <NavLink key={vers} to={vers} end={exact}
                         className={({ isActive }) => `menu-lien${isActive ? " actif" : ""}`}>
                  <Dessin size={20} />
                  <span>{libelle}</span>
                  {compteur && compteurs[compteur] > 0 && (
                    <span className="menu-compteur"
                          aria-label={`${compteurs[compteur]} à traiter`}>
                      {compteurs[compteur]}
                    </span>
                  )}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="menu-pied">
          <div className="menu-compte">
            <div className="avatar" aria-hidden="true">{initiales}</div>
            <div className="menu-compte-texte">
              <strong>{utilisateur?.nom_complet}</strong>
              <span>{utilisateur?.role_libelle}</span>
            </div>
          </div>
          <div className="menu-outils">
            <Link to="/" className="menu-outil carre" title="Voir le site public"
                  aria-label="Voir le site public">
              <Icone.Site size={17} />
            </Link>
            {!menuReduit && (
              <Link to="/admin/mot-de-passe" className="menu-outil carre"
                    title="Changer mon mot de passe" aria-label="Changer mon mot de passe">
                <Icone.Cle size={17} />
              </Link>
            )}
            <button type="button" className="menu-outil" onClick={deconnecter}>
              <Icone.Deconnexion size={16} /> Se déconnecter
            </button>
          </div>
        </div>
      </aside>

      <div className="bo-zone">
        <EtatReseau />
        <main className="contenu">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
