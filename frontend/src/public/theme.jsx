/* Thème sombre ou clair du site public.

   Le choix est gardé dans le navigateur, et le premier affichage suit la
   préférence du système : quelqu'un qui a mis son téléphone en clair n'a pas
   à le redire ici. L'attribut est posé sur l'élément `.site`, où vivent les
   variables de couleur — pas sur <html>, que le back office utilise. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const CLE = "bg_theme";
const Contexte = createContext(null);

function themeInitial() {
  try {
    const garde = localStorage.getItem(CLE);
    if (garde === "clair" || garde === "sombre") return garde;
  } catch { /* navigation privée : on suit le système */ }
  return window.matchMedia?.("(prefers-color-scheme: light)").matches
    ? "clair" : "sombre";
}

export function FournisseurTheme({ children }) {
  const [theme, setTheme] = useState(themeInitial);

  useEffect(() => {
    try {
      localStorage.setItem(CLE, theme);
    } catch { /* rien à faire : le thème vaudra pour cette visite */ }
  }, [theme]);

  const valeur = useMemo(() => ({
    theme,
    clair: theme === "clair",
    basculer: () => setTheme((actuel) => (actuel === "clair" ? "sombre" : "clair")),
  }), [theme]);

  return <Contexte.Provider value={valeur}>{children}</Contexte.Provider>;
}

export function useTheme() {
  const valeur = useContext(Contexte);
  if (!valeur) throw new Error("useTheme hors de FournisseurTheme");
  return valeur;
}

/* Le bouton : une seule commande qui bascule, et qui annonce ce qu'elle fera. */
export function BoutonTheme() {
  const { clair, basculer } = useTheme();
  const libelle = clair ? "Passer en mode sombre" : "Passer en mode clair";
  return (
    <button type="button" onClick={basculer} title={libelle} aria-label={libelle}
      style={{
        width: 38, height: 38, borderRadius: 999,
        border: "1px solid var(--bordure-active)", background: "var(--surface-douce)",
        color: "var(--encre-texte)", cursor: "pointer",
        display: "inline-flex", alignItems: "center", justifyContent: "center",
      }}>
      {clair ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none"
             stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
        </svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none"
             stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <circle cx="12" cy="12" r="4.2" />
          <path d="M12 2.5v2.2M12 19.3v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"
                strokeLinecap="round" />
        </svg>
      )}
    </button>
  );
}
