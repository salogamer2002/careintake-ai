import { NextRequest, NextResponse } from "next/server";

/** Server-side proxy: the browser never sees BACKEND_API_KEY. */
const BASE = (process.env.BACKEND_URL || "http://localhost:8000").replace(/\/$/, "");

async function forward(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const url = `${BASE}/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`;
  const init: RequestInit = {
    method: req.method,
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": process.env.BACKEND_API_KEY || "",
      "X-Client": req.headers.get("x-client") || "dashboard",
    },
    cache: "no-store",
  };
  if (!["GET", "HEAD"].includes(req.method)) init.body = await req.text();
  try {
    const res = await fetch(url, init);
    const body = await res.text();
    return new NextResponse(body, { status: res.status, headers: { "Content-Type": res.headers.get("content-type") || "application/json" } });
  } catch {
    return NextResponse.json({ data: null, error: { code: "UPSTREAM_UNAVAILABLE", message: "The API is unreachable right now.", details: [] } }, { status: 502 });
  }
}

export { forward as GET, forward as POST, forward as PUT, forward as DELETE };
