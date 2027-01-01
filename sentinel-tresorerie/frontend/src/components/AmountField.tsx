import { useId } from "react";
import { useScenario } from "../features/scenario";
import { useRole } from "../features/session";
import { amount as formatAmount } from "../services/format";

const STEP = 100_000_000;

/** De 0 à tout le disponible : on peut donc voir un placement trop élevé être bloqué. */
export function AmountField({ compact = false }: { compact?: boolean }) {
  const id = useId();
  const { amount, setAmount, situation } = useScenario();
  const max = Number(situation.position.available_liquidity);
  return (
    <div className={compact ? "flex flex-wrap items-center gap-x-3" : ""}>
      <label htmlFor={id} className={compact ? "font-bold" : "text-muted"}>
        Montant à placer
      </label>
      <output
        htmlFor={id}
        className={compact ? "text-xl font-bold" : "block text-3xl font-bold leading-tight"}
      >
        {formatAmount(amount)} FCFA
      </output>
      <input
        id={id}
        type="range"
        min={0}
        max={max}
        step={STEP}
        value={amount}
        disabled={useRole() === "auditor"}
        aria-valuetext={`${formatAmount(amount)} FCFA`}
        onChange={(event) => setAmount(Number(event.target.value))}
        className={`m-0 h-8 accent-invested ${compact ? "w-44" : "w-full"}`}
      />
    </div>
  );
}
