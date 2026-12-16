/* Domaine actif du site public.

   Le FOFIFA couvre quatre domaines, et un visiteur venu pour du reboisement
   n'a rien à faire dans les alevins. Le domaine se choisit une fois, en haut
   de page, et tient pour tout le site : accueil, boutique et catalogue.

   Il est gardé dans le navigateur, pour que le choix survive à un
   rafraîchissement, et il est adopté depuis l'adresse au premier affichage :
   un lien « ?domaine=FORESTIER » partagé par SMS doit ouvrir le bon rayon. */
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useLangue } from "./langue.jsx";

const CLE = "sem_domaine";

export const DOMAINES = [
  { code: "", cle: "tous", couleur: "var(--menthe)" },
  { code: "VEGETAL", cle: "cultures", couleur: "var(--menthe)" },
  { code: "FORESTIER", cle: "forets", couleur: "var(--ambre)" },
  { code: "ANIMAL", cle: "elevage", couleur: "var(--violet)" },
  { code: "AQUACOLE", cle: "aquaculture", couleur: "var(--corail)" },
];

const CODES = DOMAINES.map((domaine) => domaine.code);
const Contexte = createContext(null);

function domaineInitial() {
  try {
    const depuisAdresse = new URLSearchParams(window.location.search).get("domaine");
    if (CODES.includes(depuisAdresse)) return depuisAdresse;
  } catch { /* adresse illisible : on retombe sur la mémoire du navigateur */ }
  try {
    const garde = localStorage.getItem(CLE);
    if (CODES.includes(garde)) return garde;
  } catch { /* navigation privée : le choix vaudra pour cette visite */ }
  return "";
}

export function FournisseurDomaine({ children }) {
  const [domaine, setDomaine] = useState(domaineInitial);

  useEffect(() => {
    try {
      localStorage.setItem(CLE, domaine);
    } catch { /* rien à faire */ }
  }, [domaine]);

  const valeur = useMemo(() => {
    const actif = DOMAINES.find((entree) => entree.code === domaine) || DOMAINES[0];
    return {
      domaine,
      actif,
      tous: domaine === "",
      choisir: (code) => setDomaine(CODES.includes(code) ? code : ""),
      /* Clé de texte propre au domaine, avec repli sur la version générale :
         « Une boutique de semences » devient « de graines » en forestier, mais
         rien ne change si la traduction du domaine n'existe pas. */
      cle: (suffixe) => `domaine.${actif.cle}_${suffixe}`,
    };
  }, [domaine]);

  return <Contexte.Provider value={valeur}>{children}</Contexte.Provider>;
}

export function useDomaine() {
  const valeur = useContext(Contexte);
  if (!valeur) throw new Error("useDomaine hors de FournisseurDomaine");
  return valeur;
}

/* La barre : une commande par domaine, sur une seule ligne qui défile
   horizontalement sur téléphone plutôt que de se replier en deux rangs. */
export function BarreDomaines() {
  const { domaine, choisir } = useDomaine();
  const { t } = useLangue();

  return (
    <div className="site-barre-domaines">
      <div className="site-barre-domaines-interieur" role="group"
           aria-label={t("domaine.barre")}>
        {DOMAINES.map(({ code, cle, couleur }) => {
          const choisi = domaine === code;
          return (
            <button key={code || "tous"} type="button" aria-pressed={choisi}
                    className={`site-domaine${choisi ? " actif" : ""}`}
                    onClick={() => choisir(code)}>
              <span className="site-domaine-point" aria-hidden="true"
                    style={{ background: choisi ? "currentColor" : couleur }} />
              {t(`domaine.${cle}`)}
            </button>
          );
        })}
      </div>
    </div>
  );
}
