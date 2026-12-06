import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { api } from "../api";

interface Row {
  id: string; name: string; category: string; safety_critical: boolean; new_co2_kg: number;
  new_source: string; source_item: string; note: string; reman_factor: number; reman_source: string; reman_detail: string;
}
interface Src { label: string; title: string; url: string | null }
interface Data {
  parts: Row[]; sources: Record<string, Src>; published: number; total: number;
  remanufactured_factor: number; remanufactured_range: number[]; recycled_factor: number; recycled_range: number[];
  price_estimate_kg_per_unit: number;
}

const pct = (f: number) => `${Math.round(f * 1000) / 10}%`;

/** Every part's CO2 figure, and exactly where it comes from. */
export default function Co2Sources({ compact = false }: { compact?: boolean }) {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get<Data>("/api/co2/sources").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="text-sm text-red-600">{err}</div>;
  if (!d) return <div className="text-sm text-slate-500">Loading sources…</div>;
  const s = d.sources;
  return (
    <div className={compact ? "text-[11px]" : "text-sm"}>
      <div className={`mb-2 ${compact ? "" : "text-slate-500"}`}>
        {d.published} of {d.total} parts use a published figure; the rest are marked <span className="chip bg-amber-100 text-amber-800">estimate</span>.
        Remanufactured parts use the part's own LCA ratio where one exists, otherwise BORG's average of {pct(d.remanufactured_factor)} of new
        (range {pct(d.remanufactured_range[0])}–{pct(d.remanufactured_range[1])}).
      </div>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="text-left text-xs uppercase tracking-wider text-slate-500">
            <tr><th className="py-1.5 pr-3">Part</th><th className="pr-3 text-right">New part, kg CO₂e</th><th className="pr-3">Source</th><th className="pr-3 text-right">Reman vs new</th><th>Reman source</th></tr>
          </thead>
          <tbody>{d.parts.map((p) => (
            <tr key={p.id} className="border-t border-ink-800 align-top">
              <td className="py-1.5 pr-3 font-semibold">{p.name}{p.safety_critical && <span className="ml-1 text-xs font-normal text-slate-500">(safety: new only)</span>}</td>
              <td className="pr-3 text-right tabular-nums">{p.new_co2_kg}</td>
              <td className="pr-3">
                {p.new_source === "EST"
                  ? <span className="chip bg-amber-100 text-amber-800">estimate</span>
                  : <span>{s[p.new_source]?.label}{p.source_item && <span className="text-slate-500">: “{p.source_item}”</span>}</span>}
                {p.note && <div className="text-xs text-slate-500">{p.note}</div>}
              </td>
              <td className="pr-3 text-right tabular-nums">{p.safety_critical ? "—" : pct(p.reman_factor)}</td>
              <td>{p.safety_critical ? "—" : p.reman_source === "BORG"
                ? <span>BORG LCA <span className="text-slate-500">{p.reman_detail}</span></span>
                : <span className="text-slate-500">BORG 8-group average</span>}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <div className="mt-3 space-y-1 text-xs text-slate-500">
        {Object.entries(s).filter(([, v]) => v.url).map(([k, v]) => (
          <div key={k}><b className="text-slate-700">{v.label}:</b> {v.title}{" "}
            <a href={v.url!} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-mint-600 hover:underline">source <ExternalLink size={11} /></a></div>
        ))}
        <div><b className="text-slate-700">Parts added by an advisor:</b> estimated from price, at the median CO₂ per unit of price of the published parts ({d.price_estimate_kg_per_unit} kg per unit).</div>
        <div>The new-part figures are UK averages for a typical car; the dealer's own carmaker or supplier LCA data should replace them when available.</div>
      </div>
    </div>
  );
}
