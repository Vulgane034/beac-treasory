import { Bar, BarChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { FlowReport } from "../services/api";
import { axisTicks } from "../services/axis";
import { amount, billions, date } from "../services/format";

interface Row {
  day: string;
  inflows: number;
  outflows: number;
}

function Hint({ active, payload }: { active?: boolean; payload?: { payload: Row }[] }) {
  if (!active || !payload?.length) return null;
  const { day, inflows, outflows } = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <strong className="block">{date(day, "day")}</strong>
      <span className="block">Entrées : {amount(inflows)}</span>
      <span className="block">Sorties : {amount(-outflows)}</span>
    </div>
  );
}

export function FlowLegend() {
  return (
    <ul className="flex gap-4 text-[15px] text-muted">
      <li className="flex items-center gap-2">
        <span className="h-3 w-3 rounded-sm bg-reference" />
        Entrées
      </li>
      <li className="flex items-center gap-2">
        <span className="h-3 w-3 rounded-sm bg-invested" />
        Sorties
      </li>
    </ul>
  );
}

/** Entrées au-dessus de zéro, sorties au-dessous, jour par jour. */
export function FlowBars({ daily }: { daily: FlowReport["daily"] }) {
  const rows: Row[] = daily.map((day) => ({
    day: day.flow_date,
    inflows: Number(day.inflows),
    outflows: -Number(day.outflows),
  }));
  const worst = rows.reduce((max, row) => (row.outflows < max.outflows ? row : max), rows[0]);
  const ticks = axisTicks(rows.flatMap((row) => [row.inflows, row.outflows]));
  return (
    <div
      className="min-h-0 flex-1"
      role="img"
      aria-label={
        `Entrées et sorties par jour. Plus forte sortie : ` +
        `${amount(-worst.outflows)} le ${date(worst.day, "dayMonth")}.`
      }
    >
      <ResponsiveContainer width="100%" height="100%" minHeight={90}>
        <BarChart
          data={rows}
          stackOffset="sign"
          barCategoryGap={2}
          margin={{ top: 6, right: 6, bottom: 0, left: 0 }}
        >
          <XAxis
            dataKey="day"
            tickFormatter={(day: string) => date(day, "short")}
            stroke="var(--muted)"
            tick={{ fontSize: 13, fill: "var(--muted)" }}
            tickLine={false}
            minTickGap={40}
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
          <Tooltip content={<Hint />} cursor={{ fill: "var(--tint)" }} />
          <Bar
            dataKey="inflows"
            stackId="flows"
            fill="var(--reference)"
            radius={[3, 3, 0, 0]}
            isAnimationActive={false}
          />
          <Bar
            dataKey="outflows"
            stackId="flows"
            fill="var(--invested)"
            radius={[3, 3, 0, 0]}
            isAnimationActive={false}
          />
          <ReferenceLine y={0} stroke="var(--muted)" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
