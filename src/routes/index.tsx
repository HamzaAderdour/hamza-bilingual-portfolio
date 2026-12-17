import { useScrollToTop } from "@/lib/scroll-to-top";
/** Home page composition and state for the bilingual Hamza Aderdour portfolio.
 * Props: none; owns language, repository loading, and the MiniMe drawer state.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { createServerFn } from "@tanstack/react-start";

import { ContactSection } from "@/components/contact-section";
import { EducationSection, SkillsSection } from "@/components/education-section";
import { ExperienceSection } from "@/components/experience-section";
import { MiniMeDrawer } from "@/components/minime-drawer";
import { HeroSection } from "@/components/hero-section";
import { PortfolioHeader } from "@/components/portfolio-header";
import { ProjectsSection } from "@/components/projects-section";
import { portfolioCopy, type Language } from "@/lib/portfolio-i18n";
import { localAsset, portfolioProfile, resumeUrl } from "@/lib/portfolio-profile";
import { fetchFeaturedProjects, fetchPortfolioContent, portfolioAssetUrl, readPortfolioContent, type ContentResponse, type FeaturedProjectsResponse } from "@/services/api";

const loadPortfolio = createServerFn().handler(async (): Promise<ContentResponse | null> => {
  const { proxyApi } = await import("@/lib/api-proxy.server");
  try {
    const response = await proxyApi(new Request("http://localhost/api/portfolio/content", {
      signal: AbortSignal.timeout(3500),
    }), undefined);
    return response.ok ? await readPortfolioContent(response) : null;
  } catch {
    return null;
  }
});

export const Route = createFileRoute("/")({
  loader: () => loadPortfolio(),
  head: () => ({
    meta: [
      { title: portfolioCopy.fr.pageTitle },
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
  const chatOpener = useRef<HTMLElement | null>(null);
  const [projectResult, setProjectResult] = useState<FeaturedProjectsResponse | null>(null);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const initialContent = Route.useLoaderData();
  const [live, setLive] = useState(initialContent);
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
    : live ? localAsset(portfolioProfile.portrait) : "";

  useEffect(() => {
    let controller: AbortController | undefined;
    const refresh = () => {
      controller?.abort();
      const request = new AbortController();
      controller = request;
      void fetchPortfolioContent(request.signal).then((result) => {
        if (!request.signal.aborted) setLive(result);
      }).catch(() => {});
    };
    if (!initialContent) refresh();
    window.addEventListener("focus", refresh);
    return () => {
      controller?.abort();
      window.removeEventListener("focus", refresh);
    };
  }, [initialContent]);

  useEffect(() => {
    document.documentElement.lang = language;
    document.title = portfolioCopy[language].pageTitle;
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
      ".section-heading, .experience-item:not(:first-child), .project-item:not(.project-skeleton), .education-card, .skill-category-card, .contact-form",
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

  const openChat = useCallback((opener: HTMLButtonElement) => {
    chatOpener.current = opener;
    setChatOpen(true);
  }, []);
  const restoreChatFocus = useCallback((event: Event) => {
    if (!chatOpener.current?.isConnected) return;
    event.preventDefault();
    chatOpener.current.focus();
    chatOpener.current = null;
  }, []);

  return (
    <main className="portfolio-page" id="top" tabIndex={-1}>
      <PortfolioHeader
        copy={copy}
        cvUrl={resumeUrl(language, live?.assets)}
        language={language}
        onLanguageChange={setLanguage}
      />
      <HeroSection
        githubUsername={portfolioProfile.githubUsername}
        portraitUrl={portraitUrl}
        portraitPreview={live?.portraitPreview}
        copy={copy}
        email={profile.email}
        linkedinUrl={profile.linkedinUrl}
        onAsk={openChat}
        phone={profile.phone}
      />
      <ExperienceSection copy={copy} language={language} items={projectResult?.projects ?? []} />
      <ProjectsSection
        copy={copy}
        language={language}
        loading={projectsLoading}
        result={projectResult}
      />
      <SkillsSection language={language} skills={profile.skills} />
      <EducationSection copy={copy} language={language} languages={profile.languages} />
      <ContactSection
        copy={copy}
        githubUsername={portfolioProfile.githubUsername}
        email={profile.email}
        linkedinUrl={profile.linkedinUrl}
        phone={profile.phone}
      />
      <footer className="site-footer">
        <div className="site-wrap footer-inner">
          <a className="brand-lockup" href="#top" onClick={scrollToTop} aria-label={copy.header.home}>
            <span className="brand-glyph">HA</span>
            <span className="brand-divider" aria-hidden="true" />
            <span className="brand-caption">{copy.header.brand}</span>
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
        language={language}
        onOpenChange={setChatOpen}
        onCloseAutoFocus={restoreChatFocus}
        open={chatOpen}
      />
    </main>
  );
}
