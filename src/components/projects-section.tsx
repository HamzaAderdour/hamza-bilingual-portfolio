/** Featured repository grid with a visible distinction between live and sample data.
 * Props: translated project copy, fetch state, and centralized API response.
 */
import { CardCover } from "./card-cover";
import { portfolioProfile } from "@/lib/portfolio-profile";
import { memo } from "react";
import { ArrowUpRight, Star } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Language, PortfolioCopy } from "@/lib/portfolio-i18n";
import { projectTitle } from "@/lib/project-title";
import type { FeaturedProjectsResponse } from "@/services/api";

const topicLabels: Record<string, { en: string; fr: string }> = {
  "case-study": { en: "Case study", fr: "Étude de cas" },
  "machine-learning": { en: "Machine learning", fr: "Apprentissage automatique" },
  "data-science": { en: "Data science", fr: "Science des données" },
  "data-engineering": { en: "Data engineering", fr: "Ingénierie des données" },
  "r-stats": { en: "Statistics in R", fr: "Statistiques en R" },
  "statistics": { en: "Statistics", fr: "Statistiques" },
  "microservices": { en: "Microservices", fr: "Microservices" },
  "process-automation": { en: "Process automation", fr: "Automatisation des processus" },
  "rag": { en: "RAG", fr: "RAG" },
  "bpmn": { en: "BPMN", fr: "BPMN" },
};

interface ProjectsSectionProps {
  copy: PortfolioCopy;
  language: Language;
  result: FeaturedProjectsResponse | null;
  loading: boolean;
}

const projectGrid = "project-grid grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12";
const spans = Array.from({ length: 4 }, () => "lg:col-span-6");

export const ProjectsSection = memo(function ProjectsSection({
  copy,
  language,
  result,
  loading,
}: ProjectsSectionProps) {
  const projects = result?.source === "github" ? result.projects.filter((project) => project.category !== "internship") : [];

  return (
    <section
      className="section-block projects-section"
      id="projects"
      aria-labelledby="projects-title"
    >
      <div className="site-wrap">
        <div className="section-heading">
          <p className="eyebrow">{copy.projects.eyebrow}</p>
          <div className="section-heading-row">
            <h2 id="projects-title">{copy.projects.title}</h2>
            <p>{copy.projects.description}</p>
          </div>
          {loading && <p role="status">{copy.projects.loading}</p>}
        </div>

        {loading ? (
          <div className={projectGrid} aria-hidden="true">
            {spans.map((span, index) => (
              <div className={`project-item project-skeleton ${span}`} key={index}>
                <div className="card-cover" />
                <span className="skeleton-block skeleton-domain" />
                <span className="skeleton-block skeleton-title" />
                <span className="skeleton-block skeleton-description" />
                <div className="project-tags">
                  <span className="skeleton-block skeleton-tag" />
                  <span className="skeleton-block skeleton-tag" />
                </div>
                <div className="project-links">
                  <span className="skeleton-block skeleton-link" />
                </div>
              </div>
            ))}
          </div>
        ) : projects.length > 0 ? (
          <div className={projectGrid}>
            {projects.map((project) => {
              const title = projectTitle(project, language);
              const summary = language === "fr"
                ? project.summary_fr?.trim()
                : project.summary_en?.trim() || project.description;
              const domain = language === "fr" ? project.domain_fr?.trim() : project.domain;
              const primaryStack = project.language && !/^(other|autre)$/i.test(project.language.trim())
                ? project.language : project.stack?.[0];
              return (
                <article
                  className="project-item lg:col-span-6"
                  key={project.name}
                >
                  <CardCover
                    src={project.coverImageUrl}
                    seed={title}
                    alt={copy.projects.coverAlt.replace("{title}", title)}
                    repositoryUrl={project.repositoryUrl}
                  />
                  <p className="domain-badge">{domain || copy.projects.category}</p>
                  <h3>{title}</h3>
                  <p className="project-description">
                    {summary || copy.projects.noDescription}
                  </p>
                  {(primaryStack || (project.stars ?? 0) >= 5) && (
                    <div className="project-meta">
                      {primaryStack && <span className="project-language">{primaryStack}</span>}
                      {project.stars !== undefined && project.stars >= 5 && (
                        <span className="project-stars">
                          <Star aria-hidden="true" />
                          {project.stars} {copy.projects.stars}
                        </span>
                      )}
                    </div>
                  )}
                  <div className="project-tags">
                    {[
                      ...new Set([
                        ...(project.stack ?? []),
                        ...project.topics.flatMap((topic) => {
                          const label = topicLabels[topic]?.[language];
                          return label ? [label] : [];
                        }).slice(0, 3),
                      ]),
                    ].map((topic) => (
                      <span className="tech-tag" key={topic}>
                        {topic}
                      </span>
                    ))}
                  </div>
                  {project.demoUrl && (
                    <div className="project-links">
                      <Button asChild className="project-link" size="sm" variant="ghost">
                        <a href={project.demoUrl} target="_blank" rel="noreferrer">
                          {copy.projects.demo}
                          <ArrowUpRight aria-hidden="true" />
                        </a>
                      </Button>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        ) : (
          <p className="project-empty">
            <a href={`https://github.com/${portfolioProfile.githubUsername}`}>
              {copy.projects.empty} ↗
            </a>
          </p>
        )}
      </div>
    </section>
  );
});
