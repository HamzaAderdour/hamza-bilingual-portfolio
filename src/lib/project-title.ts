import type { Language } from "@/lib/portfolio-i18n";
import type { FeaturedProject } from "@/services/api";

export function projectTitle(item: FeaturedProject, language: Language) {
  return item[`title_${language}`]?.trim() || (language === "en" && item.display_title?.trim()) || item.name
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[-_]+/g, " ")
    .replace(/\b[a-z]/g, (initial) => initial.toUpperCase());
}
