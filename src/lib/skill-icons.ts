import catalog from "../../backend/app/skill-icons.json";

export const skillIconGroups = catalog;
export type SkillIconEntry = (typeof catalog)[number]["icons"][number];

const icons = new Map(catalog.flatMap(({ icons }) => icons.map((icon) => [icon.key, icon])));

export function findSkillIcon(key: string) {
  return icons.get(key);
}
