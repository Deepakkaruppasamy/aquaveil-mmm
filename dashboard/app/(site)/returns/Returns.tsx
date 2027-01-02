"use client";
import { RangeChart } from "@/components/charts";
import { Loaded } from "@/components/Loaded";
import { Panel, Swatch, Table, Wall } from "@/components/ui";
import { api } from "@/lib/api";
import { lift } from "@/lib/insights";
import { COLOR, colorOf, CREATED, nameOf } from "@/lib/media";
import { cr, num, ticksTo } from "@/lib/numbers";

const load = () => Promise.all([api.channels(), api.google()]).then((l) => l.map((m) => m.toSorted((a, b) => b.roi - a.roi)));

export default function Returns() {
  return <Loaded load={load}>{([media, google]) => {
    const best = nameOf(media[0].media), high = Math.max(...media.map((m) => m.roi_high_90));
    return <>
      <Wall title="What does ₹1 of ads bring back?" lead={`The best estimate is highest for ${best}: about ₹${num(media[0].roi, 1)} of sales for each ₹1.`} ground="lavender" />
      <Panel id="roi" title="Return on ad spend (ROI)" lead="The dot is the best estimate. The bar shows where the true value is with 90% probability. The bars are wide."
        note={`Google Ads = Shopping ads, Search ads and the PMax campaign together. Below ₹1, the ads bring back less in sales than they cost. Sales are net sales, not profit. ${CREATED}`}
        numbers={<Table head={["Media input", "Spend", "Sales added", "ROI", "90% range"]} rows={media.map((m) => [<Swatch key="m" name={nameOf(m.media)} />, cr(m.spend_cr), cr(m.sales_cr), num(m.roi, 2), `${num(m.roi_low_90, 2)} to ${num(m.roi_high_90, 2)}`])} />}>
        <RangeChart label="Sales for each ₹1 of ads with 90% ranges" max={high * 1.04} ticks={ticksTo(high, (v) => `₹${v}`)} line={{ at: 1, text: "₹1 back for ₹1" }} fmt={(v) => `₹${num(v, 2)}`} rows={media.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), mid: m.roi, low: m.roi_low_90, high: m.roi_high_90 }))} />
      </Panel>
      <Panel id="google" title="Inside Google Ads" lead={`${nameOf(google[0].media)} bring the most: about ₹${num(google[0].roi, 1)} for each ₹1. The PMax campaign brings about ₹${num(google.find((m) => m.media === "google_pmax")!.roi, 1)}.`}
        note={`A return of ₹${num(google[0].roi, 0)} is high. Brands may spend more on ${nameOf(google[0].media)} when demand is already high, so test it before you act on it. Its size also depends on our starting assumptions.`}
        numbers={<Table head={["Ad type", "Spend", "Sales added", "ROI", "90% range"]} rows={google.map((m) => [nameOf(m.media), cr(m.spend_cr), cr(m.sales_cr), num(m.roi, 2), `${num(m.roi_low_90, 2)} to ${num(m.roi_high_90, 2)}`])} />}>
        <RangeChart label="Sales for each ₹1 inside Google Ads with 90% ranges" max={Math.max(...google.map((m) => m.roi_high_90)) * 1.04} ticks={ticksTo(Math.max(...google.map((m) => m.roi_high_90)), (v) => `₹${v}`)} line={{ at: 1, text: "₹1 back for ₹1" }} fmt={(v) => `₹${num(v, 2)}`} rows={google.map((m) => ({ name: nameOf(m.media), color: colorOf(m.media), mid: m.roi, low: m.roi_low_90, high: m.roi_high_90 }))} />
      </Panel>
      <Panel id="lift" title="Does it agree with a real test?" lead={`One of the brands switched its Meta ads on in the US and changed nothing in the UK. The difference measured ₹${num(lift.test.mid, 2)} of sales for each ₹1. The model says ₹${num(lift.model.mid, 2)}.`}
        note="Meta = Facebook and Instagram together. The test helped to set the model, so this shows that they fit together. It is not an independent proof. The test itself is not very exact: its range starts below zero.">
        <RangeChart label="Meta return: model and lift test" min={-2} max={6} row={62} ticks={[[-1, "−₹1", true], [0, "₹0"], [2, "₹2"], [4, "₹4"]]} fmt={(v) => (v < 0 ? `−₹${num(-v, 2)}` : `₹${num(v, 2)}`)} rows={[{ name: "Model", color: COLOR.Facebook, ...lift.model }, { name: "Lift test", color: "#07364a", ...lift.test }]} />
      </Panel>
    </>;
  }}</Loaded>;
}
