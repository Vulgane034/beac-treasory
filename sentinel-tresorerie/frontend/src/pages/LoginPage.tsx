import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Logo } from "../components/Logo";
import { PROFILES, useSession } from "../features/session";
import type { Role } from "../services/api";

const CURVE = "M0 30L8 31L14 44L28 44L34 36L44 42L52 44L60 58L68 54L76 68L84 86L90 84L100 80";

export function LoginPage() {
  const { role, signIn } = useSession();
  const [choice, setChoice] = useState<Role>("analyst");
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";
  if (role) return <Navigate to={from} replace />;

  return (
    <div className="flex min-h-screen flex-col md:h-screen md:flex-row">
      <section className="relative flex flex-1 flex-col overflow-hidden bg-[#4b1d7a] px-6 py-7 text-white md:px-12">
        <div className="flex items-center gap-3 font-display text-xl font-bold">
          <Logo />
          Sentinel Treasury
        </div>
        <p className="relative mt-[9vh] max-w-[13ch] pb-32 font-display text-[clamp(34px,4vw,54px)] font-bold leading-[1.06] tracking-tight">
          Voyez le jour tendu avant de placer
        </p>
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
          className="absolute inset-x-0 bottom-0 h-[44%] w-full"
        >
          <path d={`${CURVE}L100 100L0 100Z`} fill="#e6b53c" fillOpacity=".16" />
          <path
            d={CURVE}
            stroke="#e6b53c"
            strokeWidth="3"
            fill="none"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      </section>
      <section className="flex flex-1 bg-surface px-6 py-8 md:px-12">
        <form
          className="m-auto flex w-full max-w-md flex-col gap-5"
          onSubmit={(event) => {
            event.preventDefault();
            signIn(choice);
          }}
        >
          <div>
            <h1 className="font-display text-4xl font-bold">Entrer dans la démonstration</h1>
            <p className="mt-2 text-muted">Choisissez un profil. Les banques sont fictives.</p>
          </div>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 font-semibold">Profil</legend>
            {(Object.keys(PROFILES) as Role[]).map((key) => (
              <label
                key={key}
                className={`flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border-[1.5px] px-4 ${
                  key === choice ? "border-invested bg-tint" : "border-line"
                }`}
              >
                <input
                  type="radio"
                  name="profile"
                  value={key}
                  checked={key === choice}
                  onChange={() => setChoice(key)}
                  className="h-5 w-5 accent-invested"
                />
                <span>
                  <strong className="block">{PROFILES[key].name}</strong>
                  <span className="text-[15px] text-muted">{PROFILES[key].can}</span>
                </span>
              </label>
            ))}
          </fieldset>
          <button type="submit" className="btn-primary min-h-[54px] text-[17px]">
            Entrer
          </button>
          <p className="text-[15px] text-muted">
            Il n'y a pas encore de mot de passe : la vraie connexion arrive avec le MVP.
          </p>
        </form>
      </section>
    </div>
  );
}
