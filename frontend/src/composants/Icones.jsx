/* Icônes du back office, tirées de Phosphor.

   Les premières étaient dessinées à la main, une par une. Elles se
   ressemblaient trop : « Multiplication » et « Barèmes » portaient le même
   petit histogramme, « Commandes » et « Paiements » la même feuille. Une
   icône qui n'aide pas à distinguer deux entrées ne sert qu'à occuper la
   place.

   Phosphor offre une famille cohérente — même trait, mêmes proportions — et
   assez de sujets agricoles pour que chaque entrée ait la sienne : un plant
   pour une accession, des grains pour les semences, une carte pour les
   parcelles, un nuage d'orage pour les incidents.

   Les noms restent ceux de l'ancien module : les écrans qui écrivaient
   <Icone.Stock /> continuent de le faire, et reçoivent la nouvelle image.
   Les anciennes icônes recevaient width/height ; Phosphor attend size. La
   petite fabrique ci-dessous fait le pont. */

import {
  ArrowLeft, ArrowRight, ArrowSquareOut, ArrowsClockwise, Basket, Books,
  CalendarBlank, CaretDown, CaretLeft, CaretRight, ChartBar, Check,
  CheckCircle, ClockCounterClockwise, Clock, CloudLightning, Coins,
  CreditCard, Crosshair, DotsThreeVertical, DownloadSimple, Eye, FileXls,
  FlagBanner, FloppyDisk, Footprints, FunnelSimple, Globe, Grains,
  HandCoins, Heartbeat, Image, Info, Key, List, ListChecks, MagnifyingGlass,
  MapPin, MapTrifold, NotePencil, Package, PaperPlaneTilt, PencilSimple,
  Plant, Plus, Polygon, Prohibit, QrCode, Receipt, Scales, Shovel, SignOut,
  SquaresFour, Stop, Storefront, Trash, TreeStructure, Truck, UserCheck,
  UsersThree, Warehouse, Warning, X,
} from "@phosphor-icons/react";

function fabriquer(Dessin, poidsParDefaut = "regular") {
  function Icone({ width, height, size, weight, ...reste }) {
    return (
      <Dessin size={size ?? width ?? height ?? 20}
              weight={weight ?? poidsParDefaut}
              aria-hidden="true" focusable="false" {...reste} />
    );
  }
  Icone.displayName = `Icone(${Dessin.displayName || "Phosphor"})`;
  return Icone;
}

/* Navigation : en deux tons, pour qu'elles se lisent comme des repères et
   non comme des boutons. */
const nav = (Dessin) => fabriquer(Dessin, "duotone");

export const Pilotage = nav(SquaresFour);
export const Accession = nav(Plant);
export const Stock = nav(Warehouse);
export const Viabilite = nav(Heartbeat);
export const Regeneration = nav(ArrowsClockwise);
export const Demande = nav(PaperPlaneTilt);
export const Import = nav(FileXls);
export const Produit = nav(Package);
export const Commande = nav(Receipt);
export const Paiement = nav(CreditCard);
export const Journal = nav(ClockCounterClockwise);
export const Scanner = nav(QrCode);
export const Statistiques = nav(ChartBar);
export const Referentiel = nav(Books);
export const Comptes = nav(UsersThree);
export const Semence = nav(Grains);
export const Parcelle = nav(MapTrifold);
export const Multiplication = nav(TreeStructure);
export const Bareme = nav(Scales);
export const Tracabilite = nav(Footprints);
export const Incident = nav(CloudLightning);
export const Ressources = nav(Storefront);
export const Rente = nav(HandCoins);

/* Gestes : au trait plein, comme le texte du bouton qu'elles précèdent. */
const geste = (Dessin) => fabriquer(Dessin, "bold");

export const Ajouter = geste(Plus);
export const Modifier = geste(PencilSimple);
export const Supprimer = geste(Trash);
export const Enregistrer = geste(FloppyDisk);
export const Valider = geste(Check);
export const Refuser = geste(Prohibit);
export const Fermer = geste(X);
export const Loupe = geste(MagnifyingGlass);
export const Filtre = geste(FunnelSimple);
export const Telecharger = geste(DownloadSimple);
export const Ouvrir = geste(ArrowRight);
export const Retour = geste(ArrowLeft);
export const Precedent = geste(CaretLeft);
export const Suivant = geste(CaretRight);
export const Deplier = geste(CaretDown);
export const Points = geste(DotsThreeVertical);
export const Menu = geste(List);
export const Voir = geste(Eye);
export const Cle = geste(Key);
export const Site = geste(Globe);
export const Lien = geste(ArrowSquareOut);
export const Deconnexion = geste(SignOut);
export const Alerte = geste(Warning);
export const Aide = geste(Info);
export const Signaler = geste(FlagBanner);
export const Semer = geste(Shovel);
export const Recolter = geste(Basket);
export const Expedier = geste(Truck);
export const Encaisser = geste(Coins);
export const Preparer = geste(Package);
export const Terminer = geste(CheckCircle);
export const PrendreEnCharge = geste(UserCheck);
export const Observer = geste(NotePencil);
export const Verifier = geste(ListChecks);
export const Calendrier = geste(CalendarBlank);
export const Position = geste(MapPin);
export const Viser = geste(Crosshair);
export const Arreter = geste(Stop);
export const Attendre = geste(Clock);
export const Photo = geste(Image);
export const Sortie = geste(ArrowSquareOut);
export const Planifier = geste(TreeStructure);
export const Tracer = geste(Polygon);
