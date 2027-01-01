import {
  Area,
  AreaChart,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { EntitySummary, GroupView } from "../services/api";
import { axisTicks } from "../services/axis";
import { amount, billions, date } from "../services/format";

type Days = GroupView["projection"];

interface Row {
  day: string;
  value: number;
}

function Hint({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const { day, value } = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-1.5 text-sm shadow-lg">
      <strong className="block">{date(day, "day")}</strong>
      {amount(value)}
    </div>
  );
}

/** Une seule courbe de liquidité. `floor` : absent pour le groupe, qui n'a pas de seuil. */
export function BankChart(props: {
  days: Days;
  floor?: number;
  status?: EntitySummary["status"];
  label: string;
}) {
  const { days, floor, status = "tenable", label } = props;
  const rows: Row[] = days.map((day) => ({
    day: day.projected_date,
    value: Number(day.liquidity),
  }));
  const low = rows.reduce((least, row) => (row.value < least.value ? row : least), rows[0]);
  const ticks = axisTicks(
    rows.map((row) => row.value),
    3,
  );
  const color = status === "breach" ? "var(--bad)" : "var(--reference)";
  return (
    <div
      className="min-h-0 flex-1"
      role="img"
      aria-label={`${label} : point bas de ${amount(low.value)} le ${date(low.day, "dayMonth")}.`}
    >
      <ResponsiveContainer width="100%" height="100%" minHeight={70}>
        <AreaChart data={rows} margin={{ top: 10, right: 10, bottom: 0, left: 0 }}>
          <XAxis
            dataKey="day"
            tickFormatter={(day: string) => date(day, "short")}
            stroke="var(--muted)"
            tick={{ fontSize: 13, fill: "var(--muted)" }}
            tickLine={false}
            minTickGap={44}
            height={22}
          />
          <YAxis
            domain={[ticks[0], ticks[ticks.length - 1]]}
            ticks={ticks}
            tickFormatter={billions}
            tick={{ fontSize: 13, fill: "var(--muted)" }}
            axisLine={false}
            tickLine={false}
            width={34}
          />
          <Tooltip content={<Hint />} cursor={{ stroke: "var(--muted)" }} />
          <ReferenceLine y={0} stroke="var(--line)" />
          {floor !== undefined ? (
            <ReferenceLine y={floor} stroke="var(--muted)" strokeDasharray="6 4" />
          ) : null}
          <Area
            dataKey="value"
            stroke={color}
            strokeWidth={2.5}
            fill={color}
            fillOpacity={0.1}
            isAnimationActive={false}
          />
          <ReferenceDot
            x={low.day}
            y={low.value}
            r={5}
            fill={color}
            stroke="var(--surface)"
            strokeWidth={2.5}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
