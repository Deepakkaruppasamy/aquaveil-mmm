// The case study as one story: the bottles stay on the screen while the text moves, and their meaning changes with it.
import { $, $$, api, colorOf, cr, insights, nameOf, num, signed, swing } from "../lib.js";
import { shelf } from "../bottles.js";
import { hundred } from "../parts.js";

export async function show(root, { done, alive }) {
  root.innerHTML = `<section class="story" style="--ground:var(--water)"><div class="beats"><article class="beat first"><h1>Pour the ad budget where it sells more</h1>
      <p class="lead">Aquaveil sells detergents, dishwash and cleaners across India. Every year it copies last year's ad split. This project finds a better one.</p>
      <div class="caps"><a class="cap big" href="#planner">Plan next year</a><a class="cap big plain" href="#summary">See the answers</a></div></article></div>
      <div class="pin"><div class="hero-stage"></div><p class="caption"></p></div></section>`;
  const [plan, model, channels, d] = await Promise.all([api("/plan", {}), api("/model"), api("/channels"), insights()]);
  if (!alive()) return;
  const phone = innerWidth < 900, media = plan.media.filter((m) => !phone || !m.synthetic), by = (list, key) => media.map((m) => list.find((x) => x.media === m.media)[key]);
  const t = plan.totals, g = t.gain_cr, sales = d.week_parts.model.reduce((a, b) => a + b, 0), claim = Object.fromEntries(d.agency_claims.map((c) => [c.name, c.claimed_share_of_sales_pct])), claimed = d.agency_claims.filter((c) => !c.name.startsWith("PMax")).reduce((s, c) => s + c.claimed_share_of_sales_pct, 0);
  const check = (s) => d.model_checks.find((c) => c.criterion.includes(s)), share = check("plausible").detail.match(/\(90%: ([\d.]+)–([\d.]+)%/), lift = check("lift test").detail.match(/model ([\d.]+).*lift test ([\d.]+)/), roi = Object.fromEntries(channels.media.map((m) => [m.media, m]));
  const money = { max: 50, step: 10, ...(phone && { write: (v) => `₹${num(v, v < 9.95 ? 1 : 0)}` }) }, percent = { max: 25, step: 5, write: (v) => `${num(v, 1)}%` }, now = by(plan.media, "current_spend_cr"), best = by(plan.media, "plan_spend_cr");
  const more = (dir) => { const n = plan.media.filter((m) => !m.synthetic && Math.sign(m.plan_spend_cr - m.current_spend_cr) === dir).toSorted((a, b) => b.plan_spend_cr - a.plan_spend_cr).map((m) => nameOf(m.media)); return n.length > 1 ? `${n.slice(0, -1).join(", ")} and ${n.at(-1)}` : n[0]; };
  const BEATS = [
    { ground: "water", caption: `Ad spend of the last 52 weeks${phone ? ", ₹ crore" : ""}`, set: (s) => s.show(now, money) },
    { ground: "petal", caption: "Share of all sales that each channel claims", h: `Every channel counts for itself`, p: `Each channel compares its busy weeks with its quiet weeks and takes all the difference, even when the whole business was growing. Together they claim <strong>${num(claimed, 0)}%</strong> of all sales. PMax is a campaign type, not a channel, so it is not counted here.`, set: (s) => s.show(media.map((m) => (m.media === "google_pmax" ? null : claim[nameOf(m.media)])), percent) },
    { ground: "mint", caption: "Share of all sales that ads added (model estimate)", h: "Measured together, the credit moves", p: `The model looks at all channels at once, next to price, promotions, shops, season, festivals and competitors. Ads added about <strong>${num(+check("plausible").detail.match(/^[\d.]+/)[0], 0)}%</strong> of the sales (90%: ${num(+share[1], 0)}–${num(+share[2], 0)}%).`, link: ["#contribution", "See what each channel adds"], set: (s) => s.show(by(channels.media, "sales_cr").map((v) => (v / sales) * 100), percent) },
    { ground: "lavender", caption: "Sales for each ₹1 of ads", h: "Not every rupee works the same", p: `₹1 on ${nameOf("google_shopping")} brings about ₹${num(roi.google_shopping.roi, 1)} of sales, and ₹1 on ${nameOf("meta_instagram")} about ₹${num(roi.meta_instagram.roi, 1)}. These are best estimates with wide ranges, and the planner uses the full range.`, link: ["#returns", "See the return of each channel"], set: (s) => s.show(by(channels.media, "roi"), { max: 10, step: 2, write: (v) => `₹${num(v, 1)}` }) },
    { ground: "water", caption: `Recommended split for next year${phone ? ", ₹ crore" : ""}`, h: "So pour it again", p: `The same ${cr(t.budget_cr)}, split better, should sell about <strong>${cr(g.mean, 0)}</strong> more. ${more(1)} get more. ${more(-1)} get less.`, link: ["#planner", "Plan next year"], set: (s) => { s.show(now, money); clearTimeout(later); later = setTimeout(() => s.set(best), 1100); } },
  ];
  let later = 0, here = 0;
  $(".beats", root).insertAdjacentHTML("beforeend", BEATS.slice(1).map((b) => `<article class="beat"><h2>${b.h}</h2><p>${b.p}</p>${b.link ? `<a class="cap" href="${b.link[0]}">${b.link[1]}</a>` : ""}</article>`).join(""));
  $(".story", root).insertAdjacentHTML("afterbegin", `<div class="pipe" aria-hidden="true"><i></i>${BEATS.map(() => "<b></b>").join("")}</div>`);
  const s = shelf($(".hero-stage", root), media.map((m, i) => ({ name: nameOf(m.media), color: colorOf(m.media), synthetic: m.synthetic, value: now[i] })), { ...money, rows: phone ? 1 : 2 });
  done(s.stop); done(() => clearTimeout(later));
  const story = $(".story", root), beats = $$(".beat", root), caption = $(".caption", root), dots = $$(".pipe b", root), write = (b) => { caption.innerHTML = `${b.caption}${phone ? "" : '<span class="tag stripes">Striped = synthetic data</span>'}`; };
  write(BEATS[0]); dots[0].classList.add("on");
  const go = (i) => { if (i === here) return; here = i; clearTimeout(later); story.style.setProperty("--ground", `var(--${BEATS[i].ground})`); write(BEATS[i]); BEATS[i].set(s); dots.forEach((x, k) => x.classList.toggle("on", k <= i)); beats.forEach((x, k) => x.classList.toggle("now", k === i)); };
  const scroll = () => {
    const line = innerHeight * (phone ? 0.78 : 0.55); let i = 0;
    beats.forEach((b, k) => { if (b.getBoundingClientRect().top < line) i = k; });
    const r = story.getBoundingClientRect(); story.style.setProperty("--done", Math.min(1, Math.max(0, -r.top / (r.height - innerHeight))).toFixed(3));
    go(i);
  };
  beats[0].classList.add("now"); addEventListener("scroll", scroll, { passive: true }); done(() => removeEventListener("scroll", scroll)); scroll();

  const rhat = check("R-hat").detail.match(/[\d.]+/)[0], better = t.gain_100_cr.filter((x) => x > 0).length;
  root.insertAdjacentHTML("beforeend", `
    <section class="band" style="--ground:#fff"><div class="hundred-head"><h2>In ${better} of 100 possible results, it sells more</h2><p>The model does not give one number. It gives thousands of possible answers that fit the data. Here are 100 of them for the recommended split, compared with the current split at the same budget. The middle is about ${signed(g.mean)} crore, and it can go from ${signed(g.low_90)} to ${signed(g.high_90)} crore.</p></div><div id="h100"></div></section>
    <section class="band" style="--ground:var(--pale)"><h2>Can a marketing head trust it?</h2><p class="under">The four goals of the case study, hung out to dry. All four are met.</p>
      <div class="lines">
        <div class="pegged" style="--ground2:var(--mint)"><span>Forecast error, last 12 weeks</span><b>${num(model.test_mape_pct)}%</b><p>Goal: 10% or less, on weeks the model had never seen.</p></div>
        <div class="pegged" style="--ground2:#fff"><span>Convergence (R-hat)</span><b>${rhat}</b><p>Goal: 1.01 or less. All chains of the model reached the same answer.</p></div>
        <div class="pegged" style="--ground2:var(--petal)"><span>Meta sales for ₹1</span><b>₹${num(+lift[1], 2)}</b><p>Goal: agree with the lift test, which measured ₹${num(+lift[2], 2)}.</p></div>
        <div class="pegged" style="--ground2:var(--lavender)"><span>Plan against today</span><b>${signed(g.mean)} crore</b><p>Goal: show the extra sales at the same budget, with a range: ${signed(g.low_90)} to ${signed(g.high_90)}.</p></div>
      </div><p style="margin-top:44px"><a class="cap" href="#proof">See every test</a></p></section>
    <section class="band" style="--ground:#fff"><h2>How the parts connect</h2><ol class="flow">
      <li><h3>Data</h3><p>12 tables, one row for each of ${d.facts.weeks} weeks. ${d.quality.checks} checks, ${d.quality.failed} failed.</p></li><li><h3>Features</h3><p>19 inputs besides ads: trend, season, festivals, price, shops and competitors.</p></li>
      <li><h3>Model</h3><p>A Bayesian media mix model in PyMC-Marketing with 9 media inputs.</p></li><li><h3>API</h3><p>FastAPI gives the results and makes a plan in under a second.</p></li><li><h3>Dashboard</h3><p>This site asks the API and draws the answers.</p></li></ol><p style="margin-top:36px"><a class="cap" href="#architecture">See the architecture</a></p></section>
    <footer class="foot on-ink"><div><p>Aquaveil is a fictional brand. The sales and online ad data come from the public Conjura MMM dataset (CC BY 4.0), with the season adjusted to India. TV, Outdoor and Sampling are synthetic.</p><a class="cap" href="#summary">Open dashboard</a></div></footer>`);
  $$(".pegged", root).forEach(swing);
  hundred($("#h100"), t.gain_100_cr);
}
