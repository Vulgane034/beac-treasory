import {
  Area,
  ComposedChart,
  Line,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { LiquidityPoint } from "../services/api";
import { amount, date, decimal } from "../services/format";

interface Row {
  day: string;
  reference: number;
  invested: number | null;
}

function Hint({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <strong className="block">{date(row.day, "day")}</strong>
      <span className="block">Sans placement : {amount(row.reference)}</span>
      {row.invested !== null ? (
        <span className="block">Avec placement : {amount(row.invested)}</span>
      ) : null}
    </div>
  );
}

/** Décalée du trait et cernée de la couleur du fond, pour rester lisible sur les courbes. */
function LowestLabel(props: {
  text: string;
  atEnd: boolean;
  viewBox?: { x: number; y: number; width: number };
}) {
  const { text, atEnd, viewBox } = props;
  if (!viewBox) return null;
  const center = viewBox.x + viewBox.width / 2;
  return (
    <text
      x={atEnd ? center - 2 : center + 6}
      y={viewBox.y - 7}
      textAnchor={atEnd ? "end" : "start"}
      fill="var(--ink)"
      stroke="var(--surface)"
      strokeWidth={4}
      paintOrder="stroke"
      fontSize={15}
      fontWeight={600}
    >
      {text}
    </text>
  );
}

/** Courbes fournies par l'API. `invested` : projection avec placement, si elle est connue. */
export function LiquidityChart(props: {
  reference: LiquidityPoint[];
  invested: LiquidityPoint[] | null;
  floor: number;
  days: number;
}) {
  const { reference, invested, floor, days } = props;
  const rows: Row[] = reference.slice(0, days + 1).map((point, index) => ({
    day: point.projected_date,
    reference: Number(point.baseline_liquidity),
    invested: invested ? Number(invested[index].post_investment_liquidity) : null,
  }));
  const shown = (row: Row) => row.invested ?? row.reference;
  const lowest = rows.reduce((low, row) => (shown(row) < shown(low) ? row : low), rows[0]);
  const values = rows.flatMap((row) => [row.reference, shown(row)]);
  const bottom = Math.min(0, Math.floor(Math.min(...values) / 1e9 / 2) * 2);
  const top = Math.max(2, Math.ceil(Math.max(...values) / 1e9 / 2) * 2);
  const ticks = Array.from({ length: (top - bottom) / 2 + 1 }, (_, i) => (bottom + i * 2) * 1e9);
  const color = invested ? "var(--invested)" : "var(--reference)";

  return (
    <div
      className="min-h-0 flex-1"
      role="img"
      aria-label={
        `Liquidité projetée du ${date(rows[0].day, "dayMonth")} au ` +
        `${date(rows[rows.length - 1].day, "dayMonth")}. Point bas de ` +
        `${amount(shown(lowest))} le ${date(lowest.day, "dayMonth")}.`
      }
    >
      <ResponsiveContainer width="100%" height="100%" minHeight={180}>
        <ComposedChart data={rows} margin={{ top: 18, right: 18, bottom: 0, left: 0 }}>
          <XAxis
            dataKey="day"
            tickFormatter={(day: string) => date(day, "short")}
            stroke="var(--muted)"
            tick={{ fontSize: 14, fill: "var(--muted)" }}
            tickLine={false}
            minTickGap={36}
          />
          <YAxis
            domain={[bottom * 1e9, top * 1e9]}
            ticks={ticks}
            tickFormatter={(value: number) => decimal(value / 1e9, 0)}
            tick={{ fontSize: 14, fill: "var(--muted)" }}
            axisLine={false}
            tickLine={false}
            width={34}
          />
          {ticks.map((tick) => (
            <ReferenceLine key={tick} y={tick} stroke="var(--line)" />
          ))}
          <Tooltip content={<Hint />} cursor={{ stroke: "var(--muted)" }} />
          {invested ? (
            <Area
              dataKey="invested"
              baseValue={bottom * 1e9}
              fill="var(--invested)"
              fillOpacity={0.1}
              stroke="none"
              activeDot={false}
              isAnimationActive={false}
            />
          ) : null}
          <ReferenceLine
            y={floor}
            stroke="var(--muted)"
            strokeDasharray="6 4"
            label={{
              value: `Seuil interne fictif ${amount(floor)}`,
              position: "insideBottomLeft",
              fill: "var(--muted)",
              fontSize: 13.5,
            }}
          />
          <Line
            dataKey="reference"
            stroke="var(--reference)"
            strokeWidth={2.5}
            dot={false}
            isAnimationActive={false}
          />
          {invested ? (
            <Line
              dataKey="invested"
              stroke="var(--invested)"
              strokeWidth={3}
              dot={false}
              isAnimationActive={false}
            />
          ) : null}
          <ReferenceDot
            x={lowest.day}
            y={shown(lowest)}
            r={6}
            fill={color}
            stroke="var(--surface)"
            strokeWidth={3}
            label={
              <LowestLabel text={amount(shown(lowest))} atEnd={lowest === rows[rows.length - 1]} />
            }
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
