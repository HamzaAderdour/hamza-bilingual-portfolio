import { useEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { Input } from "@/components/ui/input";
import { SkillIcon } from "@/components/skill-icon";
import { findSkillIcon, skillIconGroups, type SkillIconEntry } from "@/lib/skill-icons";

export function SkillIconPicker({ icon, color, onSelect }: {
  icon: string;
  color: string;
  onSelect: (icon: SkillIconEntry) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const disclosure = useRef<HTMLDetailsElement>(null);
  const summary = useRef<HTMLElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const selected = findSkillIcon(icon);
  const term = query.trim().toLowerCase();
  const groups = skillIconGroups.map(({ category, icons }) => ({
    category,
    icons: icons.filter((entry) => [entry.label, entry.key, ...entry.aliases]
      .some((value) => value.toLowerCase().includes(term))),
  })).filter((group) => group.icons.length);

  useEffect(() => { if (open) search.current?.focus(); }, [open]);

  function close() {
    if (disclosure.current) disclosure.current.open = false;
    summary.current?.focus();
  }

  return (
    <details className="icon-picker" ref={disclosure} onToggle={(event) => {
      const next = event.currentTarget.open;
      setOpen(next);
      if (!next) setQuery("");
    }} onKeyDown={(event) => {
      if (event.key === "Escape" && open) {
        event.preventDefault();
        close();
      }
    }}>
      <summary ref={summary}>
        <SkillIcon icon={icon} color={color} />
        <span>Skill icon · {selected?.label ?? "Generic"}</span>
        <ChevronDown aria-hidden="true" size={16} />
      </summary>
      {open && <div className="icon-picker-panel">
        <label>
          Search skill icons
          <Input ref={search} type="search" value={query}
            onChange={(event) => setQuery(event.currentTarget.value)} />
        </label>
        <div className="icon-picker-results">
          {groups.map(({ category, icons }) => (
            <section key={category} aria-label={category}>
              <h4>{category}</h4>
              <ul>
                {icons.map((entry) => <li key={entry.key}>
                  <button type="button" aria-pressed={entry.key === icon} onClick={() => {
                    onSelect(entry);
                    close();
                  }}>
                    <SkillIcon icon={entry.key} />
                    {entry.label}
                  </button>
                </li>)}
              </ul>
            </section>
          ))}
          {groups.length === 0 && <p role="status">No matching icons.</p>}
        </div>
      </div>}
    </details>
  );
}
