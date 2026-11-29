/** Three applied engineering case studies with contextual assistant shortcuts.
 * Props: translated experience copy and a callback for asking about one case.
 */
import { ArrowUpRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PortfolioCopy } from "@/lib/portfolio-i18n";

interface ExperienceSectionProps {
  copy: PortfolioCopy;
  onAskAbout: (prompt: string) => void;
}

export function ExperienceSection({ copy, onAskAbout }: ExperienceSectionProps) {
  return (
    <section className="section-block" id="experience" aria-labelledby="experience-title">
      <div className="site-wrap">
        <div className="section-heading">
          <p className="eyebrow">{copy.experience.eyebrow}</p>
          <div className="section-heading-row">
            <h2 id="experience-title">{copy.experience.title}</h2>
            <p>{copy.experience.description}</p>
          </div>
        </div>
        <div className="experience-grid">
          {copy.experience.items.map((item) => (
            <article className="experience-item" key={item.number}>
              <div className="experience-meta">
                <span className="mono-label">{item.number} / 03</span>
                <span className="experience-category">{item.category}</span>
              </div>
              <h3>{item.title}</h3>
              <p className="experience-organization">{item.organization}</p>
              <p className="experience-description">{item.description}</p>
              <div className="experience-tags">
                {item.stack.map((technology) => (
                  <span className="tech-tag" key={technology}>{technology}</span>
                ))}
              </div>
              <Button
                className="experience-ask"
                onClick={() =>
                  onAskAbout(copy.assistant.aboutExperiencePrompt.replace("{title}", item.title))
                }
                variant="ghost"
              >
                {copy.experience.askAbout}
                <ArrowUpRight aria-hidden="true" />
              </Button>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}