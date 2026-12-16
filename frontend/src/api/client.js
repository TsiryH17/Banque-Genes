/* Appels à l'API Django. Le jeton d'accès expire vite : quand le serveur
   répond 401, on le renouvelle avec le jeton de rafraîchissement et on rejoue
   la requête une seule fois.

   Hors réseau, une écriture marquée `fileAttente` est rangée localement et
   renvoyée plus tard (voir horsligne.js). */
import { enfiler, rejouer as rejouerFile } from "./horsligne.js";

const CLE_ACCES = "bg_acces";
const CLE_RAFRAICHISSEMENT = "bg_rafraichissement";

export const jetons = {
  acces: () => localStorage.getItem(CLE_ACCES),
  rafraichissement: () => localStorage.getItem(CLE_RAFRAICHISSEMENT),
  enregistrer(acces, rafraichissement) {
    localStorage.setItem(CLE_ACCES, acces);
    if (rafraichissement) localStorage.setItem(CLE_RAFRAICHISSEMENT, rafraichissement);
  },
  effacer() {
    localStorage.removeItem(CLE_ACCES);
    localStorage.removeItem(CLE_RAFRAICHISSEMENT);
  },
};

export class ErreurApi extends Error {
  constructor(message, statut, details) {
    super(message);
    this.statut = statut;
    this.details = details;
  }
}

function messageLisible(statut, corps) {
  /* L'API renvoie trois formes : une chaîne, une liste de messages sans
     champ (« Stock insuffisant : … »), ou un objet champ → messages. La
     liste doit être traitée avant l'objet : sans cela, Object.entries la
     numérote et l'écran affichait « 0 : Stock insuffisant… ». */
  if (Array.isArray(corps)) return corps.join(" ");
  if (typeof corps === "string") return corps;
  if (corps && typeof corps === "object") {
    if (corps.detail) return corps.detail;
    if (Array.isArray(corps.non_field_errors)) return corps.non_field_errors.join(" ");
    const premier = Object.entries(corps)[0];
    if (premier) {
      const [champ, valeur] = premier;
      const texte = Array.isArray(valeur) ? valeur.join(" ") : String(valeur);
      return champ === "non_field_errors" ? texte : `${champ} : ${texte}`;
    }
  }
  if (statut === 401) return "Session expirée, reconnectez-vous.";
  if (statut === 403) return "Votre rôle ne permet pas cette action.";
  if (statut === 404) return "Élément introuvable.";
  return `Erreur ${statut}.`;
}

async function renouveler() {
  const refresh = jetons.rafraichissement();
  if (!refresh) return false;
  const reponse = await fetch("/api/auth/token/refresh/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  });
  if (!reponse.ok) return false;
  const donnees = await reponse.json();
  jetons.enregistrer(donnees.access);
  return true;
}

function erreurHorsLigne(message) {
  const probleme = new ErreurApi(message, 0);
  probleme.horsLigne = true;
  return probleme;
}

async function envoyer(chemin, options, dejaRenouvele = false) {
  const entetes = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    entetes["Content-Type"] = "application/json";
  }
  const acces = jetons.acces();
  if (acces) entetes.Authorization = `Bearer ${acces}`;

  let reponse;
  try {
    reponse = await fetch(chemin, { ...options, headers: entetes });
  } catch {
    /* fetch ne lève que sur un problème de réseau : coupure, DNS, serveur
       injoignable. Un refus du serveur passe par un code HTTP, pas par ici. */
    if (options.fileAttente) {
      enfiler({ chemin, methode: options.method, donnees: options.corpsOriginal,
                libelle: options.libelle || chemin });
      throw erreurHorsLigne("Pas de réseau : la saisie est en attente et "
                            + "partira au retour de la connexion.");
    }
    throw erreurHorsLigne("Serveur injoignable. Vérifiez la connexion.");
  }

  if (reponse.status === 401 && !dejaRenouvele && jetons.rafraichissement()) {
    if (await renouveler()) return envoyer(chemin, options, true);
    jetons.effacer();
  }

  // Réponse binaire (PDF, Excel, CSV) : on rend la réponse telle quelle,
  // mais seulement après être passé par le renouvellement ci-dessus.
  if (options.brut) {
    if (!reponse.ok) {
      throw new ErreurApi(messageLisible(reponse.status, null), reponse.status);
    }
    return reponse;
  }

  if (reponse.status === 204) return null;

  const type = reponse.headers.get("content-type") || "";
  const corps = type.includes("application/json") ? await reponse.json() : await reponse.text();

  if (!reponse.ok) throw new ErreurApi(messageLisible(reponse.status, corps), reponse.status, corps);
  return corps;
}

function versRequete(parametres = {}) {
  const requete = new URLSearchParams();
  Object.entries(parametres).forEach(([cle, valeur]) => {
    if (valeur !== undefined && valeur !== null && valeur !== "") requete.set(cle, valeur);
  });
  const texte = requete.toString();
  return texte ? `?${texte}` : "";
}

export const api = {
  lire: (chemin, parametres) => envoyer(`/api${chemin}${versRequete(parametres)}`, { method: "GET" }),
  creer: (chemin, donnees, options = {}) =>
    envoyer(`/api${chemin}`, { method: "POST", body: JSON.stringify(donnees),
                               corpsOriginal: donnees, ...options }),
  modifier: (chemin, donnees, options = {}) =>
    envoyer(`/api${chemin}`, { method: "PATCH", body: JSON.stringify(donnees),
                               corpsOriginal: donnees, ...options }),
  envoyerFichier: (chemin, formulaire) =>
    envoyer(`/api${chemin}`, { method: "POST", body: formulaire }),
  modifierFichier: (chemin, formulaire) =>
    envoyer(`/api${chemin}`, { method: "PATCH", body: formulaire }),

  /* Télécharge un fichier (facture, gabarit, export) et le remet au
     navigateur. Passe par `envoyer` pour profiter du renouvellement du jeton :
     un export lancé après cinq minutes de travail échouait autrement. */
  async telecharger(chemin, nom) {
    const reponse = await envoyer(`/api${chemin}`, { method: "GET", brut: true });
    const blob = await reponse.blob();
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(blob);
    lien.download = nom;
    document.body.appendChild(lien);
    lien.click();
    lien.remove();
    URL.revokeObjectURL(lien.href);
  },

  /* Renvoie les saisies mises en attente pendant une coupure. */
  rejouerFileAttente: () => rejouerFile((entree) => envoyer(entree.chemin, {
    method: entree.methode,
    body: JSON.stringify(entree.donnees),
  })),

  async connexion(identifiant, motDePasse) {
    const reponse = await fetch("/api/auth/token/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: identifiant, password: motDePasse }),
    });
    if (!reponse.ok) {
      throw new ErreurApi("Identifiant ou mot de passe incorrect.", reponse.status);
    }
    const donnees = await reponse.json();
    jetons.enregistrer(donnees.access, donnees.refresh);
    return donnees;
  },
};
