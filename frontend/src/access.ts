import { currentUser, type Me } from "./api";

type Role = Me["role"];

/** Who may open each page. The dealer admin may open everything. Keep in step with ROLE_RULES in backend/app/main.py. */
const ACCESS: Record<string, Role[]> = {
  "/ros": ["advisor", "technician"],
  "/ros/new": ["advisor"],
  "/dashboard": ["advisor"],
  "/network": ["advisor", "technician", "parts"],
  "/grade": ["parts"],
  "/marketplace": ["parts"],
  "/report": [],
  "/rules": [],
  "/audit": [],
  "/how": ["advisor", "technician", "parts"],
  "/roi": [],
  "/bay": ["technician"],
  "/warranty": ["advisor", "technician"],
  "/oem": ["oem"],
};

export function canView(path: string): boolean {
  const u = currentUser();
  if (!u) return false;
  if (u.role === "admin") return true;
  const key = Object.keys(ACCESS).filter((k) => path === k || path.startsWith(k + "/")).sort((a, b) => b.length - a.length)[0];
  return !!key && ACCESS[key].includes(u.role);
}

/** The first page this role may open: where to send someone who lands on a page that isn't theirs. */
export const homePath = () => (currentUser()?.role === "technician" ? ["/bay"] : []).concat(["/ros", "/oem", "/network", "/how"]).find(canView) ?? "/how";
