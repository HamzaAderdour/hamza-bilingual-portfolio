import { skillCategories, skillCategoryIds } from "@/lib/skill-categories";
import { SkillIconPicker } from "@/components/skill-icon-picker";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { portfolioContent } from "@/data/portfolio-content";
import {
  adminDeleteNote, adminInbox, adminLogin, adminLogout, adminSave, adminSession,
  adminSync, adminUpload, fetchFeaturedProjects, fetchPortfolioContent, portfolioAssetUrl,
  PortfolioApiError, type AssetKey, type ContentResponse, type Inbox,
  type PortfolioContent,
} from "@/services/api";

export const Route = createFileRoute("/admin")({
  head: () => ({ meta: [
    { title: "Portfolio admin" },
    { name: "robots", content: "noindex, nofollow" },
  ] }),
  component: Admin,
});

const locales = ["fr", "en"] as const;
const tabs = ["Profile & CVs", "Skills & Education", "GitHub Sync", "Inbox"] as const;
const assets: { key: AssetKey; name: string; accept: string; limit: string }[] = [
  { key: "cv_fr", name: "French CV", accept: "application/pdf,.pdf", limit: "PDF, up to 4 MB" },
  { key: "cv_en", name: "English CV", accept: "application/pdf,.pdf", limit: "PDF, up to 4 MB" },
  { key: "portrait", name: "Portrait", accept: "image/jpeg,image/png,image/webp", limit: "JPEG, PNG, or WebP, up to 3 MB" },
];

function errorMessage(error: unknown) {
  if (error instanceof PortfolioApiError || (error instanceof Error && error.name === "Error")) {
    return error.message;
  }
  return "Check the fields and try again.";
}

function Admin() {
  const [session, setSession] = useState<Awaited<ReturnType<typeof adminSession>>>();
  const [checking, setChecking] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<(typeof tabs)[number]>(tabs[0]);
  const [data, setData] = useState<ContentResponse>();
  const [draft, setDraft] = useState<PortfolioContent>();
  const [status, setStatus] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void adminSession().then(async (info) => {
      if (controller.signal.aborted) return;
      setSession(info);
      if (info.authenticated) {
        const current = await fetchPortfolioContent(controller.signal);
        if (controller.signal.aborted) return;
        setData(current);
        setDraft(current.content);
      }
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(errorMessage(reason));
    }).finally(() => {
      if (!controller.signal.aborted) setChecking(false);
    });
    return () => controller.abort();
  }, [attempt]);

  const dirty = !!draft && JSON.stringify(draft) !== JSON.stringify(data?.content);

  useEffect(() => {
    if (!dirty) return;
    const prevent = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", prevent);
    return () => window.removeEventListener("beforeunload", prevent);
  }, [dirty]);

  async function perform(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    setStatus("");
    try {
      await work();
    } catch (reason) {
      setError(errorMessage(reason));
      if (reason instanceof PortfolioApiError && reason.status === 401 && session?.authenticated) {
        setSession({ enabled: true, authenticated: false });
        setDraft(undefined);
        setData(undefined);
      }
    } finally {
      setBusy(false);
    }
  }

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const password = String(new FormData(form).get("password") ?? "");
    form.reset();
    await perform(async () => {
      await adminLogin(password);
      setChecking(true);
      setAttempt((value) => value + 1);
    });
  }

  function upload(key: AssetKey, files: FileList | null) {
    if (busy || !files?.length) return;
    if (files.length !== 1) {
      setError("Choose one file at a time.");
      return;
    }
    const file = files[0]!;
    void perform(async () => {
      const result = await adminUpload(key, file);
      setData((previous) => previous && ({
        ...previous, assets: { ...previous.assets, [result.key]: result.etag },
      }));
      setStatus("Upload saved.");
    });
  }

  return (
    <main className="admin-page site-wrap">
      <header className="admin-header">
        <div><Link to="/">← Portfolio</Link><h1>Portfolio admin</h1></div>
        {session?.authenticated && (
          <Button variant="outline" disabled={busy} onClick={() => {
            if (dirty && !window.confirm("Sign out and discard unsaved edits?")) return;
            void perform(async () => {
              await adminLogout();
              setSession({ enabled: true, authenticated: false });
              setData(undefined);
              setDraft(undefined);
            });
          }}>Sign out</Button>
        )}
      </header>

      {error && <p className="admin-error" role="alert">{error}</p>}
      {status && <p className="admin-status" role="status">{status}</p>}
      {checking ? <p role="status">Checking session…</p> : !session ? (
        <Button onClick={() => { setError(""); setChecking(true); setAttempt((n) => n + 1); }}>Retry</Button>
      ) : !session.enabled ? (
        <p>Admin sign-in is disabled. Configure the backend admin settings to enable it.</p>
      ) : !session.authenticated ? (
        <form className="admin-panel admin-login" onSubmit={(event) => void signIn(event)}>
          <h2>Sign in</h2>
          <label>Password<Input name="password" type="password" autoComplete="current-password" required maxLength={512} /></label>
          <Button disabled={busy} type="submit">{busy ? "Signing in…" : "Sign in"}</Button>
        </form>
      ) : !draft || !data ? (
        <Button onClick={() => { setError(""); setChecking(true); setAttempt((n) => n + 1); }}>Reload content</Button>
      ) : (
        <>
          <nav className="admin-tabs" aria-label="Dashboard sections">
            {tabs.map((name) => (
              <Button key={name} variant={name === tab ? "default" : "outline"}
                aria-pressed={name === tab} onClick={() => setTab(name)}>{name}</Button>
            ))}
          </nav>
          {(tab === tabs[0] || tab === tabs[1]) && (
            <form className="admin-panel" onSubmit={(event) => {
              event.preventDefault();
              void perform(async () => {
                const saved = await adminSave(draft, data.revision);
                setData(saved);
                setDraft(saved.content);
                setStatus("Portfolio published.");
              });
            }}>
              <fieldset disabled={busy} className="admin-fields">
                <h2>{tab}</h2>
                {tab === tabs[0] ? (
                  <>
                    <div className="admin-grid">
                      {locales.map((lang) => (
                        <fieldset className="admin-group" key={lang}>
                          <legend>{lang === "fr" ? "French profile" : "English profile"}</legend>
                          {(["headline", "subheadline", "availability", "introduction"] as const).map((key) => (
                            <Field key={key} name={key[0]!.toUpperCase() + key.slice(1)}
                              value={draft.bio[lang][key]} long={key === "introduction"}
                              length={key === "introduction" ? 800 : 160} required={key !== "introduction"}
                              onChange={(value) => setDraft({
                                ...draft, bio: { ...draft.bio, [lang]: { ...draft.bio[lang], [key]: value } },
                              })} />
                          ))}
                        </fieldset>
                      ))}
                    </div>
                    <div className="admin-grid">
                      <Field name="Email" type="email" length={254} value={draft.email} onChange={(email) => setDraft({ ...draft, email })} />
                      <Field name="Phone" type="tel" length={35} value={draft.phone} onChange={(phone) => setDraft({ ...draft, phone })} />
                      <Field name="LinkedIn URL" type="url" length={500} value={draft.linkedinUrl} onChange={(linkedinUrl) => setDraft({ ...draft, linkedinUrl })} />
                    </div>
                  </>
                ) : <OrderedEditors draft={draft} onChange={setDraft} />}
                <div className="admin-actions">
                  <Button type="submit" disabled={!dirty}>Save content</Button>
                  <Button type="button" variant="outline" disabled={!dirty} onClick={() => setDraft(data.content)}>Discard edits</Button>
                  <Button type="button" variant="outline" onClick={() => {
                    if (dirty && !window.confirm("Reload and discard unsaved edits?")) return;
                    void perform(async () => {
                      const latest = await fetchPortfolioContent();
                      setData(latest);
                      setDraft(latest.content);
                    });
                  }}>Reload saved content</Button>
                </div>
              </fieldset>
            </form>
          )}
          {tab === tabs[0] && (
            <section className="admin-panel" aria-labelledby="admin-assets">
              <h2 id="admin-assets">Uploads</h2>
              <div className="admin-grid">
                {assets.map(({ key, name, accept, limit }) => (
                  <div key={key} className="admin-drop" onDragOver={(event) => event.preventDefault()}
                    onDrop={(event) => { event.preventDefault(); upload(key, event.dataTransfer.files); }}>
                    <label>
                      <strong>{name}</strong>
                      <span>{limit}. Drop a file or choose one to publish it.</span>
                      <Input type="file" accept={accept} disabled={busy} onChange={(event) => {
                        upload(key, event.currentTarget.files);
                        event.currentTarget.value = "";
                      }} />
                    </label>
                    {data.assets[key] && <a href={portfolioAssetUrl(key, data.assets[key])}>Open current {name}</a>}
                  </div>
                ))}
              </div>
            </section>
          )}
          {tab === tabs[2] && <SyncPanel busy={busy} perform={perform} />}
          {tab === tabs[3] && <InboxPanel busy={busy} perform={perform} />}
        </>
      )}
    </main>
  );
}

function Field({ name, value, onChange, long, type = "text", length = 160, required = false }: {
  name: string; value: string; onChange: (value: string) => void;
  long?: boolean; type?: string; length?: number; required?: boolean;
}) {
  return <label>{name}{long ? (
    <Textarea rows={3} value={value} maxLength={length} required={required}
      onChange={(event) => onChange(event.currentTarget.value)} />
  ) : (
    <Input type={type} value={value} maxLength={length} required={required}
      onChange={(event) => onChange(event.currentTarget.value)} />
  )}</label>;
}

function move<T>(items: T[], index: number, target: number) {
  const copy = items.slice();
  [copy[index], copy[target]] = [items[target]!, items[index]!];
  return copy;
}

function RowActions<T>({ items, index, replace }: { items: T[]; index: number; replace: (items: T[]) => void }) {
  return <div className="admin-actions">
    <Button type="button" variant="outline" size="sm" disabled={index === 0} onClick={() => replace(move(items, index, index - 1))}>Move up</Button>
    <Button type="button" variant="outline" size="sm" disabled={index === items.length - 1} onClick={() => replace(move(items, index, index + 1))}>Move down</Button>
    <Button type="button" variant="outline" size="sm" onClick={() => replace(items.filter((_, i) => i !== index))}>Remove</Button>
  </div>;
}

function SkillEditors({ skills, setSkills }: {
  skills: PortfolioContent["skills"];
  setSkills: (skills: PortfolioContent["skills"]) => void;
}) {
  const labelPrefix = useId();
  return (
    <section className="admin-skills" aria-labelledby="admin-skills-title">
      <h3 id="admin-skills-title">Skills / Compétences</h3>
      {skillCategoryIds.map((category, groupIndex) => {
        const group = skills.filter((skill) => skill.category === category);
        const elsewhere = skills.filter((skill) => skill.category !== category);
        const replace = (items: typeof skills) => setSkills([...elsewhere, ...items]);
        return (
          <details className="admin-skill-category" open={groupIndex === 0} key={category}>
            <summary>
              <span>{skillCategories[category].en} <span lang="fr">/ {skillCategories[category].fr}</span></span>
              <span>{group.length}</span>
            </summary>
            <div className="admin-skill-entries">
              {group.map((skill, index) => {
                const categoryLabel = [labelPrefix, category, index].join("-");
                const edit = (patch: Partial<typeof skill>) => replace(
                  group.map((item, position) => position === index ? { ...item, ...patch } : item),
                );
                return (
                  <fieldset className="admin-group" key={index}>
                    <legend>{skill.name || "New skill"}</legend>
                    <div className="admin-grid">
                      <Field name="Label" required value={skill.name} onChange={(name) => edit({ name })} />
                      <label>
                        <span id={categoryLabel}>Category / Catégorie</span>
                        <select aria-labelledby={categoryLabel} value={category} onChange={(event) => {
                          const next = skillCategoryIds.find((id) => id === event.currentTarget.value);
                          if (next) edit({ category: next });
                        }}>
                          {skillCategoryIds.map((id) => (
                            <option value={id} key={id}>{skillCategories[id].en} / {skillCategories[id].fr}</option>
                          ))}
                        </select>
                      </label>
                      <SkillIconPicker icon={skill.icon} color={skill.color}
                        onSelect={(icon) => edit({ icon: icon.key, color: icon.color })} />
                      <label>Icon color<input type="color" value={skill.color}
                        onChange={(event) => edit({ color: event.currentTarget.value })} /></label>
                      <Field name="French description" long length={800} value={skill.fr} onChange={(fr) => edit({ fr })} />
                      <Field name="English description" long length={800} value={skill.en} onChange={(en) => edit({ en })} />
                    </div>
                    <RowActions items={group} index={index} replace={replace} />
                  </fieldset>
                );
              })}
              <Button type="button" variant="outline" disabled={skills.length >= 40} onClick={() =>
                replace([...group, { category, name: "", icon: "python", color: "#3776ab", fr: "", en: "" }])
              }>Add skill</Button>
            </div>
          </details>
        );
      })}
    </section>
  );
}

function OrderedEditors({ draft, onChange }: { draft: PortfolioContent; onChange: (value: PortfolioContent) => void }) {
  const { skills, education } = draft;
  const setEducation = (next: typeof education) => onChange({ ...draft, education: next });
  return (
    <>
      <SkillEditors skills={skills} setSkills={(next) => onChange({ ...draft, skills: next })} />
      <h3>Education timeline</h3>
      {education.map((degree, index) => (
        <fieldset className="admin-group" key={index}>
          <legend>Education {index + 1}</legend>
          <div className="admin-grid">
            {locales.map((lang) => <div className="admin-fields" key={lang}>
              <h4>{lang === "fr" ? "French entry" : "English entry"}</h4>
              {(["name", "school", "period"] as const).map((key) => (
                <Field key={key} name={key[0]!.toUpperCase() + key.slice(1)} required
                  value={degree[lang][key]} onChange={(value) => setEducation(
                    education.map((item, i) => i === index ? { ...item, [lang]: { ...item[lang], [key]: value } } : item),
                  )} />
              ))}
            </div>)}
          </div>
          <RowActions items={education} index={index} replace={setEducation} />
        </fieldset>
      ))}
      <Button type="button" variant="outline" disabled={education.length >= 20} onClick={() => setEducation([
        ...education, { fr: { name: "", school: "", period: "" }, en: { name: "", school: "", period: "" } },
      ])}>Add education entry</Button>
      <LanguagesEditor items={draft.languages} replace={(languages) => onChange({ ...draft, languages })} />
    </>
  );
}

const languageFields = [
  ["name_fr", "French name"], ["level_fr", "French proficiency"],
  ["name_en", "English name"], ["level_en", "English proficiency"],
] as const;

function LanguagesEditor({ items, replace }: {
  items: PortfolioContent["languages"];
  replace: (items: PortfolioContent["languages"]) => void;
}) {
  return (
    <section className="admin-fields" aria-labelledby="admin-languages">
      <h3 id="admin-languages">Languages</h3>
      {items.map((entry, index) => (
        <fieldset key={entry.id} className="admin-group">
          <legend>{entry.name_en || `Language ${index + 1}`}</legend>
          <div className="admin-grid">
            {languageFields.map(([field, label]) => (
              <Field key={field} name={label} required value={entry[field]} onChange={(value) =>
                replace(items.map((item) => item.id === entry.id ? { ...item, [field]: value } : item))
              } />
            ))}
          </div>
          <RowActions items={items} index={index} replace={replace} />
        </fieldset>
      ))}
      <Button type="button" variant="outline" disabled={items.length >= 20} onClick={() => replace([
        ...items, { id: crypto.randomUUID(), name_fr: "", name_en: "", level_fr: "", level_en: "" },
      ])}>Add language</Button>
    </section>
  );
}

type ActionProps = { busy: boolean; perform: (work: () => Promise<void>) => Promise<void> };

function SyncPanel({ busy, perform }: ActionProps) {
  const [summary, setSummary] = useState<string>();
  const [feed, setFeed] = useState<Awaited<ReturnType<typeof fetchFeaturedProjects>>>();
  const refresh = () => fetchFeaturedProjects(portfolioContent.githubUsername, "en").then(setFeed);
  useEffect(() => { void refresh(); }, []);
  return <section className="admin-panel">
    <h2>GitHub Sync</h2>
    <Button disabled={busy} onClick={() => void perform(async () => {
      setSummary(undefined);
      const result = await adminSync();
      setSummary(`Synced ${result.repositories} repositories and ${result.chunks} README chunks.`);
      await refresh();
    })}>{busy ? "Syncing…" : "Sync GitHub & MiniMe"}</Button>
    {summary && <p role="status">{summary}</p>}
    {feed?.source === "github" ? (
      <>
        <p>{feed.projects.length} repositories · {feed.projects.filter((item) => item.category === "internship").length} experiences</p>
        <ul className="admin-repos">{feed.projects.map((item) => (
          <li key={item.name}>{item.title_en || item.display_title || item.name}
            {item.category === "internship" && <small> · Experience</small>}</li>
        ))}</ul>
      </>
    ) : <p>{feed ? "Repository list unavailable." : "Loading repositories…"}</p>}
  </section>;
}

function InboxPanel({ busy, perform }: ActionProps) {
  const [page, setPage] = useState<Inbox>();
  const [before, setBefore] = useState<number>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void adminInbox().then((value) => { if (active) setPage(value); })
      .catch((reason: unknown) => { if (active) setError(errorMessage(reason)); });
    return () => { active = false; };
  }, []);
  function load(cursor?: number) {
    void perform(async () => {
      setPage(await adminInbox(cursor));
      setBefore(cursor);
      setError("");
    });
  }
  return <section className="admin-panel">
    <h2>Recruiter Inbox</h2>
    {error && <p role="alert" className="admin-error">{error}</p>}
    <div className="admin-actions">
      <Button disabled={busy} variant="outline" onClick={() => load()}>Refresh newest</Button>
      {page?.next && <Button disabled={busy} variant="outline" onClick={() => load(page.next!)}>Next page</Button>}
    </div>
    {page ? page.items.length === 0 && <p>No notes on this page.</p> : !error && <p>Loading messages…</p>}
    {page?.items.map((note) => (
      <article className="admin-group" key={note.id}>
        <header className="admin-header">
          <div><h3>{note.name}</h3>
            {note.email ? <p>Email: <a href={`mailto:${encodeURIComponent(note.email)}`}>{note.email}</a></p>
              : <p>Legacy contact: {note.contact}</p>}
            {note.company && <p>Company: {note.company}</p>}
            <time dateTime={note.created_at}>{new Date(note.created_at).toLocaleString()}</time></div>
          <Button disabled={busy} variant="outline" onClick={() => {
            if (!window.confirm("Permanently delete this recruiter note?")) return;
            void perform(async () => {
              await adminDeleteNote(note.id);
              setPage((current) => current && ({ ...current, items: current.items.filter((item) => item.id !== note.id) }));
              setPage(await adminInbox(before));
            });
          }}>Delete note</Button>
        </header>
        <p className="admin-note">{note.message}</p>
      </article>
    ))}
  </section>;
}
