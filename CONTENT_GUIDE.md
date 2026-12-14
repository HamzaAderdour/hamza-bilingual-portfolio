# Updating my portfolio
1. Sign in at `/admin` to edit my profile, contact links, skills, education, and spoken languages.
2. In Skills & Education, open a category to add or reorder skills. Use the Category field to move a skill and the icon picker to change its mark or color.
3. Upload PDF CVs up to 4 MB and a JPEG, PNG, or WebP portrait up to 3 MB in Profile & CVs.
4. Edit project copy and stack in each repository’s `portfolio.json`. Set `title_fr`, `summary_fr`, and `domain_fr` for French cards. The existing `domain` field is used in English.
5. Use `category: "internship"` with a `YYYY-MM` start date, bilingual role and period, and organization for internships.
6. Use `category: "personal"` for other featured projects.
7. Stage one cover per repo as `cover-staging/<exact-repository-name>.webp`, `.png`, or `.jpg` at 1600×900.
8. Run `python3 scripts/publish-portfolio-covers.py` with GitHub CLI logged in and `ADMIN_SYNC_TOKEN` available in the environment. Set `BACKEND_URL` when targeting a deployed backend.
9. Rebuild after local asset changes. GitHub metadata and covers refresh after sync.

Featured repositories need the `portfolio-featured` topic and a unique, nonnegative `featured_order`. Lower numbers appear first. Set `cover_image` to a repo-relative image path. Covers render at 16:9.

Set `demo_url` to an HTTP(S) URL to override the GitHub homepage. Omit the field to use the homepage, or set it to `null` to hide the Live Demo button.
