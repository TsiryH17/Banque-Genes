import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../../composants/useApi.js";
import { EnTetePage, Vide } from "../../composants/Page.jsx";
import * as Icone from "../../composants/Icones.jsx";
import "./semences.css";

/* Accueil de l'espace semences.

   Un responsable qui ouvre cet écran cherche une seule chose : ce qui va mal.

   Version précédente : une ligne par alerte, chacune avec son code, sa
   phrase complète et deux liens. Une parcelle frappée d'un cyclone, d'un
   relevé égaré et d'un incident occupait trois lignes qui répétaient
   « P-001 » et « Le plan → La parcelle → ». Suivaient onze compteurs. On
   lisait tout, et on ne savait pas par où commencer.

   Ici, les alertes sont regroupées par sujet — une parcelle ou un plan — et
   chaque sujet tient dans une carte avec une seule porte d'entrée. Les
   chiffres se réduisent aux quatre qui appellent un geste ; les autres
   vivent sur leurs pages. */

const NIVEAUX = {
  CRITIQUE: { rang: 0, classe: "critique", libelle: "Critique" },
  ALERTE: { rang: 1, classe: "haute", libelle: "À traiter" },
  VIGILANCE: { rang: 2, classe: "vigilance", libelle: "À surveiller" },
};

const PREMIERS = 4;

function regrouper(alertes) {
  const sujets = new Map();
  alertes.forEach((alerte, index) => {
    const cle = alerte.sujet_cle || `seule-${index}`;
    if (!sujets.has(cle)) {
      sujets.set(cle, {
        cle,
        type: alerte.sujet_type,
        titre: alerte.sujet_titre || alerte.titre,
        parcelle: alerte.sujet_type === "parcelle" ? alerte.parcelle : null,
        plan: alerte.plan,
        alertes: [],
      });
    }
    const sujet = sujets.get(cle);
    sujet.alertes.push(alerte);
    if (!sujet.plan && alerte.plan) sujet.plan = alerte.plan;
  });
  return [...sujets.values()]
    .map((sujet) => {
      sujet.alertes.sort((a, b) => (NIVEAUX[a.niveau]?.rang ?? 9) - (NIVEAUX[b.niveau]?.rang ?? 9));
      sujet.niveau = sujet.alertes[0].niveau;
      return sujet;
    })
    .sort((a, b) => (NIVEAUX[a.niveau]?.rang ?? 9) - (NIVEAUX[b.niveau]?.rang ?? 9)
                    || b.alertes.length - a.alertes.length);
}

export default function Campagne() {
  const { donnees: tableau } = useApi("/tableau-semences/");
  const { donnees: alertes, chargement } = useApi("/alertes-semences/");
  const [toutVoir, setToutVoir] = useState(false);

  const sujets = regrouper(alertes?.alertes || []);
  const visibles = toutVoir ? sujets : sujets.slice(0, PREMIERS);
  const critiques = sujets.filter((s) => s.niveau === "CRITIQUE").length;

  return (
    <div className="pile" style={{ gap: 30 }}>
      <EnTetePage
        titre="Campagne semencière"
        description={alertes == null ? "Chargement…"
          : sujets.length === 0 ? "Rien ne demande de décision aujourd'hui."
          : `${sujets.length} sujet${sujets.length > 1 ? "s" : ""} demande${sujets.length > 1 ? "nt" : ""} votre attention`
            + (critiques ? `, dont ${critiques} critique${critiques > 1 ? "s" : ""}.` : ".")}
      />

      <section className="pile" style={{ gap: 14 }} aria-label="Ce qui demande une décision">
        {chargement && <p className="etiquette">Chargement…</p>}

        {alertes && sujets.length === 0 && (
          <Vide Icone={Icone.Terminer} titre="Tout est en ordre"
                texte="Les plans tiennent leurs délais, les relevés tombent sur les parcelles
                       déclarées et aucune sortie de stock n'est restée sans justificatif." />
        )}

        <div className="sujets">
          {visibles.map((sujet) => <CarteSujet key={sujet.cle} sujet={sujet} />)}
        </div>

        {sujets.length > PREMIERS && (
          <button type="button" className="bouton bouton-discret"
                  style={{ alignSelf: "flex-start" }}
                  onClick={() => setToutVoir((v) => !v)}>
            <Icone.Deplier size={16}
                           style={{ transform: toutVoir ? "rotate(180deg)" : "none" }} />
            {toutVoir ? "Ne montrer que les plus urgents"
              : `Voir les ${sujets.length - PREMIERS} autres sujets`}
          </button>
        )}
      </section>

      <section className="pile" style={{ gap: 12 }} aria-label="En bref">
        <h2>En bref</h2>
        <div className="reperes-cles">
          <Chiffre valeur={tableau?.demandes_a_traiter} legende="demandes à traiter"
                   vers="/admin/semences/demandes" Icone={Icone.Demande} />
          <Chiffre valeur={tableau?.plans_en_cours} legende="plans de multiplication en cours"
                   vers="/admin/semences/plans" Icone={Icone.Multiplication} />
          <Chiffre valeur={tableau?.incidents_ouverts} legende="incidents non résolus"
                   vers="/admin/semences/incidents" Icone={Icone.Incident} signale />
          <Chiffre valeur={tableau?.sorties_non_justifiees} legende="sorties de stock sans justificatif"
                   vers="/admin/semences/tracabilite?non_justifies=1"
                   Icone={Icone.Tracabilite} signale />
        </div>
      </section>
    </div>
  );
}

function CarteSujet({ sujet }) {
  const niveau = NIVEAUX[sujet.niveau] || NIVEAUX.VIGILANCE;
  const Dessin = sujet.type === "parcelle" ? Icone.Parcelle
    : sujet.type === "plan" ? Icone.Multiplication : Icone.Alerte;
  const vers = sujet.type === "parcelle" && sujet.parcelle
    ? `/admin/semences/parcelles/${sujet.parcelle}`
    : sujet.plan ? `/admin/semences/plans/${sujet.plan}` : null;
  const ouvrir = sujet.type === "parcelle" ? "Ouvrir la parcelle" : "Ouvrir le plan";
  const montrees = sujet.alertes.slice(0, 3);
  const reste = sujet.alertes.length - montrees.length;

  return (
    <article className={`sujet sujet-${niveau.classe}`}>
      <header className="sujet-tete">
        <span className="sujet-icone"><Dessin size={20} /></span>
        <div className="pile" style={{ gap: 2, minWidth: 0, flex: 1 }}>
          <strong className="sujet-titre">{sujet.titre}</strong>
          <span className="sujet-type">
            {sujet.type === "parcelle" ? "Parcelle" : sujet.type === "plan" ? "Plan de multiplication" : "Alerte"}
            {" · "}{sujet.alertes.length} point{sujet.alertes.length > 1 ? "s" : ""}
          </span>
        </div>
        <span className={`sujet-niveau ${niveau.classe}`}>{niveau.libelle}</span>
      </header>

      <ul className="sujet-points">
        {montrees.map((alerte, index) => (
          <li key={index} className={NIVEAUX[alerte.niveau]?.classe}>
            <span className="sujet-point-titre">{alerte.titre}</span>
            {alerte.detail && <span className="sujet-point-detail">{alerte.detail}</span>}
          </li>
        ))}
        {reste > 0 && <li className="sujet-reste">et {reste} autre{reste > 1 ? "s" : ""}…</li>}
      </ul>

      {vers && (
        <Link to={vers} className="bouton bouton-secondaire sujet-action">
          {ouvrir} <Icone.Ouvrir size={16} />
        </Link>
      )}
    </article>
  );
}

function Chiffre({ valeur, legende, vers, Icone: Dessin, signale = false }) {
  const enAlerte = signale && Number(valeur) > 0;
  return (
    <Link to={vers} className={`repere-cle${enAlerte ? " signale" : ""}`}>
      <span className="repere-cle-icone"><Dessin size={20} /></span>
      <span className="repere-cle-valeur">{valeur ?? "—"}</span>
      <span className="repere-cle-legende">{legende}</span>
    </Link>
  );
}
