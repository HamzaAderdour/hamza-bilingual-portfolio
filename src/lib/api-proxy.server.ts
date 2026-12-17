const routes: Record<string, RegExp> = {
  GET: /^\/(?:projects\/featured|portfolio\/content|assets\/(?:portrait|cv\/(?:fr|en))|admin\/(?:session|contact-notes))$/,
  POST: /^\/(?:contact-notes|assistant\/stream|admin\/(?:login|logout|sync-github|assets\/(?:cv_fr|cv_en|portrait)))$/,
  PUT: /^\/admin\/content$/,
  DELETE: /^\/admin\/contact-notes\/[1-9][0-9]*$/,
};

const responseHeaders = [
  "content-type", "content-disposition", "cache-control", "etag", "retry-after",
  "x-content-type-options", "x-accel-buffering", "x-minime-request-id", "vercel-cdn-cache-control",
];

function failure(status: number, detail: string) {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
}

async function boundedBody(request: Request, limit: number) {
  const reader = request.body?.getReader();
  const chunks: Uint8Array<ArrayBuffer>[] = [];
  let size = 0;
  if (reader) {
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        size += value.byteLength;
        if (size > limit) {
          void reader.cancel().catch(() => {});
          return null;
        }
        chunks.push(new Uint8Array(value));
      }
    } finally {
      reader.releaseLock();
    }
  }
  return new Blob(chunks);
}

export async function proxyApi(request: Request, bindings: unknown) {
  const incoming = new URL(request.url);
  const path = incoming.pathname.slice(4);
  if (!routes[request.method]?.test(path)) return failure(404, "API route unavailable");
  const bound = (bindings as { PORTFOLIO_BACKEND_URL?: string } | null)?.PORTFOLIO_BACKEND_URL;
  const base = bound || process.env["PORTFOLIO_BACKEND_URL"] ||
    (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");
  if (!base) return failure(503, "Portfolio backend is not configured");

  try {
    const upstream = new URL(path + incoming.search, base);
    if (!["https:", "http:"].includes(upstream.protocol) || upstream.username || upstream.password) {
      return failure(503, "Invalid backend configuration");
    }
    const headers = new Headers();
    for (const name of ["accept", "content-type", "origin", "if-none-match"]) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    if (path.startsWith("/admin/")) {
      const cookie = request.headers.get("cookie")?.split(";")
        .map((part) => part.trim()).find((part) => part.startsWith("portfolio_admin="));
      if (cookie) headers.set("cookie", cookie);
    }
    headers.set("accept-encoding", "identity");
    const limit = path === "/assistant/stream" ? 80_000
      : path === "/admin/login" ? 4096
      : path === "/admin/assets/portrait" ? 3_000_000
      : path.startsWith("/admin/assets/") ? 4_000_000 : 256_000;
    if (Number(request.headers.get("content-length")) > limit) {
      return failure(413, "Request too large");
    }
    const body = request.body ? await boundedBody(request, limit) : undefined;
    if (body === null) return failure(413, "Request too large");

    const result = await fetch(upstream, {
      method: request.method, headers, signal: request.signal, redirect: "manual",
      ...(body && { body }),
    });
    const outgoing = new Headers();
    for (const name of responseHeaders) {
      const value = result.headers.get(name);
      if (value) outgoing.set(name, value);
    }
    if (path === "/admin/login" || path === "/admin/logout") {
      for (const cookie of result.headers.getSetCookie()) outgoing.append("set-cookie", cookie);
    }
    if (path.startsWith("/admin/")) outgoing.set("Cache-Control", "no-store");
    if (path === "/assistant/stream") {
      outgoing.set("Cache-Control", "no-store, no-transform");
      outgoing.set("X-Accel-Buffering", "no");
    }
    return new Response(result.body, { status: result.status, headers: outgoing });
  } catch {
    return failure(502, "Portfolio backend unavailable");
  }
}
