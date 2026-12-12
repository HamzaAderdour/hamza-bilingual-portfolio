import { useScrollToTop } from "@/lib/scroll-to-top";
/** Shared sticky navigation and language controls for the portfolio.
 * Props: current language, translated copy, profile links, and the assistant opener.
 */
import { memo } from "react";
import { ArrowUpRight, Download, MessageSquareText } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PortfolioCopy, Language } from "@/lib/portfolio-i18n";

interface PortfolioHeaderProps {
  language: Language;
  copy: PortfolioCopy;
  cvUrl: string;
  onLanguageChange: (language: Language) => void;
  onAsk: () => void;
}

export const PortfolioHeader = memo(function PortfolioHeader({
  language,
  copy,
  cvUrl,
  onLanguageChange,
  onAsk,
}: PortfolioHeaderProps) {
  const scrollToTop = useScrollToTop();
  return (
    <header className="site-header">
      <div className="site-wrap header-inner">
        <a className="brand-lockup" href="#top" onClick={scrollToTop} aria-label="Hamza Aderdour — home">
          <span className="brand-glyph">HA</span>
          <span className="brand-divider" aria-hidden="true" />
          <span className="brand-caption">DATA / AI</span>
        </a>

        <nav className="site-nav" aria-label={copy.header.navigationLabel}>
          <a href="#experience">{copy.header.experience}</a>
          <a href="#projects">{copy.header.projects}</a>
          <a href="#education">{copy.header.education}</a>
          <Button className="nav-ask" variant="ghost" onClick={onAsk}>
            <MessageSquareText aria-hidden="true" />
            {copy.header.ask}
          </Button>
          <a href="#contact">{copy.header.contact}</a>
        </nav>

        <div className="header-actions">
          <div className="language-toggle" role="group" aria-label={copy.header.languageLabel}>
            {(["fr", "en"] as const).map((option) => (
              <Button
                aria-pressed={language === option}
                className="language-option"
                key={option}
                onClick={() => onLanguageChange(option)}
                size="sm"
                variant="ghost"
              >
                {option.toUpperCase()}
              </Button>
            ))}
          </div>
          {cvUrl ? (
            <Button asChild className="cv-button" size="sm">
              <a aria-label={copy.header.downloadCv} download="" href={cvUrl}>
                <Download aria-hidden="true" />
                <span>{copy.header.downloadCv}</span>
              </a>
            </Button>
          ) : (
            <Button
              aria-label={copy.header.cvUnavailable}
              title={copy.header.cvUnavailable}
              className="cv-button"
              disabled
              size="sm"
              variant="outline"
            >
              <Download aria-hidden="true" />
              <span>{copy.header.downloadCv}</span>
            </Button>
          )}
        </div>
      </div>
    </header>
  );
});
