import { ShieldAlert, ShieldCheck, Recycle, Sparkles, Package } from "lucide-react";
import type { Decision, Kind } from "./api";

export interface RegionCfg {
  code: string; name: string; dealer_group: string; currency: string; symbol: string; locale: string; tax_label: string;
  distance_unit: "km" | "mi"; languages: string[]; reporting: string; subscription_per_rooftop_month: number;
  phone_prefix: string; example_car: string;
}
let REGION: RegionCfg = {
  code: "IN", name: "India", dealer_group: "Apex Motors Group", currency: "INR", symbol: "₹", locale: "en-IN", tax_label: "GST",
  distance_unit: "km", languages: ["en", "hi", "kn"], reporting: "SEBI BRSR (Principle 6: Environment)",
  subscription_per_rooftop_month: 15000, phone_prefix: "+91", example_car: "Hyundai i20",
};
/** Called once at start-up with /api/meta's region, before the app renders. */
export function setRegion(r?: Partial<RegionCfg>) { if (r) REGION = { ...REGION, ...r }; }
export const region = () => REGION;
/** "12 min" / "2 h 5 min" since an ISO time (server local time). */
export function since(iso?: string | null): string {
  if (!iso) return "";
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  return mins < 60 ? `${mins} min` : `${Math.floor(mins / 60)} h ${mins % 60} min`;
}
let PRESENTER = false;
export function setPresenter(on?: boolean) { PRESENTER = !!on; }
/** Presenter mode: the technician step isn't required on stage. */
export const presenterMode = () => PRESENTER;
export const num = (n: number) => Math.round(n).toLocaleString(REGION.locale);

export const inr = (n: number) =>
  (n < 0 ? "-" : "") + REGION.symbol + Math.round(Math.abs(n)).toLocaleString(REGION.locale);
/** Distance in the region's unit. */
export const dist = (km: number) => (REGION.distance_unit === "mi" ? `${Math.round(km * 0.621371)} mi` : `${Math.round(km)} km`);
/** Odometer reading (stored in km) in the region's unit. */
export const odo = (km: number) => (REGION.distance_unit === "mi" ? `${num(km * 0.621371)} mi` : `${num(km)} km`);
/** Convert a value typed in the region's unit back to km for storage. */
export const toKm = (v: number) => (REGION.distance_unit === "mi" ? Math.round(v / 0.621371) : v);

export const inrShort = (n: number) => {
  if (REGION.currency !== "INR") {
    if (Math.abs(n) >= 1e6) return `${REGION.symbol}${(n / 1e6).toFixed(2)}M`;
    if (Math.abs(n) >= 1e4) return `${REGION.symbol}${(n / 1e3).toFixed(1)}K`;
    return inr(n);
  }
  if (Math.abs(n) >= 1e7) return `₹${(n / 1e7).toFixed(2)} Cr`;
  if (Math.abs(n) >= 1e5) return `₹${(n / 1e5).toFixed(1)} L`;
  return inr(n);
};

export const kg = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(2)} t` : `${n.toFixed(1)} kg`);

export const ready = (d: number) => (d === 0 ? "Ready today" : d === 1 ? "Ready tomorrow" : `Ready in ${d} days`);

export const kindLabel: Record<Kind, string> = {
  new: "New",
  remanufactured: "Remanufactured",
  recycled: "Recycled",
  warranty: "Warranty part",
};

export function DecisionChip({ d }: { d: Decision }) {
  const m: Record<Decision, [string, string, JSX.Element]> = {
    NEW_ONLY: ["NEW ONLY · SAFETY", "bg-malibu-400/90 text-slate-900", <ShieldAlert size={12} key="i" />],
    WARRANTY: [`COVERED · ${REGION.symbol}0`, "bg-violet-400/90 text-slate-900", <ShieldCheck size={12} key="i" />],
    RECYCLED_RECOMMENDED: ["RECYCLED · RECOMMENDED", "bg-mint-500 text-slate-900", <Recycle size={12} key="i" />],
    NEW_RECOMMENDED: ["NEW · RECOMMENDED", "bg-slate-300 text-slate-900", <Package size={12} key="i" />],
  };
  const [t, c, i] = m[d];
  return <span className={`chip ${c}`}>{i}{t}</span>;
}

export function KindBadge({ k, grade }: { k: Kind; grade?: string | null }) {
  const c: Record<Kind, string> = {
    new: "bg-slate-200 text-slate-900",
    remanufactured: "bg-mint-600 text-white",
    recycled: "bg-emerald-100 text-emerald-800",
    warranty: "bg-violet-100 text-violet-800",
  };
  return (
    <span className={`chip ${c[k]}`}>
      {kindLabel[k]}
      {grade ? ` · Grade ${grade}` : ""}
    </span>
  );
}

export function StatusPill({ s }: { s: string }) {
  const m: Record<string, [string, string]> = {
    open: ["Open", "bg-slate-200 text-slate-800"],
    recommended: ["Ready for review", "bg-amber-400/90 text-slate-900"],
    awaiting_customer: ["Sent to customer", "bg-malibu-400/90 text-slate-900"],
    customer_approved: ["Customer approved", "bg-mint-500 text-slate-900"],
    closed: ["Closed", "bg-slate-200 text-slate-800"],
  };
  const [t, c] = m[s] ?? [s, "bg-slate-200"];
  return <span className={`chip ${c}`}>{t}</span>;
}

export function AiBadge({ mode }: { mode: string }) {
  const live = mode.startsWith("llm") || mode === "cache";
  const provider = mode.startsWith("llm:") ? mode.slice(4) : "AI";
  return (
    <span
      title={live ? "Written by an LLM from decision data only" : "Deterministic template (" + mode + ")"}
      className={`chip ${live ? "bg-mint-500/15 text-mint-300" : "bg-slate-200 text-slate-700"}`}
    >
      <Sparkles size={11} /> {live ? `AI · ${provider}` : "Grounded template"}
    </span>
  );
}

export function Stat({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: boolean }) {
  return (
    <div className="card p-4">
      <div className="label">{label}</div>
      <div className={`mt-1 text-2xl font-extrabold ${accent ? "text-mint-400" : "text-slate-900"}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

export function Spinner() {
  return <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />;
}
