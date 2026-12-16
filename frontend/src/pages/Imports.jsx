import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import * as Icone from "../composants/Icones.jsx";
import { useApi } from "../composants/useApi.js";
import "./imports.css";
import { useApercu } from "../composants/Page.jsx";
import { decrireImport, decrireRejet } from "../composants/apercus.jsx";

const TYPES = [
  ["ACCESSIONS", "Accessions", "Une ligne par accession conservée."],
  ["STOCKS", "Stocks", "Une ligne par lot. À importer après les accessions."],
];

export default function Imports() {
  const { peut } = useAuth();
  const { donnees, chargement, erreur, recharger } = useApi("/imports/");
  const apercu = useApercu({ decrire: decrireImport, libelle: "Voir l'import" });
  const [rapport, setRapport] = useState(null);

  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 14 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Import Excel</h1>
          <span className="etiquette">Reprise des fichiers tenus par les départements</span>
        </div>
        <TelechargerGabarit />
      </div>

      {peut("importer") ? (
        <Depot onRapport={(resultat) => { setRapport(resultat); recharger(); }} />
      ) : (
        <p className="panneau" style={{ margin: 0, color: "var(--texte-faible)" }}>
          Seuls les curateurs et les techniciens peuvent importer un fichier.
        </p>
      )}

      {rapport && <Rapport rapport={rapport} onFermer={() => setRapport(null)} />}

      <section className="panneau">
        <h2 style={{ marginBottom: 16 }}>Imports précédents</h2>
        {erreur && <p className="message-erreur">{erreur}</p>}
        {chargement && <p className="chargement">Chargement…</p>}
        {donnees && !chargement && (
          donnees.results.length === 0 ? (
            <p style={{ color: "var(--texte-faible)", margin: 0 }}>Aucun fichier importé pour l'instant.</p>
          ) : (
            <table className="tableau">
              <thead>
                <tr>
                  <th>Fichier</th><th>Type</th><th>Département</th><th>Date</th>
                  <th>Par</th><th>Lues</th><th>Acceptées</th><th>Rejetées</th><th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {donnees.results.map((ligne, i, liste) => (
                  <tr key={ligne.id} {...apercu.ligne(ligne, i, liste)}>
                    <td style={{ maxWidth: 220, overflow: "hidden", textOverflow: "ellipsis" }}>
                      {ligne.nom_original}
                    </td>
                    <td>{ligne.type_import === "ACCESSIONS" ? "Accessions" : "Stocks"}</td>
                    <td style={{ color: "var(--texte-attenue)" }}>{ligne.departement || "—"}</td>
                    <td style={{ color: "var(--texte-faible)" }}>
                      {new Date(ligne.date).toLocaleDateString("fr-FR")}
                    </td>
                    <td>{ligne.utilisateur_nom}</td>
                    <td>{ligne.lignes_total}</td>
                    <td style={{ color: "var(--menthe)", fontWeight: 600 }}>{ligne.lignes_acceptees}</td>
                    <td style={{ color: ligne.lignes_rejetees ? "var(--corail-clair)" : "var(--texte-faible)", fontWeight: 600 }}>
                      {ligne.lignes_rejetees}
                    </td>
                    <td><EtatImport statut={ligne.statut} libelle={ligne.statut_libelle} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        )}
      </section>
    </div>
  );
}

function EtatImport({ statut, libelle }) {
  const classe = { TERMINE: "pastille-menthe", SIMULATION: "pastille-violet",
                   ECHEC: "pastille-corail" }[statut] || "pastille-neutre";
  return <span className={`pastille ${classe}`}>{libelle}</span>;
}

function TelechargerGabarit() {
  const [occupe, setOccupe] = useState(false);

  async function telecharger() {
    setOccupe(true);
    try {
      await api.telecharger("/imports/gabarit/",
                            "Gabarit_Collecte_BanqueGenes_FOFIFA.xlsx");
    } catch {
      alert("Le gabarit n'a pas pu être téléchargé.");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <button type="button" className="bouton bouton-secondaire" onClick={telecharger} disabled={occupe}>
      <Icone.Import width={18} height={18} />
      {occupe ? "Téléchargement…" : "Télécharger le gabarit vierge"}
    </button>
  );
}

function Depot({ onRapport }) {
  const champFichier = useRef(null);
  const [fichier, setFichier] = useState(null);
  const [type, setType] = useState("ACCESSIONS");
  const [departement, setDepartement] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [glisse, setGlisse] = useState(false);

  function choisir(liste) {
    const premier = liste?.[0];
    if (!premier) return;
    if (!premier.name.toLowerCase().endsWith(".xlsx")) {
      setErreur("Le fichier doit être au format .xlsx, celui du gabarit de collecte.");
      return;
    }
    setErreur("");
    setFichier(premier);
  }

  async function envoyer(simulation) {
    if (!fichier) return;
    setErreur("");
    setEnvoi(true);
    const formulaire = new FormData();
    formulaire.append("fichier", fichier);
    formulaire.append("type_import", type);
    formulaire.append("departement", departement);
    if (simulation) formulaire.append("simulation", "1");
    try {
      const resultat = await api.envoyerFichier("/imports/", formulaire);
      onRapport(resultat);
      if (!simulation) {
        setFichier(null);
        if (champFichier.current) champFichier.current.value = "";
      }
    } catch (probleme) {
      setErreur(probleme.message);
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <section className="panneau pile" style={{ gap: 18 }}>
      <h2>Déposer un fichier</h2>

      <div className="pile" style={{ gap: 10 }}>
        <span className="etiquette">Que contient le fichier ?</span>
        <div className="choix-type">
          {TYPES.map(([valeur, libelle, aide]) => (
            <label key={valeur} className={`carte-choix${type === valeur ? " actif" : ""}`}>
              <span className="ligne" style={{ justifyContent: "space-between", gap: 10 }}>
                <strong>{libelle}</strong>
                <input type="radio" name="type" value={valeur} checked={type === valeur}
                  onChange={() => setType(valeur)} style={{ width: 20, height: 20, accentColor: "var(--ambre)" }} />
              </span>
              <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{aide}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="pile" style={{ gap: 6, maxWidth: 420 }}>
        <label htmlFor="departement" style={{ fontSize: 14, fontWeight: 600 }}>
          Département d'origine <span style={{ color: "var(--texte-faible)", fontWeight: 400 }}>(facultatif)</span>
        </label>
        <input id="departement" className="champ" placeholder="Dép. Recherches Rizicoles"
          value={departement} onChange={(e) => setDepartement(e.target.value)} />
      </div>

      <div
        className={`zone-depot${glisse ? " survol" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setGlisse(true); }}
        onDragLeave={() => setGlisse(false)}
        onDrop={(e) => { e.preventDefault(); setGlisse(false); choisir(e.dataTransfer.files); }}
      >
        <Icone.Import width={28} height={28} style={{ color: "var(--ambre)" }} />
        {fichier ? (
          <div className="pile" style={{ gap: 4, alignItems: "center" }}>
            <strong>{fichier.name}</strong>
            <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
              {(fichier.size / 1024).toFixed(0)} Ko
            </span>
          </div>
        ) : (
          <div className="pile" style={{ gap: 4, alignItems: "center" }}>
            <strong>Glissez le fichier ici</strong>
            <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
              Gabarit de collecte rempli, au format .xlsx
            </span>
          </div>
        )}
        <label className="bouton bouton-secondaire" style={{ cursor: "pointer" }}>
          Choisir un fichier
          <input ref={champFichier} type="file" accept=".xlsx" className="invisible"
            onChange={(e) => choisir(e.target.files)} />
        </label>
      </div>

      {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

      <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
        <button type="button" className="bouton bouton-secondaire" disabled={!fichier || envoi}
          onClick={() => envoyer(true)}>
          <Icone.Verifier size={18} /> Vérifier sans enregistrer
        </button>
        <button type="button" className="bouton" disabled={!fichier || envoi}
          onClick={() => envoyer(false)}>
          {envoi ? "Traitement…" : "Importer"}
        </button>
        <p style={{ margin: 0, fontSize: 13, color: "var(--texte-faible)", flex: "1 1 260px" }}>
          La vérification lit le fichier et signale les erreurs sans rien écrire dans la base.
        </p>
      </div>
    </section>
  );
}

function Rapport({ rapport, onFermer }) {
  const apercuRejet = useApercu({ decrire: decrireRejet, libelle: "Voir la ligne rejetée" });
  const simulation = rapport.statut === "SIMULATION";
  const detail = rapport.rapport || {};

  return (
    <section className={`rapport${rapport.lignes_rejetees ? " avec-rejets" : ""}`}>
      {apercuRejet.panneau}
      <div className="ligne" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div className="pile" style={{ gap: 4 }}>
          <span className="etiquette" style={{ color: simulation ? "var(--violet-clair)" : "var(--menthe)" }}>
            {simulation ? "Vérification · rien n'a été enregistré" : "Import terminé"}
          </span>
          <h2>{rapport.nom_original}</h2>
        </div>
        <button type="button" className="bouton bouton-secondaire" onClick={onFermer}><Icone.Fermer size={18} /> Fermer</button>
      </div>

      <div className="rapport-chiffres">
        <Chiffre libelle="Lignes lues" valeur={rapport.lignes_total} />
        <Chiffre libelle="Créées" valeur={detail.crees ?? 0} couleur="var(--menthe)" />
        <Chiffre libelle="Mises à jour" valeur={detail.mis_a_jour ?? 0} couleur="var(--violet)" />
        <Chiffre libelle="Rejetées" valeur={rapport.lignes_rejetees}
          couleur={rapport.lignes_rejetees ? "var(--corail)" : undefined} />
      </div>

      {detail.sites_crees?.length > 0 && (
        <p className="note-perimetre">
          Nouveau site enregistré : <strong>{detail.sites_crees.join(", ")}</strong>.
          Il a été ajouté à votre périmètre, vous y accédez dès maintenant.
        </p>
      )}

      {detail.hors_perimetre > 0 && (
        <p className="note-perimetre alerte">
          {detail.hors_perimetre} ligne(s) concernent un site qui ne fait pas partie de votre
          périmètre : elles sont enregistrées, mais vous ne les verrez pas tant qu'un
          administrateur ne vous aura pas donné accès à ce site.
        </p>
      )}

      {rapport.lignes_rejetees > 0 ? (
        <>
          <p style={{ margin: 0, color: "var(--texte-attenue)" }}>
            Corrigez ces lignes dans le fichier Excel, puis déposez-le à nouveau.
            Les lignes déjà acceptées seront mises à jour, pas dupliquées.
          </p>
          <div className="panneau" style={{ padding: 8, background: "var(--fond)" }}>
            <table className="tableau">
              <thead>
                <tr><th style={{ width: 90 }}>Ligne</th><th>À corriger</th><th>Contenu lu</th></tr>
              </thead>
              <tbody>
                {rapport.rejets.map((rejet, i, liste) => (
                  <tr key={rejet.id} {...apercuRejet.ligne(rejet, i, liste)}>
                    <td className="code" style={{ fontWeight: 600 }}>{rejet.numero_ligne}</td>
                    <td>
                      <ul style={{ margin: 0, paddingLeft: 18, color: "var(--corail-clair)" }}>
                        {rejet.erreurs.map((message, index) => <li key={index}>{message}</li>)}
                      </ul>
                    </td>
                    <td style={{ color: "var(--texte-faible)", fontSize: 13 }}>
                      {Object.entries(rejet.donnees)
                        .filter(([, valeur]) => valeur)
                        .slice(0, 4)
                        .map(([cle, valeur]) => `${cle} : ${valeur}`)
                        .join(" · ") || "ligne vide"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p style={{ margin: 0, color: "var(--menthe)" }}>
          Aucune ligne rejetée.{" "}
          {simulation
            ? "Vous pouvez lancer l'import pour de bon."
            : <Link to="/admin/accessions">Voir les accessions →</Link>}
        </p>
      )}
    </section>
  );
}

function Chiffre({ libelle, valeur, couleur }) {
  return (
    <div className="pile" style={{ gap: 2 }}>
      <span className="etiquette">{libelle}</span>
      <span style={{ fontFamily: "var(--titre)", fontSize: 32, fontWeight: 700, color: couleur }}>
        {valeur}
      </span>
    </div>
  );
}
