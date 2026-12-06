import { useEffect, useState } from "react";
import Co2Sources from "../components/Co2Sources";
import { Printer, Download, Leaf } from "lucide-react";
import { api } from "../api";
import { inr, inrShort, kg, num } from "../ui";

interface Group { name: string; co2: number; parts: number; savings: number; lines: number }
interface Rep {
  dealer_group: string; prepared_for: string; period: { from: string; to: string; days: number }; generated_at: string; rules_version: number;
  totals: { co2_avoided_kg: number; co2_avoided_low: number; co2_avoided_high: number; co2_per_green_part: number; parts_reused: number; remanufactured: number; recycled: number; lines_analyzed: number; uptake: number;
    customer_savings_inr: number; idle_stock_recovered_inr: number; safety_lines_new_only: number };
  by_rooftop: Group[]; by_category: Group[]; by_make: Group[]; by_source: Record<string, number>;
  monthly_co2: { month: string; co2: number }[]; makes: string[];
  methodology: { remanufactured_factor: number; recycled_factor: number; transport_kg_per_km: number; oem_logistics_kg: number };
  reporting: string; co2_range: { remanufactured: [number, number]; recycled: [number, number] };
}

const SOURCE: Record<string, string> = { store: "Sister stores (own network)", supplier: "Marketplace suppliers", oem: "Carmaker exchange programmes" };

export default function Report() {
  const [r, setR] = useState<Rep | null>(null);
  const [days, setDays] = useState(90);
  const [make, setMake] = useState("");
  useEffect(() => { api.get<Rep>(`/api/report?days=${days}${make ? `&make=${encodeURIComponent(make)}` : ""}`).then(setR); }, [days, make]);
  if (!r) return <div className="text-slate-500">Loading…</div>;
  const T = r.totals;
  const max = Math.max(1, ...r.monthly_co2.map((m) => m.co2));

  function csv() {
    const rows = [["section", "name", "co2_avoided_kg", "parts_reused", "customer_savings_inr", "lines"],
      ...r!.by_rooftop.map((g) => ["rooftop", g.name, g.co2, g.parts, g.savings, g.lines]),
      ...r!.by_category.map((g) => ["category", g.name, g.co2, g.parts, g.savings, g.lines]),
      ...r!.by_make.map((g) => ["make", g.name, g.co2, g.parts, g.savings, g.lines])];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([rows.map((x) => x.join(",")).join("\n")], { type: "text/csv" }));
    a.download = `partwise-esg-${r!.period.to}${make ? "-" + make : ""}.csv`;
    a.click();
  }

  return (
    <div className="fade-in space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3 print:hidden">
        <div>
          <div className="label">For dealer groups and carmaker partners</div>
          <h1 className="mt-1 text-3xl font-extrabold">ESG report</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <select className="input w-auto" value={days} onChange={(e) => setDays(+e.target.value)}>
            <option value={30}>Last 30 days</option><option value={90}>Last 90 days (quarter)</option><option value={365}>Last 12 months</option>
          </select>
          <select className="input w-auto" value={make} onChange={(e) => setMake(e.target.value)}>
            <option value="">Whole dealer group</option>
            {r.makes.map((m) => <option key={m} value={m}>Carmaker partner: {m}</option>)}
          </select>
          <button onClick={csv} className="btn-ghost"><Download size={15} /> CSV</button>
          <button onClick={() => window.print()} className="btn-primary"><Printer size={15} /> Save as PDF</button>
        </div>
      </div>

      {/* The printable report */}
      <div className="rounded-2xl bg-white p-8 text-slate-900 shadow-xl print:rounded-none print:p-0 print:shadow-none">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-[#17784f]"><Leaf size={16} /> PartWise circularity & CO₂ report</div>
            <div className="mt-1 text-2xl font-extrabold">{r.prepared_for}</div>
            <div className="text-sm text-slate-500">Period {r.period.from} to {r.period.to} ({r.period.days} days) · Generated {r.generated_at.replace("T", " ")} · Rules v{r.rules_version}</div>
          </div>
          <div className="text-right text-xs text-slate-500">Data source: Tekion ARC repair orders<br />via PartWise decision log</div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
          <K label="CO₂ avoided (estimate)" value={kg(T.co2_avoided_kg)} sub={`range ${kg(T.co2_avoided_low)}–${kg(T.co2_avoided_high)}`} />
          <K label="Parts reused" value={num(T.parts_reused)} sub={`${T.remanufactured} remanufactured · ${T.recycled} recycled`} />
          <K label="Reuse rate" value={`${Math.round(T.uptake * 100)}%`} sub="when a safe used part existed" />
          <K label="Customer savings" value={inrShort(T.customer_savings_inr)} />
          <K label="Idle stock recovered" value={inrShort(T.idle_stock_recovered_inr)} sub="12+ months unsold" />
          <K label="Part lines assessed" value={num(T.lines_analyzed)} />
          <K label="Safety lines kept new" value={String(T.safety_lines_new_only)} sub="brakes, steering, airbags…" />
          <K label="Sourcing" value={`${Object.values(r.by_source).reduce((a, b) => a + b, 0)} parts`} sub={Object.entries(r.by_source).map(([k, v]) => `${v} ${k}`).join(" · ")} />
        </div>

        <h3 className="mt-6 text-sm font-bold uppercase tracking-wider text-slate-500">CO₂e avoided by month (kg)</h3>
        <div className="mt-2 flex h-28 items-end gap-2">
          {r.monthly_co2.map((m) => (
            <div key={m.month} className="flex flex-1 flex-col items-center gap-1">
              <div className="text-[10px] text-slate-500">{Math.round(m.co2)}</div>
              <div className="w-full rounded-t bg-[#3ecf8e]" style={{ height: `${(m.co2 / max) * 80}px` }} />
              <div className="text-[10px] text-slate-500">{m.month}</div>
            </div>
          ))}
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <Table title="By store" rows={r.by_rooftop} />
          <Table title="By part category" rows={r.by_category} />
          {!make && <Table title="By vehicle make (for carmaker partners)" rows={r.by_make} />}
          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500">Where reused parts came from</h3>
            <table className="mt-2 w-full text-sm">
              <tbody>{Object.entries(r.by_source).map(([k, v]) => (
                <tr key={k} className="border-t border-slate-100"><td className="py-1.5">{SOURCE[k] ?? k}</td><td className="text-right font-semibold">{v}</td></tr>
              ))}</tbody>
            </table>
          </div>
        </div>

        <div className="mt-6 rounded-xl bg-slate-50 p-4 text-xs leading-relaxed text-slate-600">
          <div className="mb-1 font-bold text-slate-800">Methodology</div>
          CO₂e avoided = CO₂e of making, shipping and disposing of the new part minus that of the part fitted. New-part figures are the VRA 2024
          per-part values (UK, Ecoinvent); parts without a published figure are marked as estimates. Remanufactured parts use the part's own BORG
          Automotive LCA ratio where one exists (e.g. alternator 18.5% of new), otherwise BORG's 8-group average of {Math.round(r.methodology.remanufactured_factor * 100)}%;
          tested recycled parts are counted at {Math.round(r.methodology.recycled_factor * 100)}% as a cautious allowance. Store-to-store transport adds {r.methodology.transport_kg_per_km} kg/km and
          factory orders {r.methodology.oem_logistics_kg} kg of freight. Customer-added parts are estimated from price.
          Figures are decision-level estimates for internal and partner reporting. They can support circular-economy and resource-efficiency disclosures
          ({r.reporting}), and should be reviewed by the reporting entity before external publication.
          <table className="mt-3 w-full text-[11px]">
            <thead className="text-left text-slate-500"><tr><th className="py-1">Factor</th><th>Central value</th><th>Range used</th><th>Basis</th></tr></thead>
            <tbody>
              <tr className="border-t border-slate-200"><td className="py-1">Remanufactured vs new</td><td>part LCA, else {Math.round(r.methodology.remanufactured_factor * 100)}%</td>
                <td>{Math.round(r.co2_range.remanufactured[0] * 100)}–{Math.round(r.co2_range.remanufactured[1] * 100)}%</td>
                <td>BORG Automotive LCAs, 8 part groups (Linköping University, ISO 14040/44); the range is the spread across those 8 studies</td></tr>
              <tr className="border-t border-slate-200"><td className="py-1">Tested recycled vs new</td><td>{Math.round(r.methodology.recycled_factor * 100)}%</td>
                <td>{Math.round(r.co2_range.recycled[0] * 100)}–{Math.round(r.co2_range.recycled[1] * 100)}%</td>
                <td>Assumption: VRA 2024 found part removal insignificant; 8% kept back for testing and handling</td></tr>
              <tr className="border-t border-slate-200"><td className="py-1">Transport</td><td>{r.methodology.transport_kg_per_km} kg/km</td><td>—</td><td>Assumption for a light commercial shuttle</td></tr>
            </tbody>
          </table>
          <div className="mt-3 border-t border-slate-200 pt-3"><Co2Sources compact /></div>
        </div>
        <div className="mt-3 text-[10px] text-slate-500">Prototype data: includes a simulated 90-day pilot alongside live decisions.</div>
      </div>
    </div>
  );
}

function K({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</div>
      <div className="mt-0.5 text-xl font-extrabold text-slate-900">{value}</div>
      {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

function Table({ title, rows }: { title: string; rows: Group[] }) {
  return (
    <div>
      <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500">{title}</h3>
      <table className="mt-2 w-full text-sm">
        <thead className="text-left text-[11px] uppercase text-slate-500"><tr><th className="py-1">Name</th><th className="text-right">CO₂e kg</th><th className="text-right">Parts</th><th className="text-right">Saved</th></tr></thead>
        <tbody>{rows.map((g) => (
          <tr key={g.name} className="border-t border-slate-100"><td className="py-1.5">{g.name}</td><td className="text-right font-semibold">{g.co2.toLocaleString("en-IN")}</td><td className="text-right">{g.parts}</td><td className="text-right">{inr(g.savings)}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}
