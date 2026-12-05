import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Leaf, ShieldCheck, ShieldAlert, Sparkles, CheckCircle2, Gift, Wrench, Languages } from "lucide-react";
import { api } from "../api";
import { inr, region } from "../ui";
import { t, partName, LANG_NAMES, type Lang } from "../i18n";

interface COpt {
  id: string; kind: "new" | "remanufactured" | "recycled" | "warranty"; grade: string | null; price: number;
  wait_days: number; warranty_months: number; co2_kg: number; from: string; distance_km: number;
  savings_inr: number; co2_saved_kg: number; wait_days_saved: number; green_points: number;
  photo?: string | null; ai_summary?: string | null;
}
interface CLine { line_id: number; part: string; decision: string; fixed: boolean; recommended_id: string; chosen_id: string | null; message: string; options: COpt[]; inspected?: boolean; inspected_by?: string | null; labour_inr?: number; recall?: { id: string; title: string } | null; acknowledged?: boolean }
interface CView {
  ro_id: string; status: string; dealer: string; vehicle: string; customer_first_name: string; green_points: number;
  reward_threshold: number; reward_name: string; lines: CLine[]; ledger: { points: number; co2_kg: number; note: string; created_at: string }[];
  complaint?: string; summary?: string | null; suspected?: string[]; rooftops?: number;
  lang?: Lang; preferred_lang?: Lang; languages?: Lang[];
  billing?: { gst_parts_pct: number; gst_labour_pct: number };
}

export default function Customer() {
  const { token } = useParams();
  const [v, setV] = useState<CView | null>(null);
  const [err, setErr] = useState("");
  const [pick, setPick] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [earned, setEarned] = useState<{ points: number; co2: number } | null>(null);
  const [lang, setLang] = useState<Lang | null>(null);
  const [acks, setAcks] = useState<Record<number, boolean>>({});  // null = follow the customer's preferred language
  const [switching, setSwitching] = useState(false);
  const L: Lang = lang ?? v?.lang ?? "en";
  const T = (k: string, vars?: Record<string, string | number>) => t(L, k, vars);

  const load = (lg: Lang | null = lang) => api.get<CView>(`/api/customer/${token}${lg ? `?lang=${lg}` : ""}`).then((d) => {
    setV(d);
    setPick((prev) => Object.keys(prev).length ? prev : Object.fromEntries(d.lines.map((l) => [l.line_id, l.chosen_id ?? l.recommended_id])));
  }).catch((e) => setErr(e.message));

  useEffect(() => { document.title = "Your repair estimate"; load(); }, [token]);

  async function changeLang(lg: Lang) {
    setLang(lg);
    setSwitching(true);
    await load(lg);
    setSwitching(false);
  }
  const ready = (d: number) => (d === 0 ? T("ready0") : d === 1 ? T("ready1") : T("readyN", { n: d }));
  const langBar = (
    <div className="mt-3 flex items-center gap-1.5">
      <Languages size={14} className="text-slate-400" />
      {(v?.languages ?? (["en", "hi", "kn"] as Lang[])).map((k) => (
        <button key={k} onClick={() => changeLang(k)}
          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${L === k ? "bg-[#5ee3a8] text-[#0f1916]" : "bg-white/10 text-slate-200"}`}>{LANG_NAMES[k]}</button>
      ))}
      {switching && <span className="ml-1 inline-block h-3 w-3 animate-spin rounded-full border-2 border-[#5ee3a8] border-t-transparent" />}
    </div>
  );

  // While the advisor reviews, keep checking so the estimate appears by itself.
  useEffect(() => {
    if (v?.status !== "reviewing") return;
    const id = setInterval(() => load(), 3000);
    return () => clearInterval(id);
  }, [v?.status, lang]);

  async function confirm() {
    setBusy(true);
    try {
      const acknowledged = Object.entries(acks).filter(([, v]) => v).map(([k]) => Number(k));
      const r = await api.post<{ points_awarded: number; co2_saved_kg: number; view: CView }>(`/api/customer/${token}/choose`, { choices: pick, acknowledged });
      setEarned({ points: r.points_awarded, co2: r.co2_saved_kg });
      await load(L);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  if (err) return <Shell><div className="p-6 text-center text-slate-600">{err}</div></Shell>;
  if (!v) return <Shell><div className="p-6 text-center text-slate-500">{t("en", "loading")}</div></Shell>;

  if (v.status === "reviewing") return (
    <Shell>
      <div className="bg-[#0f1916] px-5 pb-6 pt-7 text-white">
        <div className="text-xs font-semibold uppercase tracking-widest text-[#5ee3a8]">{v.dealer}</div>
        <div className="mt-1 text-2xl font-bold">{T("thanks", { name: v.customer_first_name })}</div>
        <div className="text-sm text-slate-300">{T("request", { ro: v.ro_id, vehicle: v.vehicle })}</div>
        {langBar}
      </div>
      <div className="-mt-3 space-y-4 rounded-t-3xl bg-slate-50 px-4 pb-8 pt-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-3">
            <span className="inline-block h-5 w-5 animate-spin rounded-full border-2 border-[#22a971] border-t-transparent" />
            <div className="font-bold text-slate-900">{T("preparing")}</div>
          </div>
          <div className="mt-2 text-sm text-slate-600">{T("checking", { n: v.rooftops ?? 6 })}</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{T("told_us")}</div>
          <div className="mt-1 text-sm text-slate-700">“{v.complaint}”</div>
          {v.suspected && v.suspected.length > 0 ? (
            <>
              <div className="mt-3 flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-slate-400"><Sparkles size={12} /> {T("likely")}</div>
              <div className="mt-1 flex flex-wrap gap-1.5">{v.suspected.map((p, i) => <span key={i} className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-[#17784f]">{partName(L, p)}</span>)}</div>
              <div className="mt-2 text-[11px] text-slate-400">{T("tech_confirms")}</div>
            </>
          ) : <div className="mt-3 text-sm text-slate-500">{T("tech_inspect")}</div>}
        </div>
        <div className="rounded-2xl bg-[#0f1916] p-4 text-white">
          <div className="flex items-center justify-between"><div className="font-bold text-[#5ee3a8]">{T("points", { n: v.green_points })}</div><Leaf className="text-[#5ee3a8]" /></div>
          <div className="text-xs text-slate-400">{T("earn_toward", { reward: v.reward_name })}</div>
        </div>
      </div>
    </Shell>
  );

  const done = v.status === "customer_approved";
  const total = v.lines.reduce((s, l) => s + (l.options.find((o) => o.id === pick[l.line_id])?.price ?? 0), 0);
  const labour = v.lines.reduce((s, l) => s + (l.labour_inr ?? 0), 0);
  const gstP = v.billing?.gst_parts_pct ?? 18, gstL = v.billing?.gst_labour_pct ?? 18;
  const gst = Math.round(total * gstP / 100 + labour * gstL / 100);
  const grand = total + labour + gst;
  const needAck = v.lines.filter((l) => !l.fixed && ["recycled", "remanufactured"].includes(l.options.find((o) => o.id === pick[l.line_id])?.kind ?? ""));
  const missingAck = needAck.some((l) => !acks[l.line_id]);
  const pendingPts = v.lines.reduce((s, l) => s + (l.options.find((o) => o.id === pick[l.line_id])?.green_points ?? 0), 0);
  const pts = v.green_points;
  const toward = pts % v.reward_threshold;
  const rewards = Math.floor(pts / v.reward_threshold);

  return (
    <Shell>
      <div className="bg-[#0f1916] px-5 pb-6 pt-7 text-white">
        <div className="text-xs font-semibold uppercase tracking-widest text-[#5ee3a8]">{v.dealer}</div>
        <div className="mt-1 text-2xl font-bold">{T("hi", { name: v.customer_first_name })}</div>
        <div className="text-sm text-slate-300">{T("estimate", { vehicle: v.vehicle, ro: v.ro_id })}</div>
        {langBar}
      </div>

      <div className="-mt-3 space-y-4 rounded-t-3xl bg-slate-50 px-4 pb-8 pt-5">
        {done && earned && earned.points > 0 && (
          <div className="fade-in rounded-2xl bg-[#17784f] p-4 text-center text-white">
            <div className="text-3xl font-extrabold">{T("earned", { n: earned.points })}</div>
            <div className="text-sm text-emerald-100">{T("avoided", { kg: earned.co2 })}</div>
          </div>
        )}
        {done && (
          <div className="flex items-center gap-2 rounded-2xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800">
            <CheckCircle2 size={18} /> {T("confirmed")}
          </div>
        )}

        {v.lines.map((l) => (
          <div key={l.line_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            {l.inspected && (
              <div className="mb-2 inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600"><Wrench size={11} /> {T("inspected")}</div>
            )}
            {l.fixed ? (
              <>
                <div className="flex items-center justify-between">
                  <div className="text-lg font-bold text-slate-900">{cap(partName(L, l.part))}</div>
                  {l.decision === "WARRANTY"
                    ? <span className="chip bg-violet-100 text-violet-700"><ShieldCheck size={12} /> {l.recall ? T("recall") : T("covered")}</span>
                    : <span className="chip bg-sky-100 text-sky-700"><ShieldAlert size={12} /> {T("safety")}</span>}
                </div>
                <div className="mt-1 text-sm text-slate-600">{l.message}</div>
                <div className="mt-2 text-sm font-semibold text-slate-900">{l.decision === "WARRANTY" ? T("warranty_part", { zero: inr(0) }) : T("new_part", { price: inr(l.options[0].price) })}</div>
              </>
            ) : (
              <>
                <div className="text-lg font-bold text-slate-900">{T("options", { part: L === "en" ? l.part.toLowerCase() : partName(L, l.part), n: l.options.length })}</div>
                <div className="mt-3 space-y-2">
                  {l.options.map((o) => {
                    const on = pick[l.line_id] === o.id;
                    const rec = o.id === l.recommended_id;
                    const green = o.kind !== "new";
                    return (
                      <button key={o.id} disabled={done}
                        onClick={() => setPick({ ...pick, [l.line_id]: o.id })}
                        className={`w-full rounded-xl border-2 p-3 text-left transition ${on ? (green ? "border-[#22a971] bg-emerald-50" : "border-slate-800 bg-slate-50") : "border-slate-200 bg-white"}`}>
                        <div className="flex items-center justify-between">
                          <div className="font-bold text-slate-900">{T(o.kind)}{o.grade ? ` (${T("grade", { g: o.grade })})` : ""} · {inr(o.price)}</div>
                          <div className={`h-5 w-5 rounded-full border-2 ${on ? "border-[#22a971] bg-[#22a971]" : "border-slate-300"}`} />
                        </div>
                        <div className="text-sm text-slate-600">
                          {ready(o.wait_days)} · {T("warranty_m", { n: o.warranty_months })}{green ? ` · ${T("co2_saved", { kg: o.co2_saved_kg })}` : ""}
                        </div>
                        {rec && o.savings_inr > 0 && <div className="mt-1 text-sm font-bold text-[#17784f]">{T("recommended_saves", { amt: inr(o.savings_inr) })}</div>}
                        {rec && o.savings_inr <= 0 && <div className="mt-1 text-sm font-bold text-slate-700">{T("recommended")}</div>}
                        {o.green_points > 0 && <div className="mt-1 text-xs font-semibold text-[#22a971]">{T("plus_points", { n: o.green_points })}</div>}
                        {o.photo && (
                          <div className="mt-2 flex items-center gap-2 rounded-lg bg-white/70 p-1.5">
                            <img src={o.photo} alt="The actual part" className="h-14 w-14 rounded-md object-cover" loading="lazy" />
                            <div className="text-[11px] leading-snug text-slate-600"><b>{T("photo")}</b> {o.ai_summary || T("photo_default")}</div>
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
                {(() => {
                  const o = l.options.find((x) => x.id === pick[l.line_id]);
                  if (!o || done || !["recycled", "remanufactured"].includes(o.kind)) return null;
                  return (
                    <label className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-slate-700">
                      <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[#17784f]" checked={!!acks[l.line_id]}
                        onChange={(e) => setAcks({ ...acks, [l.line_id]: e.target.checked })} />
                      <span>{T("ack", { kind: T(o.kind).toLowerCase(), grade: o.grade ? ` (${T("grade", { g: o.grade })})` : "", n: o.warranty_months })}</span>
                    </label>
                  );
                })()}
                <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-sm text-slate-700">
                  <span className="inline-flex items-center gap-1 font-bold text-[#17784f]"><Sparkles size={13} /> {T("why")}</span> {l.message}
                </div>
              </>
            )}
          </div>
        ))}

        {!done && (
          <div className="sticky bottom-3 rounded-2xl bg-white p-3 shadow-lg ring-1 ring-slate-200">
            <div className="mb-2 space-y-0.5 text-sm">
              <div className="flex justify-between text-slate-500"><span>{T("parts")}</span><span>{inr(total)}</span></div>
              <div className="flex justify-between text-slate-500"><span>{T("labour")}</span><span>{inr(labour)}</span></div>
              <div className="flex justify-between text-slate-500"><span>{T("gst", { p: gstP, tax: region().tax_label })}</span><span>{inr(gst)}</span></div>
              <div className="flex justify-between border-t border-slate-200 pt-1"><span className="font-semibold text-slate-700">{T("grand_total")}</span><span className="text-lg font-bold text-slate-900">{inr(grand)}</span></div>
            </div>
            {missingAck && <div className="mb-2 text-xs text-amber-700">{T("ack_needed")}</div>}
            <button onClick={confirm} disabled={busy || missingAck} className="w-full rounded-xl bg-[#17784f] py-3 text-base font-bold text-white disabled:opacity-60">
              {busy ? T("confirming") : `${T("confirm")}${pendingPts ? ` · +${pendingPts}` : ""}`}
            </button>
          </div>
        )}

        <div className="rounded-2xl bg-[#0f1916] p-4 text-white">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-lg font-bold text-[#5ee3a8]">{T("points", { n: pts })}</div>
              <div className="text-sm text-slate-300">{T("next_reward", { a: toward, b: v.reward_threshold })}</div>
            </div>
            <Leaf className="text-[#5ee3a8]" size={30} />
          </div>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-700">
            <div className="h-full rounded-full bg-[#3ecf8e] transition-all duration-1000" style={{ width: `${(toward / v.reward_threshold) * 100}%` }} />
          </div>
          <div className="mt-2 flex items-center gap-1 text-xs text-slate-400"><Gift size={12} /> {v.reward_name}{rewards > 0 ? ` · ${T("unlocked", { n: rewards })}` : ""}</div>
        </div>

        <div className="text-center text-[11px] text-slate-400">{T("footer")}</div>
      </div>
    </Shell>
  );
}

const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

function Shell({ children }: { children: React.ReactNode }) {
  return <div className="min-h-full bg-slate-50"><div className="mx-auto max-w-md">{children}</div></div>;
}
