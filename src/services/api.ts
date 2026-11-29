import { z } from "zod";

import type { Language } from "@/lib/portfolio-i18n";

export interface FeaturedProject {
  name: string;
  description: string;
  language: string | null;
  topics: string[];
  repositoryUrl?: string;
  demoUrl?: string;
  stars?: number;
  isSample: boolean;
}

export interface FeaturedProjectsResponse {
  projects: FeaturedProject[];
  source: "github" | "sample";
}

export interface ChatSource {
  label: string;
  href: string;
}

export interface ChatResponse {
  sources: ChatSource[];
}

export const contactNoteSchema = z.object({
  name: z.string().trim().min(2).max(80),
  companyOrEmail: z.string().trim().min(3).max(120),
  message: z.string().trim().min(10).max(1200),
});

export type ContactNote = z.infer<typeof contactNoteSchema>;

const sampleProjects: Record<Language, FeaturedProject[]> = {
  en: [
    {
      name: "smart-city-streaming-lab",
      description:
        "Sample entry based on the Smart City IoT experience: real-time ingestion with Kafka, Airflow, FastAPI, and Docker.",
      language: "Python",
      topics: ["Kafka", "Airflow", "FastAPI"],
      isSample: true,
    },
    {
      name: "aerovelo-warehouse-lab",
      description:
        "Sample entry based on the AeroVelo experience: a PostgreSQL Bronze–Silver–Gold warehouse with a React BI view.",
      language: "TypeScript",
      topics: ["PostgreSQL", "React", "BI"],
      isSample: true,
    },
    {
      name: "retail-planning-lab",
      description:
        "Sample entry based on the Givenchy experience: Anaplan EPM budgeting and retail forecasting workflows.",
      language: "Anaplan",
      topics: ["EPM", "Retail", "Forecasting"],
      isSample: true,
    },
  ],
  fr: [
    {
      name: "smart-city-streaming-lab",
      description:
        "Exemple inspiré de l’expérience Smart City IoT : ingestion temps réel avec Kafka, Airflow, FastAPI et Docker.",
      language: "Python",
      topics: ["Kafka", "Airflow", "FastAPI"],
      isSample: true,
    },
    {
      name: "aerovelo-warehouse-lab",
      description:
        "Exemple inspiré de l’expérience AeroVelo : entrepôt PostgreSQL Bronze–Silver–Gold et vue BI sous React.",
      language: "TypeScript",
      topics: ["PostgreSQL", "React", "BI"],
      isSample: true,
    },
    {
      name: "retail-planning-lab",
      description:
        "Exemple inspiré de l’expérience Givenchy : budgétisation Anaplan EPM et prévisions retail.",
      language: "Anaplan",
      topics: ["EPM", "Retail", "Prévisions"],
      isSample: true,
    },
  ],
};

const githubRepositorySchema = z.object({
  name: z.string().min(1).max(100),
  description: z.string().nullable(),
  language: z.string().nullable(),
  topics: z.array(z.string().max(40)).max(30).default([]),
  html_url: z.string().url(),
  homepage: z.string().nullable(),
  stargazers_count: z.number().int().nonnegative(),
  fork: z.boolean(),
  archived: z.boolean(),
});

const githubRepositoryListSchema = z.array(githubRepositorySchema).max(100);

const githubUsernamePattern = /^[a-z\d](?:[a-z\d]|-(?=[a-z\d])){0,38}$/i;

function safeWebUrl(value: string | null): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" && url.protocol !== "http:") return undefined;
    return url.toString();
  } catch {
    return undefined;
  }
}

export async function fetchFeaturedProjects(
  username: string,
  language: Language,
): Promise<FeaturedProjectsResponse> {
  const normalizedUsername = username.trim();
  if (!normalizedUsername || !githubUsernamePattern.test(normalizedUsername)) {
    return { projects: sampleProjects[language], source: "sample" };
  }

  try {
    const response = await fetch(
      `https://api.github.com/users/${encodeURIComponent(normalizedUsername)}/repos?sort=updated&per_page=30`,
      { headers: { Accept: "application/vnd.github+json" } },
    );
    if (!response.ok) return { projects: sampleProjects[language], source: "sample" };

    const payload: unknown = await response.json();
    const parsedRepositories = githubRepositoryListSchema.safeParse(payload);
    if (!parsedRepositories.success) {
      return { projects: sampleProjects[language], source: "sample" };
    }

    const projects = parsedRepositories.data
      .filter((repository) => !repository.fork && !repository.archived)
      .slice(0, 6)
      .map((repository): FeaturedProject => {
        const baseProject: FeaturedProject = {
          name: repository.name,
          description: repository.description?.trim() || "",
          language: repository.language,
          topics: repository.topics,
          repositoryUrl: repository.html_url,
          isSample: false,
        };
        const demoUrl = safeWebUrl(repository.homepage);
        if (demoUrl) baseProject.demoUrl = demoUrl;
        if (repository.stargazers_count > 0) baseProject.stars = repository.stargazers_count;
        return baseProject;
      });

    if (projects.length === 0) return { projects: [], source: "github" };
    return { projects, source: "github" };
  } catch {
    return { projects: sampleProjects[language], source: "sample" };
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
          "Hamza Aderdour est candidat à un stage de fin d’études en ingénierie data et IA. Son portfolio présente des expériences en planification Anaplan EPM, en streaming IoT avec Kafka et Airflow, et en entrepôt PostgreSQL avec une interface React.",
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
        "Hamza Aderdour is a Data & AI Engineering student and final-year internship candidate. The portfolio highlights Anaplan EPM planning, Kafka-based IoT streaming, and a PostgreSQL warehouse with a React interface.",
      sources: [{ label: "Profile", href: "#top" }, { label: "Experience", href: "#experience" }],
    };
  }
  return {
    body:
      "The work here connects ingestion, storage, and practical use: real-time pipelines, decision models, and readable interfaces. The listed stack includes Python, FastAPI, Kafka, Airflow, PostgreSQL, Qdrant, Anaplan, React, and Docker.",
    sources: [{ label: "Profile", href: "#top" }, { label: "Experience", href: "#experience" }],
  };
}

export async function streamChatMessage(
  message: string,
  language: Language,
  onChunk: (chunk: string) => void,
): Promise<ChatResponse> {
  const safeMessage = z.string().trim().min(1).max(500).parse(message);
  const response = assistantAnswer(safeMessage, language);
  const chunks = response.body.split(/(\s+)/).filter(Boolean);

  for (const chunk of chunks) {
    await new Promise<void>((resolve) => setTimeout(resolve, 16));
    onChunk(chunk);
  }

  return { sources: response.sources };
}

export async function submitContactNote(input: unknown): Promise<{ mode: "mock" }> {
  contactNoteSchema.parse(input);
  await new Promise<void>((resolve) => setTimeout(resolve, 250));
  return { mode: "mock" };
}