import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Leaf, LogIn, ClipboardList, Wrench, Package, ShieldCheck, Factory } from "lucide-react";
import { api, setSession, type Me } from "../api";
import { Spinner } from "../ui";

interface Demo { enabled: boolean; password?: string; users?: { username: string; name: string; role: Me["role"]; role_label: string }[] }

const ROLE_INFO: Record<Me["role"], { icon: any; does: string }> = {
  advisor: { icon: ClipboardList, does: "Runs PartWise, edits part lines, approves estimates" },
  technician: { icon: Wrench, does: "Confirms each part on the car before the quote goes out" },
  parts: { icon: Package, does: "Grades used parts by photo, stocks them, lists supplier stock" },
  oem: { icon: Factory, does: "Carmaker view: reman uptake, catalogue gaps and reliability for its brand only" },
  admin: { icon: ShieldCheck, does: "Everything, plus rules, learned weights, suppliers and reset" },
};

export default function Login() {
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [demo, setDemo] = useState<Demo | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    document.title = "Sign in · PartWise";
    api.get<Demo>("/api/auth/demo").then(setDemo).catch(() => setDemo({ enabled: false }));
  }, []);

  async function signIn(u = username, p = password) {
    setBusy(true); setErr("");
    try {
      const r = await api.post<{ token: string; user: Me }>("/api/auth/login", { username: u, password: p });
      setSession(r.token, r.user);
      nav(r.user.role === "parts" ? "/grade" : r.user.role === "oem" ? "/oem" : r.user.role === "technician" ? "/bay" : "/ros");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="w-full max-w-4xl">
        <div className="mb-6 flex items-center justify-center gap-2">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-mint-500 text-slate-900"><Leaf size={22} strokeWidth={2.5} /></div>
          <div className="text-3xl font-extrabold tracking-tight">Part<span className="text-mint-400">Wise</span></div>
        </div>
        <div className="grid gap-4 md:grid-cols-[1fr_1.2fr]">
          <form className="card space-y-3 p-6" onSubmit={(e) => { e.preventDefault(); signIn(); }}>
            <div className="text-lg font-bold">Staff sign-in</div>
            <div className="text-sm text-slate-500">Customers don't need an account: they use the booking page and the link we text them.</div>
            <label className="block"><div className="label mb-1">Username</div>
              <input className="input" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
            <label className="block"><div className="label mb-1">Password</div>
              <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            {err && <div className="rounded-lg bg-red-500/10 p-2 text-sm text-red-700">{err}</div>}
            <button disabled={busy || !username || !password} className="btn-primary w-full py-2.5">{busy ? <Spinner /> : <LogIn size={16} />} Sign in</button>
            <a href="/book" className="block text-center text-xs text-mint-300 hover:underline">I'm a customer: book a service →</a>
          </form>

          {demo?.enabled && demo.users && (
            <div className="card p-6">
              <div className="text-lg font-bold">Demo accounts</div>
              <div className="mb-3 text-sm text-slate-500">Each role sees and can do different things. Password for all: <code className="rounded bg-ink-800 px-1.5 py-0.5 text-mint-300">{demo.password}</code></div>
              <div className="space-y-2">
                {demo.users.map((u) => {
                  const I = ROLE_INFO[u.role].icon;
                  return (
                    <button key={u.username} disabled={busy} onClick={() => signIn(u.username, demo.password!)}
                      className="flex w-full items-center gap-3 rounded-xl border border-ink-700 p-3 text-left transition hover:border-mint-500 hover:bg-ink-850">
                      <div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-ink-800 text-mint-300"><I size={17} /></div>
                      <div className="min-w-0 flex-1">
                        <div className="font-semibold">{u.name} <span className="text-xs font-normal text-slate-500">· {u.role_label} · <code>{u.username}</code></span></div>
                        <div className="text-xs text-slate-500">{ROLE_INFO[u.role].does}</div>
                      </div>
                      <LogIn size={15} className="text-slate-500" />
                    </button>
                  );
                })}
              </div>
              <div className="mt-3 text-[11px] text-slate-500">In a Tekion deployment, staff sign in with their ARC account and roles instead.</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
