/** Editorial introduction, stack list, and verified contact actions.
 * Props: translated hero copy, stack labels, contact links, and assistant action.
 */
import { useState } from "react";
import { ArrowDownRight, Check, Copy, Linkedin, Mail, MessageSquareText, Phone } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PortfolioCopy } from "@/lib/portfolio-i18n";

interface HeroSectionProps {
  copy: PortfolioCopy;
  email: string;
  phone: string;
  linkedinUrl: string;
  onAsk: () => void;
}

const coreStack = [
  "Python",
  "FastAPI",
  "Apache Kafka",
  "Airflow",
  "PostgreSQL",
  "Qdrant",
  "Anaplan",
  "React",
  "Docker",
];

export function HeroSection({ copy, email, phone, linkedinUrl, onAsk }: HeroSectionProps) {
  const [copied, setCopied] = useState<"email" | "phone" | null>(null);
  const [copyFailed, setCopyFailed] = useState(false);

  async function copyContact(value: string, target: "email" | "phone") {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopied(target);
      setCopyFailed(false);
      window.setTimeout(() => setCopied(null), 1800);
    } catch {
      setCopyFailed(true);
      setCopied(null);
    }
  }

  return (
    <section className="hero-section site-wrap" aria-labelledby="hero-title">
      <div className="hero-grid">
        <div className="hero-copy">
          <p className="availability-line">
            <span className="availability-dot" aria-hidden="true" />
            {copy.hero.availability}
          </p>
          <p className="eyebrow hero-eyebrow">{copy.hero.eyebrow}</p>
          <h1 className="hero-title" id="hero-title">{copy.hero.headline}</h1>
          <p className="hero-subtitle">{copy.hero.subheadline}</p>
          <p className="hero-description">{copy.hero.introduction}</p>

          <div className="hero-actions">
            <Button className="hero-primary" onClick={onAsk} size="lg">
              <MessageSquareText aria-hidden="true" />
              {copy.hero.askButton}
              <ArrowDownRight aria-hidden="true" />
            </Button>
            <Button
              aria-label={email ? `Copy email ${email}` : copy.hero.emailUnavailable}
              className="contact-copy-button"
              disabled={!email}
              onClick={() => void copyContact(email, "email")}
              variant="outline"
            >
              {copied === "email" ? <Check aria-hidden="true" /> : <Mail aria-hidden="true" />}
              {copied === "email" ? copy.hero.copied : email ? copy.hero.copyEmail : copy.hero.emailUnavailable}
              {email && <Copy aria-hidden="true" className="copy-hint" />}
            </Button>
            <Button
              aria-label={phone ? `Copy phone ${phone}` : copy.hero.phoneUnavailable}
              className="contact-copy-button"
              disabled={!phone}
              onClick={() => void copyContact(phone, "phone")}
              variant="outline"
            >
              {copied === "phone" ? <Check aria-hidden="true" /> : <Phone aria-hidden="true" />}
              {copied === "phone" ? copy.hero.copied : phone ? copy.hero.copyPhone : copy.hero.phoneUnavailable}
              {phone && <Copy aria-hidden="true" className="copy-hint" />}
            </Button>
            {linkedinUrl ? (
              <Button asChild className="linkedin-button" variant="ghost">
                <a href={linkedinUrl} target="_blank" rel="noreferrer">
                  <Linkedin aria-hidden="true" />
                  <span>{copy.hero.linkedin}</span>
                </a>
              </Button>
            ) : (
              <Button aria-label={copy.hero.linkedinUnavailable} className="linkedin-button" disabled variant="ghost">
                <Linkedin aria-hidden="true" />
                <span>{copy.hero.linkedinUnavailable}</span>
              </Button>
            )}
          </div>
          <p aria-live="polite" className="copy-feedback">
            {copyFailed ? copy.hero.copyFailed : copied ? copy.hero.copied : ""}
          </p>
        </div>

        <aside className="hero-aside" aria-label={copy.hero.focusLabel}>
          <div className="aside-topline">
            <span className="eyebrow">{copy.hero.focusLabel}</span>
            <span className="mono-label">HA—01</span>
          </div>
          <div className="focus-list">
            {copy.hero.focus.map((item, index) => (
              <div className="focus-row" key={item}>
                <span className="focus-index">0{index + 1}</span>
                <span>{item}</span>
                <ArrowDownRight aria-hidden="true" />
              </div>
            ))}
          </div>
          <a className="scroll-cue" href="#experience">
            <span>{copy.hero.scrollCue}</span>
            <ArrowDownRight aria-hidden="true" />
          </a>
        </aside>
      </div>

      <div className="stack-block">
        <p className="eyebrow">{copy.hero.stackLabel}</p>
        <div className="stack-list">
          {coreStack.map((technology) => (
            <span className="stack-tag" key={technology}>{technology}</span>
          ))}
        </div>
      </div>
    </section>
  );
}