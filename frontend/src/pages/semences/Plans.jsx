import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import { DetailRang, Echelle } from "./Echelle.jsx";
import { EnTetePage, MenuActions, Onglets, Puces, Tiroir, Vide, useVue }
  from "../../composants/Page.jsx";
import * as Icone from "../../composants/Icones.jsx";
import { kilos, nombre, pourcent } from "./nombres.js";
import "./semences.css";
import { useApercu } from "../../composants/Page.jsx";
import { decrirePlan } from "../../composants/apercus.jsx";

/* Plans de multiplication : la liste, puis le détail d'une campagne. */

export default function Plans() {
  const { id } = useParams();
  return id ? <Plan id={id} /> : <Liste />;
}

function Liste() {
  const [statut, setStatut] = useState("");
  const apercu = useApercu({ chemin: (plan) => `/plans/${plan.id}/`, decrire: decrirePlan,
                             libelle: "Voir le plan" });
  const { donnees, chargement, erreur } = useApi("/plans/", { statut });

  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <EnTetePage
        titre="Multiplication"
        description={"Chaque plan remonte d'une commande jusqu'à la pré-base. "
          + "Ils se créent depuis une demande de semence."}
        actions={
          <Link to="/admin/semences/demandes" className="bouton bouton-secondaire">
            <Icone.Demande size={18} /> Voir les demandes
          </Link>
        }
      />

      <Puces valeur={statut} onChange={setStatut} libelle="Filtrer les plans"
             options={[["", "Tous"], ["BROUILLON", "Brouillons"], ["VALIDE", "Validés"],
                       ["EN_COURS", "En cours"], ["TERMINE", "Terminés"]]} />

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
          <table className="tableau" style={{ minWidth: 760 }}>
            <thead>
              <tr>
                <th>Numéro</th><th>Variété</th>
                <th style={{ textAlign: "right" }}>Objectif</th>
                <th style={{ textAlign: "right" }}>Taux</th>
                <th>Campagne</th><th>Livraison</th><th>Statut</th><th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((plan, i, liste) => (
                <tr key={plan.id} {...apercu.ligne(plan, i, liste)}>
                  <td className="code" style={{ fontWeight: 600 }}>{plan.numero}</td>
                  <td className="code">{plan.accession_numero}</td>
                  <td style={{ textAlign: "right", fontWeight: 600, whiteSpace: "nowrap" }}>
                    {kilos(plan.objectif_kg, 0)}
                  </td>
                  <td style={{ textAlign: "right" }}>
                    {plan.facteur_retenu ? `×${nombre(plan.facteur_retenu)}` : "—"}
                  </td>
                  <td>{plan.campagne}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {plan.date_livraison
                      ? new Date(plan.date_livraison).toLocaleDateString("fr-FR") : "—"}
                  </td>
                  <td><span className="pastille pastille-violet">{plan.statut_libelle}</span></td>
                  <td style={{ textAlign: "right" }}>
                    <Link to={`/admin/semences/plans/${plan.id}`}
                          className="bouton bouton-secondaire"
                          style={{ height: 34, fontSize: 13 }}>
                      Ouvrir <Icone.Ouvrir size={15} />
                    </Link>
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={8} style={{ color: "var(--texte-faible)" }}>
                  Aucun plan. Les plans se créent depuis une demande de semence.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Plan({ id }) {
  const { peut } = useAuth();
  const { donnees: plan, chargement, erreur, recharger } = useApi(`/plans/${id}/`);
  const { donnees: projection, recharger: rechargerProjection } =
    useApi(`/plans/${id}/projection/`);
  const [vue, setVue] = useVue("suivi");
  const [tiroir, setTiroir] = useState(null);   // { genre, etape }

  function tout() {
    recharger();
    rechargerProjection();
    setTiroir(null);
  }

  if (chargement) return <p className="chargement">Chargement…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;
  if (!plan) return null;

  /* Le rang « courant » est le premier qui n'a pas encore été récolté :
     c'est le seul où un geste est attendu. Les suivants attendent sa
     récolte, qui sera leur semence. */
  const courant = (plan.etapes || []).find(
    (etape) => etape.quantite_recoltee_kg == null && etape.statut !== "ECHEC");
  const peutAgir = peut("gererSemences");

  return (
    <div className="pile" style={{ gap: 22 }}>
      <EnTetePage
        retour={{ vers: "/admin/semences/plans", libelle: "Tous les plans" }}
        titre={plan.numero}
        code
        statut={<span className="pastille pastille-violet">{plan.statut_libelle}</span>}
        description={[
          plan.accession_nom || plan.accession_numero,
          `campagne ${plan.campagne}`,
          plan.demande_numero && `demande ${plan.demande_numero}`,
        ].filter(Boolean).join(" · ")}
        actions={plan.modifiable && peut("validerPlan") && (
          <button type="button" className="bouton"
                  onClick={async () => {
                    await api.creer(`/plans/${id}/valider/`, {});
                    tout();
                  }}>
            <Icone.Valider size={18} /> Valider le plan
          </button>
        )}
      />

      <Onglets actif={vue} onChange={setVue} libelle="Vues du plan" onglets={[
        { cle: "suivi", libelle: "Suivi", Icone: Icone.Multiplication },
        { cle: "calcul", libelle: "Comment il a été calculé", Icone: Icone.Bareme },
      ]} />

      {vue === "suivi" && (
        <>
          <OuEnEstOn plan={plan} projection={projection} />

          <section className="pile" style={{ gap: 14 }}>
            <h2>Les rangs de la campagne</h2>
            {(plan.etapes || []).length === 0 ? (
              <Vide titre="Aucun rang" texte="Ce plan n'a pas encore été calculé." />
            ) : (
              <Echelle etapes={plan.etapes} actions={(etape, index) => (
                <ActionsEtape etape={etape} peutAgir={peutAgir}
                              courant={courant?.id === etape.id}
                              precedent={plan.etapes[index - 1]}
                              ouvrir={(genre) => setTiroir({ genre, etape })} />
              )} />
            )}
          </section>
        </>
      )}

      {vue === "calcul" && <Calcul plan={plan} />}

      <Tiroir ouvert={tiroir?.genre === "semis"} onFermer={() => setTiroir(null)}
              titre={tiroir && `Semis du rang ${tiroir.etape.rang}`}
              description="La quantité semée sort du lot choisi et s'inscrit au journal
                           des mouvements, avec la parcelle comme destination.">
        {tiroir?.genre === "semis" && <FormulaireSemis etape={tiroir.etape} onFait={tout} />}
      </Tiroir>
      <Tiroir ouvert={tiroir?.genre === "recolte"} onFermer={() => setTiroir(null)}
              titre={tiroir && `Récolte du rang ${tiroir.etape.rang}`}
              description={tiroir && `Récolte attendue : ${kilos(tiroir.etape.quantite_attendue_kg)}.
                           En indiquant un emplacement, un lot entre au stock.`}>
        {tiroir?.genre === "recolte" && <FormulaireRecolte etape={tiroir.etape} onFait={tout} />}
      </Tiroir>
      <Tiroir ouvert={tiroir?.genre === "parcelle"} onFermer={() => setTiroir(null)}
              titre={tiroir && `Parcelle du rang ${tiroir.etape.rang}`}
              description="Le terrain où ce rang sera semé. Ses coordonnées servent
                           ensuite à contrôler les relevés.">
        {tiroir?.genre === "parcelle" && <ChoixParcelle etape={tiroir.etape} onFait={tout} />}
      </Tiroir>
      <Tiroir ouvert={tiroir?.genre === "detail"} onFermer={() => setTiroir(null)}
              titre={tiroir && `Détail du rang ${tiroir.etape.rang}`}>
        {tiroir?.genre === "detail" && <DetailRang etape={tiroir.etape} />}
      </Tiroir>
    </div>
  );
}

function Calcul({ plan }) {
  return (
    <section className="panneau pile" style={{ gap: 18 }}>
      <dl className="mesures" style={{ margin: 0 }}>
        <div className="mesure-ligne"><dt>Objectif</dt><dd>{kilos(plan.objectif_kg, 0)}</dd></div>
        <div className="mesure-ligne"><dt>Pré-base à sortir</dt><dd>{kilos(plan.besoin_pre_base_kg)}</dd></div>
        <div className="mesure-ligne"><dt>Surface totale</dt><dd>{nombre(plan.surface_totale_ha, 2)} ha</dd></div>
        <div className="mesure-ligne">
          <dt>Taux de multiplication</dt>
          <dd>{plan.facteur_retenu ? `×${nombre(plan.facteur_retenu)}` : "—"}</dd>
        </div>
        <div className="mesure-ligne">
          <dt>Livraison</dt>
          <dd>{plan.date_livraison
            ? new Date(plan.date_livraison).toLocaleDateString("fr-FR") : "non fixée"}</dd>
        </div>
      </dl>
      <p className="reponse-detail" style={{ margin: 0 }}>
        Le calcul remonte de l'objectif : pour récolter {kilos(plan.objectif_kg, 0)}, il faut
        en semer autant divisé par le taux de multiplication, et ainsi de suite jusqu'à la
        pré-base. Le taux vient du barème de la variété — rendement divisé par dose de semis,
        moins les pertes au conditionnement.
      </p>
    </section>
  );
}

/* Une phrase, une jauge, une explication. Rien de plus au-dessus de la ligne
   de flottaison : c'est la seule chose qu'un responsable vient vérifier. */
function OuEnEstOn({ plan, projection }) {
  if (!projection) {
    return <div className="reponse"><p className="reponse-detail">Calcul en cours…</p></div>;
  }
  const objectif = Number(plan.objectif_kg);
  const projete = Number(projection.projection_kg ?? 0);
  const taux = projection.taux_couverture != null
    ? Number(projection.taux_couverture) : null;
  const manque = Number(projection.deficit_kg ?? 0);
  const tenu = taux == null || taux >= 100;
  const couleur = tenu ? "var(--menthe)" : taux >= 90 ? "var(--ambre)" : "var(--corail)";

  return (
    <div className={`reponse ${tenu ? "tenue" : "menace"}`}>
      <div className="pile" style={{ gap: 10 }}>
        <span className="groupe-titre">Où en est la campagne</span>
        <span className="reponse-chiffre" style={{ color: couleur }}>
          {kilos(projete, 0)}
          <span className="sur"> projetés sur {kilos(objectif, 0)} commandés</span>
        </span>
      </div>

      <div className="pile" style={{ gap: 7 }}>
        <div className="jauge">
          <span className="jauge-part"
                style={{ width: `${Math.min(100, Math.max(2, taux ?? 0))}%`,
                         background: couleur, display: "block" }} />
        </div>
        <div className="jauge-reperes">
          <span>{pourcent(projection.taux_couverture)} de couverture</span>
          {/* L'objectif est déjà dans la phrase du dessus : la place sert
              mieux à l'échéance, qui dit combien de temps il reste pour
              rattraper. */}
          <span>
            {plan.date_livraison
              ? `à livrer le ${new Date(plan.date_livraison)
                  .toLocaleDateString("fr-FR", { day: "numeric", month: "long",
                                                 year: "numeric" })}`
              : "date de livraison non fixée"}
          </span>
        </div>
      </div>

      <p className="reponse-detail">
        {manque > 0 ? (
          <>
            <strong style={{ color: "var(--texte)" }}>
              Il manque {kilos(manque, 0)}.
            </strong>{" "}
            Chaque récolte sert de semence au rang suivant : une perte au premier
            rang se répercute sur tout le reste.
          </>
        ) : (
          "Aucun écart signalé à ce jour : les rangs tiennent leurs objectifs."
        )}
      </p>
    </div>
  );
}

/* Les gestes d'un rang.

   Version précédente : un menu de parcelle, un bouton, deux liens et un
   dépliant sur chaque rang, y compris ceux qui ne pouvaient encore rien
   faire. Ici, un seul bouton — le geste attendu maintenant — et tout le
   reste dans le menu « ⋯ ». Un rang qui attend la récolte du précédent le
   dit en une phrase au lieu de proposer un semis prématuré. */
function ActionsEtape({ etape, peutAgir, courant, precedent, ouvrir }) {
  const fait = etape.quantite_recoltee_kg != null;
  const seme = Boolean(etape.date_semis_reelle);
  const incidents = etape.incidents_ouverts || 0;

  let principal = null;
  if (peutAgir && courant && !fait) {
    if (!etape.parcelle) {
      principal = { libelle: "Choisir la parcelle", Icone: Icone.Position, genre: "parcelle" };
    } else if (!seme) {
      principal = { libelle: "Enregistrer le semis", Icone: Icone.Semer, genre: "semis" };
    } else {
      principal = { libelle: "Enregistrer la récolte", Icone: Icone.Recolter, genre: "recolte" };
    }
  }

  const menu = [
    peutAgir && !fait && {
      libelle: etape.parcelle ? "Changer de parcelle" : "Choisir la parcelle",
      Icone: Icone.Position, onClick: () => ouvrir("parcelle"),
      cache: principal?.genre === "parcelle",
    },
    peutAgir && !fait && !seme && !courant && {
      libelle: "Enregistrer le semis maintenant", Icone: Icone.Semer,
      onClick: () => ouvrir("semis"),
    },
    { libelle: "Voir le détail du rang", Icone: Icone.Voir, onClick: () => ouvrir("detail") },
    incidents > 0 && {
      libelle: `Voir les incidents (${incidents})`, Icone: Icone.Incident,
      vers: `/admin/semences/incidents?etape=${etape.id}`,
    },
    peutAgir && !fait && {
      libelle: "Signaler un problème", Icone: Icone.Signaler,
      vers: `/admin/semences/incidents?etape=${etape.id}&nouveau=1`,
    },
  ];

  const enAttente = !fait && !courant && precedent
    && precedent.quantite_recoltee_kg == null && !seme;

  return (
    <div className="rang-actions">
      {principal && (
        <button type="button" className="bouton" onClick={() => ouvrir(principal.genre)}>
          <principal.Icone size={18} /> {principal.libelle}
        </button>
      )}
      {enAttente && (
        <span className="rang-attente">
          <Icone.Attendre size={16} /> En attente de la récolte du rang {precedent.rang}
        </span>
      )}
      {incidents > 0 && (
        <Link to={`/admin/semences/incidents?etape=${etape.id}`} className="rang-incidents">
          <Icone.Incident size={16} /> {incidents} incident{incidents > 1 ? "s" : ""} ouvert{incidents > 1 ? "s" : ""}
        </Link>
      )}
      <span style={{ marginLeft: "auto" }}>
        <MenuActions actions={menu} libelle={`Autres actions du rang ${etape.rang}`} />
      </span>
    </div>
  );
}

function ChoixParcelle({ etape, onFait }) {
  const { donnees: parcelles } = useApi("/parcelles/", { statut: "ACTIVE", page_size: 300 });
  const [choix, setChoix] = useState(etape.parcelle ? String(etape.parcelle) : "");
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  async function enregistrer(evenement) {
    evenement.preventDefault();
    setProbleme("");
    setEnCours(true);
    try {
      await api.modifier(`/etapes/${etape.id}/`, { parcelle: choix ? Number(choix) : null });
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  /* Chaque parcelle est jugée pour ce rang : assez grande, et libre du
     semis à la récolte prévus. Celles qui conviennent passent en tête. */
  const jugees = (parcelles?.results || [])
    .map((parcelle) => ({ parcelle, verdict: convenance(parcelle, etape) }))
    .sort((a, b) => (a.verdict.ok === b.verdict.ok ? 0 : a.verdict.ok ? -1 : 1));
  const conviennent = jugees.filter((j) => j.verdict.ok).length;
  const choisie = jugees.find((j) => String(j.parcelle.id) === choix);

  return (
    <form className="pile" style={{ gap: 16 }} onSubmit={enregistrer}>
      <p className="aide" style={{ margin: 0 }}>
        Il faut {nombre(etape.surface_ha, 2)} ha pour semer {kilos(etape.quantite_semee_kg)}
        {etape.date_semis_prevue && etape.date_recolte_prevue
          ? `, du ${jourCourt(etape.date_semis_prevue)} au ${jourCourt(etape.date_recolte_prevue)}` : ""}.
        {" "}<strong style={{ color: conviennent ? "var(--menthe)" : "var(--corail-clair)" }}>
          {conviennent
            ? `${conviennent} parcelle${conviennent > 1 ? "s conviennent" : " convient"}.`
            : "Aucune parcelle active ne convient : tracez-en une nouvelle depuis l'écran Parcelles."}
        </strong>
      </p>
      <label className="champ-libelle">
        <span>Parcelle</span>
        <select className="champ" value={choix} onChange={(e) => setChoix(e.target.value)}
                aria-label={`Parcelle du rang ${etape.rang}`}>
          <option value="">— aucune pour l'instant —</option>
          {jugees.map(({ parcelle, verdict }) => (
            <option key={parcelle.id} value={parcelle.id}>
              {verdict.ok ? "✓ " : "✗ "}{parcelle.code} — {parcelle.nom}
              {" "}({nombre(parcelle.surface_ha, 2)} ha) · {verdict.texte}
            </option>
          ))}
        </select>
        {choisie && !choisie.verdict.ok && (
          <span className="aide" style={{ color: "var(--ambre-clair)" }}>
            {choisie.parcelle.code} : {choisie.verdict.texte}. Vous pouvez la retenir quand
            même, mais le plan risque de ne pas tenir.
          </span>
        )}
      </label>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          <Icone.Enregistrer size={18} /> {enCours ? "Enregistrement…" : "Enregistrer"}
        </button>
      </div>
    </form>
  );
}

function jourCourt(valeur) {
  return new Date(valeur).toLocaleDateString("fr-FR");
}

/* Une parcelle convient-elle à ce rang ? */
function convenance(parcelle, etape) {
  if (Number(parcelle.surface_ha) < Number(etape.surface_ha)) {
    return { ok: false, texte: `trop petite, il faut ${nombre(etape.surface_ha, 2)} ha` };
  }
  const dispo = parcelle.disponibilite;
  if (!dispo) return { ok: true, texte: "libre" };
  if (dispo.code === "INDISPONIBLE") return { ok: false, texte: dispo.libelle };
  const debut = etape.date_semis_prevue ? new Date(etape.date_semis_prevue) : null;
  const fin = etape.date_recolte_prevue ? new Date(etape.date_recolte_prevue) : null;
  // Les occupations de ce même rang ne comptent pas : c'est lui qu'on place.
  const autres = (dispo.occupations || []).filter(
    (o) => !(o.plan === etape.plan && o.rang === etape.rang));
  const conflit = autres.find((o) => {
    if (o.en_culture || !o.debut) return !fin || !o.fin || new Date(o.fin) >= (debut || new Date());
    if (!debut || !fin) return !o.fin || new Date(o.fin) >= new Date();
    return new Date(o.debut) <= fin && (!o.fin || new Date(o.fin) >= debut);
  });
  if (conflit) {
    return { ok: false, texte: `prise par ${conflit.plan_numero || "un autre plan"}`
      + (conflit.fin ? ` jusqu'au ${jourCourt(conflit.fin)}` : "") };
  }
  return { ok: true, texte: debut ? "libre sur la période" : "libre" };
}

function FormulaireSemis({ etape, onFait }) {
  const { donnees: lots } = useApi("/lots/", { accession: etape.plan_accession, page_size: 200 });
  const [champs, setChamps] = useState({
    date: new Date().toISOString().slice(0, 10),
    quantite_kg: etape.quantite_semee_kg, lot_source: etape.lot_source || "",
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);
  /* Seuls les lots de la variété du plan, et jamais le stock commercial :
     ce qui est en vente ne repart pas au champ. */
  const disponibles = (lots?.results || [])
    .filter((lot) => lot.usage !== "COMMERCIAL" && Number(lot.quantite) > 0);

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    try {
      const corps = { date: champs.date, quantite_kg: champs.quantite_kg };
      if (champs.lot_source) corps.lot_source = Number(champs.lot_source);
      await api.creer(`/etapes/${etape.id}/semer/`, corps);
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form className="pile" style={{ gap: 16 }} onSubmit={envoyer}>
      <div className="pile" style={{ gap: 16 }}>
        <label className="champ-libelle">
          <span>Date du semis</span>
          <input className="champ" type="date" required value={champs.date}
                 onChange={(e) => setChamps({ ...champs, date: e.target.value })} />
        </label>
        <label className="champ-libelle">
          <span>Quantité semée (kg)</span>
          <input className="champ" type="number" min="0.01" step="0.01"
                 value={champs.quantite_kg}
                 onChange={(e) => setChamps({ ...champs, quantite_kg: e.target.value })} />
        </label>
        <label className="champ-libelle">
          <span>Lot qui fournit la semence</span>
          <select className="champ" value={champs.lot_source}
                  onChange={(e) => setChamps({ ...champs, lot_source: e.target.value })}>
            <option value="">Aucun — semence déjà sortie</option>
            {disponibles.map((lot) => (
              <option key={lot.id} value={lot.id}>
                {lot.accession_numero} · {lot.code} — {nombre(lot.quantite)}{" "}
                {lot.unite_libelle} ({lot.usage_libelle})
              </option>
            ))}
          </select>
        </label>
      </div>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          <Icone.Semer size={18} />
          {enCours ? "Enregistrement…" : `Confirmer le semis du rang ${etape.rang}`}
        </button>
      </div>
    </form>
  );
}

function FormulaireRecolte({ etape, onFait }) {
  const { donnees: emplacements } = useApi("/emplacements/", { page_size: 300 });
  const [champs, setChamps] = useState({
    date: new Date().toISOString().slice(0, 10), quantite_kg: "",
    emplacement: "", code_lot: "",
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    try {
      const corps = { date: champs.date, quantite_kg: champs.quantite_kg };
      if (champs.emplacement) corps.emplacement = Number(champs.emplacement);
      if (champs.code_lot) corps.code_lot = champs.code_lot;
      await api.creer(`/etapes/${etape.id}/recolter/`, corps);
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  const attendue = Number(etape.quantite_attendue_kg);
  const saisie = Number(champs.quantite_kg || 0);
  const ecart = saisie ? Math.round((saisie - attendue) / attendue * 100) : null;

  return (
    <form className="pile" style={{ gap: 16 }} onSubmit={envoyer}>
      <div className="pile" style={{ gap: 16 }}>
        <label className="champ-libelle">
          <span>Date de récolte</span>
          <input className="champ" type="date" required value={champs.date}
                 onChange={(e) => setChamps({ ...champs, date: e.target.value })} />
        </label>
        <label className="champ-libelle">
          <span>Quantité récoltée (kg)</span>
          <input className="champ" type="number" min="0" step="0.01" required
                 value={champs.quantite_kg}
                 onChange={(e) => setChamps({ ...champs, quantite_kg: e.target.value })} />
          {ecart != null && (
            <span style={{ fontSize: 12,
                   color: ecart < -10 ? "var(--corail)" : "var(--texte-faible)" }}>
              {ecart >= 0 ? "+" : ""}{ecart} % par rapport à l'attendu
            </span>
          )}
        </label>
        <label className="champ-libelle">
          <span>Emplacement de stockage</span>
          <select className="champ" value={champs.emplacement}
                  onChange={(e) => setChamps({ ...champs, emplacement: e.target.value })}>
            <option value="">Aucun — pas de lot créé</option>
            {(emplacements?.results || []).map((emplacement) => (
              <option key={emplacement.id} value={emplacement.id}>
                {emplacement.site_nom ? `${emplacement.site_nom} · ` : ""}
                {emplacement.chemin || emplacement.code}
              </option>
            ))}
          </select>
        </label>
        <label className="champ-libelle">
          <span>Code du lot</span>
          <input className="champ" placeholder="laissé vide : code automatique"
                 value={champs.code_lot}
                 onChange={(e) => setChamps({ ...champs, code_lot: e.target.value })} />
        </label>
      </div>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          <Icone.Recolter size={18} />
          {enCours ? "Enregistrement…" : `Confirmer la récolte du rang ${etape.rang}`}
        </button>
      </div>
    </form>
  );
}
