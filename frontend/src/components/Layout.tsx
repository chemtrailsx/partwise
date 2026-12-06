import { useEffect, useState } from "react";
import { Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ClipboardList, LayoutDashboard, Network, SlidersHorizontal, ScrollText, RotateCcw, Leaf, Smartphone, Camera, Store, FileText, LogOut, UserCircle2, Lightbulb, Calculator, ClipboardCheck, Presentation, Wrench, ShieldCheck, Factory } from "lucide-react";
import { canView, homePath } from "../access";
import AlertCenter from "./AlertCenter";
import { api, can, clearSession, currentToken, currentUser, setSession, type Me, type Meta } from "../api";

const NAV = [
  { to: "/bay", label: "Bay mode", icon: Wrench },
  { to: "/oem", label: "Carmaker portal", icon: Factory },
  { to: "/ros", label: "Advisor Console", icon: ClipboardList },
  { to: "/dashboard", label: "Impact Dashboard", icon: LayoutDashboard },
  { to: "/network", label: "Parts Network", icon: Network },
  { to: "/grade", label: "Photo Grading", icon: Camera },
  { to: "/marketplace", label: "Marketplace", icon: Store },
  { to: "/report", label: "ESG Report", icon: FileText },
  { to: "/rules", label: "Rules & What-if", icon: SlidersHorizontal },
  { to: "/audit", label: "Audit Log", icon: ScrollText },
  { to: "/warranty", label: "Warranty & reliability", icon: ShieldCheck },
  { to: "/how", label: "How it works", icon: Lightbulb },
  { to: "/roi", label: "ROI calculator", icon: Calculator },
];

export default function Layout() {
  const [meta, setMeta] = useState<Meta | null>(null);
  useEffect(() => {
    document.documentElement.style.fontSize = meta?.presenter ? "17px" : "";
  }, [meta?.presenter]);
  const [resetting, setResetting] = useState(false);
  const [demoUsers, setDemoUsers] = useState<{ username: string; name: string; role_label: string }[]>([]);
  const nav = useNavigate();
  const loc = useLocation();
  const me = currentUser();

  useEffect(() => {
    api.get<Meta>("/api/meta").then(setMeta).catch(() => setMeta(null));
    api.get<{ enabled: boolean; users?: any[] }>("/api/auth/demo").then((d) => setDemoUsers(d.enabled ? d.users ?? [] : [])).catch(() => {});
  }, []);

  if (!currentToken()) return <Navigate to="/login" replace />;
  if (!canView(loc.pathname)) return <Navigate to={homePath()} replace />;  // a page that is not this role's

  async function switchTo(username: string) {
    const r = await api.post<{ token: string; user: Me }>("/api/auth/switch", { username });
    setSession(r.token, r.user);
    window.location.reload();
  }
  function signOut() {
    clearSession();
    nav("/login");
  }

  async function reset(regionCode: string) {
    const label = regionCode === "US" ? "a US dealer group (Dallas–Fort Worth, $, miles, English/Spanish)" : "an Indian dealer group (Bengaluru, ₹, km, English/Hindi/Kannada)";
    if (!confirm(`Reset the demo as ${label}? Repair orders, choices and rule edits go back to the starting data. Survey answers are kept.`)) return;
    setResetting(true);
    await api.post(`/api/admin/reset?region=${regionCode}`);
    setResetting(false);
    nav("/ros");
    window.location.reload();
  }
  async function togglePresenter() {
    await api.post(`/api/admin/presenter?on=${!meta?.presenter}`);
    window.location.reload();
  }
  const presenter = !!meta?.presenter;
  const allowed = NAV.filter((n) => canView(n.to));
  const shown = allowed;

  return (
    <div className="flex min-h-full">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col overflow-y-auto overscroll-contain border-r border-ink-700 bg-ink-850 p-4 md:flex print:!hidden">
        <div className="mb-1 flex items-center gap-2 px-2">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-mint-500 text-slate-900"><Leaf size={18} strokeWidth={2.5} /></div>
          <div className="text-xl font-extrabold tracking-tight">Part<span className="text-mint-400">Wise</span></div>
        </div>
        <div className="mb-6 px-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-500">for Tekion ARC</div>
        <nav className="flex flex-col gap-1">
          {shown.map(({ to, label, icon: I }) => (
            <NavLink key={to} to={to}
              className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition ${isActive ? "bg-mint-500/15 text-mint-300" : "text-slate-700 hover:bg-ink-800"}`}>
              <I size={17} /> {label}
            </NavLink>
          ))}
        </nav>
        <a href="/book" target="_blank" className="mt-4 flex items-center gap-3 rounded-xl border border-dashed border-mint-700 px-3 py-2 text-sm font-medium text-mint-300 hover:bg-mint-500/10">
          <Smartphone size={17} /> Customer booking page ↗
        </a>
        <a href="/survey" target="_blank" className="mt-1.5 flex items-center gap-3 rounded-xl px-3 py-1.5 text-xs text-slate-500 hover:bg-ink-800">
          <ClipboardCheck size={15} /> Validation survey ↗
        </a>
        <div className="mt-auto space-y-3 pt-4">
          {meta && (
            <div className="rounded-xl border border-ink-700 p-3 text-xs text-slate-500">
              <div className="font-semibold text-slate-800">{meta.dealer_group} <span className="text-slate-500">· {meta.region?.code === "US" ? "US" : "India"}</span></div>
              <div>Rooftop: {meta.home.short}</div>
            </div>
          )}
          {me && (
            <div className="rounded-xl border border-mint-700/50 bg-mint-500/5 p-3 text-xs">
              <div className="flex items-center gap-2">
                <UserCircle2 size={16} className="text-mint-300" />
                <div className="min-w-0 flex-1">
                  <div className="truncate font-semibold text-slate-900">{me.name}</div>
                  <div className="text-slate-500">{me.role_label}</div>
                </div>
                <button onClick={signOut} title="Sign out" className="text-slate-500 hover:text-slate-900"><LogOut size={15} /></button>
              </div>
              {demoUsers.length > 0 && (
                <select className="input mt-2 py-1 text-xs" value={me.username} onChange={(e) => switchTo(e.target.value)} title="Demo: switch role">
                  {demoUsers.map((u) => <option key={u.username} value={u.username}>Switch to: {u.name} ({u.role_label})</option>)}
                </select>
              )}
            </div>
          )}
          {can() && (
            <div className="space-y-1.5">
              <button onClick={togglePresenter} className={`w-full ${presenter ? "btn-primary" : "btn-ghost"} text-xs`}>
                <Presentation size={14} /> Presenter mode: {presenter ? "on" : "off"}
              </button>
              <div className="grid grid-cols-2 gap-1.5">
                <button onClick={() => reset("IN")} disabled={resetting} className="btn-ghost px-2 text-xs" title="Reset as an Indian dealer group"><RotateCcw size={13} /> India</button>
                <button onClick={() => reset("US")} disabled={resetting} className="btn-ghost px-2 text-xs" title="Reset as a US dealer group"><RotateCcw size={13} /> US</button>
              </div>
              <div className="text-center text-[10px] text-slate-500">{resetting ? "Resetting…" : "Reset demo data as…"}</div>
            </div>
          )}
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-ink-700 px-4 py-3 md:hidden print:hidden">
          <div className="text-lg font-extrabold">Part<span className="text-mint-400">Wise</span></div>
          <select className="input w-auto" onChange={(e) => nav(e.target.value)} defaultValue="">
            <option value="" disabled>Menu</option>
            {allowed.map((n) => <option key={n.to} value={n.to}>{n.label}</option>)}
          </select>
        </header>
        <main className="mx-auto max-w-[1400px] p-4 md:p-8 print:max-w-none print:p-0">
          {me && me.role !== "oem" && me.role !== "parts" && <AlertCenter />}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
