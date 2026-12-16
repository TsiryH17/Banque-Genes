import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import { Modale } from "./FormulaireAccession.jsx";
import { useApi } from "../composants/useApi.js";
import * as Icone from "../composants/Icones.jsx";
import { MenuActions, ligneOuvrante, useApercu } from "../composants/Page.jsx";
import { decrireCompte } from "../composants/apercus.jsx";

const ROLES = [
  ["CURATEUR", "Gestionnaire de collection",
   "Gère les accessions de son périmètre, décide des demandes, sort du matériel"],
  ["TECHNICIEN", "Technicien",
   "Saisit les stocks, les tests et les observations, importe les fichiers"],
  ["COMMERCIAL", "Responsable commercial",
   "Publie les produits, suit et prépare les commandes"],
  ["DIRECTION", "Direction", "Consulte tout, y compris le journal, sans rien modifier"],
  ["ADMIN", "Administrateur", "Tout, plus l'ouverture des comptes et les référentiels"],
];

const DOMAINES = [["VEGETAL", "Végétal"], ["FORESTIER", "Forestier"],
                  ["ANIMAL", "Animal"], ["AQUACOLE", "Aquacole"]];

export default function Comptes() {
  const { utilisateur } = useAuth();
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [formulaire, setFormulaire] = useState(null);   // null | {} | compte
  const [secret, setSecret] = useState(null);           // { nom, mot_de_passe }
  const [erreur, setErreur] = useState("");

  const [decision, setDecision] = useState(null);   // la demande qu'on traite
  const { donnees, chargement, erreur: erreurListe, recharger } =
    useApi("/utilisateurs/", { search: recherche, page_size: 100 });
  const { donnees: attente, recharger: rechargerAttente } =
    useApi("/utilisateurs/", { en_attente: 1, page_size: 100 });
  const apercu = useApercu({ libelle: "Voir le compte",
    decrire: (compte) => decrireCompte(compte, {
      peutModifier: true, modifier: () => setFormulaire(compte),
      reinitialiser: () => reinitialiser(compte) }) });

  if (utilisateur?.role !== "ADMIN") {
    return (
      <p className="message-erreur">
        Seul un administrateur ouvre et modifie les comptes.
      </p>
    );
  }

  async function reinitialiser(compte) {
    setErreur("");
    try {
      const reponse = await api.creer(
        `/utilisateurs/${compte.id}/reinitialiser-mot-de-passe/`, {});
      setSecret({ nom: compte.nom_complet || compte.username,
                  mot_de_passe: reponse.mot_de_passe_provisoire });
      recharger();
    } catch (probleme) {
      setErreur(probleme.message);
    }
  }

  async function basculerActif(compte) {
    setErreur("");
    try {
      await api.modifier(`/utilisateurs/${compte.id}/`, { is_active: !compte.is_active });
      recharger();
    } catch (probleme) {
      setErreur(probleme.message);
    }
  }

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Comptes</h1>
        <span className="etiquette">
          Qui a accès, et avec quels droits
        </span>
      </div>

      {attente?.results?.length > 0 && (
        <section className="panneau" style={{ padding: 18, borderColor: "var(--ambre)" }}>
          <div className="ligne" style={{ justifyContent: "space-between",
               flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
            <h2 style={{ margin: 0 }}>
              {attente.results.length} demande(s) d'accès en attente
            </h2>
            <span className="etiquette">aucun accès n'est ouvert tant que vous n'avez pas décidé</span>
          </div>
          <table className="tableau">
            <thead>
              <tr><th>Nom</th><th>Identifiant</th><th>Fonction déclarée</th>
                  <th>Déposée le</th><th /></tr>
            </thead>
            <tbody>
              {attente.results.map((demande) => (
                <tr key={demande.id}
                    {...ligneOuvrante(() => setDecision(demande), `Examiner la demande de ${demande.nom_complet}`)}>
                  <td>
                    <div className="pile" style={{ gap: 2 }}>
                      <strong>{demande.nom_complet}</strong>
                      <span style={{ fontSize: 12.5, color: "var(--texte-faible)" }}>
                        {demande.email}{demande.telephone && ` · ${demande.telephone}`}
                      </span>
                    </div>
                  </td>
                  <td className="code">{demande.username}</td>
                  <td style={{ fontSize: 13.5, maxWidth: 320 }}>{demande.fonction}</td>
                  <td style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    {demande.date_demande
                      ? new Date(demande.date_demande).toLocaleDateString("fr-FR")
                      : "—"}
                  </td>
                  <td>
                    <div className="ligne" style={{ gap: 6, justifyContent: "flex-end" }}>
                      <button type="button" className="bouton"
                        style={{ height: 34, padding: "0 14px", fontSize: 13 }}
                        onClick={() => setDecision(demande)}><Icone.Voir size={18} /> Examiner</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <form className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}
        onSubmit={(e) => { e.preventDefault(); setRecherche(saisie); }}>
        <input type="search" className="champ" style={{ flex: "1 1 260px", width: "auto" }}
          placeholder="Nom, identifiant, courriel…" aria-label="Rechercher un compte"
          value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        <button type="submit" className="bouton bouton-secondaire"><Icone.Loupe size={18} /> Rechercher</button>
        <button type="button" className="bouton" onClick={() => setFormulaire({})}>
          <Icone.Ajouter size={18} /> Ouvrir un compte
        </button>
      </form>

      {(erreur || erreurListe) && <p className="message-erreur">{erreur || erreurListe}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <span className="etiquette" style={{ padding: "8px 12px", display: "block" }}>
            {donnees.count} compte(s)
          </span>
          <table className="tableau">
            <thead>
              <tr>
                <th>Nom</th><th>Identifiant</th><th>Rôle</th><th>Périmètre</th>
                <th>État</th><th>Dernière connexion</th><th />
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((compte, i, liste) => (
                <tr key={compte.id} style={compte.is_active ? undefined : { opacity: 0.55 }}
                    {...apercu.ligne(compte, i, liste)}>
                  <td>{compte.nom_complet}</td>
                  <td className="code">{compte.username}</td>
                  <td>{compte.role_libelle}</td>
                  <td style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    {compte.role === "ADMIN" || compte.role === "DIRECTION"
                      ? "tout"
                      : [(compte.sites_noms || []).join(", "),
                         (compte.domaines || []).join(", ")].filter(Boolean).join(" · ")
                        || "tout"}
                  </td>
                  <td>
                    <span className={compte.is_active ? "pastille pastille-menthe"
                                                      : "pastille pastille-neutre"}>
                      {compte.is_active ? "actif" : "fermé"}
                    </span>
                    {compte.doit_changer_mot_de_passe && (
                      <span className="pastille pastille-ambre" style={{ marginLeft: 6 }}>
                        mot de passe à changer
                      </span>
                    )}
                  </td>
                  <td style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    {compte.last_login
                      ? new Date(compte.last_login).toLocaleDateString("fr-FR")
                      : "jamais"}
                  </td>
                  <td>
                    <div className="ligne" style={{ gap: 6, justifyContent: "flex-end" }}>
                      <button type="button" className="bouton bouton-secondaire"
                        style={{ height: 34, padding: "0 12px", fontSize: 13 }}
                        onClick={() => setFormulaire(compte)}><Icone.Modifier size={18} /> Modifier</button>
                      <MenuActions libelle={`Autres actions pour ${compte.nom_complet || compte.username}`}
                        actions={[
                          { libelle: "Réinitialiser le mot de passe", Icone: Icone.Cle,
                            onClick: () => reinitialiser(compte) },
                          compte.is_active
                            ? { libelle: "Fermer l'accès", Icone: Icone.Refuser, danger: true,
                                onClick: () => basculerActif(compte) }
                            : { libelle: "Rouvrir l'accès", Icone: Icone.Valider,
                                onClick: () => basculerActif(compte) },
                        ]} />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {apercu.panneau}
        </div>
      )}

      <p style={{ color: "var(--texte-faible)", fontSize: 14, maxWidth: 680 }}>
        Un compte ne se supprime pas : on ferme son accès. Son nom doit rester
        lisible dans le journal et sur tous les gestes qu'il a déjà enregistrés.
      </p>

      {formulaire && (
        <FormulaireCompte compte={formulaire}
          onFermer={() => setFormulaire(null)}
          onFini={(resultat) => {
            setFormulaire(null);
            if (resultat?.mot_de_passe_provisoire) {
              setSecret({ nom: resultat.nom_complet || resultat.username,
                          mot_de_passe: resultat.mot_de_passe_provisoire });
            }
            recharger();
          }} />
      )}

      {secret && <MotDePasseProvisoire {...secret} onFermer={() => setSecret(null)} />}

      {decision && (
        <ExamenDemande demande={decision}
          onFermer={() => setDecision(null)}
          onFini={() => { setDecision(null); rechargerAttente(); recharger(); }} />
      )}
    </div>
  );
}

/* Le mot de passe provisoire ne s'affiche qu'une fois : il n'est stocké nulle
   part en clair, et l'application ne pourra pas le réafficher. */
function Boite({ titre, children }) {
  return (
    <div role="dialog" aria-modal="true" aria-label={titre}
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900,
               overflowY: "auto" }}>
      <div className="panneau pile" style={{ gap: 14, width: "100%", maxWidth: 480, margin: "auto" }}>
        <h2>{titre}</h2>
        {children}
      </div>
    </div>
  );
}

function MotDePasseProvisoire({ nom, mot_de_passe, onFermer }) {
  const [copie, setCopie] = useState(false);

  return (
    <Boite titre="Mot de passe provisoire">
      <p style={{ marginTop: 0 }}>
        Transmettez-le à <strong>{nom}</strong>. Il devra en choisir un autre
        dès sa première connexion.
      </p>
      <p className="mot-de-passe-provisoire">{mot_de_passe}</p>
      <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
        <button type="button" className="bouton"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(mot_de_passe);
              setCopie(true);
            } catch { window.prompt("Copiez ce mot de passe", mot_de_passe); }
          }}>
          {copie ? "Copié" : "Copier"}
        </button>
        <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>
          <Icone.Fermer size={18} /> Fermer
        </button>
      </div>
      <p className="message-erreur" style={{ marginBottom: 0 }}>
        Notez-le maintenant : cet écran fermé, il ne pourra plus être réaffiché.
        Il faudrait en générer un nouveau.
      </p>
    </Boite>
  );
}

function FormulaireCompte({ compte, onFermer, onFini }) {
  const creation = !compte.id;
  const [valeurs, setValeurs] = useState({
    username: compte.username || "",
    first_name: compte.first_name || "",
    last_name: compte.last_name || "",
    email: compte.email || "",
    telephone: compte.telephone || "",
    fonction: compte.fonction || "",
    role: compte.role || "TECHNICIEN",
    domaines: compte.domaines || [],
    sites: compte.sites || [],
    is_active: compte.is_active !== false,
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const { donnees: sites } = useApi("/sites/", { page_size: 100 });

  function modifier(champ, valeur) {
    setValeurs((actuelles) => ({ ...actuelles, [champ]: valeur }));
  }

  function basculer(champ, valeur) {
    setValeurs((actuelles) => {
      const liste = actuelles[champ];
      return { ...actuelles,
               [champ]: liste.includes(valeur)
                 ? liste.filter((element) => element !== valeur)
                 : [...liste, valeur] };
    });
  }

  async function valider(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      const resultat = creation
        ? await api.creer("/utilisateurs/", valeurs)
        : await api.modifier(`/utilisateurs/${compte.id}/`, valeurs);
      onFini(resultat);
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  const description = ROLES.find(([code]) => code === valeurs.role)?.[2];
  const perimetrable = !["ADMIN", "DIRECTION"].includes(valeurs.role);

  return (
    <Modale titre={creation ? "Ouvrir un compte" : `Modifier ${compte.nom_complet}`}
            onFermer={onFermer} onValider={valider} erreur={erreur} envoi={envoi}
            libelleValider={creation ? "Ouvrir le compte" : "Enregistrer"}
            enfantsLarges>
      <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          <label style={{ flex: "1 1 180px" }}>
            Prénom
            <input className="champ" value={valeurs.first_name}
              onChange={(e) => modifier("first_name", e.target.value)} />
          </label>
          <label style={{ flex: "1 1 180px" }}>
            Nom
            <input className="champ" value={valeurs.last_name}
              onChange={(e) => modifier("last_name", e.target.value)} />
          </label>
        </div>

        <label>
          Identifiant de connexion
          <input className="champ" required value={valeurs.username}
            disabled={!creation}
            placeholder="rakoto.aina"
            onChange={(e) => modifier("username", e.target.value)} />
          <span className="aide">
            {creation
              ? "Lettres, chiffres, point ou tiret. Sans accent ni espace."
              : "L'identifiant ne se modifie pas : il signe les gestes déjà enregistrés."}
          </span>
        </label>

        <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          <label style={{ flex: "1 1 220px" }}>
            Courriel
            <input className="champ" type="email" value={valeurs.email}
              onChange={(e) => modifier("email", e.target.value)} />
            <span className="aide">Sert à recevoir les alertes du lundi.</span>
          </label>
          <label style={{ flex: "1 1 160px" }}>
            Téléphone
            <input className="champ" value={valeurs.telephone}
              onChange={(e) => modifier("telephone", e.target.value)} />
          </label>
        </div>

        <label>
          Fonction
          <input className="champ" value={valeurs.fonction}
            placeholder="Chef du département Recherches Rizicoles"
            onChange={(e) => modifier("fonction", e.target.value)} />
        </label>

        <label>
          Rôle
          <select className="champ" value={valeurs.role}
            onChange={(e) => modifier("role", e.target.value)}>
            {ROLES.map(([code, titre]) => (
              <option key={code} value={code}>{titre}</option>
            ))}
          </select>
          <span className="aide">{description}</span>
        </label>

        {perimetrable && (
          <>
            <fieldset className="groupe">
              <legend>Sites — vide : tous</legend>
              <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                {(sites?.results || []).map((site) => (
                  <label key={site.id} className="case">
                    <input type="checkbox" checked={valeurs.sites.includes(site.id)}
                      onChange={() => basculer("sites", site.id)} />
                    {site.nom}
                  </label>
                ))}
              </div>
            </fieldset>

            <fieldset className="groupe">
              <legend>Domaines — vide : tous</legend>
              <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                {DOMAINES.map(([code, titre]) => (
                  <label key={code} className="case">
                    <input type="checkbox" checked={valeurs.domaines.includes(code)}
                      onChange={() => basculer("domaines", code)} />
                    {titre}
                  </label>
                ))}
              </div>
            </fieldset>
          </>
        )}

        {!creation && (
          <label className="case">
            <input type="checkbox" checked={valeurs.is_active}
              onChange={(e) => modifier("is_active", e.target.checked)} />
            Compte actif
          </label>
        )}

    </Modale>
  );
}

/* Examen d'une demande d'accès.

   Le rôle et le périmètre ne sont jamais repris de la demande : c'est le seul
   endroit où l'on pourrait laisser quelqu'un choisir ses propres droits. */
function ExamenDemande({ demande, onFermer, onFini }) {
  const [role, setRole] = useState("TECHNICIEN");
  const [sites, setSites] = useState([]);
  const [domaines, setDomaines] = useState([]);
  const [motif, setMotif] = useState("");
  const [refus, setRefus] = useState(false);
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const { donnees: listeSites } = useApi("/sites/", { page_size: 100 });

  function basculer(liste, poser, valeur) {
    poser(liste.includes(valeur)
      ? liste.filter((element) => element !== valeur)
      : [...liste, valeur]);
  }

  async function agir(action) {
    setErreur("");
    setEnvoi(true);
    try {
      if (action === "valider") {
        await api.creer(`/utilisateurs/${demande.id}/valider-acces/`,
                        { role, sites, domaines });
      } else {
        await api.creer(`/utilisateurs/${demande.id}/refuser-acces/`, { motif });
      }
      onFini();
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  const description = ROLES.find(([code]) => code === role)?.[2];
  const perimetrable = !["ADMIN", "DIRECTION"].includes(role);

  return (
    <Boite titre={`Demande de ${demande.nom_complet}`}>
      <dl className="fiche-demande">
        <dt>Identifiant</dt><dd className="code">{demande.username}</dd>
        <dt>Courriel</dt><dd>{demande.email}</dd>
        {demande.telephone && <><dt>Téléphone</dt><dd>{demande.telephone}</dd></>}
        <dt>Fonction déclarée</dt><dd>{demande.fonction}</dd>
      </dl>

      {demande.message_demande && (
        <p className="panneau" style={{ padding: 12, margin: 0, fontSize: 14,
             background: "var(--panneau-doux)" }}>
          « {demande.message_demande} »
        </p>
      )}

      <p style={{ margin: 0, fontSize: 13.5, color: "var(--texte-faible)" }}>
        Vérifiez que vous connaissez cette personne avant d'ouvrir son accès.
        La demande ne prouve rien par elle-même.
      </p>

      {!refus ? (
        <>
          <label>
            Rôle à lui donner
            <select className="champ" value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map(([code, titre]) => <option key={code} value={code}>{titre}</option>)}
            </select>
            <span className="aide">{description}</span>
          </label>

          {perimetrable && (
            <>
              <fieldset className="groupe">
                <legend>Sites — vide : tous</legend>
                <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                  {(listeSites?.results || []).map((site) => (
                    <label key={site.id} className="case">
                      <input type="checkbox" checked={sites.includes(site.id)}
                        onChange={() => basculer(sites, setSites, site.id)} />
                      {site.nom}
                    </label>
                  ))}
                </div>
              </fieldset>

              <fieldset className="groupe">
                <legend>Domaines — vide : tous</legend>
                <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                  {DOMAINES.map(([code, titre]) => (
                    <label key={code} className="case">
                      <input type="checkbox" checked={domaines.includes(code)}
                        onChange={() => basculer(domaines, setDomaines, code)} />
                      {titre}
                    </label>
                  ))}
                </div>
              </fieldset>
            </>
          )}
        </>
      ) : (
        <label>
          Motif du refus
          <textarea className="champ" rows={3} required value={motif}
            style={{ height: "auto", padding: "12px 14px" }}
            placeholder="Cette personne ne fait pas partie du FOFIFA."
            onChange={(e) => setMotif(e.target.value)} />
          <span className="aide">
            Il sera envoyé au demandeur et inscrit au journal.
          </span>
        </label>
      )}

      {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

      <div className="ligne" style={{ gap: 10, justifyContent: "space-between",
           flexWrap: "wrap" }}>
        <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>
          <Icone.Attendre size={18} /> Plus tard
        </button>
        <div className="ligne" style={{ gap: 10 }}>
          {refus ? (
            <>
              <button type="button" className="bouton bouton-secondaire"
                onClick={() => setRefus(false)}><Icone.Retour size={18} /> Revenir</button>
              <button type="button" className="bouton bouton-alerte" disabled={envoi || !motif}
                onClick={() => agir("refuser")}><Icone.Refuser size={18} /> Confirmer le refus</button>
            </>
          ) : (
            <>
              <button type="button" className="bouton bouton-secondaire"
                onClick={() => setRefus(true)}><Icone.Refuser size={18} /> Refuser</button>
              <button type="button" className="bouton" disabled={envoi}
                onClick={() => agir("valider")}>
                {envoi ? "Enregistrement…" : "Ouvrir l'accès"}
              </button>
            </>
          )}
        </div>
      </div>
    </Boite>
  );
}
