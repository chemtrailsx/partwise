import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ShieldCheck, RotateCcw, Search } from "lucide-react";
import { api } from "../api";
import { inr, Spinner } from "../ui";

export interface CondBlock { fitted: number; claims: number; rate: number | null; real_claims: number; no_fault: number }
export interface Reliability {
  days: number; make: string | null; by_condition: Record<"new" | "remanufactured" | "recycled", CondBlock>;
  green_by_category: { category: string; fitted: number; claims: number; rate: number | null }[];
  simulated_claims: number; real_claims: number;
}
interface Fitted { id: number; ro_id: string; part_name: string; chosen_condition: string; source_kind: string | null; created_at: string }
interface Claim { id: number; ro_id: string; part_name: string; condition: string; reason: string; resolution: string; cost: number; claimed_at: string; logged_by: string; simulated: number }

const LABEL: Record<string, string> = { new: "New", remanufactured: "Remanufactured", recycled: "Tested recycled" };
const BAR: Record<string, string> = { new: "bg-slate-400", remanufactured: "bg-mint-500", recycled: "bg-malibu-400" };
const pct = (r: number | null) => (r === null ? "—" : `${(r * 100).toFixed(1)}%`);

/** Compare comeback rates of new vs remanufactured vs recycled parts. Shared with the carmaker portal. */
export function ReliabilityPanel({ rel }: { rel: Reliability }) {
  const max = Math.max(0.01, ...Object.values(rel.by_condition).map((b) => b.rate ?? 0));
  return (
    <div className="card p-5">
      <div className="mb-1 font-bold">Comebacks within warranty, by part type{rel.make ? ` · ${rel.make}` : ""}</div>
      <div className="mb-4 text-sm text-slate-500">Share of fitted parts that came back with a fault in the last {rel.days} days. If green parts come back about as often as new, the reliability worry is answered with data.</div>
      <div className="space-y-3">
        {(["new", "remanufactured", "recycled"] as const).map((k) => {
          const b = rel.by_condition[k];
          return (
            <div key={k} className="grid grid-cols-[150px_1fr_150px] items-center gap-3 text-sm">
              <span className="font-semibold">{LABEL[k]}</span>
              <div className="h-3 overflow-hidden rounded-full bg-ink-800"><div className={`h-full rounded-full ${BAR[k]}`} style={{ width: `${((b.rate ?? 0) / max) * 100}%` }} /></div>
              <span className="text-right"><b>{pct(b.rate)}</b> <span className="text-xs text-slate-500">· {b.claims} of {b.fitted}</span></span>
            </div>
          );
        })}
      </div>
      {rel.green_by_category.length > 0 && (
        <div className="mt-5">
          <div className="label mb-2">Green parts by category</div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{rel.green_by_category.map((c) => (
            <div key={c.category} className="rounded-xl bg-ink-850 p-3 text-sm"><span className="font-semibold capitalize">{c.category}</span> · {pct(c.rate)} <span className="text-xs text-slate-500">({c.claims}/{c.fitted})</span></div>
          ))}</div>
        </div>
      )}
      <div className="mt-4 text-xs text-slate-500">{rel.real_claims} logged by staff · {rel.simulated_claims} simulated for the 90-day sample history. A pilot replaces the simulated ones with real comebacks.</div>
    </div>
  );
}

export default function Warranty() {
  const [sp] = useSearchParams();
  const [rel, setRel] = useState<Reliability | null>(null);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [q, setQ] = useState(sp.get("ro") ?? "");
  const [fitted, setFitted] = useState<Fitted[]>([]);
  const [pick, setPick] = useState<Fitted | null>(null);
  const [form, setForm] = useState({ reason: "", resolution: "Replaced under warranty", cost: 0 });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);

  const load = () => {
    api.get<Reliability>("/api/reliability").then(setRel);
    api.get<Claim[]>("/api/claims").then(setClaims);
  };
  useEffect(load, []);
  useEffect(() => { api.get<Fitted[]>(`/api/fitted?q=${encodeURIComponent(q)}`).then(setFitted).catch(() => setFitted([])); }, [q]);

  async function save() {
    if (!pick) return;
    setBusy(true); setMsg(null);
    try {
      await api.post("/api/claims", { outcome_id: pick.id, ...form });
      setMsg({ ok: true, t: `Comeback logged for ${pick.part_name} on ${pick.ro_id}.` });
      setPick(null); setForm({ reason: "", resolution: "Replaced under warranty", cost: 0 });
      load();
    } catch (e: any) { setMsg({ ok: false, t: e.message }); } finally { setBusy(false); }
  }

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">After the repair</div>
        <h1 className="mt-1 flex items-center gap-2 text-3xl font-extrabold"><ShieldCheck className="text-mint-600" /> Warranty & reliability</h1>
        <p className="mt-1 text-slate-500">When a fitted part comes back with a fault, log it here. Over time this proves (or disproves) that remanufactured and recycled parts are as reliable as new.</p>
      </div>

      {rel && <ReliabilityPanel rel={rel} />}

      <div className="grid gap-4 xl:grid-cols-[420px_1fr]">
        <div className="card space-y-3 p-5">
          <div className="flex items-center gap-2 font-bold"><RotateCcw size={17} className="text-mint-600" /> Log a comeback</div>
          <div className="relative"><Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
            <input className="input pl-9" placeholder="Find the job: RO number or part" value={q} onChange={(e) => { setQ(e.target.value); setPick(null); }} /></div>
          <div className="max-h-56 space-y-1 overflow-auto">
            {fitted.length === 0 && <div className="text-sm text-slate-500">Parts fitted through PartWise appear here once a customer confirms a job.</div>}
            {fitted.map((f) => (
              <button key={f.id} onClick={() => setPick(f)} className={`flex w-full justify-between rounded-lg px-3 py-2 text-left text-sm ${pick?.id === f.id ? "bg-mint-500/15" : "hover:bg-ink-850"}`}>
                <span><b>{f.part_name}</b> · {f.ro_id}</span><span className="text-slate-500">{LABEL[f.chosen_condition] ?? f.chosen_condition}</span>
              </button>
            ))}
          </div>
          {pick && (
            <div className="space-y-2 rounded-xl border border-ink-700 p-3">
              <div className="text-sm">Comeback on <b>{pick.part_name}</b> ({LABEL[pick.chosen_condition]}), {pick.ro_id}</div>
              <input className="input" placeholder="What went wrong? e.g. noise returned after 3 weeks" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
              <div className="grid grid-cols-2 gap-2">
                <select className="input" value={form.resolution} onChange={(e) => setForm({ ...form, resolution: e.target.value })}>
                  {["Replaced under warranty", "Repaired", "No fault found"].map((r) => <option key={r}>{r}</option>)}
                </select>
                <input className="input" type="number" placeholder="Cost" value={form.cost || ""} onChange={(e) => setForm({ ...form, cost: +e.target.value })} />
              </div>
              <button onClick={save} disabled={busy || form.reason.trim().length < 3} className="btn-primary w-full">{busy ? <Spinner /> : <RotateCcw size={15} />} Log comeback</button>
            </div>
          )}
          {msg && <div className={`text-sm ${msg.ok ? "text-mint-700" : "text-red-600"}`}>{msg.t}</div>}
        </div>

        <div className="card p-5">
          <div className="mb-2 font-bold">Recent comebacks</div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wider text-slate-500"><tr><th className="py-2">Part</th><th>Type</th><th>Reason</th><th>Outcome</th><th className="text-right">Cost</th><th></th></tr></thead>
              <tbody>{claims.map((c) => (
                <tr key={c.id} className="border-t border-ink-800">
                  <td className="py-2">{c.part_name} <span className="text-xs text-slate-500">· {c.ro_id}</span></td>
                  <td>{LABEL[c.condition] ?? c.condition}</td>
                  <td className="text-slate-600">{c.reason}</td>
                  <td className="text-slate-600">{c.resolution}</td>
                  <td className="text-right">{inr(c.cost)}</td>
                  <td className="pl-2 text-[10px] text-slate-400">{c.simulated ? "simulated" : c.logged_by}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
