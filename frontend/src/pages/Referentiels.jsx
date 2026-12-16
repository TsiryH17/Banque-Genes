import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import { useApi } from "../composants/useApi.js";
import { Modale, aplatir } from "./FormulaireAccession.jsx";
import * as Icone from "../composants/Icones.jsx";
import { Onglets, useApercu } from "../composants/Page.jsx";
import { decrireReferentiel } from "../composants/apercus.jsx";

const DOMAINES = [
  ["VEGETAL", "Végétal — cultures"], ["FORESTIER", "Forestier"],
  ["ANIMAL", "Animal — élevage"], ["AQUACOLE", "Aquacole"],
];

/* La filière décide du chemin que suit une espèce : les rangs de
   multiplication, ou la vente directe sur stock. C'est le seul réglage à
   poser à la main sur une base existante — cacao, vanille, café, girofle,
   poivre — puisque tout démarre en « semence ». */
const FILIERES = [
  ["SEMENCE", "Semence multipliée — pré-base, base, certifiée"],
  ["RENTE", "Culture de rente — vendue sur stock"],
];

const CONSERVATIONS = [
  ["CHAMBRE_FROIDE", "Chambre froide"], ["CONGELATEUR", "Congélateur"],
  ["CHAMP", "Collection au champ"], ["IN_VITRO", "In vitro"],
  ["CRYO", "Cryoconservation"], ["VIVANT", "Animaux vivants"], ["AUTRE", "Autre"],
];

/* Les quatre référentiels qui alimentent toute la plateforme. */
const ONGLETS = [
  { cle: "taxons", titre: "Taxons", chemin: "/taxons/", role: "declarerTaxon" },
  { cle: "sites", titre: "Sites", chemin: "/sites/", role: "administrer" },
  { cle: "emplacements", titre: "Emplacements", chemin: "/emplacements/", role: "administrer" },
  { cle: "partenaires", titre: "Partenaires", chemin: "/partenaires/", role: "declarerTaxon" },
  { cle: "descripteurs", titre: "Descripteurs", chemin: "/descripteurs/", role: "administrer" },
];

export default function Referentiels() {
  const [onglet, setOnglet] = useState(ONGLETS[0]);
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [creation, setCreation] = useState(false);
  const { utilisateur } = useAuth();

  const { donnees, chargement, erreur, recharger } =
    useApi(onglet.chemin, { search: recherche, page_size: 100 });

  const role = utilisateur?.role;
  const peutEcrire = role === "ADMIN"
    || (onglet.role === "administrer" ? role === "DIRECTION"
        : ["CURATEUR", "DIRECTION", "COMMERCIAL"].includes(role));

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Référentiels</h1>
        <span className="etiquette">
          Les listes partagées par toute la plateforme
        </span>
      </div>

      <Onglets libelle="Référentiels" actif={onglet.cle}
               onglets={ONGLETS.map((item) => ({ cle: item.cle, libelle: item.titre }))}
               onChange={(cle) => {
                 setOnglet(ONGLETS.find((item) => item.cle === cle));
                 setSaisie(""); setRecherche("");
               }} />

      <form className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}
        onSubmit={(e) => { e.preventDefault(); setRecherche(saisie); }}>
        <input type="search" className="champ" style={{ flex: "1 1 260px", width: "auto" }}
          placeholder={`Rechercher dans les ${onglet.titre.toLowerCase()}…`}
          aria-label="Rechercher" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        <button type="submit" className="bouton bouton-secondaire"><Icone.Loupe size={18} /> Rechercher</button>
        {peutEcrire && (
          <button type="button" className="bouton" onClick={() => setCreation(true)}>
            <Icone.Ajouter size={18} /> Ajouter
          </button>
        )}
      </form>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <span className="etiquette" style={{ padding: "8px 12px", display: "block" }}>
            {donnees.count} enregistrement(s)
          </span>
          <Tableau onglet={onglet.cle} lignes={donnees.results}
                   peutEcrire={peutEcrire} onFait={recharger} />
        </div>
      )}

      {creation && (
        <FormulaireReferentiel onglet={onglet} onFermer={() => setCreation(false)}
          onCree={() => { setCreation(false); recharger(); }} />
      )}
    </div>
  );
}

function Tableau({ onglet, lignes, peutEcrire = false, onFait }) {
  const apercu = useApercu({ libelle: "Voir la fiche",
    decrire: (ligne) => decrireReferentiel(ligne, colonnes,
      ONGLETS.find((o) => o.cle === onglet)?.titre) });
  const colonnes = {
    taxons: [["nom_scientifique", "Nom scientifique"], ["nom_commun", "Nom commun"],
             ["nom_malgache", "Nom malgache"], ["culture", "Culture"],
             ["domaine", "Domaine"], ["filiere", "Filière"],
             ["seuil_germination", "Seuil (%)"]],
    sites: [["code", "Code"], ["nom", "Nom"], ["region", "Région"],
            ["commune", "Commune"], ["point_de_retrait", "Point de retrait"]],
    emplacements: [["chemin", "Chemin"], ["site_nom", "Site"],
                   ["libelle", "Libellé"], ["type_conservation", "Conservation"]],
    partenaires: [["nom", "Nom"], ["type", "Type"], ["pays", "Pays"],
                  ["code_wiews", "Code WIEWS"], ["contact", "Contact"]],
    descripteurs: [["code", "Code"], ["libelle", "Libellé"], ["domaine", "Domaine"],
                   ["culture", "Culture"], ["type_valeur", "Type"], ["unite", "Unité"]],
  }[onglet];

  return (
    <>
    {apercu.panneau}
    <table className="tableau">
      <thead>
        <tr>{colonnes.map(([cle, titre]) => <th key={cle}>{titre}</th>)}</tr>
      </thead>
      <tbody>
        {lignes.map((ligne, i, liste) => (
          <tr key={ligne.id} {...apercu.ligne(ligne, i, liste)}>
            {colonnes.map(([cle]) => (
              <td key={cle} style={cle.includes("nom_scientifique")
                    ? { fontStyle: "italic" } : undefined}>
                {/* La filière se change sur place. C'est le seul réglage qu'on
                    doit pouvoir reprendre sur une espèce déjà enregistrée :
                    une base existante démarre entièrement en « semence », et
                    le cacao comme la vanille sont à rebasculer une fois. */}
                {cle === "filiere" && onglet === "taxons"
                  ? <ChoixFiliere taxon={ligne} peutEcrire={peutEcrire} onFait={onFait} />
                  : afficher(ligne[cle])}
              </td>
            ))}
          </tr>
        ))}
        {lignes.length === 0 && (
          <tr><td colSpan={colonnes.length}
            style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
            Rien à afficher.
          </td></tr>
        )}
      </tbody>
    </table>
    </>
  );
}

function afficher(valeur) {
  if (valeur === true) return "Oui";
  if (valeur === false) return "Non";
  if (valeur === null || valeur === undefined || valeur === "") {
    return <span style={{ color: "var(--texte-discret)" }}>—</span>;
  }
  return String(valeur);
}

function ChoixFiliere({ taxon, peutEcrire, onFait }) {
  const [enCours, setEnCours] = useState(false);
  const [probleme, setProbleme] = useState("");

  if (!peutEcrire) {
    return (
      <span className={`pastille ${taxon.filiere === "RENTE" ? "pastille-ambre"
                                                             : "pastille-neutre"}`}>
        {taxon.filiere === "RENTE" ? "Rente" : "Semence"}
      </span>
    );
  }

  async function changer(valeur) {
    setEnCours(true);
    setProbleme("");
    try {
      await api.modifier(`/taxons/${taxon.id}/`, { filiere: valeur });
      onFait?.();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <div className="pile" style={{ gap: 3 }}>
      <select className="champ" style={{ height: 34, width: "auto", minWidth: 120 }}
              value={taxon.filiere || "SEMENCE"} disabled={enCours}
              aria-label={`Filière de ${taxon.nom_commun}`}
              onChange={(e) => changer(e.target.value)}>
        <option value="SEMENCE">Semence</option>
        <option value="RENTE">Rente</option>
      </select>
      {probleme && (
        <span style={{ fontSize: 12, color: "var(--corail)" }}>{probleme}</span>
      )}
    </div>
  );
}

function FormulaireReferentiel({ onglet, onFermer, onCree }) {
  const [valeurs, setValeurs] = useState(() => ({
    taxons: { genre: "", espece: "", sous_taxon: "", nom_commun: "", nom_malgache: "",
              culture: "", domaine: "VEGETAL", filiere: "SEMENCE",
              seuil_germination: "" },
    sites: { code: "", nom: "", region: "", commune: "", point_de_retrait: false },
    emplacements: { site: "", code: "", libelle: "", type_conservation: "CHAMBRE_FROIDE" },
    partenaires: { nom: "", type: "INSTITUTION", pays: "Madagascar", contact: "", code_wiews: "" },
    descripteurs: { code: "", libelle: "", domaine: "VEGETAL", culture: "",
                    type_valeur: "TEXTE", unite: "" },
  }[onglet.cle]));
  const { donnees: sites } = useApi(onglet.cle === "emplacements" ? "/sites/" : null,
                                    { page_size: 200 });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  function changer(champ, valeur) {
    setValeurs((actuel) => ({ ...actuel, [champ]: valeur }));
  }

  async function creer(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    const corps = { ...valeurs };
    if (corps.seuil_germination === "") corps.seuil_germination = null;
    try {
      await api.creer(onglet.chemin, corps);
      onCree();
    } catch (probleme) {
      setErreur((aplatir(probleme.details) || [probleme.message]).join(" "));
      setEnvoi(false);
    }
  }

  const champs = {
    taxons: [
      ["genre", "Genre", "text", true], ["espece", "Espèce", "text", false],
      ["sous_taxon", "Sous-taxon", "text", false],
      ["nom_commun", "Nom commun", "text", true],
      ["nom_malgache", "Nom malgache", "text", false],
      ["culture", "Culture", "text", false],
      ["seuil_germination", "Seuil de germination (%)", "number", false],
    ],
    sites: [
      ["code", "Code", "text", true], ["nom", "Nom", "text", true],
      ["region", "Région", "text", false], ["commune", "Commune", "text", false],
    ],
    emplacements: [
      ["code", "Code", "text", true], ["libelle", "Libellé", "text", false],
    ],
    partenaires: [
      ["nom", "Nom", "text", true], ["pays", "Pays", "text", false],
      ["contact", "Contact", "text", false], ["code_wiews", "Code WIEWS", "text", false],
    ],
    descripteurs: [
      ["code", "Code", "text", true], ["libelle", "Libellé", "text", true],
      ["culture", "Culture", "text", false], ["unite", "Unité", "text", false],
    ],
  }[onglet.cle];

  return (
    <Modale titre={`Nouveau — ${onglet.titre.toLowerCase()}`} onFermer={onFermer}
      onValider={creer} erreur={erreur} envoi={envoi}>
      {champs.map(([cle, libelle, type, requis]) => (
        <div key={cle} className="pile" style={{ gap: 6 }}>
          <label htmlFor={cle} style={{ fontSize: 14, fontWeight: 600 }}>
            {libelle}{requis && " *"}
          </label>
          <input id={cle} type={type} className="champ" required={requis}
            value={valeurs[cle] ?? ""} onChange={(e) => changer(cle, e.target.value)} />
        </div>
      ))}

      {onglet.cle === "taxons" && (
        <>
          <Choix id="dom" libelle="Domaine" options={DOMAINES} valeur={valeurs.domaine}
            onChange={(v) => changer("domaine", v)} />
          <Choix id="fil" libelle="Filière" options={FILIERES} valeur={valeurs.filiere}
            onChange={(v) => changer("filiere", v)} />
        </>
      )}
      {onglet.cle === "descripteurs" && (
        <>
          <Choix id="dom" libelle="Domaine" options={DOMAINES} valeur={valeurs.domaine}
            onChange={(v) => changer("domaine", v)} />
          <Choix id="type" libelle="Type de valeur" valeur={valeurs.type_valeur}
            options={[["TEXTE", "Texte"], ["NOMBRE", "Nombre"], ["LISTE", "Liste"],
                      ["BOOLEEN", "Oui / Non"], ["DATE", "Date"]]}
            onChange={(v) => changer("type_valeur", v)} />
        </>
      )}
      {onglet.cle === "partenaires" && (
        <Choix id="type" libelle="Type" valeur={valeurs.type}
          options={[["COLLECTEUR", "Collecteur"], ["DONNEUR", "Donneur"],
                    ["INSTITUTION", "Institution"], ["PRODUCTEUR", "Producteur"]]}
          onChange={(v) => changer("type", v)} />
      )}
      {onglet.cle === "emplacements" && (
        <>
          <Choix id="site" libelle="Site" valeur={String(valeurs.site)} requis
            options={(sites?.results || []).map((s) => [String(s.id), s.nom])}
            vide="Choisissez un site…" onChange={(v) => changer("site", v)} />
          <Choix id="cons" libelle="Type de conservation" options={CONSERVATIONS}
            valeur={valeurs.type_conservation}
            onChange={(v) => changer("type_conservation", v)} />
        </>
      )}
      {onglet.cle === "sites" && (
        <label className="ligne" style={{ gap: 10, cursor: "pointer", gridColumn: "span 2" }}>
          <input type="checkbox" checked={valeurs.point_de_retrait}
            onChange={(e) => changer("point_de_retrait", e.target.checked)}
            style={{ width: 20, height: 20, accentColor: "var(--ambre)" }} />
          <span style={{ fontSize: 14, fontWeight: 600 }}>
            Point de retrait des commandes de la boutique
          </span>
        </label>
      )}
    </Modale>
  );
}

function Choix({ id, libelle, options, valeur, onChange, requis, vide }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>
        {libelle}{requis && " *"}
      </label>
      <select id={id} className="champ" required={requis} value={valeur ?? ""}
        onChange={(e) => onChange(e.target.value)}>
        {vide && <option value="">{vide}</option>}
        {options.map(([code, texte]) => <option key={code} value={code}>{texte}</option>)}
      </select>
    </div>
  );
}
