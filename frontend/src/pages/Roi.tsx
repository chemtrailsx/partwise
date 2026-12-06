import { useEffect, useState } from "react";
import { Calculator } from "lucide-react";
import { api, type Meta } from "../api";
import { inr, inrShort, kg, num, region } from "../ui";

/** Business case with the working shown. Every input is editable; defaults are labelled assumptions. */
export default function Roi() {
  const us = region().currency !== "INR";
  const [stores, setStores] = useState(6);
  const [inv, setInv] = useState(us ? 600000 : 8000000);          // parts inventory value per store
  const [idlePct, setIdlePct] = useState(15);                      // % unsold 12+ months (deck source: 2–40%)
  const [recoverPct, setRecoverPct] = useState(20);                // % of idle stock PartWise sells per year
  const [carryPct, setCarryPct] = useState(20);                    // annual carrying cost of inventory
  const [ros, setRos] = useState(us ? 1000 : 900);                 // repair orders per store per month
  const [altPct, setAltPct] = useState(12);                        // % of ROs with a safe green alternative
  const [uptake, setUptake] = useState(50);                        // % of those where the customer takes it
  const [save, setSave] = useState(us ? 180 : 3500);               // customer saving per green line
  const [uplift, setUplift] = useState(us ? 20 : 300);             // extra dealer margin per green line
  const [co2Per, setCo2Per] = useState(20);
  useEffect(() => { api.get<{ totals: { co2_per_green_part: number } }>("/api/report?days=90").then((r) => r.totals.co2_per_green_part && setCo2Per(r.totals.co2_per_green_part)).catch(() => {}); }, []);
  const [price, setPrice] = useState(region().subscription_per_rooftop_month);

  useEffect(() => { api.get<Meta>("/api/meta").then((m) => setStores(m.rooftops.length)).catch(() => {}); }, []);

  const idle = stores * inv * idlePct / 100;
  const cashFreed = idle * recoverPct / 100;
  const carrySaved = cashFreed * carryPct / 100;
  const greenLines = stores * ros * 12 * altPct / 100 * uptake / 100;
  const custSavings = greenLines * save;
  const marginUplift = greenLines * uplift;
  const co2 = greenLines * co2Per;
  const cost = stores * price * 12;
  const dealerGain = carrySaved + marginUplift;
  const roi = cost ? dealerGain / cost : 0;
  const payback = dealerGain ? (cost / dealerGain) * 12 : 0;

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">Business case, with the working shown</div>
        <h1 className="mt-1 flex items-center gap-2 text-3xl font-extrabold"><Calculator className="text-mint-400" /> ROI calculator</h1>
        <p className="mt-1 text-slate-500">Change any input. Defaults are assumptions to be replaced with a pilot dealer's real numbers; the idle-stock share comes from the range in our deck (2–40% of parts inventory unsold for 12+ months).</p>
      </div>
      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <div className="card grid grid-cols-2 gap-3 p-5">
          <Field label="Stores in the group" v={stores} set={setStores} />
          <Field label={`Parts inventory per store (${region().symbol})`} v={inv} set={setInv} step={10000} />
          <Field label="Inventory unsold 12+ months (%)" v={idlePct} set={setIdlePct} note="deck: 2–40%" />
          <Field label="Idle stock sold via PartWise / yr (%)" v={recoverPct} set={setRecoverPct} note="assumption" />
          <Field label="Inventory carrying cost / yr (%)" v={carryPct} set={setCarryPct} note="assumption" />
          <Field label="Repair orders per store / month" v={ros} set={setRos} step={50} />
          <Field label="ROs with a safe green option (%)" v={altPct} set={setAltPct} note="assumption" />
          <Field label="Customers who take it (%)" v={uptake} set={setUptake} note="see survey + learning" />
          <Field label={`Customer saving per green line (${region().symbol})`} v={save} set={setSave} step={10} />
          <Field label={`Extra dealer margin per green line (${region().symbol})`} v={uplift} set={setUplift} step={10} note="see Dealer view" />
          <Field label="CO₂ avoided per green part (kg)" v={co2Per} set={setCo2Per} step={0.5} note="from the data" />
          <Field label={`PartWise price per store / month (${region().symbol})`} v={price} set={setPrice} step={1} />
        </div>
        <div className="card p-5">
          <Line k="Idle parts stock in the group" f={`${stores} stores × ${inr(inv)} × ${idlePct}%`} v={inrShort(idle)} />
          <Line k="Cash freed from idle stock / yr" f={`idle × ${recoverPct}%`} v={inrShort(cashFreed)} />
          <Line k="Carrying cost saved / yr" f={`cash freed × ${carryPct}%`} v={inrShort(carrySaved)} />
          <Line k="Green part lines / yr" f={`${stores} × ${num(ros)} × 12 × ${altPct}% × ${uptake}%`} v={num(greenLines)} />
          <Line k="Extra dealer margin / yr" f={`green lines × ${inr(uplift)}`} v={inrShort(marginUplift)} />
          <Line k="Customer savings / yr (loyalty)" f={`green lines × ${inr(save)}`} v={inrShort(custSavings)} />
          <Line k="CO₂ avoided / yr" f={`green lines × ${co2Per} kg (average per green part in the data)`} v={kg(co2)} />
          <Line k="PartWise cost / yr (Tekion revenue)" f={`${stores} × ${inr(price)} × 12`} v={inrShort(cost)} />
          <Line big k="Dealer return on PartWise" f="(carrying cost saved + extra margin) ÷ cost" v={`${roi.toFixed(1)}×`} />
          <Line k="Payback" f="cost ÷ dealer gain × 12" v={payback ? `${payback.toFixed(1)} months` : "—"} />
          <div className="mt-3 text-xs text-slate-500">Cash freed is shown separately: it's working capital back in the business, not profit. Customer savings drive retention, which isn't counted in the return.</div>
        </div>
      </div>
    </div>
  );
}

function Field({ label, v, set, step = 1, note }: { label: string; v: number; set: (n: number) => void; step?: number; note?: string }) {
  return (
    <label className="block">
      <div className="mb-1 text-xs text-slate-500">{label}</div>
      <input type="number" step={step} className="input" value={v} onChange={(e) => set(+e.target.value)} />
      {note && <div className="mt-0.5 text-[10px] text-slate-500">{note}</div>}
    </label>
  );
}

function Line({ k, f, v, big }: { k: string; f: string; v: string; big?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-t border-ink-800 py-2">
      <div><div className={big ? "font-bold" : "text-sm"}>{k}</div><div className="font-mono text-[11px] text-slate-500">{f}</div></div>
      <div className={`shrink-0 font-bold ${big ? "text-2xl text-mint-400" : "text-slate-900"}`}>{v}</div>
    </div>
  );
}
