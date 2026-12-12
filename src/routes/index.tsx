import { useScrollToTop } from "@/lib/scroll-to-top";
/** Home page composition and state for the bilingual Hamza Aderdour portfolio.
 * Props: none; owns language, repository loading, and the MiniMe drawer state.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";

import { ContactSection } from "@/components/contact-section";
import { EducationSection, SkillsSection } from "@/components/education-section";
import { ExperienceSection } from "@/components/experience-section";
import { MiniMeDrawer } from "@/components/minime-drawer";
import { HeroSection } from "@/components/hero-section";
import { PortfolioHeader } from "@/components/portfolio-header";
import { ProjectsSection } from "@/components/projects-section";
import { portfolioCopy, type Language } from "@/lib/portfolio-i18n";
import { localAsset, portfolioProfile, resumeUrl } from "@/lib/portfolio-profile";
import { fetchFeaturedProjects, fetchPortfolioContent, portfolioAssetUrl, type ContentResponse, type FeaturedProjectsResponse } from "@/services/api";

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
  const scrollToTop = useScrollToTop();
  const [language, setLanguage] = useState<Language>("fr");
  const [chatOpen, setChatOpen] = useState(false);
  const [chatPrompt, setChatPrompt] = useState<string | null>(null);
  const [projectResult, setProjectResult] = useState<FeaturedProjectsResponse | null>(null);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [live, setLive] = useState<ContentResponse>();
  const profile = live?.content ?? portfolioProfile;
  const copy = useMemo(() => {
    const base = portfolioCopy[language];
    return {
      ...base,
      hero: { ...base.hero, ...profile.bio[language] },
      education: { ...base.education, degrees: profile.education.map((item) => item[language]) },
    };
  }, [language, profile]);
  const portraitUrl = live?.assets.portrait
    ? portfolioAssetUrl("portrait", live.assets.portrait)
    : localAsset(portfolioProfile.portrait);

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => void fetchPortfolioContent(controller.signal).then(setLive).catch(() => {});
    refresh();
    window.addEventListener("focus", refresh);
    return () => {
      controller.abort();
      window.removeEventListener("focus", refresh);
    };
  }, []);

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

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.classList.add("portfolio-revealed");
          observer.unobserve(entry.target);
        }
      },
      { threshold: 0.15 },
    );
    for (const card of document.querySelectorAll(
      ".section-heading, .experience-item, .project-item:not(.project-skeleton), .education-card, .skill-card, .contact-form",
    )) {
      if (
        !card.classList.contains("portfolio-revealed") &&
        card.getBoundingClientRect().top >= window.innerHeight
      ) {
        card.classList.add("reveal-pending");
        observer.observe(card);
      }
    }
    return () => observer.disconnect();
  }, [projectResult, language, live?.revision]);

  const openAssistant = useCallback((prompt?: string) => {
    setChatPrompt(prompt ?? null);
    setChatOpen(true);
  }, []);
  const openChat = useCallback(() => openAssistant(), [openAssistant]);

  return (
    <main className="portfolio-page" id="top" tabIndex={-1}>
      <PortfolioHeader
        copy={copy}
        cvUrl={resumeUrl(language, live?.assets)}
        language={language}
        onAsk={openChat}
        onLanguageChange={setLanguage}
      />
      <HeroSection
        githubUsername={portfolioProfile.githubUsername}
        portraitUrl={portraitUrl}
        copy={copy}
        email={profile.email}
        linkedinUrl={profile.linkedinUrl}
        onAsk={openChat}
        phone={profile.phone}
      />
      <ExperienceSection copy={copy} language={language} items={projectResult?.projects ?? []} onAskAbout={openAssistant} />
      <ProjectsSection
        onAskAbout={openAssistant}
        copy={copy}
        language={language}
        loading={projectsLoading}
        result={projectResult}
      />
      <SkillsSection language={language} skills={profile.skills} />
      <EducationSection copy={copy} />
      <ContactSection
        copy={copy}
        email={profile.email}
        linkedinUrl={profile.linkedinUrl}
        phone={profile.phone}
      />
      <footer className="site-footer">
        <div className="site-wrap footer-inner">
          <a className="brand-lockup" href="#top" onClick={scrollToTop} aria-label="Hamza Aderdour — home">
            <span className="brand-glyph">HA</span>
            <span className="brand-divider" aria-hidden="true" />
            <span className="brand-caption">DATA / AI</span>
          </a>
          <p>{copy.footer.note}</p>
          <a className="footer-top-link" href="#top" onClick={scrollToTop}>
            {copy.footer.top}
            <span aria-hidden="true">↑</span>
          </a>
        </div>
      </footer>
      <MiniMeDrawer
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
