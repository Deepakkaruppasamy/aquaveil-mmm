import { api, day, esc, insights, panel, table, wall } from "../lib.js";

const REPO = "https://github.com/Deepakkaruppasamy/aquaveil-mmm/blob/main/";
const OBJECTIVES = [   // the seven objectives of docs/project_brief.md
  ["Schema and data design", "Done", [["ER diagram", "docs/schema/er_diagram_simple.png"], ["Design note, with sensitive fields", "docs/schema/schema_and_data_design.md"], ["Data dictionary", "docs/schema/data_dictionary.csv"]]],
  ["Data sourcing", "Done", [["Sourcing note", "docs/data_sourcing_note.md"]]],
  ["Data validation and quality", "Done", [["Quality report", "docs/data/data_quality_report_aquaveil_india.md"]]],
  ["EDA and feature engineering", "Done", [["10 insights", "#sales"], ["Features", "docs/features/feature_engineering.md"]]],
  ["Modelling", "Done", [["Model card", "docs/model/model_card.md"], ["Evaluation", "docs/model/model_evaluation.md"]]],
  ["Planning, MLOps and hosting", "Planner, API and dashboard done. Docker and hosting to do", [["Planner", "#planner"], ["Architecture", "#architecture"]]],
  ["Business readout", "To do", []],
];

export async function show(root, { alive }) {
  const [d, health] = await Promise.all([insights(), api("/health").catch(() => null)]);
  if (!alive()) return;
  const q = d.quality;
  root.innerHTML = wall("How it was built", "The seven objectives of the case study, the data and the method.", "mint")
    + panel({ id: "objectives", title: "The seven objectives", after: `<ol class="seven">${OBJECTIVES.map(([t, s, links]) => `<li class="${s.startsWith("Done") ? "done" : s === "To do" ? "" : "part"}"><h3>${t}</h3><p>${s}</p>${links.length ? `<p>${links.map(([n, u]) => `<a href="${u.startsWith("#") ? u : REPO + u}">${n}</a>`).join(", ")}</p>` : ""}</li>`).join("")}</ol>` })
    + panel({ id: "method", title: "The method", lead: "A media mix model splits the sales of every week into parts: what would have come anyway, and what each media input added.", after: `<ol class="plain-list">
        <li><strong>Normal sales.</strong> The trend, the season, festivals, discounts, competitors, shops and stock explain most of a week.</li>
        <li><strong>Carry-over (adstock).</strong> An ad can still work some weeks later.</li>
        <li><strong>Saturation.</strong> More money brings less and less.</li>
        <li><strong>A range, not one number.</strong> The model is Bayesian: it keeps 4,000 possible answers that fit the data. The 90% ranges on this site come from them.</li>
        <li><strong>The lift test.</strong> A real test of Meta ads (switched on in the US, unchanged in the UK) is given to the model, so its results for Facebook and Instagram stay close to the test.</li>
        <li><strong>The plan.</strong> The planner gives each next rupee to the media input where it is expected to sell the most, until the budget is used. No input changes by more than 50%.</li></ol>` })
    + panel({ id: "data", title: "What is real and what is not", after: `<div class="two"><div><h3>Real</h3><ul class="plain-list"><li>Weekly sales, discounts and online ad spend of ${d.facts.brands} brands: the public Conjura MMM dataset (CC BY 4.0), changed into rupees</li><li>Indian holidays: Government of India</li><li>Prices, interest, jobs, consumer confidence and petrol: OECD, PLFS, RBI, PPAC</li><li>COVID rules: Oxford tracker</li></ul></div><div><h3>Synthetic (made up)</h3><ul class="plain-list"><li>TV, Outdoor and Sampling: marked with * and drawn with stripes</li><li>Distribution, empty shelves and competitors</li><li>List price and type of promotion</li><li>The split of sales by kirana, supermarket and quick-commerce</li><li>Retail sales index, and petrol prices before December 2021</li></ul></div></div>`, note: "Aquaveil is a fictional brand. PMax is a Google campaign type that runs across many channels. It has its own input in the model, but it is not a channel." })
    + panel({ id: "quality", title: "Data checks", lead: `${q.checks} checks: ${q.passed} passed, ${q.warnings} warnings, ${q.failed} failed. Every warning was reviewed and has a reason, for example the real sales peak on Black Friday.`, after: table(["What is checked", "Checks", "Passed", "Warnings", "Failed"], q.dimensions.map((r) => [esc(r.dimension), r.checks, r.passed, r.warnings, r.failed])) })
    + panel({ id: "system", title: "The system", lead: health ? `The API is running with ${health.media_inputs} media inputs and ${health.draws.toLocaleString("en-IN")} possible answers. The model learnt from sales until ${day(health.trained_until)}.` : "The API does not answer right now.", after: `<ul class="plain-list"><li>Model: Python, PyMC-Marketing</li><li>API: FastAPI. <a href="${window.AQUAVEIL_API || ""}/docs">Try every endpoint</a></li><li>Dashboard: HTML, CSS and JavaScript, with three.js for the 3D scenes</li><li>Code: <a href="https://github.com/Deepakkaruppasamy/aquaveil-mmm">GitHub</a></li></ul>` });
}
