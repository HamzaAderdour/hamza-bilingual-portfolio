import categories from "../../backend/app/skill-categories.json";

export const skillCategories = categories;
export type SkillCategory = keyof typeof categories;
export const skillCategoryIds = Object.keys(categories) as SkillCategory[];

const categoryByIcon = new Map(
  skillCategoryIds.flatMap((category) => categories[category].icons.map((icon) => [icon, category] as const)),
);

export function defaultSkillCategory(icon: string): SkillCategory {
  return categoryByIcon.get(icon) ?? "full-stack";
}
