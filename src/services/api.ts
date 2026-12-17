import { defaultSkillCategory, skillCategoryIds } from "@/lib/skill-categories";
import { findSkillIcon } from "@/lib/skill-icons";
import { z } from "zod";

import type { Language } from "@/lib/portfolio-i18n";

export type FeaturedProject = z.output<typeof projectSchema>;

export interface FeaturedProjectsResponse {
  projects: FeaturedProject[];
  source: "github" | "unavailable";
}

export interface ChatSource {
  label: string;
  href: string;
}

export type ChatErrorCode = "interrupted" | "unavailable";

export class ChatStreamError extends Error {
  constructor(readonly code: ChatErrorCode) {
    super(code);
  }
}

export interface ChatResponse {
  language?: Language;
  sources: ChatSource[];
}

const mailbox = /^[A-Za-z0-9!#$%&'*+\/=?^_\x60{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+\/=?^_\x60{|}~-]+)*@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;

export const contactNoteSchema = z.object({
  name: z.string().trim().min(2).max(80),
  email: z.string().trim().max(120).regex(mailbox).refine((value) => (value.split("@")[0]?.length ?? 0) <= 64),
  company: z.string().trim().max(120).optional(),
  message: z.string().trim().min(10).max(1200),
});

export type ContactNote = z.infer<typeof contactNoteSchema>;

const apiBase = () => import.meta.env["VITE_API_BASE_URL"] === "" ? "" : "/api";
const webUrl = z.url({ protocol: /^https?$/ });
const projectSchema = z.object({
  coverImageUrl: webUrl.nullish(),
  name: z.string().min(1), description: z.string(), language: z.string().nullable(),
  topics: z.array(z.string()), repositoryUrl: webUrl.optional(), demoUrl: webUrl.optional(),
  stars: z.number().int().nonnegative().optional(), isSample: z.literal(false),
  category: z.string().optional(), display_title: z.string().optional(),
  title_en: z.string().optional(), title_fr: z.string().optional(),
  role_en: z.string().optional(), role_fr: z.string().optional(),
  period_en: z.string().optional(), period_fr: z.string().optional(),
  summary_en: z.string().optional(), summary_fr: z.string().optional(),
  location_en: z.string().optional(), location_fr: z.string().optional(),
  organization: z.string().optional(), domain: z.string().optional(), domain_fr: z.string().optional(),
  start_date: z.string().regex(/^\d{4}-(0[1-9]|1[0-2])$/).optional(),
  stack: z.array(z.string()).optional(),
});
const eventSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("start"), language: z.enum(["en", "fr"]) }),
  z.object({ type: z.literal("heartbeat") }),
  z.object({ type: z.literal("error"), code: z.enum(["interrupted", "unavailable"]) }),
  z.object({ type: z.literal("token"), text: z.string() }),
  z.object({ type: z.literal("sources"), sources: z.array(z.object({
    label: z.string().min(1), href: z.union([webUrl, z.string().regex(/^#[\w-]+$/)]),
  })) }),
]);
const githubUsernamePattern = /^[a-z\d](?:[a-z\d]|-(?=[a-z\d])){0,38}$/i;

export async function fetchFeaturedProjects(
  username: string,
  _language: Language,
): Promise<FeaturedProjectsResponse> {
  const normalizedUsername = username.trim();
  const fallback = { projects: [], source: "unavailable" as const };
  if (!apiBase() || !githubUsernamePattern.test(normalizedUsername)) return fallback;
  try {
    const response = await fetch(`${apiBase()}/projects/featured?username=${encodeURIComponent(normalizedUsername)}`);
    if (!response.ok) return fallback;
    const projects = projectSchema.array().parse(await response.json()).map(
      ({ repositoryUrl, demoUrl, stars, ...project }): FeaturedProject => ({
        ...project,
        ...(repositoryUrl && { repositoryUrl }),
        ...(demoUrl && { demoUrl }),
        ...(stars !== undefined && { stars }),
      }),
    );
    return { projects, source: "github" };
  } catch {
    return fallback;
  }
}

function assistantAnswer(message: string, language: Language): { body: string; sources: ChatSource[] } {
  const prompt = message.toLocaleLowerCase();
  if (language === "fr") {
    if (/givenchy|anaplan/.test(prompt)) {
      return {
        body:
          "Chez VISEO, Hamza a travaillé sur un modèle Anaplan EPM consacré aux budgets et prévisions retail pour Givenchy. L’enjeu décrit ici est de structurer les processus de planification dans un modèle exploitable par les équipes.",
        sources: [{ label: "Expériences · Givenchy", href: "#experience" }],
      };
    }
    if (/smart city|iot|kafka|aerovelo|vélo|cycling/.test(prompt)) {
      return {
        body:
          "Le pipeline Smart City chez Leyton s’appuie sur Kafka, Airflow, Celery, Elasticsearch, FastAPI et Docker pour l’ingestion temps réel. AeroVelo, chez Nour SARL, réunit des sources ERP et CRM dans un entrepôt PostgreSQL Bronze–Silver–Gold, exposé par FastAPI et un tableau de bord React.",
        sources: [{ label: "Expériences · Leyton & AeroVelo", href: "#experience" }],
      };
    }
    if (/rh|hr|résumé|summary|recrut/.test(prompt)) {
      return {
        body:
          "Hamza est candidat à un stage de fin d’études en ingénierie data et IA. Son portfolio présente des expériences en planification Anaplan EPM, en streaming IoT avec Kafka et Airflow, et en entrepôt PostgreSQL avec une interface React.",
        sources: [{ label: "Profil", href: "#top" }, { label: "Expériences", href: "#experience" }],
      };
    }
    return {
      body:
        "L’approche présentée ici relie ingestion, stockage et usages : des pipelines temps réel, des modèles décisionnels et des interfaces lisibles. Les technologies citées dans le portfolio incluent Python, FastAPI, Kafka, Airflow, PostgreSQL, Qdrant, Anaplan, React et Docker.",
      sources: [{ label: "Profil", href: "#top" }, { label: "Expériences", href: "#experience" }],
    };
  }

  if (/givenchy|anaplan/.test(prompt)) {
    return {
      body:
        "At VISEO, Hamza worked on an Anaplan EPM model for Givenchy retail budgeting and forecasting. The work described here structures planning workflows into a decision model that teams can use.",
      sources: [{ label: "Experience · Givenchy", href: "#experience" }],
    };
  }
  if (/smart city|iot|kafka|aerovelo|cycling|bicycle/.test(prompt)) {
    return {
      body:
        "The Smart City pipeline at Leyton uses Kafka, Airflow, Celery, Elasticsearch, FastAPI, and Docker for real-time ingestion. AeroVelo at Nour SARL combines ERP and CRM sources in a PostgreSQL Bronze–Silver–Gold warehouse, served through FastAPI and a React dashboard.",
      sources: [{ label: "Experience · Leyton & AeroVelo", href: "#experience" }],
    };
  }
  if (/hr|summary|recruit/.test(prompt)) {
    return {
      body:
        "Hamza is a Data & AI Engineering student and final-year internship candidate. His portfolio highlights Anaplan EPM planning, Kafka-based IoT streaming, and a PostgreSQL warehouse with a React interface.",
      sources: [{ label: "Profile", href: "#top" }, { label: "Experience", href: "#experience" }],
    };
  }
  return {
    body:
      "The work here connects ingestion, storage, and practical use: real-time pipelines, decision models, and readable interfaces. The listed stack includes Python, FastAPI, Kafka, Airflow, PostgreSQL, Qdrant, Anaplan, React, and Docker.",
    sources: [{ label: "Profile", href: "#top" }, { label: "Experience", href: "#experience" }],
  };
}

const chatHistorySchema = z.array(z.strictObject({
  role: z.enum(["user", "assistant"]),
  content: z.string().trim().min(1).refine((value) => Array.from(value).length <= 2000),
})).max(6);
export type ChatTurn = z.output<typeof chatHistorySchema>[number];

export async function streamChatMessage(
  message: string,
  language: Language,
  onChunk: (chunk: string) => void,
  history: readonly ChatTurn[] = [],
  pace = true,
  languageMode: "auto" | "ui" = "auto",
): Promise<ChatResponse> {
  const safeMessage = z.string().trim().min(1).max(500).parse(message);
  const recent = chatHistorySchema.parse(history);
  if (apiBase()) {
    let response: Response | undefined;
    try {
      response = await fetch(`${apiBase()}/assistant/stream`, {
        method: "POST", headers: { "Content-Type": "application/json", Accept: "application/x-ndjson" },
        body: JSON.stringify({ message: safeMessage, language, stream_version: 2, ...(languageMode === "ui" && { language_mode: languageMode }), ...(!pace && { pace }), ...(recent.length && { history: recent }) }),
      });
    } catch (error) {
      if (error instanceof TypeError) throw new ChatStreamError("unavailable");
      throw error;
    }
    if (response) {
      if (!response.ok || !response.body) throw new ChatStreamError("unavailable");
      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8", { fatal: true });
      let buffer = "";
      let sources: ChatSource[] | undefined;
      let answerLanguage: Language | undefined;
      const consume = (line: string) => {
        if (!line.trim()) return;
        if (sources) throw new Error("Unexpected event after sources");
        const event = eventSchema.parse(JSON.parse(line));
        if (event.type === "token") onChunk(event.text);
        if (event.type === "start") answerLanguage = event.language;
        if (event.type === "error") throw new ChatStreamError(event.code);
        if (event.type === "sources") sources = event.sources;
      };
      try {
        while (true) {
          const { value, done } = await reader.read();
          buffer += decoder.decode(value, { stream: !done });
          const lines = buffer.split("\n");
          buffer = lines.pop() ?? "";
          lines.forEach(consume);
          if (done) break;
        }
        consume(buffer);
        if (!sources) throw new Error("Assistant stream missing sources");
        return { sources, ...(answerLanguage && { language: answerLanguage }) };
      } finally {
        await reader.cancel().catch(() => {});
        reader.releaseLock();
      }
    }
  }
  const response = assistantAnswer(safeMessage, language);
  if (!pace) {
    onChunk(response.body);
    return { sources: response.sources };
  }
  const chunks = response.body.split(/(\s+)/).filter(Boolean);

  for (const chunk of chunks) {
    await new Promise<void>((resolve) => setTimeout(resolve, 16));
    onChunk(chunk);
  }

  return { sources: response.sources };
}

export async function submitContactNote(input: unknown): Promise<{ mode: "live" | "mock" }> {
  const { name, email, company, message } = contactNoteSchema.parse(input);
  if (!apiBase()) return { mode: "mock" };
  let response: Response;
  try {
    response = await fetch(`${apiBase()}/contact-notes`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, ...(company && { company }), message }),
    });
  } catch (error) {
    if (error instanceof TypeError) return { mode: "mock" };
    throw error;
  }
  if (!response.ok) throw new Error("Contact delivery failed");
  return { mode: "live" };
}

const textField = z.string().trim().min(1).max(160);
const description = z.string().trim().max(800);
const bioSchema = z.strictObject({
  headline: textField, subheadline: textField, introduction: description, availability: textField,
});
const degreeSchema = z.strictObject({ name: textField, school: textField, period: textField });
const skillSchema = z.strictObject({
  name: textField,
  icon: z.string().refine((key) => !!findSkillIcon(key), "Unknown skill icon"),
  color: z.string().regex(/^#[\da-f]{6}$/i),
  category: z.enum(skillCategoryIds).optional(),
  en: description, fr: description,
}).transform(({ category, ...skill }) => ({
  ...skill, category: category ?? defaultSkillCategory(skill.icon),
}));
const spokenLanguageSchema = z.strictObject({
  id: z.string().regex(/^[a-z0-9][a-z0-9-]{0,63}$/),
  name_fr: textField, name_en: textField, level_fr: textField, level_en: textField,
});
export const contentSchema = z.strictObject({
  email: z.union([z.literal(""), z.email().max(254).refine((email) => !/[:/?&#%]/.test(email))]),
  phone: z.string().max(35).regex(/^[+0-9() .-]*$/),
  linkedinUrl: z.union([z.literal(""), webUrl.max(500).refine((url) => {
    const parsed = new URL(url);
    return !parsed.username && !parsed.password;
  })]),
  skills: z.array(skillSchema).max(40),
  education: z.array(z.strictObject({ en: degreeSchema, fr: degreeSchema })).max(20),
  bio: z.strictObject({ en: bioSchema, fr: bioSchema }),
  languages: z.array(spokenLanguageSchema).max(20).refine(
    (entries) => new Set(entries.map(({ id }) => id)).size === entries.length,
    "Language IDs must be unique",
  ),
});
export type PortfolioContent = z.output<typeof contentSchema>;
const etag = z.string().regex(/^[a-f0-9]{64}$/);
const assetKeys = z.enum(["cv_en", "cv_fr", "portrait"]);
export type AssetKey = z.output<typeof assetKeys>;
const contentResponse = z.object({
  content: contentSchema, revision: z.number().int().positive(),
  assets: z.partialRecord(assetKeys, etag),
  portraitPreview: z.string().max(64_000).regex(/^[A-Za-z0-9+/]+={0,2}$/).optional(),
});
export type ContentResponse = z.output<typeof contentResponse>;
export const uploadLimits = { pdf: 4_000_000, image: 3_000_000 };
const sessionSchema = z.object({ enabled: z.boolean(), authenticated: z.boolean() });
const inboxSchema = z.object({
  items: z.array(z.object({
    id: z.number(), name: z.string(), contact: z.string(), email: z.string().nullish(), company: z.string().nullish(),
    message: z.string(), created_at: z.string(),
  })),
  next: z.number().nullable(),
});
export type Inbox = z.output<typeof inboxSchema>;

export class PortfolioApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

async function requestApi(path: string, init?: RequestInit) {
  const response = await fetch(`/api${path}`, { ...init, credentials: "same-origin" });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new PortfolioApiError(response.status,
      typeof error?.detail === "string" ? error.detail : `Request failed (${response.status})`);
  }
  return response;
}

function jsonBody(method: string, data: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
}

export async function readPortfolioContent(response: Response) {
  return contentResponse.parse(await response.json());
}

export async function fetchPortfolioContent(signal?: AbortSignal) {
  return readPortfolioContent(await requestApi("/portfolio/content", { signal: signal ?? null, cache: "no-store" }));
}

export function portfolioAssetUrl(key: AssetKey, version: string) {
  const path = key === "portrait" ? "portrait" : `cv/${key.slice(3)}`;
  return `/api/assets/${path}?v=${encodeURIComponent(version)}`;
}

export async function adminSession() {
  return sessionSchema.parse(await (await requestApi("/admin/session")).json());
}
export async function adminLogin(password: string) {
  await requestApi("/admin/login", jsonBody("POST", { password }));
}
export async function adminLogout() {
  await requestApi("/admin/logout", { method: "POST" });
}
export async function adminSave(content: PortfolioContent, revision: number) {
  const saved = await requestApi("/admin/content", jsonBody("PUT", { content: contentSchema.parse(content), revision }));
  return contentResponse.parse(await saved.json());
}
export async function adminUpload(key: AssetKey, file: File) {
  const limit = key === "portrait" ? uploadLimits.image : uploadLimits.pdf;
  if (!file.size || file.size > limit) throw new Error(`Choose a nonempty file of at most ${limit / 1_000_000} MB.`);
  const response = await requestApi(`/admin/assets/${key}`, {
    method: "POST", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file,
  });
  return z.object({ key: assetKeys, etag }).parse(await response.json());
}
export async function adminSync() {
  const response = await requestApi("/admin/sync-github", { method: "POST" });
  return z.object({ repositories: z.number(), chunks: z.number() }).parse(await response.json());
}
export async function adminInbox(before?: number) {
  const query = before ? `?before=${before}` : "";
  return inboxSchema.parse(await (await requestApi(`/admin/contact-notes${query}`)).json());
}
export async function adminDeleteNote(id: number) {
  await requestApi(`/admin/contact-notes/${id}`, { method: "DELETE" });
}
