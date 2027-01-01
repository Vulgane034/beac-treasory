import { Sources } from "../components/Sources";
import { Failure, Loading } from "../components/States";
import { YieldChart, countryColor } from "../components/YieldChart";
import { useRole } from "../features/session";
import type { MarketView } from "../services/api";
import { date, decimal, percent } from "../services/format";
import { marketLabel } from "../services/labels";
import { useMarket } from "../services/simulation";

const TENORS = ["3 mois", "1 an", "2 ans", "5 ans", "10 ans"];

/** Écart publié entre 10 ans et 1 an : « +1,4 pt », ou « -2,1 pt, courbe inversée ». */
function slopeText(slope: string | null): string {
  if (slope === null) return "non calculable";
  const value = Number(slope);
  const text = `${value > 0 ? "+" : ""}${decimal(value, 1)} pt`;
  return value < 0 ? `${text}, courbe inversée` : text;
}

export function YieldCurvePage() {
  const { data, error, refetch } = useMarket(useRole());
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement du marché…</Loading>;
  const funding = data.money_rates.find(({ item }) => item === "cout_moyen_refinancement");
  const rateOf = (curve: MarketView["curves"][number], tenor: string) =>
    curve.points.find(({ item }) => item === tenor)?.value;
  const published = [...new Set(data.curves.map(({ period_end }) => date(period_end, "month")))];
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <div className="flex min-h-0 flex-1 flex-col gap-3 lg:flex-row">
        <section className="card flex min-h-[340px] flex-1 flex-col gap-1 py-3 md:min-h-0">
          <h2 className="font-bold">Taux des titres publics selon leur durée</h2>
          <p className="text-[15px] text-muted">
            Dernières courbes trouvées : {published.join(" et ")}. Aucune trouvée pour les autres
            États.
          </p>
          <YieldChart
            curves={data.curves}
            funding={
              funding && {
                rate: Number(funding.value),
                label: `Refinancement BEAC au ${date(funding.period_end, "numeric")} : ${percent(funding.value)}`,
              }
            }
          />
        </section>
        <div className="flex flex-none flex-col gap-3 lg:w-[400px]">
          <section className="card py-3">
            <h2 className="pb-1 font-bold">Ce que rapporte chaque État</h2>
            <table className="w-full text-[15px]">
              <thead className="text-left text-muted">
                <tr>
                  <th className="font-medium">État</th>
                  {TENORS.map((tenor) => (
                    <th key={tenor} className="text-right font-medium">
                      {tenor}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.curves.map((curve) => (
                  <tr key={curve.country} className="border-t border-line">
                    <th scope="row" className="py-1 text-left font-semibold">
                      <span
                        aria-hidden="true"
                        className="mr-1.5 inline-block h-2.5 w-2.5 rounded-full"
                        style={{ background: countryColor(curve.country) }}
                      />
                      {curve.country}
                    </th>
                    {TENORS.map((tenor) => {
                      const rate = rateOf(curve, tenor);
                      return (
                        <td key={tenor} className="text-right">
                          {rate ? decimal(Number(rate), 2) : "-"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="pt-2 text-[15px]">
              Écart de 1 à 10 ans :{" "}
              {data.curves
                .map(({ country, slope_pct }) => `${country} ${slopeText(slope_pct)}`)
                .join(" ; ")}
              .
            </p>
          </section>
          <section className="card flex-1 py-3">
            <h2 className="pb-1 font-bold">Ce que coûte l'argent</h2>
            <dl className="text-[15px]">
              {data.money_rates.map((rate) => (
                <div
                  key={rate.item}
                  className="flex items-baseline justify-between gap-3 border-t border-line py-1"
                >
                  <dt>
                    {marketLabel(rate.item)}
                    <span className="text-sm text-muted">
                      {" "}
                      au {date(rate.period_end, "numeric")}
                    </span>
                  </dt>
                  <dd className="font-semibold">{percent(rate.value)}</dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
      </div>
      <Sources of={[...data.curves.map(({ points }) => points[0]), ...data.money_rates]} />
    </div>
  );
}
