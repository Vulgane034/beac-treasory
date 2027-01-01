import { Status } from "../components/Status";
import { useGroup } from "../features/group";
import { amount, percent } from "../services/format";

function Cell({ value, below }: { value: string; below: boolean }) {
  return (
    <td className="py-1 pr-2">
      <span
        className={`block rounded-lg px-3 py-2.5 font-semibold ${
          below ? "bg-[#ffd9d4] text-[#7a1018]" : "bg-[#c4f0dc] text-[#06402c]"
        }`}
      >
        {below ? "✕" : "✓"} {amount(value)}
      </span>
    </td>
  );
}

export function ResiliencePage() {
  const { group } = useGroup();
  const { entities, constraint_set, horizon_days } = group;
  const shocks = entities[0].stress_test.points.map((point) => point.shock_pct);
  const floor = Number(constraint_set.liquidity_floor);
  return (
    <section className="card flex flex-1 flex-col gap-3">
      <div>
        <h2 className="text-xl font-bold">Et si les clients versent moins que prévu ?</h2>
        <p className="text-muted">
          Point bas de chaque banque sur {horizon_days} jours, sans nouveau placement. Seuil interne
          fictif : {amount(floor)}.
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px]">
          <thead className="text-left text-[15px] text-muted">
            <tr>
              <th className="pb-1 font-medium">Banque</th>
              <th className="pb-1 font-medium">Comme prévu</th>
              {shocks.map((shock) => (
                <th key={shock} className="pb-1 font-medium">
                  -{percent(shock, 0)} d'encaissements
                </th>
              ))}
              <th className="pb-1 font-medium">Baisse supportée</th>
            </tr>
          </thead>
          <tbody>
            {entities.map((item) => (
              <tr key={item.entity.entity_id} className="border-t border-line">
                <th scope="row" className="py-1.5 pr-3 text-left">
                  {item.entity.entity_name}
                  <span className="block text-[15px] font-normal text-muted">
                    {item.entity.country}
                  </span>
                </th>
                <Cell value={item.lowest_liquidity} below={item.status === "breach"} />
                {item.stress_test.points.map((point) => (
                  <Cell
                    key={point.shock_pct}
                    value={point.lowest_liquidity}
                    below={point.below_floor}
                  />
                ))}
                <td className="whitespace-nowrap font-bold">
                  {item.status === "breach" ? (
                    <Status status="breach" />
                  ) : (
                    percent(item.stress_test.max_supported_drop_pct, 1)
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-auto text-[15px] text-muted">
        Seuls les encaissements clients estimés baissent, de façon uniforme. Les échéances
        contractuelles ne bougent pas. L'ampleur des chocs est une hypothèse, à valider avec la
        Trésorerie.
      </p>
    </section>
  );
}
