import { useId } from "react";
import { Line, LineChart, ReferenceLine, ResponsiveContainer, YAxis } from "recharts";
import { AmountField } from "../components/AmountField";
import { CreateBriefButton } from "../components/CreateBriefButton";
import { Verdict, verdictLevel, verdictTitle } from "../components/Verdict";
import { useCurrentSimulation, useDebounced, useScenario } from "../features/scenario";
import { useRole } from "../features/session";
import { termErrors, termsOf, toPlacement, type Terms } from "../features/terms";
import type { Instrument } from "../services/api";
import { addDays, amount, date, instrumentName, interest, percent } from "../services/format";
import { useSimulation } from "../services/simulation";

const COMPARED = [0, 2e9, 3e9, 4e9];

/** Conditions appliquées à un titre : celles saisies s'il est choisi, sinon le catalogue. */
function useTerms(item: Instrument): Terms {
  const { instrument, terms } = useScenario();
  const settled = useDebounced(terms);
  const edited = item.instrument_id === instrument.instrument_id && !hasErrors(settled);
  return edited ? settled : termsOf(item);
}

const hasErrors = (terms: Terms) => Object.keys(termErrors(terms)).length > 0;

function ScenarioCard({ value, slot }: { value: number; slot: string }) {
  const { situation, instrument, amount: current, setAmount } = useScenario();
  const terms = useTerms(instrument);
  const placement = value > 0 ? toPlacement(instrument, terms, value) : null;
  const { data, error } = useSimulation(useRole(), situation, slot, placement);
  const points = data?.result.liquidity_by_horizon ?? [];
  const values = points.map((point) => Number(point.post_investment_liquidity));
  const level = data ? verdictLevel(data.result.constraint_breaches) : null;
  const color = level === "tenable" ? "var(--good)" : "var(--bad)";
  return (
    <button
      type="button"
      aria-pressed={value === current}
      onClick={() => setAmount(value)}
      className={`card flex flex-col gap-1 border-2 py-2 text-left ${
        value === current ? "border-ink" : ""
      }`}
    >
      <span className="flex flex-wrap justify-between gap-x-2 font-bold">
        <span className="text-[19px]">{value ? amount(value) : "Ne rien placer"}</span>
        <span style={{ color }}>{level ? verdictTitle(level) : null}</span>
      </span>
      {values.length > 0 ? (
        <>
          <span className="block h-7 w-full" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={values.map((v) => ({ v }))}>
                <YAxis hide domain={[-2e9, 1e10]} />
                <ReferenceLine y={0} stroke="var(--muted)" />
                <Line
                  dataKey="v"
                  stroke={color}
                  strokeWidth={2.5}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </span>
          <span className="flex justify-between gap-x-3 whitespace-nowrap text-[15px] text-muted">
            <span>Point bas {amount(Math.min(...values))}</span>
            <span className="max-2xl:hidden">
              J+{values.length - 1} : {amount(values[values.length - 1])}
            </span>
          </span>
        </>
      ) : (
        <span className="text-muted">{error ? error.message : "Calcul en cours…"}</span>
      )}
    </button>
  );
}

function OfferRow({ item, value }: { item: Instrument; value: number }) {
  const { situation, instrument, choose, terms: entered } = useScenario();
  const chosen = item.instrument_id === instrument.instrument_id;
  const terms = useTerms(item);
  // Sans montant, le rendement est lu sur 1 Md : il n'en dépend pas, l'intérêt si.
  const placement = toPlacement(item, terms, value || 1e9);
  const { data, isPlaceholderData } = useSimulation(
    useRole(),
    situation,
    item.instrument_id,
    placement,
  );
  const option = data?.brief?.compared_options[1];
  const waiting = !data || isPlaceholderData || (chosen && hasErrors(entered));
  const name = instrumentName(item.instrument_type, item.tenor_days);
  return (
    <tr className="border-t border-line">
      <th scope="row" className="py-1 pr-3 text-left">
        {name}
      </th>
      <td className="pr-3 max-lg:hidden">
        {waiting ? "…" : percent(data.result.investment_metrics.weighted_gross_yield_pct)}
      </td>
      <td className="pr-3">
        {waiting ? "…" : percent(data.result.investment_metrics.weighted_net_yield_pct)}
      </td>
      <td className="pr-3 font-semibold">
        {waiting ? "…" : !value ? interest(0) : option ? interest(option.net_interest) : "Bloqué"}
      </td>
      <td className="pr-3">
        {date(addDays(situation.position.as_of_date, placement.tenor_days), "full")}
      </td>
      <td className="w-32">
        <button
          type="button"
          aria-pressed={chosen}
          aria-label={`Choisir ${name}`}
          onClick={() => choose(item.instrument_id)}
          className={`${chosen ? "btn-primary" : "btn-secondary"} min-h-9 w-full px-2`}
        >
          {chosen ? "Choisi" : "Choisir"}
        </button>
      </td>
    </tr>
  );
}

function TermField(props: { label: string; name: keyof Terms }) {
  const id = useId();
  const { terms, setTerms } = useScenario();
  const error = termErrors(terms)[props.name];
  return (
    <div className="min-w-[120px] flex-1">
      <label htmlFor={id} className="text-[15px] text-muted">
        {props.label}
      </label>
      <input
        id={id}
        inputMode="decimal"
        autoComplete="off"
        className="field"
        value={terms[props.name]}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        onChange={(event) => setTerms({ ...terms, [props.name]: event.target.value })}
      />
      {error ? (
        <p id={`${id}-error`} className="text-sm text-bad">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export function PlacementsPage() {
  const { situation, amount: value, instrument, terms, choose } = useScenario();
  const { data, error, upToDate } = useCurrentSimulation();
  const settledAmount = useDebounced(value);
  const edited = JSON.stringify(terms) !== JSON.stringify(termsOf(instrument));
  if (useRole() === "auditor") {
    return (
      <p className="card m-auto max-w-md text-center text-muted">
        Le profil Auditeur ne simule pas. Changez de profil en haut à droite pour comparer des
        placements.
      </p>
    );
  }
  return (
    <>
      <section
        aria-label="Comparer des montants"
        className="grid flex-none grid-cols-2 gap-3 md:grid-cols-4"
      >
        {COMPARED.map((compared, index) => (
          <ScenarioCard key={compared} value={compared} slot={`comparaison-${index}`} />
        ))}
      </section>
      <section className="card flex flex-1 flex-col gap-2 py-3">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <AmountField compact />
          <CreateBriefButton />
        </div>
        <div aria-live="polite">
          {error ? (
            <p role="alert" className="text-bad">
              {error.message}
            </p>
          ) : data && upToDate ? (
            <Verdict breaches={data.result.constraint_breaches} brief={data.brief} wide />
          ) : (
            <p className="rounded-xl bg-tint px-4 py-2.5 text-muted">
              {hasErrors(terms) ? "Corrigez les conditions du titre." : "Calcul en cours…"}
            </p>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px]">
            <thead className="text-left text-[15px] text-muted">
              <tr>
                <th className="pb-1.5 font-medium">Titre fictif</th>
                <th className="pb-1.5 font-medium max-lg:hidden">Rendement brut</th>
                <th className="pb-1.5 font-medium">Rendement net</th>
                <th className="pb-1.5 font-medium">Intérêt net</th>
                <th className="pb-1.5 font-medium">Fonds rendus le</th>
                <td />
              </tr>
            </thead>
            <tbody>
              {situation.instruments.map((item) => (
                <OfferRow key={item.instrument_id} item={item} value={settledAmount} />
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-auto border-t border-line pt-2">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4">
            <h2 className="font-bold">
              Conditions du {instrumentName(instrument.instrument_type, instrument.tenor_days)}
            </h2>
            {edited ? (
              <button
                type="button"
                className="font-semibold underline"
                onClick={() => choose(instrument.instrument_id)}
              >
                Revenir au catalogue
              </button>
            ) : null}
          </div>
          <div className="mt-1 flex flex-wrap gap-3">
            <TermField label="Taux annuel (%)" name="rate" />
            <TermField label="Durée (jours)" name="tenor" />
            <TermField label="Frais (points de base)" name="fee" />
          </div>
        </div>
      </section>
    </>
  );
}
