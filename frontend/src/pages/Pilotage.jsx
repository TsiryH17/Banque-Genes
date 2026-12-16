import { Link } from "react-router-dom";
import { useAuth } from "../api/Authentification.jsx";
import * as Icone from "../composants/Icones.jsx";
import { EnTetePage, MenuActions, Vide } from "../composants/Page.jsx";
import { useApi } from "../composants/useApi.js";

/* Tableau de bord de l'espace Ressources.

   Version précédente : un bandeau ambre, un encart « Ma semaine », une tuile
   rouge, quatre vignettes, un tableau et un graphique. Les huit lots sous le
   seuil de germination y apparaissaient quatre fois — dans le bandeau, dans
   « Ma semaine », dans la tuile rouge et dans le tableau. Quatre fois la même
   nouvelle, c'est trois fois de trop pour savoir quoi faire.

   Ici : ce qui attend un geste, en une liste où chaque ligne mène à sa page ;
   puis quatre repères chiffrés. Le détail des lots et la répartition par
   collection vivent sur leurs pages (Viabilité, Statistiques). */

function aujourdhui() {
  const texte = new Date().toLocaleDateString("fr-FR", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
  return texte.charAt(0).toUpperCase() + texte.slice(1);
}

export default function Pilotage() {
  const { utilisateur, peut } = useAuth();
  const { donnees, chargement, erreur } = useApi("/tableau-de-bord/");
  const { donnees: semaine } = useApi("/mes-alertes/");

  if (chargement) return <p className="chargement">Chargement du tableau de bord…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;

  const prenom = (utilisateur?.first_name || utilisateur?.username || "").trim();

  /* Même source que le courriel du lundi : l'écran et le message ne doivent
     jamais se contredire. */
  const taches = [
    { n: semaine?.lots_bloques?.length ?? donnees.lots_bloques, niveau: "critique",
      Icone: Icone.Viabilite, vers: "/admin/viabilite",
      titre: (n) => `${n} lot${n > 1 ? "s" : ""} sous le seuil de ${donnees.seuil_germination} % de germination`,
      detail: "Aucune régénération lancée pour l'instant" },
    { n: semaine?.regenerations_en_retard?.length ?? 0, niveau: "haute",
      Icone: Icone.Regeneration, vers: "/admin/regenerations",
      titre: (n) => `${n} régénération${n > 1 ? "s" : ""} en retard`,
      detail: "La date de récolte prévue est dépassée" },
    { n: semaine?.lots_a_tester?.length ?? 0, niveau: "",
      Icone: Icone.Verifier, vers: "/admin/semences/stocks",
      titre: (n) => `${n} lot${n > 1 ? "s" : ""} à tester`,
      detail: "Dernier test de germination trop ancien" },
  ].filter((tache) => tache.n > 0);

  return (
    <div className="pile" style={{ gap: 30 }}>
      <EnTetePage
        titre={`Bonjour ${prenom}`}
        description={aujourdhui()}
        actions={(
          <>
            {peut("modifierAccession") && (
              <Link to="/admin/accessions/nouvelle" className="bouton">
                <Icone.Ajouter size={18} /> Nouvelle accession
              </Link>
            )}
            <MenuActions actions={[
              peut("importer") && { libelle: "Importer un fichier Excel", Icone: Icone.Import,
                                    vers: "/admin/imports" },
              { libelle: "Scanner une étiquette", Icone: Icone.Scanner, vers: "/admin/scanner" },
              { libelle: "Voir les statistiques", Icone: Icone.Statistiques,
                vers: "/admin/statistiques" },
            ]} />
          </>
        )}
      />

      <section className="pile" style={{ gap: 12 }} aria-label="À faire">
        <h2>À faire cette semaine</h2>
        {taches.length === 0 ? (
          <Vide Icone={Icone.Terminer} titre="Rien en attente"
                texte="Aucun lot sous le seuil, aucune régénération en retard." />
        ) : (
          <div className="taches">
            {taches.map((tache) => (
              <Link key={tache.vers} to={tache.vers} className={`tache ${tache.niveau}`}>
                <span className="tache-icone"><tache.Icone size={20} /></span>
                <span className="tache-texte">
                  <strong>{tache.titre(tache.n)}</strong>
                  <span>{tache.detail}</span>
                </span>
                <Icone.Suivant size={18} className="tache-fleche" />
              </Link>
            ))}
          </div>
        )}
        <span className="etiquette">Cette liste vous est aussi envoyée par courriel chaque lundi.</span>
      </section>

      <section className="pile" style={{ gap: 12 }} aria-label="En bref">
        <h2>En bref</h2>
        <div className="reperes-cles">
          <Repere valeur={donnees.accessions} legende={`accessions, dont ${donnees.accessions_publiees} publiées`}
                  vers="/admin/accessions" Icone={Icone.Accession} />
          <Repere valeur={donnees.lots} legende={`lots en stock sur ${donnees.sites} site${donnees.sites > 1 ? "s" : ""}`}
                  vers="/admin/semences/stocks" Icone={Icone.Stock} />
          <Repere valeur={donnees.regenerations_en_cours} legende="régénérations en cours"
                  vers="/admin/regenerations" Icone={Icone.Regeneration} />
          <Repere valeur={Number(donnees.stock_commercial).toLocaleString("fr-FR")}
                  legende="unités en stock commercial" vers="/admin/produits" Icone={Icone.Produit} />
        </div>
      </section>
    </div>
  );
}

function Repere({ valeur, legende, vers, Icone: Dessin }) {
  return (
    <Link to={vers} className="repere-cle">
      <span className="repere-cle-icone"><Dessin size={20} /></span>
      <span className="repere-cle-valeur">{valeur ?? "—"}</span>
      <span className="repere-cle-legende">{legende}</span>
    </Link>
  );
}
