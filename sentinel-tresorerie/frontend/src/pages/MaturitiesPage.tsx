import { useState } from "react";
import { MaturityList } from "../components/MaturityList";
import { Failure, Loading } from "../components/States";
import { useGroup } from "../features/group";
import { useRole } from "../features/session";
import type { Maturity } from "../services/api";
import { addDays, amount, date, percent } from "../services/format";
import { useFlows } from "../services/simulation";

const WEEKDAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."];

const total = (items: Maturity[], direction: Maturity["direction"]) =>
  items.reduce((sum, item) => (item.direction === direction ? sum + Number(item.amount) : sum), 0);

/** Semaines complètes, du lundi au dimanche, couvrant la période. */
function weeksOf(from: string, days: number): string[][] {
  const weekday = (new Date(`${from}T00:00:00Z`).getUTCDay() + 6) % 7;
  const monday = addDays(from, -weekday);
  const count = Math.ceil((weekday + days + 1) / 7);
  return Array.from({ length: count }, (_, week) =>
    Array.from({ length: 7 }, (_, day) => addDays(monday, week * 7 + day)),
  );
}

export function MaturitiesPage() {
  const { scope } = useGroup();
  const { data, error, refetch } = useFlows(useRole(), scope?.entity.entity_id ?? null);
  const [chosen, setChosen] = useState<string | null>(null);
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement des échéances…</Loading>;

  const last = addDays(data.as_of_date, data.horizon_days);
  const on = (day: string) => data.maturities.filter((item) => item.flow_date === day);
  const largest = data.maturities
    .filter((item) => item.direction === "outflow")
    .sort((a, b) => Number(b.amount) - Number(a.amount))
    .slice(0, 6);
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 lg:flex-row">
      <section className="card flex min-h-0 flex-1 flex-col gap-2 py-3">
        <h2 className="font-bold">
          Échéances contractuelles, du {date(data.as_of_date, "dayMonth")} au{" "}
          {date(last, "dayMonth")}
        </h2>
        <div className="min-h-0 flex-1 overflow-x-auto">
          <table className="h-full w-full min-w-[560px] table-fixed border-separate border-spacing-1">
            <thead className="text-left text-sm text-muted">
              <tr>
                {WEEKDAYS.map((name) => (
                  <th key={name} className="h-5 px-1 font-medium">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {weeksOf(data.as_of_date, data.horizon_days).map((week) => (
                <tr key={week[0]}>
                  {week.map((day) => {
                    const items = on(day);
                    const outflow = total(items, "outflow");
                    const inflow = total(items, "inflow");
                    const outside = day < data.as_of_date || day > last;
                    const content = (
                      <>
                        <span className={`block ${items.length ? "font-semibold" : "text-muted"}`}>
                          {outside ? "" : date(day, "short")}
                        </span>
                        {outflow ? (
                          <span className="block text-bad">-{amount(outflow)}</span>
                        ) : null}
                        {inflow ? <span className="block text-good">+{amount(inflow)}</span> : null}
                      </>
                    );
                    return (
                      <td key={day} className="h-14 p-0 align-top text-sm leading-tight">
                        {items.length ? (
                          <button
                            type="button"
                            aria-pressed={day === chosen}
                            onClick={() => setChosen(day === chosen ? null : day)}
                            className={`flex h-full w-full flex-col items-start justify-start rounded-lg border-[1.5px] px-2 py-1 text-left ${
                              day === chosen ? "border-ink bg-tint-strong" : "border-line bg-tint"
                            }`}
                          >
                            {content}
                          </button>
                        ) : (
                          <span className="block h-full px-2 py-1">{content}</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card flex flex-none flex-col gap-2 py-3 lg:w-72 lg:overflow-auto xl:w-80">
        <h2 className="font-bold" aria-live="polite">
          {chosen ? `Le ${date(chosen, "dayMonth")}` : "Plus grosses sorties"}
        </h2>
        <MaturityList
          items={chosen ? on(chosen) : largest}
          empty="Aucune échéance pour ce périmètre."
        />
        {chosen ? (
          <button
            type="button"
            className="min-h-9 self-start font-semibold underline"
            onClick={() => setChosen(null)}
          >
            Revenir aux plus grosses sorties
          </button>
        ) : null}
        {data.outflow_concentration_pct ? (
          <p className="mt-auto rounded-xl bg-tint px-4 py-2.5 text-[15px]">
            <strong>{percent(data.outflow_concentration_pct, 0)}</strong> des sorties contractuelles
            tiennent en trois paiements.
          </p>
        ) : null}
      </section>
    </div>
  );
}
