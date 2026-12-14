import { describe, expect, it } from "vitest";
import { defaultContent } from "@/data/portfolio-content";
import { skillIconGroups } from "@/lib/skill-icons";
import { contentSchema } from "@/services/api";

describe("editable portfolio content", () => {
  it("accepts every catalog key and rejects unknown keys", () => {
    const icons = skillIconGroups.flatMap(({ icons }) => icons);
    expect(skillIconGroups).toHaveLength(8);
    expect(new Set(icons.map(({ key }) => key)).size).toBe(82);
    for (const { key, color } of icons) {
      const skill = { name: key, icon: key, color, en: "", fr: "" };
      expect(contentSchema.safeParse({ ...defaultContent, skills: [skill] }).success).toBe(true);
    }
    expect(contentSchema.safeParse({
      ...defaultContent,
      skills: [{ name: "Unknown", icon: "../unknown", color: "#000000", en: "", fr: "" }],
    }).success).toBe(false);
  });

  it("infers a category for old skills and preserves manual category and color", () => {
    const legacy = { name: "Celery", icon: "celery", color: "#123456", en: "", fr: "" };
    const payload = { ...defaultContent, skills: [legacy] };
    expect(contentSchema.parse(payload).skills).toEqual([{ ...legacy, category: "data" }]);
    expect(contentSchema.parse({
      ...payload, skills: [{ ...legacy, category: "full-stack" }],
    }).skills[0]).toEqual({ ...legacy, category: "full-stack" });
    expect(contentSchema.safeParse({
      ...payload, skills: [{ ...legacy, category: "other" }],
    }).success).toBe(false);
  });

  it("validates ordered bilingual language entries and permits an empty list", () => {
    const entry = { id: "spanish", name_en: " Spanish ", name_fr: "Espagnol", level_en: "B1", level_fr: "B1" };
    expect(contentSchema.parse({ ...defaultContent, languages: [entry] }).languages[0]?.name_en).toBe("Spanish");
    expect(contentSchema.safeParse({ ...defaultContent, languages: [] }).success).toBe(true);
    for (const languages of [[entry, entry], [{ ...entry, level_fr: " " }], [{ ...entry, id: "Bad ID" }]]) {
      expect(contentSchema.safeParse({ ...defaultContent, languages }).success).toBe(false);
    }
  });
});
