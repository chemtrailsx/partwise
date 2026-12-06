import { useEffect, useState } from "react";
import { Factory, AlertTriangle, PackageSearch } from "lucide-react";
import { api } from "../api";
import { Stat, inrShort, kg } from "../ui";
import { ReliabilityPanel, type Reliability } from "./Warranty";

interface Oem {
  make: string; days: number; dealer_group: string;
  totals: { lines: number; green_parts: number; carmaker_reman: number; carmaker_share_of_green: number; uptake: number;
    co2_avoided_kg: number; customer_savings: number; carmaker_reman_revenue: number; carmaker_reman_retail: number };
  by_store: { store: string; lines: number; green: number; oem: number; green_share: number }[];
  parts: { part: string; green: number; oem: number; in_carmaker_catalogue: boolean }[];
  catalogue_gaps: string[];
  recalls: { id: string; make_model: string; year_from: number; year_to: number; title: string }[];
  reliability: Reliability;
}

/** Carmaker partner portal: what PartWise means for one brand across the dealer group's stores. */
export default function OemPortal() {
  const [d, setD] = useState<Oem | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get<Oem>("/api/oem").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="text-red-600">{err}</div>;
  if (!d) return <div className="text-slate-500">Loading…</div>;
  const t = d.totals;
  const maxGreen = Math.max(1, ...d.parts.map((p) => p.green));

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">Carmaker partner portal · {d.dealer_group}</div>
        <h1 className="mt-1 flex items-center gap-2 text-3xl font-extrabold"><Factory className="text-mint-600" /> {d.make} at your dealers</h1>
        <p className="mt-1 max-w-3xl text-slate-500">Every repair on a {d.make} vehicle where PartWise offered a remanufactured or recycled part, over the last {d.days} days. Use it to grow your own reman programme, close catalogue gaps and track recalls. You only see {d.make} data.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Green parts fitted" value={String(t.green_parts)} sub={`${Math.round(t.uptake * 100)}% uptake when offered`} accent />
        <Stat label="Your reman share" value={`${Math.round(t.carmaker_share_of_green * 100)}%`} sub={`${t.carmaker_reman} of ${t.green_parts} were your reman parts`} />
        <Stat label="Your reman revenue (est.)" value={inrShort(t.carmaker_reman_revenue)} sub={`what dealers paid you: retail ${inrShort(t.carmaker_reman_retail)} minus their margin`} accent />
        <Stat label="CO₂ avoided" value={kg(t.co2_avoided_kg)} sub={`customers saved ${inrShort(t.customer_savings)}`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-1 flex items-center gap-2 font-bold"><PackageSearch size={17} className="text-mint-600" /> Where your customers chose green parts</div>
          <div className="mb-3 text-sm text-slate-500">The bar is green-part demand; the darker part is your own reman. Parts missing from your reman catalogue are flagged.</div>
          <div className="space-y-2">{d.parts.map((p) => (
            <div key={p.part} className="grid grid-cols-[160px_1fr_auto] items-center gap-3 text-sm">
              <span className="truncate">{p.part}</span>
              <div className="relative h-3 overflow-hidden rounded-full bg-ink-800">
                <div className="absolute inset-y-0 left-0 rounded-full bg-malibu-400" style={{ width: `${(p.green / maxGreen) * 100}%` }} />
                <div className="absolute inset-y-0 left-0 rounded-full bg-mint-600" style={{ width: `${(p.oem / maxGreen) * 100}%` }} />
              </div>
              <span className="text-xs">{p.green}{!p.in_carmaker_catalogue && <span className="ml-1 chip bg-amber-100 text-amber-800">GAP</span>}</span>
            </div>
          ))}</div>
        </div>

        <div className="space-y-4">
          <div className="card border-amber-300 p-5">
            <div className="mb-1 font-bold">Catalogue gaps: reman opportunities</div>
            <div className="mb-2 text-sm text-slate-500">Customers took green versions of these parts, but you don't list a remanufactured one. Each is revenue going to other remanufacturers.</div>
            <div className="flex flex-wrap gap-2">{d.catalogue_gaps.length ? d.catalogue_gaps.map((g) => <span key={g} className="chip bg-amber-100 text-amber-800">{g}</span>) : <span className="text-sm text-slate-500">No gaps: your catalogue covers demand.</span>}</div>
          </div>
          <div className="card p-5">
            <div className="mb-2 flex items-center gap-2 font-bold"><AlertTriangle size={16} className="text-violet-600" /> Open recalls caught at repair time</div>
            {d.recalls.length === 0 && <div className="text-sm text-slate-500">No open recall campaigns for {d.make} in this data.</div>}
            {d.recalls.map((r) => (
              <div key={r.id} className="border-t border-ink-800 py-2 text-sm"><b>{r.id}</b> · {r.make_model} {r.year_from}–{r.year_to}: {r.title}</div>
            ))}
            <div className="mt-2 text-xs text-slate-500">PartWise checks every repair order against open recalls and fits the free OEM replacement automatically.</div>
          </div>
          <div className="card p-5">
            <div className="mb-2 font-bold">By dealer store</div>
            <table className="w-full text-sm"><tbody>{d.by_store.map((s) => (
              <tr key={s.store} className="border-t border-ink-800"><td className="py-1.5">{s.store}</td><td className="text-right">{s.lines} lines</td><td className="text-right">{Math.round(s.green_share * 100)}% green</td><td className="text-right">{s.oem} your reman</td></tr>
            ))}</tbody></table>
          </div>
        </div>
      </div>

      <ReliabilityPanel rel={d.reliability} />
      <div className="text-xs text-slate-500">Sample data: the 90-day history is simulated; live repair orders add to it.</div>
    </div>
  );
}
