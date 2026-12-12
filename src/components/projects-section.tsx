/** Featured repository grid with a visible distinction between live and sample data.
 * Props: translated project copy, fetch state, and centralized API response.
 */
import { CardCover } from "./card-cover";
import { portfolioProfile } from "@/lib/portfolio-profile";
import { memo } from "react";
import { ArrowUpRight, FolderGit2, MessageSquareText, Star } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Language, PortfolioCopy } from "@/lib/portfolio-i18n";
import { projectTitle } from "@/lib/project-title";
import type { FeaturedProjectsResponse } from "@/services/api";

interface ProjectsSectionProps {
  copy: PortfolioCopy;
  language: Language;
  result: FeaturedProjectsResponse | null;
  loading: boolean;
  onAskAbout: (prompt: string) => void;
}

const projectGrid = "project-grid grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12";
const spans = Array.from({ length: 4 }, () => "lg:col-span-6");

export const ProjectsSection = memo(function ProjectsSection({
  copy,
  language,
  result,
  loading,
  onAskAbout,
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
              return (
                <article
                  className="project-item lg:col-span-6"
                  key={project.name}
                >
                  <CardCover src={project.coverImageUrl} seed={title} repositoryUrl={project.repositoryUrl} />
                  <div className="project-item-top">
                    <span className="aside-icon">
                      <FolderGit2 aria-hidden="true" />
                    </span>
                    {project.domain && <span className="domain-badge">{project.domain}</span>}
                  </div>
                  <h3>{title}</h3>
                  <p className="project-description">
                    {project[`summary_${language}`] || project.description || copy.projects.untagged}
                  </p>
                  <div className="project-meta">
                    <span className="project-language">
                      {project.language ?? copy.projects.untagged}
                    </span>
                    {typeof project.stars === "number" && (
                      <span className="project-stars">
                        <Star aria-hidden="true" />
                        {project.stars} {copy.projects.stars}
                      </span>
                    )}
                  </div>
                  <div className="project-tags">
                    {[
                      ...new Set([
                        ...(project.stack ?? []),
                        ...project.topics.filter((t) => t !== "portfolio-featured").slice(0, 3),
                      ]),
                    ].map((topic) => (
                      <span className="tech-tag" key={topic}>
                        {topic}
                      </span>
                    ))}
                  </div>
                  <div className="project-links">
                    <Button
                      size="sm"
                      className="ask-pill"
                      variant="outline"
                      onClick={() =>
                        onAskAbout(
                          copy.assistant.aboutExperiencePrompt.replace("{title}", title),
                        )
                      }
                    >
                      <MessageSquareText aria-hidden="true" /> {copy.header.ask}
                    </Button>
                    {project.demoUrl && (
                      <Button asChild className="project-link" size="sm" variant="ghost">
                        <a href={project.demoUrl} target="_blank" rel="noreferrer">
                          {copy.projects.demo}
                          <ArrowUpRight aria-hidden="true" />
                        </a>
                      </Button>
                    )}
                  </div>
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
