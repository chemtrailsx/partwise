import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, BellOff, X, CalendarPlus, Wrench, Eye, CheckCircle2, Send, RotateCcw } from "lucide-react";
import { api, currentUser } from "../api";

interface Alert { id: number; ts: string; ro_id: string | null; event: string; text: string }

const ICON: Record<string, any> = {
  ONLINE_BOOKING: CalendarPlus, INSPECTION_COMPLETED: Wrench, CUSTOMER_VIEWED: Eye,
  CUSTOMER_CONFIRMED: CheckCircle2, ADVISOR_APPROVED: Send, CLAIM_LOGGED: RotateCcw,
};
const TONE: Record<string, string> = {
  CUSTOMER_CONFIRMED: "border-mint-500 bg-mint-500/10", CUSTOMER_VIEWED: "border-malibu-400 bg-malibu-400/10",
  ONLINE_BOOKING: "border-amber-400 bg-amber-50", INSPECTION_COMPLETED: "border-mint-500 bg-white",
};
// What each role wants to hear about.
const FOR_ROLE: Record<string, string[]> = {
  advisor: ["ONLINE_BOOKING", "INSPECTION_COMPLETED", "CUSTOMER_VIEWED", "CUSTOMER_CONFIRMED", "CLAIM_LOGGED"],
  technician: ["ONLINE_BOOKING", "ADVISOR_APPROVED", "CLAIM_LOGGED"],
  admin: ["ONLINE_BOOKING", "INSPECTION_COMPLETED", "CUSTOMER_VIEWED", "CUSTOMER_CONFIRMED", "CLAIM_LOGGED"],
};
const MUTE_KEY = "pw_alerts_muted";

function readMuted(): boolean {
  try { return localStorage.getItem(MUTE_KEY) === "1"; } catch { return false; }
}

/** A short two-note chime, generated in the browser (no audio file needed). */
function chime() {
  try {
    const ctx = new (window.AudioContext || (window as any).webkitAudioContext)();
    [660, 880].forEach((f, i) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f; o.type = "sine";
      g.gain.setValueAtTime(0.0001, ctx.currentTime + i * 0.14);
      g.gain.exponentialRampToValueAtTime(0.15, ctx.currentTime + i * 0.14 + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + i * 0.14 + 0.3);
      o.connect(g).connect(ctx.destination);
      o.start(ctx.currentTime + i * 0.14); o.stop(ctx.currentTime + i * 0.14 + 0.32);
    });
    setTimeout(() => ctx.close(), 800);
  } catch { /* sound is optional */ }
}

/** Live alerts for the service desk: pops up when something happens on a job, with an optional chime. */
export default function AlertCenter() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [muted, setMuted] = useState(readMuted());
  const cursor = useRef<number | null>(null);
  const role = currentUser()?.role ?? "advisor";
  const wanted = FOR_ROLE[role] ?? FOR_ROLE.advisor;

  useEffect(() => {
    let stop = false;
    async function poll() {
      if (document.hidden) return;
      try {
        const r = await api.get<{ last_id: number; events: Alert[] }>(`/api/events${cursor.current !== null ? `?after=${cursor.current}` : ""}`);
        const fresh = cursor.current === null ? [] : r.events.filter((e) => wanted.includes(e.event));
        cursor.current = r.last_id;
        if (!stop && fresh.length) {
          setAlerts((a) => [...fresh.reverse(), ...a].slice(0, 4));
          if (!readMuted()) chime();
          fresh.forEach((e) => setTimeout(() => setAlerts((a) => a.filter((x) => x.id !== e.id)), 12000));
        }
      } catch { /* offline for a moment: try again next tick */ }
    }
    poll();
    const t = setInterval(poll, 4000);
    return () => { stop = true; clearInterval(t); };
  }, []);

  function toggleMute() {
    const m = !muted;
    setMuted(m);
    try { localStorage.setItem(MUTE_KEY, m ? "1" : "0"); } catch { /* ignore */ }
  }

  return (
    <div className="pointer-events-none fixed right-3 top-20 z-50 flex w-80 max-w-[calc(100vw-1.5rem)] md:right-4 md:top-4 flex-col items-end gap-2 print:hidden">
      <button onClick={toggleMute} title={muted ? "Alert sound off" : "Alert sound on"}
        className="pointer-events-auto rounded-full border border-ink-600 bg-white p-2 text-slate-500 shadow-sm hover:text-slate-900">
        {muted ? <BellOff size={15} /> : <Bell size={15} />}
      </button>
      {alerts.map((a) => {
        const I = ICON[a.event] ?? Bell;
        return (
          <div key={a.id} className={`fade-in pointer-events-auto w-full rounded-xl border-l-4 p-3 shadow-lg ${TONE[a.event] ?? "border-ink-600 bg-white"} bg-white`}>
            <div className="flex items-start gap-2">
              <I size={16} className="mt-0.5 shrink-0 text-mint-600" />
              <div className="min-w-0 flex-1 text-sm text-slate-800">
                {a.text}
                {a.ro_id && <Link to={a.event === "ONLINE_BOOKING" && role === "technician" ? "/bay" : `/ros/${a.ro_id}`}
                  onClick={() => setAlerts((x) => x.filter((y) => y.id !== a.id))}
                  className="mt-1 block text-xs font-semibold text-mint-600 hover:underline">Open {a.ro_id} →</Link>}
              </div>
              <button onClick={() => setAlerts((x) => x.filter((y) => y.id !== a.id))} className="text-slate-400 hover:text-slate-700"><X size={14} /></button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
