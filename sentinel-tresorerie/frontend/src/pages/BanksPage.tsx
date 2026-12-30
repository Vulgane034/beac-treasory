import { BankChart } from "../components/BankChart";
import { Status } from "../components/Status";
import { useGroup, useOpenBank } from "../features/group";
import { amount, date } from "../services/format";

export function BanksPage() {
  const { group } = useGroup();
  const openBank = useOpenBank();
  const floor = Number(group.constraint_set.liquidity_floor);
  const short = group.entities.filter(({ status }) => status === "breach");
  const strongest = group.entities.reduce((best, item) =>
    Number(item.margin_to_floor) > Number(best.margin_to_floor) ? item : best,
  );
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <section className="card flex-none py-3">
        {short.length > 0 ? (
          <p>
            <strong>
              {short.map(({ entity }) => entity.entity_name).join(", ")} : il manque{" "}
              {amount(group.total_shortfall)}
            </strong>{" "}
            pour rester au seuil. {strongest.entity.entity_name} garde{" "}
            {amount(strongest.margin_to_floor)} au-dessus du sien au plus bas.{" "}
            <span className="text-muted">
              Un transfert entre banques dépend des règles de change et des limites internes : à
              confirmer par la Trésorerie.
            </span>
          </p>
        ) : (
          <p>Aucune banque ne passe sous le seuil sur {group.horizon_days} jours.</p>
        )}
      </section>
      <div className="grid min-h-0 flex-1 gap-3 md:auto-rows-[minmax(230px,1fr)] md:grid-cols-2">
        {group.entities.map((item) => (
          <section
            key={item.entity.entity_id}
            className="card flex min-h-[250px] flex-col gap-1 py-3 md:min-h-0"
          >
            <div className="flex flex-wrap items-center justify-between gap-x-3">
              <h2 className="text-lg font-bold">
                {item.entity.entity_name}
                <span className="font-normal text-muted"> {item.entity.country}</span>
              </h2>
              <Status status={item.status} />
            </div>
            <p className="text-[15px]">
              {amount(item.available_liquidity)} disponibles, point bas de{" "}
              <strong className={item.status === "breach" ? "text-bad" : ""}>
                {amount(item.lowest_liquidity)}
              </strong>{" "}
              le {date(item.lowest_date, "dayMonth")}
            </p>
            <BankChart
              days={item.projection}
              floor={floor}
              status={item.status}
              label={item.entity.entity_name}
            />
            <div className="flex items-center justify-between gap-3 text-[15px]">
              <span className="text-muted">
                {item.first_day_below_floor
                  ? `Sous le seuil dès le ${date(item.first_day_below_floor, "dayMonth")}`
                  : `Marge au seuil : ${amount(item.margin_to_floor)}`}
              </span>
              <button
                type="button"
                className="min-h-9 whitespace-nowrap font-semibold underline"
                onClick={() => openBank(item.entity.entity_id)}
              >
                Voir la projection
              </button>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
