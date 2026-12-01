import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, jetons } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";

/* Changement de son propre mot de passe.

   Deux arrivées possibles : par le menu, de son plein gré ; ou poussé par
   l'application quand un mot de passe provisoire attend d'être remplacé. */
export default function MotDePasse() {
  const { utilisateur, deconnecter } = useAuth();
  const naviguer = useNavigate();
  const [valeurs, setValeurs] = useState({ ancien: "", nouveau: "", confirmation: "" });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const oblige = utilisateur?.doit_changer_mot_de_passe;

  function modifier(champ, valeur) {
    setValeurs((actuelles) => ({ ...actuelles, [champ]: valeur }));
  }

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    if (valeurs.nouveau !== valeurs.confirmation) {
      setErreur("Les deux saisies du nouveau mot de passe ne correspondent pas.");
      return;
    }
    setEnvoi(true);
    try {
      await api.creer("/utilisateurs/changer-mot-de-passe/", {
        ancien: valeurs.ancien, nouveau: valeurs.nouveau,
      });
      /* Le mot de passe a changé : on repart d'une session propre plutôt que
         de garder un jeton obtenu avec l'ancien. */
      jetons.effacer();
      deconnecter?.();
      naviguer("/admin", { replace: true });
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  return (
    <div className="pile" style={{ gap: 20, maxWidth: 520 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1 style={{ fontSize: 32 }}>
          {oblige ? "Choisissez votre mot de passe" : "Changer mon mot de passe"}
        </h1>
        <span className="etiquette">
          {oblige
            ? "Votre mot de passe actuel est provisoire"
            : "Il ne sera connu que de vous"}
        </span>
      </div>

      {oblige && (
        <p className="panneau" style={{ padding: 16, margin: 0, lineHeight: 1.5 }}>
          Le mot de passe qu'on vous a transmis ne sert qu'une fois. Choisissez-en
          un que vous êtes seul à connaître ; les autres écrans s'ouvriront
          ensuite.
        </p>
      )}

      <form className="panneau pile" style={{ gap: 14, padding: 20 }} onSubmit={valider}>
        <label>
          Mot de passe actuel
          <input className="champ" type="password" required autoComplete="current-password"
            value={valeurs.ancien} onChange={(e) => modifier("ancien", e.target.value)} />
        </label>

        <label>
          Nouveau mot de passe
          <input className="champ" type="password" required autoComplete="new-password"
            value={valeurs.nouveau} onChange={(e) => modifier("nouveau", e.target.value)} />
          <span className="aide">
            Dix caractères au moins. Évitez votre nom et les mots trop courants :
            l'application refuse les plus faibles. Une phrase courte fait un bon
            mot de passe.
          </span>
        </label>

        <label>
          Répétez le nouveau mot de passe
          <input className="champ" type="password" required autoComplete="new-password"
            value={valeurs.confirmation}
            onChange={(e) => modifier("confirmation", e.target.value)} />
        </label>

        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

        <div className="ligne" style={{ justifyContent: "flex-end" }}>
          <button type="submit" className="bouton" disabled={envoi}>
            {envoi ? "Enregistrement…" : "Changer le mot de passe"}
          </button>
        </div>
      </form>

      <p style={{ color: "var(--texte-faible)", fontSize: 14 }}>
        Vous serez déconnecté aussitôt : reconnectez-vous avec le nouveau.
      </p>
    </div>
  );
}
