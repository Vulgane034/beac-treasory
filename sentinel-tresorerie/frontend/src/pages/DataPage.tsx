import { useGroup } from "../features/group";
import { date, percent } from "../services/format";

const CHECKS = [
  "Chaque ligne est contrôlée : format, dates, montants, doublons, mention fictive.",
  "Une seule ligne rejetée bloque la publication : aucun chiffre partiel n'est affiché.",
  "Chaque flux doit être relié à une position, et chaque position à une banque connue.",
  "Un flux entre deux banques du groupe n'est pas encore éliminé du total. Le jeu fictif n'en contient pas.",
];

export function DataPage() {
  const { group } = useGroup();
  return (
    <section className="card flex flex-1 flex-col gap-4">
      <div>
        <h2 className="text-xl font-bold">D'où viennent les chiffres affichés</h2>
        <p className="text-muted">
          Arrêté du {date(group.as_of_date, "full")}. Les banques, leurs montants et leurs clients
          sont fictifs. Seules les pages Marchés montrent de vraies données publiques, chacune avec
          sa source.
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px]">
          <thead className="text-left text-[15px] text-muted">
            <tr>
              <th className="pb-1 font-medium">Banque</th>
              <th className="pb-1 font-medium">Jeu de données</th>
              <th className="pb-1 font-medium">Flux contractuels</th>
              <th className="pb-1 font-medium">Flux estimés</th>
              <th className="pb-1 font-medium">Part estimée</th>
            </tr>
          </thead>
          <tbody>
            {group.entities.map((item) => {
              const count = item.contractual_flow_count + item.estimated_flow_count;
              return (
                <tr key={item.entity.entity_id} className="border-t border-line">
                  <th scope="row" className="py-2 text-left">
                    {item.entity.entity_name}
                    <span className="font-normal text-muted"> {item.entity.country}</span>
                  </th>
                  <td className="break-all pr-3 text-[15px]">{item.source_dataset}</td>
                  <td>{item.contractual_flow_count}</td>
                  <td>{item.estimated_flow_count}</td>
                  <td>{count ? percent((item.estimated_flow_count * 100) / count, 0) : "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div>
        <h3 className="font-bold">Contrôles avant publication</h3>
        <ul className="list-disc space-y-1 pl-5 pt-1">
          {CHECKS.map((check) => (
            <li key={check}>{check}</li>
          ))}
        </ul>
      </div>
    </section>
  );
}
