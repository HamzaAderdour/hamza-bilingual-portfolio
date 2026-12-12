import { memo } from "react";
import { MessageSquareText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CardCover } from "./card-cover";
import { projectTitle } from "@/lib/project-title";
import type { Language, PortfolioCopy } from "@/lib/portfolio-i18n";
import type { FeaturedProject } from "@/services/api";

interface ExperienceSectionProps {
  copy: PortfolioCopy;
  language: Language;
  items: FeaturedProject[];
  onAskAbout: (prompt: string) => void;
}

export const ExperienceSection = memo(function ExperienceSection({
  copy, language, items, onAskAbout,
}: ExperienceSectionProps) {
  const internships = items.filter((item) => item.category === "internship").sort(
    (a, b) => (b.start_date ?? "").localeCompare(a.start_date ?? ""),
  );
  return (
    <section className="section-block" id="experience" aria-labelledby="experience-title">
      <div className="site-wrap">
        <div className="section-heading"><h2 id="experience-title">{copy.experience.title}</h2></div>
        <div className="experience-grid">
          {internships.map((item, index) => {
            const title = projectTitle(item, language);
            const details = [item.organization, item[`location_${language}`], item[`period_${language}`]].filter(Boolean);
            return (
              <article className="experience-item" key={item.name}>
                <div className="experience-content">
                  <span className="experience-number" aria-hidden="true">{String(index + 1).padStart(2, "0")}.</span>
                  <h3>{title}</h3>
                  <p className="experience-organization">{details.join(" · ")}</p>
                  <p>{item[`role_${language}`]}</p>
                  <p className="experience-description">{item[`summary_${language}`] || item.description}</p>
                  <div className="experience-tags">
                    {(item.stack ?? []).map((tech) => <span className="tech-tag" key={tech}>{tech}</span>)}
                  </div>
                  <Button className="ask-pill" variant="outline" onClick={() =>
                    onAskAbout(copy.assistant.aboutExperiencePrompt.replace("{title}", title))
                  }>
                    <MessageSquareText aria-hidden="true" /> {copy.header.ask}
                  </Button>
                </div>
                <CardCover src={item.coverImageUrl} seed={title} repositoryUrl={item.repositoryUrl} />
              </article>
            );
          })}
          {internships.length === 0 && <p>{copy.projects.empty}</p>}
        </div>
      </div>
    </section>
  );
});
