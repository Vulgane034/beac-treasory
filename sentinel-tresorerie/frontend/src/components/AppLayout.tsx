import { useState, type ReactNode } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { GroupProvider, useGroup, useOpenBank } from "../features/group";
import { ScenarioProvider } from "../features/scenario";
import { PROFILES, useRole, useSession } from "../features/session";
import type { GroupView, Role } from "../services/api";
import { amount, date } from "../services/format";
import { useGroupView, useSituation } from "../services/simulation";
import { Logo } from "./Logo";
import { ScopeSelect } from "./ScopeSelect";
import { Failure, Loading } from "./States";

/** Portée d'une page : le groupe entier, une banque au choix, ou les deux. */
type Scope = "none" | "bank" | "bank-or-group";

interface Page {
  to: string;
  name: string;
  icon: string;
  scope: Scope;
  /** Page de données publiques réelles ; les autres montrent des banques fictives. */
  real?: boolean;
}

const MENU: { title: string; pages: Page[] }[] = [
  {
    title: "Groupe",
    pages: [
      { to: "/", name: "Vue groupe", icon: "M4 11l8-7 8 7v9h-5v-6H9v6H4z", scope: "none" },
      {
        to: "/filiales",
        name: "Banques",
        icon: "M4 21V9l8-5 8 5v12M4 21h16M8 12v6M12 12v6M16 12v6",
        scope: "none",
      },
    ],
  },
  {
    title: "Liquidité",
    pages: [
      { to: "/projection", name: "Projection", icon: "M4 5l5 6 4-3 7 9M4 21h16", scope: "bank" },
      {
        to: "/flux",
        name: "Entrées et sorties",
        icon: "M7 20V5M3 9l4-4 4 4M17 4v15M13 15l4 4 4-4",
        scope: "bank-or-group",
      },
      {
        to: "/echeances",
        name: "Échéances",
        icon: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
        scope: "bank-or-group",
      },
    ],
  },
  {
    title: "Marchés",
    pages: [
      {
        to: "/courbe",
        name: "Courbe des taux",
        icon: "M4 4v16h16M7 16c3-7 6-9 13-10",
        scope: "none",
        real: true,
      },
      {
        to: "/adjudications",
        name: "Adjudications",
        icon: "M13 4l7 7M10 7l7 7M12 9l-8 8 3 3 8-8M13 21h8",
        scope: "none",
        real: true,
      },
      {
        to: "/secondaire",
        name: "Marché secondaire",
        icon: "M4 8h15l-4-4M20 16H5l4 4",
        scope: "none",
        real: true,
      },
    ],
  },
  {
    title: "Risques",
    pages: [
      {
        to: "/contreparties",
        name: "Contreparties",
        icon: "M8 11a3.5 3.5 0 100-7 3.5 3.5 0 000 7zM2 20c0-4 3-6 6-6s6 2 6 6M16 5a3.5 3.5 0 010 6M18 14c3 1 4 3 4 6",
        scope: "bank-or-group",
      },
      {
        to: "/creances",
        name: "Créances",
        icon: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
        scope: "none",
      },
      {
        to: "/normes",
        name: "Normes",
        icon: "M12 3v18M5 7h14M5 7l-3 7h6zM19 7l-3 7h6zM8 21h8",
        scope: "none",
      },
      {
        to: "/resistance",
        name: "Résistance",
        icon: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
        scope: "none",
      },
    ],
  },
  {
    title: "Décider",
    pages: [
      {
        to: "/placements",
        name: "Placements",
        icon: "M4 20V10M10 20V4M16 20v-7M21 20H3",
        scope: "bank",
      },
      { to: "/fiches", name: "Fiches", icon: "M6 3h9l4 4v14H6zM9 12h7M9 16h5", scope: "none" },
      {
        to: "/donnees",
        name: "Données",
        icon: "M4 6c0-4 16-4 16 0v12c0 4-16 4-16 0zM4 6c0 4 16 4 16 0M4 12c0 4 16 4 16 0",
        scope: "none",
      },
    ],
  },
];

const PAGES = MENU.flatMap(({ pages }) => pages);

function Icon({ path }: { path: string }) {
  return (
    <svg
      width="21"
      height="21"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="flex-none"
    >
      <path d={path} />
    </svg>
  );
}

function ProfileMenu({ role }: { role: Role }) {
  const [open, setOpen] = useState(false);
  const { signIn, signOut, dark, toggleTheme } = useSession();
  const profile = PROFILES[role];
  const item = "min-h-11 rounded-lg px-3.5 text-left hover:bg-tint";
  return (
    <div
      className="relative"
      onKeyDown={(event) => event.key === "Escape" && setOpen(false)}
      onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && setOpen(false)}
    >
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex min-h-11 items-center gap-2.5 rounded-xl px-2 font-semibold"
      >
        <span
          aria-hidden="true"
          className="grid h-9 w-9 place-items-center rounded-full bg-[#dcc8f2] text-sm font-bold text-[#2a1040]"
        >
          {profile.initials}
        </span>
        {profile.name}
      </button>
      {open ? (
        <div className="absolute right-0 top-full z-10 mt-2 flex w-72 flex-col rounded-2xl border border-line bg-surface p-2 shadow-2xl">
          <span className="px-3.5 pb-1 pt-2 text-[15px] text-muted">Profil de démonstration</span>
          {(Object.keys(PROFILES) as Role[]).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={key === role}
              className={`${item} font-semibold`}
              onClick={() => {
                signIn(key);
                setOpen(false);
              }}
            >
              {key === role ? "✓ " : ""}
              {PROFILES[key].name}
            </button>
          ))}
          <span className="mx-2.5 my-1.5 h-px bg-line" />
          <button type="button" className={item} onClick={toggleTheme}>
            {dark ? "Passer en mode clair" : "Passer en mode sombre"}
          </button>
          <button type="button" className={item} onClick={signOut}>
            Quitter la démonstration
          </button>
        </div>
      ) : null}
    </div>
  );
}

/** Banques sous le seuil ou proches : visibles depuis toutes les pages. */
function Watchlist({ group }: { group: GroupView }) {
  const openBank = useOpenBank();
  const watched = group.entities.filter(({ status }) => status !== "tenable");
  if (watched.length === 0) return null;
  return (
    <section className="mt-auto hidden rounded-xl bg-side-active p-2 lg:block lg:short:hidden">
      <h2 className="px-1 text-sm font-semibold text-white">À surveiller</h2>
      {watched.map((item) => (
        <button
          key={item.entity.entity_id}
          type="button"
          onClick={() => openBank(item.entity.entity_id)}
          className="mt-1 block w-full rounded-lg px-1 py-1 text-left text-sm leading-snug hover:bg-side"
        >
          <span className="block font-semibold text-white">
            <span aria-hidden="true" className="text-gold">
              {item.status === "breach" ? "✕" : "!"}
            </span>{" "}
            {item.entity.entity_name}
          </span>
          {amount(item.lowest_liquidity)} le {date(item.lowest_date, "short")}
        </button>
      ))}
    </section>
  );
}

/** Sur un écran bas, le menu n'a pas la place du bloc : le rappel passe dans l'en-tête. */
function WatchLink({ group }: { group: GroupView }) {
  const count = group.entities.filter(({ status }) => status !== "tenable").length;
  if (count === 0) return null;
  return (
    <Link
      to="/"
      className="hidden whitespace-nowrap rounded-md bg-[#ffd9d4] px-2.5 py-1 text-sm font-semibold text-[#7a1018] lg:short:inline"
    >
      {count} banque{count > 1 ? "s" : ""} à surveiller
    </Link>
  );
}

function Sidebar({ group }: { group?: GroupView }) {
  const { briefs } = useSession();
  return (
    <aside className="no-print flex flex-none flex-col bg-side p-3 text-[#eadff5] md:w-[72px] md:overflow-y-auto lg:w-56">
      <div className="flex items-center gap-3 px-2 pb-2 pt-1 font-display text-lg font-bold text-white md:pb-3">
        <Logo />
        <span className="md:hidden lg:inline">Sentinel</span>
      </div>
      <nav
        aria-label="Espace de travail"
        className="flex gap-1 overflow-x-auto md:flex-col md:gap-2 md:overflow-visible short:md:gap-1.5"
      >
        {MENU.map(({ title, pages }) => (
          <div key={title} className="flex flex-none gap-1 md:flex-col md:gap-0.5">
            <span className="hidden px-3 text-sm text-[#c9b3e2] lg:block">{title}</span>
            {pages.map(({ to, name, icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                title={name}
                className={({ isActive }) =>
                  `relative flex min-h-9 short:min-h-7 items-center gap-2.5 rounded-lg border-l-4 pl-3 pr-1 ${
                    isActive
                      ? "border-gold bg-side-active font-semibold text-white"
                      : "border-transparent hover:bg-side-active"
                  }`
                }
              >
                <Icon path={icon} />
                <span className="max-lg:sr-only">{name}</span>
                {to === "/fiches" && briefs.length > 0 ? (
                  <span
                    className="ml-auto min-w-[22px] rounded-full bg-gold text-center text-sm font-bold text-[#241500] max-lg:hidden"
                    aria-label={`${briefs.length} dans cet onglet`}
                  >
                    {briefs.length}
                  </span>
                ) : null}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      {group ? <Watchlist group={group} /> : null}
    </aside>
  );
}

function Shell({ role, group, children }: { role: Role; group?: GroupView; children: ReactNode }) {
  const { pathname } = useLocation();
  const page = PAGES.find(({ to }) => to !== "/" && pathname.startsWith(to)) ?? PAGES[0];
  return (
    <div className="flex min-h-screen flex-col md:h-screen md:flex-row md:overflow-hidden">
      <Sidebar group={group} />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="no-print flex flex-none flex-wrap items-center gap-x-4 gap-y-1 border-b border-line bg-surface px-5 py-2">
          <h1 className="font-display text-2xl font-bold">{page.name}</h1>
          {group && page.scope !== "none" ? (
            <ScopeSelect withGroup={page.scope === "bank-or-group"} />
          ) : null}
          {group && !page.real ? (
            <span
              className={`text-muted ${page.scope === "none" ? "max-xl:hidden" : "max-2xl:hidden"}`}
            >
              Arrêté du {date(group.as_of_date, "full")}
            </span>
          ) : null}
          <div className="ml-auto flex items-center gap-2">
            {group ? <WatchLink group={group} /> : null}
            {page.real ? (
              <span className="whitespace-nowrap rounded-md bg-[#c4f0dc] px-2.5 py-1 text-sm font-semibold text-[#06402c]">
                Données publiques réelles
              </span>
            ) : (
              <span className="whitespace-nowrap rounded-md bg-[#ffe3b0] px-2.5 py-1 text-sm font-semibold text-[#4a3000]">
                Données fictives
              </span>
            )}
            <ProfileMenu role={role} />
          </div>
        </header>
        <main className="flex min-h-0 flex-1 flex-col gap-4 p-4 md:overflow-auto md:px-5 print:p-0">
          {children}
        </main>
      </div>
    </div>
  );
}

function Workspace({ role }: { role: Role }) {
  const { data, error, refetch } = useGroupView(role);
  if (!data) {
    return (
      <Shell role={role}>
        {error ? (
          <Failure error={error} retry={() => void refetch()} />
        ) : (
          <Loading>Chargement des positions…</Loading>
        )}
      </Shell>
    );
  }
  return (
    <GroupProvider group={data}>
      <Shell role={role} group={data}>
        <Outlet />
      </Shell>
    </GroupProvider>
  );
}

/** Pages qui simulent un placement pour la banque choisie. */
export function BankWorkspace() {
  const { bank } = useGroup();
  const { data, error, refetch } = useSituation(useRole(), bank.entity.entity_id);
  if (error) return <Failure error={error} retry={() => void refetch()} />;
  if (!data) return <Loading>Chargement de la position…</Loading>;
  if (data.instruments.length === 0) {
    return <Failure error={new Error("Aucun titre n'est publié dans le catalogue.")} />;
  }
  return (
    <ScenarioProvider key={data.position.position_id} situation={data}>
      <Outlet />
    </ScenarioProvider>
  );
}

export function AppLayout() {
  const { role } = useSession();
  const { pathname } = useLocation();
  if (!role) return <Navigate to="/connexion" replace state={{ from: pathname }} />;
  return <Workspace role={role} />;
}
