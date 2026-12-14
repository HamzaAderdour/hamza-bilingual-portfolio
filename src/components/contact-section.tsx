/** Direct contact details and validated note form.
 * Props: translated contact copy and verified personal links for Hamza.
 */
import { memo, useState, type FormEvent } from "react";
import { ArrowUpRight, LoaderCircle, Send } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { PortfolioCopy } from "@/lib/portfolio-i18n";
import { contactNoteSchema, submitContactNote } from "@/services/api";

interface ContactSectionProps {
  copy: PortfolioCopy;
  email: string;
  phone: string;
  linkedinUrl: string;
  githubUsername: string;
}

export const ContactSection = memo(function ContactSection({
  copy,
  email,
  phone,
  linkedinUrl,
  githubUsername,
}: ContactSectionProps) {
  const [submitting, setSubmitting] = useState(false);
  const [status, setStatus] = useState<"idle" | "invalid-email" | "invalid" | "success" | "preview" | "failure">(
    "idle",
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setStatus("idle");
    const formData = new FormData(form);
    const validation = contactNoteSchema.safeParse({
      name: formData.get("name"),
      email: formData.get("email"),
      company: formData.get("company"),
      message: formData.get("message"),
    });

    if (!validation.success) {
      setStatus(validation.error.issues.some((issue) => issue.path[0] === "email") ? "invalid-email" : "invalid");
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitContactNote(validation.data);
      setStatus(result.mode === "live" ? "success" : "preview");
      if (result.mode === "live") form.reset();
    } catch {
      setStatus("failure");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="section-block contact-section" id="contact" aria-labelledby="contact-title">
      <div className="site-wrap">
        <div className="section-heading">
          <p className="eyebrow">{copy.contact.eyebrow}</p>
          <div className="section-heading-row">
            <h2 id="contact-title">{copy.contact.title}</h2>
            <p>{copy.contact.description}</p>
          </div>
        </div>

        <div className="contact-layout">
          <div className="contact-details">
            <div className="contact-detail-row">
              <span>{copy.contact.emailLabel}</span>
              {email ? (
                <a href={`mailto:${email}`}>
                  {email}
                  <ArrowUpRight aria-hidden="true" />
                </a>
              ) : (
                <span>{copy.contact.notAdded}</span>
              )}
            </div>
            <div className="contact-detail-row">
              <span>{copy.contact.phoneLabel}</span>
              {phone ? (
                <a href={`tel:${phone}`}>
                  {phone}
                </a>
              ) : (
                <span>{copy.contact.notAdded}</span>
              )}
            </div>
            <div className="contact-detail-row">
              <span>{copy.contact.linkedinLabel}</span>
              {linkedinUrl ? (
                <a href={linkedinUrl} target="_blank" rel="noreferrer">
                  LinkedIn
                  <ArrowUpRight aria-hidden="true" />
                </a>
              ) : (
                <span>{copy.contact.notAdded}</span>
              )}
            </div>
            <div className="contact-detail-row">
              <span>GitHub</span>
              <a href={`https://github.com/${encodeURIComponent(githubUsername)}`} target="_blank" rel="noreferrer">
                {githubUsername}
                <ArrowUpRight aria-hidden="true" />
              </a>
            </div>
          </div>

          <form className="contact-form" onSubmit={handleSubmit} noValidate>
            <label className="form-field">
              <span>{copy.contact.formName}</span>
              <Input
                autoComplete="name"
                maxLength={80}
                minLength={2}
                name="name"
                placeholder={copy.contact.formNamePlaceholder}
                required
              />
            </label>
            <label className="form-field">
              <span>{copy.contact.formEmail}</span>
              <Input
                aria-invalid={status === "invalid-email"}
                aria-describedby={status === "invalid-email" ? "contact-feedback" : undefined}
                autoComplete="email"
                maxLength={120}
                name="email"
                placeholder={copy.contact.formEmailPlaceholder}
                required
                type="email"
              />
            </label>
            <label className="form-field">
              <span>{copy.contact.formCompany}</span>
              <Input
                autoComplete="organization"
                maxLength={120}
                name="company"
                placeholder={copy.contact.formCompanyPlaceholder}
              />
            </label>
            <label className="form-field">
              <span>{copy.contact.formMessage}</span>
              <Textarea
                maxLength={1200}
                minLength={10}
                name="message"
                placeholder={copy.contact.formMessagePlaceholder}
                required
                rows={5}
              />
            </label>
            <div aria-live="polite" id="contact-feedback" className={`form-feedback form-feedback-${status}`}>
              {status === "success" && copy.contact.success}
              {status === "preview" && copy.contact.previewNotice}
              {status === "invalid-email" && copy.contact.invalidEmail}
              {status === "invalid" && copy.contact.invalid}
              {status === "failure" && copy.contact.failure}
            </div>
            <Button className="contact-submit" disabled={submitting} type="submit">
              {submitting ? (
                <LoaderCircle aria-hidden="true" className="spin-icon" />
              ) : (
                <Send aria-hidden="true" />
              )}
              {submitting ? copy.contact.sending : copy.contact.send}
            </Button>
          </form>
        </div>
      </div>
    </section>
  );
});
