import defaults from "../../backend/app/portfolio-defaults.json";
import type { PortfolioContent } from "@/services/api";

export const defaultContent = defaults as PortfolioContent;

export const portfolioContent = {
  ...defaultContent,
  githubUsername: "HamzaAderdour",
  portrait: "/images/profile.webp",
  cv: {
    fr: "/cv/Hamza_Aderdour_CV_FR.pdf",
    en: "/cv/Hamza_Aderdour_CV_EN.pdf",
  },
};
