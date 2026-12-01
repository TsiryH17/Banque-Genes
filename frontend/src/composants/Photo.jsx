import { useRef, useState } from "react";
import { api } from "../api/client.js";

/* Affiche la photo d'une accession ou d'un produit, et permet de la remplacer.
   Sans photo, on montre un cadre discret plutôt qu'une image cassée. */
export default function Photo({ src, alt, hauteur = 200, chemin, onChange, modifiable,
                                arrondi = "var(--coin-bloc)" }) {
  const champ = useRef(null);
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState("");

  async function envoyer(fichiers) {
    const fichier = fichiers?.[0];
    if (!fichier) return;
    if (!fichier.type.startsWith("image/")) {
      setErreur("Choisissez un fichier image.");
      return;
    }
    setErreur("");
    setEnvoi(true);
    const formulaire = new FormData();
    formulaire.append("photo", fichier);
    try {
      // Passe par le client API : lui seul renouvelle le jeton. Un appel
      // direct à fetch échouait en 401 dès que l'accès de cinq minutes
      // avait expiré, c'est-à-dire presque toujours.
      onChange?.(await api.modifierFichier(chemin, formulaire));
    } catch (probleme) {
      setErreur(probleme?.message || "L'envoi a échoué.");
    } finally {
      setEnvoi(false);
      if (champ.current) champ.current.value = "";
    }
  }

  return (
    <figure style={{ margin: 0, display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{
        height: hauteur, borderRadius: arrondi, overflow: "hidden",
        background: "var(--panneau-doux)", border: "1px solid var(--trait)",
        display: "flex", alignItems: "center", justifyContent: "center",
        color: "var(--texte-discret)", fontSize: 13,
      }}>
        {src
          ? <img src={src} alt={alt} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          : <span>Aucune photo</span>}
      </div>

      {modifiable && (
        <figcaption style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <label className="bouton bouton-secondaire"
            style={{ height: 38, cursor: "pointer", justifyContent: "center" }}>
            {envoi ? "Envoi…" : src ? "Remplacer la photo" : "Ajouter une photo"}
            <input ref={champ} type="file" accept="image/*" className="invisible"
              onChange={(e) => envoyer(e.target.files)} />
          </label>
          {erreur && <span style={{ fontSize: 13, color: "var(--corail-clair)" }}>{erreur}</span>}
        </figcaption>
      )}
    </figure>
  );
}
