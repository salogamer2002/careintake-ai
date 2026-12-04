// Session token = SHA-256(password + secret). Stateless, Edge-compatible, no DB needed.
export async function sessionToken(): Promise<string> {
  const raw = `${process.env.DASHBOARD_PASSWORD ?? ""}::${process.env.SESSION_SECRET ?? "dev-secret"}`;
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
}
export const SESSION_COOKIE = "ci_session";
