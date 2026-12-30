import { date } from "../services/format";

interface Sourced {
  source_name: string;
  source_url: string;
  retrieved_on: string;
}

/** Provenance des données publiques affichées, sans répéter une même source. */
export function Sources({ of }: { of: Sourced[] }) {
  const unique = [...new Map(of.map((row) => [row.source_url, row])).values()];
  if (unique.length === 0) return null;
  const last = unique.reduce((day, row) => (row.retrieved_on > day ? row.retrieved_on : day), "");
  return (
    <p className="flex-none text-sm text-muted">
      Sources :{" "}
      {unique.map((row, index) => (
        <span key={row.source_url}>
          {index > 0 ? " ; " : ""}
          <a href={row.source_url} target="_blank" rel="noreferrer" className="underline">
            {row.source_name}
          </a>
        </span>
      ))}
      . Relevé le {date(last, "full")}.
    </p>
  );
}
