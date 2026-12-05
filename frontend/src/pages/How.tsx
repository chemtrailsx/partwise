import { Search, Scale, Calculator, Sparkles, CheckCircle2, XCircle, Factory, Recycle, Wrench, ShieldCheck, ArrowRight } from "lucide-react";

const STEPS = [
  { icon: Search, t: "Stock search", d: "New, carmaker-reman, reman and tested recycled stock across every store, plus marketplace suppliers", ai: false },
  { icon: Scale, t: "Rules", d: "Safety parts always new · warranty and recall always genuine and free · grade, distance, warranty minimums", ai: false },
  { icon: Calculator, t: "Scoring", d: "Price, wait, CO₂, warranty, car-age fit, plus a remanufactured-first bonus. Same answer every time.", ai: false },
  { icon: Sparkles, t: "Explanation", d: "Plain-language reason for advisor and customer. Can't change the pick; a guard blocks invented prices.", ai: true },
];

const AI_YES = [
  ["Understanding the customer", "Voice note in any language → text (Whisper); description → likely parts (catalogue IDs only, technician confirms)"],
  ["Explaining decisions", "Short reasons for advisor and customer, from decision data only, never personal data"],
  ["Translation", "Customer page in Hindi, Kannada or Spanish; figures must stay identical or the English is shown"],
  ["Photo pre-screen", "Grades a used part from photos; rules and a clerk have the final say, bench test in the technician check"],
  ["Learning", "Logistic regression on accept/decline decisions suggests weights; a human publishes, CO₂ weight can't drop"],
];
const AI_NO = [
  "Which part is fitted: rules + transparent scoring",
  "Anything about safety: brakes, steering, airbags, suspension are always new",
  "Warranty and recall work: always genuine, free to the customer",
  "Prices, margins, tax and CO₂ numbers: computed, never generated",
];

const TIERS = [
  { icon: Factory, t: "1 · Carmaker reman", d: "The carmaker's own exchange / reman programme. Highest bonus, carmaker-approved." },
  { icon: Wrench, t: "2 · Other remanufacturers", d: "Certified remanufacturers via the marketplace (minimum rating applies)." },
  { icon: Recycle, t: "3 · Tested recycled", d: "Group trade-ins and certified recyclers, photo-graded and bench-tested. Never for safety parts." },
];

const COMPARE: [string, boolean, boolean, boolean, boolean][] = [
  // capability, recycled-part locators, parts marketplaces, carmaker reman catalogues, PartWise
  ["Finds a cheaper used / reman part", true, true, true, true],
  ["Works inside the dealer's DMS at the repair order", false, false, false, true],
  ["Applies safety, warranty and recall rules automatically", false, false, false, true],
  ["Explains the choice and lets the customer pick on their phone", false, false, false, true],
  ["Shows the dealer's margin and idle stock turned into cash", false, false, false, true],
  ["Reports CO₂ avoided for ESG disclosures", false, false, false, true],
];

export default function How() {
  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">For judges and partners</div>
        <h1 className="mt-1 text-3xl font-extrabold">How PartWise decides</h1>
        <p className="mt-1 max-w-3xl text-slate-400">We deliberately keep the decision non-AI, for safety and auditability. AI handles the human parts: understanding customers, explaining, translating, pre-screening photos and learning from outcomes.</p>
      </div>

      <div className="card p-5">
        <div className="grid gap-3 md:grid-cols-4">
          {STEPS.map((s, i) => (
            <div key={s.t} className="relative">
              <div className={`h-full rounded-xl border p-4 ${s.ai ? "border-sky-400/50 bg-sky-400/5" : "border-mint-700/60 bg-mint-500/5"}`}>
                <div className="flex items-center gap-2 font-bold"><s.icon size={17} className={s.ai ? "text-sky-300" : "text-mint-300"} /> {s.t}</div>
                <div className="mt-1 text-xs text-slate-400">{s.d}</div>
                <div className={`mt-2 text-[10px] font-bold uppercase tracking-wider ${s.ai ? "text-sky-300" : "text-mint-300"}`}>{s.ai ? "AI (explains only)" : "Rules & math (decides)"}</div>
              </div>
              {i < STEPS.length - 1 && <ArrowRight size={16} className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-slate-600 md:block" />}
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><Sparkles size={17} className="text-sky-300" /> Where AI is used</div>
          <div className="space-y-2">{AI_YES.map(([t, d]) => (
            <div key={t} className="rounded-xl bg-ink-850 p-3"><div className="text-sm font-semibold">{t}</div><div className="text-xs text-slate-400">{d}</div></div>
          ))}</div>
        </div>
        <div className="card p-5">
          <div className="mb-3 flex items-center gap-2 font-bold"><ShieldCheck size={17} className="text-mint-300" /> Where AI is never used</div>
          <div className="space-y-2">{AI_NO.map((t) => (
            <div key={t} className="flex items-start gap-2 rounded-xl bg-ink-850 p-3 text-sm"><CheckCircle2 size={15} className="mt-0.5 shrink-0 text-mint-400" /> {t}</div>
          ))}</div>
          <div className="mt-3 text-xs text-slate-500">If the AI is unavailable, every feature falls back to deterministic logic (keyword matching, written templates).</div>
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-1 font-bold">Remanufactured first, carmaker-safe</div>
        <div className="mb-3 text-sm text-slate-400">Franchise dealers mainly stock genuine parts, so the supply side leads with carmaker reman programmes the dealer already uses. Safety, warranty and recall work is never touched. Brands that require it can be set to carmaker-reman only.</div>
        <div className="grid gap-3 md:grid-cols-3">{TIERS.map((t) => (
          <div key={t.t} className="rounded-xl border border-ink-700 p-4"><div className="flex items-center gap-2 font-semibold"><t.icon size={16} className="text-mint-300" /> {t.t}</div><div className="mt-1 text-xs text-slate-400">{t.d}</div></div>
        ))}</div>
      </div>

      <div className="card p-5">
        <div className="mb-1 font-bold">How this differs from existing tools</div>
        <div className="mb-3 text-sm text-slate-400">Typical capabilities of each category of tool (not a review of any specific product). They help you find a part; PartWise decides at the repair-order moment, inside the system that already holds the job and every store's stock.</div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase tracking-wider text-slate-500">
              <tr><th className="py-2"></th><th className="px-2">Recycled-part locators</th><th className="px-2">Online parts marketplaces</th><th className="px-2">Carmaker reman catalogues</th><th className="px-2 text-mint-300">PartWise in Tekion ARC</th></tr>
            </thead>
            <tbody>{COMPARE.map(([cap, ...vals]) => (
              <tr key={cap} className="border-t border-ink-800">
                <td className="py-2 pr-2">{cap}</td>
                {vals.map((v, i) => <td key={i} className="px-2">{v ? <CheckCircle2 size={16} className={i === 3 ? "text-mint-400" : "text-slate-400"} /> : <XCircle size={16} className="text-slate-700" />}</td>)}
              </tr>
            ))}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
