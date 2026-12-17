import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  contactNoteSchema,
  fetchFeaturedProjects,
  streamChatMessage,
  submitContactNote,
} from "@/services/api";

describe("portfolio services", () => {
  beforeEach(() => vi.stubEnv("VITE_API_BASE_URL", ""));
  afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); });
  it("returns an unavailable result when no GitHub username is set", async () => {
    const result = await fetchFeaturedProjects("", "fr");

    expect(result).toEqual({ projects: [], source: "unavailable" });
  });

  it("rejects contact notes with fewer than ten message characters", () => {
    const result = contactNoteSchema.safeParse({
      name: "Amina",
      email: "amina@example.com",
      message: "Too short",
    });

    expect(result.success).toBe(false);
  });

  it("streams an English project answer with an experience source", async () => {
    let streamed = "";
    const response = await streamChatMessage("Explain the Givenchy Anaplan model", "en", (chunk) => {
      streamed += chunk;
    });

    expect(streamed).toContain("retail budgeting and forecasting");
    expect(response.sources[0]?.href).toBe("#experience");
  });
});
describe("live portfolio API", () => {
  const request = vi.fn<typeof fetch>();
  beforeEach(() => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/");
    vi.stubGlobal("fetch", request.mockReset());
  });
  afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); });

  it("preserves all seven ordered cards", async () => {
    const projects = Array.from({ length: 7 }, (_, i) => ({
      name: String(i), description: "", language: null, topics: [], isSample: false,
    }));
    request.mockResolvedValue(Response.json(projects));
    expect(await fetchFeaturedProjects(" HamzaAderdour ", "fr")).toEqual({ projects, source: "github" });
    expect(request).toHaveBeenCalledWith("/api/projects/featured?username=HamzaAderdour");
  });

  it("returns no projects for malformed live cards", async () => {
    request.mockResolvedValue(Response.json([{}]));
    const result = await fetchFeaturedProjects("HamzaAderdour", "fr");
    expect(result.projects).toEqual([]);
  });

  it("maps trimmed form fields and distinguishes persistence from offline preview", async () => {
    const note = { name: " Test ", email: " test+jobs@example.com ", company: " Example ", message: "Hello portfolio!" };
    request.mockResolvedValueOnce(new Response(null, { status: 201 }));
    expect(await submitContactNote(note)).toEqual({ mode: "live" });
    expect(JSON.parse(String(request.mock.calls[0]?.[1]?.body))).toEqual({
      name: "Test", email: "test+jobs@example.com", company: "Example", message: note.message,
    });
    request.mockRejectedValueOnce(new TypeError("Offline"));
    expect(await submitContactNote(note)).toEqual({ mode: "mock" });
    request.mockResolvedValueOnce(new Response(null, { status: 422 }));
    await expect(submitContactNote(note)).rejects.toThrow();
  });

  it("reports resolved language and ignores heartbeats in a v2 stream", async () => {
    request.mockResolvedValue(new Response([
      '{"type":"start","language":"fr"}',
      '{"type":"heartbeat"}',
      '{"type":"token","text":"Bonjour"}',
      '{"type":"sources","sources":[]}',
    ].join("\n")));
    const onToken = vi.fn();
    await expect(streamChatMessage("Bonjour", "en", onToken)).resolves.toEqual({ language: "fr", sources: [] });
    expect(onToken.mock.calls).toEqual([["Bonjour"]]);
  });

  it("preserves delivered text before a terminal interruption", async () => {
    request.mockResolvedValue(new Response([
      '{"type":"start","language":"en"}',
      '{"type":"token","text":"Partial answer"}',
      '{"type":"error","code":"interrupted"}',
    ].join("\n")));
    const onToken = vi.fn();
    await expect(streamChatMessage("What happened?", "fr", onToken)).rejects.toMatchObject({ code: "interrupted" });
    expect(onToken.mock.calls).toEqual([["Partial answer"]]);
  });

  it("locks the locale for preset prompts only", async () => {
    const terminal = '{"type":"sources","sources":[]}';
    request.mockImplementation(async () => new Response(terminal));
    await streamChatMessage("HR summary", "en", vi.fn(), [], false, "ui");
    await streamChatMessage("Bonjour", "en", vi.fn());
    const [preset, typed] = request.mock.calls.map((call) => JSON.parse(String(call[1]?.body)));
    expect(preset).toEqual({ message: "HR summary", language: "en", language_mode: "ui", pace: false, stream_version: 2 });
    expect(typed).toEqual({ message: "Bonjour", language: "en", stream_version: 2 });
  });

  it("validates email independently of optional company", () => {
    const note = { name: "Test", message: "Hello portfolio!", email: "name+jobs@example.org" };
    expect(contactNoteSchema.safeParse(note).success).toBe(true);
    expect(contactNoteSchema.safeParse({ ...note, email: "Example", company: "Recruiting" }).success).toBe(false);
    expect(contactNoteSchema.safeParse({ ...note, email: "user@example.org\nother@example.org" }).success).toBe(false);
  });

  it("decodes split multibyte tokens and a terminal event without a newline", async () => {
    const bytes = new TextEncoder().encode('{"type":"token","text":"été"}\n{"type":"sources","sources":[]}');
    request.mockResolvedValue(new Response(new ReadableStream({
      start(controller) {
        for (const b of bytes) controller.enqueue(new Uint8Array([b]));
        controller.close();
      },
    })));
    const chunk = vi.fn();
    expect(await streamChatMessage(" Test ", "fr", chunk)).toEqual({ sources: [] });
    expect(chunk).toHaveBeenCalledWith("été");
  });

  it.each(['bad json', '{"type":"token","text":"hi"}', '{"type":"sources","sources":[]}\n{"type":"token","text":"late"}'])(
    "rejects an invalid or incomplete stream", async (body) => {
      request.mockResolvedValue(new Response(body));
      await expect(streamChatMessage("Test", "en", vi.fn())).rejects.toThrow();
    });
});
