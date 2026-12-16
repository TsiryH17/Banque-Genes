import { useEffect, useState } from "react";
import { useApi } from "../../composants/useApi.js";
import "./semences.css";

/* Choix d'une zone du découpage administratif, en cascade.

   Quatre menus plutôt qu'une liste unique : le pays compte des dizaines de
   milliers de fokontany, et une liste déroulante de cette taille ne se
   parcourt pas. En descendant région → district → commune → fokontany, on
   n'a jamais plus de quelques dizaines de choix sous les yeux.

   La valeur retenue est le niveau le plus fin atteint. S'arrêter à la commune
   est permis — tous les fokontany ne sont pas toujours chargés — mais pas de
   s'arrêter à la région ou au district : situer une parcelle dans un
   territoire de plusieurs milliers de kilomètres carrés rendrait inopérant
   tout contrôle de position. */

const NIVEAUX = [
  ["REGION", "Région"],
  ["DISTRICT", "District"],
  ["COMMUNE", "Commune"],
  ["FOKONTANY", "Fokontany"],
];

export default function ChoixZone({ valeur, onChange, obligatoire = false }) {
  const [chemin, setChemin] = useState({});
  const { donnees: zoneChoisie } = useApi(valeur ? `/zones/${valeur}/` : "");

  /* Reconstituer la cascade quand on arrive avec une zone déjà enregistrée :
     sans cela, modifier une parcelle repartait de zéro et il fallait
     retrouver sa commune à la main. */
  useEffect(() => {
    if (!zoneChoisie?.chemin) return;
    const morceaux = zoneChoisie.chemin.split(" · ").reverse();
    setChemin((actuel) => (actuel.prerempli ? actuel : {
      prerempli: true, noms: morceaux,
    }));
  }, [zoneChoisie]);

  return (
    <div className="pile" style={{ gap: 10 }}>
      <div className="grille-formulaire">
        {NIVEAUX.map(([niveau, libelle], rang) => (
          <Niveau key={niveau} niveau={niveau} libelle={libelle}
                  parent={rang === 0 ? null : chemin[NIVEAUX[rang - 1][0]]}
                  premier={rang === 0}
                  valeur={chemin[niveau] || ""}
                  onChange={(id) => {
                    // Changer un échelon vide tout ce qui est en dessous :
                    // garder l'ancienne commune sous un nouveau district
                    // produirait un rattachement faux et silencieux.
                    const suite = { ...chemin, [niveau]: id };
                    NIVEAUX.slice(rang + 1).forEach(([suivant]) => {
                      delete suite[suivant];
                    });
                    setChemin(suite);
                    const retenu = [...NIVEAUX].reverse()
                      .map(([n]) => suite[n]).find(Boolean);
                    const fin = [...NIVEAUX].reverse()
                      .find(([n]) => suite[n]);
                    onChange(fin && ["COMMUNE", "FOKONTANY"].includes(fin[0])
                      ? retenu : null);
                  }} />
        ))}
      </div>
      <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
        {valeur
          ? `Parcelle rattachée à ${zoneChoisie?.chemin || "la zone choisie"}.`
          : obligatoire
            ? "Descendez au moins jusqu'à la commune."
            : "Facultatif, mais sans zone aucun contrôle de localisation n'est possible."}
      </span>
    </div>
  );
}

function Niveau({ niveau, libelle, parent, premier, valeur, onChange }) {
  const actif = premier || Boolean(parent);
  const { donnees } = useApi(actif ? "/zones/" : "", {
    niveau, parent: premier ? "" : parent, page_size: 500, ordering: "nom",
  });
  const options = donnees?.results || [];

  return (
    <label className="pile" style={{ gap: 5 }}>
      <span className="etiquette">{libelle}</span>
      {/* Libellé explicite : l'intitulé visible est rendu en majuscules par
          la feuille de style, ce qui brouille le nom lu par les lecteurs
          d'écran. Celui-ci reste écrit comme il se prononce. */}
      <select className="champ" value={valeur} disabled={!actif}
              aria-label={`Zone — ${libelle}`}
              onChange={(e) => onChange(e.target.value || null)}>
        <option value="">
          {!actif ? `Choisissez d'abord le niveau au-dessus`
                  : options.length ? "—" : "aucune zone chargée"}
        </option>
        {options.map((zone) => (
          <option key={zone.id} value={zone.id}>{zone.nom}</option>
        ))}
      </select>
    </label>
  );
}
