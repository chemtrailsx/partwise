import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Camera, Car, CheckCircle2, Mic, Plus, Search, Square, Trash2, Wrench, Loader2 } from "lucide-react";
import { api, type Part, type RO } from "../api";
import { odo, Spinner } from "../ui";

interface BayItem {
  ro_id: string; vehicle: string; km: number; complaint: string; source: string | null;
  awaiting_inspection: boolean; lines: number; pending_lines: number; created_at: string; photos: number;
}

function shrink(file: File, max = 1024): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
      resolve(c.toDataURL("image/jpeg", 0.8));
      URL.revokeObjectURL(img.src);
    };
    img.onerror = () => reject(new Error("That file isn't an image"));
    img.src = URL.createObjectURL(file);
  });
}

/** Match spoken words to catalogue part names (the technician picks; nothing is added automatically). */
function matchParts(text: string, parts: Part[]): Part[] {
  const words = text.toLowerCase().replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter((w) => w.length > 2);
  return parts
    .map((p) => {
      const name = p.name.toLowerCase();
      const score = words.reduce((s, w) => s + (name.includes(w) ? (w.length > 4 ? 2 : 1) : 0), 0);
      return { p, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
    .map((x) => x.p);
}

/** Bay mode: the technician's phone screen at the car. */
export default function Bay() {
  const [items, setItems] = useState<BayItem[] | null>(null);
  const [ro, setRo] = useState<RO | null>(null);
  const load = () => api.get<BayItem[]>("/api/bay").then(setItems);
  useEffect(() => {
    load();
    const t = setInterval(() => { if (!ro) load(); }, 6000);
    return () => clearInterval(t);
  }, [ro]);

  if (ro) return <BayJob ro={ro} onRo={setRo} onBack={() => { setRo(null); load(); }} />;

  return (
    <div className="fade-in mx-auto max-w-xl space-y-4">
      <div>
        <div className="label">Technician · at the car</div>
        <h1 className="mt-1 flex items-center gap-2 text-3xl font-extrabold"><Wrench className="text-mint-600" /> Bay mode</h1>
        <p className="mt-1 text-slate-500">Cars waiting for you. Tap one, photograph the fault, add the parts it needs, confirm, done.</p>
      </div>
      {!items && <div className="text-slate-500">Loading…</div>}
      {items?.length === 0 && <div className="card p-6 text-center text-slate-500"><CheckCircle2 className="mx-auto mb-2 text-mint-600" /> Nothing waiting. New bookings appear here by themselves.</div>}
      {items?.map((i) => (
        <button key={i.ro_id} onClick={() => api.get<RO>(`/api/ros/${i.ro_id}`).then(setRo)}
          className="card flex w-full items-center gap-4 p-4 text-left transition hover:border-mint-500">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-ink-850 text-mint-600"><Car size={26} /></div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-lg font-bold">{i.vehicle}</span>
              {i.awaiting_inspection
                ? <span className="chip bg-amber-100 text-amber-800">NEEDS INSPECTION</span>
                : <span className="chip bg-malibu-400/20 text-malibu-700">{i.pending_lines} TO CONFIRM</span>}
            </div>
            <div className="text-sm text-slate-500">{i.ro_id} · {odo(i.km)}{i.photos ? ` · ${i.photos} photo${i.photos > 1 ? "s" : ""}` : ""}</div>
            <div className="truncate text-sm text-slate-700">“{i.complaint}”</div>
          </div>
        </button>
      ))}
    </div>
  );
}

const CHECKS: [string, string][] = [["diagnosis", "Fault confirmed on the car"], ["fitment", "Part fits this car"]];

function BayJob({ ro, onRo, onBack }: { ro: RO; onRo: (r: RO) => void; onBack: () => void }) {
  const [parts, setParts] = useState<Part[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [heard, setHeard] = useState<{ text: string; matches: Part[] } | null>(null);
  const [rec, setRec] = useState<"idle" | "rec" | "work">("idle");
  const [note, setNote] = useState("");
  const [checks, setChecks] = useState<Record<number, Record<string, boolean>>>({});
  const fileRef = useRef<HTMLInputElement>(null);
  const mr = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);

  useEffect(() => { api.get<Part[]>("/api/catalog").then(setParts); }, []);

  async function act(fn: () => Promise<RO>) {
    setBusy(true); setErr("");
    try { onRo(await fn()); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  const addPart = (id: string) => act(() => api.post<RO>(`/api/ros/${ro.id}/lines`, { part_id: id })).then(() => { setQ(""); setHeard(null); });

  async function photo(files: FileList | null) {
    if (!files?.[0]) return;
    const img = await shrink(files[0]);
    await act(() => api.post<RO>(`/api/ros/${ro.id}/photos`, { image: img, note }));
    setNote("");
  }

  async function speak() {
    if (rec === "rec") { mr.current?.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const r = new MediaRecorder(stream);
      chunks.current = [];
      r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      r.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRec("work");
        try {
          const blob = new Blob(chunks.current, { type: r.mimeType || "audio/webm" });
          const res = await fetch("/api/transcribe", { method: "POST", headers: { "Content-Type": blob.type }, body: blob });
          const j = await res.json();
          if (!res.ok) throw new Error(j.detail || "Couldn't hear that");
          setHeard({ text: j.text, matches: matchParts(j.english || j.text, parts) });
        } catch (e: any) { setErr(e.message); } finally { setRec("idle"); }
      };
      r.start(); mr.current = r; setRec("rec");
    } catch { setErr("Microphone blocked: type the part name instead."); }
  }

  const found = q.trim().length > 1 ? parts.filter((p) => p.name.toLowerCase().includes(q.toLowerCase())).slice(0, 6) : [];
  const allConfirmed = ro.lines.length > 0 && ro.lines.every((l) => l.tech_status === "confirmed");

  return (
    <div className="fade-in mx-auto max-w-xl space-y-4">
      <button onClick={onBack} className="inline-flex items-center gap-1 text-sm text-slate-500"><ArrowLeft size={15} /> All cars</button>
      <div className="card p-4">
        <div className="text-xl font-extrabold">{ro.vehicle.year} {ro.vehicle.make_model}</div>
        <div className="text-sm text-slate-500">{ro.id} · {odo(ro.vehicle.km)}</div>
        <div className="mt-2 rounded-xl bg-ink-850 p-3 text-sm">“{ro.complaint}”</div>
      </div>

      {/* 1. Photo of the fault */}
      <div className="card p-4">
        <div className="mb-2 font-bold">1 · Photo of the fault</div>
        <div className="flex gap-2">
          <input className="input" placeholder="Short note, e.g. terminal corroded" value={note} onChange={(e) => setNote(e.target.value)} />
          <button onClick={() => fileRef.current?.click()} disabled={busy} className="btn-primary shrink-0 px-4 py-3"><Camera size={20} /></button>
        </div>
        <input ref={fileRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => { photo(e.target.files); e.target.value = ""; }} />
        {!!ro.photos?.length && (
          <div className="mt-3 grid grid-cols-3 gap-2">{ro.photos.map((p) => (
            <a key={p.id} href={p.url} target="_blank" rel="noreferrer" className="block overflow-hidden rounded-xl border border-ink-700">
              <img src={p.url} alt={p.note || "Inspection photo"} className="h-24 w-full object-cover" />
              {p.note && <div className="truncate px-1.5 py-1 text-[11px] text-slate-600">{p.note}</div>}
            </a>
          ))}</div>
        )}
      </div>

      {/* 2. Parts the car needs */}
      <div className="card p-4">
        <div className="mb-2 font-bold">2 · Parts this car needs</div>
        <div className="flex gap-2">
          <div className="relative flex-1"><Search size={15} className="absolute left-3 top-3 text-slate-400" />
            <input className="input py-2.5 pl-9" placeholder="Type a part, e.g. starter" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <button onClick={speak} disabled={rec === "work"} className={`btn shrink-0 px-4 ${rec === "rec" ? "bg-red-600 text-white" : "btn-ghost"}`}>
            {rec === "work" ? <Loader2 size={18} className="animate-spin" /> : rec === "rec" ? <Square size={18} /> : <Mic size={18} />}
          </button>
        </div>
        {found.length > 0 && <div className="mt-2 flex flex-wrap gap-2">{found.map((p) => (
          <button key={p.id} disabled={busy} onClick={() => addPart(p.id)} className="btn-ghost px-3 py-2 text-sm"><Plus size={14} /> {p.name}</button>
        ))}</div>}
        {heard && (
          <div className="mt-2 rounded-xl bg-ink-850 p-3 text-sm">
            <div className="text-slate-500">Heard: “{heard.text}”</div>
            {heard.matches.length
              ? <div className="mt-2 flex flex-wrap gap-2">{heard.matches.map((p) => <button key={p.id} disabled={busy} onClick={() => addPart(p.id)} className="btn-primary px-3 py-2 text-sm"><Plus size={14} /> {p.name}</button>)}</div>
              : <div className="mt-1 text-amber-700">No catalogue part matched. Type it instead.</div>}
          </div>
        )}

        <div className="mt-3 space-y-2">
          {ro.lines.length === 0 && <div className="text-sm text-slate-500">No parts yet.</div>}
          {ro.lines.map((l) => {
            const done = l.tech_status === "confirmed";
            const c = checks[l.id] ?? {};
            return (
              <div key={l.id} className={`rounded-xl border p-3 ${done ? "border-mint-500 bg-mint-500/5" : "border-ink-700"}`}>
                <div className="flex items-center justify-between gap-2">
                  <div className="font-semibold">{l.part_name}{l.safety_critical ? <span className="ml-1 text-xs text-sky-700">· safety</span> : null}</div>
                  {done ? <span className="chip bg-mint-500/15 text-mint-700"><CheckCircle2 size={12} /> Confirmed</span>
                    : <button disabled={busy} title="Not needed" onClick={() => act(() => api.post<RO>(`/api/ros/${ro.id}/lines/${l.id}/inspect`, { status: "not_needed", checks: {} }))} className="text-slate-400 hover:text-red-600"><Trash2 size={17} /></button>}
                </div>
                {!done && (
                  <div className="mt-2 grid grid-cols-2 gap-2">
                    {CHECKS.map(([k, label]) => (
                      <button key={k} onClick={() => setChecks({ ...checks, [l.id]: { ...c, [k]: !c[k] } })}
                        className={`rounded-xl border-2 px-2 py-3 text-sm font-semibold ${c[k] ? "border-mint-500 bg-mint-500/10 text-mint-700" : "border-ink-700 text-slate-600"}`}>
                        {c[k] ? "✓ " : ""}{label}
                      </button>
                    ))}
                    <button disabled={busy || !c.diagnosis} onClick={() => act(() => api.post<RO>(`/api/ros/${ro.id}/lines/${l.id}/inspect`, { status: "confirmed", checks: c }))}
                      className="btn-primary col-span-2 py-3">Confirm {l.part_name.toLowerCase()}</button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* 3. Done */}
      {ro.awaiting_inspection && (
        <button disabled={busy || !ro.lines.length} onClick={() => act(() => api.post<RO>(`/api/ros/${ro.id}/inspection-complete`))} className="btn-primary w-full py-4 text-lg">
          {busy ? <Spinner /> : <CheckCircle2 size={20} />} 3 · Inspection complete
        </button>
      )}
      {!ro.awaiting_inspection && allConfirmed && (
        <div className="card flex items-center gap-2 border-mint-500 p-4 text-mint-700"><CheckCircle2 /> All done: the advisor can now prepare the estimate.</div>
      )}
      {err && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{err}</div>}
    </div>
  );
}
