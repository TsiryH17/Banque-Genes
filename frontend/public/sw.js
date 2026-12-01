/* Agent de service : permet d'ouvrir l'application sans réseau.

   Trois règles, et rien de plus — un cache trop malin finit par servir des
   données périmées sans qu'on sache pourquoi :

   1. la coquille de l'application (page et fichiers compilés) : cache d'abord,
      ces fichiers portent une empreinte dans leur nom et ne changent jamais
      sous le même nom ;
   2. les lectures de l'API : réseau d'abord, copie en cache, et c'est cette
      copie qui s'affiche quand la connexion manque ;
   3. les écritures : jamais interceptées. La file d'attente de l'application
      s'en charge, elle seule sait ce qui peut être rejoué.
*/

const VERSION = "bg-v1";
const COQUILLE = `${VERSION}-coquille`;
const DONNEES = `${VERSION}-donnees`;

self.addEventListener("install", (evenement) => {
  evenement.waitUntil(
    caches.open(COQUILLE).then((cache) => cache.addAll(["/", "/index.html"]))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (evenement) => {
  evenement.waitUntil(
    caches.keys()
      .then((noms) => Promise.all(
        noms.filter((nom) => !nom.startsWith(VERSION)).map((nom) => caches.delete(nom))))
      .then(() => self.clients.claim())
  );
});

async function cacheDAbord(requete, nomCache) {
  const cache = await caches.open(nomCache);
  const connu = await cache.match(requete);
  if (connu) return connu;
  const reponse = await fetch(requete);
  if (reponse.ok) cache.put(requete, reponse.clone());
  return reponse;
}

async function reseauDAbord(requete, nomCache) {
  const cache = await caches.open(nomCache);
  try {
    const reponse = await fetch(requete);
    if (reponse.ok) cache.put(requete, reponse.clone());
    return reponse;
  } catch (panne) {
    const connu = await cache.match(requete);
    if (connu) return connu;
    throw panne;
  }
}

self.addEventListener("fetch", (evenement) => {
  const requete = evenement.request;
  if (requete.method !== "GET") return;

  const adresse = new URL(requete.url);
  if (adresse.origin !== self.location.origin) return;

  // Jamais de cache sur l'authentification : un jeton périmé servi depuis le
  // cache produit des erreurs incompréhensibles.
  if (adresse.pathname.startsWith("/api/auth/")) return;

  if (requete.mode === "navigate") {
    evenement.respondWith(
      fetch(requete).catch(() => caches.match("/index.html")));
    return;
  }

  if (adresse.pathname.startsWith("/assets/")) {
    evenement.respondWith(cacheDAbord(requete, COQUILLE));
    return;
  }

  if (adresse.pathname.startsWith("/api/")) {
    evenement.respondWith(reseauDAbord(requete, DONNEES));
  }
});
