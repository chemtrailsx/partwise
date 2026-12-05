import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ScrollText } from "lucide-react";
import { api } from "../api";
import { inr } from "../ui";

interface Ev { id: number; ts: string; ro_id: string | null; actor: string; event: string; detail: Record<string, any> }

const COLOR: Record<string, string> = {
  RULES_EVALUATED: "bg-amber-400/90 text-slate-900",
  OPTIONS_SCORED: "bg-malibu-400/90 text-slate-900",
  EXPLANATION_GENERATED: "bg-mint-500/20 text-mint-300",
  ADVISOR_APPROVED: "bg-mint-500 text-slate-900",
  ADVISOR_OVERRIDE: "bg-orange-400 text-slate-900",
  SMS_SENT: "bg-slate-600 text-white",
  CUSTOMER_CHOSE: "bg-mint-500 text-slate-900",
  TRANSFER_REQUESTED: "bg-violet-400 text-slate-900",
  ARC_WRITEBACK: "bg-violet-100 text-violet-800",
  POINTS_AWARDED: "bg-emerald-300 text-slate-900",
  RULES_PUBLISHED: "bg-amber-300 text-slate-900",
};

const label = (k: string) => k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const title = (ev: string) => label(ev.toLowerCase());

/** Plain-text view of a value, so details never show as raw JSON. */
function fmt(v: any): string {
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "boolean") return v ? "Yes" : "No";
  if (Array.isArray(v)) return v.map(fmt).join(", ");
  if (typeof v === "object") return Object.entries(v).map(([k, x]) => `${label(k)}: ${fmt(x)}`).join(" · ");
  return String(v);
}

function summary(e: Ev): string {
  const d = e.detail;
  switch (e.event) {
    case "RULES_EVALUATED": return `${d.part}: ${d.hits.map((h: any) => `${h.rule} ${h.outcome}`).join(", ")} (rules v${d.rules_version})`;
    case "OPTIONS_SCORED": return `${d.part}: ` + d.scores.map((s: any) => `${s.type}@${s.from} ${s.eligible ? s.score : "excluded"}`).join(" · ");
    case "EXPLANATION_GENERATED": return `line ${d.line} · mode ${d.mode} · PII sent to LLM: ${d.llm_input_has_pii ? "yes" : "none"}`;
    case "ADVISOR_APPROVED": return `${d.part} → ${d.option}`;
    case "ADVISOR_OVERRIDE": return `${d.part}: picked ${d.option} over ${d.recommended}. Reason: “${d.reason}”`;
    case "CUSTOMER_CHOSE": return `${d.part} → ${d.type} (saves ${inr(d.savings_inr)}, ${d.co2_saved_kg} kg CO₂)`;
    case "TRANSFER_REQUESTED": return `${d.part}: ${d.from} → ${d.to}, fee ${inr(d.fee)}`;
    case "ARC_WRITEBACK": return `${d.endpoint} · ${d.part_source} · ${inr(d.price)}`;
    case "POINTS_AWARDED": return `+${d.points} points for ${d.co2_kg} kg CO₂ avoided`;
    case "SIGNED_IN": return `Signed in as ${d.role}`;
    case "PRESENTER_MODE": return `Presenter mode ${d.on ? "on" : "off"}`;
    case "RO_CREATED": return `Repair order created with ${d.lines?.length ?? 0} part line(s)`;
    case "ONLINE_BOOKING": return `Customer booked online${d.voice ? " by voice" : ""}`;
    case "LINE_ADDED": return `Added ${d.part}`;
    case "LINE_REMOVED": return `Removed ${d.part}`;
    case "PART_ADDED": return `New part in catalogue: ${d.name}`;
    case "SMS_SENT": return `Estimate link sent to the customer (${d.status})`;
    case "CUSTOMER_ACKNOWLEDGED": return `${d.part}: customer confirmed they understand it is a used part`;
    case "TECH_CONFIRMED": return `Technician confirmed ${d.part}${d.note ? `: ${d.note}` : ""}`;
    case "TECH_REJECTED_LINE": return `Technician rejected ${d.part}${d.note ? `: ${d.note}` : ""}`;
    case "RULES_PUBLISHED": return `Rules version ${d.version} published${d.note ? `: ${d.note}` : ""}`;
    case "DEMO_SEEDED": return "Demo data loaded";
    default: return Object.entries(d).filter(([, v]) => typeof v !== "object").map(([k, v]) => `${label(k)}: ${v}`).join(" · ") || "—";
  }
}

export default function Audit() {
  const [sp, setSp] = useSearchParams();
  const ro = sp.get("ro") ?? "";
  const [evs, setEvs] = useState<Ev[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => { api.get<Ev[]>(`/api/audit${ro ? `?ro_id=${ro}` : ""}`).then(setEvs); }, [ro]);

  return (
    <div className="fade-in space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="label">Every rule hit, score and approval</div>
          <h1 className="mt-1 text-3xl font-extrabold">Audit log</h1>
        </div>
        <input className="input w-60" placeholder="Filter by RO, e.g. RO-24817" defaultValue={ro}
          onKeyDown={(e) => { if (e.key === "Enter") setSp((e.target as HTMLInputElement).value ? { ro: (e.target as HTMLInputElement).value.trim() } : {}); }} />
      </div>
      <div className="card divide-y divide-ink-800">
        {!evs && <div className="p-5 text-slate-500">Loading…</div>}
        {evs?.length === 0 && <div className="flex items-center gap-2 p-5 text-slate-500"><ScrollText size={16} /> No events yet. Run PartWise on a repair order.</div>}
        {evs?.map((e) => (
          <button key={e.id} onClick={() => setOpen(open === e.id ? null : e.id)} className="block w-full px-4 py-3 text-left hover:bg-ink-850">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="w-36 shrink-0 font-mono text-xs text-slate-500">{e.ts.replace("T", " ")}</span>
              <span className={`chip ${COLOR[e.event] ?? "bg-ink-700 text-slate-700"}`}>{title(e.event)}</span>
              {e.ro_id && <span className="text-xs font-semibold text-slate-700">{e.ro_id}</span>}
              <span className="text-xs text-slate-500">{e.actor}</span>
              <span className="min-w-0 flex-1 truncate text-slate-700">{summary(e)}</span>
            </div>
            {open === e.id && <dl className="mt-2 space-y-1.5 rounded-lg bg-ink-850 p-3 text-xs">
                {Object.entries(e.detail).map(([k, v]) => (
                  <div key={k} className="grid gap-x-3 sm:grid-cols-[10rem_1fr]">
                    <dt className="font-semibold text-slate-500">{label(k)}</dt>
                    <dd className="break-words text-slate-800">{Array.isArray(v) && v.some((x) => typeof x === "object")
                      ? <ul className="space-y-0.5">{v.map((x, i) => <li key={i}>{fmt(x)}</li>)}</ul> : fmt(v)}</dd>
                  </div>
                ))}
              </dl>}
          </button>
        ))}
      </div>
    </div>
  );
}
