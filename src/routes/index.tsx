/** Home page composition and state for the bilingual Hamza Aderdour portfolio.
 * Props: none; owns language, repository loading, and the HamzaOS drawer state.
 */
import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";

import { ContactSection } from "@/components/contact-section";
import { ExperienceSection } from "@/components/experience-section";
import { HamzaOSDrawer } from "@/components/hamza-os-drawer";
import { HeroSection } from "@/components/hero-section";
import { PortfolioHeader } from "@/components/portfolio-header";
import { ProjectsSection } from "@/components/projects-section";
import { portfolioCopy, type Language } from "@/lib/portfolio-i18n";
import { portfolioProfile } from "@/lib/portfolio-profile";
import { fetchFeaturedProjects, type FeaturedProjectsResponse } from "@/services/api";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Hamza Aderdour — Data & AI Engineering" },
      {
        name: "description",
        content:
          "Bilingual portfolio of Hamza Aderdour, Data & AI Engineering student and final-year internship candidate.",
      },
      { property: "og:title", content: "Hamza Aderdour — Data & AI Engineering" },
      {
        property: "og:description",
        content:
          "Data platforms, applied AI, and decision systems — selected engineering experience and projects.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Index,
});

function Index() {
  const [language, setLanguage] = useState<Language>("fr");
  const [chatOpen, setChatOpen] = useState(false);
  const [chatPrompt, setChatPrompt] = useState<string | null>(null);
  const [projectResult, setProjectResult] = useState<FeaturedProjectsResponse | null>(null);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const copy = portfolioCopy[language];

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  useEffect(() => {
    let active = true;
    void fetchFeaturedProjects(portfolioProfile.githubUsername, language).then((result) => {
      if (active) {
        setProjectResult(result);
        setProjectsLoading(false);
      }
    });
    return () => {
      active = false;
    };
  }, [language]);

  function openAssistant(prompt?: string) {
    setChatPrompt(prompt ?? null);
    setChatOpen(true);
  }

  return (
    <main className="portfolio-page">
      <PortfolioHeader
        copy={copy}
        cvUrl={portfolioProfile.cvUrl}
        language={language}
        onAsk={() => openAssistant()}
        onLanguageChange={setLanguage}
      />
      <HeroSection
        copy={copy}
        email={portfolioProfile.email}
        linkedinUrl={portfolioProfile.linkedinUrl}
        onAsk={() => openAssistant()}
        phone={portfolioProfile.phone}
      />
      <ExperienceSection
        copy={copy}
        onAskAbout={(prompt) => openAssistant(prompt)}
      />
      <ProjectsSection copy={copy} loading={projectsLoading} result={projectResult} />
      <ContactSection
        copy={copy}
        email={portfolioProfile.email}
        linkedinUrl={portfolioProfile.linkedinUrl}
        phone={portfolioProfile.phone}
      />
      <footer className="site-footer">
        <div className="site-wrap footer-inner">
          <a className="brand-lockup" href="#top" aria-label="Hamza Aderdour — home">
            <span className="brand-glyph">HA</span>
            <span className="brand-divider" aria-hidden="true" />
            <span className="brand-caption">DATA / AI</span>
          </a>
          <p>{copy.footer.note}</p>
          <a className="footer-top-link" href="#top">
            {copy.footer.top}<span aria-hidden="true">↑</span>
          </a>
        </div>
      </footer>
      <HamzaOSDrawer
        copy={copy}
        initialPrompt={chatPrompt}
        language={language}
        onOpenChange={setChatOpen}
        onPromptHandled={setChatPrompt}
        open={chatOpen}
      />
    </main>
  );
}