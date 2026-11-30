import { describe, expect, it } from "vitest";

import {
  contactNoteSchema,
  fetchFeaturedProjects,
  streamChatMessage,
} from "@/services/api";

describe("portfolio services", () => {
  it("returns clearly marked French samples when no GitHub username is set", async () => {
    const result = await fetchFeaturedProjects("", "fr");

    expect(result.source).toBe("sample");
    expect(result.projects).toHaveLength(3);
    expect(result.projects.every((project) => project.isSample)).toBe(true);
    expect(result.projects[0]?.description).toContain("Exemple");
  });

  it("rejects contact notes with fewer than ten message characters", () => {
    const result = contactNoteSchema.safeParse({
      name: "Amina",
      companyOrEmail: "amina@example.com",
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