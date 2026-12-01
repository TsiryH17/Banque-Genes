import { Link } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../api/Authentification.jsx";

export default function Connexion() {
  const { connecter } = useAuth();
  const [identifiant, setIdentifiant] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function soumettre(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      await connecter(identifiant, motDePasse);
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  return (
    <div className="connexion">
      <form className="connexion-carte" onSubmit={soumettre}>
        <div className="connexion-logo" aria-hidden="true">F</div>
        <div className="pile" style={{ gap: 6 }}>
          <h1 style={{ fontSize: 32 }}>Banque de gènes</h1>
          <p style={{ margin: 0, color: "var(--texte-faible)" }}>
            Espace réservé au personnel du FOFIFA.
          </p>
        </div>

        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="identifiant" style={{ fontSize: 14, fontWeight: 600 }}>
            Identifiant
          </label>
          <input
            id="identifiant"
            className="champ"
            autoComplete="username"
            value={identifiant}
            onChange={(e) => setIdentifiant(e.target.value)}
            required
          />
        </div>

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="motdepasse" style={{ fontSize: 14, fontWeight: 600 }}>
            Mot de passe
          </label>
          <input
            id="motdepasse"
            type="password"
            className="champ"
            autoComplete="current-password"
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
            required
          />
        </div>

        <button type="submit" className="bouton" disabled={envoi} style={{ height: 50, justifyContent: "center" }}>
          {envoi ? "Connexion…" : "Se connecter"}
        </button>

        <p style={{ margin: 0, textAlign: "center", fontSize: 14 }}>
          <Link to="/admin/demande-acces">
            Je travaille au FOFIFA et je n'ai pas encore d'accès
          </Link>
        </p>
      </form>
    </div>
  );
}
