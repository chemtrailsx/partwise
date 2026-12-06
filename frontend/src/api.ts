export type Decision = "NEW_ONLY" | "WARRANTY" | "RECYCLED_RECOMMENDED" | "NEW_RECOMMENDED";
export type Kind = "new" | "remanufactured" | "recycled" | "warranty";

export interface Option {
  id: string;
  inventory_id: number | null;
  condition: "new" | "remanufactured" | "recycled";
  kind: Kind;
  grade: string | null;
  rooftop_id: string | null;
  rooftop: string;
  distance_km: number;
  price: number;
  wait_days: number;
  co2_kg: number;
  warranty_months: number;
  days_in_stock: number;
  source: string;
  qty: number | null;
  age_fit: number;
  eligible: boolean;
  exclusions: string[];
  score: number | null;
  normalized?: Record<string, number>;
  contribution?: Record<string, number>;
  recommended: boolean;
  list_price?: number;
  supplier_id?: string;
  co2_range?: [number, number];
  supply_tier?: string;
  dealer_margin?: number;
  co2_saved_kg?: number;
  co2_saved_range?: [number, number];
  green_points?: number;
  dealer_margin_pct?: number;
  cash_released?: number;
  supplier_kind?: "supplier" | "oem";
  photo?: string | null;
  ai_graded?: { ai_grade: string; confidence: number; summary: string; defects: string[] } | null;
}

export interface RuleHit { rule: string; outcome: string; text: string }

export interface Payload {
  decision: Decision;
  part: { id: string; name: string; category: string; safety_critical: number; new_price: number };
  vehicle: VehicleContext;
  rule_hits: RuleHit[];
  weights: Record<string, number>;
  options: Option[];
  best_new_id: string;
  recommended_id: string;
  savings_inr: number;
  co2_saved_kg: number;
  wait_days_saved: number;
  green_points: number;
  rules_version: number;
  blocked_alternatives: number;
  recall?: { id: string; title: string; remedy: string } | null;
  co2_saved_range?: [number, number];
  labour_hours?: number;
  labour_inr?: number;
  dealer?: { pick_margin: number; new_margin: number; margin_delta: number; cash_released: number };
  llm_facts: Record<string, unknown>;
}

export interface Recommendation {
  id: number;
  decision: Decision;
  rules_version: number;
  payload: Payload;
  explanation: { advisor_reason: string; customer_message: string; key_factors: string[] };
  llm_mode: string;
  created_at: string;
}

export interface Line {
  id: number;
  part_id: string;
  part_name: string;
  category: string;
  safety_critical: number;
  new_price: number;
  labor_desc: string;
  labor_hours: number;
  status: string;
  approved_option: string | null;
  override_reason: string | null;
  chosen_option: string | null;
  recommendation: Recommendation | null;
  tech_status?: string | null;
  tech_note?: string | null;
  tech_checks?: Record<string, boolean> | null;
  tech_by?: string | null;
}

export interface VehicleContext {
  age_years: number;
  km: number;
  factory_warranty_active: boolean;
  factory_warranty_until: string;
  ext_warranty_active: boolean;
  ext_warranty_categories: string[];
  ext_warranty_until: string | null;
}

export interface RO {
  id: string;
  status: "open" | "recommended" | "awaiting_customer" | "customer_approved" | "closed";
  advisor: string;
  complaint: string;
  created_at: string;
  customer_token: string | null;
  approved_at: string | null;
  customer_viewed_at?: string | null;
  photos?: { id: number; note: string; taken_by: string; at: string; url: string }[];
  customer_decided_at: string | null;
  source: "arc" | "customer" | null;
  awaiting_inspection?: boolean;
  diagnosis: Diagnosis | null;
  vehicle: { id: string; make_model: string; body: string; year: number; km: number; vin: string; context: VehicleContext };
  customer: { id: string; name: string; phone: string; green_points: number };
  rooftop: { id: string; name: string; short: string };
  lines: Line[];
  billing?: { labour_rate_inr_per_hour: number; gst_parts_pct: number; gst_labour_pct: number };
  transfers: { id: number; part_id: string; from_rooftop: string; to_rooftop: string; status: string; fee: number }[];
  sms: { id: number; to_phone: string; body: string; link: string; status: string; created_at: string }[];
}

export interface Diagnosis { voice?: { language: string; english: string } }

export interface Part { id: string; name: string; category: string; safety_critical: number; new_price: number }

export interface ROSummary {
  approved_at?: string | null;
  customer_viewed_at?: string | null;
  source: "arc" | "customer" | null;
  awaiting_inspection?: boolean;
  id: string;
  status: RO["status"];
  advisor: string;
  complaint: string;
  created_at: string;
  make_model: string;
  year: number;
  km: number;
  customer_name: string;
  parts: string[];
  decisions: Decision[];
  potential_savings: number;
  potential_co2: number;
}

export interface Meta {
  dealer_group: string;
  home: { id: string; name: string; short: string };
  rooftops: { id: string; name: string; short: string; lat: number; lng: number }[];
  llm: { mode: "llm" | "template"; provider: string | null; model: string | null };
  rules_version: number;
  twilio: boolean;
  voice: boolean;
  vision: boolean;
  presenter?: boolean;
  region?: import("./ui").RegionCfg;
}

export class ApiError extends Error {}

// ---- staff session (customer pages never need it)
export interface Me { username: string; name: string; role: "advisor" | "technician" | "parts" | "oem" | "admin"; role_label: string; scope?: string | null }
const TOKEN_KEY = "pw_token";
const USER_KEY = "pw_user";

function store(): Storage | null {
  try { return window.localStorage; } catch { return null; }
}
export function getToken(): string | null {
  try { return store()?.getItem(TOKEN_KEY) ?? null; } catch { return null; }
}
export function getMe(): Me | null {
  try { const u = store()?.getItem(USER_KEY); return u ? JSON.parse(u) : null; } catch { return null; }
}
export function setSession(token: string, user: Me) {
  try { store()?.setItem(TOKEN_KEY, token); store()?.setItem(USER_KEY, JSON.stringify(user)); } catch { /* private mode */ }
  memToken = token; memUser = user;
}
export function clearSession() {
  try { store()?.removeItem(TOKEN_KEY); store()?.removeItem(USER_KEY); } catch { /* ignore */ }
  memToken = null; memUser = null;
}
let memToken: string | null = null;
let memUser: Me | null = null;
export const currentToken = () => getToken() ?? memToken;
export const currentUser = () => getMe() ?? memUser;
/** True when the signed-in role may do this (admin may do everything). */
export const can = (...roles: Me["role"][]) => { const u = currentUser(); return !!u && (u.role === "admin" || roles.includes(u.role)); };

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (body) headers["Content-Type"] = "application/json";
  const t = currentToken();
  if (t) headers["Authorization"] = `Bearer ${t}`;
  const r = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 401 && !url.startsWith("/api/auth/login") && !location.pathname.startsWith("/c/") && location.pathname !== "/book") {
    clearSession();
    location.href = "/login";
  }
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* keep status text */ }
    throw new ApiError(msg);
  }
  return r.json();
}

export const api = {
  get: <T,>(url: string) => req<T>("GET", url),
  post: <T,>(url: string, body?: unknown) => req<T>("POST", url, body ?? {}),
  put: <T,>(url: string, body: unknown) => req<T>("PUT", url, body),
  del: <T,>(url: string) => req<T>("DELETE", url),
};
