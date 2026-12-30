/** Vision groupe chargée une fois, et banque choisie dans les pages qui en étudient une. */

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import type { EntitySummary, GroupView } from "../services/api";
import { useSession } from "./session";

interface Group {
  group: GroupView;
  /** Banque étudiée. Si « tout le groupe » est choisi, c'est la première. */
  bank: EntitySummary;
  /** null : tout le groupe. */
  scope: EntitySummary | null;
  nameOf: (entityId: string) => string;
}

const GroupContext = createContext<Group | null>(null);

export function GroupProvider({ group, children }: { group: GroupView; children: ReactNode }) {
  const { entityId } = useSession();
  const value = useMemo<Group>(() => {
    const scope = group.entities.find((item) => item.entity.entity_id === entityId) ?? null;
    return {
      group,
      scope,
      bank: scope ?? group.entities[0],
      nameOf: (id) =>
        group.entities.find((item) => item.entity.entity_id === id)?.entity.entity_name ?? id,
    };
  }, [group, entityId]);
  return <GroupContext.Provider value={value}>{children}</GroupContext.Provider>;
}

export function useGroup(): Group {
  const value = useContext(GroupContext);
  if (!value) throw new Error("useGroup hors de GroupProvider");
  return value;
}

/** Choisit une banque et ouvre sa projection. */
export function useOpenBank() {
  const { setEntity } = useSession();
  const navigate = useNavigate();
  return (entityId: string) => {
    setEntity(entityId);
    navigate("/projection");
  };
}
