import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE, sessionToken } from "@/lib/session";

/** Gate the dashboard and the data proxy behind the reviewer passcode. */
export async function middleware(req: NextRequest) {
  if (!process.env.DASHBOARD_PASSWORD) return NextResponse.next(); // local dev: open
  const ok = req.cookies.get(SESSION_COOKIE)?.value === (await sessionToken());
  if (ok) return NextResponse.next();
  if (req.nextUrl.pathname.startsWith("/api/")) {
    return NextResponse.json({ data: null, error: { code: "UNAUTHORIZED", message: "Sign in required", details: [] } }, { status: 401 });
  }
  const url = req.nextUrl.clone();
  url.pathname = "/login";
  url.searchParams.set("next", req.nextUrl.pathname);
  return NextResponse.redirect(url);
}

export const config = { matcher: ["/((?!login|api/session|_next|favicon|icon|.*\\.(?:png|svg|jpg|ico)).*)"] };
