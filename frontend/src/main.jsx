import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { FournisseurAuth } from "./api/Authentification.jsx";
import { FournisseurLangue } from "./public/langue.jsx";
import "./styles/theme.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <FournisseurLangue>
        <FournisseurAuth>
          <App />
        </FournisseurAuth>
      </FournisseurLangue>
    </BrowserRouter>
  </React.StrictMode>
);

/* Agent de service : seulement sur le site compilé. En développement, Vite
   recharge les modules à chaud et un cache intermédiaire sème la confusion. */
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      /* Pas d'agent de service : l'application fonctionne, sans le hors-ligne. */
    });
  });
}
