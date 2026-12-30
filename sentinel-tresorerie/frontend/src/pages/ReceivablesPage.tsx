import { Bar } from "../components/Bar";
import { Failure, Loading } from "../components/States";
import { Status } from "../components/Status";
import { useGroup } from "../features/group";
import { useRole } from "../features/session";
import type { LoanBook } from "../services/api";
import { amount, date, percent } from "../services/format";
import { useRisk } from "../services/simulation";

type LoanClass = LoanBook["classes"][number]["loan_class"];

/** Classes du règlement COBAC R-2018/01. */
const CLASSES: { name: LoanClass; label: string; color: string }[] = [
  { name: "performing", label: "à jour", color: "bg-loan-0" },
  { name: "overdue", label: "impayés, 1 à 90 jours", color: "bg-loan-1" },
  { name: "doubtful", label: "douteux, plus de 90 jours", color: "bg-loan-2" },
];

export function ReceivablesPage() {
  const { nameOf } = useGroup();
  const { data, error, refetch } = useRisk(useRole());
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement des créances…</Loading>;

  const { group_loans: all } = data;
  const books = [all, ...data.entity_loans];
  const of = (book: LoanBook, name: LoanClass) =>
    book.classes.find((one) => one.loan_class === name)!;
  const lacking = data.entity_loans.filter((book) => Number(book.provision_gap) > 0);
  const exposed = data.repayment_risks.filter(
    (risk) => risk.status !== "breach" && risk.status_if_unpaid === "breach",
  );
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <section className="card flex-none py-3">
        <p>
          <strong>{amount(all.distressed_amount)} de crédits sont en souffrance</strong>, soit{" "}
          {percent(all.distressed_pct, 1)} des {amount(all.total)} prêtés aux clients.{" "}
          {lacking.length > 0
            ? `${lacking.map((book) => nameOf(book.entity_id!)).join(", ")} : il manque ${amount(all.provision_gap)} de provisions.`
            : "Les provisions minimales sont constituées."}
        </p>
      </section>
      <section className="card flex flex-1 flex-col gap-2 py-3">
        <div className="flex flex-wrap items-baseline justify-between gap-x-5">
          <h2 className="font-bold">Crédits aux clients, classés selon la COBAC</h2>
          <span className="flex flex-wrap gap-x-4 text-[15px]">
            {CLASSES.map(({ name, label, color }) => (
              <span key={name}>
                <span
                  aria-hidden="true"
                  className={`mr-1.5 inline-block h-3 w-3 rounded-sm ${color}`}
                />
                {label}
              </span>
            ))}
          </span>
        </div>
        <div className="flex-1 overflow-x-auto">
          <table className="h-full w-full min-w-[800px] text-[15px]">
            <thead className="text-left text-muted">
              <tr>
                <th className="font-medium">Banque</th>
                <th className="text-right font-medium">Prêté</th>
                <th className="w-1/4 px-5 font-medium">Répartition</th>
                <th className="text-right font-medium">En souffrance</th>
                <th className="text-right font-medium">Douteux</th>
                <th className="text-right font-medium">Provisions</th>
                <th className="text-right font-medium">Minimum exigé</th>
                <th className="text-right font-medium">Manque</th>
              </tr>
            </thead>
            <tbody>
              {books.map((book) => (
                <tr key={book.entity_id ?? "groupe"} className="border-t border-line">
                  <th
                    scope="row"
                    className={`whitespace-nowrap py-1 text-left ${book.entity_id ? "font-semibold" : "font-bold"}`}
                  >
                    {book.entity_id ? nameOf(book.entity_id) : "Groupe"}
                  </th>
                  <td className="whitespace-nowrap text-right">{amount(book.total)}</td>
                  <td className="px-5">
                    <Bar
                      parts={CLASSES.map(({ name, color }) => ({
                        pct: Number(of(book, name).share_pct),
                        color,
                      }))}
                    />
                  </td>
                  <td className="whitespace-nowrap text-right">
                    {amount(book.distressed_amount)}
                    <span className="inline-block w-14 text-muted">
                      {percent(book.distressed_pct, 1)}
                    </span>
                  </td>
                  <td className="whitespace-nowrap text-right font-semibold">
                    {amount(of(book, "doubtful").amount)}
                  </td>
                  <td className="whitespace-nowrap text-right">
                    {amount(book.doubtful_provisions)}
                  </td>
                  <td className="whitespace-nowrap text-right">
                    {amount(book.required_provisions)}
                  </td>
                  <td
                    className={`whitespace-nowrap text-right ${Number(book.provision_gap) ? "font-bold text-bad" : "text-muted"}`}
                  >
                    {Number(book.provision_gap) ? amount(book.provision_gap) : "aucun"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-muted">
          Règlement COBAC R-2018/01. Provision minimale d'un crédit douteux : 50 % à la première
          clôture annuelle puis 100 % ; avec une hypothèque, 25 %, 75 % puis 100 %. Un excédent sur
          un crédit ne compense pas un manque sur un autre.
        </p>
      </section>
      <section className="card flex flex-none flex-col gap-1 py-3">
        <h2>
          <strong>Et si aucun crédit n'est remboursé dans les {data.horizon_days} jours ?</strong>{" "}
          <span className="text-[15px]">
            {exposed.length > 0
              ? `${exposed.map(({ entity_id }) => nameOf(entity_id)).join(", ")} passerait sous le seuil de trésorerie.`
              : "Aucune autre banque ne passerait sous le seuil de trésorerie."}
          </span>
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-[15px]">
            <thead className="text-left text-muted">
              <tr>
                <th className="font-medium">Banque</th>
                <th className="text-right font-medium">Remboursements attendus</th>
                <th className="text-right font-medium">Point bas prévu</th>
                <th className="text-right font-medium">Point bas sans eux</th>
                <th className="pl-6 font-medium">Seuil</th>
              </tr>
            </thead>
            <tbody>
              {data.repayment_risks.map((risk) => (
                <tr key={risk.entity_id} className="border-t border-line">
                  <th scope="row" className="py-0.5 text-left font-semibold">
                    {nameOf(risk.entity_id)}
                  </th>
                  <td className="text-right">
                    {Number(risk.expected_repayments) ? amount(risk.expected_repayments) : "aucun"}
                  </td>
                  <td className="text-right">{amount(risk.lowest_liquidity)}</td>
                  <td className="whitespace-nowrap text-right font-semibold">
                    {amount(risk.lowest_if_unpaid)}
                    <span className="font-normal text-muted">
                      {" "}
                      le {date(risk.lowest_if_unpaid_date, "short")}
                    </span>
                  </td>
                  <td className="pl-6">
                    <Status status={risk.status_if_unpaid} short />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
