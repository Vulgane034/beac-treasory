/** Simulations : tous les chiffres viennent de l'API, rien n'est calculé ici. */

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  ApiError,
  getBrief,
  getFlows,
  getGroup,
  getMarket,
  getNorms,
  getRisk,
  getSituation,
  simulate,
  type DecisionBrief,
  type Placement,
  type Role,
  type ScenarioResult,
  type Situation,
} from "./api";

export interface Simulation {
  /** Montant demandé : l'écran vérifie qu'il affiche bien le résultat du montant affiché. */
  amount: number;
  result: ScenarioResult;
  /** null si le placement est bloqué. */
  brief: DecisionBrief | null;
}

export const isBlocked = (result: ScenarioResult) =>
  (result.constraint_breaches ?? []).some((breach) => breach.code === "MAX_MOBILIZABLE_LIQUIDITY");

/** Distingue deux navigateurs ouverts sur le même serveur, qui partage les fiches. */
const SESSION = Math.random().toString(36).slice(2, 8);

/**
 * Simule puis lit la fiche. Le serveur ne garde que la dernière fiche d'un `scenarioId` :
 * si une autre simulation l'a remplacée entre-temps, on recommence.
 */
export async function runSimulation(
  role: Role,
  situation: Situation,
  scenarioId: string,
  placement: Placement | null,
  signal?: AbortSignal,
): Promise<Simulation> {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const result = await simulate(
      role,
      situation.position.entity_id,
      {
        scenario_id: scenarioId,
        as_of_date: situation.position.as_of_date,
        currency: "XAF",
        available_liquidity: situation.position.available_liquidity,
        forecast_horizon_days: situation.projection.length - 1,
        proposed_investments: placement ? [placement] : [],
        constraints_version: situation.constraint_set.version,
      },
      signal,
    );
    const amount = Number(placement?.amount ?? 0);
    if (isBlocked(result)) return { amount, result, brief: null };
    const brief = await getBrief(role, scenarioId, signal);
    if (brief.generated_at === result.generated_at) return { amount, result, brief };
  }
  throw new ApiError(409, "Le calcul a été remplacé par un autre. Réessayez.");
}

export const useGroupView = (role: Role) =>
  useQuery({ queryKey: ["group", role], queryFn: ({ signal }) => getGroup(role, signal) });

export const useFlows = (role: Role, entityId: string | null) =>
  useQuery({
    queryKey: ["flows", role, entityId],
    queryFn: ({ signal }) => getFlows(role, entityId, signal),
  });

export const useMarket = (role: Role) =>
  useQuery({ queryKey: ["market", role], queryFn: ({ signal }) => getMarket(role, signal) });

export const useRisk = (role: Role) =>
  useQuery({ queryKey: ["risk", role], queryFn: ({ signal }) => getRisk(role, signal) });

export const useNorms = (role: Role) =>
  useQuery({ queryKey: ["norms", role], queryFn: ({ signal }) => getNorms(role, signal) });

export const useSituation = (role: Role, entityId: string) =>
  useQuery({
    queryKey: ["situation", role, entityId],
    queryFn: ({ signal }) => getSituation(role, entityId, signal),
  });

/** `slot` : un nom stable par emplacement de l'écran, pour ne pas remplir le serveur. */
export const useSimulation = (
  role: Role,
  situation: Situation,
  slot: string,
  placement: Placement | null,
) =>
  useQuery({
    queryKey: ["simulation", role, situation.position.position_id, slot, placement],
    queryFn: ({ signal }) =>
      runSimulation(role, situation, `EXP-${SESSION}-${slot}`.slice(0, 64), placement, signal),
    enabled: role !== "auditor",
    placeholderData: keepPreviousData,
  });
