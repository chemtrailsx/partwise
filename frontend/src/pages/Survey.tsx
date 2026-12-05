import { useEffect, useState } from "react";
import { Leaf, CheckCircle2, Copy } from "lucide-react";
import { api } from "../api";
import { region } from "../ui";

const ROLES = ["Car owner", "Service advisor", "Parts manager", "Technician", "Dealer principal / GM", "Other"];
const YNM: [string, string][] = [["yes", "Yes"], ["maybe", "Maybe"], ["no", "No"]];
const FACTORS: [string, string][] = [["price", "Price"], ["warranty", "Warranty"], ["wait", "How soon it's ready"], ["environment", "Environment / CO₂"], ["trust", "Trust in the dealer"]];

/** Public 1-minute survey: real evidence for "would people accept remanufactured / recycled parts?". */
export default function Survey() {
  const [f, setF] = useState({ role: "Car owner", accept_reman: "", accept_recycled: "", discount_needed: 30, min_warranty_months: 6, top_factor: "", comment: "" });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => { document.title = "Quick survey · PartWise"; }, []);
  const ready = f.accept_reman && f.accept_recycled && f.top_factor;

  async function submit() {
    setBusy(true); setErr("");
    try { await api.post("/api/survey", { ...f, region: region().code }); setDone(true); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  function share() {
    navigator.clipboard?.writeText(location.origin + "/survey").then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); });
  }

  const Choice = ({ k, opts }: { k: "accept_reman" | "accept_recycled" | "top_factor"; opts: [string, string][] }) => (
    <div className="flex flex-wrap gap-2">
      {opts.map(([v, l]) => (
        <button key={v} type="button" onClick={() => setF({ ...f, [k]: v })}
          className={`rounded-full border-2 px-3 py-1.5 text-sm font-semibold ${f[k] === v ? "border-[#17784f] bg-emerald-50 text-[#17784f]" : "border-slate-200 bg-white text-slate-600"}`}>{l}</button>
      ))}
    </div>
  );

  return (
    <div className="min-h-full bg-slate-50 text-slate-900">
      <div className="mx-auto max-w-md">
        <div className="bg-[#0f1916] px-5 pb-8 pt-7 text-white">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[#5ee3a8]"><Leaf size={14} /> PartWise · 1-minute survey</div>
          <div className="mt-2 text-2xl font-bold">Would you choose a cheaper, greener car part?</div>
          <div className="mt-1 text-sm text-slate-300">We're a student team building a tool that offers safe remanufactured and tested recycled parts at service time. Your honest answer helps. Anonymous.</div>
        </div>

        {done ? (
          <div className="-mt-4 space-y-4 rounded-t-3xl bg-slate-50 px-4 pb-10 pt-6 text-center">
            <CheckCircle2 size={40} className="mx-auto text-[#17784f]" />
            <div className="text-xl font-bold">Thank you!</div>
            <div className="text-sm text-slate-600">Could you share it with one more person?</div>
            <button onClick={share} className="mx-auto flex items-center gap-2 rounded-xl bg-[#17784f] px-4 py-2.5 font-bold text-white"><Copy size={15} /> {copied ? "Link copied" : "Copy survey link"}</button>
          </div>
        ) : (
          <div className="-mt-4 space-y-4 rounded-t-3xl bg-slate-50 px-4 pb-10 pt-5">
            <Q n={1} title="You are a…">
              <select className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
                {ROLES.map((r) => <option key={r}>{r}</option>)}
              </select>
            </Q>
            <Q n={2} title="Would you accept a remanufactured part (rebuilt to like-new, with a warranty) instead of a new one?"><Choice k="accept_reman" opts={YNM} /></Q>
            <Q n={3} title="Would you accept a tested recycled (used) part, with a written warranty, for non-safety repairs?"><Choice k="accept_recycled" opts={YNM} /></Q>
            <Q n={4} title={`How much cheaper than new would it need to be? ${f.discount_needed}%`}>
              <input type="range" min={0} max={70} step={5} value={f.discount_needed} onChange={(e) => setF({ ...f, discount_needed: +e.target.value })} className="w-full accent-[#17784f]" />
            </Q>
            <Q n={5} title="Minimum warranty you'd want on it">
              <select className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm" value={f.min_warranty_months} onChange={(e) => setF({ ...f, min_warranty_months: +e.target.value })}>
                {[0, 3, 6, 12, 24].map((m) => <option key={m} value={m}>{m === 0 ? "No warranty needed" : `${m} months`}</option>)}
              </select>
            </Q>
            <Q n={6} title="What matters most to you?"><Choice k="top_factor" opts={FACTORS} /></Q>
            <Q n={7} title="Anything else? (optional)">
              <textarea rows={3} maxLength={500} className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm" value={f.comment} onChange={(e) => setF({ ...f, comment: e.target.value })} />
            </Q>
            {err && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{err}</div>}
            <button onClick={submit} disabled={!ready || busy} className="w-full rounded-xl bg-[#17784f] py-3.5 text-base font-bold text-white disabled:opacity-50">{busy ? "Sending…" : "Send my answers"}</button>
          </div>
        )}
      </div>
    </div>
  );
}

function Q({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-2 text-sm font-bold text-slate-900"><span className="text-[#17784f]">{n}.</span> {title}</div>
      {children}
    </div>
  );
}
