import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, NavLink, useParams } from "react-router-dom";
import { Failure, Loading } from "../components/States";
import { Verdict } from "../components/Verdict";
import { useGroup } from "../features/group";
import { useRole, useSession } from "../features/session";
import { ApiError, getBrief, type DecisionBrief } from "../services/api";
import { amount, date, dateTime, interest, percent } from "../services/format";

const TABS = ["Résumé", "Hypothèses et sources"] as const;

/** L'API préfixe chaque hypothèse : « HYPOTHESE_DEMO : texte ». Sans préfixe : un constat. */
const ORIGINS = [
  { prefix: "SAISIE", title: "Modifié par l'utilisateur" },
  { prefix: "A_VALIDER_METIER", title: "À valider par la Trésorerie" },
  { prefix: "HYPOTHESE_DEMO", title: "Hypothèses de démonstration" },
];

function groupAssumptions(assumptions: string[]) {
  return ORIGINS.map(({ prefix, title }) => ({
    title,
    texts: assumptions
      .filter((text) => text.startsWith(`${prefix} : `))
      .map((text) => text.slice(prefix.length + 3)),
  })).filter(({ texts }) => texts.length > 0);
}

const findings = (assumptions: string[]) =>
  assumptions.filter((text) => !ORIGINS.some(({ prefix }) => text.startsWith(`${prefix} : `)));

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[15px] text-muted">{title}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Summary({ brief }: { brief: DecisionBrief }) {
  const { opening_situation: opening, compared_options: options, stress_test: stress } = brief;
  const needs = Number(opening.total_outflows) - Number(opening.total_inflows);
  const proposed = options[options.length - 1];
  return (
    <>
      <Verdict breaches={brief.constraint_breaches} brief={brief} />
      <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-3">
        <Fact title="Situation de départ">
          {amount(opening.available_liquidity)} disponibles, {amount(opening.mobilizable_liquidity)}{" "}
          mobilisables
        </Fact>
        <Fact title={`Besoins nets à ${opening.horizon_days} jours`}>{amount(needs)} FCFA</Fact>
        <Fact title="Résultat attendu">
          {interest(proposed.net_interest)} nets, soit {percent(proposed.net_yield_pct)} par an
        </Fact>
      </dl>
      <div className="grid gap-x-6 gap-y-3 lg:grid-cols-[3fr_2fr]">
        <table className="w-full self-start">
          <caption className="pb-1 text-left font-bold">Scénarios comparés</caption>
          <thead className="text-left text-[15px] text-muted">
            <tr>
              <th className="font-medium">Scénario</th>
              <th className="font-medium">Point bas</th>
              <th className="font-medium">J+{opening.horizon_days}</th>
            </tr>
          </thead>
          <tbody>
            {options.map((option) => (
              <tr key={option.label} className="border-t border-line">
                <th scope="row" className="py-1.5 pr-3 text-left font-semibold">
                  {option.label}
                </th>
                <td className="whitespace-nowrap pr-3">
                  {amount(option.lowest_liquidity)}
                  <span className="text-muted"> le {date(option.lowest_date, "short")}</span>
                </td>
                <td className="whitespace-nowrap">
                  {amount(option.residual_liquidity_end_of_horizon)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className="w-full self-start">
          <caption className="pb-1 text-left font-bold">Si les clients versent moins</caption>
          <thead className="text-left text-[15px] text-muted">
            <tr>
              <th className="font-medium">Baisse</th>
              <th className="font-medium">Point bas</th>
              <th className="font-medium">Seuil</th>
            </tr>
          </thead>
          <tbody>
            {stress.points.map((point) => (
              <tr key={point.shock_pct} className="border-t border-line">
                <th scope="row" className="py-1.5 text-left font-semibold">
                  -{percent(point.shock_pct, 0)}
                </th>
                <td>{amount(point.lowest_liquidity)}</td>
                <td className={point.below_floor ? "text-bad" : "text-good"}>
                  {point.below_floor ? "! Franchi" : "✓ Respecté"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Details({ brief }: { brief: DecisionBrief }) {
  const list = "list-disc pl-5 text-[15px] leading-snug";
  return (
    <div className="grid gap-x-8 gap-y-4 lg:grid-cols-[3fr_2fr]">
      <div className="space-y-3">
        {groupAssumptions(brief.assumptions).map(({ title, texts }) => (
          <section key={title}>
            <h3 className="font-bold">{title}</h3>
            <ul className={list}>
              {texts.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      <div className="space-y-3">
        <section>
          <h3 className="font-bold">Limites et constats</h3>
          <ul className={list}>
            {[...brief.limits, ...findings(brief.assumptions)].map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </section>
        <section>
          <h3 className="font-bold">Données utilisées</h3>
          <ul className={`${list} break-words`}>
            {brief.data_sources.map((text) => (
              <li key={text}>{text}</li>
            ))}
            <li>
              Calculs version {brief.calculation_version}, contraintes {brief.constraints_version}
            </li>
          </ul>
        </section>
      </div>
    </div>
  );
}

function BriefSheet({ id }: { id: string }) {
  const role = useRole();
  const { briefs, removeBrief } = useSession();
  const { nameOf } = useGroup();
  const [tab, setTab] = useState(0);
  const {
    data: brief,
    error,
    refetch,
  } = useQuery({
    queryKey: ["brief", id],
    queryFn: ({ signal }) => getBrief(role, id, signal),
    staleTime: Infinity,
    retry: false,
  });
  if (error) {
    const lost = error instanceof ApiError && error.status === 404;
    if (!lost) return <Failure error={error} retry={() => void refetch()} />;
    return (
      <div className="card m-auto max-w-lg text-center">
        <h2 className="text-xl font-bold">Cette fiche n'existe plus</h2>
        <p className="mb-4 mt-2 text-muted">
          Le serveur garde les fiches en mémoire : elles disparaissent quand il redémarre.
        </p>
        <Link
          to="/fiches"
          className="btn-primary inline-flex items-center"
          onClick={() => removeBrief(id)}
        >
          La retirer de la liste
        </Link>
      </div>
    );
  }
  if (!brief) return <Loading>Chargement de la fiche…</Loading>;

  const title =
    briefs.find((saved) => saved.id === id)?.title ?? brief.compared_options.at(-1)?.label;
  return (
    <article className="card flex flex-1 flex-col gap-3 md:min-h-0 md:overflow-auto print:overflow-visible print:rounded-none print:border-0 print:p-0">
      <p className="print-only hidden font-semibold">
        Sentinel Treasury, démonstrateur. Données fictives : ne pas utiliser pour une décision
        réelle.
      </p>
      <header className="flex flex-wrap items-start justify-between gap-x-5 gap-y-2">
        <div>
          <h2 className="font-display text-2xl font-bold leading-tight">{title}</h2>
          <p className="text-[15px] text-muted">
            {nameOf(brief.entity_id)}, {id}, arrêté du {date(brief.as_of_date, "full")}, créée le{" "}
            {dateTime(brief.generated_at)}
          </p>
        </div>
        <span className="rounded-lg bg-tint-strong px-3.5 py-1.5 font-semibold">Brouillon</span>
      </header>
      <div
        role="tablist"
        aria-label="Rubriques"
        className="no-print flex gap-1 border-b border-line"
      >
        {TABS.map((name, index) => (
          <button
            key={name}
            type="button"
            role="tab"
            id={`tab-${index}`}
            aria-selected={index === tab}
            aria-controls={`panel-${index}`}
            onClick={() => setTab(index)}
            className={`min-h-11 border-b-[3px] px-3 font-semibold ${
              index === tab ? "border-invested" : "border-transparent text-muted"
            }`}
          >
            {name}
          </button>
        ))}
      </div>
      {[<Summary key="summary" brief={brief} />, <Details key="details" brief={brief} />].map(
        (content, index) => (
          <div
            key={TABS[index]}
            role="tabpanel"
            id={`panel-${index}`}
            aria-labelledby={`tab-${index}`}
            className={`space-y-3 ${index === tab ? "" : "print-only hidden"} ${
              index === 1 ? "print:order-last print:break-before-page" : ""
            }`}
          >
            {content}
          </div>
        ),
      )}
      <footer className="mt-auto flex flex-wrap items-center gap-3 border-t border-line pt-3">
        <p className="min-w-60 flex-1 text-[15px]">
          Validateur : à désigner. La validation dans l'application arrive avec le MVP. Aucun ordre
          n'est transmis.
        </p>
        <p className="print-only hidden w-full pt-4">Nom, date et signature du validateur :</p>
        <button type="button" className="btn-primary no-print" onClick={() => window.print()}>
          Imprimer ou enregistrer en PDF
        </button>
      </footer>
    </article>
  );
}

export function BriefsPage() {
  const { id } = useParams();
  const { briefs } = useSession();
  if (!id && briefs.length === 0) {
    return (
      <section className="card m-auto max-w-lg px-8 py-10 text-center">
        <h2 className="text-2xl font-bold">Aucune fiche pour le moment</h2>
        <p className="mb-5 mt-2 text-muted">
          Simulez un placement, puis créez une fiche pour préparer la décision.
        </p>
        <Link to="/projection" className="btn-primary inline-flex items-center">
          Simuler un placement
        </Link>
      </section>
    );
  }
  const current = id ?? briefs[0].id;
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 lg:flex-row">
      {briefs.length > 1 ? (
        <nav
          aria-label="Fiches créées dans cet onglet"
          className="card no-print flex flex-none gap-1 overflow-auto p-1.5 lg:w-56 lg:flex-col"
        >
          {briefs.map((brief) => (
            <NavLink
              key={brief.id}
              to={`/fiches/${brief.id}`}
              className={`block flex-none rounded-xl px-3.5 py-2 ${
                brief.id === current ? "bg-tint" : ""
              }`}
            >
              <strong className="block">{brief.title}</strong>
              <span className="text-sm text-muted">{brief.id.slice(12)}, brouillon</span>
            </NavLink>
          ))}
        </nav>
      ) : null}
      <BriefSheet key={current} id={current} />
    </div>
  );
}
