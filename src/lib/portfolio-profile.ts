import { portfolioContent } from "@/data/portfolio-content";
import { portfolioAssetUrl, type ContentResponse } from "@/services/api";
import type { Language } from "./portfolio-i18n";

const files = new Set(
  Object.keys(
    import.meta.glob("/public/{cv,images}/**/*.{pdf,webp,jpg,jpeg,png}", { query: "?url" }),
  ).map((path) => path.slice("/public".length)),
);
export function localAsset(path: string) {
  return files.has(path) ? path : "";
}
export function resumeUrl(language: Language, assets?: ContentResponse["assets"]) {
  const other = language === "fr" ? "en" : "fr";
  const requestedTag = assets?.[`cv_${language}`];
  const otherTag = assets?.[`cv_${other}`];
  return (
    (requestedTag && portfolioAssetUrl(`cv_${language}`, requestedTag)) ||
    localAsset(portfolioContent.cv[language]) ||
    (otherTag && portfolioAssetUrl(`cv_${other}`, otherTag)) ||
    localAsset(portfolioContent.cv[other])
  );
}
export const portfolioProfile = { ...portfolioContent, cvUrl: resumeUrl("fr") };
