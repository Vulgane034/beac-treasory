import { useCreateBrief, useCurrentSimulation, useScenario } from "../features/scenario";
import { useRole } from "../features/session";

export function CreateBriefButton({ className = "" }: { className?: string }) {
  const { placement } = useScenario();
  const { data, upToDate } = useCurrentSimulation();
  const create = useCreateBrief();
  const readOnly = useRole() === "auditor";
  const possible = !readOnly && placement !== null && upToDate && Boolean(data?.brief);
  return (
    <div className={className}>
      <button
        type="button"
        className="btn-primary w-full"
        disabled={!possible || create.isPending}
        onClick={() => create.mutate()}
      >
        {readOnly
          ? "Lecture seule"
          : create.isPending
            ? "Création en cours…"
            : "Créer la fiche de décision"}
      </button>
      {create.error ? (
        <p role="alert" className="mt-1 text-[15px] text-bad">
          {create.error.message}
        </p>
      ) : null}
    </div>
  );
}
