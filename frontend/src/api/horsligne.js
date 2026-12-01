/* Travailler sans réseau.

   Les stations hors d'Antananarivo n'ont pas toujours de connexion. Plutôt
   que de perdre une saisie, on la range dans une file d'attente locale et on
   la renvoie quand le réseau revient.

   Principe tenu de bout en bout : on ne fait jamais croire qu'une saisie est
   enregistrée au serveur alors qu'elle attend. L'écran dit « en attente »,
   et le compteur reste visible tant que la file n'est pas vide. */

const CLE = "bg_file_attente";
const EVENEMENT = "file-attente-modifiee";

function lire() {
  try {
    return JSON.parse(localStorage.getItem(CLE) || "[]");
  } catch {
    return [];
  }
}

function ecrire(file) {
  localStorage.setItem(CLE, JSON.stringify(file));
  window.dispatchEvent(new CustomEvent(EVENEMENT));
}

export function fileAttente() {
  return lire();
}

export function enfiler({ chemin, methode, donnees, libelle }) {
  const file = lire();
  file.push({
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    chemin, methode, donnees, libelle,
    cree_le: new Date().toISOString(),
    erreur: null,
  });
  ecrire(file);
  return file[file.length - 1];
}

export function retirer(id) {
  ecrire(lire().filter((entree) => entree.id !== id));
}

export function viderEchecs() {
  ecrire(lire().filter((entree) => !entree.erreur));
}

export function surChangement(reaction) {
  window.addEventListener(EVENEMENT, reaction);
  window.addEventListener("online", reaction);
  window.addEventListener("offline", reaction);
  return () => {
    window.removeEventListener(EVENEMENT, reaction);
    window.removeEventListener("online", reaction);
    window.removeEventListener("offline", reaction);
  };
}

/* Renvoie les saisies en attente, dans l'ordre où elles ont été faites.
   Une entrée refusée par le serveur (stock devenu insuffisant, doublon…)
   n'est pas supprimée : elle reste visible avec son motif, pour que
   quelqu'un décide. Une entrée qui échoue faute de réseau est laissée en
   place et on s'arrête là : inutile d'essayer les suivantes. */
export async function rejouer(envoyerUneFois) {
  const file = lire();
  let envoyees = 0;

  for (const entree of file) {
    if (entree.erreur) continue;
    try {
      await envoyerUneFois(entree);
      retirer(entree.id);
      envoyees += 1;
    } catch (probleme) {
      if (probleme?.horsLigne) break;
      const courante = lire();
      const cible = courante.find((e) => e.id === entree.id);
      if (cible) {
        cible.erreur = probleme?.message || "Refusé par le serveur.";
        ecrire(courante);
      }
    }
  }
  return envoyees;
}
