"use client";
import type { ReactNode } from "react";
import { LineChart, RowChart } from "@/components/charts";
import { Loaded } from "@/components/Loaded";
import { Panel, Table, Wall } from "@/components/ui";
import { api } from "@/lib/api";
import { insights as d, lift, rhat } from "@/lib/insights";
import { COLOR, MAIN } from "@/lib/media";
import { chance, cr, day, num, signed, ticksTo } from "@/lib/numbers";

const load = () => Promise.all([api.plan(), api.model(), api.google()]);
const NAMES: Record<string, string> = { "naive: repeat last week": "Repeat last week", "naive: average of last 12 weeks": "Average of 12 weeks", "naive: same weeks last year": "Same weeks last year" };
const ASSUMED: Record<string, string> = { "same as the final model": "Same as this model", "ROI prior 2.0": "Lower returns expected", "ROI prior 5.0": "Higher returns expected", "wide adstock priors": "Freer carry-over", "no lift calibration": "Without the lift test", "synthetic not shrunk": "Freer TV and Outdoor" };

/** A goal of the case study. bar and mark are in % of the track. */
function Goal({ name, value, bar, mark, children }: { name: string; value: string; bar: number; mark: number; children: ReactNode }) {
  return <div className="goal"><div className="row"><span>{name}</span><b>{value}</b></div><div className="track" style={{ "--w": `${bar}%`, "--g": `${mark}%` }}><i /><em /></div><p>{children}</p></div>;
}

export default function Proof() {
  return <>
    <Wall title="Can we trust it?" lead="The four goals of the case study, and every test behind them." ground="water" />
    <Loaded load={load}>{([plan, model, media]) => {
      const t = plan.totals, f = model.test_forecast, mape = model.test_mape_pct, inside = model.accuracy["holdout: last 12 weeks"]["coverage_90_%"];
      const truth = d.stress.known_truth, better = truth.filter((x) => x.true_gain_cr > 0).length, best = Math.max(...truth.map((r) => r.true_gain_cr)), worst = Math.min(...truth.map((r) => r.true_gain_cr)), tries = d.stress.assumptions, most = Math.max(...tries.map((r) => r.gain_cr)), passed = d.model_checks.filter((c) => c.result === "Pass").length;
      const regressions = d.baselines.filter((x) => x.model !== "Bayesian MMM"), bayes = d.baselines.find((x) => x.model === "Bayesian MMM")!, kind = (k: string) => regressions.find((x) => x.model.startsWith(k))!, own = model.backtest.MMM["MAPE_%"], shopping = media.find((m) => m.media === "google_shopping")!.roi, v1 = d.version_1, v2 = d.version_2, guess = Math.min(...Object.entries(model.backtest).filter(([k]) => k !== "MMM").map(([, v]) => v["MAPE_%"])), plain = d.simple_forecasts.find((x) => x.forecast.includes("without"))!.mape, repeat = d.simple_forecasts.find((x) => x.forecast.includes("repeat"))!.mape;
      const guesses = Object.entries(model.backtest).filter(([k]) => k !== "MMM").map(([k, v]) => ({ name: NAMES[k] ?? k, value: v["MAPE_%"], color: "#a9bac1" })), missed = Number(d.model_checks.map((c) => c.detail.match(/Diwali weeks ([\d.]+)%/)?.[1]).find(Boolean));
      return <>
        <Panel id="goals" title="The four goals" lead="All four are met. The dark mark is the goal.">
          <div className="goals">
            <Goal name="Forecast error on the last 12 weeks" value={`${num(mape)}%`} bar={(mape / 15) * 100} mark={(10 / 15) * 100}>Goal: 10% or less (MAPE).</Goal>
            <Goal name="Convergence of the model" value={rhat} bar={((+rhat - 1) / 0.015) * 100} mark={(0.01 / 0.015) * 100}>Goal: R-hat of 1.01 or less for every parameter. 1.000 is perfect.</Goal>
            <Goal name="Meta sales for ₹1, against the lift test" value={`₹${num(lift.model.mid, 2)}`} bar={(lift.model.mid / 3) * 100} mark={(lift.test.mid / 3) * 100}>Goal: near the real test, which measured ₹{num(lift.test.mid, 2)} (90%: {num(lift.test.low, 2)} to {num(lift.test.high, 2)}). The mark is the test.</Goal>
            <Goal name="Plan compared with today, with a range" value={`${chance(t.chance_plan_is_better)}%`} bar={t.chance_plan_is_better * 100} mark={50}>Goal: show the extra sales at the same budget with uncertainty: {signed(t.gain_cr.mean)} crore (90%: {signed(t.gain_cr.low_90)} to {signed(t.gain_cr.high_90)}). The bar is the chance that the new split sells more. The mark is 50%, a coin toss.</Goal>
          </div>
        </Panel>
        <Panel id="accuracy" title="Accuracy on the last 12 weeks" lead={`The model did not learn from these weeks. Its forecast was ${num(mape)}% off on average, and ${num(inside, 0)}% of the weeks fell inside its 90% range. It was a little too low, because sales had moved to a higher level from about December 2023.`}
          note={`This includes the level correction: the usual miss of the last 4 training weeks is added to the forecast. Without it the error is ${num(plain)}%. We had looked at these 12 weeks once before some settings were refined, so they are not a completely untouched test.`}
          numbers={<Table head={["Week", "Real sales", "Forecast", "90% range", "Difference"]} rows={f.map((r) => [day(r.week_start_date), cr(r.actual_cr), cr(r.predicted_cr), `${num(r.low_90_cr)} to ${num(r.high_90_cr)}`, `${signed(r.error_pct, 1)}%`])} />}>
          <LineChart label="Forecast and real sales in the 12 test weeks" height={380} x={{ min: 0, max: f.length - 1, ticks: f.map((r, i) => [i, day(r.week_start_date, { day: "numeric", month: "short" }), i % 4 !== 0] as [number, string, boolean]).filter(([i]) => i % 2 === 0) }} y={{ min: 0, max: 45, ticks: [[0, "0"], [15, "₹15 cr"], [30, "₹30 cr"], [45, "₹45 cr"]] }}
            areas={[{ name: "90% range of the forecast", color: "#bfe6f0", points: f.map((r, i) => [i, r.low_90_cr, r.high_90_cr]) }]} series={[{ name: "Forecast", color: MAIN, points: f.map((r, i) => [i, r.predicted_cr]) }, { name: "Actual sales", color: "#07364a", points: f.map((r, i) => [i, r.actual_cr]), dots: true }]}
            xName={(i) => `Week of ${day(f[i].week_start_date)}`} fmt={(v) => cr(v)} more={(i) => `<span>Difference<i style="font-style:normal">${num(Math.abs(f[i].error_pct))}%</i></span>`} />
        </Panel>
        <Panel id="simple" title="Is it better than a simpler model?" lead={`For the forecast alone, it is better than a simple guess (${num(own)}% error against ${num(Math.min(...guesses.map((x) => x.value)))}%). A plain regression has ${num(kind("Linear").backtest_mape)}%, ${own - kind("Linear").backtest_mape > 0.5 ? "a little less" : "about the same"}, but it cannot tell what each channel brings.`}
          note={`On the final 12 weeks alone, all of them were close: ridge regression ${num(kind("Ridge").test_mape)}%, "repeat last week" ${num(repeat)}%, linear regression ${num(kind("Linear").test_mape)}%, Bayesian MMM ${num(mape)}%. The lift test was given to the Bayesian MMM and not to the regressions.`}>
          <RowChart label="Average forecast error over five test periods" row={46} min={0} max={24} left={[230, 128]} ticks={[[0, "0%"], [5, "5%", true], [10, "10%"], [15, "15%", true], [20, "20%"]]} fmt={(v) => `${num(v)}%`}
            rows={[{ name: "Bayesian MMM", value: own, color: MAIN }, ...regressions.map((x) => ({ name: x.model, value: x.backtest_mape, color: "#5f7f8c" })), ...guesses]} />
        </Panel>
        <Panel id="why" title="Baseline or main model: why Bayesian?" lead="The regressions are the baseline. They forecast well, but they cannot tell what each ad brings. That is the question of this project, so the Bayesian MMM is the main model."
          note={`The lift test measured ₹${num(lift.test.mid, 2)} for ₹1 of Meta ads (90%: ${num(lift.test.low, 2)} to ${num(lift.test.high, 2)}). Only the Bayesian MMM is inside this range, but it was also given the test, so this is a check and not independent proof. It also has a rule that an ad cannot lower sales.`}>
          <Table kind="words" head={["", "Baseline: linear regression", "Main: Bayesian MMM"]} rows={[
            ["Used for", "Comparison only", "Channel results and the budget plan"],
            ["An ad works for some weeks (carry-over)", "No", "Yes"],
            ["A channel can get full (saturation)", "No", "Yes"],
            ["Uses the real lift test", "No", "Yes"],
            ["Forecast error, five test periods", `${num(kind("Linear").backtest_mape)}%`, `${num(own)}%`],
            ["Meta sales for ₹1", `₹${num(kind("Linear").meta_roi, 2)}, outside the test range`, `₹${num(bayes.meta_roi, 2)}, inside the test range`],
            ["Sales from ads", `${num(kind("Linear").ads_share_pct, 0)}%`, `${num(bayes.ads_share_pct, 0)}%`],
            ["Ads that seem to lower sales", `${kind("Linear").negative_channels} of 9`, `${bayes.negative_channels} of 9`]]} />
        </Panel>
        <Panel id="versions" title="The three versions of the model" lead="Version 3.0 is used because Aquaveil is an Indian brand and needs an Indian sales season. The brands in the data are mostly Western, so version 1.0 has its peak on Black Friday. Version 2.0 had the peak one week before Diwali week, and version 3.0 has it in Diwali week, with offers in the festive weeks and no festival below a normal week."
          note={`The lower error does not prove that version 3.0 knows the ads better. Sales without the very high Black Friday weeks are easier to forecast: the best simple guess also improved, from ${num(v1.backtest_simple)}% to ${num(guess)}%. The Indian season is an assumption, and it raises the share of sales from ads. So the ads and the plan of version 3.0 must be shown together with version 1.0. The size of the Diwali peak, of the other festivals and of the offers is also an assumption.`}>
          <Table kind="words" head={["", "Version 1.0 (23 Dec)", "Version 2.0 (28 Dec)", "Version 3.0 (2 Jan, in use)"]} rows={[
            ["Sales peak", "Black Friday week", "Week before Diwali week, smaller", "Diwali week, smaller"],
            ["Festive offers", "No", "No", "9.5 to 12% off"],
            ["Festivals as inputs", "Black Friday, Diwali week", "Diwali season, small festivals", "Diwali season, small festivals in their shopping week"],
            ["Trend", "Straight line", "Can bend at 4 dates", "Can bend at 4 dates"],
            ["Error, last 12 weeks", `${num(v1.test_mape)}% (${num(v1.test_mape_plain)}% without level correction)`, `${num(v2.test_mape)}% (${num(v2.test_mape_plain)}% without)`, `${num(mape)}% (${num(plain)}% without level correction)`],
            ["Error, five test periods", `${num(v1.backtest_mape)}%`, `${num(v2.backtest_mape)}%`, `${num(own)}%`],
            ["Sales from ads", `${num(v1.media_pct, 0)}%`, `${num(v2.media_pct, 0)}%`, `${num(bayes.ads_share_pct, 0)}%`],
            ["Shopping ads, sales for ₹1", `₹${num(v1.shopping_roi)}`, `₹${num(v2.shopping_roi)}`, `₹${num(shopping)}`],
            [`Meta sales for ₹1 (lift test ₹${num(lift.test.mid, 2)})`, `₹${num(v1.meta_roi, 2)}`, `₹${num(v2.meta_roi, 2)}`, `₹${num(bayes.meta_roi, 2)}`],
            ["Extra sales of the plan", `${signed(v1.plan_gain_cr)} crore (${signed(v1.plan_low_cr)} to ${signed(v1.plan_high_cr)})`, `${signed(v2.plan_gain_cr)} crore (${signed(v2.plan_low_cr)} to ${signed(v2.plan_high_cr)})`, `${signed(t.gain_cr.mean)} crore (${signed(t.gain_cr.low_90)} to ${signed(t.gain_cr.high_90)})`],
            ["Chance that the plan is better", `${v1.plan_chance_pct}%`, `${v2.plan_chance_pct}%`, `${chance(t.chance_plan_is_better)}%`]]} />
        </Panel>
        <Panel id="plan-test" title="Is the plan really better?" lead={`In ${truth.length} trial runs with made-up sales, where the true answer was known, the recommended plan was really better ${better} times.`}>
          <div className="two" style={{ marginTop: 6 }}>
            <div><h3>If the model is a little wrong</h3><p style={{ marginBottom: 12 }}>The gain of the plan, judged by models with other starting assumptions. It stays above zero in all {tries.length}.</p>
              <RowChart label="Gain with other assumptions" row={38} min={0} max={1.18 * most} left={[168, 150]} ticks={ticksTo(most, (v) => (v ? `₹${v} cr` : "0"), 3)} fmt={(v) => signed(v)} rows={tries.map((r) => ({ name: ASSUMED[r.name] ?? r.name, value: r.gain_cr, color: MAIN }))} /></div>
            <div><h3>Trials with a known truth</h3><p style={{ marginBottom: 12 }}>The real gain in each trial, from worst to best.</p>
              <RowChart label="Real gain in the trials with a known truth" row={26} min={Math.min(0, 1.3 * worst)} max={1.18 * best} left={[66, 66]} ticks={ticksTo(best, (v) => (v ? `₹${v} cr` : "0"), 3)} fmt={(v) => signed(v)} rows={truth.toSorted((a, b) => a.true_gain_cr - b.true_gain_cr).map((r) => ({ name: `Trial ${r.test}`, value: r.true_gain_cr, color: r.true_gain_cr < 0 ? COLOR.Instagram : COLOR.YouTube }))} /></div>
          </div>
        </Panel>
        <Panel id="checks" title="All model checks" lead={`${passed} of ${d.model_checks.length} passed.`}>
          <Table kind="words" head={["Check", "Result", "Detail"]} rows={d.model_checks.map((c) => [<span key="c" className={c.result === "Pass" ? "pass" : "down"}>{c.criterion}</span>, c.result, c.detail])} />
        </Panel>
        <Panel id="limits" title="What it cannot do">
          <ul className="plain-list"><li>It cannot prove the gain. Only a lift test in the real market can. Most of the gain comes from Shopping ads, so that is the first test to run.</li><li>The forecast error cannot tell how much of the sales comes from ads: models that give ads 15% or 41% of sales forecast equally well.</li><li>Its estimate of the Diwali peak is about {num(missed, 0)}% off in the weeks it learnt from. It has seen only three Diwali seasons, and their size is an assumption.</li><li>It does not know profit. All money is net sales.</li><li>It assumes that prices, offers and competitors stay the same as last year.</li><li>TV, Outdoor and Sampling results are not findings, because their data was created for this project.</li></ul>
        </Panel>
      </>;
    }}</Loaded>
  </>;
}
