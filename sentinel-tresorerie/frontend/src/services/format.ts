/** Mise en forme française. L'API envoie les montants en FCFA, en chaînes décimales. */

const NBSP = "\u00a0";

export function decimal(value: number, digits: number): string {
  const text = value.toLocaleString("fr-FR", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return /^[-\u2212][0,]+$/.test(text) ? text.slice(1) : text.replace("\u2212", "-");
}

/** Graduation en milliards, sans décimale inutile. */
export function billions(fcfa: number): string {
  const value = fcfa / 1e9;
  return decimal(value, Number.isInteger(value) ? 0 : 1);
}

/** « 1,5 Md » ou « 899 M ». */
export function amount(fcfa: string | number): string {
  const value = Number(fcfa);
  return Math.abs(value) >= 1e9 || value === 0
    ? `${decimal(value / 1e9, 1)}${NBSP}Md`
    : `${decimal(value / 1e6, 0)}${NBSP}M`;
}

export function interest(fcfa: string | number): string {
  return `${decimal(Number(fcfa) / 1e6, 1)}${NBSP}M${NBSP}FCFA`;
}

export function percent(value: string | number, digits = 2): string {
  return `${decimal(Number(value), digits)}${NBSP}%`;
}

/** Montant déjà exprimé en milliards par la source : « 11 016,7 Md ». */
export const fromBillions = (value: string | number): string =>
  `${decimal(Number(value), 1)}${NBSP}Md`;

const FORMATS = {
  short: { day: "numeric", month: "short" },
  day: { weekday: "short", day: "numeric", month: "short" },
  dayMonth: { day: "numeric", month: "long" },
  numeric: { day: "2-digit", month: "2-digit" },
  month: { month: "long", year: "numeric" },
  full: { day: "numeric", month: "long", year: "numeric" },
} as const;

/** `iso` est une date sans heure : le fuseau UTC évite tout décalage d'un jour. */
export function date(iso: string, format: keyof typeof FORMATS): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("fr-FR", {
    ...FORMATS[format],
    timeZone: "UTC",
  });
}

export function addDays(iso: string, days: number): string {
  const moved = new Date(`${iso}T00:00:00Z`);
  moved.setUTCDate(moved.getUTCDate() + days);
  return moved.toISOString().slice(0, 10);
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" });
}

/** « BTA 13 semaines », « OTA 2 ans » ; en jours si la durée ne tombe pas juste. */
export function instrumentName(type: string, tenorDays: number): string {
  const years = tenorDays / 365.25;
  if (years >= 1.5 && Math.abs(years - Math.round(years)) < 0.01) {
    return `${type} ${Math.round(years)} ans`;
  }
  return tenorDays % 7 === 0 ? `${type} ${tenorDays / 7} semaines` : `${type} ${tenorDays} jours`;
}
