/** Placement en cours d'étude, partagé par « Vue d'ensemble » et « Placements ». */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import type { Instrument, Placement, Situation } from "../services/api";
import { amount as formatAmount, instrumentName } from "../services/format";
import { runSimulation, useSimulation } from "../services/simulation";
import { useRole, useSession } from "./session";
import { termErrors, termsOf, toPlacement, type Terms } from "./terms";

interface Scenario {
  situation: Situation;
  amount: number;
  setAmount: (amount: number) => void;
  instrument: Instrument;
  choose: (instrumentId: string) => void;
  /** Conditions du titre choisi, modifiables sans toucher au catalogue. */
  terms: Terms;
  setTerms: (terms: Terms) => void;
  termsAreValid: boolean;
  /** null si rien n'est placé ou si une condition est invalide. */
  placement: Placement | null;
}

const ScenarioContext = createContext<Scenario | null>(null);

export function ScenarioProvider(props: { situation: Situation; children: ReactNode }) {
  const { situation, children } = props;
  const { drafts } = useSession();
  const entityId = situation.position.entity_id;
  const [draft] = useState(() => drafts.current.get(entityId));
  const [amount, setAmount] = useState(draft?.amount ?? 2_000_000_000);
  const [instrument, setInstrument] = useState(
    () =>
      situation.instruments.find((item) => item.instrument_id === draft?.instrumentId) ??
      situation.instruments[0],
  );
  const [terms, setTerms] = useState(() => draft?.terms ?? termsOf(instrument));

  useEffect(() => {
    drafts.current.set(entityId, { amount, instrumentId: instrument.instrument_id, terms });
  }, [drafts, entityId, amount, instrument, terms]);

  const choose = useCallback(
    (instrumentId: string) => {
      const chosen = situation.instruments.find((item) => item.instrument_id === instrumentId);
      if (!chosen) return;
      setInstrument(chosen);
      setTerms(termsOf(chosen));
    },
    [situation],
  );

  const scenario = useMemo<Scenario>(() => {
    const termsAreValid = Object.keys(termErrors(terms)).length === 0;
    return {
      situation,
      amount,
      setAmount,
      instrument,
      choose,
      terms,
      setTerms,
      termsAreValid,
      placement: amount > 0 && termsAreValid ? toPlacement(instrument, terms, amount) : null,
    };
  }, [situation, amount, instrument, choose, terms]);
  return <ScenarioContext.Provider value={scenario}>{children}</ScenarioContext.Provider>;
}

export function useScenario(): Scenario {
  const scenario = useContext(ScenarioContext);
  if (!scenario) throw new Error("useScenario hors de ScenarioProvider");
  return scenario;
}

export function useDebounced<T>(value: T, delay = 200): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return settled;
}

/** Résultat du placement en cours. `upToDate` : il correspond bien à ce qui est affiché. */
export function useCurrentSimulation() {
  const { situation, placement, termsAreValid } = useScenario();
  const settled = useDebounced(placement);
  const query = useSimulation(useRole(), situation, "courant", settled);
  const upToDate =
    termsAreValid && settled === placement && query.isSuccess && !query.isPlaceholderData;
  return { ...query, upToDate };
}

/** Crée une fiche : une simulation à part, que les suivantes ne remplaceront pas. */
export function useCreateBrief() {
  const role = useRole();
  const { situation, placement } = useScenario();
  const { addBrief } = useSession();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: async () => {
      if (!placement) throw new Error("Aucun montant à placer.");
      const time = new Date().toTimeString().slice(0, 8).replaceAll(":", "");
      const suffix = Math.random().toString(36).slice(2, 5).toUpperCase();
      const id = `FD-${situation.position.as_of_date.replaceAll("-", "")}-${time}${suffix}`;
      const { brief } = await runSimulation(role, situation, id, placement);
      if (!brief) throw new Error("Placement bloqué : aucune fiche.");
      const name = instrumentName(placement.instrument_type, placement.tenor_days);
      return { id, title: `Placer ${formatAmount(placement.amount)} en ${name}`, brief };
    },
    onSuccess: ({ id, title, brief }) => {
      queryClient.setQueryData(["brief", id], brief);
      addBrief({ id, title });
      navigate(`/fiches/${id}`);
    },
  });
}
