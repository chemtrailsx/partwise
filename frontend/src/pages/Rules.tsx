import { useEffect, useState } from "react";
import { Lock, ShieldCheck, Recycle, Scale, Leaf } from "lucide-react";
import { api, can } from "../api";
import { dist } from "../ui";

interface Parsed {
  safety: { new_only_categories: string[] };
  recycled: { min_grade: string; max_transfer_km: number; min_warranty_months: number; require_cheaper: boolean; require_greener: boolean; young_car_years: number };
  scoring: { weights: Record<string, number> };
  green_points: { per_kg_co2: number; reward_threshold: number; reward_name: string };
}
interface RulesResp { version: number; created_at: string; author: string; parsed: Parsed; history: { version: number; created_at: string; author: string; note: string }[] }

const WEIGHT_LABEL: Record<string, string> = { price: "Price", wait: "Wait time", co2: "CO₂", warranty: "Warranty", car_age_fit: "Car-age fit" };
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export default function Rules() {
  return can() ? <RulesView /> : <div className="card p-6 text-slate-700">Only the dealer admin can view the rules.</div>;
}

function RulesView() {
  const [r, setR] = useState<RulesResp | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get<RulesResp>("/api/rules").then(setR).catch((e) => setErr(e.message)); }, []);

  if (err) return <div className="text-red-700">{err}</div>;
  if (!r) return <div className="text-slate-500">Loading…</div>;
  const p = r.parsed;
  const total = Object.values(p.scoring.weights).reduce((a, b) => a + b, 0) || 1;

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">Dealer admin · read only</div>
        <h1 className="mt-1 text-3xl font-extrabold">Rules in force</h1>
        <p className="mt-1 flex items-center gap-1.5 text-slate-500"><Lock size={14} /> Version {r.version}, set by head office. Store staff can't change these.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><ShieldCheck size={17} className="text-mint-300" /> Always a new part</div>
          <p className="mb-3 text-sm text-slate-500">Safety parts are never offered as recycled, and warranty or recall work always uses a genuine part.</p>
          <div className="flex flex-wrap gap-2">
            {p.safety.new_only_categories.map((c) => <span key={c} className="chip bg-malibu-400/20 text-malibu-700">{cap(c)}</span>)}
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><Recycle size={17} className="text-mint-300" /> When a recycled part is offered</div>
          <ul className="space-y-2 text-sm text-slate-700">
            <li>Grade {p.recycled.min_grade} or better</li>
            <li>From a store within {dist(p.recycled.max_transfer_km)}</li>
            <li>At least {p.recycled.min_warranty_months} months of warranty</li>
            {p.recycled.require_cheaper && <li>Only if cheaper than the new part</li>}
            {p.recycled.require_greener && <li>Only if lower in CO₂ than the new part</li>}
            <li>Cars under {p.recycled.young_car_years} years old always get a new part</li>
          </ul>
        </div>

        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><Scale size={17} className="text-mint-300" /> What matters when comparing</div>
          <div className="space-y-2.5">
            {Object.entries(p.scoring.weights).map(([k, v]) => (
              <div key={k}>
                <div className="flex justify-between text-sm"><span>{WEIGHT_LABEL[k] ?? cap(k)}</span><span className="font-semibold">{Math.round((v / total) * 100)}%</span></div>
                <div className="mt-1 h-2 rounded-full bg-ink-800"><div className="h-full rounded-full bg-mint-500" style={{ width: `${(v / total) * 100}%` }} /></div>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><Leaf size={17} className="text-mint-300" /> Green points</div>
          <ul className="space-y-2 text-sm text-slate-700">
            <li>{p.green_points.per_kg_co2} points for every kg of CO₂ saved</li>
            <li>Reward at {p.green_points.reward_threshold} points: {p.green_points.reward_name}</li>
          </ul>
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-2 font-bold">Version history</div>
        <div className="divide-y divide-ink-700 text-sm">
          {r.history.map((h) => (
            <div key={h.version} className="flex flex-wrap justify-between gap-2 py-2">
              <span><span className="font-semibold">Version {h.version}</span> <span className="text-slate-500">· {h.note || "No note"}</span></span>
              <span className="text-xs text-slate-500">{h.author} · {h.created_at.slice(0, 10)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
