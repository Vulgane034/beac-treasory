/** Libellés des natures de flux (`category` dans docs/data-contracts/treasury_cash_flow.md). */

const CATEGORIES: Record<string, string> = {
  encaissements_clientele: "Encaissements clients",
  retraits_clientele: "Retraits clients",
  remboursement_interbancaire: "Dette interbancaire",
  echeance_titres_publics: "Titres publics échus",
  impots_et_taxes: "Impôts et taxes",
  decaissement_credits: "Crédits décaissés",
  remboursement_credits: "Crédits remboursés",
  virements_salaires: "Virements de salaires",
};

/** Une nature inconnue reste affichée, simplement sans ses traits de soulignement. */
export const categoryLabel = (category: string): string =>
  CATEGORIES[category] ?? category.replaceAll("_", " ");

/** Mesures publiques du marché (`item` dans docs/data-contracts/market_data.md). */
const MARKET_ITEMS: Record<string, string> = {
  TIAO: "Taux directeur de la BEAC (TIAO)",
  facilite_pret_marginal: "Prêt marginal de la BEAC",
  facilite_depot: "Dépôt à la BEAC",
  cout_moyen_refinancement: "Refinancement, moyenne adjugée",
  interbancaire_7_jours: "Entre banques, 7 jours",
  svt: "Banques agréées (SVT)",
  investisseurs_institutionnels: "Institutionnels",
  banques_non_svt: "Autres banques",
  particuliers: "Particuliers",
  beac: "BEAC",
  achats_ventes: "Achats et ventes",
  pensions_livrees: "Pensions livrées",
  transferts_franco: "Transferts sans paiement",
};

export const marketLabel = (item: string): string =>
  MARKET_ITEMS[item] ?? item.replaceAll("_", " ");
