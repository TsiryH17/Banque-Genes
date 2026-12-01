import { useState } from "react";
import { useLangue } from "./langue.jsx";

/* La facture est protégée par le couple numéro + téléphone : on la récupère
   puis on la remet au navigateur, un simple lien ne suffirait pas. */
export default function BoutonFacture({ numero, telephone, variante = "" }) {
  const { t } = useLangue();
  const [occupe, setOccupe] = useState(false);
  const [erreur, setErreur] = useState(false);

  async function telecharger() {
    setOccupe(true);
    setErreur(false);
    try {
      const requete = new URLSearchParams({ telephone, pdf: "1" });
      const reponse = await fetch(
        `/api/boutique/suivi/${encodeURIComponent(numero)}/?${requete}`);
      if (!reponse.ok) throw new Error();
      const blob = await reponse.blob();
      const lien = document.createElement("a");
      lien.href = URL.createObjectURL(blob);
      lien.download = `facture_${numero}.pdf`;
      lien.click();
      URL.revokeObjectURL(lien.href);
    } catch {
      setErreur(true);
    } finally {
      setOccupe(false);
    }
  }

  return (
    <button type="button" className={`site-bouton ${variante}`} onClick={telecharger}
      disabled={occupe}>
      {occupe ? "…" : erreur ? "↻" : ""} {t("confirmation.facture")}
    </button>
  );
}
