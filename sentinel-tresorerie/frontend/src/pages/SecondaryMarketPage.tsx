import { Bar } from "../components/Bar";
import { Sources } from "../components/Sources";
import { Failure, Loading } from "../components/States";
import { useRole } from "../features/session";
import { date, fromBillions, percent } from "../services/format";
import { marketLabel } from "../services/labels";
import { useMarket } from "../services/simulation";

const MEANING: Record<string, string> = {
  achats_ventes: "Le titre change de propriétaire contre paiement.",
  pensions_livrees: "Une banque emprunte en laissant ses titres en garantie.",
  transferts_franco: "Le titre change de compte sans paiement.",
};

function Shares(props: { rows: { name: string; pct: number; note?: string }[] }) {
  const largest = Math.max(...props.rows.map(({ pct }) => pct));
  return (
    <ul>
      {props.rows.map(({ name, pct, note }) => (
        <li
          key={name}
          className="grid grid-cols-[190px_1fr_auto] items-center gap-3 py-0.5 text-[15px]"
        >
          <span>{name}</span>
          <Bar parts={[{ pct: (pct * 100) / largest, color: "bg-reference" }]} />
          <span className="whitespace-nowrap text-right">
            {note ? <span className="text-muted">{note} </span> : null}
            <strong className="inline-block w-14 font-semibold">{percent(pct, 1)}</strong>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function SecondaryMarketPage() {
  const { data, error, refetch } = useMarket(useRole());
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement du marché…</Loading>;

  const volumes = data.secondary_volumes;
  const { latest, previous } = volumes[0];
  const largest = Math.max(...volumes.map((volume) => Number(volume.latest.value)));
  const total = data.outstanding.find(({ country }) => country === "CEMAC");
  const states = data.outstanding.filter(({ country }) => country !== "CEMAC");
  const whole = Number(total?.value ?? 0);
  const others = whole - states.reduce((sum, row) => sum + Number(row.value), 0);
  const share = (name: string, value: number) => ({
    name,
    pct: (value * 100) / whole,
    note: fromBillions(value),
  });
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <section className="card flex flex-1 flex-col gap-2 py-3">
        <div className="flex flex-wrap items-baseline justify-between gap-x-5">
          <h2 className="font-bold">
            Titres publics échangés du 1er janvier au {date(latest.period_end, "full")}
          </h2>
          {previous ? (
            <span className="flex flex-wrap gap-x-5 text-[15px]">
              <span>
                <span
                  aria-hidden="true"
                  className="mr-1.5 inline-block h-3 w-3 rounded-sm bg-reference"
                />
                jusqu'au {date(previous.period_end, "dayMonth")}
              </span>
              <span>
                <span
                  aria-hidden="true"
                  className="mr-1.5 inline-block h-3 w-3 rounded-sm bg-invested"
                />
                depuis
              </span>
            </span>
          ) : null}
        </div>
        <ul className="flex flex-1 flex-col justify-evenly gap-2">
          {volumes.map((volume) => {
            const since = Number(volume.since_previous ?? 0);
            const before = Number(volume.latest.value) - since;
            return (
              <li
                key={volume.item}
                className="grid items-center gap-x-4 gap-y-1 md:grid-cols-[250px_1fr_240px] xl:grid-cols-[370px_1fr_250px]"
              >
                <span>
                  <strong className="block">{marketLabel(volume.item)}</strong>
                  <span className="block text-sm text-muted">{MEANING[volume.item]}</span>
                </span>
                <Bar
                  parts={[
                    { pct: (before * 100) / largest, color: "bg-reference" },
                    { pct: (since * 100) / largest, color: "bg-invested" },
                  ]}
                />
                <span className="md:text-right">
                  <strong className="block text-xl">{fromBillions(volume.latest.value)}</strong>
                  {volume.previous ? (
                    <span className="block text-sm text-muted">
                      dont {fromBillions(since)} depuis le{" "}
                      {date(volume.previous!.period_end, "dayMonth")}
                    </span>
                  ) : null}
                </span>
              </li>
            );
          })}
        </ul>
      </section>
      <div className="grid flex-none gap-3 lg:grid-cols-2">
        <section className="card py-3">
          <h2 className="font-bold">
            Qui a émis : {total ? fromBillions(total.value) : ""} de titres en circulation
          </h2>
          <p className="text-sm text-muted">
            {total ? `Au ${date(total.period_end, "full")}` : ""}
          </p>
          <Shares
            rows={[
              ...states.map((row) => share(row.country, Number(row.value))),
              share("Autres États", others),
            ]}
          />
        </section>
        <section className="card py-3">
          <h2 className="font-bold">Qui les détient</h2>
          <p className="text-sm text-muted">Au {date(data.holder_shares[0].period_end, "full")}</p>
          <Shares
            rows={data.holder_shares.map((row) => ({
              name: marketLabel(row.item),
              pct: Number(row.value),
            }))}
          />
        </section>
      </div>
      <Sources
        of={[
          ...volumes.flatMap((volume) =>
            volume.previous ? [volume.latest, volume.previous] : [volume.latest],
          ),
          ...data.outstanding,
          ...data.holder_shares,
        ]}
      />
    </div>
  );
}
