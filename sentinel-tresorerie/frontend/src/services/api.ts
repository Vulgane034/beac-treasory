/** Client de l'API. Les types viennent de schemas/openapi.json (`npm run types`). */

import type { components } from "./api-types";

type Schemas = components["schemas"];
export type Situation = Schemas["TreasurySituation"];
export type GroupView = Schemas["GroupView"];
export type EntitySummary = Schemas["EntitySummary"];
export type FlowReport = Schemas["FlowReport"];
export type MarketView = Schemas["MarketView"];
export type MarketObservation = Schemas["MarketObservation"];
export type RiskView = Schemas["RiskView"];
export type NormsView = Schemas["NormsView"];
export type LoanBook = Schemas["LoanBook"];
export type Maturity = Schemas["Maturity"];
export type Instrument = Schemas["Instrument"];
export type LiquidityPoint = Schemas["HorizonLiquidityPoint"];
export type ScenarioInput = Schemas["ScenarioInput"];
export type ScenarioResult = Schemas["ScenarioResult"];
export type Placement = Schemas["ProposedInvestmentItem"];
export type Breach = Schemas["ConstraintBreach"];
export type DecisionBrief = Schemas["DecisionBrief"];

/** Rôle de démonstration, transmis tel quel : ce n'est pas une authentification. */
export type Role = "analyst" | "validator" | "auditor";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(role: Role, path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", "X-Sentinel-Role": role },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Le serveur ne répond pas. Vérifiez qu'il est démarré.");
  }
  if (response.ok) return (await response.json()) as T;
  const body: unknown = await response.json().catch(() => null);
  const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
  if (typeof detail === "string") throw new ApiError(response.status, detail);
  throw new ApiError(
    response.status,
    response.status === 422
      ? "Une valeur saisie est refusée par le serveur."
      : `Le serveur a répondu par une erreur (${response.status}).`,
  );
}

const forEntity = (entityId: string | null) =>
  entityId === null ? "" : `?entity_id=${encodeURIComponent(entityId)}`;

export const getGroup = (role: Role, signal?: AbortSignal) =>
  request<GroupView>(role, "/treasury/group", { signal });

/** `null` : tout le groupe. */
export const getFlows = (role: Role, entityId: string | null, signal?: AbortSignal) =>
  request<FlowReport>(role, `/treasury/flows${forEntity(entityId)}`, { signal });

export const getMarket = (role: Role, signal?: AbortSignal) =>
  request<MarketView>(role, "/market/overview", { signal });

export const getRisk = (role: Role, signal?: AbortSignal) =>
  request<RiskView>(role, "/risk/exposures", { signal });

export const getNorms = (role: Role, signal?: AbortSignal) =>
  request<NormsView>(role, "/risk/norms", { signal });

export const getSituation = (role: Role, entityId: string, signal?: AbortSignal) =>
  request<Situation>(role, `/treasury/situation${forEntity(entityId)}`, { signal });

export const getBrief = (role: Role, scenarioId: string, signal?: AbortSignal) =>
  request<DecisionBrief>(role, `/decisions/${encodeURIComponent(scenarioId)}/brief`, { signal });

export const simulate = (
  role: Role,
  entityId: string,
  scenario: ScenarioInput,
  signal?: AbortSignal,
) =>
  request<ScenarioResult>(role, `/scenarios/simulate${forEntity(entityId)}`, {
    method: "POST",
    body: JSON.stringify(scenario),
    signal,
  });
