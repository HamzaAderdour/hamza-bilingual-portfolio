# Updating my portfolio
1. Sign in at `/admin` to edit my profile, contact links, skills, education, and spoken languages.
2. Use Skills & Education to add, reorder, or remove entries and search the skill icon picker by technology name or alias.
3. Upload PDF CVs up to 4 MB and a JPEG, PNG, or WebP portrait up to 3 MB in Profile & CVs.
4. Edit titles, summaries, metadata, and tech stack in each featured repository’s `portfolio.json`.
5. Use `category: "internship"` with a `YYYY-MM` start date, bilingual role and period, and organization for internships.
6. Use `category: "personal"` for other featured projects.
7. Stage one cover per repo as `cover-staging/<exact-repository-name>.webp`, `.png`, or `.jpg` at 1600×900.
8. Run `python3 scripts/publish-portfolio-covers.py` with GitHub CLI logged in and `ADMIN_SYNC_TOKEN` available in the environment. Set `BACKEND_URL` when targeting a deployed backend.
9. Rebuild after local asset changes. GitHub metadata and covers refresh after sync.

Featured repositories need the `portfolio-featured` topic and a unique, nonnegative `featured_order`. Lower numbers appear first. Set `cover_image` to a repo-relative image path and `demo_url` to an HTTP(S) demo URL. Covers render at 16:9.
