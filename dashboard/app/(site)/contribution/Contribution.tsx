"use client";
import { LayerChart, RowChart } from "@/components/charts";
import { Loaded } from "@/components/Loaded";
import { Panel, Swatch, Table, useNarrow, Wall } from "@/components/ui";
import { WeekExplorer } from "@/components/WeekExplorer";
import { api } from "@/lib/api";
import { adShare, insights } from "@/lib/insights";
import { colorOf, MEDIA_IDS, nameOf, SYN } from "@/lib/media";
import { cr, day, num, ticksTo } from "@/lib/numbers";

const w = insights.week_parts, highest = Math.max(...w.model);
const season = insights.season_test, seasonOf = (v: string) => season.find((s) => s.version === v)!;
const VERSION = { current: "This model: Indian season in sales and ads", sales_only: "Test: Indian season only in sales", original: "Test: original sales and ads" };
const SHORT = { current: "This model", sales_only: "Only sales moved", original: "Original" };
const without = w.model.map((v, i) => v - MEDIA_IDS.reduce((s, m) => s + w[m][i], 0));

export default function Contribution() {
  const narrow = useNarrow(640);
  return <>
    <Wall title="How much does each channel add?" lead={`Ads add about ${num(adShare, 0)}% of the sales. This is an estimate with a wide range.`} ground="mint" />
    <Panel id="week" title="What made this week's sales?" lead="Drag along the weeks. The model splits every week into its reasons, so ads get only what is left for them." note="₹ crore, best estimates. Season, price, shops and competitors are compared with an average week, so they can be below zero. * and the type of promotion are synthetic data. Diwali and the small festivals follow an assumed Indian season pattern.">
      <WeekExplorer />
    </Panel>
    <Panel id="with" title="Sales with and without ads" lead="The dark part would have come anyway. The coloured layers are what the ads added." note="* synthetic (made-up) data. Sampling is too small to see.">
      <LayerChart label="Weekly sales without ads, and the part added by each media input" x={w.week_start_date} base={{ name: "Would have come anyway", color: "#355a6a", values: without }} layers={MEDIA_IDS.filter((m) => m !== "sampling").map((m) => ({ name: nameOf(m), color: colorOf(m), values: w[m] }))}
        max={highest * 1.12} ticks={ticksTo(highest, (v) => (v ? `₹${v} cr` : "0"), 3)} xName={(i) => `Week of ${day(w.week_start_date[i])}`} fmt={(v) => cr(v, 1)} />
    </Panel>
    <Panel id="media" title="Media and non-media" lead={`With the original sales and ads, media adds ${num(seasonOf("original").media_pct, 0)}% of the sales, not ${num(seasonOf("current").media_pct, 0)}%. The answer depends on how the season is treated.`}
      note="The Indian season of this model is an assumption: the Black Friday peak was moved before Diwali and made smaller, and the ads moved with the sales. The two tests show the result without this change. Non-media is normal demand, trend, season, festivals, offers, price and other factors. Each version was trained again, so small differences from the other pages are normal. In the numbers below, Shopping and Meta are the sales for ₹1, and the error is the forecast error (MAPE) of the last 12 weeks with and without the level correction."
      numbers={<Table head={["Data", "Media, 90% range", "Shopping", "Meta", "Error", "Error without correction"]} rows={season.map((s) => [SHORT[s.version], `${num(s.media_low_pct, 0)} to ${num(s.media_high_pct, 0)}%`, `₹${num(s.shopping_roi, 1)}`, `₹${num(s.meta_roi, 1)}`, `${num(s.test_mape, 1)}%`, `${num(s.test_mape_plain, 1)}%`])} />}>
      <ul className="halves" aria-label="Media and non-media share of sales in three versions">
        {season.map((s) => <li key={s.version}><p>{VERSION[s.version]}</p><div aria-hidden="true"><i style={{ width: `${s.media_pct}%` }} /></div><p className="ends"><span>Non-media {num(s.non_media_pct, 0)}%</span><span>Media {num(s.media_pct, 0)}%</span></p></li>)}
      </ul>
    </Panel>
    <Loaded load={api.channels}>{(media) => {
      const total = media.reduce((s, m) => s + m.sales_cr, 0), sorted = media.toSorted((a, b) => b.sales_cr - a.sales_cr), most = sorted[0].sales_cr;
      return <Panel id="each" title="Sales added by each channel" lead={`${nameOf(media[0].media)} adds the most, because it had the biggest budget and the highest return.`} note={`The 170 weeks the model learnt from. ${SYN} PMax is a campaign type that runs across many channels, so it has its own bar.`}
        numbers={<Table head={["Media input", "Spend", "Sales added", "90% range"]} rows={media.map((m) => [<Swatch key="m" name={nameOf(m.media)} />, cr(m.spend_cr), cr(m.sales_cr), `${num(m.sales_low_90_cr, 0)} to ${num(m.sales_high_90_cr, 0)}`])} />}>
        <RowChart label="Sales added by each media input in ₹ crore" row={40} min={0} max={most * (narrow ? 1.6 : 1.32)} right={[60, 10]} ticks={ticksTo(most, (v) => (v ? `₹${num(v, 0)} cr` : "0"))} fmt={(v) => cr(v, v < 10 ? 1 : 0)}
          rows={sorted.map((m) => ({ name: nameOf(m.media), value: m.sales_cr, color: colorOf(m.media), note: m.sales_cr / total > 0.01 ? `(${num((m.sales_cr / total) * 100, 0)}% of the ad effect)` : "" }))} />
      </Panel>;
    }}</Loaded>
  </>;
}
