/* Ce que dit le panneau de description de chaque liste.

   Une fonction par sorte de ligne : elle reçoit la ligne (et, quand la liste
   l'a demandé, la fiche complète chargée depuis l'API) et rend le contenu du
   panneau — un titre, une phrase qui résume, des champs rangés par thème,
   et les gestes possibles. Regroupées ici pour que toutes les descriptions
   parlent la même langue : mêmes dates, mêmes unités, mêmes pastilles. */

import * as Icone from "./Icones.jsx";

export const date = (v) => (v ? new Date(v).toLocaleDateString("fr-FR") : null);
export const dateLongue = (v) => (v ? new Date(v).toLocaleDateString("fr-FR",
  { day: "numeric", month: "long", year: "numeric" }) : null);
export const dateHeure = (v) => (v ? new Date(v).toLocaleString("fr-FR",
  { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : null);
export const ariary = (v) => (v == null || v === "" ? null
  : `${Number(v).toLocaleString("fr-FR", { maximumFractionDigits: 0 })} Ar`);
export const nb = (v, unite = "", decimales = 2) => (v == null || v === "" ? null
  : `${Number(v).toLocaleString("fr-FR", { maximumFractionDigits: decimales })}${unite ? ` ${unite}` : ""}`);
const ouiNon = (v) => (v == null ? null : v ? "Oui" : "Non");
const code = (v) => (v ? <span className="code">{v}</span> : null);
const pastille = (classe, texte) => <span className={`pastille ${classe}`}>{texte}</span>;

/* --- Collection ------------------------------------------------------------ */

export function decrireAccession(a, d) {
  const f = d || a;
  const lots = d?.lots || [];
  return {
    titre: f.nom_accession || f.taxon_nom,
    sousTitre: [f.numero, f.taxon_nom, f.site_nom].filter(Boolean).join(" · "),
    statut: <>
      {f.alerte_viabilite && pastille("pastille-corail", "À régénérer")}
      {f.visible_catalogue && pastille("pastille-violet", "Publiée")}
      {f.statut === "HISTORIQUE" && pastille("pastille-neutre", "Historique")}
    </>,
    sections: [
      { titre: "Identification", champs: [
        ["Numéro", code(f.numero)], ["Taxon", <em>{f.taxon_nom}</em>],
        ["Domaine", f.domaine_libelle], ["Culture", f.culture],
        ["Statut biologique", f.statut_biologique_libelle], ["Pays d'origine", f.pays_origine],
      ] },
      { titre: "Origine", champs: [
        ["Lieu de collecte", f.lieu_collecte],
        ["Coordonnées", f.latitude != null && f.longitude != null
          ? `${Number(f.latitude).toFixed(5)}, ${Number(f.longitude).toFixed(5)}` : null],
        ["Altitude", nb(f.altitude, "m", 0)], ["Acquise le", date(f.date_acquisition)],
      ] },
      { titre: "Conservation", champs: [
        ["Type", f.type_conservation_libelle], ["Duplication de sécurité", f.duplication_site],
        ["Seuil de germination", nb(f.seuil_germination, "%", 0)],
        ["Disponible à la distribution", ouiNon(f.disponible_distribution)],
        ["Lots", d ? lots.length : f.nombre_lots],
      ] },
      lots.length > 0 && { titre: "Lots", large: true, champs: lots.slice(0, 6).map((lot) => [
        `${lot.code} · ${lot.usage_libelle}`,
        <>{nb(lot.quantite, lot.unite_libelle)}
          {lot.dernier_taux != null && (
            <span style={{ color: lot.sous_seuil_viabilite ? "var(--corail-clair)" : "var(--menthe)" }}>
              {" "}· {lot.dernier_taux} % de germination</span>)}
          {lot.emplacement_chemin && <span style={{ color: "var(--texte-faible)" }}> · {lot.emplacement_chemin}</span>}
        </>]) },
    ].filter(Boolean),
    resume: f.observations || null,
    actions: [
      { libelle: "Ouvrir la fiche complète", Icone: Icone.Ouvrir,
        vers: `/admin/accessions/${a.id}`, principal: true },
    ],
  };
}

export function decrireLot(lot) {
  return {
    titre: `Lot ${lot.code}`,
    sousTitre: [lot.accession_numero, lot.usage_libelle].filter(Boolean).join(" · "),
    statut: lot.bloque ? pastille("pastille-corail", "Bloqué — sous le seuil")
                       : pastille("pastille-menthe", "Disponible"),
    resume: lot.bloque
      ? "Ce lot germe sous le seuil fixé pour son espèce : il ne sort plus tant qu'une régénération ne l'a pas remplacé."
      : null,
    sections: [
      { titre: "Stock", champs: [
        ["Quantité", nb(lot.quantite, lot.unite_libelle)], ["Usage", lot.usage_libelle],
        ["Emplacement", lot.emplacement_chemin], ["Accession", code(lot.accession_numero)],
      ] },
      { titre: "Viabilité", champs: [
        ["Dernière germination", lot.dernier_taux != null ? `${lot.dernier_taux} %` : "jamais testée"],
        ["Dernier test", date(lot.date_dernier_test) || "jamais"],
      ] },
    ],
    actions: [
      { libelle: "Voir l'accession", Icone: Icone.Accession,
        vers: `/admin/accessions/${lot.accession}`, principal: true },
      { libelle: "Traçabilité de ce lot", Icone: Icone.Tracabilite,
        vers: `/admin/semences/tracabilite?search=${encodeURIComponent(lot.code)}` },
    ],
  };
}

export function decrireRegeneration(c, statuts) {
  const etat = statuts?.find(([codeStatut]) => codeStatut === c.statut);
  return {
    titre: `Régénération ${c.accession_numero}`,
    sousTitre: `Campagne ${c.campagne} · lot source ${c.lot_source_code}`,
    statut: pastille(etat ? etat[2] : "pastille-neutre", etat ? etat[1] : c.statut),
    sections: [
      { titre: "Calendrier", champs: [
        ["Semis", date(c.date_semis) || "à venir"], ["Récolte", date(c.date_recolte) || "à venir"],
      ] },
      { titre: "Résultat", champs: [
        ["Quantité récoltée", c.quantite_recoltee ? nb(c.quantite_recoltee) : "—"],
        ["Lot produit", code(c.lot_produit_code)], ["Lieu", c.lieu || c.parcelle],
        ["Remarques", c.remarques || c.observations],
      ] },
    ],
    actions: [
      c.accession && { libelle: "Voir l'accession", Icone: Icone.Accession,
                       vers: `/admin/accessions/${c.accession}`, principal: true },
    ],
  };
}

export function decrireObservation(o) {
  return {
    titre: o.descripteur_libelle,
    sousTitre: [o.campagne && `campagne ${o.campagne}`, date(o.date)].filter(Boolean).join(" · "),
    sections: [{ champs: [
      ["Valeur", <strong>{o.valeur}{o.unite ? ` ${o.unite}` : ""}</strong>],
      ["Campagne", o.campagne], ["Date", date(o.date)],
      ["Observateur", o.observateur_nom || o.observateur],
      ["Remarque", o.remarque || o.commentaire],
    ] }],
  };
}

/* --- Boutique -------------------------------------------------------------- */

export function decrireProduit(p, { peutModifier, modifier } = {}) {
  return {
    titre: p.nom,
    sousTitre: [p.categorie_libelle, p.conditionnement].filter(Boolean).join(" · "),
    statut: <>
      {p.publie ? pastille("pastille-menthe", "Publié") : pastille("pastille-neutre", "Brouillon")}
      {p.precommande && pastille("pastille-ambre", "Précommande")}
      {!p.precommande && !p.en_stock && pastille("pastille-corail", "Rupture")}
    </>,
    resume: p.description || null,
    sections: [
      { titre: "Vente", champs: [
        ["Prix", ariary(p.prix)], ["Conditionnement", p.conditionnement],
        ["Stock disponible", p.precommande ? "en précommande"
          : p.stock_disponible == null ? "—" : `${p.stock_disponible} unité(s)`],
      ] },
      { titre: "Origine", champs: [
        ["Accession", code(p.accession_numero)], ["Lot prélevé", code(p.lot_code)],
      ] },
    ],
    actions: [
      peutModifier && { libelle: "Modifier le produit", Icone: Icone.Modifier,
                        onClick: modifier, principal: true },
      p.accession && { libelle: "Voir l'accession", Icone: Icone.Accession,
                       vers: `/admin/accessions/${p.accession}` },
    ],
  };
}

/* --- Administration -------------------------------------------------------- */

export function decrireCompte(c, { modifier, reinitialiser, peutModifier } = {}) {
  const perimetre = c.role === "ADMIN" || c.role === "DIRECTION"
    ? "Tous les sites et domaines"
    : [(c.sites_noms || []).join(", "), (c.domaines || []).join(", ")]
        .filter(Boolean).join(" · ") || "Tous les sites et domaines";
  return {
    titre: c.nom_complet || c.username,
    sousTitre: `${c.role_libelle} · identifiant ${c.username}`,
    statut: <>
      {c.is_active ? pastille("pastille-menthe", "Accès ouvert") : pastille("pastille-neutre", "Accès fermé")}
      {c.doit_changer_mot_de_passe && pastille("pastille-ambre", "Mot de passe à changer")}
    </>,
    sections: [
      { titre: "Accès", champs: [
        ["Rôle", c.role_libelle], ["Périmètre", perimetre],
        ["Dernière connexion", dateHeure(c.last_login) || "jamais"],
        ["Compte créé le", date(c.date_joined)],
      ] },
      { titre: "Contact", champs: [
        ["Courriel", c.email], ["Téléphone", c.telephone], ["Fonction", c.fonction],
      ] },
    ],
    actions: [
      peutModifier && { libelle: "Modifier", Icone: Icone.Modifier, onClick: modifier, principal: true },
      peutModifier && { libelle: "Réinitialiser le mot de passe", Icone: Icone.Cle, onClick: reinitialiser },
    ],
  };
}

export function decrireEntreeJournal(e) {
  const details = Object.entries(e.details || {});
  return {
    titre: e.libelle || e.action_libelle,
    sousTitre: `${dateHeure(e.date)} · ${e.utilisateur_nom || "visiteur"}`,
    statut: pastille("pastille-neutre", e.action_libelle),
    sections: [
      { titre: "Action", champs: [
        ["Par", e.utilisateur_nom || "visiteur non connecté"], ["Le", dateHeure(e.date)],
        ["Objet", e.modele ? <span className="code">{e.modele}{e.objet_id ? ` #${e.objet_id}` : ""}</span> : null],
        ["Adresse IP", e.adresse_ip || e.ip],
      ] },
      details.length > 0 && { titre: "Détails enregistrés", champs: details.map(([cle, valeur]) => [
        cle, typeof valeur === "object" ? JSON.stringify(valeur) : String(valeur)]) },
    ].filter(Boolean),
  };
}

export function decrireReferentiel(ligne, colonnes, titreOnglet) {
  const titre = ligne.nom_scientifique || ligne.nom || ligne.libelle || ligne.chemin || ligne.code;
  const vus = new Set(colonnes.map(([cle]) => cle));
  const autres = Object.entries(ligne)
    .filter(([cle, v]) => !vus.has(cle) && cle !== "id" && !cle.endsWith("_id")
            && v !== null && v !== "" && typeof v !== "object");
  const valeur = (v) => (v === true ? "Oui" : v === false ? "Non" : String(v));
  return {
    titre,
    sousTitre: titreOnglet,
    sections: [
      { champs: colonnes.map(([cle, libelle]) => [libelle, ligne[cle] == null || ligne[cle] === ""
        ? null : valeur(ligne[cle])]) },
      autres.length > 0 && { titre: "Autres informations",
        champs: autres.map(([cle, v]) => [cle.replaceAll("_", " "), valeur(v)]) },
    ].filter(Boolean),
  };
}

export function decrireImport(i) {
  return {
    titre: i.nom_original,
    sousTitre: `${i.type_import === "ACCESSIONS" ? "Accessions" : "Stocks"} · ${dateHeure(i.date)}`,
    statut: pastille(i.lignes_rejetees ? "pastille-ambre" : "pastille-menthe", i.statut_libelle),
    resume: i.lignes_rejetees
      ? `${i.lignes_rejetees} ligne(s) sur ${i.lignes_total} n'ont pas été reprises : le détail des corrections est dans le rapport de l'import.`
      : `Les ${i.lignes_total} lignes lues ont été reprises.`,
    sections: [{ champs: [
      ["Département", i.departement], ["Importé par", i.utilisateur_nom],
      ["Lignes lues", i.lignes_total], ["Acceptées", i.lignes_acceptees],
      ["Rejetées", i.lignes_rejetees],
    ] }],
  };
}

export function decrireRejet(r) {
  return {
    titre: `Ligne ${r.numero_ligne} du fichier`,
    sousTitre: `${r.erreurs.length} point(s) à corriger`,
    sections: [
      { titre: "À corriger", large: true, champs: r.erreurs.map((message, i) => [`Point ${i + 1}`,
        <span style={{ color: "var(--corail-clair)" }}>{message}</span>]) },
      { titre: "Contenu lu dans la ligne", champs: Object.entries(r.donnees)
        .map(([cle, valeur]) => [cle, valeur ? String(valeur) : "vide"]) },
    ],
  };
}

/* --- Semences -------------------------------------------------------------- */

export function decrireDemandeSemence(d, { planifier, peutPlanifier } = {}) {
  return {
    titre: d.numero,
    sousTitre: `${d.demandeur}${d.organisme ? ` · ${d.organisme}` : ""}`,
    statut: pastille("pastille-violet", d.statut_libelle),
    resume: `${nb(d.quantite_kg, "kg", 0)} de ${d.accession_nom || d.accession_numero}`
      + (d.date_livraison_souhaitee ? `, à livrer le ${dateLongue(d.date_livraison_souhaitee)}.` : "."),
    sections: [
      { titre: "Commande", champs: [
        ["Variété", <>{code(d.accession_numero)} {d.accession_nom}</>],
        ["Quantité", nb(d.quantite_kg, "kg", 0)], ["Génération voulue", d.generation_libelle],
        ["Campagne", d.campagne], ["Livraison souhaitée", dateLongue(d.date_livraison_souhaitee)],
      ] },
      { titre: "Demandeur", champs: [
        ["Nom", d.demandeur], ["Organisme", d.organisme], ["Contact", d.contact],
        ["Enregistrée le", date(d.date_demande || d.cree_le)],
      ] },
      d.remarques && { titre: "Remarques", champs: [["", d.remarques]] },
    ].filter(Boolean),
    actions: [
      d.plan && { libelle: "Ouvrir le plan", Icone: Icone.Multiplication,
                  vers: `/admin/semences/plans/${d.plan}`, principal: true },
      !d.plan && peutPlanifier && d.filiere !== "RENTE" && {
        libelle: "Planifier la multiplication", Icone: Icone.Planifier, onClick: planifier, principal: true },
      { libelle: "Voir la variété", Icone: Icone.Accession, vers: `/admin/accessions/${d.accession}` },
    ],
  };
}

export function decrirePlan(p, detail) {
  const f = detail || p;
  const etapes = detail?.etapes || [];
  return {
    titre: p.numero,
    sousTitre: `${p.accession_nom || p.accession_numero} · campagne ${p.campagne}`,
    statut: pastille("pastille-violet", p.statut_libelle),
    resume: `Objectif ${nb(f.objectif_kg, "kg", 0)}`
      + (f.date_livraison ? `, livraison le ${dateLongue(f.date_livraison)}.` : ", date de livraison non fixée."),
    sections: [
      { titre: "Calcul", champs: [
        ["Objectif", nb(f.objectif_kg, "kg", 0)],
        ["Taux de multiplication", f.facteur_retenu ? `×${nb(f.facteur_retenu)}` : null],
        ["Pré-base à sortir", nb(f.besoin_pre_base_kg, "kg")],
        ["Surface totale", nb(f.surface_totale_ha, "ha")],
        ["Demande", code(f.demande_numero)],
      ] },
      etapes.length > 0 && { titre: "Rangs", large: true, champs: etapes.map((e) => [
        `Rang ${e.rang} · ${e.statut_libelle}`,
        `${nb(e.quantite_semee_kg, "kg")} → ${nb(e.quantite_attendue_kg, "kg")}`
          + (e.parcelle_code ? ` sur ${e.parcelle_code}` : " · parcelle à choisir"),
      ]) },
    ].filter(Boolean),
    actions: [{ libelle: "Ouvrir le plan", Icone: Icone.Ouvrir,
                vers: `/admin/semences/plans/${p.id}`, principal: true }],
  };
}

export function decrireParcelle(p) {
  const dispo = p.disponibilite;
  return {
    titre: `${p.code} — ${p.nom}`,
    sousTitre: [p.fokontany, p.commune, p.district, p.region].filter(Boolean).join(" · ")
      || "lieu non renseigné",
    statut: <>
      {dispo && pastille({ LIBRE: "pastille-menthe", RESERVEE: "pastille-ambre",
                           OCCUPEE: "pastille-violet", INDISPONIBLE: "pastille-neutre" }[dispo.code],
                         dispo.libelle.charAt(0).toUpperCase() + dispo.libelle.slice(1))}
      {p.coherente_avec_zone === false && pastille("pastille-corail", "Position hors de sa zone")}
      {p.releves_hors_parcelle > 0 && pastille("pastille-corail", `${p.releves_hors_parcelle} relevé(s) hors parcelle`)}
    </>,
    sections: [
      { titre: "Terrain", champs: [
        ["Surface déclarée", nb(p.surface_ha, "ha")],
        ["Surface tracée", p.surface_tracee_ha ? nb(p.surface_tracee_ha, "ha") : null],
        ["Exploitant", p.multiplicateur_nom], ["Station", p.site_nom],
        ["Position", p.contour?.length >= 3 ? "contour relevé"
          : p.localisee ? `point ± ${p.rayon_tolerance_m} m` : "aucune"],
      ] },
      { titre: "Activité", champs: [
        ["Cultures en place", p.etapes_en_cours],
        ["Dernier passage", p.dernier_releve
          ? `${date(p.dernier_releve.date)} — ${p.dernier_releve.hors_parcelle
              ? `hors parcelle, ${nb(p.dernier_releve.distance_m, "m", 0)}` : p.dernier_releve.stade}`
          : "jamais"],
        ...(dispo?.occupations || []).map((o) => [
          `${o.plan_numero || "Plan"} · rang ${o.rang}`,
          `${date(o.debut) || "date à fixer"} → ${date(o.fin) || "?"}`]),
      ] },
    ],
    actions: [
      { libelle: "Ouvrir la parcelle", Icone: Icone.Ouvrir,
        vers: `/admin/semences/parcelles/${p.id}`, principal: true },
      { libelle: p.contour?.length >= 3 ? "Retracer le contour" : "Tracer le contour", Icone: Icone.Tracer,
        vers: `/admin/semences/parcelles?vue=carte&tracer=${p.id}` },
    ],
  };
}

export function decrireMouvement(m) {
  const sortieNue = m.type === "SORTIE" && !m.justifie;
  return {
    titre: `${m.type_libelle} · ${nb(m.quantite, m.unite)}`,
    sousTitre: `${dateHeure(m.date)} · ${m.utilisateur_nom || "agent inconnu"}`,
    statut: <>
      {pastille(m.type === "SORTIE" ? "pastille-corail" : m.type === "ENTREE" ? "pastille-menthe" : "pastille-ambre",
                m.type_libelle)}
      {sortieNue && pastille("pastille-corail", "Sans justificatif")}
    </>,
    resume: sortieNue
      ? "Ni pièce, ni bénéficiaire, ni destination : rien ne permet de dire où est passée cette semence."
      : m.motif,
    sections: [
      { titre: "Lot", champs: [
        ["Accession", code(m.accession_numero)], ["Lot", code(m.lot_code)],
        ["Quantité", nb(m.quantite, m.unite)],
        ["Solde après", m.solde_apres != null ? nb(m.solde_apres, m.unite) : "inconnu"],
      ] },
      { titre: "Justification", champs: [
        ["Motif", m.motif],
        ["Bénéficiaire", m.beneficiaire_nom], ["Destination", m.destination],
        ["Pièce", m.reference], ["Rang de multiplication", m.etape_libelle || m.plan_numero],
        ["Agent", m.utilisateur_nom],
      ] },
    ],
  };
}

export function decrireProduitRente(p, { basculer, peutPublier } = {}) {
  return {
    titre: p.nom,
    sousTitre: [p.espece, p.conditionnement, p.accession_numero].filter(Boolean).join(" · "),
    statut: <>
      {p.publie ? pastille("pastille-menthe", "En vente") : pastille("pastille-neutre", "Retiré de la vente")}
      {p.stock != null && !p.en_stock && pastille("pastille-corail", "Rupture")}
    </>,
    sections: [
      { titre: "Stock", champs: [
        ["Stock", p.stock != null ? nb(p.stock, p.unite) : "aucun lot"],
        ["Unités vendables", p.unites_vendables != null ? `${p.unites_vendables} × ${p.conditionnement}` : null],
        ["Prix", ariary(p.prix)],
      ] },
      { titre: "Ventes sur la période", champs: [
        ["Quantité vendue", Number(p.quantite_vendue) > 0 ? nb(p.quantite_vendue, p.unite) : "aucune"],
        ["Commandes", p.commandes], ["Chiffre d'affaires", ariary(p.chiffre_affaires)],
        ["Dernière vente", date(p.derniere_vente) || "—"],
      ] },
    ],
    actions: [
      peutPublier && { libelle: p.publie ? "Retirer de la vente" : "Mettre en vente",
                       Icone: p.publie ? Icone.Refuser : Icone.Valider, onClick: basculer, principal: true },
    ],
  };
}

export function decrireTransaction(t) {
  const detail = t.au_poids ? `${nb(t.grammes, "g", 0)} au poids`
    : `${t.quantite} × ${t.conditionnement} (${nb(t.quantite_consommee, t.unite || "")})`;
  return {
    titre: `${t.commande_numero} · ${ariary(t.montant)}`,
    sousTitre: `${date(t.date)} · ${t.client}`,
    statut: pastille(t.paiement_code === "CONFIRME" ? "pastille-menthe"
      : t.paiement_code === "ECHOUE" ? "pastille-corail" : "pastille-ambre",
      t.paiement === "Aucun" ? "Paiement en attente" : t.paiement),
    sections: [
      { titre: "Vente", champs: [
        ["Produit", t.produit], ["Quantité", detail], ["Montant", ariary(t.montant)],
        ["Commande", <>{code(t.commande_numero)} · {t.statut_commande}</>],
      ] },
      { titre: "Paiement", champs: [
        ["État", t.paiement === "Aucun" ? "en attente" : t.paiement],
        ["Mode", t.mode_paiement || t.paiement_mode], ["Référence", t.reference_paiement],
      ] },
    ],
    actions: [{ libelle: "Ouvrir la commande", Icone: Icone.Commande,
                vers: `/admin/commandes?numero=${t.commande_numero}`, principal: true }],
  };
}

export function decrireBareme(b) {
  return {
    titre: b.accession_numero || b.taxon_nom,
    sousTitre: b.portee === "accession" ? "Barème d'une variété" : "Barème d'une espèce entière",
    statut: pastille("pastille-menthe", `Taux ×${nb(b.facteur)}`),
    resume: `Semer ${nb(b.dose_semis_kg_ha, "kg")} par hectare en rend ${nb(b.rendement_kg_ha, "kg")} ;`
      + ` après ${nb(b.taux_perte_pourcent, "%", 1)} de pertes au conditionnement, chaque kilo semé`
      + ` en donne ${nb(b.facteur)}. Un cycle dure ${b.duree_cycle_jours} jours.`,
    sections: [{ champs: [
      ["Dose de semis", nb(b.dose_semis_kg_ha, "kg/ha")], ["Rendement", nb(b.rendement_kg_ha, "kg/ha")],
      ["Pertes", nb(b.taux_perte_pourcent, "%", 1)], ["Taux de multiplication", `×${nb(b.facteur)}`],
      ["Durée du cycle", `${b.duree_cycle_jours} jours`], ["Source", b.source || b.reference],
      ["Remarques", b.remarques],
    ] }],
  };
}
