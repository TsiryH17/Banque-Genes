import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import CarteParcelles from "./CarteParcelles.jsx";
import ChoixZone from "./ChoixZone.jsx";
import { centre, hectares } from "./geometrie.js";
import { nombre } from "./nombres.js";
import Pointage from "./Pointage.jsx";
import { EnTetePage, MenuActions, Onglets, Puces, Tiroir, Vide, useVue }
  from "../../composants/Page.jsx";
import * as Icone from "../../composants/Icones.jsx";
import "./semences.css";
import { useApercu } from "../../composants/Page.jsx";
import { decrireParcelle } from "../../composants/apercus.jsx";

/* Parcelles et suivi de terrain.

   La question à laquelle cet écran répond : cultive-t-on là où c'est
   déclaré ? Elle se tranche en comparant la position relevée par le
   téléphone de l'agent, sur place, au contour ou au point de la parcelle. */

export default function Parcelles() {
  const { id } = useParams();
  return id ? <Parcelle id={id} /> : <Liste />;
}

function Liste() {
  const { peut } = useAuth();
  const [filtre, setFiltre] = useState("");
  const [formulaire, setFormulaire] = useState(false);
  const [vue, setVue] = useVue("liste");
  const apercu = useApercu({ decrire: decrireParcelle, libelle: "Voir la parcelle" });
  const parametres = { statut: "ACTIVE" };
  if (filtre === "suspectes") parametres.suspectes = 1;
  if (filtre === "sans_position") parametres.sans_position = 1;
  if (filtre === "disponibles") parametres.disponibles = 1;

  const { donnees, chargement, erreur, recharger } = useApi("/parcelles/", parametres);
  const { donnees: carte, recharger: rechargerCarte } = useApi("/parcelles/carte/");

  /* Tracé : une demande part du bouton d'en-tête, du bouton de la carte, ou
     de la fiche d'une parcelle (« ?tracer=<id> »). Le terrain tracé devient
     une nouvelle parcelle, ou le contour d'une parcelle existante. */
  const [recherche, setRecherche] = useSearchParams();
  const idATracer = recherche.get("tracer");
  const { donnees: parcelleATracer } = useApi(idATracer ? `/parcelles/${idATracer}/` : null);
  const [demandeTrace, setDemandeTrace] = useState(null);
  const [terrainTrace, setTerrainTrace] = useState(null);
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!parcelleATracer) return;
    setDemandeTrace({ cible: {
      id: parcelleATracer.id, code: parcelleATracer.code,
      latitude: parcelleATracer.point?.latitude, longitude: parcelleATracer.point?.longitude,
    } });
  }, [parcelleATracer]);

  function oublierDemande() {
    setDemandeTrace(null);
    if (idATracer) {
      const suite = new URLSearchParams(recherche);
      suite.delete("tracer");
      setRecherche(suite, { replace: true });
    }
  }

  async function traceFini({ contour, cible, surface_ha: surface }) {
    oublierDemande();
    setMessage("");
    if (!cible) {
      setTerrainTrace({ contour, surface });
      return;
    }
    try {
      const parcelle = await api.modifier(`/parcelles/${cible.id}/`, { contour });
      const declaree = Number(parcelle?.surface_ha || 0);
      const rapport = declaree ? surface / declaree : 1;
      setMessage(`Contour de ${cible.code} enregistré : ${hectares(surface)} tracés`
        + (declaree ? `, ${hectares(declaree)} déclarés au contrat.` : ".")
        // Un tracé qui fait le double ou la moitié du contrat est presque
        // toujours un tracé à reprendre — ou un contrat à corriger.
        + (rapport > 1.5 || rapport < 0.67
          ? " L'écart est important : vérifiez le tracé, ou la surface du contrat." : ""));
      recharger(); rechargerCarte();
    } catch (erreur) {
      setMessage(`Le contour n'a pas pu être enregistré : ${erreur.message}`);
    }
  }
  /* Tous les relevés situés, pas seulement les égarés : le curseur de temps
     de la carte montre le rythme des passages, et une parcelle jamais
     visitée ne se voit que si les visites normales sont là aussi. */
  const { donnees: passages } = useApi("/releves/",
    { ordering: "date", page_size: 500 });
  /* Le bandeau d'alerte compte les relevés égarés sur l'ensemble, pas sur la
     page ramenée pour la carte : un vingt-et-unième écart ne doit pas
     disparaître du compte parce que la carte s'arrête à vingt. */
  const { donnees: horsParcelle } = useApi("/releves/",
    { hors_parcelle: true, page_size: 1 });
  /* Les régions du BD100 servent de fond : elles situent les parcelles les
     unes par rapport aux autres sans dépendre d'une liaison Internet. */
  const { donnees: limites } = useApi("/zones/carte/", { niveau: "REGION" });

  /* Liste et carte répondent à deux questions différentes — « laquelle
     ouvrir ? » et « où sont-elles ? ». Empilées, elles faisaient un écran de
     1 400 px où il fallait franchir la carte pour atteindre le tableau. */
  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <EnTetePage
        titre="Parcelles"
        description={donnees
          ? `${donnees.count} parcelle${donnees.count > 1 ? "s" : ""} active${donnees.count > 1 ? "s" : ""}`
            + (carte?.sans_position > 0 ? `, dont ${carte.sans_position} sans coordonnées.` : ".")
          : "Chargement…"}
        actions={peut("gererSemences") && (
          <>
            {/* Tracer est le chemin principal : le dessin donne d'un coup la
                forme, la surface, la position et la commune. La saisie à la
                main reste possible pour un terrain qu'on ne voit pas sur
                l'image. */}
            <button type="button" className="bouton"
                    onClick={() => { setVue("carte"); setDemandeTrace({ cible: null, n: Date.now() }); }}>
              <Icone.Tracer size={18} /> Tracer un terrain
            </button>
            <MenuActions actions={[
              { libelle: "Ajouter sans tracé (coordonnées)", Icone: Icone.Ajouter,
                onClick: () => setFormulaire(true) },
            ]} />
          </>
        )}
      />

      {message && (
        <div className={message.startsWith("Le contour n'a pas") ? "bandeau-alerte" : "bandeau-alerte bandeau-succes"}>
          <Icone.Terminer size={20} />
          <span>{message}</span>
          <button type="button" className="bouton bouton-discret" onClick={() => setMessage("")}>
            <Icone.Fermer size={16} />
          </button>
        </div>
      )}

      <Tiroir ouvert={Boolean(terrainTrace)} onFermer={() => setTerrainTrace(null)} largeur={620}
              titre="Nouveau terrain"
              description={terrainTrace && `${hectares(terrainTrace.surface)} tracés sur la carte.
                           La surface, la position et la commune se déduisent du tracé.`}>
        {terrainTrace && (
          <NouvelleParcelle contour={terrainTrace.contour} surfaceTracee={terrainTrace.surface}
                            onFait={(code) => {
                              setTerrainTrace(null);
                              setMessage(`Parcelle ${code} créée depuis le tracé.`);
                              recharger(); rechargerCarte();
                            }} />
        )}
      </Tiroir>

      <Tiroir ouvert={formulaire} onFermer={() => setFormulaire(false)} largeur={620}
              titre="Nouvelle parcelle"
              description="Le terrain d'un multiplicateur. Sa position sert ensuite à
                           contrôler chaque passage sur le terrain.">
        <NouvelleParcelle onFait={() => { setFormulaire(false); recharger(); }} />
      </Tiroir>

      {horsParcelle?.count > 0 && filtre !== "suspectes" && (
        <div className="bandeau-alerte">
          <Icone.Alerte size={20} />
          <span>
            <strong>{horsParcelle.count} relevé{horsParcelle.count > 1 ? "s" : ""} hors de la parcelle déclarée.</strong>{" "}
            La culture est peut-être ailleurs : à vérifier avant la récolte.
          </span>
          <button type="button" className="bouton bouton-discret"
                  onClick={() => { setVue("liste"); setFiltre("suspectes"); }}>
            Voir {horsParcelle.count > 1 ? "lesquelles" : "laquelle"}
          </button>
        </div>
      )}

      <Onglets actif={vue} onChange={setVue} libelle="Vues des parcelles" onglets={[
        { cle: "liste", libelle: "Liste", Icone: Icone.Menu, compte: donnees?.count },
        { cle: "carte", libelle: "Carte", Icone: Icone.Parcelle },
      ]} />

      {vue === "carte" && (
        <CarteParcelles parcelles={carte?.parcelles || []}
                        releves={passages?.results || []}
                        zones={limites?.zones || []}
                        peutTracer={peut("gererSemences")}
                        /* Transmise une fois les parcelles chargées : le tracé
                           part alors de leur centre, et le cadrage d'ouverture
                           ne vient plus le déplacer. */
                        tracerPour={carte ? demandeTrace : null}
                        onTrace={traceFini}
                        onTraceAnnule={oublierDemande} />
      )}

      {vue === "liste" && (
      <>
      <Puces valeur={filtre} onChange={setFiltre} libelle="Filtrer les parcelles"
             options={[["", "Toutes"], ["suspectes", "Relevé hors contour"],
                       ["sans_position", "Sans coordonnées"],
                       ["disponibles", "Disponibles maintenant"]]} />

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
          <table className="tableau" style={{ minWidth: 740 }}>
            <thead>
              <tr>
                <th>Parcelle</th>
                <th>Découpage et exploitant</th>
                <th style={{ textAlign: "right" }}>Surface</th>
                <th>Position connue</th>
                <th>Disponibilité</th>
                <th>Dernier passage</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((parcelle, i, liste) => (
                <tr key={parcelle.id} {...apercu.ligne(parcelle, i, liste)}>
                  <td>
                    <span className="code" style={{ fontWeight: 600 }}>
                      {parcelle.code}
                    </span>
                    <div style={{ fontSize: 13 }}>{parcelle.nom}</div>
                  </td>
                  <td style={{ fontSize: 13 }}>
                    {parcelle.zone_chemin ? (
                      <span>
                        {parcelle.commune || parcelle.zone_chemin.split(" · ")[0]}
                        {parcelle.coherente_avec_zone === false && (
                          <span style={{ color: "var(--corail)", fontWeight: 600 }}>
                            {" "}— position contredit la zone
                          </span>
                        )}
                      </span>
                    ) : (
                      <span style={{ color: "var(--texte-faible)" }}>
                        {parcelle.commune || "hors découpage"}
                      </span>
                    )}
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      {parcelle.multiplicateur_nom || "exploitant non renseigné"}
                    </div>
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    {nombre(parcelle.surface_ha, 4)} ha
                  </td>
                  <td>
                    {parcelle.contour?.length >= 3 ? (
                      <span className="pastille pastille-menthe">Contour relevé</span>
                    ) : parcelle.localisee ? (
                      <span className="pastille pastille-ambre">
                        Point ± {parcelle.rayon_tolerance_m} m
                      </span>
                    ) : (
                      <span className="pastille pastille-corail">Aucune</span>
                    )}
                  </td>
                  <td><Disponibilite valeur={parcelle.disponibilite} /></td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {parcelle.dernier_releve ? (
                      <span className="pile" style={{ gap: 1 }}>
                        <span>{new Date(parcelle.dernier_releve.date)
                                 .toLocaleDateString("fr-FR")}</span>
                        <span style={{ fontSize: 12,
                               color: parcelle.dernier_releve.hors_parcelle
                                 ? "var(--corail)" : "var(--texte-faible)" }}>
                          {parcelle.dernier_releve.hors_parcelle
                            ? `hors parcelle · ${nombre(parcelle.dernier_releve.distance_m, 0)} m`
                            : parcelle.dernier_releve.stade}
                        </span>
                      </span>
                    ) : (
                      <span style={{ color: "var(--texte-faible)" }}>jamais</span>
                    )}
                  </td>
                  <td style={{ textAlign: "right" }}>
                    <Link to={`/admin/semences/parcelles/${parcelle.id}`}
                          className="bouton bouton-secondaire"
                          style={{ height: 34, fontSize: 13 }}>
                      Ouvrir <Icone.Ouvrir size={15} />
                    </Link>
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={7} style={{ color: "var(--texte-faible)" }}>
                  Aucune parcelle pour ce filtre.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      </>
      )}
    </div>
  );
}

function Parcelle({ id }) {
  const { peut } = useAuth();
  const [pointage, setPointage] = useState(false);
  const { donnees: parcelle, chargement, erreur, recharger } = useApi(`/parcelles/${id}/`);
  const { donnees: releves, recharger: rechargerReleves } =
    useApi("/releves/", { parcelle: id, ordering: "-date" });

  if (chargement) return <p className="chargement">Chargement…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;
  if (!parcelle) return null;

  return (
    <div className="pile" style={{ gap: 20 }}>
      <EnTetePage
        retour={{ vers: "/admin/semences/parcelles", libelle: "Toutes les parcelles" }}
        titre={<><span className="code">{parcelle.code}</span> — {parcelle.nom}</>}
        statut={<Disponibilite valeur={parcelle.disponibilite} />}
        description={[
          [parcelle.fokontany, parcelle.commune, parcelle.district, parcelle.region]
            .filter(Boolean).join(" · ") || "lieu non renseigné",
          parcelle.multiplicateur_nom,
        ].filter(Boolean).join(" — ")}
        actions={peut("gererSemences") && (
          <>
            <button type="button" className="bouton" onClick={() => setPointage(true)}>
              <Icone.Position size={18} /> Enregistrer un passage
            </button>
            <MenuActions actions={[
              { libelle: parcelle.contour?.length >= 3 ? "Retracer le contour sur la carte"
                                                       : "Tracer le contour sur la carte",
                Icone: Icone.Tracer,
                vers: `/admin/semences/parcelles?vue=carte&tracer=${parcelle.id}` },
              { libelle: "Signaler un incident", Icone: Icone.Signaler,
                vers: `/admin/semences/incidents?parcelle=${parcelle.id}&nouveau=1` },
              { libelle: "Voir sur la carte", Icone: Icone.Parcelle,
                vers: "/admin/semences/parcelles?vue=carte" },
            ]} />
          </>
        )}
      />

      {!parcelle.localisee && (
        <div className="bandeau-alerte">
          <Icone.Alerte size={20} />
          <span>
            <strong>Parcelle sans coordonnées.</strong> Aucun contrôle de localisation
            n'est possible : enregistrez un passage sur place, la position du téléphone
            servira de repère.
          </span>
        </div>
      )}

      <div className="semences-chiffres">
        <Mesure valeur={`${nombre(parcelle.surface_ha, 4)} ha`} legende="surface déclarée" />
        <Mesure valeur={parcelle.etapes_en_cours} legende="cultures en place" />
        <Mesure valeur={releves?.count ?? "—"} legende="passages enregistrés" />
        <Mesure valeur={parcelle.releves_hors_parcelle}
                legende="relevés hors parcelle"
                alerte={parcelle.releves_hors_parcelle > 0} />
      </div>

      <Tiroir ouvert={pointage} onFermer={() => setPointage(false)} largeur={560}
              titre="Enregistrer un passage"
              description={`${parcelle.code} — ${parcelle.nom}`}>
        <Pointage parcelle={parcelle} sansCadre
                  onFait={() => { recharger(); rechargerReleves(); }} />
      </Tiroir>

      <section className="pile" style={{ gap: 12 }}>
        <h2>Passages sur le terrain</h2>
        {releves?.results?.length > 0 ? (
          <div className="pile" style={{ gap: 8 }}>
            {releves.results.map((releve) => (
              <div key={releve.id} className="panneau pile" style={{ gap: 8,
                   borderLeft: releve.hors_parcelle ? "4px solid var(--corail)"
                     : "4px solid var(--menthe)" }}>
                <div className="ligne" style={{ justifyContent: "space-between",
                                                flexWrap: "wrap", gap: 10 }}>
                  <strong>
                    {new Date(releve.date).toLocaleString("fr-FR", {
                      dateStyle: "medium", timeStyle: "short" })}
                    {" · "}{releve.stade_libelle}
                  </strong>
                  <span className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                    {releve.hors_parcelle ? (
                      <span className="pastille pastille-corail">
                        Hors parcelle · {nombre(releve.distance_parcelle_m, 0)} m
                      </span>
                    ) : (
                      <span className="pastille pastille-menthe">
                        Sur place{releve.distance_parcelle_m != null
                          && ` · ${nombre(releve.distance_parcelle_m, 0)} m du repère`}
                      </span>
                    )}
                    {releve.agent_nom && (
                      <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                        {releve.agent_nom}
                      </span>
                    )}
                  </span>
                </div>
                {releve.observations && (
                  <p style={{ margin: 0, color: "var(--texte-doux)", lineHeight: 1.5 }}>
                    {releve.observations}
                  </p>
                )}
                <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
                  {Number(releve.latitude).toFixed(5)}, {Number(releve.longitude).toFixed(5)}
                  {releve.precision_m != null && ` · précision ${releve.precision_m} m`}
                  {releve.plan_numero && ` · ${releve.plan_numero}`}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <Vide Icone={Icone.Position} titre="Aucun passage enregistré"
                texte="Le premier passage sur place donnera aussi sa position à la parcelle." />
        )}
      </section>
    </div>
  );
}

/* Peut-on semer sur cette parcelle maintenant ? Une pastille et une date. */
const TONS_DISPO = {
  LIBRE: "pastille-menthe", RESERVEE: "pastille-ambre",
  OCCUPEE: "pastille-violet", INDISPONIBLE: "pastille-neutre",
};
function Disponibilite({ valeur }) {
  if (!valeur) return null;
  const date = valeur.jusqu_au || valeur.a_partir_du;
  const court = {
    LIBRE: "Libre",
    RESERVEE: `Libre jusqu'au ${new Date(valeur.a_partir_du).toLocaleDateString("fr-FR")}`,
    OCCUPEE: date ? `Occupée jusqu'au ${new Date(date).toLocaleDateString("fr-FR")}` : "Occupée",
    INDISPONIBLE: valeur.libelle.charAt(0).toUpperCase() + valeur.libelle.slice(1),
  }[valeur.code];
  return <span className={`pastille ${TONS_DISPO[valeur.code]}`} title={valeur.libelle}>{court}</span>;
}

function Mesure({ valeur, legende, alerte = false }) {
  return (
    <div className="semences-chiffre">
      <span className="semences-chiffre-valeur"
            style={alerte && valeur > 0 ? { color: "var(--corail)" } : undefined}>
        {valeur ?? "—"}
      </span>
      <span className="semences-chiffre-legende">{legende}</span>
    </div>
  );
}

/* Formulaire d'une parcelle.

   Avec un tracé (`contour`), il ne demande que ce que le dessin ne dit pas :
   un code, un nom, l'exploitant. La surface est pré-remplie depuis le tracé
   et reste modifiable — c'est la surface du contrat qui fait foi si elle
   diffère. La commune est trouvée dans le découpage BD100 à partir du
   centre du tracé.

   Sans tracé, on saisit la surface et une position, à la main ou depuis le
   GPS du téléphone, sur place. */
function NouvelleParcelle({ onFait, contour = null, surfaceTracee = null }) {
  const { donnees: partenaires } = useApi("/partenaires/", { type: "PRODUCTEUR", page_size: 200 });
  const { donnees: sites } = useApi("/sites/", { page_size: 200 });
  const milieu = contour ? centre(contour) : null;
  const { donnees: detectee } = useApi(milieu ? "/zones/contenant/" : null,
    milieu ? { latitude: milieu[0].toFixed(6), longitude: milieu[1].toFixed(6) } : undefined);
  const [autreZone, setAutreZone] = useState(false);
  const [champs, setChamps] = useState({
    code: "", nom: "",
    surface_ha: surfaceTracee ? Number(surfaceTracee).toFixed(4) : "",
    zone: "", latitude: "", longitude: "",
    rayon_tolerance_m: "300", multiplicateur: "", site: "", remarques: "",
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  function changer(nom, valeur) {
    setChamps((actuels) => ({ ...actuels, [nom]: valeur }));
  }

  function relever() {
    if (!navigator.geolocation) {
      setProbleme("Ce navigateur ne donne pas la position.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        changer("latitude", position.coords.latitude.toFixed(5));
        changer("longitude", position.coords.longitude.toFixed(5));
      },
      () => setProbleme("Position refusée ou indisponible. Saisissez-la à la main."),
      { enableHighAccuracy: true, timeout: 15000 });
  }

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    const corps = Object.fromEntries(
      Object.entries(champs).filter(([, valeur]) => valeur !== ""));
    if (contour) {
      corps.contour = contour;
      delete corps.latitude;
      delete corps.longitude;
      // Zone : celle choisie à la main, sinon le serveur la déduit du tracé.
      if (!autreZone) delete corps.zone;
    }
    try {
      await api.creer("/parcelles/", corps);
      onFait(champs.code);
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  const ecart = contour && champs.surface_ha && surfaceTracee
    ? Math.abs(Number(champs.surface_ha) - surfaceTracee) / surfaceTracee : 0;

  return (
    <form className="pile" style={{ gap: 16 }} onSubmit={envoyer}>
      <div className="grille-formulaire">
        <label className="champ-libelle">
          <span>Code *</span>
          <input className="champ" required value={champs.code} placeholder="P-006"
                 onChange={(e) => changer("code", e.target.value)} />
        </label>
        <label className="champ-libelle">
          <span>Nom *</span>
          <input className="champ" required value={champs.nom} placeholder="Bas-fond nord"
                 onChange={(e) => changer("nom", e.target.value)} />
        </label>
        <label className="champ-libelle">
          <span>Surface (ha) {contour ? "" : "*"}</span>
          <input className="champ" type="number" min="0.0001" step="0.0001"
                 required={!contour} value={champs.surface_ha}
                 onChange={(e) => changer("surface_ha", e.target.value)} />
          {contour && (
            <span className="aide" style={ecart > 0.15 ? { color: "var(--ambre-clair)" } : undefined}>
              {hectares(surfaceTracee)} d'après le tracé.
              {ecart > 0.15 && " La surface saisie s'en écarte de plus de 15 % : c'est elle qui fera foi."}
              {surfaceTracee > 100 && " Plus de 100 ha : un champ de multiplication en fait rarement autant, vérifiez le tracé."}
            </span>
          )}
        </label>
        <label className="champ-libelle">
          <span>Exploitant</span>
          <select className="champ" value={champs.multiplicateur}
                  onChange={(e) => changer("multiplicateur", e.target.value)}>
            <option value="">—</option>
            {(partenaires?.results || []).map((partenaire) => (
              <option key={partenaire.id} value={partenaire.id}>{partenaire.nom}</option>
            ))}
          </select>
        </label>
        <label className="champ-libelle">
          <span>Station rattachée</span>
          <select className="champ" value={champs.site}
                  onChange={(e) => changer("site", e.target.value)}>
            <option value="">—</option>
            {(sites?.results || []).map((site) => (
              <option key={site.id} value={site.id}>{site.nom}</option>
            ))}
          </select>
        </label>
        {!contour && (
          <>
            <label className="champ-libelle">
              <span>Latitude</span>
              <input className="champ" value={champs.latitude} placeholder="-19.86590"
                     onChange={(e) => changer("latitude", e.target.value)} />
            </label>
            <label className="champ-libelle">
              <span>Longitude</span>
              <input className="champ" value={champs.longitude} placeholder="47.03330"
                     onChange={(e) => changer("longitude", e.target.value)} />
            </label>
            <label className="champ-libelle">
              <span>Tolérance (m)</span>
              <input className="champ" type="number" min="50" step="10"
                     value={champs.rayon_tolerance_m}
                     onChange={(e) => changer("rayon_tolerance_m", e.target.value)} />
              <span className="aide">
                Un GPS de téléphone se trompe de 5 à 20 m : sous 50 m, on produit
                de fausses alertes.
              </span>
            </label>
          </>
        )}
      </div>

      <div className="champ-libelle">
        <span>Découpage administratif (BD100)</span>
        {contour && !autreZone ? (
          <div className="zone-detectee">
            <Icone.Position size={18} />
            <span>
              {detectee === undefined || detectee === null ? "Recherche de la commune…"
                : detectee.zone ? detectee.zone.chemin
                : "Ce tracé ne tombe dans aucune zone du découpage importé."}
            </span>
            <button type="button" className="bouton bouton-discret"
                    onClick={() => setAutreZone(true)}>Choisir une autre zone</button>
          </div>
        ) : (
          <ChoixZone valeur={champs.zone} onChange={(id) => changer("zone", id || "")} />
        )}
      </div>

      {!contour && (
        <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
          <button type="button" className="bouton bouton-secondaire" onClick={relever}>
            <Icone.Viser size={18} /> Prendre ma position
          </button>
          <span className="aide" style={{ margin: 0 }}>
            À utiliser depuis la parcelle elle-même.
          </span>
        </div>
      )}
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          <Icone.Enregistrer size={18} /> {enCours ? "Enregistrement…" : "Enregistrer la parcelle"}
        </button>
      </div>
    </form>
  );
}
