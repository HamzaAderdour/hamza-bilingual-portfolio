import { memo } from "react";
import { SkillIcon } from "@/components/skill-icon";
import type { PortfolioContent } from "@/services/api";
import type { Language, PortfolioCopy } from "@/lib/portfolio-i18n";

export const SkillsSection = memo(function SkillsSection({ language, skills }: { language: Language; skills: PortfolioContent["skills"] }) {
  return (
    <section className="section-block" id="skills" aria-labelledby="skills-title">
      <div className="site-wrap">
        <div className="section-heading">
          <h2 id="skills-title">{language === "fr" ? "Mes compétences techniques" : "My technical skills"}</h2>
        </div>
        <div className="technology-grid">
          {skills.map((skill, index) => (
            <article className="skill-card" key={`${skill.name}-${index}`}>
              <div className="skill-card-heading">
                <h3>{skill.name}</h3>
                <SkillIcon icon={skill.icon} color={skill.color} />
              </div>
              <p>{skill[language]}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
});

export const EducationSection = memo(function EducationSection({ copy, language, languages }: {
  copy: PortfolioCopy;
  language: Language;
  languages: PortfolioContent["languages"];
}) {
  return (
    <section className="section-block" id="education" aria-labelledby="education-title">
      <div className="site-wrap">
        <div className="section-heading"><h2 id="education-title">{copy.education.title}</h2></div>
        <ol className="education-timeline">
          {copy.education.degrees.map(({ school, name, period }, index) => (
            <li className="education-card" key={`${name}-${index}`}>
              <p className="education-period">{period}</p>
              <h3>{name}</h3>
              <p>{school}</p>
            </li>
          ))}
        </ol>
        {languages.length > 0 && (
          <div className="spoken-languages">
            <h3>{copy.education.spokenLanguages}</h3>
            <dl>
              {languages.map((item) => (
                <div key={item.id}>
                  <dt>{item[`name_${language}`]}</dt>
                  <dd>{item[`level_${language}`]}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
      </div>
    </section>
  );
});
