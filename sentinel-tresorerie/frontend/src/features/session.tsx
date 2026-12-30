/** Profil de démonstration, thème et fiches créées : gardés le temps de l'onglet. */

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type MutableRefObject,
  type ReactNode,
} from "react";
import type { Role } from "../services/api";
import type { Terms } from "./terms";

export const PROFILES: Record<Role, { name: string; initials: string; can: string }> = {
  analyst: { name: "Analyste", initials: "AN", can: "simule et prépare les fiches" },
  validator: { name: "Responsable", initials: "RE", can: "simule et relit les fiches" },
  auditor: { name: "Auditeur", initials: "AU", can: "consulte, sans rien modifier" },
};

export interface SavedBrief {
  id: string;
  title: string;
}

/** Placement laissé en cours sur une banque, retrouvé en y revenant. */
export interface Draft {
  amount: number;
  instrumentId: string;
  terms: Terms;
}

interface Stored {
  role: Role | null;
  dark: boolean;
  briefs: SavedBrief[];
  /** Banque choisie ; null pour tout le groupe. */
  entityId: string | null;
}

interface Session extends Stored {
  drafts: MutableRefObject<Map<string, Draft>>;
  setEntity: (entityId: string | null) => void;
  signIn: (role: Role) => void;
  signOut: () => void;
  toggleTheme: () => void;
  addBrief: (brief: SavedBrief) => void;
  removeBrief: (id: string) => void;
}

const KEY = "sentinel-demo";
const EMPTY: Stored = { role: null, dark: false, briefs: [], entityId: null };

function restore(): Stored {
  try {
    const stored = JSON.parse(sessionStorage.getItem(KEY) ?? "{}") as Partial<Stored>;
    const role = stored.role && stored.role in PROFILES ? stored.role : null;
    return { ...EMPTY, ...stored, role };
  } catch {
    return EMPTY;
  }
}

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [stored, setStored] = useState(restore);
  const drafts = useRef(new Map<string, Draft>());

  useEffect(() => {
    document.documentElement.dataset.theme = stored.dark && stored.role ? "dark" : "light";
    try {
      sessionStorage.setItem(KEY, JSON.stringify(stored));
    } catch {
      // Stockage refusé par le navigateur : la session vit en mémoire.
    }
  }, [stored]);

  const session = useMemo<Session>(
    () => ({
      ...stored,
      drafts,
      setEntity: (entityId) => setStored((s) => ({ ...s, entityId })),
      signIn: (role) => setStored((s) => ({ ...s, role })),
      signOut: () => setStored((s) => ({ ...s, role: null })),
      toggleTheme: () => setStored((s) => ({ ...s, dark: !s.dark })),
      addBrief: (brief) => setStored((s) => ({ ...s, briefs: [brief, ...s.briefs] })),
      removeBrief: (id) =>
        setStored((s) => ({ ...s, briefs: s.briefs.filter((brief) => brief.id !== id) })),
    }),
    [stored],
  );
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession hors de SessionProvider");
  return session;
}

/** Dans l'espace de travail, le profil est toujours choisi. */
export function useRole(): Role {
  const { role } = useSession();
  if (!role) throw new Error("Profil absent");
  return role;
}
