import { useState } from "react";
import { AmountField } from "../components/AmountField";
import { CreateBriefButton } from "../components/CreateBriefButton";
import { LiquidityChart } from "../components/LiquidityChart";
import { Verdict } from "../components/Verdict";
import { useCurrentSimulation, useScenario } from "../features/scenario";
import { useRole } from "../features/session";
import { amount, instrumentName, interest, percent } from "../services/format";

const PERIODS = [7, 14, 30];

export function OverviewPage() {
  const { situation, amount: placed, instrument, choose, terms, termsAreValid } = useScenario();
  const { data, error, upToDate } = useCurrentSimulation();
  const [days, setDays] = useState(30);
  const readOnly = useRole() === "auditor";
  const { position, projection, instruments, constraint_set } = situation;
  const horizon = projection.length - 1;
  const last = projection[horizon];
  const needs = Number(position.available_liquidity) - Number(last.baseline_liquidity);
  const option = data?.brief?.compared_options[1];
  const drawn = data && data.amount > 0 ? data : null;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 md:flex-row">
      <section className="card flex min-h-[420px] flex-1 flex-col gap-2 md:min-h-0">
        <div className="flex flex-wrap justify-between gap-x-8 gap-y-3">
          <div>
            <h2 className="font-medium text-muted">Liquidité disponible</h2>
            <p className="text-4xl font-bold leading-tight">
              {amount(position.available_liquidity)} FCFA
            </p>
            <p className="text-muted">
              dont {amount(position.mobilizable_liquidity)} mobilisables, {amount(needs)} de besoins
              nets à {horizon} jours
            </p>
          </div>
          <div
            role="group"
            aria-label="Période affichée"
            className="flex gap-1 self-start rounded-xl bg-canvas p-1"
          >
            {PERIODS.filter((period) => period <= horizon).map((period) => (
              <button
                key={period}
                type="button"
                aria-pressed={period === days}
                onClick={() => setDays(period)}
                className={`min-h-11 whitespace-nowrap rounded-lg px-3 font-semibold ${
                  period === days ? "bg-surface shadow-sm" : ""
                }`}
              >
                {period} jours
              </button>
            ))}
          </div>
        </div>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[15px] text-muted">
          <li className="flex items-center gap-2">
            <span className="h-[3px] w-[18px] bg-reference" />
            Sans placement
          </li>
          {drawn ? (
            <li className="flex items-center gap-2">
              <span className="h-[3px] w-[18px] bg-invested" />
              Avec {amount(drawn.amount)} placés
            </li>
          ) : null}
          <li className="ml-auto">en milliards de FCFA</li>
        </ul>
        <LiquidityChart
          reference={projection}
          invested={drawn ? drawn.result.liquidity_by_horizon : null}
          floor={Number(constraint_set.liquidity_floor)}
          days={days}
        />
      </section>

      <section className="card flex flex-none flex-col gap-2 py-3 md:w-80 md:overflow-auto">
        <h2 className="text-xl font-bold">Simuler un placement</h2>
        <AmountField />
        <div role="group" aria-label="Titre" className="flex flex-col gap-1.5">
          {instruments.map((item) => {
            const chosen = item.instrument_id === instrument.instrument_id;
            return (
              <button
                key={item.instrument_id}
                type="button"
                aria-pressed={chosen}
                disabled={readOnly}
                onClick={() => choose(item.instrument_id)}
                className={`flex min-h-10 items-center justify-between rounded-xl border-[1.5px] px-3.5 ${
                  chosen ? "border-invested bg-tint" : "border-line"
                }`}
              >
                {instrumentName(item.instrument_type, item.tenor_days)}
                <span className="text-muted">taux {percent(item.rate_pct)}</span>
              </button>
            );
          })}
        </div>
        <div aria-live="polite">
          {readOnly ? (
            <p className="text-muted">Le profil Auditeur consulte la projection sans simuler.</p>
          ) : error ? (
            <p role="alert" className="text-bad">
              {error.message}
            </p>
          ) : !termsAreValid ? (
            <p className="text-bad">Corrigez les conditions du titre dans « Placements ».</p>
          ) : data && upToDate ? (
            <Verdict breaches={data.result.constraint_breaches} brief={data.brief} />
          ) : (
            <p className="rounded-xl bg-tint px-4 py-2.5 text-muted">Calcul en cours…</p>
          )}
        </div>
        {placed > 0 && upToDate && option ? (
          <dl className="grid grid-cols-[1fr_auto] gap-x-3 text-[15px]">
            <dt className="text-muted">Intérêt net</dt>
            <dd className="font-semibold">{interest(option.net_interest)}</dd>
            <dt className="text-muted">Rendement net par an</dt>
            <dd className="font-semibold">{percent(option.net_yield_pct)}</dd>
            {Number(terms.tenor) !== instrument.tenor_days ? (
              <>
                <dt className="text-muted">Durée modifiée</dt>
                <dd className="font-semibold">{terms.tenor} jours</dd>
              </>
            ) : null}
          </dl>
        ) : null}
        <CreateBriefButton className="mt-auto" />
      </section>
    </div>
  );
}
