import type { CSSProperties } from "react";
import { findSkillIcon } from "@/lib/skill-icons";

export function SkillIcon({ icon, color }: { icon: string; color?: string }) {
  const entry = findSkillIcon(icon) ?? findSkillIcon("sql")!;
  return (
    <span
      className="skill-brand"
      aria-hidden="true"
      data-skill-icon={entry.key}
      style={{
        "--brand-color": color ?? entry.color,
        "--brand-icon": `url("${entry.asset}")`,
      } as CSSProperties}
    />
  );
}
