/** Conditions d'un titre telles que saisies : taux, durée, frais. */

import type { Instrument, Placement } from "../services/api";

export interface Terms {
  rate: string;
  tenor: string;
  fee: string;
}

const display = (value: string) => String(Number(value)).replace(".", ",");

export const termsOf = (instrument: Instrument): Terms => ({
  rate: display(instrument.rate_pct),
  tenor: String(instrument.tenor_days),
  fee: display(instrument.fee_bps),
});

const isNumber = (text: string) => /^\d+([.,]\d+)?$/.test(text.trim());
const toDecimal = (text: string) => text.trim().replace(",", ".");

export function termErrors(terms: Terms): Partial<Terms> {
  const errors: Partial<Terms> = {};
  if (!isNumber(terms.rate)) errors.rate = "Nombre positif, ex. 5,5";
  if (!/^[1-9]\d*$/.test(terms.tenor.trim())) errors.tenor = "Nombre entier de jours";
  if (!isNumber(terms.fee)) errors.fee = "Nombre positif, ex. 5";
  return errors;
}

export const toPlacement = (instrument: Instrument, terms: Terms, amount: number): Placement => ({
  instrument_id: instrument.instrument_id,
  instrument_type: instrument.instrument_type,
  amount: String(amount),
  rate_pct: toDecimal(terms.rate),
  tenor_days: Number(terms.tenor),
  fee_bps: toDecimal(terms.fee),
});
