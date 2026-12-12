import { afterEach, describe, expect, it, vi } from "vitest";
import { proxyApi } from "@/lib/api-proxy.server";

const origin = { PORTFOLIO_BACKEND_URL: "https://backend.example" };
afterEach(() => vi.unstubAllGlobals());

describe("same-origin API proxy", () => {
  it("exposes the first NDJSON token before the upstream response closes", async () => {
    const encoder = new TextEncoder();
    let stream: ReadableStreamDefaultController<Uint8Array> | undefined;
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        stream = controller;
        controller.enqueue(encoder.encode('{"type":"token","text":"first"}\n'));
      },
    });
    const fetch = vi.fn().mockResolvedValue(new Response(body, {
      headers: { "Content-Type": "application/x-ndjson" },
    }));
    vi.stubGlobal("fetch", fetch);
    const request = new Request("https://portfolio.example/api/assistant/stream", {
      method: "POST", body: "{}", headers: { Cookie: "portfolio_admin=test; unrelated=1" },
    });
    const response = await proxyApi(request, origin);
    expect(response.headers.get("cache-control")).toBe("no-store, no-transform");
    const reader = response.body!.getReader();
    expect(new TextDecoder().decode((await reader.read()).value)).toContain("first");
    stream!.enqueue(encoder.encode('{"type":"sources","sources":[]}\n'));
    stream!.close();
    expect(new TextDecoder().decode((await reader.read()).value)).toContain("sources");
    expect((await reader.read()).done).toBe(true);
    expect(fetch.mock.calls[0]![1].signal).toBe(request.signal);
    expect(fetch.mock.calls[0]![1].headers.has("cookie")).toBe(false);
  });

  it("rejects an oversized PDF and routes outside the allowlist without calling upstream", async () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    const oversized = new Request("https://portfolio.example/api/admin/assets/cv_fr", {
      method: "POST", headers: { "Content-Type": "application/pdf" },
      body: new Uint8Array(4_000_001),
    });
    expect((await proxyApi(oversized, origin)).status).toBe(413);
    expect((await proxyApi(new Request("https://portfolio.example/api/openapi.json"), origin)).status).toBe(404);
    expect(fetch).not.toHaveBeenCalled();
  });
});
