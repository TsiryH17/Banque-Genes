import { Link } from "react-router-dom";

/* Écrans prévus au cahier des charges mais pas encore développés.
   Mieux vaut une page honnête qu'un lien mort. */
export default function EnChantier({ titre, description, lot }) {
  return (
    <div className="panneau pile" style={{ gap: 14, maxWidth: 640 }}>
      <span className="pastille pastille-ambre">{lot}</span>
      <h1 style={{ fontSize: 34 }}>{titre}</h1>
      <p style={{ margin: 0, color: "var(--texte-attenue)", fontSize: 16, lineHeight: 1.55 }}>
        {description}
      </p>
      <Link to="/admin" className="bouton bouton-secondaire" style={{ alignSelf: "flex-start" }}>
        Retour au pilotage
      </Link>
    </div>
  );
}
