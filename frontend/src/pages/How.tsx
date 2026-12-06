import Co2Sources from "../components/Co2Sources";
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

      <NumbersExplained />
      <div className="card p-5">
        <div className="mb-1 flex items-center gap-2 font-bold"><Leaf size={17} className="text-mint-600" /> Where every part's CO₂ figure comes from</div>
        <Co2Sources />
      </div>

      <div className="text-xs text-slate-500">In this demo, ARC is simulated with sample repair orders and stock. In production, PartWise reads the same information from Tekion ARC.</div>
    </div>
  );
}

const KIND: Record<string, string> = {
  measured: "bg-mint-500/15 text-mint-700",
  published: "bg-emerald-100 text-emerald-800",
  calculated: "bg-malibu-400/20 text-malibu-700",
  estimate: "bg-amber-100 text-amber-800",
  assumption: "bg-orange-100 text-orange-800",
  simulated: "bg-slate-200 text-slate-700",
};

const NUMBERS: [string, string, string, string][] = [
  // stat, how it is calculated, basis, kind
  ["Customer saving per part", "Price of the best new option − price of the part chosen", "Prices in stock and the catalogue", "calculated"],
  ["CO₂ of a new part", "Published CO₂ for that part type + 2 kg freight if ordered from the factory, or + km × 0.15 kg if moved between stores", "VRA 2024 report (UK, Ecoinvent): making, shipping and disposing of the new part. 18 of 22 parts are published figures; the other 4 are marked estimates in the table below", "published"],
  ["CO₂ of a remanufactured part", "New-part CO₂ × the part's reman ratio + km × 0.15 kg (range: × 18–78%)", "BORG Automotive LCAs (Linköping University, ISO 14040/44): alternator 18.5%, starter 23%, turbo 68%, AC compressor 24%, steering rack 22%; other parts use BORG's 8-group average of 40%", "published"],
  ["CO₂ of a tested recycled part", "New-part CO₂ × 8% + km × 0.15 kg (range: × 3–15%)", "VRA 2024 found removing a used part adds an insignificant amount; we keep 8% back for testing and handling as a cautious assumption", "assumption"],
  ["CO₂ avoided", "CO₂ of the best new option − CO₂ of the part chosen; shown with a low–high range", "From the rows above; a used part that isn't greener than new is never recommended", "estimate"],
  ["Distance between stores", "Straight-line distance × 1.5", "Approximates roads; real routing would replace it", "estimate"],
  ["Green Points", "CO₂ avoided × 2, rounded to the nearest 10", "Dealer's loyalty rule, set in the rules file", "calculated"],
  ["Labour and tax", "Catalogue labour hours × hourly rate; tax % from the rules", "Region rules (GST in India, sales tax in Texas)", "calculated"],
  ["Dealer margin", "Part price × margin % by source (new 22%, store stock 45%, supplier 18%, carmaker reman 25%)", "Assumed percentages, set in the rules; replace with the dealer's real costs", "assumption"],
  ["Idle stock turned into cash", "Price of a part sold that had been in stock more than 365 days", "Stock age in the inventory", "calculated"],
  ["Green-part uptake", "Green parts chosen ÷ jobs where a safe green part was offered", "Customer choices", "measured"],
  ["Comeback rate", "Comebacks logged ÷ parts fitted, by part type", "Logged by staff; the sample history is simulated", "measured"],
  ["Carmaker reman revenue", "Retail price of carmaker reman parts sold × (1 − dealer's 25% margin)", "Estimate of what dealers paid the carmaker", "estimate"],
  ["90-day history, dashboard trends, ESG totals", "Generated with the same formulas as live jobs; live jobs add to it", "Sample data for the demo, labelled everywhere", "simulated"],
  ["Survey results", "Counts and medians of submitted answers", "Real people only; never simulated", "measured"],
];

function NumbersExplained() {
  return (
    <div className="card p-5">
      <div className="mb-1 flex items-center gap-2 font-bold"><Leaf size={17} className="text-mint-600" /> How the numbers are calculated</div>
      <div className="mb-3 text-sm text-slate-500">Every figure on the site comes from one of these formulas. The tag says how solid it is: <b>measured</b> from what people did, <b>published</b> in a cited study, <b>calculated</b> exactly from prices and rules, an <b>estimate</b> with stated inputs, an <b>assumption</b> to be replaced with real data, or <b>simulated</b> sample data.</div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase tracking-wider text-slate-500"><tr><th className="py-2 pr-3">Figure</th><th className="pr-3">How it's calculated</th><th className="pr-3">Basis</th><th></th></tr></thead>
          <tbody>{NUMBERS.map(([stat, how, basis, kind]) => (
            <tr key={stat} className="border-t border-ink-800 align-top">
              <td className="py-2 pr-3 font-semibold">{stat}</td>
              <td className="py-2 pr-3 text-slate-700">{how}</td>
              <td className="py-2 pr-3 text-slate-500">{basis}</td>
              <td className="py-2"><span className={`chip ${KIND[kind]}`}>{kind}</span></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
