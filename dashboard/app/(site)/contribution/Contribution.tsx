"use client";
import { LayerChart, RowChart } from "@/components/charts";
import { Loaded } from "@/components/Loaded";
import { Panel, Swatch, Table, useNarrow, Wall, withGoogle } from "@/components/ui";
import { WeekExplorer } from "@/components/WeekExplorer";
import { api } from "@/lib/api";
import { adShare, insights, weekParts } from "@/lib/insights";
import { CHANNEL_IDS, colorOf, CREATED, nameOf } from "@/lib/media";
import { cr, day, num, ticksTo } from "@/lib/numbers";

const w = weekParts, highest = Math.max(...w.model);
const season = insights.season_test, seasonOf = (v: string) => season.find((s) => s.version === v)!;
const VERSION = { current: "This model: Indian season in sales and ads", sales_only: "Test: Indian season only in sales", original: "Test: original sales and ads" };
const SHORT = { current: "This model", sales_only: "Only sales moved", original: "Original" };
const without = w.model.map((v, i) => v - CHANNEL_IDS.reduce((s, m) => s + w[m][i], 0));

const load = () => Promise.all([api.channels(), api.google()]);

export default function Contribution() {
  const narrow = useNarrow(640);
  return <>
    <Wall title="How much does each channel add?" lead={`Ads add about ${num(adShare, 0)}% of the sales. This is an estimate with a wide range.`} ground="mint" />
    <Panel id="week" title="What made this week's sales?" lead="This chart shows why sales were high or low in the week you choose. All parts add up to the sales calculated by the model." note="₹ crore, best estimates. The month effect and the offers are compared with an average week, so they can be below zero. Normal sales includes shops, stock and competitors. A festival and its offer fall in the same week, so read these two bars together. The model has already seen these weeks, so this is not a forecast. The forecast test is on the page Can we trust it? The size of the festival season and the offers are assumptions.">
      <WeekExplorer />
    </Panel>
    <Panel id="with" title="Sales with and without ads" lead="The dark part would have come anyway. The coloured layers are what the ads added." note={`Sampling is too small to see. ${CREATED}`}>
      <LayerChart label="Weekly sales without ads, and the part added by each media input" x={w.week_start_date} base={{ name: "Would have come anyway", color: "#355a6a", values: without }} layers={CHANNEL_IDS.filter((m) => m !== "sampling").map((m) => ({ name: nameOf(m), color: colorOf(m), values: w[m] }))}
        max={highest * 1.12} ticks={ticksTo(highest, (v) => (v ? `₹${v} cr` : "0"), 3)} xName={(i) => `Week of ${day(w.week_start_date[i])}`} fmt={(v) => cr(v, 1)} />
    </Panel>
    <Panel id="media" title="Media and non-media" lead={`With the original sales and ads, media adds ${num(seasonOf("original").media_pct, 0)}% of the sales, not ${num(seasonOf("current").media_pct, 0)}%. The answer depends on how the season is treated.`}
      note="The Indian season of this model is an assumption: the Black Friday peak was moved to Diwali week and made smaller, and the ads moved with the sales. The two tests show the result without this change. Non-media is normal demand, trend, season, festivals, offers, price and other factors. Each version was trained again, so small differences from the other pages are normal. In the numbers below, Shopping ads and Meta are the sales for ₹1, and the error is the forecast error (MAPE) of the last 12 weeks with and without the level correction."
      numbers={<Table head={["Data", "Media, 90% range", "Shopping ads", "Meta", "Error", "Error without correction"]} rows={season.map((s) => [SHORT[s.version], `${num(s.media_low_pct, 0)} to ${num(s.media_high_pct, 0)}%`, `₹${num(s.shopping_roi, 1)}`, `₹${num(s.meta_roi, 1)}`, `${num(s.test_mape, 1)}%`, `${num(s.test_mape_plain, 1)}%`])} />}>
      <ul className="halves" aria-label="Media and non-media share of sales in three versions">
        {season.map((s) => <li key={s.version}><p>{VERSION[s.version]}</p><div aria-hidden="true"><i style={{ width: `${s.media_pct}%` }} /></div><p className="ends"><span>Non-media {num(s.non_media_pct, 0)}%</span><span>Media {num(s.media_pct, 0)}%</span></p></li>)}
      </ul>
    </Panel>
    <Loaded load={load}>{([media, google]) => {
      const total = media.reduce((s, m) => s + m.sales_cr, 0), sorted = media.toSorted((a, b) => b.sales_cr - a.sales_cr), most = sorted[0].sales_cr;
      return <Panel id="each" title="Sales added by each channel" lead={`${nameOf(sorted[0].media)} adds the most, because it had the biggest budget and the highest return.`} note={`The 170 weeks the model learnt from. Google Ads = Shopping ads, Search ads and the PMax campaign together. ${CREATED}`}
        numbers={<Table head={["Media input", "Spend", "Sales added", "90% range"]} rows={withGoogle(media, google).map((m) => [<Swatch key="m" name={nameOf(m.media)} />, cr(m.spend_cr), cr(m.sales_cr), `${num(m.sales_low_90_cr, 0)} to ${num(m.sales_high_90_cr, 0)}`])} />}>
        <RowChart label="Sales added by each media input in ₹ crore" row={40} min={0} max={most * (narrow ? 1.6 : 1.32)} right={[60, 10]} ticks={ticksTo(most, (v) => (v ? `₹${num(v, 0)} cr` : "0"))} fmt={(v) => cr(v, v < 10 ? 1 : 0)}
          rows={sorted.map((m) => ({ name: nameOf(m.media), value: m.sales_cr, color: colorOf(m.media), note: m.sales_cr / total > 0.01 ? `(${num((m.sales_cr / total) * 100, 0)}% of the ad effect)` : "" }))} />
      </Panel>;
    }}</Loaded>
  </>;
}
