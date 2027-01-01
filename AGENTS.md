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
- **Cross-linking & verification caveats**:
  - `build.py`'s `auto_link_character_mentions()` unwraps existing `a.char-link` anchors **unless** they also carry `item-link` or `god-link`. Always use `class="char-link god-link"` on deity links so they persist across rebuilds.
  - `verify_site.py` skips checking `<a href>` links inside `heroes_of_harmstead_summary.html`; verify any new links/anchors there manually.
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
  - No inline written TOCs (use the left sidebar TOC; exclude `LEVEL UP` banners from the TOC).
  - Use `<div class="level-up-banner">LEVEL UP (X)</div>` (`clear: both;` in `assets/style.css` prevents overlap with floated images).
  - Illustrations narrower than 50% of the content span automatically float right with text wrapping (`initCampaignIllustrationWrap` in `assets/app.js`), including linked `<a><img class="illustration"></a>` images (`.content-card a.illustration-float-right`) and inline `max-width`/`max-height` sizing. `<h2>` headings wrap beside floated images.
  - Backstory titles omit `"Knight of the Realm"` prefixes, use themed name colors, and place existing portraits inline after the first paragraph.
  - **Capable Crew & Heroes of Harmstead**: single-paragraph summary directly under `<h1>`, 10-chapter structure with matching sidebar TOC, 4-band monster kill tables (`CR 0 to 5`, `CR 6 to 10`, `CR 11 to 15`, `CR 16 to 30`, spanning both columns with `wide`), and Combat Analytics plotting **each individual CR value** (exact D&D 5e CR → XP values, **Log₁₀ scale** for Monsters Slain, no Band CR Low/Mid/High toggle, no Cumulative EXP plot, no redundant hero cards).

## 3. Canonical Setting Names

Always use these canonical names across all pages, JSONs, and map pins:

| Deprecated / Old Name | Canonical Name |
| :--- | :--- |
| Lloth / Lolth / Nehtrix | **Nethrix** (the Crawling Queen) — `gods/nethrix.html` |
| Malune / Selûnar / Selunar | **Sélûnar** (the Moondancer) — `gods/selunar.html` (`imageFolder: "malune"`) |
| Hextor | **Hexamanus** — `gods/hexamanus-the-god-of-strife.html` |
| Pelor / Soleus | **Loreus** — `gods/loreus.html` |
| Kord | **Kordon** — `gods/kordon.html` |
| Bahamut / Bahard | **Baharda** — `gods/baharda.html` |
| Io / Iwana / Ioun | **Iowana** — `gods/iowana.html` (`imageFolder: "iowana"`) |
| Erathis | **Edyno** — `gods/edyno.html` |
| Melora | **Raina** — `gods/raina.html` |
| Tarmast / Tarmask / Tiamat | **Ghor-Vashar** — `gods/ghor-vashar.html` |
| The Raven Queen | **Voidera (the Shepardess)** — `gods/voidera.html` |
| Annam's Spine | **Allfather's Back** |

## 4. Data, Tagging & Asset Conventions

- **Folder-per-entry images**: Store artwork in `Images/<Category>/<slug>/` (e.g., `Images/Characters/<slug>/`, `Images/Villains/<slug>/`, `Images/Items/<slug>/`, `Images/Locales/<slug>/`, `Images/Planes/<slug>/`). Keep full-resolution continent maps in `Images/Maps/continents_hd/` (excluded from `optimize_images.py`).
- **Characters & Villains**: Both `characters/characters.json` and `villains/villains.json` render together on `key_characters.html` with theme accents (gold PCs, purple NPCs, red Villains).
  - `archetype` and `creatureType` support single strings or arrays (multi-tags, e.g., `["Elemental", "Titan"]`, `["Humanoid", "Player Character"]`).
  - Core party PCs sort above returning PC NPC appearances when filtering by campaign (`coreCampaign`).
  - Evil dragons, campaign antagonists, and major Titans (*Hemdorak*, *The Kraken*, *The Ionfyre Phoenix*, *The Elder Ooblex*, *The Aboleth Queen*) live in `villains/villains.json`. *Atrexalon, the Forgotten (the Sightless)* is flagged as both Villain and God.
- **Magic Items & Vehicles**:
  - **`Artifact` is an item-type category (`tags`), not a rarity.** Use standard D&D 5e rarities (`Common`, `Uncommon`, `Rare`, `Very Rare`, `Legendary`) sorted in that order by `build.py`.
  - Categories (`tags`, sorted order): `Weapon`, `Armor`, `Vehicle`, `Wondrous Item`, `Consumable`, `Artifact` (do not use a `Staff` tag). Surfaced as a category filter row and card badges on `magic_items.html`.
- **Gods & Divine Domains (`gods/gods.json` + `gods_of_athendria.html`)**:
  - All 25 deities carry a primary `domain` and `subdomains`.
  - `assets/divine-domains.svg` is **inlined** into `gods_of_athendria.html` inside `.divine-domains-wrap` (full-width transparent SVG adapting to light/dark mode via `[data-theme="dark"]` in `assets/style.css`). Maps the 21 core deities (excluding Outsider Deities & Drow Exemplars) with GOOD/EVIL (Y), LAWFUL/CHAOTIC (X), and alignment-only subtext.
- **Extraplanar Realms (`build_extraplanar_page()` in `build.py`)**:
  - Includes **The River Styxx** (`Images/Planes/river-styxx/`) and **The Feywild** gallery (`Images/Planes/feywild/`).
  - **The Nine Hells (Baator)** lists all 9 layers in order: Avernus (`Images/Maps/avernus/`), Dis (*Zagum*), Minauros (*Mammon*), Phlegethos, Stygia (*Levistus* / patron of *Goht Dumag*), Malbolge, Maladomini, Cania, and Nessus (*Asmodeus*).
- **Nested Sub-Locales**: Regional hubs (`ikesh.html`, `kamuin.html`, `ebrea.html`, `extraplanar.html`) nest sub-locations inside their parent `<li class="entry-card">` using `<hr/><h3 id="section-...">...</h3>` and `.toc-sub-2` (or `.toc-sub` on `extraplanar.html`) in the sidebar TOC. `build.py`'s `sync_locale_and_faction_galleries()` automatically refreshes carousels for both `<h2>` and `<h3>` headings.
