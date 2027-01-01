import type { DecisionBrief, ScenarioResult } from "../services/api";
import { amount, date, percent } from "../services/format";

export type VerdictLevel = "blocked" | "breach" | "warning" | "tenable";

const LOOK: Record<VerdictLevel, { title: string; mark: string; box: string }> = {
  blocked: { title: "Bloqué", mark: "✕", box: "bg-[#ffd9d4] text-[#7a1018]" },
  breach: { title: "Trop risqué", mark: "!", box: "bg-[#ffd9d4] text-[#7a1018]" },
  warning: { title: "Marge très faible", mark: "!", box: "bg-[#ffe3b0] text-[#4a3000]" },
  tenable: { title: "Tenable", mark: "✓", box: "bg-[#c4f0dc] text-[#06402c]" },
};

export function verdictLevel(breaches: ScenarioResult["constraint_breaches"] = []): VerdictLevel {
  if (breaches.some((breach) => breach.code === "MAX_MOBILIZABLE_LIQUIDITY")) return "blocked";
  if (breaches.some((breach) => breach.severity === "breach")) return "breach";
  return breaches.some((breach) => breach.severity === "warning") ? "warning" : "tenable";
}

export function verdictTitle(level: VerdictLevel): string {
  return `${LOOK[level].mark} ${LOOK[level].title}`;
}

/** Les motifs viennent de l'API ; seule leur mise en valeur est décidée ici. */
export function Verdict(props: {
  breaches: ScenarioResult["constraint_breaches"];
  brief: DecisionBrief | null;
  /** Sur une seule ligne quand la place le permet. */
  wide?: boolean;
}) {
  const { breaches = [], brief, wide = false } = props;
  const level = verdictLevel(breaches);
  const option = brief?.compared_options.at(-1);
  return (
    <div
      className={`rounded-xl px-4 py-2.5 text-[15px] leading-snug ${LOOK[level].box} ${
        wide ? "flex flex-wrap items-baseline gap-x-3" : ""
      }`}
    >
      <strong className="block text-[17px]">{verdictTitle(level)}</strong>
      {breaches.length > 0 && level !== "blocked"
        ? breaches.map((breach) => <p key={breach.code}>{breach.message}</p>)
        : null}
      {brief?.compared_options[0].status === "breach" ? (
        <p className="font-semibold">Déjà sous le seuil sans placement.</p>
      ) : null}
      {level === "blocked" ? <p>{breaches[0].message}</p> : null}
      {level === "tenable" && option ? (
        <p>
          Point bas de {amount(option.lowest_liquidity)} le {date(option.lowest_date, "dayMonth")}.
        </p>
      ) : null}
      {brief && (level === "tenable" || level === "warning") ? (
        <p className="font-semibold">
          Tient si les clients versent jusqu'à{" "}
          {percent(brief.stress_test.max_supported_drop_pct, 1)} de moins.
        </p>
      ) : null}
    </div>
  );
}
