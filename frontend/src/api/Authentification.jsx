import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { api, jetons } from "./client.js";

const ContexteAuth = createContext(null);

export function FournisseurAuth({ children }) {
  const [utilisateur, setUtilisateur] = useState(null);
  const [chargement, setChargement] = useState(false);
  const [profilCharge, setProfilCharge] = useState(false);
  const demarre = useRef(false);

  const chargerProfil = useCallback(async () => {
    if (!jetons.acces()) {
      setUtilisateur(null);
      return;
    }
    setChargement(true);
    try {
      setUtilisateur(await api.lire("/utilisateurs/moi/"));
    } catch {
      jetons.effacer();
      setUtilisateur(null);
    } finally {
      setChargement(false);
    }
  }, []);

  /* Le profil n'est demandé que par l'espace interne : sur le site public,
     personne n'a besoin de savoir qui est connecté, et une session expirée
     n'a pas à provoquer un appel inutile. */
  const assurerProfil = useCallback(() => {
    if (demarre.current) return;
    demarre.current = true;
    chargerProfil().finally(() => setProfilCharge(true));
  }, [chargerProfil]);

  const valeur = useMemo(
    () => ({
      utilisateur,
      chargement,
      assurerProfil,
      /* Vrai tant qu'une session existe sans avoir encore été vérifiée :
         évite d'afficher l'écran de connexion le temps d'un aller-retour. */
      enAttente: Boolean(jetons.acces()) && !profilCharge,
      async connecter(identifiant, motDePasse) {
        await api.connexion(identifiant, motDePasse);
        demarre.current = true;
        await chargerProfil();
        setProfilCharge(true);
      },
      deconnecter() {
        jetons.effacer();
        setUtilisateur(null);
        demarre.current = true;
        setProfilCharge(true);
      },
      /* Les mêmes rôles que côté Django : l'interface cache ce que l'API refuserait. */
      peut(action) {
        if (!utilisateur) return false;
        const role = utilisateur.role;
        if (role === "ADMIN") return true;
        const droits = {
          modifierAccession: ["CURATEUR"],
          saisirStock: ["CURATEUR", "TECHNICIEN"],
          sortirMateriel: ["CURATEUR"],
          importer: ["CURATEUR", "TECHNICIEN"],
          gererVentes: ["COMMERCIAL"],
          // Publier une récolte de rente : geste commercial, que le curateur
          // du magasin fait aussi, puisque c'est lui qui constate l'entrée.
          publierProduit: ["COMMERCIAL", "CURATEUR"],
          voirJournal: ["DIRECTION", "CURATEUR"],
          // Espace semences : le technicien saisit le terrain et les
          // incidents, le curateur seul valide un plan de campagne.
          gererSemences: ["CURATEUR", "TECHNICIEN"],
          validerPlan: ["CURATEUR"],
        };
        return (droits[action] || []).includes(role);
      },
    }),
    [utilisateur, chargement, profilCharge, assurerProfil, chargerProfil]
  );

  return <ContexteAuth.Provider value={valeur}>{children}</ContexteAuth.Provider>;
}

export function useAuth() {
  const contexte = useContext(ContexteAuth);
  if (!contexte) throw new Error("useAuth doit être utilisé dans FournisseurAuth.");
  return contexte;
}
