import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Car, ChevronRight, ChevronDown, Zap, PackageSearch } from "lucide-react";
import { api, can, type ROSummary } from "../api";
import { DecisionChip, StatusPill, inr, Stat, Spinner, dist, odo, since } from "../ui";

interface IdleMatch { ro_id: string; customer: string; vehicle: string; part: string; inventory_id: number; rooftop: string; distance_km: number; condition: string; grade: string | null; price: number; savings: number; days_in_stock: number }
interface IdleResp { matches: IdleMatch[]; idle_value: number; count: number }

export default function ROList() {
  const [ros, setRos] = useState<ROSummary[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [idle, setIdle] = useState<IdleResp | null>(null);
  const [idleOpen, setIdleOpen] = useState(false);
  const [idleRow, setIdleRow] = useState<string | null>(null);

  const load = () => {
    api.get<IdleResp>("/api/idle-matches").then(setIdle).catch(() => {});
    return api.get<ROSummary[]>("/api/ros").then(setRos);
  };
  useEffect(() => {
    load();
    const t = setInterval(load, 5000); // online bookings appear without a refresh
    return () => clearInterval(t);
  }, []);

  async function analyzeAll() {
    if (!ros) return;
    setBusy(true);
    try {
      for (const r of ros.filter((r) => r.status === "open" && r.parts.length > 0)) await api.post(`/api/ros/${r.id}/analyze`);
      await load();
    } finally { setBusy(false); }
  }

  if (!ros) return <div className="text-slate-500">Loading repair orders…</div>;
  const open = ros.filter((r) => r.status === "open").length;
  const savings = ros.reduce((s, r) => s + r.potential_savings, 0);
  const co2 = ros.reduce((s, r) => s + r.potential_co2, 0);

  return (
    <div className="fade-in space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="label">Advisor Console · Today</div>
          <h1 className="mt-1 text-3xl font-extrabold">Repair orders</h1>
          <p className="mt-1 text-slate-500">Every part line is checked against live stock at all rooftops before the customer sees a quote.</p>
        </div>
        <div className="flex gap-2">
          {open > 0 && can("advisor") && (
            <button onClick={analyzeAll} disabled={busy} className="btn-ghost">
              {busy ? <Spinner /> : <Zap size={16} />} Run PartWise on {open} open RO{open > 1 ? "s" : ""}
            </button>
          )}
          {can("advisor") && <Link to="/ros/new" className="btn-primary"><Plus size={16} /> New repair order</Link>}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Repair orders today" value={String(ros.length)} />
        <Stat label="Awaiting analysis" value={String(open)} />
        <Stat label="Customer savings found" value={inr(savings)} accent />
        <Stat label="CO₂ avoidable" value={`${co2.toFixed(1)} kg`} accent />
      </div>

      {idle && idle.count > 0 && (
        <div className="card border-amber-500/40 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold"><PackageSearch size={18} className="text-amber-800" /> {idle.count} unsold parts match today's repair orders · {inr(idle.idle_value)} idle stock</div>
            <button onClick={() => setIdleOpen(!idleOpen)} className="flex items-center gap-1 text-xs font-semibold text-mint-300 hover:underline">
              {idleOpen ? "Hide" : "Click here to view"} <ChevronDown size={14} className={idleOpen ? "rotate-180" : ""} />
            </button>
          </div>
          {idleOpen && (
            <div className="mt-3 divide-y divide-ink-700 rounded-xl border border-ink-700">
              {idle.matches.map((m) => {
                const key = `${m.ro_id}-${m.inventory_id}`;
                const on = idleRow === key;
                return (
                  <div key={key}>
                    <button onClick={() => setIdleRow(on ? null : key)} className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-ink-850">
                      <span className="font-semibold">{m.customer} <span className="font-normal text-slate-500">· {m.part}</span></span>
                      <ChevronDown size={14} className={`shrink-0 text-slate-500 ${on ? "rotate-180" : ""}`} />
                    </button>
                    {on && (
                      <div className="space-y-1 bg-ink-850 px-3 py-2 text-xs text-slate-700">
                        <div>{m.ro_id} · {m.vehicle} · idle {Math.round(m.days_in_stock / 30)} months</div>
                        <div>{m.condition} {m.grade ? `grade ${m.grade}` : ""} at {m.rooftop}{m.distance_km ? ` (${dist(m.distance_km)})` : ""} · {inr(m.price)} · saves {inr(m.savings)}</div>
                        <Link to={`/ros/${m.ro_id}`} className="inline-block font-semibold text-mint-300 hover:underline">Open repair order →</Link>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      <div className="space-y-3">
        {ros.map((r) => (
          <Link key={r.id} to={`/ros/${r.id}`} className="card group flex flex-wrap items-center gap-4 p-4 transition hover:border-mint-600">
            <div className="grid h-11 w-11 place-items-center rounded-xl bg-ink-800 text-slate-700"><Car size={20} /></div>
            <div className="min-w-[220px] flex-1">
              <div className="flex items-center gap-2">
                <span className="font-bold">{r.id}</span>
                <StatusPill s={r.status} />
                {r.status === "awaiting_customer" && (
                  <span className={`chip ${r.customer_viewed_at ? "bg-malibu-400/20 text-malibu-700" : "bg-ink-800 text-slate-600"}`}>
                    {r.customer_viewed_at ? `Opened · waiting ${since(r.approved_at)}` : `Not opened yet · ${since(r.approved_at)}`}
                  </span>
                )}
                {r.source === "customer" && <span className="chip bg-mint-500/15 text-mint-300">ONLINE BOOKING</span>}
                {r.awaiting_inspection && <span className="chip bg-amber-400/20 text-amber-800">AWAITING INSPECTION</span>}
              </div>
              <div className="text-sm text-slate-700">{r.year} {r.make_model} · {odo(r.km)} · {r.customer_name}</div>
              <div className="text-xs text-slate-500">{r.complaint}</div>
            </div>
            <div className="flex max-w-[460px] flex-wrap gap-1.5">
              {r.decisions.length
                ? r.decisions.map((d, i) => <DecisionChip key={i} d={d} />)
                : r.parts.length === 0 ? <span className="text-xs text-slate-500">No parts entered yet</span> : r.parts.map((p) => <span key={p} className="chip bg-ink-800 text-slate-700">{p}</span>)}
            </div>
            <div className="w-28 text-right">
              {r.potential_savings > 0 ? (
                <>
                  <div className="font-bold text-mint-400">{inr(r.potential_savings)}</div>
                  <div className="text-xs text-slate-500">{r.potential_co2} kg CO₂</div>
                </>
              ) : <div className="text-xs text-slate-500">{r.decisions.length ? "no saving" : "not analysed"}</div>}
            </div>
            <ChevronRight className="text-slate-600 group-hover:text-mint-400" />
          </Link>
        ))}
      </div>
    </div>
  );
}
