# Athendria Wiki — Agent Guidelines & Conventions

This repository hosts the static **Athendria Wiki** (deployed to `athendria.info`, GitHub `NonchalantWombat/athendria`). Follow these rules on every change.

## 1. Core Architecture & Workflow

- **Never edit generated subpages directly.** `build.py` regenerates `characters/*.html`, `villains/*.html`, `gods/*.html`, `races/*.html`, `items/*.html`, `key_characters.html`, `gods_of_athendria.html`, `races_of_athendria.html`, `magic_items.html`, `extraplanar.html`, `index.html`, `assets/map-data.js`, `assets/featured-pages.js`, and `assets/search-index.js`.
  - Edit source data in `characters/characters.json`, `villains/villains.json`, `gods/gods.json`, `races/races.json`, `items/items.json`, and `build.py`.
  - Continent pages (`ikesh.html`, `kamuin.html`, `ebrea.html`), `guilds_of_athendria.html`, and campaign summaries (`*_summary.html`) are edited directly; `build.py` syncs their navbars, carousels, and cross-links.
  - Player journal pages (`sers_journal.html`, `zephyrs_journal.html`) are built from `sources/greymoore_archive/*.txt`.
- **Standard build & verification pipeline**:
  ```powershell
  python optimize_images.py   # Convert/resize new .png/.jpg/.jpeg -> <=1000px .webp (skips continents_hd)
  python build.py             # Rebuild all generated pages, carousels, cross-links, maps, and search index
  python verify_site.py       # Confirm 0 broken links, 0 missing local images, 0 unmatched folders
  ```
- **Git**: Do **not** commit or push to GitHub unless the user explicitly asks.

## 2. Hard Style & UI Rules

- **NEVER use emojis of any kind** anywhere in the site, UI, or prose.
- **Ancestries wording**: Use **Ancestries** (not "race") on user-facing ancestry cards and copy.
- **Ancestries display**:
  - `races_of_athendria.html` features interactive zero-dependency HTML/SVG dual phylogeny trees (`assets/phylogeny.js`, Ascendant & Extraplanar, Radial & Horizontal toggle — no static phylogeny photos and no 3D plot).
  - Multi-image ancestry cards cycle images every 3 seconds; individual multi-image ancestry pages stack their sub-entries vertically (no carousel).
  - Exclude ancestry pages from the front-page featured carousel (`assets/featured-pages.js`).
- **Calendar & Celestial Spheres (`index.html`)**:
  - 7-day weeks: `Iosday`, `Reusday`, `Korday`, `Baharday`, `Dynosday`, `Hierosday`, `Rainasday`; 28-day months expandable from compact cards with blue & orange lunar cycles.
  - Orbital bodies use trimmed planet art in `assets/planets/*.webp` (`Du/Sol`, `Niri`, `Athendria`, `Yoria`, `Xophus`).
- **Guilds & Kingdoms (`guilds_of_athendria.html`)**: Sorted alphabetically by default with `Guild` / `Faction` / `Nation` filter chips and centered transparent SVG emblems.
- **Campaign Summaries**:
  - No inline written TOCs (use the left sidebar TOC; exclude `LEVELED UP` headings from the TOC).
  - Illustrations narrower than 50% of the content span automatically float right with text wrapping (`initCampaignIllustrationWrap` in `assets/app.js`).

## 3. Canonical Setting Names

Always use these canonical names across all pages, JSONs, and map pins:

| Deprecated / Old Name | Canonical Name |
| :--- | :--- |
| Lloth / Lolth | **Nethrix** (the Crawling Queen) |
| Malune / Selûnar / Selunar | **Sélûnar** (the Moondancer) |
| Hextor | **Hexamanus** |
| Pelor / Soleus | **Loreus** |
| Kord | **Kordon** |
| Bahamut / Bahard | **Baharda** |
| Io / Iwana / Ioun | **Iowana** |
| Tarmast / Tarmask / Tiamat | **Ghor-Vashar** |
| The Raven Queen | **Voidera (the Shepardess)** |
| Annam's Spine | **Allfather's Back** |

## 4. Data, Tagging & Asset Conventions

- **Folder-per-entry images**: Store artwork in `Images/<Category>/<slug>/` (e.g., `Images/Characters/<slug>/`, `Images/Villains/<slug>/`, `Images/Items/<slug>/`, `Images/Locales/<slug>/`, `Images/Planes/<slug>/`). Keep full-resolution continent maps in `Images/Maps/continents_hd/` (excluded from `optimize_images.py`).
- **Characters & Villains**: Both `characters/characters.json` and `villains/villains.json` render together on `key_characters.html` with theme accents (gold PCs, purple NPCs, red Villains).
  - `archetype` and `creatureType` support single strings or arrays (multi-tags, e.g., `["Elemental", "Titan"]`, `["Humanoid", "Player Character"]`).
  - Core party PCs sort above returning PC NPC appearances when filtering by campaign (`coreCampaign`).
  - Evil dragons, campaign antagonists, and major Titans (*Hemdorak*, *The Kraken*, *The Ionfyre Phoenix*, *The Elder Ooblex*, *The Aboleth Queen*) live in `villains/villains.json`. *Atrexalon, the Forgotten (the Sightless)* is flagged as both Villain and God.
- **Magic Items & Vehicles**: `items/items.json` supports an optional `"tags"` array (e.g., `"tags": ["Vehicle"]` on *T.A.N.C.* and *The Perilous Peryton*), surfaced as a category filter row and card badge on `magic_items.html`.
- **Nested Sub-Locales**: Regional hubs (`ikesh.html`, `kamuin.html`, `ebrea.html`, `extraplanar.html`) nest sub-locations inside their parent `<li class="entry-card">` using `<hr/><h3 id="section-...">...</h3>` and `.toc-sub-2` (or `.toc-sub` on `extraplanar.html`) in the sidebar TOC. `build.py`'s `sync_locale_and_faction_galleries()` automatically refreshes carousels for both `<h2>` and `<h3>` headings.
