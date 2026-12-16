/* Briques de mise en page communes au back office.

   Elles existent pour une seule raison : qu'un écran montre d'abord ce qui
   sert, et range le reste sans le perdre.

   - EnTetePage : un titre, une phrase, une action. Pas de sous-titre en
     petites capitales machine, pas de trois boutons alignés.
   - Onglets : découpe un écran trop riche en vues qu'on ouvre une à une.
     L'onglet choisi est porté par l'adresse (?vue=…), si bien qu'un lien
     copié rouvre la même vue et que « Précédent » revient à la précédente.
   - MenuActions : le bouton « ⋯ ». Les gestes rares y attendent au lieu de
     s'aligner à côté du geste principal.
   - Tiroir : un formulaire qui glisse depuis la droite, au lieu de
     s'ouvrir au milieu de la page et de repousser tout le reste.
   - Puces : les filtres d'une liste, en pastilles légères — et non en
     rangée de gros boutons qui disputent l'attention à l'action principale. */

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import * as Icone from "./Icones.jsx";
import { useApi } from "./useApi.js";
import "./page.css";

export function EnTetePage({ titre, description, retour, statut, actions, code = false }) {
  return (
    <header className="page-entete">
      {retour && (
        <Link to={retour.vers} className="page-retour">
          <Icone.Retour size={16} /> {retour.libelle}
        </Link>
      )}
      <div className="page-entete-ligne">
        <div className="page-entete-texte">
          <div className="page-titre-ligne">
            <h1 className={code ? "code" : undefined}>{titre}</h1>
            {statut}
          </div>
          {description && <p className="page-description">{description}</p>}
        </div>
        {actions && <div className="page-actions">{actions}</div>}
      </div>
    </header>
  );
}

/* Onglets synchronisés avec l'adresse. */
export function useVue(defaut, parametre = "vue") {
  const [recherche, setRecherche] = useSearchParams();
  const vue = recherche.get(parametre) || defaut;
  const choisir = (cle) => {
    const suite = new URLSearchParams(recherche);
    if (cle === defaut) suite.delete(parametre);
    else suite.set(parametre, cle);
    setRecherche(suite, { replace: false });
  };
  return [vue, choisir];
}

export function Onglets({ onglets, actif, onChange, libelle = "Vues" }) {
  return (
    <div className="onglets" role="tablist" aria-label={libelle}>
      {onglets.map(({ cle, libelle: texte, compte, Icone: Dessin, signale }) => (
        <button key={cle} type="button" role="tab"
                aria-selected={actif === cle}
                className={`onglet${actif === cle ? " actif" : ""}`}
                onClick={() => onChange(cle)}>
          {Dessin && <Dessin size={17} />}
          <span>{texte}</span>
          {compte != null && compte !== 0 && (
            <span className={`onglet-compte${signale ? " signale" : ""}`}>{compte}</span>
          )}
        </button>
      ))}
    </div>
  );
}

/* Filtres en pastilles. `options` : [[valeur, libellé], …]. */
export function Puces({ options, valeur, onChange, libelle = "Filtrer" }) {
  return (
    <div className="puces" role="group" aria-label={libelle}>
      {options.map(([code, texte, compte]) => (
        <button key={code} type="button" aria-pressed={valeur === code}
                className={`puce${valeur === code ? " active" : ""}`}
                onClick={() => onChange(code)}>
          {texte}
          {compte != null && <span className="puce-compte">{compte}</span>}
        </button>
      ))}
    </div>
  );
}

/* Le menu « ⋯ ». `actions` : [{ libelle, Icone, onClick | vers, danger, cache }].

   La liste est rendue dans un portail, en position fixe sous le bouton :
   posée dans un tableau à défilement horizontal, elle était rognée par son
   conteneur dès la dernière ligne. */
export function MenuActions({ actions, libelle = "Autres actions" }) {
  const [ouvert, setOuvert] = useState(false);
  const [place, setPlace] = useState(null);
  const bouton = useRef(null);
  const liste = useRef(null);
  const id = useId();
  const visibles = actions.filter((action) => action && !action.cache);

  function placer() {
    const r = bouton.current?.getBoundingClientRect();
    if (!r) return;
    const largeur = 260;
    const gauche = Math.max(8, Math.min(r.right - largeur, window.innerWidth - largeur - 8));
    const enBas = window.innerHeight - r.bottom > 220 || r.top < 240;
    setPlace(enBas ? { left: gauche, top: r.bottom + 6 }
                   : { left: gauche, bottom: window.innerHeight - r.top + 6 });
  }

  useEffect(() => {
    if (!ouvert) return undefined;
    placer();
    const dehors = (evenement) => {
      if (bouton.current?.contains(evenement.target)) return;
      if (liste.current?.contains(evenement.target)) return;
      setOuvert(false);
    };
    const echap = (evenement) => {
      if (evenement.key === "Escape") { setOuvert(false); bouton.current?.focus(); }
    };
    const fermer = () => setOuvert(false);
    document.addEventListener("mousedown", dehors);
    document.addEventListener("keydown", echap);
    window.addEventListener("resize", fermer);
    window.addEventListener("scroll", fermer, true);
    return () => {
      document.removeEventListener("mousedown", dehors);
      document.removeEventListener("keydown", echap);
      window.removeEventListener("resize", fermer);
      window.removeEventListener("scroll", fermer, true);
    };
  }, [ouvert]);

  if (visibles.length === 0) return null;

  return (
    <span className="menu-actions">
      <button type="button" className="bouton-icone" ref={bouton} aria-haspopup="menu"
              aria-expanded={ouvert} aria-controls={id} title={libelle}
              aria-label={libelle} onClick={() => setOuvert((v) => !v)}>
        <Icone.Points size={20} />
      </button>
      {ouvert && place && createPortal(
        <div className="menu-actions-liste" role="menu" id={id} ref={liste}
             style={{ position: "fixed", ...place }}>
          {visibles.map(({ libelle: texte, Icone: Dessin, onClick, vers, danger }) => {
            const contenu = (
              <>
                {Dessin && <Dessin size={18} />}
                <span>{texte}</span>
              </>
            );
            const classe = `menu-actions-item${danger ? " danger" : ""}`;
            return vers ? (
              <Link key={texte} to={vers} role="menuitem" className={classe}
                    onClick={() => setOuvert(false)}>{contenu}</Link>
            ) : (
              <button key={texte} type="button" role="menuitem" className={classe}
                      onClick={() => { setOuvert(false); onClick?.(); }}>
                {contenu}
              </button>
            );
          })}
        </div>,
        document.body,
      )}
    </span>
  );
}

/* Panneau latéral pour les formulaires. */
export function Tiroir({ ouvert, titre, description, onFermer, children, largeur = 480 }) {
  useEffect(() => {
    if (!ouvert) return undefined;
    const echap = (evenement) => { if (evenement.key === "Escape") onFermer(); };
    document.addEventListener("keydown", echap);
    const ancien = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", echap);
      document.body.style.overflow = ancien;
    };
  }, [ouvert, onFermer]);

  if (!ouvert) return null;
  return createPortal(
    <div className="tiroir-fond" onMouseDown={(e) => { if (e.target === e.currentTarget) onFermer(); }}>
      <aside className="tiroir" role="dialog" aria-modal="true" aria-label={titre}
             style={{ maxWidth: largeur }}>
        <div className="tiroir-tete">
          <div className="pile" style={{ gap: 4 }}>
            <h2>{titre}</h2>
            {description && <p className="tiroir-description">{description}</p>}
          </div>
          <button type="button" className="bouton-icone" aria-label="Fermer"
                  title="Fermer" onClick={onFermer}>
            <Icone.Fermer size={20} />
          </button>
        </div>
        <div className="tiroir-corps">{children}</div>
      </aside>
    </div>,
    document.body,
  );
}

/* Un écran ou une liste vide qui dit quoi faire ensuite. */
export function Vide({ titre, texte, action, Icone: Dessin = Icone.Aide }) {
  return (
    <div className="etat-vide">
      <Dessin size={28} />
      <strong>{titre}</strong>
      {texte && <p>{texte}</p>}
      {action}
    </div>
  );
}

/* --- Lignes cliquables et panneau de description --------------------------

   Toute ligne de liste s'ouvre d'un clic — ou d'Entrée au clavier — sur un
   panneau qui la décrit. Les boutons et liens posés dans la ligne gardent
   leur propre geste : un clic sur « Modifier » ne déclenche pas l'aperçu.

   Usage :
     const apercu = useApercu({
       chemin: (item) => `/accessions/${item.id}/`,   // facultatif : fiche complète
       decrire: (item, detail) => ({ titre, sousTitre, statut, resume,
                                     sections: [{ titre, champs: [[libellé, valeur]] }],
                                     actions: [{ libelle, Icone, vers | onClick, principal }],
                                     contenu }),
     });
     <tr {...apercu.ligne(item, index, liste)}>…</tr>
     {apercu.panneau}

   Le panneau garde la liste : ← et → passent à la ligne voisine sans le
   refermer, pour parcourir des dossiers l'un après l'autre. */

const INTERACTIFS = "a, button, input, select, textarea, label, summary, [role='menuitem']";

/* Props d'une ligne qui ouvre quelque chose : un aperçu, ou la fenêtre de
   détail qu'une liste possède déjà (commandes, demandes). */
export function ligneOuvrante(ouvrir, libelle = "Voir le détail", extraClasse = "") {
  return {
    tabIndex: 0,
    className: `ligne-cliquable${extraClasse ? ` ${extraClasse}` : ""}`,
    "aria-label": libelle,
    onClick: (evenement) => {
      if (evenement.target.closest(INTERACTIFS)) return;
      // Une sélection de texte à la souris n'est pas un clic d'ouverture.
      if (window.getSelection()?.toString()) return;
      ouvrir();
    },
    onKeyDown: (evenement) => {
      if (evenement.target !== evenement.currentTarget) return;
      if (evenement.key === "Enter" || evenement.key === " ") {
        evenement.preventDefault();
        ouvrir();
      }
    },
  };
}

export function useApercu({ chemin, decrire, libelle = "Voir le détail" }) {
  const [etat, setEtat] = useState(null);   // { liste, index }

  function ligne(item, index, liste, extraClasse = "") {
    return ligneOuvrante(() => setEtat({ liste, index }), libelle, extraClasse);
  }

  const panneau = etat ? (
    <PanneauApercu etat={etat} setEtat={setEtat} chemin={chemin} decrire={decrire} />
  ) : null;
  return { ligne, panneau, fermer: () => setEtat(null) };
}

function PanneauApercu({ etat, setEtat, chemin, decrire }) {
  const item = etat.liste[etat.index];
  const { donnees: detail, chargement } = useApi(chemin && item ? chemin(item) : null);
  const total = etat.liste.length;
  const aller = (pas) => setEtat((e) => {
    const suite = e.index + pas;
    return suite < 0 || suite >= e.liste.length ? e : { ...e, index: suite };
  });

  useEffect(() => {
    const clavier = (evenement) => {
      if (["INPUT", "SELECT", "TEXTAREA"].includes(evenement.target.tagName)) return;
      if (evenement.key === "ArrowLeft") aller(-1);
      if (evenement.key === "ArrowRight") aller(1);
    };
    document.addEventListener("keydown", clavier);
    return () => document.removeEventListener("keydown", clavier);
  }, []);

  if (!item) return null;
  const d = decrire(item, detail) || {};
  const sections = (d.sections || [])
    .map((section) => ({ ...section, champs: (section.champs || []).filter(Boolean)
      .filter(([, valeur]) => valeur !== undefined && valeur !== null && valeur !== "" && valeur !== false) }))
    .filter((section) => section.champs.length || section.contenu);

  return (
    <Tiroir ouvert onFermer={() => setEtat(null)} largeur={560}
            titre={d.titre} description={d.sousTitre}>
      <div className="apercu">
        {(d.statut || total > 1) && (
          <div className="apercu-barre">
            <div className="ligne" style={{ gap: 6, flexWrap: "wrap", flex: 1 }}>{d.statut}</div>
            {total > 1 && (
              <div className="apercu-navigation">
                <button type="button" className="bouton-icone" disabled={etat.index === 0}
                        onClick={() => aller(-1)} aria-label="Ligne précédente" title="Précédente (←)">
                  <Icone.Precedent size={18} />
                </button>
                <span>{etat.index + 1} / {total}</span>
                <button type="button" className="bouton-icone" disabled={etat.index === total - 1}
                        onClick={() => aller(1)} aria-label="Ligne suivante" title="Suivante (→)">
                  <Icone.Suivant size={18} />
                </button>
              </div>
            )}
          </div>
        )}

        {d.resume && <p className="apercu-resume">{d.resume}</p>}
        {chemin && chargement && !detail && <p className="aide">Chargement du détail…</p>}

        {sections.map((section, i) => (
          <section key={section.titre || i} className="apercu-section">
            {section.titre && <h3>{section.titre}</h3>}
            {section.champs.length > 0 && (
              <dl className="apercu-champs">
                {section.champs.map(([libelleChamp, valeur], j) => (
                  <div key={`${libelleChamp}-${j}`} className={section.large ? "large" : undefined}>
                    <dt>{libelleChamp}</dt>
                    <dd>{valeur}</dd>
                  </div>
                ))}
              </dl>
            )}
            {section.contenu}
          </section>
        ))}

        {d.contenu}

        {(d.actions || []).filter(Boolean).length > 0 && (
          <div className="apercu-actions">
            {d.actions.filter(Boolean).map(({ libelle: texte, Icone: Dessin, vers, onClick, principal }) => {
              const classe = `bouton${principal ? "" : " bouton-secondaire"}`;
              const contenu = <>{Dessin && <Dessin size={18} />} {texte}</>;
              return vers ? (
                <Link key={texte} to={vers} className={classe}>{contenu}</Link>
              ) : (
                <button key={texte} type="button" className={classe}
                        onClick={() => { setEtat(null); onClick?.(); }}>{contenu}</button>
              );
            })}
          </div>
        )}
      </div>
    </Tiroir>
  );
}
