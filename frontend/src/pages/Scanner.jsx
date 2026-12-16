import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import * as Icone from "../composants/Icones.jsx";

/* Scan des étiquettes.
   Deux lecteurs, dans cet ordre : BarcodeDetector quand le navigateur l'offre
   (Chrome Android, le cas courant en station), sinon jsQR qui fonctionne
   partout, iPhone compris. Et toujours la saisie manuelle : une caméra sale,
   une étiquette givrée, et le scan ne donne rien. */

function useLecteur() {
  const [lecteur, setLecteur] = useState(null);
  useEffect(() => {
    let vivant = true;
    (async () => {
      if ("BarcodeDetector" in window) {
        try {
          const formats = await window.BarcodeDetector.getSupportedFormats();
          if (formats.includes("qr_code")) {
            const detecteur = new window.BarcodeDetector({ formats: ["qr_code"] });
            if (vivant) setLecteur({ nom: "navigateur", lire: async (video) => {
              const codes = await detecteur.detect(video);
              return codes[0]?.rawValue || null;
            }});
            return;
          }
        } catch { /* on passe à jsQR */ }
      }
      const { default: jsQR } = await import("jsqr");
      const toile = document.createElement("canvas");
      if (vivant) setLecteur({ nom: "jsQR", lire: (video) => {
        if (!video.videoWidth) return null;
        toile.width = video.videoWidth;
        toile.height = video.videoHeight;
        const pinceau = toile.getContext("2d", { willReadFrequently: true });
        pinceau.drawImage(video, 0, 0, toile.width, toile.height);
        const image = pinceau.getImageData(0, 0, toile.width, toile.height);
        return jsQR(image.data, image.width, image.height)?.data || null;
      }});
    })();
    return () => { vivant = false; };
  }, []);
  return lecteur;
}

export default function Scanner() {
  const naviguer = useNavigate();
  const lecteur = useLecteur();
  const video = useRef(null);
  const flux = useRef(null);
  const [camera, setCamera] = useState("arret");   // arret | demande | marche | refus
  const [saisie, setSaisie] = useState("");
  const [message, setMessage] = useState("");
  const [trouve, setTrouve] = useState(null);
  const [occupe, setOccupe] = useState(false);

  const resoudre = useCallback(async (code) => {
    if (!code || occupe) return;
    setOccupe(true);
    setMessage("");
    try {
      const reponse = await api.lire("/recherche-code/", { code });
      setTrouve(reponse);
      if (navigator.vibrate) navigator.vibrate(60);
      arreter();
      naviguer(reponse.type === "accession"
        ? `/admin/accessions/${reponse.id}`
        : `/admin/accessions/${reponse.accession_id}`);
    } catch (erreur) {
      setMessage(erreur.message || "Code inconnu.");
      setTrouve(null);
    } finally {
      setOccupe(false);
    }
  }, [naviguer, occupe]);

  function arreter() {
    if (video.current) video.current.srcObject = null;
    flux.current?.getTracks().forEach((piste) => piste.stop());
    flux.current = null;
    setCamera("arret");
  }

  async function demarrer() {
    setCamera("demande");
    setMessage("");
    try {
      flux.current = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } }, audio: false });
      // Le flux est branché par l'effet ci-dessous, pas ici : la balise
      // <video> n'existe qu'une fois l'état passé à « marche ».
      setCamera("marche");
    } catch {
      setCamera("refus");
      setMessage("La caméra n'est pas accessible. Autorisez-la dans le navigateur, "
                 + "ou saisissez le code à la main.");
    }
  }

  /* Brancher le flux depuis demarrer() ne marchait pas : la balise <video>
     n'est rendue que lorsque l'état vaut « marche », donc video.current valait
     encore null au moment de l'affectation. Résultat, un rectangle noir et une
     caméra allumée pour rien. L'affectation se fait donc après le rendu. */
  useEffect(() => {
    if (camera !== "marche") return undefined;
    const element = video.current;
    if (!element || !flux.current) return undefined;
    element.srcObject = flux.current;
    element.play().catch(() => {
      setMessage("La caméra s'est ouverte mais l'image ne démarre pas. "
                 + "Saisissez le code à la main.");
    });
    // Une caméra qui n'envoie jamais d'image laisserait un carré noir muet.
    const alerte = setTimeout(() => {
      if (!element.videoWidth) {
        setMessage("La caméra ne renvoie aucune image. Vérifiez qu'aucune autre "
                   + "application ne l'utilise, ou saisissez le code à la main.");
      }
    }, 4000);
    return () => clearTimeout(alerte);
  }, [camera]);

  useEffect(() => () => arreter(), []);

  useEffect(() => {
    if (camera !== "marche" || !lecteur) return undefined;
    let actif = true;
    const minuteur = setInterval(async () => {
      if (!actif || !video.current) return;
      try {
        const code = await lecteur.lire(video.current);
        if (code && actif) resoudre(code);
      } catch { /* image illisible : on retente au tour suivant */ }
    }, 350);
    return () => { actif = false; clearInterval(minuteur); };
  }, [camera, lecteur, resoudre]);

  const securise = window.isSecureContext;

  return (
    <div className="grille">
      <section className="panneau" style={{ gridColumn: "span 12", padding: 22 }}>
        <h1>Scanner une étiquette</h1>
        <p style={{ maxWidth: 620, color: "var(--encre-douce)" }}>
          Visez le QR code imprimé sur le sachet ou le bac. La fiche s'ouvre
          toute seule. Les mains prises, c'est plus sûr que de taper un numéro.
        </p>

        {!securise && (
          <p className="message-erreur">
            La caméra n'est utilisable qu'en HTTPS, ou depuis cet ordinateur en
            localhost. Sur un téléphone, il faudra que le site soit publié en
            HTTPS. La saisie manuelle fonctionne partout.
          </p>
        )}

        <div className="ligne" style={{ gap: 10, flexWrap: "wrap", marginTop: 12 }}>
          {camera !== "marche" ? (
            <button className="bouton" onClick={demarrer} disabled={camera === "demande"}>
              {camera === "demande" ? "Ouverture de la caméra…" : "Ouvrir la caméra"}
            </button>
          ) : (
            <button className="bouton bouton-secondaire" onClick={arreter}>
              <Icone.Arreter size={18} /> Arrêter la caméra
            </button>
          )}
        </div>

        {camera === "marche" && (
          <div className="viseur">
            <video ref={video} playsInline muted />
            <div className="viseur-cadre" />
          </div>
        )}

        <form
          onSubmit={(e) => { e.preventDefault(); resoudre(saisie.trim()); }}
          style={{ marginTop: 20, maxWidth: 420 }}
        >
          <label htmlFor="code-manuel">Ou saisissez le code</label>
          <div className="ligne" style={{ gap: 8 }}>
            <input id="code-manuel" className="champ" value={saisie} autoComplete="off"
                   placeholder="RIZ-01266 ou L-2019-01"
                   onChange={(e) => setSaisie(e.target.value)} />
            <button className="bouton" disabled={!saisie.trim() || occupe}>Ouvrir <Icone.Ouvrir size={16} /></button>
          </div>
        </form>

        {message && <p className="message-erreur" style={{ marginTop: 14 }}>{message}</p>}
        {trouve && <p style={{ marginTop: 14 }}>Trouvé : {trouve.libelle}</p>}

        {lecteur && (
          <p style={{ marginTop: 18, fontSize: 13, color: "var(--encre-douce)" }}>
            Lecteur : {lecteur.nom === "navigateur"
              ? "intégré au navigateur" : "jsQR (compatible iPhone)"}.
          </p>
        )}
      </section>
    </div>
  );
}
