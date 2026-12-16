/* Géométrie d'un contour [[latitude, longitude], …], côté navigateur.

   Même formule que apps/semences/geo.py (excès sphérique) : la surface
   affichée pendant le tracé est celle que le serveur enregistrera. */

const RAYON_TERRE_M = 6371008.8;
const rad = (degres) => (degres * Math.PI) / 180;

export function surfaceHa(contour) {
  if (!contour || contour.length < 3) return 0;
  const points = contour.map(([la, lo]) => [rad(Number(la)), rad(Number(lo))]);
  points.push(points[0]);
  let total = 0;
  for (let i = 0; i < points.length - 1; i += 1) {
    const [la1, lo1] = points[i];
    const [la2, lo2] = points[i + 1];
    total += (lo2 - lo1) * (2 + Math.sin(la1) + Math.sin(la2));
  }
  return (Math.abs(total) * RAYON_TERRE_M ** 2) / 2 / 10_000;
}

export function centre(contour) {
  if (!contour?.length) return null;
  const n = contour.length;
  return [contour.reduce((t, p) => t + Number(p[0]), 0) / n,
          contour.reduce((t, p) => t + Number(p[1]), 0) / n];
}

/* Ce que vaut un pixel au sol, à ce zoom et à cette latitude. */
export function metresParPixel(zoom, latitude) {
  return (40075016.686 * Math.cos(rad(latitude))) / 2 ** (zoom + 8);
}

export function hectares(valeur) {
  const v = Number(valeur);
  if (!Number.isFinite(v)) return "—";
  return `${v.toLocaleString("fr-FR", {
    maximumFractionDigits: v < 10 ? 2 : 1, minimumFractionDigits: v < 10 ? 2 : 1 })} ha`;
}
