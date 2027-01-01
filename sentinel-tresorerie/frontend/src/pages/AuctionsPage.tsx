import { useId, useState } from "react";
import { Bar } from "../components/Bar";
import { Sources } from "../components/Sources";
import { Failure, Loading } from "../components/States";
import { useRole } from "../features/session";
import type { MarketObservation } from "../services/api";
import { amount, date, percent } from "../services/format";
import { useMarket } from "../services/simulation";

const UNKNOWN = <span className="text-muted">n. p.</span>;

/** Durée abrégée pour tenir sur une ligne ; vide si la source ne la donne pas. */
const tenorText = (label: string) =>
  label === "non précisée" ? "" : label.replace("semaines", "sem.").replace("échéance", "éch.");

export function AuctionsPage() {
  const id = useId();
  const [country, setCountry] = useState("");
  const { data, error, refetch } = useMarket(useRole());
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement du marché…</Loading>;

  const countries = [...new Set(data.auctions.map(({ auction }) => auction.country))].sort();
  const shown = data.auctions.filter(({ auction }) => !country || auction.country === country);
  const known = shown.filter(({ awarded_pct }) => awarded_pct !== null);
  const full = known.filter(({ awarded_pct }) => Number(awarded_pct) >= 100).length;
  const failed = known.filter(({ awarded_pct }) => Number(awarded_pct) === 0).length;

  const month = [...data.primary_coverage, ...data.primary_rates];
  const states = [...new Set(month.map((row) => row.country))].sort(
    (a, b) => Number(a !== "CEMAC") - Number(b !== "CEMAC") || a.localeCompare(b),
  );
  const cell = (rows: MarketObservation[], state: string, item: string) => {
    const row = rows.find((one) => one.country === state && one.item === item);
    return row ? percent(row.value, 1) : UNKNOWN;
  };
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <div className="flex min-h-0 flex-1 flex-col gap-3 lg:flex-row">
        <section className="card flex min-h-0 flex-1 flex-col gap-1.5 py-3">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
            <p>
              <strong>
                {full} émission{full > 1 ? "s" : ""} sur {known.length} connues
              </strong>{" "}
              {full > 1 ? "ont" : "a"} tout levé, {failed} n'{failed > 1 ? "ont" : "a"} rien levé.
            </p>
            <span className="flex items-center gap-2">
              <label htmlFor={id} className="text-muted max-xl:sr-only">
                État
              </label>
              <select
                id={id}
                className="field min-h-9 w-auto cursor-pointer pr-8 font-semibold"
                value={country}
                onChange={(event) => setCountry(event.target.value)}
              >
                <option value="">Tous</option>
                {countries.map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </span>
          </div>
          <div className="min-h-0 flex-1 overflow-auto">
            <table className="w-full min-w-[540px] text-[15px]">
              <thead className="text-left text-muted">
                <tr>
                  <th className="font-medium">Date</th>
                  <th className="font-medium">État</th>
                  <th className="font-medium">Titre</th>
                  <th className="pl-1.5 xl:pl-2.5 text-right font-medium">Recherché</th>
                  <th className="pl-1.5 xl:pl-2.5 text-right font-medium">Proposé</th>
                  <th className="pl-1.5 xl:pl-2.5 text-right font-medium">Retenu</th>
                  <th className="pl-2 xl:pl-4 font-medium">Levé</th>
                  <th className="text-right font-medium">Taux</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(({ auction, awarded_pct }) => {
                  const rate = auction.avg_yield_pct ?? auction.avg_rate_pct;
                  return (
                    <tr key={auction.auction_id} className="border-t border-line">
                      <td className="whitespace-nowrap py-1 pr-2">
                        {date(auction.auction_date, "short")}
                      </td>
                      <th scope="row" className="pr-2 text-left font-semibold">
                        {auction.country}
                      </th>
                      <td className="whitespace-nowrap pr-2">
                        {auction.instrument_type} {tenorText(auction.tenor_label)}
                      </td>
                      <td className="whitespace-nowrap pl-1.5 xl:pl-2.5 text-right">
                        {amount(auction.amount_sought)}
                      </td>
                      <td className="whitespace-nowrap pl-1.5 xl:pl-2.5 text-right">
                        {auction.amount_bid === null ? UNKNOWN : amount(auction.amount_bid)}
                      </td>
                      <td className="whitespace-nowrap pl-1.5 xl:pl-2.5 text-right font-semibold">
                        {auction.amount_awarded === null ? UNKNOWN : amount(auction.amount_awarded)}
                      </td>
                      <td className="pl-2 xl:pl-4">
                        {awarded_pct === null ? (
                          UNKNOWN
                        ) : (
                          <span className="flex items-center gap-2 xl:min-w-[100px]">
                            <span className="w-11 text-right">{percent(awarded_pct, 0)}</span>
                            <span className="flex-1 max-xl:hidden">
                              <Bar
                                parts={[
                                  {
                                    pct: Math.min(100, Number(awarded_pct)),
                                    color: "bg-reference",
                                  },
                                ]}
                              />
                            </span>
                          </span>
                        )}
                      </td>
                      <td className="whitespace-nowrap pl-1.5 xl:pl-2.5 text-right">
                        {rate === null ? UNKNOWN : percent(rate, 1)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="text-sm text-muted">
            n. p. : non publié dans la source consultée. Taux : rendement moyen, sinon taux
            d'intérêt.
          </p>
        </section>
        <section className="card flex-none py-3 lg:w-[270px] xl:w-[340px]">
          <h2 className="font-bold">
            Sur le mois, {date(data.primary_coverage[0].period_end, "month")}
          </h2>
          <p className="pb-1 text-[15px] text-muted">Part souscrite et taux moyen payé</p>
          <table className="w-full text-[15px]">
            <thead className="text-left text-muted">
              <tr>
                <th className="font-medium">État</th>
                <th className="text-right font-medium">BTA</th>
                <th className="text-right font-medium">OTA</th>
                <th className="text-right font-medium">Taux OTA</th>
              </tr>
            </thead>
            <tbody>
              {states.map((state) => (
                <tr key={state} className="border-t border-line">
                  <th
                    scope="row"
                    className={`py-1.5 text-left ${state === "CEMAC" ? "font-bold" : "font-semibold"}`}
                  >
                    {state}
                  </th>
                  <td className="pl-1.5 text-right">{cell(data.primary_coverage, state, "BTA")}</td>
                  <td className="pl-1.5 text-right">{cell(data.primary_coverage, state, "OTA")}</td>
                  <td className="pl-1.5 text-right">{cell(data.primary_rates, state, "OTA")}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 rounded-xl bg-tint px-4 py-2.5 text-[15px]">
            BTA : dette de moins d'un an. OTA : dette de 2 ans et plus. Taux moyen des BTA dans la
            CEMAC : <strong>{cell(data.primary_rates, "CEMAC", "BTA")}</strong>.
          </p>
        </section>
      </div>
      <Sources of={[...shown.map(({ auction }) => auction), ...month]} />
    </div>
  );
}
