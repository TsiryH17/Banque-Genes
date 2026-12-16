import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import * as Icone from "../composants/Icones.jsx";
import { useApi } from "../composants/useApi.js";

const DOMAINES = [
  ["VEGETAL", "Végétal — cultures"], ["FORESTIER", "Forestier"],
  ["ANIMAL", "Animal — élevage"], ["AQUACOLE", "Aquacole"],
];

const STATUTS_BIO = [
  ["SAUVAGE", "Sauvage"], ["LOCALE", "Variété ou race locale"],
  ["SELECTION", "Matériel de sélection"], ["AMELIOREE", "Variété ou race améliorée"],
  ["INCONNU", "Autre / inconnu"],
];

const CONSERVATIONS = [
  ["CHAMBRE_FROIDE", "Semences — chambre froide (court/moyen terme)"],
  ["CONGELATEUR", "Semences — congélateur (long terme)"],
  ["CHAMP", "Collection au champ"], ["IN_VITRO", "In vitro"],
  ["CRYO", "Cryoconservation"], ["VIVANT", "Animaux vivants (troupeau, bassin)"],
  ["AUTRE", "Autre"],
];

const VIDE = {
  numero: "", domaine: "VEGETAL", taxon: "", nom_accession: "",
  statut_biologique: "INCONNU", site_detenteur: "", pays_origine: "Madagascar",
  lieu_collecte: "", latitude: "", longitude: "", altitude: "", date_acquisition: "",
  collecteur: "", donneur: "", numero_donneur: "", type_conservation: "CHAMBRE_FROIDE",
  duplication_site: "", statut: "ACTIVE", visible_catalogue: false,
  disponible_distribution: false, sous_smta: false, remarques: "",
};

export default function FormulaireAccession() {
  const { id } = useParams();
  const creation = !id;
  const naviguer = useNavigate();
  const { peut } = useAuth();

  const { donnees: taxons, recharger: rechargerTaxons } =
    useApi("/taxons/", { page_size: 500, ordering: "genre" });
  const { donnees: sites } = useApi("/sites/", { page_size: 200, ordering: "nom" });
  const { donnees: partenaires, recharger: rechargerPartenaires } =
    useApi("/partenaires/", { page_size: 500, ordering: "nom" });
  const { donnees: existante } = useApi(creation ? null : `/accessions/${id}/`);

  const [valeurs, setValeurs] = useState(VIDE);
  const [erreurs, setErreurs] = useState([]);
  const [envoi, setEnvoi] = useState(false);
  const [nouveauTaxon, setNouveauTaxon] = useState(false);
  const [nouveauPartenaire, setNouveauPartenaire] = useState(null);

  useEffect(() => {
    if (!existante) return;
    const repris = {};
    Object.keys(VIDE).forEach((champ) => {
      const valeur = existante[champ];
      repris[champ] = valeur === null || valeur === undefined ? VIDE[champ] : valeur;
    });
    setValeurs(repris);
  }, [existante]);

  function changer(champ, valeur) {
    setValeurs((actuel) => ({ ...actuel, [champ]: valeur }));
  }

  async function enregistrer(evenement) {
    evenement.preventDefault();
    setErreurs([]);
    setEnvoi(true);
    const corps = { ...valeurs };
    ["latitude", "longitude", "altitude", "date_acquisition", "collecteur", "donneur"]
      .forEach((champ) => { if (corps[champ] === "") corps[champ] = null; });
    try {
      const resultat = creation
        ? await api.creer("/accessions/", corps)
        : await api.modifier(`/accessions/${id}/`, corps);
      naviguer(`/admin/accessions/${resultat.id}`);
    } catch (probleme) {
      setErreurs(aplatir(probleme.details) || [probleme.message]);
      setEnvoi(false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  if (!peut("modifierAccession")) {
    return (
      <p className="panneau" style={{ margin: 0, color: "var(--texte-faible)" }}>
        Seul un curateur peut créer ou modifier une accession.
      </p>
    );
  }

  return (
    <form className="pile" style={{ gap: 18, maxWidth: 980 }} onSubmit={enregistrer}>
      <Link to={creation ? "/admin/accessions" : `/admin/accessions/${id}`}
        className="ligne" style={{ gap: 8, color: "var(--texte-faible)", textDecoration: "none", fontSize: 14 }}>
        <Icone.Retour width={16} height={16} />
        {creation ? "Retour aux accessions" : "Retour à la fiche"}
      </Link>

      <div className="pile" style={{ gap: 4 }}>
        <h1>
          {creation ? "Nouvelle accession" : `Modifier ${existante?.numero || ""}`}
        </h1>
        <span className="etiquette">
          Les champs marqués d'une étoile sont obligatoires
        </span>
      </div>

      {erreurs.length > 0 && (
        <div className="message-erreur" role="alert">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {erreurs.map((message, index) => <li key={index}>{message}</li>)}
          </ul>
        </div>
      )}

      <Section numero="01" titre="Identification">
        <Champ id="numero" libelle="Numéro d'accession" valeur={valeurs.numero}
          onChange={(v) => changer("numero", v)} requis mono
          aide="Jamais réutilisé, même si l'accession est perdue." />
        <Liste id="domaine" libelle="Domaine" options={DOMAINES} valeur={valeurs.domaine}
          onChange={(v) => changer("domaine", v)} />

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="taxon" style={{ fontSize: 14, fontWeight: 600 }}>Taxon *</label>
          <div className="ligne" style={{ gap: 8 }}>
            <select id="taxon" className="champ" required value={valeurs.taxon}
              onChange={(e) => changer("taxon", e.target.value)}>
              <option value="">Choisissez un taxon…</option>
              {(taxons?.results || []).map((taxon) => (
                <option key={taxon.id} value={taxon.id}>
                  {taxon.nom_scientifique} — {taxon.nom_commun}
                </option>
              ))}
            </select>
            <button type="button" className="bouton bouton-secondaire"
              style={{ flexShrink: 0 }} onClick={() => setNouveauTaxon(true)}>
              <Icone.Ajouter size={18} /> Nouveau
            </button>
          </div>
        </div>

        <Champ id="nom_accession" libelle="Nom de la variété, race ou nom local"
          valeur={valeurs.nom_accession} onChange={(v) => changer("nom_accession", v)} />
        <Liste id="statut_biologique" libelle="Statut biologique" options={STATUTS_BIO}
          valeur={valeurs.statut_biologique} onChange={(v) => changer("statut_biologique", v)} />
        <Liste id="site_detenteur" libelle="Site détenteur" requis
          options={(sites?.results || []).map((s) => [String(s.id), `${s.nom} (${s.code})`])}
          valeur={String(valeurs.site_detenteur)} onChange={(v) => changer("site_detenteur", v)}
          vide="Choisissez un site…" />
      </Section>

      <Section numero="02" titre="Origine et collecte"
        avertissement="Jamais publié sur le site">
        <Champ id="pays_origine" libelle="Pays d'origine" valeur={valeurs.pays_origine}
          onChange={(v) => changer("pays_origine", v)} />
        <Champ id="lieu_collecte" libelle="Lieu de collecte" valeur={valeurs.lieu_collecte}
          onChange={(v) => changer("lieu_collecte", v)} aide="Région, commune, fokontany." />
        <Champ id="latitude" libelle="Latitude" type="number" valeur={valeurs.latitude}
          onChange={(v) => changer("latitude", v)} mono aide="Ex. -19.86541 (négatif au sud)." />
        <Champ id="longitude" libelle="Longitude" type="number" valeur={valeurs.longitude}
          onChange={(v) => changer("longitude", v)} mono aide="Ex. 47.03322." />
        <Champ id="altitude" libelle="Altitude (m)" type="number" valeur={valeurs.altitude}
          onChange={(v) => changer("altitude", v)} />
        <Champ id="date_acquisition" libelle="Date de collecte ou d'acquisition" type="date"
          valeur={valeurs.date_acquisition} onChange={(v) => changer("date_acquisition", v)} />

        <ListePartenaire id="collecteur" libelle="Collecteur" partenaires={partenaires}
          valeur={valeurs.collecteur} onChange={(v) => changer("collecteur", v)}
          onCreer={() => setNouveauPartenaire("collecteur")} />
        <ListePartenaire id="donneur" libelle="Donneur" partenaires={partenaires}
          valeur={valeurs.donneur} onChange={(v) => changer("donneur", v)}
          onCreer={() => setNouveauPartenaire("donneur")} />
        <Champ id="numero_donneur" libelle="Numéro chez le donneur" mono
          valeur={valeurs.numero_donneur} onChange={(v) => changer("numero_donneur", v)} />
      </Section>

      <Section numero="03" titre="Conservation">
        <Liste id="type_conservation" libelle="Type de conservation" options={CONSERVATIONS}
          valeur={valeurs.type_conservation} onChange={(v) => changer("type_conservation", v)} />
        <Champ id="duplication_site" libelle="Duplication de sécurité"
          valeur={valeurs.duplication_site} onChange={(v) => changer("duplication_site", v)}
          aide="Ex. autre station FOFIFA, Svalbard." />
      </Section>

      <Section numero="04" titre="Diffusion">
        <Liste id="statut" libelle="Statut"
          options={[["ACTIVE", "Active"], ["HISTORIQUE", "Historique (perdue ou retirée)"]]}
          valeur={valeurs.statut} onChange={(v) => changer("statut", v)} />
        <div className="pile" style={{ gap: 10, gridColumn: "span 2" }}>
          <Case libelle="Publier au catalogue public" coche={valeurs.visible_catalogue}
            onChange={(v) => changer("visible_catalogue", v)}
            aide="Le lieu de collecte et les coordonnées restent confidentiels." />
          <Case libelle="Disponible à la distribution" coche={valeurs.disponible_distribution}
            onChange={(v) => changer("disponible_distribution", v)}
            aide="Autorise les demandes de germoplasme sur cette accession." />
          <Case libelle="Relève du système multilatéral (SMTA)" coche={valeurs.sous_smta}
            onChange={(v) => changer("sous_smta", v)}
            aide="Cultures couvertes par le Traité international." />
        </div>
        <div className="pile" style={{ gap: 6, gridColumn: "span 2" }}>
          <label htmlFor="remarques" style={{ fontSize: 14, fontWeight: 600 }}>Observations</label>
          <textarea id="remarques" className="champ" style={{ height: 90, padding: "12px 14px" }}
            value={valeurs.remarques} onChange={(e) => changer("remarques", e.target.value)} />
        </div>
      </Section>

      <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
        <Link to={creation ? "/admin/accessions" : `/admin/accessions/${id}`}
          className="bouton bouton-secondaire">Annuler</Link>
        <button type="submit" className="bouton" disabled={envoi}>
          {envoi ? "Enregistrement…" : creation ? "Créer l'accession" : "Enregistrer"}
        </button>
      </div>

      {nouveauTaxon && (
        <DialogueTaxon domaine={valeurs.domaine}
          onFermer={() => setNouveauTaxon(false)}
          onCree={async (taxon) => {
            setNouveauTaxon(false);
            await rechargerTaxons();
            changer("taxon", taxon.id);
          }} />
      )}

      {nouveauPartenaire && (
        <DialoguePartenaire role={nouveauPartenaire}
          onFermer={() => setNouveauPartenaire(null)}
          onCree={async (partenaire) => {
            const champ = nouveauPartenaire;
            setNouveauPartenaire(null);
            await rechargerPartenaires();
            changer(champ, partenaire.id);
          }} />
      )}
    </form>
  );
}

/* --- Briques de formulaire ------------------------------------------------ */

function Section({ numero, titre, avertissement, children }) {
  return (
    <section className="panneau pile" style={{ gap: 18 }}>
      <span className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
        <span className="etiquette" style={{ color: "var(--ambre)" }}>{numero} · {titre}</span>
        {avertissement && (
          <span style={{ background: "var(--corail-fond)", color: "var(--corail-clair)",
                         borderRadius: 6, padding: "3px 8px", fontFamily: "var(--machine)",
                         fontSize: 10, textTransform: "uppercase" }}>
            {avertissement}
          </span>
        )}
      </span>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 16 }}>
        {children}
      </div>
    </section>
  );
}

function Champ({ id, libelle, valeur, onChange, requis, type = "text", aide, mono }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>
        {libelle}{requis && " *"}
      </label>
      <input id={id} type={type} className="champ" required={requis} step="any"
        style={mono ? { fontFamily: "var(--machine)", fontSize: 14 } : undefined}
        value={valeur ?? ""} onChange={(e) => onChange(e.target.value)} />
      {aide && <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{aide}</span>}
    </div>
  );
}

function Liste({ id, libelle, options, valeur, onChange, requis, vide }) {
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

function ListePartenaire({ id, libelle, partenaires, valeur, onChange, onCreer }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>{libelle}</label>
      <div className="ligne" style={{ gap: 8 }}>
        <select id={id} className="champ" value={valeur ?? ""}
          onChange={(e) => onChange(e.target.value)}>
          <option value="">Aucun</option>
          {(partenaires?.results || []).map((p) => (
            <option key={p.id} value={p.id}>{p.nom}</option>
          ))}
        </select>
        <button type="button" className="bouton bouton-secondaire" style={{ flexShrink: 0 }}
          onClick={onCreer}><Icone.Ajouter size={18} /> Nouveau</button>
      </div>
    </div>
  );
}

function Case({ libelle, coche, onChange, aide }) {
  return (
    <label className="ligne" style={{ gap: 10, alignItems: "flex-start", cursor: "pointer" }}>
      <input type="checkbox" checked={coche} onChange={(e) => onChange(e.target.checked)}
        style={{ width: 20, height: 20, marginTop: 2, accentColor: "var(--ambre)", flexShrink: 0 }} />
      <span className="pile" style={{ gap: 2 }}>
        <span style={{ fontWeight: 600, fontSize: 14 }}>{libelle}</span>
        {aide && <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{aide}</span>}
      </span>
    </label>
  );
}

/* --- Créations rapides depuis le formulaire ------------------------------- */

function DialogueTaxon({ domaine, onFermer, onCree }) {
  const [valeurs, setValeurs] = useState({
    genre: "", espece: "", sous_taxon: "", nom_commun: "", nom_malgache: "", domaine,
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function creer(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      onCree(await api.creer("/taxons/", { ...valeurs, culture: valeurs.nom_commun }));
    } catch (probleme) {
      setErreur((aplatir(probleme.details) || [probleme.message]).join(" "));
      setEnvoi(false);
    }
  }

  return (
    <Modale titre="Nouveau taxon" onFermer={onFermer} onValider={creer}
      erreur={erreur} envoi={envoi}>
      <Champ id="genre" libelle="Genre" valeur={valeurs.genre} requis
        onChange={(v) => setValeurs({ ...valeurs, genre: v })} aide="Ex. Oryza" />
      <Champ id="espece" libelle="Espèce" valeur={valeurs.espece}
        onChange={(v) => setValeurs({ ...valeurs, espece: v })} aide="Ex. sativa" />
      <Champ id="sous_taxon" libelle="Sous-taxon" valeur={valeurs.sous_taxon}
        onChange={(v) => setValeurs({ ...valeurs, sous_taxon: v })} />
      <Champ id="nom_commun" libelle="Nom commun" valeur={valeurs.nom_commun} requis
        onChange={(v) => setValeurs({ ...valeurs, nom_commun: v })} aide="Ex. Riz" />
      <Champ id="nom_malgache" libelle="Nom malgache" valeur={valeurs.nom_malgache}
        onChange={(v) => setValeurs({ ...valeurs, nom_malgache: v })} aide="Ex. Vary" />
      <Liste id="dom" libelle="Domaine" options={DOMAINES} valeur={valeurs.domaine}
        onChange={(v) => setValeurs({ ...valeurs, domaine: v })} />
    </Modale>
  );
}

function DialoguePartenaire({ role, onFermer, onCree }) {
  const [valeurs, setValeurs] = useState({
    nom: "", type: role === "donneur" ? "DONNEUR" : "COLLECTEUR",
    pays: "Madagascar", contact: "",
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function creer(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      onCree(await api.creer("/partenaires/", valeurs));
    } catch (probleme) {
      setErreur((aplatir(probleme.details) || [probleme.message]).join(" "));
      setEnvoi(false);
    }
  }

  return (
    <Modale titre={role === "donneur" ? "Nouveau donneur" : "Nouveau collecteur"}
      onFermer={onFermer} onValider={creer} erreur={erreur} envoi={envoi}>
      <Champ id="pnom" libelle="Nom" valeur={valeurs.nom} requis
        onChange={(v) => setValeurs({ ...valeurs, nom: v })} />
      <Liste id="ptype" libelle="Type" valeur={valeurs.type}
        options={[["COLLECTEUR", "Collecteur"], ["DONNEUR", "Donneur"],
                  ["INSTITUTION", "Institution"], ["PRODUCTEUR", "Producteur ou coopérative"]]}
        onChange={(v) => setValeurs({ ...valeurs, type: v })} />
      <Champ id="ppays" libelle="Pays" valeur={valeurs.pays}
        onChange={(v) => setValeurs({ ...valeurs, pays: v })} />
      <Champ id="pcontact" libelle="Contact" valeur={valeurs.contact}
        onChange={(v) => setValeurs({ ...valeurs, contact: v })} />
    </Modale>
  );
}

export function Modale({ titre, enfantsLarges, children, onFermer, onValider, erreur,
                        envoi, libelleValider = "Enregistrer" }) {
  return (
    <div role="dialog" aria-modal="true" aria-label={titre}
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900,
               overflowY: "auto" }}>
      <form className="panneau pile" style={{ gap: 16, width: "100%", maxWidth: 560, margin: "auto" }}
        onSubmit={onValider}>
        <h2>{titre}</h2>
        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}
        <div style={{ display: "grid",
                      gridTemplateColumns: enfantsLarges ? "1fr" : "repeat(2, minmax(0, 1fr))",
                      gap: 14 }}>
          {children}
        </div>
        <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
          <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>
            Annuler
          </button>
          <button type="submit" className="bouton" disabled={envoi}>
            {envoi ? "Enregistrement…" : libelleValider}
          </button>
        </div>
      </form>
    </div>
  );
}

export function aplatir(details) {
  if (!details || typeof details !== "object") return null;
  const messages = [];
  Object.entries(details).forEach(([champ, valeur]) => {
    const liste = Array.isArray(valeur) ? valeur : [valeur];
    liste.forEach((message) => {
      messages.push(champ === "non_field_errors" || champ === "detail"
        ? String(message) : `${champ} : ${message}`);
    });
  });
  return messages.length ? messages : null;
}
