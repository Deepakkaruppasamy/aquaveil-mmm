"use client";
import { useEffect, useState } from "react";
import { Go } from "@/components/Go";
import { Panel, Table, Wall } from "@/components/ui";
import { api, API_URL } from "@/lib/api";
import { insights as d } from "@/lib/insights";
import { day } from "@/lib/numbers";
import { REPO } from "@/lib/pages";
import type { Health } from "@/lib/types";

const OBJECTIVES: [title: string, state: string, links: [string, string][]][] = [   // the seven objectives of docs/project_brief.md
  ["Schema and data design", "Done", [["ER diagram", "docs/schema/er_diagram_simple.png"], ["Design note, with sensitive fields", "docs/schema/schema_and_data_design.md"], ["Data dictionary", "docs/schema/data_dictionary.csv"]]],
  ["Data sourcing", "Done", [["Sourcing note", "docs/data_sourcing_note.md"]]],
  ["Data validation and quality", "Done", [["Quality report", "docs/data/data_quality_report_aquaveil_india.md"]]],
  ["EDA and feature engineering", "Done", [["Insights", "/sales"], ["Features", "docs/features/feature_engineering.md"]]],
  ["Modelling", "Done", [["Model card", "docs/model/model_card.md"], ["Evaluation", "docs/model/model_evaluation.md"]]],
  ["Planning, MLOps and hosting", "Done", [["Planner", "/planner"], ["Model health", "/monitor"], ["MLOps", "docs/mlops/mlops.md"], ["Architecture", "/architecture"]]],
  ["Business readout", "To do", []],
];

export default function Project() {
  const [health, set] = useState<Health | null>(null), q = d.quality;
  useEffect(() => { api.health().then(set, () => set(null)); }, []);
  return <>
    <Wall title="How it was built" lead="The seven objectives of the case study, the data and the method." ground="mint" />
    <Panel id="objectives" title="The seven objectives">
      <ol className="seven">{OBJECTIVES.map(([title, state, links]) => <li key={title} className={state.startsWith("Done") ? "done" : state === "To do" ? "" : "part"}><h3>{title}</h3><p>{state}</p>{links.length > 0 && <p>{links.map(([name, to], i) => <span key={to}>{i > 0 && ", "}{to.startsWith("/") ? <Go href={to}>{name}</Go> : <a href={REPO + to}>{name}</a>}</span>)}</p>}</li>)}</ol>
    </Panel>
    <Panel id="method" title="The method" lead="A media mix model splits the sales of every week into parts: what would have come anyway, and what each media input added.">
      <ol className="plain-list">
        <li><strong>Normal sales.</strong> The trend, the season, festivals, discounts, competitors, shops and stock explain most of a week.</li>
        <li><strong>Carry-over (adstock).</strong> An ad can still work some weeks later.</li>
        <li><strong>Saturation.</strong> More money brings less and less.</li>
        <li><strong>A range, not one number.</strong> The model is Bayesian: it keeps 4,000 possible answers that fit the data. The 90% ranges on this site come from them.</li>
        <li><strong>The lift test.</strong> A real test of Meta ads (switched on in the US, unchanged in the UK) is given to the model, so its results for Facebook and Instagram stay close to the test.</li>
        <li><strong>The plan.</strong> The planner gives each next rupee to the media input where it is expected to sell the most, until the budget is used. No input changes by more than 50%.</li></ol>
    </Panel>
    <Panel id="data" title="Where the data comes from" note="Aquaveil is a fictional brand. Google Ads is one channel with three ad types: Shopping ads, Search ads and the PMax campaign. Each has its own spend in the data, so each has its own input in the model.">
      <div className="two"><div><h3>Real</h3><ul className="plain-list"><li>Weekly sales, discounts and online ad spend of {d.facts.brands} brands: the public Conjura MMM dataset (CC BY 4.0), changed into rupees</li><li>Indian holidays: Government of India</li><li>Prices, interest, jobs, consumer confidence and petrol: OECD, PLFS, RBI, PPAC</li><li>COVID rules: Oxford tracker</li></ul></div>
        <div><h3>Data created for this project</h3><ul className="plain-list"><li>TV, Outdoor and Sampling: marked with *</li><li>Distribution, empty shelves and competitors</li><li>List price, type of promotion and the festive offers</li><li>The split of sales by kirana, supermarket and quick-commerce</li><li>Retail sales index, and petrol prices before December 2021</li></ul></div></div>
    </Panel>
    <Panel id="quality" title="Data checks" lead={`${q.checks} checks: ${q.passed} passed, ${q.warnings} warnings, ${q.failed} failed. Every warning was reviewed and has a reason, for example the sales peak in Diwali week.`}>
      <Table head={["What is checked", "Checks", "Passed", "Warnings", "Failed"]} rows={q.dimensions.map((r) => [r.dimension === "Synthetic data" ? "Created data*" : r.dimension, r.checks, r.passed, r.warnings, r.failed])} />
    </Panel>
    <Panel id="system" title="The system" lead={health ? `The API is running with ${health.media_inputs} media inputs and ${health.draws.toLocaleString("en-IN")} possible answers. The model learnt from sales until ${day(health.trained_until)}.` : "The API does not answer right now."}>
      <ul className="plain-list"><li>Model: Python, PyMC-Marketing</li><li>API: FastAPI. <a href={`${API_URL}/docs`}>Try every endpoint</a></li><li>Dashboard: Next.js (React and TypeScript), with three.js for the 3D scenes</li><li>Code: <a href="https://github.com/Deepakkaruppasamy/aquaveil-mmm">GitHub</a></li></ul>
    </Panel>
  </>;
}
