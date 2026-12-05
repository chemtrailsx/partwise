import { useEffect, useState } from "react";
import { Store, Star, Truck, Plus, Power, BadgeIndianRupee, Factory } from "lucide-react";
import { api, can, type Part } from "../api";
import { inr, Spinner, KindBadge, Stat, region } from "../ui";

interface Supplier {
  id: string; name: string; kind: "supplier" | "oem"; city: string; delivery_days: number; rating: number;
  listing_fee_month: number; active: number; joined_at: string;
  listings: { n: number; units: number }; orders: { n: number; value: number };
}
interface Listing {
  id: number; supplier_id: string; supplier_name: string; kind: string; part_id: string; part_name: string; new_price: number;
  condition: "recycled" | "remanufactured"; grade: string; price: number; warranty_months: number; qty: number;
}
interface Order { id: number; ro_id: string; part_name: string; supplier_name: string; price: number; status: string; created_at: string }
interface Market { suppliers: Supplier[]; listings: Listing[]; orders: Order[]; listing_fees_month: number; rules: { min_supplier_rating: number; include_suppliers: boolean; include_oem_exchange: boolean } }

export default function Marketplace() {
  const [m, setM] = useState<Market | null>(null);
  const [parts, setParts] = useState<Part[]>([]);
  const [form, setForm] = useState({ supplier_id: "SUP-RGN", part_id: "PWM-0340", condition: "remanufactured", grade: "A", price: 1800, warranty_months: 12, qty: 3 });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);

  useEffect(() => {
    api.get<Market>("/api/marketplace").then(setM);
    api.get<Part[]>("/api/catalog").then((p) => setParts(p.filter((x) => !x.safety_critical)));
  }, []);

  async function addListing() {
    setBusy(true); setMsg(null);
    try {
      setM(await api.post<Market>("/api/marketplace/listings", form));
      setMsg({ ok: true, t: "Listed. PartWise will offer it on every matching repair order across the group." });
    } catch (e: any) { setMsg({ ok: false, t: e.message }); } finally { setBusy(false); }
  }
  async function toggle(id: string) { setM(await api.post<Market>(`/api/marketplace/suppliers/${id}/toggle`)); }

  if (!m) return <div className="text-slate-400">Loading…</div>;
  const active = m.suppliers.filter((s) => s.active);
  const orders = m.suppliers.reduce((s, x) => s + x.orders.n, 0);
  const part = parts.find((p) => p.id === form.part_id);

  return (
    <div className="fade-in space-y-6">
      <div>
        <div className="label">Supplier & carmaker catalogs</div>
        <h1 className="mt-1 text-3xl font-extrabold">Parts marketplace</h1>
        <p className="mt-1 text-slate-400">Remanufacturers, dismantlers and carmakers' exchange programmes list stock once. PartWise offers it on every matching repair order in the group, next to the dealer's own stores, under the same safety and quality rules.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Active partners" value={String(active.length)} sub={`${m.suppliers.length - active.length} paused`} />
        <Stat label="Units listed" value={String(m.suppliers.reduce((s, x) => s + x.listings.units, 0))} />
        <Stat label="Orders via PartWise" value={String(orders)} />
        <Stat label="Listing fees to Tekion" value={`${inr(m.listing_fees_month)}/mo`} sub="paid by suppliers" accent />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {m.suppliers.map((s) => {
          const below = s.rating < m.rules.min_supplier_rating;
          return (
            <div key={s.id} className={`card p-4 ${s.active ? "" : "opacity-60"}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className={`grid h-10 w-10 place-items-center rounded-xl ${s.kind === "oem" ? "bg-violet-400/20 text-violet-200" : "bg-amber-400/15 text-amber-200"}`}>
                    {s.kind === "oem" ? <Factory size={19} /> : <Store size={19} />}
                  </div>
                  <div>
                    <div className="font-bold">{s.name}</div>
                    <div className="text-xs text-slate-400">{s.kind === "oem" ? "Carmaker exchange programme" : "Independent supplier"} · {s.city}</div>
                  </div>
                </div>
                <button onClick={() => toggle(s.id)} disabled={!can()} title={can() ? "" : "Only the dealer admin can pause suppliers"} className="btn-ghost px-2.5 py-1 text-xs"><Power size={12} /> {s.active ? "Pause" : "Resume"}</button>
              </div>
              <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-300">
                <span className={`flex items-center gap-1 ${below ? "text-red-300" : ""}`}><Star size={12} /> {s.rating.toFixed(1)}{below && ` (below ${m.rules.min_supplier_rating} minimum: not offered)`}</span>
                <span className="flex items-center gap-1"><Truck size={12} /> {s.delivery_days}-day delivery</span>
                <span>{s.listings.n} listings · {s.listings.units} units</span>
                <span>{s.orders.n} orders · {inr(s.orders.value)}</span>
                <span className="flex items-center gap-1 text-mint-300"><BadgeIndianRupee size={12} /> {inr(s.listing_fee_month)}/mo listing fee</span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_380px]">
        <div className="card p-5">
          <div className="mb-3 font-bold">Live listings</div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wider text-slate-500">
                <tr><th className="py-2">Part</th><th>Partner</th><th>Type</th><th className="text-right">Price</th><th className="text-right">vs new</th><th className="text-right">Warranty</th><th className="text-right">Qty</th></tr>
              </thead>
              <tbody>
                {m.listings.map((l) => (
                  <tr key={l.id} className="border-t border-ink-800">
                    <td className="py-2">{l.part_name}</td>
                    <td className="text-slate-400">{l.supplier_name}</td>
                    <td><KindBadge k={l.condition} grade={l.grade} /></td>
                    <td className="text-right">{inr(l.price)}</td>
                    <td className="text-right text-mint-400">-{Math.round((1 - l.price / l.new_price) * 100)}%</td>
                    <td className="text-right text-slate-400">{l.warranty_months} mo</td>
                    <td className={`text-right ${l.qty ? "" : "text-slate-500"}`}>{l.qty || "sold out"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-4">
          <div className="card p-5">
            <div className="mb-1 flex items-center gap-2 font-bold"><Plus size={16} className="text-mint-400" /> Supplier portal: list stock</div>
            <div className="mb-3 text-xs text-slate-400">What a supplier sees when they log in. Safety parts can't be listed.</div>
            <div className="grid grid-cols-2 gap-2">
              <select className="input col-span-2" value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}>
                {m.suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
              <select className="input col-span-2" value={form.part_id} onChange={(e) => setForm({ ...form, part_id: e.target.value })}>
                {parts.map((p) => <option key={p.id} value={p.id}>{p.name} · new {inr(p.new_price)}</option>)}
              </select>
              <select className="input" value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value })}>
                <option value="remanufactured">Remanufactured</option><option value="recycled">Recycled</option>
              </select>
              <select className="input" value={form.grade} onChange={(e) => setForm({ ...form, grade: e.target.value })}>
                {["A", "B", "C"].map((g) => <option key={g} value={g}>Grade {g}</option>)}
              </select>
              <label className="text-xs text-slate-400">Price {region().symbol}<input type="number" className="input mt-1" value={form.price} onChange={(e) => setForm({ ...form, price: +e.target.value })} /></label>
              <label className="text-xs text-slate-400">Warranty (mo)<input type="number" className="input mt-1" value={form.warranty_months} onChange={(e) => setForm({ ...form, warranty_months: +e.target.value })} /></label>
              <label className="col-span-2 text-xs text-slate-400">Quantity<input type="number" className="input mt-1" value={form.qty} onChange={(e) => setForm({ ...form, qty: +e.target.value })} /></label>
            </div>
            {part && <div className="mt-2 text-xs text-slate-500">{Math.round((1 - form.price / part.new_price) * 100)}% below new.</div>}
            <button onClick={addListing} disabled={busy || !can("parts")} className="btn-primary mt-3 w-full">{busy ? <Spinner /> : <Plus size={15} />} Publish listing</button>
            {msg && <div className={`mt-2 text-xs ${msg.ok ? "text-mint-300" : "text-red-300"}`}>{msg.t}</div>}
          </div>
          <div className="card p-5">
            <div className="mb-2 font-bold">Recent orders</div>
            {m.orders.length === 0 && <div className="text-sm text-slate-500">When a customer picks a marketplace part, the order appears here.</div>}
            {m.orders.map((o) => (
              <div key={o.id} className="flex justify-between border-t border-ink-800 py-2 text-sm">
                <span>{o.part_name} <span className="text-slate-500">· {o.ro_id}</span></span>
                <span className="text-slate-400">{o.supplier_name} · {inr(o.price)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
