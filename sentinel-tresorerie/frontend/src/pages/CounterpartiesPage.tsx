import { Badge } from "../components/Badge";
import { Failure, Loading } from "../components/States";
import { useGroup } from "../features/group";
import { useRole } from "../features/session";
import type { RiskView } from "../services/api";
import { amount, percent } from "../services/format";
import { useRisk } from "../services/simulation";

type Item = RiskView["counterparties"][number];
type Status = Item["status"];

const LOOK: Record<Status, { level: "met" | "near" | "breach" | "neutral"; text: string }> = {
  met: { level: "met", text: "Respectée" },
  near: { level: "near", text: "Proche" },
  breach: { level: "breach", text: "Dépassée" },
  to_confirm: { level: "neutral", text: "À confirmer" },
  no_limit: { level: "neutral", text: "Sans objet" },
};
const TEXT: Record<Status, string> = {
  met: "text-muted",
  near: "font-semibold text-ink",
  breach: "font-bold text-bad",
  to_confirm: "text-muted",
  no_limit: "text-muted",
};

export function CounterpartiesPage() {
  const { group, scope, nameOf } = useGroup();
  const { data, error, refetch } = useRisk(useRole());
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement des engagements…</Loading>;

  const bankId = scope?.entity.entity_id;
  const at = (item: Item, entityId: string) =>
    item.by_entity.find((bank) => bank.entity_id === entityId);
  const statusOf = (item: Item): Status =>
    bankId ? (at(item, bankId)?.status ?? "no_limit") : item.status;
  const rows = data.counterparties.filter((item) => !bankId || at(item, bankId));
  const names = (status: Status) =>
    rows
      .filter((item) => statusOf(item) === status)
      .map(({ counterparty }) => counterparty.counterparty_name.split(",")[0])
      .join(", ");
  const over = rows.filter((item) => statusOf(item) === "breach");
  const states = data.counterparties
    .filter(({ counterparty }) => counterparty.counterparty_type === "sovereign")
    .reduce((sum, item) => sum + Number(item.amount), 0);
  const rule = data.single_exposure_rule;
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <section className="card flex-none py-3">
        <p>
          {over.length > 0 ? (
            <strong>
              {over
                .map(
                  (item) =>
                    `${item.counterparty.counterparty_name} dépasse la limite de la ${nameOf(item.worst_entity_id)} de ${amount(item.excess)}`,
                )
                .join(", ")}
              .{" "}
            </strong>
          ) : (
            <strong>Aucun client au-dessus de la limite. </strong>
          )}
          {names("near") ? `Proche : ${names("near")}. ` : ""}
          Total engagé : {amount(data.total_exposure)}, dont{" "}
          {percent((states * 100) / Number(data.total_exposure), 0)} sur des États.
        </p>
      </section>
      <section className="card flex min-h-0 flex-1 flex-col gap-1 py-3">
        <h2 className="font-bold">
          {scope
            ? `Qui doit de l'argent à la ${scope.entity.entity_name}`
            : "Qui nous doit combien, et en % des fonds propres"}
        </h2>
        <div className="min-h-0 flex-1 overflow-auto">
          <table className={`w-full min-w-[780px] text-[15px] ${bankId ? "" : "h-full"}`}>
            <thead className="text-left text-muted">
              <tr>
                <th className="font-medium">Contrepartie</th>
                {group.entities.map(({ entity }) => (
                  <th
                    key={entity.entity_id}
                    className={`whitespace-nowrap px-1 text-right font-medium ${entity.entity_id === bankId ? "bg-tint text-ink" : ""}`}
                  >
                    {entity.entity_name}
                    <span className="block text-sm font-normal">
                      limite {amount(data.single_exposure_limits[entity.entity_id])}
                    </span>
                  </th>
                ))}
                <th className="pl-2 text-right font-medium">Groupe</th>
                <th className="pl-5 font-medium">Limite</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => {
                const { level, text } = LOOK[statusOf(item)];
                return (
                  <tr key={item.counterparty.counterparty_id} className="border-t border-line">
                    <th
                      scope="row"
                      className={`pr-2 text-left font-semibold ${bankId ? "py-2" : "py-0.5"}`}
                    >
                      {item.counterparty.counterparty_name}
                    </th>
                    {group.entities.map(({ entity }) => {
                      const bank = at(item, entity.entity_id);
                      const tint = entity.entity_id === bankId ? "bg-tint" : "";
                      return (
                        <td
                          key={entity.entity_id}
                          className={`whitespace-nowrap px-1 text-right ${tint}`}
                        >
                          {bank ? (
                            <>
                              {amount(bank.amount)}
                              {bank.status === "no_limit" ? null : (
                                <span
                                  className={`ml-1.5 inline-block w-11 text-sm ${TEXT[bank.status]}`}
                                >
                                  {percent(bank.own_funds_pct, 0)}
                                </span>
                              )}
                            </>
                          ) : (
                            <span className="text-muted">-</span>
                          )}
                        </td>
                      );
                    })}
                    <td className="whitespace-nowrap pl-2 text-right font-bold">
                      {amount(item.amount)}
                    </td>
                    <td className="pl-5">
                      <Badge level={level}>{text}</Badge>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-muted">
          Règle {rule.authority} : un client ne dépasse pas {percent(rule.threshold_pct, 0)} des
          fonds propres de la banque qui lui prête (R-2010/02 modifié). États : traitement à
          confirmer, voir la page Normes.
        </p>
      </section>
    </div>
  );
}
