import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MarketView } from "../services/api";
import { decimal, percent } from "../services/format";

/** Une couleur par État, quel que soit le nombre de courbes affichées. */
const COLORS: Record<string, string> = {
  Cameroun: "var(--country-1)",
  Congo: "var(--country-2)",
  Gabon: "var(--country-3)",
};
export const countryColor = (country: string) => COLORS[country] ?? "var(--muted)";

const YEARS = [1, 2, 3, 5, 7, 10];
type Row = { tenor: number; label: string } & Record<string, number | string>;

function Hint({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const { tenor: _tenor, label, ...rates } = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <strong className="block">{label}</strong>
      {Object.entries(rates)
        .sort((a, b) => Number(b[1]) - Number(a[1]))
        .map(([country, rate]) => (
          <span key={country} className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ background: countryColor(country) }}
            />
            {country} : {percent(rate)}
          </span>
        ))}
    </div>
  );
}

function EndLabel(props: { index?: number; x?: number; y?: number; last: number; text: string }) {
  const { index, x = 0, y = 0, last, text } = props;
  if (index !== last) return null;
  return (
    <text x={x + 9} y={y + 5} fill="var(--ink)" fontSize={15} fontWeight={600}>
      {text}
    </text>
  );
}

/** Taux publiés par la BEAC. `funding` : coût moyen du refinancement, pour comparer. */
export function YieldChart(props: {
  curves: MarketView["curves"];
  funding?: { rate: number; label: string };
}) {
  const { curves, funding } = props;
  const rows = new Map<number, Row>();
  for (const curve of curves) {
    for (const point of curve.points) {
      const tenor = Number(point.tenor_days);
      const row = rows.get(tenor) ?? { tenor, label: point.item };
      rows.set(tenor, { ...row, [curve.country]: Number(point.value) });
    }
  }
  const data = [...rows.values()].sort((a, b) => a.tenor - b.tenor);
  const values = curves.flatMap((curve) => curve.points.map((point) => Number(point.value)));
  const all = funding ? [...values, funding.rate] : values;
  const bottom = Math.floor(Math.min(...all) / 2) * 2;
  const top = Math.ceil(Math.max(...all) / 2) * 2;
  const ticks = Array.from({ length: (top - bottom) / 2 + 1 }, (_, i) => bottom + i * 2);
  return (
    <div
      className="min-h-0 flex-1"
      role="img"
      aria-label={`Courbes des taux : ${curves
        .map(({ country, points }) => {
          const last = points[points.length - 1];
          return `${country}, ${percent(points[0].value)} à ${points[0].item} et ${percent(last.value)} à ${last.item}`;
        })
        .join(" ; ")}.`}
    >
      <ResponsiveContainer width="100%" height="100%" minHeight={220}>
        <LineChart data={data} margin={{ top: 10, right: 92, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis
            dataKey="tenor"
            type="number"
            domain={[0, "dataMax"]}
            ticks={YEARS.map((years) => Math.floor(years * 365.25))}
            tickFormatter={(days: number) => {
              const years = Math.round(days / 365.25);
              return years === 1 ? "1 an" : `${years} ans`;
            }}
            stroke="var(--muted)"
            tick={{ fontSize: 14, fill: "var(--muted)" }}
            tickLine={false}
          />
          <YAxis
            domain={[bottom, top]}
            ticks={ticks}
            tickFormatter={(rate: number) => `${decimal(rate, 0)} %`}
            tick={{ fontSize: 14, fill: "var(--muted)" }}
            axisLine={false}
            tickLine={false}
            width={46}
          />
          <Tooltip content={<Hint />} cursor={{ stroke: "var(--muted)" }} />
          {funding ? (
            <ReferenceLine
              y={funding.rate}
              stroke="var(--muted)"
              strokeDasharray="6 4"
              label={{
                value: funding.label,
                position: "insideTopRight",
                fill: "var(--muted)",
                fontSize: 14,
              }}
            />
          ) : null}
          {curves.map(({ country, points }) => (
            <Line
              key={country}
              dataKey={country}
              stroke={countryColor(country)}
              strokeWidth={2.5}
              dot={{ r: 2.5, strokeWidth: 0, fill: countryColor(country) }}
              isAnimationActive={false}
              label={<EndLabel last={points.length - 1} text={country} />}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
