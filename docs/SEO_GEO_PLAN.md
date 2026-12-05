# SEO / AEO / GEO plan for the profile site (2026-12-05)

Source: full audit 2026-12-05 (SEO 77 B, GEO 85 A; GEO "Entity and trust" 31 F, SEO "Structured data" 25 F,
"Sitemaps and discovery" 50 D). Report: `~/share/geo_scans/profile_full_20261205/report.html`.
Branch: `seo-geo-fixes` (worktree `~/profile-seo`); nothing pushed until Jeff says so.

## Design: one data file, one stamping script, a commit gate
- **`data/site.json`** is the single source of truth. JSON because the output is JSON-LD (nested: Person,
  sameAs lists, breadcrumbs), Python reads it with the standard library, and Claude edits it reliably.
  CSV can't nest; XML is verbose. Two top-level keys:
  - `identity`: base URL, Person (name, jobTitle, one-line description, worksFor/alumniOf, credentials,
    sameAs: LinkedIn, GitHub, Leland certificate), Organization (Cornerstone Solutions), contact,
    verification tokens (Google, Bing), default social image, `facts` (shared numbers such as $61M
    realized, 30+ years, article count).
  - `pages`: one entry per HTML file: type (home | section | article | presentation | legal), title,
    description, index (true/false), published date, series, social image, breadcrumb parent.
    `dateModified` is never typed: it comes from git.
- **`scripts/build-seo.py`** (pre-commit) reads site.json and rewrites only what sits between markers:
  - `<!-- SEO:HEAD:START/END -->` in `<head>`: title, meta description, canonical, robots, Open Graph,
    Twitter card, verification tags, and JSON-LD (WebSite + ProfilePage + Person on home; Article with
    author @id, datePublished, dateModified, isPartOf series on articles; BreadcrumbList on inner pages).
  - `<!-- AUTHOR:START/END -->`: the author card as static HTML (retires author-card.js) and a byline
    with the full date.
  - `<span data-fact="...">`: shared numbers stamped from `facts`, so they can't disagree across pages.
  - `sitemap.xml` (index:true pages, lastmod from git) and `llms.txt` (informational) from the same data.
- **`--check` gate** (pre-commit and `npm test`) fails the commit when: an HTML file has no site.json
  entry (or the reverse); title > 60 or description > 160 characters; a page isn't exactly one H1;
  canonical, sitemap or noindex disagree; an internal link is broken; a stamped block was hand-edited.
  This is what keeps hand-built pages from drifting.
- Bootstrap once: `scripts/seo-bootstrap.py` extracts today's titles and descriptions into site.json,
  then inserts the markers. After that, site.json is the only place these are edited.
- Base URL lives in site.json, so a move to a custom domain is a one-line change.

## Phases
1. Foundation (script, deterministic): site.json + bootstrap, build-seo.py head stamping and JSON-LD,
   sitemap from the registry, `--check` gate. Fixes canonicals, Open Graph, JSON-LD, site entities,
   entity schema, breadcrumbs, dates.
2. Body consistency (script): static author card and dated byline, fact stamping, `<main>` landmarks.
3. Content (Claude drafts, Jeff approves): home answer-first paragraph, descriptive titles and H2s,
   self-contained section openings, contact line in the CTA partial, noindex decisions.
4. Owner and off-site (Jeff): root robots.txt (bensonjt.github.io repo) or custom domain; Search Console
   and Bing Webmaster verification (tokens go in site.json); submit sitemap; IndexNow; align the LinkedIn
   headline and GitHub bio with `identity.description`; earn 3-5 independent mentions.
5. Verify: re-run the full audit skill, Rich Results Test, citation probes in AI Mode, Copilot and
   Perplexity (3 runs each).

## Open decisions (Jeff)
1. Root: free `BensonJT/bensonjt.github.io` repo now (robots.txt, IndexNow key, BingSiteAuth) or a custom domain.
2. Index cornerstone/, resume.html and the AI Builder pages? (All noindex today.)
3. Contact: no email or phone on any page or in structured data (Jeff, 12/5); contact form + scheduler instead.
4. Stamp shared numbers into visible text with data-fact spans?
