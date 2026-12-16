import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import * as Icone from "../composants/Icones.jsx";
import { MenuActions, useApercu } from "../composants/Page.jsx";
import Photo from "../composants/Photo.jsx";
import { useApi } from "../composants/useApi.js";
import { Modale, aplatir } from "./FormulaireAccession.jsx";
import { decrireObservation } from "../composants/apercus.jsx";

export default function FicheAccession() {
  const { id } = useParams();
  const { peut } = useAuth();
  const { donnees, chargement, erreur, recharger } = useApi(`/accessions/${id}/`);
  const apercu = useApercu({ decrire: decrireObservation, libelle: "Voir l'observation" });
  const [lotEnCours, setLotEnCours] = useState(null);
  const [lotATester, setLotATester] = useState(null);
  const [caracterisation, setCaracterisation] = useState(false);
  /* Message passager : « saisie en attente » quand le réseau manque. */
  const [avis, setAvis] = useState("");

  if (chargement) return <p className="chargement">Chargement de la fiche…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;

  const confidentiel = [
    ["Lieu de collecte", donnees.lieu_collecte],
    ["Coordonnées", donnees.latitude && donnees.longitude
      ? `${donnees.latitude}, ${donnees.longitude}` : null],
    ["Altitude", donnees.altitude ? `${donnees.altitude} m` : null],
    ["Date de collecte", donnees.date_acquisition
      ? new Date(donnees.date_acquisition).toLocaleDateString("fr-FR") : null],
  ];

  return (
    <div className="pile" style={{ gap: 18 }}>
      {apercu.panneau}
      <Link to="/admin/accessions" className="ligne" style={{ gap: 8, color: "var(--texte-faible)", textDecoration: "none", fontSize: 14 }}>
        <Icone.Retour width={16} height={16} /> Retour aux accessions
      </Link>

      <section className="panneau ligne" style={{ gap: 28, flexWrap: "wrap", padding: "28px 32px" }}>
        <div className="pile" style={{ gap: 10, flex: "1 1 380px" }}>
          <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
            <span className={`pastille ${donnees.statut === "ACTIVE" ? "pastille-menthe" : "pastille-neutre"}`}>
              {donnees.statut === "ACTIVE" ? "Active" : "Historique"}
            </span>
            {donnees.visible_catalogue && <span className="pastille pastille-violet">Publiée</span>}
            {donnees.sous_smta && <span className="pastille pastille-ambre">SMTA</span>}
            {donnees.alerte_viabilite && <span className="pastille pastille-corail">À régénérer</span>}
          </div>
          <h1>{donnees.nom_accession || donnees.taxon_nom}</h1>
          <p style={{ margin: 0, color: "var(--texte-attenue)", fontSize: 16 }}>
            <em>{donnees.taxon_nom}</em> · {donnees.culture} · {donnees.domaine_libelle}
          </p>
        </div>
        <div className="pile" style={{ gap: 12, paddingLeft: 28, borderLeft: "1px solid var(--trait)" }}>
          <div className="pile" style={{ gap: 6 }}>
            <span className="etiquette">Numéro d'accession</span>
            <span className="code" style={{ fontSize: 26, fontWeight: 600, color: "var(--ambre)" }}>
              {donnees.numero}
            </span>
            <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{donnees.site_nom}</span>
          </div>
          <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
            {peut("modifierAccession") && (
              <Link to={`/admin/accessions/${id}/modifier`} className="bouton"><Icone.Modifier size={18} /> Modifier</Link>
            )}
            {/* Les deux téléchargements servent une fois par an : ils
                attendent dans le menu au lieu d'entourer « Modifier ». */}
            <MenuActions actions={[
              { libelle: "Télécharger l'étiquette QR (PDF)", Icone: Icone.Scanner,
                onClick: () => api.telecharger(`/accessions/${id}/etiquette/`,
                                               `etiquette_${donnees.numero}.pdf`) },
              { libelle: "Exporter au format MCPD (CSV)", Icone: Icone.Telecharger,
                onClick: () => api.telecharger(
                  `/accessions/export-mcpd/?search=${encodeURIComponent(donnees.numero)}`,
                  `${donnees.numero}_mcpd.csv`) },
            ]} />
          </div>
        </div>
      </section>

      <div className="grille">
        <section className="panneau" style={{ gridColumn: "span 7" }}>
          <h2 style={{ marginBottom: 20 }}>Informations</h2>

          <Bloc numero="01" titre="Identification">
            <Champ libelle="Domaine" valeur={donnees.domaine_libelle} />
            <Champ libelle="Statut biologique" valeur={donnees.statut_biologique_libelle} />
            <Champ libelle="Culture" valeur={donnees.culture} />
            <Champ libelle="Pays d'origine" valeur={donnees.pays_origine} />
          </Bloc>

          <Bloc numero="02" titre="Origine et collecte" avertissement="Jamais publié">
            {confidentiel.map(([libelle, valeur]) => (
              <Champ key={libelle} libelle={libelle} valeur={valeur} />
            ))}
          </Bloc>

          <Bloc numero="03" titre="Conservation">
            <Champ libelle="Type" valeur={donnees.type_conservation_libelle} />
            <Champ libelle="Duplication de sécurité" valeur={donnees.duplication_site} />
            <Champ libelle="Seuil de germination" valeur={`${donnees.seuil_germination} %`} />
            <Champ libelle="Disponible à la distribution" valeur={donnees.disponible_distribution ? "Oui" : "Non"} />
          </Bloc>
        </section>

        <section className="panneau" style={{ gridColumn: "span 5" }}>
          <div className="ligne" style={{ justifyContent: "space-between", marginBottom: 14 }}>
            <h2>Photo</h2>
          </div>
          <Photo src={donnees.photo} alt={`Photo de ${donnees.nom_accession || donnees.numero}`}
            hauteur={210} chemin={`/accessions/${donnees.id}/`}
            modifiable={peut("modifierAccession")} onChange={recharger} />
          <p style={{ margin: "10px 0 0", fontSize: 13, color: "var(--texte-faible)",
                      lineHeight: 1.45 }}>
            Grain, plant au tallage ou parcelle d'essai. Cette image est reprise
            par le catalogue public et par la boutique.
          </p>
        </section>

        <section className="panneau" style={{ gridColumn: "span 5" }}>
          <div className="ligne" style={{ justifyContent: "space-between", marginBottom: 14 }}>
            <h2>Lots · {donnees.lots.length}</h2>
          </div>
          <div className="pile" style={{ gap: 10 }}>
            {donnees.lots.map((lot) => (
              <Lot key={lot.id} lot={lot} peutSortir={peut("sortirMateriel")}
                peutTester={peut("saisirStock")}
                onSortie={() => setLotEnCours(lot)}
                onTester={() => setLotATester(lot)} />
            ))}
            {donnees.lots.length === 0 && (
              <p style={{ color: "var(--texte-faible)", margin: 0 }}>Aucun lot enregistré.</p>
            )}
          </div>
        </section>

        <section aria-labelledby="h-obs" className="panneau" style={{ gridColumn: "span 12" }}>
          <div className="ligne" style={{ justifyContent: "space-between", gap: 12,
               flexWrap: "wrap", marginBottom: 14 }}>
            <h2 id="h-obs">Caractérisation · {donnees.observations.length}</h2>
            {peut("saisirStock") && (
              <button type="button" className="bouton bouton-secondaire" style={{ height: 38 }}
                onClick={() => setCaracterisation(true)}>
                <Icone.Ajouter size={18} /> Saisir une observation
              </button>
            )}
          </div>
          {donnees.observations.length === 0 ? (
            <p style={{ margin: 0, color: "var(--texte-faible)" }}>
              Aucun descripteur observé sur cette accession.
            </p>
          ) : (
            <table className="tableau">
              <thead>
                <tr><th>Descripteur</th><th>Valeur</th><th>Campagne</th><th>Date</th></tr>
              </thead>
              <tbody>
                {donnees.observations.map((observation, i, liste) => (
                  <tr key={observation.id} {...apercu.ligne(observation, i, liste)}>
                    <td>{observation.descripteur_libelle}</td>
                    <td style={{ fontWeight: 600 }}>
                      {observation.valeur}
                      {observation.unite && (
                        <span style={{ color: "var(--texte-faible)", fontWeight: 400 }}>
                          {" "}{observation.unite}
                        </span>
                      )}
                    </td>
                    <td style={{ color: "var(--texte-attenue)" }}>{observation.campagne || "—"}</td>
                    <td style={{ color: "var(--texte-faible)" }}>
                      {observation.date
                        ? new Date(observation.date).toLocaleDateString("fr-FR") : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      {avis && (
        <p className="reseau reseau-attente" role="status" style={{ margin: "0 0 16px" }}>
          {avis}
          <button type="button" onClick={() => setAvis("")}>Fermer</button>
        </p>
      )}

      {lotEnCours && (
        <DialogueSortie lot={lotEnCours} onFermer={() => setLotEnCours(null)}
          onFini={() => { setLotEnCours(null); recharger(); }} />
      )}

      {lotATester && (
        <DialogueTest lot={lotATester} onFermer={() => setLotATester(null)}
          onFini={(message) => { setLotATester(null); setAvis(message || ""); recharger(); }} />
      )}

      {caracterisation && (
        <DialogueObservation accession={donnees} onFermer={() => setCaracterisation(false)}
          onFini={(message) => { setCaracterisation(false); setAvis(message || ""); recharger(); }} />
      )}
    </div>
  );
}

function Bloc({ numero, titre, avertissement, children }) {
  return (
    <div className="pile" style={{ gap: 12, paddingBottom: 20, marginBottom: 20, borderBottom: "1px solid var(--trait)" }}>
      <span className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
        <span className="etiquette" style={{ color: "var(--ambre)" }}>{numero} · {titre}</span>
        {avertissement && (
          <span style={{ background: "var(--corail-fond)", color: "var(--corail-clair)", borderRadius: 6, padding: "3px 8px", fontFamily: "var(--machine)", fontSize: 10, textTransform: "uppercase" }}>
            {avertissement}
          </span>
        )}
      </span>
      <dl style={{ margin: 0, display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "16px 28px" }}>
        {children}
      </dl>
    </div>
  );
}

function Champ({ libelle, valeur }) {
  return (
    <div>
      <dt style={{ fontSize: 12, color: "var(--texte-faible)" }}>{libelle}</dt>
      <dd style={{ margin: "3px 0 0", fontSize: 15 }}>
        {valeur || <span style={{ color: "var(--texte-discret)" }}>non renseigné</span>}
      </dd>
    </div>
  );
}

const COULEUR_USAGE = {
  CONSERVATION: "var(--menthe)",
  MULTIPLICATION: "var(--violet)",
  COMMERCIAL: "var(--ambre)",
};

function Lot({ lot, peutSortir, peutTester, onSortie, onTester }) {
  return (
    <article style={{
      background: lot.bloque ? "var(--corail-fond)" : "var(--panneau-doux)",
      borderLeft: `4px solid ${lot.bloque ? "var(--corail)" : COULEUR_USAGE[lot.usage]}`,
      borderRadius: "var(--coin-element)",
      padding: "14px 16px",
      display: "flex",
      flexDirection: "column",
      gap: 8,
    }}>
      <div className="ligne" style={{ justifyContent: "space-between", gap: 12 }}>
        <div className="pile" style={{ gap: 2 }}>
          <span style={{ fontWeight: 600 }}>
            {lot.usage_libelle} <span className="code" style={{ color: "var(--texte-faible)" }}>{lot.code}</span>
          </span>
          <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{lot.emplacement_chemin}</span>
        </div>
        <div className="pile" style={{ alignItems: "flex-end", gap: 2 }}>
          <strong>{Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle}</strong>
          <span style={{ fontSize: 13, color: lot.sous_seuil_viabilite ? "var(--corail-clair)" : "var(--menthe)" }}>
            {lot.dernier_taux != null ? `${lot.dernier_taux} %` : "non testé"}
          </span>
        </div>
      </div>
      {lot.bloque && (
        <p style={{ margin: 0, fontSize: 13, color: "var(--corail-clair)" }}>
          Lot bloqué à la distribution : régénération requise.
        </p>
      )}
      <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
        {!lot.bloque && peutSortir && (
          <button type="button" className="bouton bouton-secondaire" style={{ height: 38 }}
            onClick={onSortie}>
            <Icone.Sortie width={16} height={16} /> Sortir du matériel
          </button>
        )}
        {peutTester && (
          <button type="button" className="bouton bouton-secondaire" style={{ height: 38 }}
            onClick={onTester}>
            <Icone.Viabilite width={16} height={16} /> Saisir un test
          </button>
        )}
      </div>
    </article>
  );
}

function DialogueSortie({ lot, onFermer, onFini }) {
  const [quantite, setQuantite] = useState("");
  const [motif, setMotif] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer(`/lots/${lot.id}/sortir/`, { quantite, motif });
      onFini();
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label="Sortie de matériel"
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex", alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900 }}>
      <form className="panneau pile" style={{ gap: 16, width: "100%", maxWidth: 440 }} onSubmit={valider}>
        <div className="pile" style={{ gap: 4 }}>
          <h2>Sortir du matériel</h2>
          <span style={{ color: "var(--texte-faible)", fontSize: 14 }}>
            Lot <span className="code">{lot.code}</span> · {Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle} disponibles
          </span>
        </div>

        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="quantite" style={{ fontSize: 14, fontWeight: 600 }}>
            Quantité ({lot.unite_libelle})
          </label>
          <input id="quantite" className="champ" type="number" min="0" step="0.01"
            value={quantite} onChange={(e) => setQuantite(e.target.value)} required />
        </div>

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="motif" style={{ fontSize: 14, fontWeight: 600 }}>Motif</label>
          <input id="motif" className="champ" placeholder="Demande de recherche, essai, envoi…"
            value={motif} onChange={(e) => setMotif(e.target.value)} required />
        </div>

        <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
          <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>Annuler</button>
          <button type="submit" className="bouton" disabled={envoi}>
            {envoi ? "Enregistrement…" : "Confirmer la sortie"}
          </button>
        </div>
      </form>
    </div>
  );
}


/* --- Téléchargements protégés --------------------------------------------
   Un simple lien ne porte pas le jeton : on récupère le fichier puis on le
   remet au navigateur. */
/* --- Saisie d'un test de germination -------------------------------------- */
function DialogueTest({ lot, onFermer, onFini }) {
  const [valeurs, setValeurs] = useState({
    date: new Date().toISOString().slice(0, 10),
    taux_germination: "", nb_graines_testees: "100", humidite: "",
    methode: "Papier filtre, 25 °C",
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer("/tests-viabilite/", {
        lot: lot.id,
        date: valeurs.date,
        taux_germination: Number(valeurs.taux_germination),
        nb_graines_testees: valeurs.nb_graines_testees || null,
        humidite: valeurs.humidite || null,
        methode: valeurs.methode,
      }, { fileAttente: true, libelle: `Test de germination · lot ${lot.code}` });
      onFini();
    } catch (probleme) {
      /* Hors réseau, la saisie est gardée sur l'appareil : on le dit et on
         ferme, sinon la personne ressaisit la même chose. */
      if (probleme.horsLigne) {
        onFini(probleme.message);
        return;
      }
      setErreur((aplatir(probleme.details) || [probleme.message]).join(" "));
      setEnvoi(false);
    }
  }

  const taux = Number(valeurs.taux_germination);
  const alerte = valeurs.taux_germination !== "" && taux < 75;

  return (
    <Modale titre="Saisir un test de germination" onFermer={onFermer} onValider={valider}
      erreur={erreur} envoi={envoi}>
      <div className="pile" style={{ gap: 6, gridColumn: "span 2" }}>
        <span style={{ color: "var(--texte-faible)", fontSize: 14 }}>
          Lot <span className="code">{lot.code}</span> · {lot.emplacement_chemin}
        </span>
      </div>
      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="tdate" style={{ fontSize: 14, fontWeight: 600 }}>Date du test *</label>
        <input id="tdate" type="date" className="champ" required value={valeurs.date}
          onChange={(e) => setValeurs({ ...valeurs, date: e.target.value })} />
      </div>
      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="ttaux" style={{ fontSize: 14, fontWeight: 600 }}>
          Taux de germination (%) *
        </label>
        <input id="ttaux" type="number" min="0" max="100" className="champ" required
          value={valeurs.taux_germination}
          onChange={(e) => setValeurs({ ...valeurs, taux_germination: e.target.value })} />
        {alerte && (
          <span style={{ fontSize: 13, color: "var(--corail-clair)" }}>
            Sous le seuil : le lot sera bloqué à la distribution et signalé pour régénération.
          </span>
        )}
      </div>
      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="tgraines" style={{ fontSize: 14, fontWeight: 600 }}>Graines testées</label>
        <input id="tgraines" type="number" min="1" className="champ"
          value={valeurs.nb_graines_testees}
          onChange={(e) => setValeurs({ ...valeurs, nb_graines_testees: e.target.value })} />
      </div>
      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="thum" style={{ fontSize: 14, fontWeight: 600 }}>Humidité (%)</label>
        <input id="thum" type="number" step="0.01" className="champ" value={valeurs.humidite}
          onChange={(e) => setValeurs({ ...valeurs, humidite: e.target.value })} />
      </div>
      <div className="pile" style={{ gap: 6, gridColumn: "span 2" }}>
        <label htmlFor="tmethode" style={{ fontSize: 14, fontWeight: 600 }}>Méthode</label>
        <input id="tmethode" className="champ" value={valeurs.methode}
          onChange={(e) => setValeurs({ ...valeurs, methode: e.target.value })} />
      </div>
    </Modale>
  );
}

/* --- Saisie d'un descripteur ---------------------------------------------- */
function DialogueObservation({ accession, onFermer, onFini }) {
  const { donnees: descripteurs } = useApi("/descripteurs/", {
    domaine: accession.domaine, page_size: 200,
  });
  const [valeurs, setValeurs] = useState({
    descripteur: "", valeur: "", campagne: "", date: "",
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const choisi = (descripteurs?.results || [])
    .find((d) => String(d.id) === String(valeurs.descripteur));

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer("/observations/", {
        accession: accession.id,
        descripteur: Number(valeurs.descripteur),
        valeur: valeurs.valeur,
        campagne: valeurs.campagne,
        date: valeurs.date || null,
      }, { fileAttente: true, libelle: `Observation · ${accession.numero}` });
      onFini();
    } catch (probleme) {
      if (probleme.horsLigne) {
        onFini(probleme.message);
        return;
      }
      setErreur((aplatir(probleme.details) || [probleme.message]).join(" "));
      setEnvoi(false);
    }
  }

  return (
    <Modale titre="Saisir une observation" onFermer={onFermer} onValider={valider}
      erreur={erreur} envoi={envoi}>
      <div className="pile" style={{ gap: 6, gridColumn: "span 2" }}>
        <label htmlFor="odesc" style={{ fontSize: 14, fontWeight: 600 }}>Descripteur *</label>
        <select id="odesc" className="champ" required value={valeurs.descripteur}
          onChange={(e) => setValeurs({ ...valeurs, descripteur: e.target.value, valeur: "" })}>
          <option value="">Choisissez un descripteur…</option>
          {(descripteurs?.results || []).map((descripteur) => (
            <option key={descripteur.id} value={descripteur.id}>
              {descripteur.libelle}{descripteur.unite ? ` (${descripteur.unite})` : ""}
            </option>
          ))}
        </select>
        {(descripteurs?.results || []).length === 0 && (
          <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
            Aucun descripteur n'est défini pour ce domaine. Ajoutez-en dans les référentiels.
          </span>
        )}
      </div>

      <div className="pile" style={{ gap: 6, gridColumn: "span 2" }}>
        <label htmlFor="ovaleur" style={{ fontSize: 14, fontWeight: 600 }}>
          Valeur *{choisi?.unite ? ` (${choisi.unite})` : ""}
        </label>
        {choisi?.type_valeur === "LISTE" && choisi.options?.length ? (
          <select id="ovaleur" className="champ" required value={valeurs.valeur}
            onChange={(e) => setValeurs({ ...valeurs, valeur: e.target.value })}>
            <option value="">Choisissez…</option>
            {choisi.options.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        ) : choisi?.type_valeur === "BOOLEEN" ? (
          <select id="ovaleur" className="champ" required value={valeurs.valeur}
            onChange={(e) => setValeurs({ ...valeurs, valeur: e.target.value })}>
            <option value="">Choisissez…</option>
            <option value="Oui">Oui</option>
            <option value="Non">Non</option>
          </select>
        ) : (
          <input id="ovaleur" className="champ" required
            type={choisi?.type_valeur === "NOMBRE" ? "number"
                  : choisi?.type_valeur === "DATE" ? "date" : "text"}
            step="any" value={valeurs.valeur}
            onChange={(e) => setValeurs({ ...valeurs, valeur: e.target.value })} />
        )}
      </div>

      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="ocampagne" style={{ fontSize: 14, fontWeight: 600 }}>Campagne</label>
        <input id="ocampagne" className="champ" placeholder="2026-2027" value={valeurs.campagne}
          onChange={(e) => setValeurs({ ...valeurs, campagne: e.target.value })} />
      </div>
      <div className="pile" style={{ gap: 6 }}>
        <label htmlFor="odate" style={{ fontSize: 14, fontWeight: 600 }}>Date</label>
        <input id="odate" type="date" className="champ" value={valeurs.date}
          onChange={(e) => setValeurs({ ...valeurs, date: e.target.value })} />
      </div>
    </Modale>
  );
}
