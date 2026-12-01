import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client.js";

/* Charge une adresse de l'API et expose l'état d'avancement.
   `recharger()` sert après une action qui modifie les données.
   Un chemin vide ne déclenche aucun appel : pratique quand l'écran sert à la
   fois à créer (rien à charger) et à modifier. */
export function useApi(chemin, parametres) {
  const [donnees, setDonnees] = useState(null);
  const [chargement, setChargement] = useState(Boolean(chemin));
  const [erreur, setErreur] = useState("");
  const cle = JSON.stringify(parametres || {});

  const charger = useCallback(async () => {
    if (!chemin) {
      setDonnees(null);
      setChargement(false);
      return;
    }
    setChargement(true);
    setErreur("");
    try {
      setDonnees(await api.lire(chemin, JSON.parse(cle)));
    } catch (probleme) {
      setErreur(probleme.message);
    } finally {
      setChargement(false);
    }
  }, [chemin, cle]);

  useEffect(() => {
    charger();
  }, [charger]);

  return { donnees, chargement, erreur, recharger: charger };
}
