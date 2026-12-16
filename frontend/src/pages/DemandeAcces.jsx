import { useState } from "react";
import { Link } from "react-router-dom";
import * as Icone from "../composants/Icones.jsx";

/* Demande d'accès au back office.

   Cet écran ne crée aucun accès : il dépose une demande. L'agent choisit son
   mot de passe tout de suite, pour qu'il n'y ait rien à se transmettre le
   jour où l'administrateur valide. */
export default function DemandeAcces() {
  const [valeurs, setValeurs] = useState({
    first_name: "", last_name: "", username: "", email: "", telephone: "",
    fonction: "", message_demande: "", mot_de_passe: "", confirmation: "",
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [envoyee, setEnvoyee] = useState(false);

  function modifier(champ, valeur) {
    setValeurs((actuelles) => ({ ...actuelles, [champ]: valeur }));
  }

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    if (valeurs.mot_de_passe !== valeurs.confirmation) {
      setErreur("Les deux saisies du mot de passe ne correspondent pas.");
      return;
    }
    setEnvoi(true);
    try {
      const { confirmation, ...demande } = valeurs;
      const reponse = await fetch("/api/demande-acces/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(demande),
      });
      const corps = await reponse.json().catch(() => ({}));
      if (!reponse.ok) {
        if (reponse.status === 429) {
          throw new Error("Trop de demandes depuis ce poste. Réessayez dans "
                          + "une heure, ou demandez à un collègue déjà connecté "
                          + "de prévenir l'administrateur.");
        }
        const premier = Object.entries(corps)[0];
        throw new Error(premier
          ? (Array.isArray(premier[1]) ? premier[1].join(" ") : String(premier[1]))
          : "La demande n'a pas pu être envoyée.");
      }
      setEnvoyee(true);
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  if (envoyee) {
    return (
      <div className="connexion">
        <div className="connexion-carte pile" style={{ gap: 16 }}>
          <div className="connexion-logo" aria-hidden="true">F</div>
          <h1 style={{ fontSize: 28 }}>Demande envoyée</h1>
          <p style={{ lineHeight: 1.55, margin: 0 }}>
            Un administrateur va l'examiner. Vous recevrez un courriel dès que
            votre accès sera ouvert ; vous vous connecterez alors avec
            l'identifiant <span className="code">{valeurs.username}</span> et le
            mot de passe que vous venez de choisir.
          </p>
          <p style={{ color: "var(--texte-faible)", fontSize: 14, margin: 0 }}>
            Tant que la demande n'est pas validée, la connexion est refusée.
            C'est normal.
          </p>
          <Link to="/admin" className="bouton"><Icone.Retour size={18} /> Retour à la connexion</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="connexion">
      <form className="connexion-carte pile" style={{ gap: 14, maxWidth: 520 }}
            onSubmit={valider}>
        <div className="connexion-logo" aria-hidden="true">F</div>
        <div className="pile" style={{ gap: 4 }}>
          <h1 style={{ fontSize: 26 }}>Demander un accès</h1>
          <span className="etiquette">Réservé au personnel du FOFIFA</span>
        </div>

        <p style={{ margin: 0, fontSize: 14, lineHeight: 1.5,
                    color: "var(--texte-attenue)" }}>
          Ce formulaire n'ouvre pas d'accès : il dépose une demande. Un
          administrateur décidera de votre rôle et de votre périmètre.
        </p>

        <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          <label style={{ flex: "1 1 180px" }}>
            Prénom
            <input className="champ" required value={valeurs.first_name}
              onChange={(e) => modifier("first_name", e.target.value)} />
          </label>
          <label style={{ flex: "1 1 180px" }}>
            Nom
            <input className="champ" required value={valeurs.last_name}
              onChange={(e) => modifier("last_name", e.target.value)} />
          </label>
        </div>

        <label>
          Identifiant souhaité
          <input className="champ" required placeholder="rakoto.aina"
            autoComplete="username" value={valeurs.username}
            onChange={(e) => modifier("username", e.target.value)} />
          <span className="aide">Sans accent ni espace. Il servira à vous connecter.</span>
        </label>

        <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          <label style={{ flex: "1 1 220px" }}>
            Courriel professionnel
            <input className="champ" type="email" required value={valeurs.email}
              onChange={(e) => modifier("email", e.target.value)} />
          </label>
          <label style={{ flex: "1 1 150px" }}>
            Téléphone
            <input className="champ" value={valeurs.telephone}
              onChange={(e) => modifier("telephone", e.target.value)} />
          </label>
        </div>

        <label>
          Fonction et service
          <input className="champ" required value={valeurs.fonction}
            placeholder="Technicienne au Département Recherches Rizicoles"
            onChange={(e) => modifier("fonction", e.target.value)} />
          <span className="aide">
            C'est là-dessus que l'administrateur décidera de vos droits : soyez précis.
          </span>
        </label>

        <label>
          Ce que vous aurez à faire dans l'application
          <textarea className="champ" rows={3} style={{ height: "auto", padding: "12px 14px" }}
            value={valeurs.message_demande}
            placeholder="Je saisis les stocks de la chambre froide d'Antsirabe."
            onChange={(e) => modifier("message_demande", e.target.value)} />
        </label>

        <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          <label style={{ flex: "1 1 200px" }}>
            Mot de passe
            <input className="champ" type="password" required autoComplete="new-password"
              value={valeurs.mot_de_passe}
              onChange={(e) => modifier("mot_de_passe", e.target.value)} />
          </label>
          <label style={{ flex: "1 1 200px" }}>
            Répétez-le
            <input className="champ" type="password" required autoComplete="new-password"
              value={valeurs.confirmation}
              onChange={(e) => modifier("confirmation", e.target.value)} />
          </label>
        </div>
        <span className="aide" style={{ marginTop: -6 }}>
          Dix caractères au moins. Vous le garderez une fois l'accès ouvert :
          rien ne vous sera transmis.
        </span>

        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

        <button type="submit" className="bouton" disabled={envoi}>
          {envoi ? "Envoi…" : "Envoyer la demande"}
        </button>

        <Link to="/admin" className="ligne"
          style={{ gap: 6, fontSize: 14, justifyContent: "center" }}>
          <Icone.Retour width={16} height={16} /> J'ai déjà un accès
        </Link>
      </form>
    </div>
  );
}
