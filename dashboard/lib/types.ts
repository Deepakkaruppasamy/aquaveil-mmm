import type { MediaId } from "./media";

// ---- the answers of the API (api/main.py) ------------------------------------------------------------------
export type Range = { mean: number; low_90: number; high_90: number };
type Input = { media: MediaId; label: string; synthetic: boolean };
export type Health = { status: string; model_version: string; media_inputs: number; draws: number; trained_until: string };
export type ForecastWeek = { week_start_date: string; actual_cr: number; predicted_cr: number; low_90_cr: number; high_90_cr: number; error_pct: number };
export type Model = { accuracy: Record<string, Record<string, number>>; test_mape_pct: number; backtest: Record<string, Record<string, number>>; test_forecast: ForecastWeek[] };
export type Channel = Input & { spend_cr: number; sales_cr: number; sales_low_90_cr: number; sales_high_90_cr: number; roi: number; roi_low_90: number; roi_high_90: number };
export type Behaviour = Input & { after_first_week_pct: number; after_first_week_pct_low_90: number; after_first_week_pct_high_90: number; full_pct: number; full_pct_low_90: number; full_pct_high_90: number; effect_by_week_pct: number[] };
export type CurrentPlan = { budget_cr: number; smallest_budget_cr: number; largest_budget_cr: number; spend_cr: Record<MediaId, number> };
export type PlanLine = Input & { current_spend_cr: number; plan_spend_cr: number; change_pct: number; current_sales_cr: number; plan_sales_cr: number };
export type Plan = { totals: { budget_cr: number; current_sales_cr: Range; plan_sales_cr: Range; gain_cr: Range; chance_plan_is_better: number; gain_100_cr: number[] }; channels: PlanLine[]; media: PlanLine[]; notes: string[] };
export type PlanWeek = Record<MediaId, number> & { week_start_date: string; total: number };
export type BudgetPoint = { budget_cr: number; current_split_sales_cr: number; plan_sales_cr: number; plan_low_90_cr: number; plan_high_90_cr: number; extra_sales_per_extra_rupee: number };
export type CurvePoint = { weekly_spend: number; weekly_sales: number; low_90: number; high_90: number; seen_in_training: boolean };
export type Status = "OK" | "Watch" | "Retrain";
export type Monitoring = {
  report: {
    model_version: string; status: Status; summary: string; trained_until: string; new_weeks: { count: number; from: string; to: string };
    checks: { name: string; value: string; limit: string; status: Status }[];
    inputs: { input: string; synthetic: boolean; change_pct: number | null; weeks_outside: number; p_value: number; status: Status }[];
    weeks: { week: string; actual_cr: number; predicted_cr: number; error_pct: number }[];
  } | null;
  models: { version: string; status: string; date: string; note: string; metrics: { test_mape: number; rhat: number; meta_roi: number } }[];
  live: string;
  pipeline: { started: string; result: string; steps: { step: string; seconds: number; ok: boolean }[] } | null;
  service: { running_since: string; requests: number; errors: number; slowest_5_pct_ms: number | null };
};
export type ResponseCurve = Input & { current_weekly_spend: number; curve: CurvePoint[] };

// ---- data/insights.json (src/dashboard/export_data.py) --------------------------------------------------------
export type WeekParts = Record<MediaId | "actual" | "model" | "base" | "season" | "sale_weeks" | "festivals" | "price_promotions" | "distribution" | "competitors", number[]> & { week_start_date: string[] };
/** The results of an earlier model, kept for the comparison. */
type Version = { test_mape: number; test_mape_plain: number; backtest_mape: number; backtest_simple: number; media_pct: number; shopping_roi: number; meta_roi: number; plan_gain_cr: number; plan_low_cr: number; plan_high_cr: number; plan_chance_pct: number };
export type Insights = {
  facts: { weeks: number; first_week: string; last_day: string; sales_cr: number; brands: number };
  weekly: { date: string[]; sales: number[] };
  seasonality: { weeks: number[]; average: number[]; years: Record<string, (number | null)[]> };
  diwali_peaks: { week: string; times_normal: number; week_of_year: number }[];
  carry_over: Record<string, number[]>;
  saturation: ({ name: string; "top weeks in Oct–Nov": string } & Record<`group ${1 | 2 | 3 | 4 | 5}`, number>)[];
  budget_split: { years: string[]; rows: Record<string, number[]> };
  sales_growth: { year: number; weeks: number; net_sales_cr: number; ad_spend_cr: number; ad_to_sales_pct: number }[];
  correlation: { names: string[]; values: number[][] };
  festivals: { name: string; uplift_pct: number; count: number }[];
  discounts: { name: string; discount_from_pct: number; discount_to_pct: number; weeks: number; sales_vs_normal_pct: number; without_oct_nov_pct: number }[];
  holdout_weeks: number;
  quality: { checks: number; passed: number; warnings: number; failed: number; dimensions: { dimension: string; checks: number; passed: number; warnings: number; failed: number }[] };
  model_checks: { group: string; criterion: string; result: string; detail: string }[];
  week_parts: WeekParts;
  simple_forecasts: { forecast: string; mape: number }[];
  version_1: Version; version_2: Version;
  season_test: { version: "current" | "sales_only" | "original"; media_pct: number; media_low_pct: number; media_high_pct: number; non_media_pct: number; test_mape: number; test_mape_plain: number; shopping_roi: number; meta_roi: number }[];
  baselines: { model: string; test_mape: number; backtest_mape: number; ads_share_pct: number; meta_roi: number; negative_channels: number }[];
  stress: { assumptions: { name: string; gain_cr: number }[]; known_truth: { test: number; true_gain_cr: number }[] };
};
