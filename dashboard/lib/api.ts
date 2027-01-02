"use client";
// The calls to the Python API. An answer is kept, so the same question is asked only once.
import { useCallback, useEffect, useRef, useState } from "react";
import { googleOf, type MediaId } from "./media";
import type { Behaviour, BudgetPoint, Channel, CurrentPlan, Health, Model, Monitoring, Plan, PlanWeek, ResponseCurve } from "./types";

/** Empty = the same address as the site. Set it when the API is hosted somewhere else. */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "";
export class ApiError extends Error {}

const seen = new Map<string, Promise<unknown>>();
function ask<T>(path: string, body?: object): Promise<T> {
  const key = path + JSON.stringify(body ?? null);
  if (!seen.has(key)) {
    const answer = (async () => {
      let r: Response;
      try {
        r = await fetch(API_URL + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
      } catch { throw new ApiError("The API does not answer."); }
      const data = await r.json().catch(() => null);
      if (!r.ok || !data) throw new ApiError(typeof data?.detail === "string" ? data.detail : `The API answered with error ${r.status}.`);
      return data as T;
    })();
    answer.catch(() => seen.delete(key));
    seen.set(key, answer);
  }
  return seen.get(key) as Promise<T>;
}
const forBudget = (budget?: number) => (budget == null ? {} : { budget_cr: budget });

export const api = {
  health: () => ask<Health>("/health"),
  monitoring: () => ask<Monitoring>("/monitoring"),
  model: () => ask<Model>("/model"),
  channels: () => ask<{ channels: Channel[] }>("/channels").then((r) => r.channels),
  /** The three ad types inside Google Ads. */
  google: () => ask<{ media: Channel[] }>("/channels").then((r) => googleOf(r.media)),
  behaviour: () => ask<{ channels: Behaviour[] }>("/behaviour").then((r) => r.channels),
  currentPlan: () => ask<CurrentPlan>("/current-plan"),
  /** The best split. Without a budget: the total of the last 52 weeks. */
  plan: (budget?: number) => ask<Plan>("/plan", forBudget(budget)),
  weekly: (budget?: number) => ask<{ weeks: PlanWeek[] }>("/plan/weekly", forBudget(budget)).then((r) => r.weeks),
  budgetCurve: () => ask<{ points: BudgetPoint[] }>("/budget-curve").then((r) => r.points),
  simulate: (spend: Record<string, number>) => ask<Plan>("/simulate", { spend_cr: spend }),
  responseCurve: (id: MediaId) => ask<ResponseCurve>(`/response-curves/${id}`),
};

/** Load what a page needs. again() asks once more after an error. */
export function useLoad<T>(load: () => Promise<T>) {
  const [state, set] = useState<{ data?: T; error?: Error }>({}), first = useRef(load), turn = useRef(0);
  const again = useCallback(() => {
    const mine = ++turn.current;
    set({});
    first.current().then((data) => mine === turn.current && set({ data }), (error) => mine === turn.current && set({ error }));
  }, []);
  useEffect(() => { again(); return () => { turn.current++; }; }, [again]);
  return { ...state, again };
}
