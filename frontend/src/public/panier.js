/* Panier du visiteur, gardé dans le navigateur : pas de compte, pas de session
   serveur. Un évènement maison tient les composants d'accord entre eux.

   Une ligne est soit un conditionnement (n sacs), soit une quantité pesée
   (n grammes). Un même produit peut figurer sous les deux formes : ce sont
   deux articles différents pour l'acheteur, et deux lignes pour le serveur. */
import { useCallback, useEffect, useState } from "react";

const CLE = "bg_panier";
const EVENEMENT = "panier-modifie";

/* Identité d'une ligne : le produit ne suffit pas, le faconnage compte. */
export function cleLigne(ligne) {
  return `${ligne.id}|${ligne.au_poids ? "poids" : "unite"}`;
}

export function lirePanier() {
  try {
    const brut = localStorage.getItem(CLE);
    const lignes = brut ? JSON.parse(brut) : [];
    if (!Array.isArray(lignes)) return [];
    // Les paniers d'avant la vente au poids n'ont pas le champ : on le pose.
    return lignes.map((l) => ({ au_poids: false, grammes: 0, ...l }));
  } catch {
    return [];
  }
}

function ecrire(lignes) {
  localStorage.setItem(CLE, JSON.stringify(lignes));
  window.dispatchEvent(new Event(EVENEMENT));
}

/* Montant d'une ligne. Au poids, le prix porté est celui du kilo. */
export function montantLigne(ligne) {
  if (ligne.au_poids) return Math.round((ligne.prix * ligne.grammes) / 1000);
  return ligne.prix * ligne.quantite;
}

export function poidsLigne(ligne) {
  if (ligne.au_poids) return ligne.grammes;
  return Math.round(Number(ligne.quantite_par_unite || 0) * 1000 * ligne.quantite);
}

export function usePanier() {
  const [lignes, setLignes] = useState(lirePanier);

  useEffect(() => {
    const rafraichir = () => setLignes(lirePanier());
    window.addEventListener(EVENEMENT, rafraichir);
    window.addEventListener("storage", rafraichir);
    return () => {
      window.removeEventListener(EVENEMENT, rafraichir);
      window.removeEventListener("storage", rafraichir);
    };
  }, []);

  const ajouter = useCallback((produit, quantite = 1) => {
    const actuelles = lirePanier();
    const existante = actuelles.find((l) => l.id === produit.id && !l.au_poids);
    if (existante) {
      existante.quantite += quantite;
    } else {
      actuelles.push({
        id: produit.id, nom: produit.nom, prix: Number(produit.prix),
        conditionnement: produit.conditionnement,
        quantite_par_unite: Number(produit.quantite_par_unite || 0),
        au_poids: false, grammes: 0, quantite,
      });
    }
    ecrire(actuelles);
  }, []);

  const ajouterPoids = useCallback((produit, grammes) => {
    if (!produit.prix_kilo) return;
    const actuelles = lirePanier();
    const existante = actuelles.find((l) => l.id === produit.id && l.au_poids);
    if (existante) {
      existante.grammes += grammes;
    } else {
      actuelles.push({
        id: produit.id, nom: produit.nom, prix: Number(produit.prix_kilo),
        conditionnement: "au poids",
        quantite_min_g: produit.quantite_min_g || 100,
        pas_g: produit.pas_g || 50,
        au_poids: true, grammes, quantite: 1,
      });
    }
    ecrire(actuelles);
  }, []);

  const changerQuantite = useCallback((cle, quantite) => {
    ecrire(lirePanier().map((l) => (cleLigne(l) === cle
      ? { ...l, quantite: Math.max(1, quantite) } : l)));
  }, []);

  const changerPoids = useCallback((cle, grammes) => {
    ecrire(lirePanier().map((l) => {
      if (cleLigne(l) !== cle) return l;
      const minimum = l.quantite_min_g || 100;
      return { ...l, grammes: Math.max(minimum, Math.round(grammes) || minimum) };
    }));
  }, []);

  const retirer = useCallback((cle) => {
    ecrire(lirePanier().filter((l) => cleLigne(l) !== cle));
  }, []);

  const vider = useCallback(() => ecrire([]), []);

  const total = lignes.reduce((somme, l) => somme + montantLigne(l), 0);
  // Le compteur du bandeau : les sacs se comptent, le vrac compte pour un.
  const nombre = lignes.reduce((somme, l) => somme + (l.au_poids ? 1 : l.quantite), 0);
  const poidsTotal = lignes.reduce((somme, l) => somme + poidsLigne(l), 0);

  return { lignes, ajouter, ajouterPoids, changerQuantite, changerPoids, retirer,
           vider, total, nombre, poidsTotal };
}

export function ariary(montant) {
  return `${Number(montant).toLocaleString("fr-FR")} Ar`;
}

/* Masse lisible : on passe au kilo dès qu'on y est. */
export function masse(grammes) {
  if (grammes >= 1000) {
    return `${(grammes / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} kg`;
  }
  return `${Number(grammes).toLocaleString("fr-FR")} g`;
}
