import type { EntitySummary } from "../services/api";

const LOOK: Record<
  EntitySummary["status"],
  { text: string; short: string; mark: string; tone: string }
> = {
  tenable: {
    text: "Au-dessus du seuil",
    short: "Au-dessus",
    mark: "✓",
    tone: "bg-[#c4f0dc] text-[#06402c]",
  },
  warning: {
    text: "Proche du seuil",
    short: "Proche",
    mark: "!",
    tone: "bg-[#ffe3b0] text-[#4a3000]",
  },
  breach: {
    text: "Sous le seuil",
    short: "Dessous",
    mark: "✕",
    tone: "bg-[#ffd9d4] text-[#7a1018]",
  },
};

/** `short` : dans une colonne déjà intitulée « Seuil ». */
export function Status(props: { status: EntitySummary["status"]; short?: boolean }) {
  const { status, short: abridged = false } = props;
  const { text, short, mark, tone } = LOOK[status];
  return (
    <span className={`whitespace-nowrap rounded-md px-2 py-0.5 text-sm font-semibold ${tone}`}>
      {mark} {abridged ? short : text}
    </span>
  );
}
