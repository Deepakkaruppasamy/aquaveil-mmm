"use client";
// Is the live model still good? The answers come from the monitoring, the model registry and the last run of the pipeline.
import { LineChart, RowChart } from "@/components/charts";
import { Loaded } from "@/components/Loaded";
import { Panel, Table, Wall } from "@/components/ui";
import { api } from "@/lib/api";
import { MAIN, SECOND } from "@/lib/media";
import { day, list, num, signed, type Tick } from "@/lib/numbers";
import { REPO } from "@/lib/pages";
import type { Status } from "@/lib/types";

const SAY: Record<Status, string> = { OK: "Yes, the model can be used", Watch: "Yes, but keep an eye on the inputs", Retrain: "No, train the model again" };
const Result = ({ status }: { status: Status }) => <span className={status === "OK" ? "pass" : status === "Retrain" ? "down" : "watch"}>{status}</span>;
const GOOGLE_NAMES: Record<string, string> = { Shopping: "Shopping ads", Search: "Search ads", "PMax (campaign)": "PMax campaign" };
const input = (name: string) => { const n = name.replace("Display + Video (YouTube)", "YouTube").replace(" spend", ""); return GOOGLE_NAMES[n] ?? n; };
const short = (s: string) => day(s, { day: "numeric", month: "short" });

export default function Monitor() {
  return <>
    <Wall title="Is the model still good?" lead="A model gets old when the market changes. These checks show when to train it again." ground="mint" />
    <Loaded load={api.monitoring}>{({ report: r, models, live, pipeline, service }) => {
      const watched = r?.inputs.filter((i) => i.status !== "OK" && !i.synthetic && i.change_pct != null) ?? [], real = r?.inputs.filter((i) => !i.synthetic) ?? [];
      const most = watched.filter((i) => i.weeks_outside > 2).toSorted((a, b) => b.weeks_outside - a.weeks_outside)[0];
      const seconds = pipeline?.steps.reduce((s, x) => s + x.seconds, 0) ?? 0, before = r && day(r.new_weeks.to);
      const spread = Math.max(20, ...(r?.weeks.map((w) => Math.abs(w.error_pct)) ?? [])) * 1.1;
      const up = watched.filter((i) => i.change_pct! > 0).map((i) => input(i.input)), down = watched.filter((i) => i.change_pct! < 0).map((i) => input(i.input));
      return <>
        {r && before && <>
          <Panel id="answer" title={SAY[r.status]} lead={`Model ${r.model_version} learnt from sales until ${day(r.trained_until)}. It is checked on the ${r.new_weeks.count} weeks after that.`}
            note={`The data of this project ends with the week of ${before}, so the 12 test weeks play the part of the new weeks. OK = fine, Watch = usable, but look at it, Retrain = train it again.`}>
            <Table kind="words" head={["Check", "Now", "Limit", "Result"]} rows={r.checks.map((c) => [c.name, c.value, c.limit, <Result key="r" status={c.status} />])} />
          </Panel>
          <Panel id="error" title="Forecast error, week by week" lead="Each point is one new week. In the pale band the error is below 10%." numbers={<Table head={["Week", "Real sales, ₹ crore", "Forecast, ₹ crore", "Error"]} rows={r.weeks.map((w) => [day(w.week), num(w.actual_cr), num(w.predicted_cr), `${signed(w.error_pct, 1)}%`])} />}>
            <LineChart label="Forecast error of every new week in percent" height={320} x={{ min: 0, max: r.weeks.length - 1, ticks: r.weeks.map((w, i): Tick => [i, short(w.week), i % 4 !== 0]).filter(([i]) => i % 2 === 0) }}
              y={{ min: -spread, max: spread, zero: 0, ticks: [[-20, "20% too low"], [-10, "−10%", true], [0, "exact"], [10, "+10%", true], [20, "20% too high"]] }} left={104}
              spans={[{ from: 0, to: r.weeks.length - 1, low: -10, high: 10, color: "#dff2f8" }]} series={[{ name: "Forecast error", color: MAIN, dots: true, points: r.weeks.map((w, i) => [i, w.error_pct]) }]}
              xName={(i) => `Week of ${day(r.weeks[i].week)}`} fmt={(v) => `${signed(v, 1)}%`} />
          </Panel>
          <Panel id="drift" title="Did the inputs change? (Drift)" lead={watched.length ? `Compared with the 52 weeks before: ${[up.length ? `more ${list(up)}` : "", down.length ? `less ${list(down)}` : ""].filter(Boolean).join(", ")}. The model has seen little of such weeks${most ? `: in ${most.weeks_outside} of ${r.new_weeks.count} weeks, ${input(most.input)} was outside everything it learnt from` : ""}.` : "The new weeks look like the weeks that the model learnt from."}
            note="Change of the weekly average. Watch = some weeks are outside everything the model has seen, or the usual level has changed (KS test, p below 0.01). A part of it is normal, because these weeks have no Diwali season. Shopping ads, Search ads and the PMax campaign are the three parts of Google Ads. Inputs with data created for this project are only in the table."
            numbers={<Table head={["Input", "Change", "Weeks outside the known range", "Result"]} rows={r.inputs.map((i) => [input(i.input), i.change_pct == null ? "" : `${signed(i.change_pct)}%`, `${i.weeks_outside} of ${r.new_weeks.count}`, <Result key="r" status={i.status} />])} />}>
            <RowChart label="Change of the inputs in the new weeks" min={-85} max={130} left={[150, 116]} ticks={[[-50, "50% less"], [0, "same"], [50, "50% more", true], [100, "double"]]} fmt={(v) => `${signed(v)}%`}
              rows={real.filter((i) => i.change_pct != null).map((i) => ({ name: input(i.input), value: i.change_pct!, color: i.status === "OK" ? "#a9bac1" : SECOND }))} />
          </Panel>
        </>}
        <Panel id="versions" title="Model versions" lead={`Model ${live} is in use. The API compares its file with the registry when it starts, and refuses any other file.`} note={<>The list is in <a href={`${REPO}models/registry.json`}>models/registry.json</a>, with the data, settings and package versions of each model. An older model can be taken back from Git.</>}>
          <Table kind="words" head={["Version", "Date", "Test error", "Meta, for ₹1", "What is it?"]} rows={models.map((m) => [<strong key="v">{m.version}{m.status === "live" ? " (in use)" : ""}</strong>, day(m.date), `${num(m.metrics.test_mape)}%`, `₹${num(m.metrics.meta_roi, 2)}`, m.note])} />
        </Panel>
        {pipeline && <Panel id="pipeline" title="Training again with one command" lead={`The last run took ${num(seconds / 60, 0)} minutes. Result: ${pipeline.result}.`} note="A new model never replaces the live one by itself. It must pass every check, and then a person decides, because the budget depends on it.">
          <ol className="plain-list">{pipeline.steps.map((s) => <li key={s.step}><span className={s.ok ? "pass" : "down"}>{s.step}</span> ({num(s.seconds, 0)} s)</li>)}</ol>
        </Panel>}
        <Panel id="service" title="The API right now" lead={service.requests ? `${service.requests.toLocaleString("en-IN")} calls since ${new Date(service.running_since).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}, ${service.errors} with an error${service.slowest_5_pct_ms ? `. 95% of them took less than ${num(service.slowest_5_pct_ms, 0)} ms` : ""}.` : "No calls yet since the API was started."} note="Counted in the memory of the API, so it starts at zero after every restart. No personal data is stored." />
      </>;
    }}</Loaded>
  </>;
}
