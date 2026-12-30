import { expect, test } from "vitest";
import { addDays, amount, date, instrumentName, interest, percent } from "./format";

const plain = (text: string) => text.replace(/[\u00a0\u202f]/g, " ");

test.each([
  ["10000000000", "10,0 Md"],
  ["899000000.00", "899 M"],
  ["-101500000", "-102 M"],
  ["-1102000000", "-1,1 Md"],
  ["-200000", "0 M"],
  ["0", "0,0 Md"],
])("montant %s", (value, text) => expect(plain(amount(value))).toBe(text));

test("intérêts et pourcentages", () => {
  expect(plain(interest("27197580.25"))).toBe("27,2 M FCFA");
  expect(plain(percent("5.5643"))).toBe("5,56 %");
});

test("les dates ne glissent pas d'un jour selon le fuseau", () => {
  expect(addDays("2027-01-04", 91)).toBe("2027-04-05");
  expect(addDays("2027-01-04", 731)).toBe("2029-01-04");
  expect(date("2027-01-29", "dayMonth")).toBe("29 janvier");
});

test.each([
  ["BTA", 91, "BTA 13 semaines"],
  ["BTA", 364, "BTA 52 semaines"],
  ["OTA", 731, "OTA 2 ans"],
  ["OTA", 1826, "OTA 5 ans"],
  ["BTA", 100, "BTA 100 jours"],
])("titre %s %i", (type, days, name) => expect(instrumentName(type, days)).toBe(name));
