import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client.js";
import { fileAttente, retirer, surChangement } from "../api/horsligne.js";

/* Bandeau d'état du réseau.

   Il ne s'affiche que quand il a quelque chose à dire : connexion coupée, ou
   saisies en attente. Le reste du temps, il disparaît. */
export default function EtatReseau() {
  const [enLigne, setEnLigne] = useState(navigator.onLine);
  const [file, setFile] = useState(fileAttente());
  const [envoiEnCours, setEnvoiEnCours] = useState(false);
  const [dernierEnvoi, setDernierEnvoi] = useState(0);

  const rafraichir = useCallback(() => {
    setEnLigne(navigator.onLine);
    setFile(fileAttente());
  }, []);

  useEffect(() => surChangement(rafraichir), [rafraichir]);

  const renvoyer = useCallback(async () => {
    if (envoiEnCours || !navigator.onLine) return;
    setEnvoiEnCours(true);
    try {
      setDernierEnvoi(await api.rejouerFileAttente());
    } finally {
      setEnvoiEnCours(false);
      rafraichir();
    }
  }, [envoiEnCours, rafraichir]);

  /* Au retour du réseau, on renvoie tout seul : personne ne pense à cliquer
     sur un bouton dont il ignore l'existence. */
  useEffect(() => {
    if (enLigne && file.some((entree) => !entree.erreur)) renvoyer();
  }, [enLigne, file, renvoyer]);

  const attente = file.filter((entree) => !entree.erreur);
  const refusees = file.filter((entree) => entree.erreur);

  if (enLigne && file.length === 0) {
    return dernierEnvoi > 0 ? (
      <div className="reseau reseau-ok" role="status">
        {dernierEnvoi} saisie(s) en attente ont été envoyées.
        <button type="button" onClick={() => setDernierEnvoi(0)}>Fermer</button>
      </div>
    ) : null;
  }

  return (
    <div className={`reseau ${enLigne ? "reseau-attente" : "reseau-coupe"}`} role="status">
      <div className="pile" style={{ gap: 4 }}>
        <strong>
          {enLigne ? "Connexion rétablie" : "Hors connexion"}
          {attente.length > 0 && ` · ${attente.length} saisie(s) en attente`}
        </strong>
        <span>
          {enLigne
            ? envoiEnCours ? "Envoi en cours…" : "Les saisies en attente partent automatiquement."
            : "Vos saisies sont conservées sur cet appareil et partiront au retour du réseau."}
        </span>

        {refusees.length > 0 && (
          <ul className="reseau-refus">
            {refusees.map((entree) => (
              <li key={entree.id}>
                <span>{entree.libelle} — {entree.erreur}</span>
                <button type="button" onClick={() => { retirer(entree.id); rafraichir(); }}>
                  Abandonner
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {enLigne && attente.length > 0 && (
        <button type="button" className="bouton" onClick={renvoyer} disabled={envoiEnCours}>
          Renvoyer maintenant
        </button>
      )}
    </div>
  );
}
