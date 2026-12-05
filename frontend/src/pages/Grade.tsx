import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Camera, Sparkles, ShieldAlert, AlertTriangle, CheckCircle2, X, PackagePlus, ImagePlus } from "lucide-react";
import { api, can, type Meta, type Part } from "../api";
import { inr, Spinner, region } from "../ui";

interface Check { rule: string; level: "block" | "warn"; text: string }
interface Grading {
  ai_grade: string; grade: string; confidence: number; detected_part: string; matches_stated_part: boolean | null;
  defects: string[]; positives: string[]; summary: string; photo_quality: string; retake_advice: string;
  checks: Check[]; needs_human_check: boolean; sellable: boolean; model: string;
  suggestion: { price: number; warranty_months: number; price_share_of_new: number } | null;
}
interface Graded {
  id: number; part_name: string; rooftop: string; condition: string; grade: string; price: number; new_price: number;
  qty: number; photo: string; created_at: string; grading: { ai_grade?: string; confidence?: number; summary?: string };
}

const GRADE_STYLE: Record<string, string> = {
  A: "bg-mint-500 text-slate-900", B: "bg-malibu-400 text-slate-900", C: "bg-amber-400 text-slate-900", REJECT: "bg-red-500 text-white",
};
const GRADE_TEXT: Record<string, string> = {
  A: "Like new", B: "Minor cosmetic wear", C: "Worn but working", REJECT: "Not fit to sell",
};

/** Shrink a photo in the browser so uploads stay small and fast on mobile data. */
function shrink(file: File, max = 1024): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * scale);
      c.height = Math.round(img.height * scale);
      c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
      resolve(c.toDataURL("image/jpeg", 0.82));
      URL.revokeObjectURL(img.src);
    };
    img.onerror = () => reject(new Error("That file isn't an image we can read"));
    img.src = URL.createObjectURL(file);
  });
}

export default function Grade() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [parts, setParts] = useState<Part[]>([]);
  const [partId, setPartId] = useState("ALT-2290");
  const [rooftop, setRooftop] = useState("KOR");
  const [condition, setCondition] = useState<"recycled" | "remanufactured">("recycled");
  const [source, setSource] = useState("Trade-in salvage");
  const [photos, setPhotos] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [g, setG] = useState<Grading | null>(null);
  const [final, setFinal] = useState({ grade: "B", price: 0, warranty_months: 6 });
  const [stocked, setStocked] = useState<number | null>(null);
  const [recent, setRecent] = useState<Graded[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  const loadRecent = () => api.get<Graded[]>("/api/graded").then(setRecent).catch(() => {});
  useEffect(() => {
    api.get<Meta>("/api/meta").then(setMeta);
    api.get<Part[]>("/api/catalog").then(setParts);
    loadRecent();
  }, []);

  const part = parts.find((p) => p.id === partId);

  async function addFiles(files: FileList | null) {
    if (!files) return;
    setErr("");
    try {
      const next = [...photos];
      for (const f of Array.from(files).slice(0, 3 - photos.length)) next.push(await shrink(f));
      setPhotos(next);
      setG(null);
      setStocked(null);
    } catch (e: any) { setErr(e.message); }
  }

  async function runGrade() {
    setBusy(true); setErr(""); setG(null); setStocked(null);
    try {
      const r = await api.post<Grading>("/api/grade", { part_id: partId, condition, images: photos });
      setG(r);
      if (r.sellable && r.suggestion) setFinal({ grade: r.grade, price: r.suggestion.price, warranty_months: r.suggestion.warranty_months });
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  async function stock() {
    if (!g) return;
    setBusy(true); setErr("");
    try {
      const r = await api.post<{ inventory_id: number }>("/api/inventory", {
        rooftop_id: rooftop, part_id: partId, condition, grade: final.grade, price: final.price,
        warranty_months: final.warranty_months, source, photo: photos[0], grading: g,
      });
      setStocked(r.inventory_id);
      loadRecent();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  function reset() { setPhotos([]); setG(null); setStocked(null); setErr(""); }

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">Parts department · intake of used parts</div>
        <h1 className="mt-1 text-3xl font-extrabold">Photo grading</h1>
        <p className="mt-1 text-slate-500">Photograph a trade-in or salvaged part. AI grades its condition, the dealer's rules decide whether it can be sold, and you confirm before it goes into stock.</p>
      </div>

      {meta && !meta.vision && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800">Photo grading needs an AI key with a vision model (Groq or Gemini). It isn't available right now.</div>
      )}

      <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
        {/* Left: capture */}
        <div className="card space-y-4 p-5">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block"><div className="label mb-1">Part</div>
              <select className="input" value={partId} onChange={(e) => { setPartId(e.target.value); setG(null); }}>
                {parts.map((p) => <option key={p.id} value={p.id}>{p.name}{p.safety_critical ? " · safety" : ""}</option>)}
              </select>
            </label>
            <label className="block"><div className="label mb-1">Store</div>
              <select className="input" value={rooftop} onChange={(e) => setRooftop(e.target.value)}>
                {meta?.rooftops.map((r) => <option key={r.id} value={r.id}>{r.short}</option>)}
              </select>
            </label>
            <label className="block"><div className="label mb-1">Type</div>
              <select className="input" value={condition} onChange={(e) => { setCondition(e.target.value as any); setG(null); }}>
                <option value="recycled">Recycled (tested used)</option>
                <option value="remanufactured">Remanufactured</option>
              </select>
            </label>
            <label className="block"><div className="label mb-1">Where it came from</div>
              <select className="input" value={source} onChange={(e) => setSource(e.target.value)}>
                {["Trade-in salvage", "Insurance write-off", "Reman exchange programme", "Supplier return"].map((s) => <option key={s}>{s}</option>)}
              </select>
            </label>
          </div>
          {part?.safety_critical ? (
            <div className="flex items-center gap-2 rounded-xl bg-malibu-400/10 p-3 text-xs text-malibu-700"><ShieldAlert size={14} /> Safety-critical part: it can be graded, but it will never be stocked for fitting.</div>
          ) : null}

          <div>
            <div className="label mb-2">Photos (up to 3: front, back, close-up of any damage)</div>
            <div className="grid grid-cols-3 gap-3">
              {photos.map((p, i) => (
                <div key={i} className="relative aspect-square overflow-hidden rounded-xl border border-ink-600">
                  <img src={p} className="h-full w-full object-cover" alt={`Photo ${i + 1}`} />
                  <button onClick={() => { setPhotos(photos.filter((_, j) => j !== i)); setG(null); }} className="absolute right-1 top-1 rounded-full bg-ink-850/80 p-1"><X size={12} /></button>
                </div>
              ))}
              {photos.length < 3 && (
                <button onClick={() => fileRef.current?.click()} className="flex aspect-square flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-ink-600 text-xs text-slate-500 hover:border-mint-500 hover:text-mint-300">
                  {photos.length ? <ImagePlus size={22} /> : <Camera size={22} />}{photos.length ? "Add another" : "Take or upload"}
                </button>
              )}
            </div>
            <input ref={fileRef} type="file" accept="image/*" capture="environment" multiple className="hidden"
              onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
          </div>

          {!can("parts") && <div className="rounded-xl bg-amber-500/10 p-2 text-xs text-amber-800">Sign in as the parts clerk to grade and stock parts.</div>}
          <button onClick={runGrade} disabled={busy || !photos.length || !meta?.vision || !can("parts")} className="btn-primary w-full py-3 text-base">
            {busy && !g ? <Spinner /> : <Sparkles size={18} />} Grade with AI
          </button>
          {err && <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700">{err}</div>}
        </div>

        {/* Right: result */}
        <div className="space-y-4">
          {!g && (
            <div className="card flex h-full min-h-[260px] flex-col items-center justify-center p-6 text-center text-sm text-slate-500">
              <Camera size={30} className="mb-2 text-slate-600" />
              The AI checks for wear, rust, cracks and damage, grades the part A, B, C or Reject, and suggests a fair price and warranty.
            </div>
          )}
          {g && (
            <div className="card fade-in p-5">
              <div className="flex items-start gap-4">
                <div className={`grid h-16 w-16 shrink-0 place-items-center rounded-2xl text-2xl font-extrabold ${GRADE_STYLE[g.grade]}`}>{g.grade === "REJECT" ? "✕" : g.grade}</div>
                <div className="min-w-0">
                  <div className="text-lg font-bold">{g.grade === "REJECT" ? "Rejected" : `Grade ${g.grade}`} · {GRADE_TEXT[g.grade]}</div>
                  <div className="text-xs text-slate-500">AI saw: {g.detected_part} · {g.model}</div>
                  <div className="mt-2 flex items-center gap-2 text-xs">
                    <span className="text-slate-500">Confidence</span>
                    <div className="h-1.5 w-28 rounded-full bg-ink-800"><div className="h-full rounded-full bg-mint-500" style={{ width: `${g.confidence * 100}%` }} /></div>
                    <span>{Math.round(g.confidence * 100)}%</span>
                    {g.ai_grade !== g.grade && <span className="chip bg-red-500/20 text-red-700">AI said {g.ai_grade}, rules overruled</span>}
                  </div>
                </div>
              </div>
              <p className="mt-3 text-sm text-slate-800">{g.summary}</p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <div className="label mb-1">Issues found</div>
                  {g.defects.length ? g.defects.map((d, i) => <div key={i} className="text-sm text-red-700">• {d}</div>) : <div className="text-sm text-slate-500">None visible</div>}
                </div>
                <div>
                  <div className="label mb-1">Good signs</div>
                  {g.positives.length ? g.positives.map((d, i) => <div key={i} className="text-sm text-mint-300">• {d}</div>) : <div className="text-sm text-slate-500">—</div>}
                </div>
              </div>
              {g.checks.length > 0 && (
                <div className="mt-3 space-y-1.5">
                  {g.checks.map((k, i) => (
                    <div key={i} className={`flex items-start gap-2 rounded-lg p-2 text-xs ${k.level === "block" ? "bg-red-500/10 text-red-700" : "bg-amber-500/10 text-amber-800"}`}>
                      {k.level === "block" ? <ShieldAlert size={13} className="mt-0.5 shrink-0" /> : <AlertTriangle size={13} className="mt-0.5 shrink-0" />}
                      <span><b>{k.rule}</b> · {k.text}</span>
                    </div>
                  ))}
                </div>
              )}
              {g.retake_advice && <div className="mt-2 text-xs text-slate-500">📷 {g.retake_advice}</div>}

              {g.sellable && g.suggestion && stocked === null && (
                <div className="mt-4 rounded-xl border border-ink-700 p-4">
                  <div className="label mb-2">Confirm and add to stock</div>
                  <div className="grid grid-cols-3 gap-3">
                    <label className="block"><div className="mb-1 text-xs text-slate-500">Final grade</div>
                      <select className="input" value={final.grade} onChange={(e) => setFinal({ ...final, grade: e.target.value })}>
                        {["A", "B", "C"].map((x) => <option key={x}>{x}</option>)}
                      </select>
                    </label>
                    <label className="block"><div className="mb-1 text-xs text-slate-500">Price {region().symbol}</div>
                      <input type="number" className="input" value={final.price} onChange={(e) => setFinal({ ...final, price: +e.target.value })} />
                    </label>
                    <label className="block"><div className="mb-1 text-xs text-slate-500">Warranty (mo)</div>
                      <input type="number" className="input" value={final.warranty_months} onChange={(e) => setFinal({ ...final, warranty_months: +e.target.value })} />
                    </label>
                  </div>
                  <div className="mt-2 text-xs text-slate-500">
                    Suggested {inr(g.suggestion.price)} ({Math.round(g.suggestion.price_share_of_new * 100)}% of new {part ? inr(part.new_price) : ""}) and {g.suggestion.warranty_months} months.
                    {final.grade !== g.grade && " You changed the grade: both grades go to the audit log."}
                  </div>
                  <button onClick={stock} disabled={busy || final.price <= 0} className="btn-primary mt-3 w-full">{busy ? <Spinner /> : <PackagePlus size={16} />} Add to stock with photo</button>
                </div>
              )}
              {stocked !== null && (
                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-mint-600 bg-mint-500/10 p-3 text-sm text-mint-200">
                  <span className="flex items-center gap-2"><CheckCircle2 size={16} /> In stock. PartWise can now recommend it, with this photo, to every store.</span>
                  <button onClick={reset} className="btn-ghost text-xs">Grade another part</button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="font-bold">Recently graded parts</div>
          <Link to="/network" className="text-xs text-mint-300 hover:underline">See all stock →</Link>
        </div>
        {recent.length === 0 && <div className="text-sm text-slate-500">Nothing graded yet.</div>}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {recent.map((r) => (
            <div key={r.id} className="overflow-hidden rounded-xl border border-ink-700">
              <img src={r.photo} className="h-32 w-full object-cover" alt={r.part_name} loading="lazy" />
              <div className="p-3 text-sm">
                <div className="flex items-center justify-between"><span className="font-semibold">{r.part_name}</span><span className={`chip ${GRADE_STYLE[r.grade]}`}>{r.grade}</span></div>
                <div className="text-xs text-slate-500">{r.rooftop} · {r.condition} · {inr(r.price)}{r.qty < 1 ? " · sold" : ""}</div>
                {r.grading.ai_grade && r.grading.ai_grade !== r.grade && <div className="text-[11px] text-amber-800">AI said {r.grading.ai_grade}; clerk set {r.grade}</div>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
