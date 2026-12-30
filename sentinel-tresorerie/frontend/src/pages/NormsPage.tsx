import { useState } from "react";
import { Badge } from "../components/Badge";
import { Failure, Loading } from "../components/States";
import { useGroup } from "../features/group";
import { useRole } from "../features/session";
import type { NormsView } from "../services/api";
import { amount, percent } from "../services/format";
import { useNorms } from "../services/simulation";

type Bank = NormsView["banks"][number];

const threshold = ({ bound, threshold_pct }: NormsView["rules"][number]) =>
  `${bound === "min" ? "au moins" : "au plus"} ${percent(threshold_pct, Number(threshold_pct) % 1 ? 1 : 0)}`;

function LiquidityDetail({ bank }: { bank: Bank }) {
  const table = (title: string, side: "resource" | "need", total: string) => (
    <table className="w-full text-[15px]">
      <thead>
        <tr className="text-left">
          <th className="font-semibold">{title}</th>
          <th className="w-20 text-right font-medium text-muted">montant</th>
          <th className="w-[72px] text-right font-medium text-muted">compté à</th>
          <th className="w-20 text-right font-bold">{amount(total)}</th>
        </tr>
      </thead>
      <tbody>
        {bank.liquidity_lines
          .filter((line) => line.side === side)
          .map((line) => (
            <tr key={line.label} className="border-t border-line">
              <td className="py-0.5">{line.label}</td>
              <td className="whitespace-nowrap text-right text-muted">{amount(line.amount)}</td>
              <td className="text-right text-muted">{percent(line.weight_pct, 0)}</td>
              <td className="whitespace-nowrap text-right">{amount(line.weighted)}</td>
            </tr>
          ))}
      </tbody>
    </table>
  );
  return (
    <div className="grid gap-x-8 gap-y-2 lg:grid-cols-2">
      {table("Peut rentrer vite", "resource", bank.liquidity_resources)}
      {table("Peut sortir", "need", bank.liquidity_needs)}
    </div>
  );
}

export function NormsPage() {
  const { nameOf } = useGroup();
  const { data, error, refetch } = useNorms(useRole());
  const [chosen, setChosen] = useState<string | null>(null);
  const [view, setView] = useState<"liquidity" | "open">("liquidity");
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Calcul des normes…</Loading>;

  const failing = data.banks.filter((bank) => bank.results.some((r) => r.status === "breach"));
  const shown = data.banks.find((bank) => bank.entity_id === chosen) ?? failing[0] ?? data.banks[0];
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <section className="card flex flex-1 flex-col gap-1 py-3">
        <p>
          {failing.length > 0 ? (
            <>
              <strong>
                {failing.map((bank) => nameOf(bank.entity_id)).join(", ")} ne respecte
                {failing.length > 1 ? "nt" : ""} pas toutes les normes.
              </strong>{" "}
              Choisissez une banque pour voir le calcul de sa liquidité.
            </>
          ) : (
            <strong>Toutes les banques respectent les normes calculées.</strong>
          )}
        </p>
        <div className="flex-1 overflow-x-auto">
          <table className="h-full w-full min-w-[800px] text-[15px]">
            <thead className="text-left text-muted">
              <tr>
                <th className="font-medium">Norme</th>
                <th className="font-medium">Exigé</th>
                {data.banks.map((bank) => (
                  <th key={bank.entity_id} className="px-1 font-medium">
                    <button
                      type="button"
                      aria-pressed={bank === shown}
                      onClick={() => {
                        setChosen(bank.entity_id);
                        setView("liquidity");
                      }}
                      className={`min-h-7 whitespace-nowrap rounded-md px-2 font-semibold text-ink underline ${
                        bank === shown ? "bg-tint-strong" : ""
                      }`}
                    >
                      {nameOf(bank.entity_id)}
                    </button>
                  </th>
                ))}
                <th className="font-medium">Texte</th>
              </tr>
            </thead>
            <tbody>
              {data.rules.map((rule, index) => (
                <tr key={rule.code} className="border-t border-line">
                  <th scope="row" className="whitespace-nowrap py-1 pr-2 text-left font-semibold">
                    {rule.label}
                  </th>
                  <td className="whitespace-nowrap pr-2">{threshold(rule)}</td>
                  {data.banks.map((bank) => {
                    const result = bank.results[index];
                    return (
                      <td key={bank.entity_id} className="px-1">
                        <Badge level={result.status}>{percent(result.value_pct, 1)}</Badge>
                        {result.status === "breach" ? (
                          <span className="block whitespace-nowrap pt-0.5 text-sm text-bad">
                            {rule.bound === "min" ? "manque" : "dépasse de"}{" "}
                            {amount(-Number(result.margin))}
                          </span>
                        ) : null}
                      </td>
                    );
                  })}
                  <td className="text-sm leading-snug">
                    <a
                      href={rule.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="underline"
                    >
                      {rule.authority}
                    </a>
                    <span className="text-muted">
                      , {rule.reference}
                      {rule.evidence === "secondary" ? " *" : ""}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card flex flex-none flex-col gap-1.5 py-3 lg:min-h-[186px]">
        <div role="tablist" aria-label="Détail" className="flex flex-wrap items-center gap-x-5">
          {(
            [
              ["liquidity", `Calcul de la liquidité, ${nameOf(shown.entity_id)}`],
              ["open", `${data.open_points.length} points à confirmer`],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={view === key}
              onClick={() => setView(key)}
              className={`min-h-8 border-b-[3px] font-semibold ${
                view === key ? "border-gold" : "border-transparent text-muted"
              }`}
            >
              {label}
            </button>
          ))}
          <span className="ml-auto text-sm text-muted">
            * seuil repris d'une autre source, texte officiel non lu
          </span>
        </div>
        {view === "liquidity" ? (
          <LiquidityDetail bank={shown} />
        ) : (
          <ul className="grid gap-x-8 gap-y-1.5 text-sm lg:grid-cols-2">
            {data.open_points.map(({ topic, text }) => (
              <li key={topic}>
                <strong className="font-semibold">{topic}.</strong>{" "}
                <span className="text-muted">{text}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
