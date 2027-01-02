// The numbers of the EDA and the checks. They are part of the build: run "npm run build" again after a new insights.json.
import raw from "@/data/insights.json";
import { GOOGLE } from "./media";
import type { Insights } from "./types";

export const insights = raw as unknown as Insights;
const check = (words: string) => insights.model_checks.find((c) => c.criterion.includes(words))!.detail;
const numbers = (text: string, pattern: RegExp) => text.match(pattern)!.slice(1).map(Number);

/** Ads as a share of all sales in %, with the 90% range. */
export const [adShare, adShareLow, adShareHigh] = numbers(check("plausible"), /([\d.]+)% \(90%: ([\d.]+)–([\d.]+)%/);
/** The return of Meta ads: the model and the real lift test, each with its 90% range. */
export const lift = (() => {
  const [mid, low, high, testMid, testLow, testHigh] = numbers(check("lift test"), /model ([\d.]+) \(90%: ([\d.]+)–([\d.]+)\) vs lift test ([\d.]+) \(90%: (-?[\d.]+) to ([\d.]+)/);
  return { model: { mid, low, high }, test: { mid: testMid, low: testLow, high: testHigh } };
})();
export const rhat = check("R-hat").match(/[\d.]+/)![0];
/** The parts of every week. Google Ads is the sum of its three ad types. */
export const weekParts = { ...insights.week_parts, google_ads: insights.week_parts.model.map((_, i) => GOOGLE.reduce((s, m) => s + insights.week_parts[m][i], 0)) };
