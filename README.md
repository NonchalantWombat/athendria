# Athendria Wiki (Fresh Implementation)

A clean, modern, static HTML rebuild of the **Athendria.info** homebrew D&D setting wiki, ready for local browsing or GitHub Pages deployment.

## Highlights

- **Clean Editorial Design**: Responsive layout with sticky top navigation, per-page Table of Contents sidebar, light/dark theme toggle, image lightbox, and continent color accents.
- **Full-Site Keyword Search**:
  - Instant search dropdown in the header (shortcut: `/` or `Ctrl+K`) across all 14 pages.
  - Dedicated [`search.html`](search.html) page with page filter chips, match counts, highlighted keyword snippets, and direct section anchor links.
  - Works completely offline (`file://`) via `assets/search-index.js` — no web server required.
- **Interactive Continent Maps**: Preserves the interactive SVG region maps on `ikesh.html`, `kamuin.html`, and `ebrea.html` with hover tooltips and click-to-jump section navigation.
- **Campaign Chronicles**:
  - [`capable_crew_summary.html`](capable_crew_summary.html) — *The Capable Crew* campaign summary & travel log.
  - [`heroes_of_harmstead_summary.html`](heroes_of_harmstead_summary.html) — *The Heroes of Harmstead (The Gateholders)* Annals of Adventure.
  - [`greymoore_gang_summary.html`](greymoore_gang_summary.html) — *The Greymoore Gang* campaign chronicle.
- **In-Page Filtering & Sorting**: Filter and sort locales, deities, guilds, and races alphabetically or restore default order.
- **Reproducible Generator**: `build.py` reads from `../Athendria.info` and `sources/` to regenerate all HTML pages and `assets/search-index.js`.

## Usage

Open `index.html` directly in any web browser, or re-run the generator after updating source files:

```bash
python build.py
```
