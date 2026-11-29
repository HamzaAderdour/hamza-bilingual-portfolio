/** Featured repository grid with a visible distinction between live and sample data.
 * Props: translated project copy, fetch state, and centralized API response.
 */
import { ArrowUpRight, Github, Star } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PortfolioCopy } from "@/lib/portfolio-i18n";
import type { FeaturedProjectsResponse } from "@/services/api";

interface ProjectsSectionProps {
  copy: PortfolioCopy;
  result: FeaturedProjectsResponse | null;
  loading: boolean;
}

export function ProjectsSection({ copy, result, loading }: ProjectsSectionProps) {
  const projects = result?.projects ?? [];

  return (
    <section className="section-block projects-section" id="projects" aria-labelledby="projects-title">
      <div className="site-wrap">
        <div className="section-heading">
          <p className="eyebrow">{copy.projects.eyebrow}</p>
          <div className="section-heading-row">
            <h2 id="projects-title">{copy.projects.title}</h2>
            <p>{copy.projects.description}</p>
          </div>
          <p aria-live="polite" className="project-source-note">
            {loading
              ? copy.projects.loading
              : result?.source === "github"
                ? copy.projects.liveNotice
                : copy.projects.sampleNotice}
          </p>
        </div>

        {loading ? (
          <div className="project-loading" aria-label={copy.projects.loading}>
            <span className="loading-line" />
            <span className="loading-line" />
            <span className="loading-line" />
          </div>
        ) : projects.length > 0 ? (
          <div className="project-grid">
            {projects.map((project, index) => (
              <article className="project-item" key={`${project.name}-${index}`}>
                <div className="project-item-top">
                  <span className="mono-label">0{index + 1} / REPO</span>
                  {project.isSample && <span className="sample-label">{copy.projects.sampleLabel}</span>}
                </div>
                <h3>{project.name}</h3>
                <p className="project-description">
                  {project.description || copy.projects.untagged}
                </p>
                <div className="project-meta">
                  <span className="project-language">{project.language ?? copy.projects.untagged}</span>
                  {typeof project.stars === "number" && (
                    <span className="project-stars">
                      <Star aria-hidden="true" />
                      {project.stars} {copy.projects.stars}
                    </span>
                  )}
                </div>
                <div className="project-tags">
                  {project.topics.map((topic) => (
                    <span className="tech-tag" key={topic}>{topic}</span>
                  ))}
                </div>
                <div className="project-links">
                  {project.repositoryUrl ? (
                    <Button asChild className="project-link" size="sm" variant="outline">
                      <a href={project.repositoryUrl} target="_blank" rel="noreferrer">
                        <Github aria-hidden="true" />
                        {copy.projects.repository}
                        <ArrowUpRight aria-hidden="true" />
                      </a>
                    </Button>
                  ) : (
                    <span className="project-link-pending">{copy.projects.sampleLabel}</span>
                  )}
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
            ))}
          </div>
        ) : (
          <p className="project-empty">{copy.projects.empty}</p>
        )}
      </div>
    </section>
  );
}