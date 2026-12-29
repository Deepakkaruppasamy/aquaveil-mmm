// The numbers of the EDA and the checks. They are part of the build: run "npm run build" again after a new insights.json.
import raw from "@/data/insights.json";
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
/** What the channels claim together, each counted for itself. PMax is a campaign type, so it is left out. */
export const claims = insights.agency_claims.filter((c) => !c.name.startsWith("PMax"));
export const claimed = claims.reduce((s, c) => s + c.claimed_share_of_sales_pct, 0);
