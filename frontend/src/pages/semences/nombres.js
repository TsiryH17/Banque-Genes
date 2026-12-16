/* Écriture française des nombres dans l'espace semences.

   Les valeurs arrivent de l'API en texte décimal anglais (« 49.5 »). Les
   afficher telles quelles donnerait « 49.5 % » sur un écran par ailleurs
   entièrement en français, et « 5048.49 kg » là où on lit « 5 048,49 kg ». */

export function nombre(valeur, decimales = 2) {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  const valeurNumerique = Number(valeur);
  if (Number.isNaN(valeurNumerique)) return String(valeur);
  return valeurNumerique.toLocaleString("fr-FR", {
    maximumFractionDigits: decimales,
  });
}

export function kilos(valeur, decimales = 2) {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  return `${nombre(valeur, decimales)} kg`;
}

export function pourcent(valeur, decimales = 1) {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  return `${nombre(valeur, decimales)} %`;
}
