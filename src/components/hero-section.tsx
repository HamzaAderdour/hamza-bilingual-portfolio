/** Editorial introduction, stack list, and verified contact actions.
 * Props: translated hero copy, stack labels, contact links, and assistant action.
 */
import { memo, useState } from "react";
import {
  ArrowDownRight,
  Check,
  Copy,
  Github,
  Linkedin,
  Mail,
  MessageSquareText,
  Phone,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PortfolioCopy } from "@/lib/portfolio-i18n";

interface HeroSectionProps {
  copy: PortfolioCopy;
  portraitUrl: string;
  portraitPreview: string | undefined;
  email: string;
  phone: string;
  linkedinUrl: string;
  githubUsername: string;
  onAsk: (opener: HTMLButtonElement) => void;
}

export const HeroSection = memo(function HeroSection({
  copy,
  portraitUrl,
  portraitPreview,
  email,
  phone,
  linkedinUrl,
  githubUsername,
  onAsk,
}: HeroSectionProps) {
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
          <h1 className="hero-title" id="hero-title">
            {copy.hero.headline}
          </h1>
          <p className="hero-subtitle">{copy.hero.subheadline}</p>
          <p className="hero-description">{copy.hero.introduction}</p>

          <div className="hero-actions">
            <Button className="hero-primary" onClick={(event) => onAsk(event.currentTarget)} size="lg">
              <MessageSquareText aria-hidden="true" />
              {copy.hero.askButton}
              <ArrowDownRight aria-hidden="true" />
            </Button>
            <Button
              aria-label={email ? copy.hero.copyEmail : copy.hero.emailUnavailable}
              className="contact-copy-button"
              disabled={!email}
              onClick={() => void copyContact(email, "email")}
              variant="outline"
            >
              {copied === "email" ? <Check aria-hidden="true" /> : <Mail aria-hidden="true" />}
              {copied === "email"
                ? copy.hero.copied
                : email
                  ? copy.hero.copyEmail
                  : copy.hero.emailUnavailable}
              {email && <Copy aria-hidden="true" className="copy-hint" />}
            </Button>
            <Button
              aria-label={phone ? copy.hero.copyPhone : copy.hero.phoneUnavailable}
              className="contact-copy-button"
              disabled={!phone}
              onClick={() => void copyContact(phone, "phone")}
              variant="outline"
            >
              {copied === "phone" ? <Check aria-hidden="true" /> : <Phone aria-hidden="true" />}
              {copied === "phone"
                ? copy.hero.copied
                : phone
                  ? copy.hero.copyPhone
                  : copy.hero.phoneUnavailable}
              {phone && <Copy aria-hidden="true" className="copy-hint" />}
            </Button>
            <div className="hero-socials">
              {linkedinUrl ? (
                <Button asChild className="linkedin-button" variant="ghost">
                  <a href={linkedinUrl} target="_blank" rel="noreferrer">
                    <Linkedin aria-hidden="true" />
                    <span>{copy.hero.linkedin}</span>
                  </a>
                </Button>
              ) : (
                <Button
                  aria-label={copy.hero.linkedinUnavailable}
                  className="linkedin-button"
                  disabled
                  variant="ghost"
                >
                  <Linkedin aria-hidden="true" />
                  <span>{copy.hero.linkedinUnavailable}</span>
                </Button>
              )}
              {githubUsername && (
                <Button asChild className="linkedin-button" variant="ghost">
                  <a
                    href={`https://github.com/${encodeURIComponent(githubUsername)}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <Github aria-hidden="true" /> GitHub
                  </a>
                </Button>
              )}
            </div>
          </div>
          <p aria-live="polite" className="copy-feedback">
            {copyFailed ? copy.hero.copyFailed : copied ? copy.hero.copied : ""}
          </p>
        </div>

        <div className="portrait-frame">
          <span aria-hidden="true">HA</span>
          {portraitUrl && portraitPreview && (
            <img className="portrait-preview" alt="" aria-hidden="true"
              src={"data:image/webp;base64," + portraitPreview} />
          )}
          {portraitUrl && (
            <img
              key={portraitUrl}
              src={portraitUrl}
              fetchPriority="high"
              loading="eager"
              decoding="async"
              alt={copy.hero.headline}
              onError={(event) => { event.currentTarget.hidden = true; }}
            />
          )}
        </div>
      </div>
    </section>
  );
});
