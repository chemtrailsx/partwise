import { Database, ShieldCheck, Scale, Sparkles, Leaf, ArrowRight, ArrowDown, CheckCircle2, ClipboardCheck } from "lucide-react";

const ARC_IN = [
  "The repair order and its part lines",
  "New and recycled stock in your own and sister stores, with price and distance",
  "The car's warranty status",
];
const ARC_OUT = [
  "The option the customer chose",
  "A transfer request, if the part is at another store",
];
const PARTWISE = [
  { icon: ShieldCheck, t: "Check it's allowed", d: "Safety part? Covered by warranty? Then no recycled option is offered." },
  { icon: Scale, t: "Compare the options", d: "Price, wait, CO₂ and warranty, side by side. Recycled is picked only if it's cheaper and greener than new." },
  { icon: Sparkles, t: "Explain in plain words", d: "A short reason with the warranty notice, for the advisor and the customer." },
  { icon: Leaf, t: "Reward the green choice", d: "Green points when the customer picks the lower-CO₂ option." },
];

export default function How() {
  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">For judges and partners</div>
        <h1 className="mt-1 text-3xl font-extrabold">What PartWise does</h1>
        <p className="mt-1 max-w-3xl text-slate-500">PartWise doesn't search stock or run the repair order. ARC already does that. PartWise takes the options ARC has and recommends the recycled part when it is safe, cheaper and greener.</p>
      </div>

      <div className="grid items-stretch gap-3 lg:grid-cols-[1fr_auto_1.6fr_auto_1fr]">
        <div className="card p-5">
          <div className="flex items-center gap-2 font-bold"><Database size={17} className="text-slate-500" /> ARC provides</div>
          <ul className="mt-3 space-y-2 text-sm text-slate-700">
            {ARC_IN.map((t) => <li key={t} className="rounded-xl bg-ink-850 p-3">{t}</li>)}
          </ul>
          <div className="mt-3 text-[10px] font-bold uppercase tracking-wider text-slate-500">Not PartWise's job</div>
        </div>

        <div className="grid place-items-center text-slate-500"><ArrowRight size={20} className="hidden lg:block" /><ArrowDown size={20} className="lg:hidden" /></div>

        <div className="rounded-2xl border-2 border-mint-500 bg-mint-500/5 p-5">
          <div className="flex items-center gap-2 font-bold text-mint-300"><Leaf size={17} /> PartWise: compare and suggest</div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {PARTWISE.map((s) => (
              <div key={s.t} className="rounded-xl bg-white p-3 shadow-sm">
                <div className="flex items-center gap-2 text-sm font-semibold"><s.icon size={15} className="text-mint-300" /> {s.t}</div>
                <div className="mt-1 text-xs text-slate-500">{s.d}</div>
              </div>
            ))}
          </div>
          <div className="mt-3 flex items-start gap-2 text-xs text-slate-700"><ClipboardCheck size={14} className="mt-0.5 shrink-0 text-mint-300" /> The advisor approves in one click and can always choose differently. The customer makes the final choice.</div>
        </div>

        <div className="grid place-items-center text-slate-500"><ArrowRight size={20} className="hidden lg:block" /><ArrowDown size={20} className="lg:hidden" /></div>

        <div className="card p-5">
          <div className="flex items-center gap-2 font-bold"><Database size={17} className="text-slate-500" /> Written back to ARC</div>
          <ul className="mt-3 space-y-2 text-sm text-slate-700">
            {ARC_OUT.map((t) => <li key={t} className="rounded-xl bg-ink-850 p-3">{t}</li>)}
          </ul>
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-3 flex items-center gap-2 font-bold"><Sparkles size={17} className="text-malibu-700" /> The AI explains. It never decides.</div>
        <div className="grid gap-2 md:grid-cols-3">
          {[
            "The pick comes from fixed rules and simple scoring, so the same inputs always give the same answer.",
            "The AI only writes the reason for a decision that was already made. It never sees the customer's name, phone or VIN.",
            "If the AI is unavailable, a written template gives the reason, so nothing breaks.",
          ].map((t) => (
            <div key={t} className="flex items-start gap-2 rounded-xl bg-ink-850 p-3 text-sm"><CheckCircle2 size={15} className="mt-0.5 shrink-0 text-mint-400" /> {t}</div>
          ))}
        </div>
      </div>

      <div className="text-xs text-slate-500">In this demo, ARC is simulated with sample repair orders and stock. In production, PartWise reads the same information from Tekion ARC.</div>
    </div>
  );
}
