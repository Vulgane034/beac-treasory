import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { BankChart } from "../components/BankChart";
import { FlowBars, FlowLegend } from "../components/FlowBars";
import { MaturityList } from "../components/MaturityList";
import { Failure, Loading } from "../components/States";
import { Status } from "../components/Status";
import { useGroup, useOpenBank } from "../features/group";
import { useRole } from "../features/session";
import { amount, date } from "../services/format";
import { useFlows } from "../services/simulation";

function Figure(props: { label: string; value: string; note: string; alert?: boolean }) {
  return (
    <div className="min-w-[130px] flex-1 border-line px-4 max-xl:px-3 [&:not(:first-child)]:border-l">
      <dt className="text-[15px] text-muted">{props.label}</dt>
      <dd className={`text-[26px] font-bold leading-tight ${props.alert ? "text-bad" : ""}`}>
        {props.value}
      </dd>
      <dd className="text-sm text-muted">{props.note}</dd>
    </div>
  );
}

function Block(props: { title: string; to: string; more: string; children: ReactNode }) {
  return (
    <section className="card flex min-h-[220px] flex-col gap-1.5 py-3 md:min-h-0">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="font-bold">{props.title}</h2>
        <Link to={props.to} className="whitespace-nowrap text-[15px] font-semibold underline">
          {props.more}
        </Link>
      </div>
      {props.children}
    </section>
  );
}

export function GroupPage() {
  const { group } = useGroup();
  const openBank = useOpenBank();
  const flows = useFlows(useRole(), null);
  const needs = Number(group.total_outflows) - Number(group.total_inflows);
  const short = group.entities.filter(({ status }) => status === "breach");
  const floor = Number(group.constraint_set.liquidity_floor);
  const upcoming = [...(flows.data?.maturities ?? [])]
    .filter((item) => item.direction === "outflow")
    .slice(0, 4);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {group.missing_entities.length > 0 ? (
        <p role="alert" className="rounded-xl bg-[#ffe3b0] px-4 py-2 font-semibold text-[#4a3000]">
          Total incomplet : aucune position pour{" "}
          {group.missing_entities.map((entity) => entity.entity_name).join(", ")}.
        </p>
      ) : null}
      <dl className="card flex flex-none flex-wrap gap-y-3 px-1 py-3">
        <Figure
          label="Disponible groupe"
          value={amount(group.available_liquidity)}
          note={`${group.entities.length} banques, en FCFA`}
        />
        <Figure
          label="Mobilisable"
          value={amount(group.mobilizable_liquidity)}
          note="utilisable tout de suite"
        />
        <Figure
          label={`Besoins nets, ${group.horizon_days} jours`}
          value={amount(needs)}
          note={`solde final ${amount(group.end_liquidity)}`}
        />
        <Figure
          label="Point bas du groupe"
          value={amount(group.lowest_liquidity)}
          note={`le ${date(group.lowest_date, "dayMonth")}`}
        />
        <Figure
          label="Manque à couvrir"
          value={amount(group.total_shortfall)}
          note={
            short.length > 0
              ? short.map(({ entity }) => entity.entity_name).join(", ")
              : "aucune banque sous le seuil"
          }
          alert={short.length > 0}
        />
      </dl>

      <div className="grid min-h-0 flex-1 gap-3 md:grid-cols-[5fr_8fr] md:grid-rows-[auto_minmax(0,1fr)]">
        <Block title="Liquidité, en milliards" to="/filiales" more="Par banque">
          <BankChart days={group.projection} label="Liquidité du groupe" />
        </Block>

        <section className="card flex flex-col py-3">
          <h2 className="pb-1 font-bold">Situation des banques</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[440px] text-[15px]">
              <thead className="text-left text-muted">
                <tr>
                  <th className="font-medium">Banque</th>
                  <th className="font-medium">Disponible</th>
                  <th className="font-medium">Point bas</th>
                  <th className="font-medium">Marge</th>
                  <th className="font-medium">Seuil</th>
                </tr>
              </thead>
              <tbody>
                {group.entities.map((item) => (
                  <tr key={item.entity.entity_id} className="border-t border-line">
                    <th scope="row" className="whitespace-nowrap pr-2 text-left font-semibold">
                      <button
                        type="button"
                        className="min-h-7 text-left underline decoration-line decoration-2 underline-offset-4 hover:decoration-invested"
                        onClick={() => openBank(item.entity.entity_id)}
                      >
                        {item.entity.entity_name}
                      </button>
                      <span className="font-normal text-muted"> {item.entity.country}</span>
                    </th>
                    <td className="whitespace-nowrap pr-2">{amount(item.available_liquidity)}</td>
                    <td className="whitespace-nowrap pr-2">
                      {amount(item.lowest_liquidity)}
                      <span className="text-muted"> le {date(item.lowest_date, "short")}</span>
                    </td>
                    <td className={`pr-2 ${item.status === "breach" ? "font-bold text-bad" : ""}`}>
                      {amount(item.margin_to_floor)}
                    </td>
                    <td>
                      <Status status={item.status} short />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-auto pt-1 text-sm text-muted">
            Seuil interne fictif de {amount(floor)} par banque. Transferts entre banques à
            confirmer.
          </p>
        </section>

        <Block title="Prochaines sorties" to="/echeances" more="Calendrier">
          {flows.data ? (
            <MaturityList items={upcoming} empty="Aucune sortie contractuelle sur la période." />
          ) : flows.error ? (
            <Failure error={flows.error} />
          ) : (
            <Loading>Chargement…</Loading>
          )}
        </Block>

        <Block title="Entrées et sorties, en milliards" to="/flux" more="Détail des flux">
          {flows.data ? (
            <>
              <FlowLegend />
              <FlowBars daily={flows.data.daily} />
            </>
          ) : (
            <Loading>Chargement…</Loading>
          )}
        </Block>
      </div>
    </div>
  );
}
