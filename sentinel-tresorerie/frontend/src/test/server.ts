/** Fausse API : rejoue de vraies réponses, enregistrées depuis le backend sur le jeu fictif. */

import { vi } from "vitest";
import type {
  DecisionBrief,
  EntitySummary,
  FlowReport,
  GroupView,
  ScenarioInput,
  ScenarioResult,
  Situation,
} from "../services/api";
import recorded from "./fixtures/api.json";

export const situation = recorded.situation as unknown as Situation;

const group = recorded.group as unknown as GroupView;
const flows = recorded.flows as unknown as FlowReport;

const simulations = recorded.simulations as unknown as Record<
  string,
  { result: ScenarioResult; brief: DecisionBrief | null }
>;

const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

export function startServer() {
  const latest = new Map<string, DecisionBrief | null>();
  const requests: {
    path: string;
    entity: string | null;
    role: string | null;
    scenario?: ScenarioInput;
  }[] = [];
  const server = { requests, down: false, latest, missing: [] as EntitySummary["entity"][] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      if (server.down) throw new TypeError("Failed to fetch");
      const { pathname, searchParams } = new URL(url, "http://test");
      const path = pathname.replace("/api/v1", "");
      const entity = searchParams.get("entity_id");
      const role = new Headers(init.headers).get("X-Sentinel-Role");
      if (path === "/treasury/group") {
        requests.push({ path, entity, role });
        return reply({ ...group, missing_entities: server.missing });
      }
      if (path === "/treasury/flows") {
        requests.push({ path, entity, role });
        const maturities = flows.maturities.filter((m) => !entity || m.entity_id === entity);
        return reply({ ...flows, maturities });
      }
      const view = {
        "/market/overview": recorded.market,
        "/risk/exposures": recorded.risk,
        "/risk/norms": recorded.norms,
      }[path];
      if (view) {
        requests.push({ path, entity, role });
        return reply(view);
      }
      if (path === "/treasury/situation") {
        requests.push({ path, entity, role });
        const position = { ...situation.position, entity_id: entity, position_id: `POS-${entity}` };
        return reply({ ...situation, position });
      }
      if (path === "/scenarios/simulate") {
        const scenario = JSON.parse(String(init.body)) as ScenarioInput;
        requests.push({ path, entity, role, scenario });
        const amount = String(scenario.proposed_investments?.[0]?.amount ?? 0);
        const known = simulations[amount] ?? simulations["3000000000"];
        latest.set(scenario.scenario_id, known.brief);
        return reply({ ...known.result, scenario_id: scenario.scenario_id });
      }
      requests.push({ path, entity, role });
      const id = decodeURIComponent(path.split("/")[2]);
      if (!latest.has(id)) return reply({ detail: "Aucune simulation en mémoire." }, 404);
      const brief = latest.get(id);
      return brief ? reply({ ...brief, scenario_id: id }) : reply({ detail: "Bloqué" }, 409);
    }),
  );
  return server;
}
