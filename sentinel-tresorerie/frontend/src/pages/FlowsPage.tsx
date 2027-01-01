import { FlowBars, FlowLegend } from "../components/FlowBars";
import { Failure, Loading } from "../components/States";
import { useGroup } from "../features/group";
import { useRole } from "../features/session";
import type { FlowReport } from "../services/api";
import { amount, percent } from "../services/format";
import { categoryLabel } from "../services/labels";
import { useFlows } from "../services/simulation";

function Natures(props: { title: string; items: FlowReport["categories"]; color: string }) {
  return (
    <section>
      <h2 className="font-bold">{props.title}</h2>
      <ul>
        {props.items.map((item) => (
          <li key={item.category} className="pt-2 text-[15px]">
            <span className="flex justify-between gap-3">
              <span>{categoryLabel(item.category)}</span>
              <span className="whitespace-nowrap">
                <strong className="font-semibold">{amount(item.amount)}</strong>
                <span className="text-muted"> {percent(item.share_pct, 0)}</span>
              </span>
            </span>
            <span className="mt-1 block h-1.5 rounded-full bg-tint">
              <span
                className={`block h-full rounded-full ${props.color}`}
                style={{ width: `${Number(item.share_pct)}%` }}
              />
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function FlowsPage() {
  const { scope } = useGroup();
  const { data, error, refetch } = useFlows(useRole(), scope?.entity.entity_id ?? null);
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement des flux…</Loading>;
  const net = Number(data.total_inflows) - Number(data.total_outflows);
  const of = (direction: "inflow" | "outflow") =>
    data.categories.filter((item) => item.direction === direction);
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 md:flex-row">
      <section className="card flex min-h-[380px] flex-1 flex-col gap-2 md:min-h-0">
        <dl className="flex flex-wrap gap-x-8 gap-y-1">
          <div>
            <dt className="text-[15px] text-muted">Entrées à {data.horizon_days} jours</dt>
            <dd className="text-2xl font-bold">{amount(data.total_inflows)}</dd>
          </div>
          <div>
            <dt className="text-[15px] text-muted">Sorties</dt>
            <dd className="text-2xl font-bold">{amount(data.total_outflows)}</dd>
          </div>
          <div>
            <dt className="text-[15px] text-muted">Solde des flux</dt>
            <dd className="text-2xl font-bold">{amount(net)}</dd>
          </div>
        </dl>
        <div className="flex flex-wrap justify-between gap-x-4">
          <FlowLegend />
          <span className="text-[15px] text-muted">par jour, en milliards de FCFA</span>
        </div>
        <FlowBars daily={data.daily} />
        <p className="text-sm text-muted">
          Clients : montants estimés. Les autres flux sont contractuels, date et montant connus.
        </p>
      </section>
      <section className="card flex flex-none flex-col gap-4 md:w-80 md:overflow-auto">
        <Natures title="D'où vient l'argent" items={of("inflow")} color="bg-reference" />
        <Natures title="Où il part" items={of("outflow")} color="bg-invested" />
      </section>
    </div>
  );
}
