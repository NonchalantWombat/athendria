"""
Athendria Wiki Site Generator
- Clean top-level dropdown navigation: Home, Geography, Lore, Campaigns
- Dedicated section hubs: geography.html, lore.html, campaigns.html
- Wiki hubs & subpages under Lore:
    * Key Characters (key_characters.html -> characters/<slug>.html)
      - Supports Player Character & NPC/Villain templates (NPCs omit Stats section)
      - Generates characters/_template_pc.html and characters/_template_npc.html
    * Gods & Deities (gods_of_athendria.html -> gods/<slug>.html)
    * Races & Ancestries (races_of_athendria.html -> races/<slug>.html)
    * Magic Items (magic_items.html -> items/<slug>.html)
- Automatic grouped-image carousel discovery from:
    * Images/Characters/<slug>/
    * Images/Gods/<slug>/
    * Images/Races/<slug>/
    * Images/Items/<slug>/
- Auto-links character mentions across non-frozen pages and rebuilds assets/search-index.js
"""

import html
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

OUT_DIR = Path(__file__).resolve().parent
SOURCES_DIR = OUT_DIR / "sources"
IMAGES_DIR = OUT_DIR / "Images"

CHARACTERS_DIR = OUT_DIR / "characters"
VILLAINS_DIR = OUT_DIR / "villains"
GODS_DIR = OUT_DIR / "gods"
RACES_DIR = OUT_DIR / "races"
ITEMS_DIR = OUT_DIR / "items"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}

# Files intentionally excluded from modification (currently none — all adventure summaries unified)
FROZEN_FILES = set()

NAV_GROUPS = [
    {
        "label": "Home",
        "href": "index.html",
        "children": [],
    },
    {
        "label": "Geography",
        "href": "geography.html",
        "children": [
            ("ikesh.html", "Ikesh", "ikesh"),
            ("kamuin.html", "Kamuin", "kamuin"),
            ("ebrea.html", "Ebrea", "ebrea"),
            ("extraplanar.html", "Extraplanar", "extraplanar"),
        ],
    },
    {
        "label": "Lore",
        "href": "lore.html",
        "children": [
            ("key_characters.html", "Key Characters", ""),
            ("gods_of_athendria.html", "Gods & Deities", ""),
            ("races_of_athendria.html", "Races & Ancestries", ""),
            ("magic_items.html", "Magic Items", ""),
            ("---", "", ""),
            ("history_of_athendria.html", "Recorded History", ""),
            ("guilds_of_athendria.html", "Guilds & Kingdoms", ""),
        ],
    },
    {
        "label": "Campaigns",
        "href": "campaigns.html",
        "children": [
            ("capable_crew_summary.html", "The Capable Crew", ""),
            ("heroes_of_harmstead_summary.html", "The Heroes of Harmstead", ""),
            ("greymoore_gang_summary.html", "The Greymoore Gang", ""),
            ("ven_menagium_summary.html", "The Adventure of Ven Menagium", ""),
            ("notton_adventure_summary.html", "The Notton Adventure", ""),
        ],
    },
]

PAGE_TITLES = {
    "index.html": "Home",
    "geography.html": "Geography",
    "lore.html": "Lore",
    "campaigns.html": "Campaigns",
    "ikesh.html": "Ikesh",
    "kamuin.html": "Kamuin",
    "ebrea.html": "Ebrea",
    "extraplanar.html": "Extraplanar Realms",
    "races_of_athendria.html": "Races & Ancestries",
    "history_of_athendria.html": "Recorded History",
    "gods_of_athendria.html": "Gods & Deities",
    "guilds_of_athendria.html": "Guilds & Kingdoms",
    "key_characters.html": "Key Characters",
    "villains.html": "Villains",
    "magic_items.html": "Magic Items",
    "capable_crew_summary.html": "Capable Crew Summary",
    "heroes_of_harmstead_summary.html": "Heroes of Harmstead Summary",
    "greymoore_gang_summary.html": "Greymoore Gang Summary",
    "ven_menagium_summary.html": "The Adventure of Ven Menagium",
    "notton_adventure_summary.html": "The Notton Adventure Summary",
    "sers_journal.html": "Ser Primus's Campaign Journal",
    "zephyrs_journal.html": "Zephyr Cy's Campaign Journal",
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return s or "section"


def unique_id(base: str, used: set) -> str:
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def clean_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def discover_grouped_images(category_folder: str, slug: str, existing_artwork: list, root_prefix: str = "../") -> list:
    """
    Scan Images/<category_folder>/<slug>/ for local artwork files.
    If the local folder contains any images, use ONLY those local images;
    otherwise fall back to the artwork entries declared in JSON.
    """
    folder = IMAGES_DIR / category_folder / slug
    local_items = []
    if folder.exists() and folder.is_dir():
        for img_path in sorted(folder.iterdir()):
            if img_path.is_file() and img_path.suffix.lower() in IMAGE_EXTS:
                rel_src = f"{root_prefix}Images/{category_folder}/{slug}/{img_path.name}"
                caption = img_path.stem.replace("_", " ").replace("-", " ").strip().title()
                local_items.append({"src": rel_src, "caption": caption})

    if local_items:
        return local_items

    fallback = []
    seen = set()
    for art in existing_artwork or []:
        src = art.get("src", "").strip()
        if not src:
            continue
        if not src.startswith(("http://", "https://", "../", "/")) and root_prefix:
            src = f"{root_prefix}{src}"
        if src not in seen:
            fallback.append({"src": src, "caption": art.get("caption", "")})
            seen.add(src)
    return fallback


def render_nav_links(active_page: str, root_prefix: str = "") -> str:
    parts = []
    for grp in NAV_GROUPS:
        href = grp["href"]
        label = grp["label"]
        children = grp["children"]
        child_hrefs = {c[0] for c in children if c[0] != "---"}
        is_active = (active_page == href) or (active_page in child_hrefs)

        if not children:
            act_cls = " active" if is_active else ""
            parts.append(f'<a class="nav-link{act_cls}" href="{root_prefix}{href}">{html.escape(label)}</a>')
        else:
            act_cls = " active" if is_active else ""
            drop_items = []
            for ch_href, ch_label, dot_cls in children:
                if ch_href == "---":
                    drop_items.append('<div class="nav-dropdown-divider"></div>')
                    continue
                c_act = " active" if active_page == ch_href else ""
                dot = f'<span class="nav-dot {dot_cls}"></span>' if dot_cls else ""
                drop_items.append(
                    f'<a class="{c_act.strip()}" href="{root_prefix}{ch_href}">{dot}{html.escape(ch_label)}</a>'
                )
            parts.append(f"""
              <div class="nav-group">
                <a class="nav-link{act_cls}" href="{root_prefix}{href}">{html.escape(label)} <span class="nav-caret" aria-hidden="true">▾</span></a>
                <div class="nav-dropdown">
                  {''.join(drop_items)}
                </div>
              </div>
            """)
    return "".join(parts)


def render_header(active_page: str, root_prefix: str = "") -> str:
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{root_prefix}index.html">
      <span class="brand-mark"><img src="{root_prefix}assets/athendria-globe.webp" alt="" width="34" height="34"></span>
      <span>Athendria</span>
    </a>
    <button id="navToggle" class="nav-toggle" aria-label="Toggle navigation" aria-expanded="false">☰</button>
    <nav id="siteNav" class="site-nav" aria-label="Primary navigation">
      {render_nav_links(active_page, root_prefix)}
    </nav>
    <div class="header-actions">
      <div class="search-box">
        <form id="globalSearchForm" class="search-form" action="{root_prefix}search.html" method="get" role="search">
          <span class="search-icon" aria-hidden="true">⌕</span>
          <input id="globalSearchInput" class="search-input" type="search" name="q" placeholder="Search Athendria…" autocomplete="off" aria-label="Search Athendria wiki">
          <span class="search-kbd" aria-hidden="true">/</span>
        </form>
        <div id="searchDropdown" class="search-dropdown" role="listbox" aria-label="Search suggestions"></div>
      </div>
      <button id="themeToggle" class="theme-toggle" type="button" aria-label="Toggle dark mode">☾</button>
    </div>
  </div>
</header>"""


def render_page(
    active_page: str,
    title: str,
    body_html: str,
    toc_items: list,
    extra_scripts: str = "",
    no_sidebar: bool = False,
    root_prefix: str = "",
    body_class: str = "",
) -> str:
    sidebar_html = ""
    shell_cls = "page-shell no-sidebar" if (no_sidebar or not toc_items) else "page-shell"
    if toc_items and not no_sidebar:
        lis = []
        for item_id, item_label, is_sub in toc_items:
            sub_cls = ' class="toc-sub"' if is_sub else ""
            lis.append(
                f'<li><a{sub_cls} href="#{html.escape(item_id)}">{html.escape(item_label)}</a></li>'
            )
        sidebar_html = f"""<aside class="toc-sidebar" aria-label="On this page">
  <div class="toc-title">On This Page</div>
  <ul class="toc-list">
    {''.join(lis)}
  </ul>
</aside>"""

    prefix_script = f'<script>window.ATHENDRIA_ROOT_PREFIX = "{root_prefix}";</script>\n' if root_prefix else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — Athendria Wiki</title>
  <link rel="stylesheet" href="{root_prefix}assets/style.css">
</head>
<body{f' class="{html.escape(body_class, quote=True)}"' if body_class else ''}>
{render_header(active_page, root_prefix)}
<div class="{shell_cls}">
  {sidebar_html}
  <main class="main-content">
    {body_html}
  </main>
</div>

<div id="imageLightbox" class="lightbox" role="dialog" aria-modal="true" aria-label="Image preview">
  <div class="lightbox-inner">
    <img id="lightboxImg" src="" alt="">
    <div id="lightboxCaption" class="lightbox-caption"></div>
  </div>
</div>

<button id="backToTop" class="back-to-top" type="button" aria-label="Back to top" title="Back to top">↑</button>

<footer class="site-footer">
  <div><strong>Athendria Wiki</strong> — Homebrew D&amp;D Setting Reference &middot; <a href="{root_prefix}geography.html">Geography</a> &middot; <a href="{root_prefix}lore.html">Lore</a> &middot; <a href="{root_prefix}campaigns.html">Campaigns</a> &middot; <a href="{root_prefix}search.html">Search</a></div>
</footer>

{prefix_script}<script src="{root_prefix}assets/search-index.js"></script>
{extra_scripts}
<script src="{root_prefix}assets/app.js"></script>
</body>
</html>
"""


def render_carousel(artwork: list, fallback_alt: str) -> str:
    if not artwork:
        return ""
    slides_html = []
    dots_html = []
    for idx, art in enumerate(artwork):
        active = " active" if idx == 0 else ""
        src = html.escape(art["src"], quote=True)
        cap = html.escape(art.get("caption") or fallback_alt, quote=True)
        slides_html.append(
            f'<div class="carousel-slide{active}"><img src="{src}" alt="{cap}" data-caption="{cap}" loading="lazy"></div>'
        )
        dots_html.append(
            f'<button type="button" class="carousel-dot{active}" aria-label="View artwork {idx + 1}"></button>'
        )
    nav_btns = ""
    if len(artwork) > 1:
        nav_btns = """
          <button type="button" class="carousel-btn prev" aria-label="Previous artwork">‹</button>
          <button type="button" class="carousel-btn next" aria-label="Next artwork">›</button>
        """
    first_caption = html.escape(artwork[0].get("caption") or fallback_alt)
    return f"""
      <div class="carousel" data-carousel>
        <div class="carousel-viewport">
          {''.join(slides_html)}
          {nav_btns}
        </div>
        <div class="carousel-footer">
          <div class="carousel-caption">{first_caption}</div>
          <div class="carousel-controls">
            <div class="carousel-dots">{''.join(dots_html)}</div>
            <span class="carousel-counter">1 / {len(artwork)}</span>
          </div>
        </div>
      </div>
    """


def render_archetype_badge(archetype: str) -> str:
    low = (archetype or "NPC").strip().lower()
    if low == "player character":
        cls = " player-character"
    elif low == "villain":
        cls = " villain"
    else:
        cls = " npc"
    return f'<span class="char-label-badge{cls}">{html.escape(archetype)}</span>'


def render_creature_badge(creature_type: str) -> str:
    if not creature_type:
        return ""
    return f'<span class="char-label-badge creature">{html.escape(creature_type)}</span>'


# ==========================================================================
# Section Hub Pages: Geography, Lore, Campaigns
# ==========================================================================

def build_section_hubs():
    # 1. Geography Hub (with World & Full-Detail Continent Maps gallery)
    world_slides = []
    for item in discover_grouped_images("Maps", "world", [], root_prefix=""):
        world_slides.append({"src": item["src"], "caption": f"World Map — {item['caption']}"})
    for hd_file, hd_label in (
        ("Images/Maps/continents_hd/Kamuin_HD.webp", "Kamuin — Full-Detail Continent Map"),
        ("Images/Maps/continents_hd/Ebrea_HD.webp", "Ebrea — Full-Detail Continent Map"),
        ("Images/Maps/continents_hd/Ikesh_HD.webp", "Ikesh — Full-Detail Continent Map"),
    ):
        if (OUT_DIR / hd_file).exists():
            world_slides.append({"src": hd_file, "caption": hd_label})
    for item in discover_grouped_images("Maps", "ikesh", [], root_prefix=""):
        if "detailed continent" not in item["caption"].lower():
            world_slides.append({"src": item["src"], "caption": f"Ikesh Regional — {item['caption']}"})
    world_atlas_html = ""
    if world_slides:
        world_atlas_html = f"""
        <section class="content-card">
          <h2>World &amp; Continent Maps</h2>
          <div class="locale-carousel" style="max-width:100%;">
            {render_carousel(world_slides, "Athendria World Atlas")}
          </div>
        </section>
        """

    geo_body = f"""
      <section class="page-hero">
        <div class="page-kicker">Atlas of Athendria</div>
        <h1>Geography &amp; Continents</h1>
        <p class="page-subtitle">Explore the three major continents of Athendria through interactive SVG region maps and detailed locale dossiers.</p>
      </section>
      <section class="quick-grid">
        <a class="quick-card kamuin" href="kamuin.html">
          <h3>Kamuin (The East)</h3>
          <p>Temperate, civilized kingdoms, imperial capitals, and classic starting regions including Lutetia, Uthorim, Frostford, and Urk.</p>
        </a>
        <a class="quick-card ebrea" href="ebrea.html">
          <h3>Ebrea (The West)</h3>
          <p>Untamed frontiers, airship pyramids of Crystallia, the Tropics of Arabangan, Godsgate Caldera, and the town of Notton.</p>
        </a>
        <a class="quick-card ikesh" href="ikesh.html">
          <h3>Ikesh (The South)</h3>
          <p>Dreary southern seas, the Reznor Dominion of Kellanora, Drakkengrad, Graymoore, and the Olmothian Deepwoods.</p>
        </a>
        <a class="quick-card extraplanar" href="extraplanar.html">
          <h3>Extraplanar Realms</h3>
          <p>Outer and elemental planes beyond Athendria—Fire, Water, Earth, Air, the Feywild, the Shadowfell, the Nine Hells, Ysgard, Limbo, the Astral Sea, and the Empty Realm.</p>
        </a>
      </section>
      {world_atlas_html}
    """
    (OUT_DIR / "geography.html").write_text(
        render_page("geography.html", "Geography", geo_body, [], no_sidebar=True),
        encoding="utf-8",
    )

    # 2. Lore Hub
    lore_body = """
      <section class="page-hero">
        <div class="page-kicker">Encyclopedia of the Realm</div>
        <h1>Lore of Athendria</h1>
        <p class="page-subtitle">Browse characters, deities, ancestries, legendary artifacts, recorded history, and major factions across the setting.</p>
      </section>
      <section class="quick-grid">
        <a class="quick-card theme-pc" href="key_characters.html">
          <h3>Key Characters</h3>
          <p>Wiki dossiers for Player Characters, Key NPCs, and Villains—with artwork carousels, titles, ability scores, and backstories.</p>
        </a>
        <a class="quick-card theme-god" href="gods_of_athendria.html">
          <h3>Gods &amp; Deities</h3>
          <p>Wiki entries for The Seven, Neutral, Evil, and Outsider deities—domains, subdomains, and worship across Athendria.</p>
        </a>
        <a class="quick-card theme-race" href="races_of_athendria.html">
          <h3>Races &amp; Ancestries</h3>
          <p>Playable peoples, subraces, and magical lineages with illustrated galleries across all three continents.</p>
        </a>
        <a class="quick-card theme-item" href="magic_items.html">
          <h3>Magic Items</h3>
          <p>Legendary blades, ancient Ascendant relics, cursed arms, and planar artifacts forged or uncovered by heroes.</p>
        </a>
        <a class="quick-card theme-campaign" href="history_of_athendria.html">
          <h3>Recorded History</h3>
          <p>Complete timeline from the Primogenitor and First Age through the Fourth Age campaign chronicles.</p>
        </a>
        <a class="quick-card theme-npc" href="guilds_of_athendria.html">
          <h3>Guilds &amp; Kingdoms</h3>
          <p>Monastic orders, empires, trading syndicates, and sovereign realms shaping Athendria.</p>
        </a>
      </section>
    """
    (OUT_DIR / "lore.html").write_text(
        render_page("lore.html", "Lore", lore_body, [], no_sidebar=True),
        encoding="utf-8",
    )

    # 3. Campaigns Hub
    camp_body = """
      <section class="page-hero">
        <div class="page-kicker">Chronicles of Play</div>
        <h1>Campaigns of Athendria</h1>
        <p class="page-subtitle">Read the full illustrated session summaries, travel logs, and epilogues of the campaigns set in Athendria.</p>
      </section>
      <section class="quick-grid">
        <a class="quick-card" href="capable_crew_summary.html">
          <h3>The Capable Crew (1075 PC)</h3>
          <p>Duke Janos, Duchess Spinel, Abdiel Lutair (Nameless), and King Knotrick rise to Level 20 against Hemdorak, Syvleth, and Zeano.</p>
        </a>
        <a class="quick-card" href="heroes_of_harmstead_summary.html">
          <h3>The Heroes of Harmstead (1093 PC)</h3>
          <p>Galaxea Elsinor, Chad Broheart, Porkchop, and Thuzzal become the Gateholders and confront the Blood Queen of Yoria.</p>
        </a>
        <a class="quick-card" href="greymoore_gang_summary.html">
          <h3>The Greymoore Gang (1127 PC)</h3>
          <p>Dhamiria Goldfeather, Kazbiel Daetoris, Ser Primus, and Zephyr Cy sail the skies of Ikesh against the Reznor Dominion and Atrexalon.</p>
        </a>
        <a class="quick-card" href="ven_menagium_summary.html">
          <h3>The Adventure of Ven Menagium (1150 PC)</h3>
          <p>The Orator's Prologue, the Trial of Octavian, and the chronicle of events as recorded firsthand in Gro'huitzi's Journal.</p>
        </a>
        <a class="quick-card" href="notton_adventure_summary.html">
          <h3>The Notton Adventure (1152 PC)</h3>
          <p>Hal Darunia, Wyman, and Ruby McKinnley fight through eleven iterations of a time loop to save Notton and shatter the Chronohedron.</p>
        </a>
      </section>
    """
    (OUT_DIR / "campaigns.html").write_text(
        render_page("campaigns.html", "Campaigns", camp_body, [], no_sidebar=True, body_class="theme-campaign"),
        encoding="utf-8",
    )


# ==========================================================================
# Key Characters (PC + NPC/Villain Templates)
# ==========================================================================

def load_json_list(path: Path) -> list:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_tags(val, default: str = "Humanoid") -> list:
    if isinstance(val, list):
        out = [str(x).strip() for x in val if str(x).strip()]
        return out or [default]
    if isinstance(val, str) and val.strip():
        out = [p.strip() for p in val.split(",") if p.strip()]
        return out or [default]
    return [default]


def build_character_subpage(
    char: dict,
    output_filename: str = None,
    target_dir: Path = None,
    img_category: str = "Characters",
    hub_href: str = "key_characters.html",
    hub_label: str = "Key Characters",
):
    """Render a wiki-style character or villain page (non-PCs omit #stats section)."""
    slug = char["slug"]
    name = char["name"]
    epithet = char.get("epithet", "")
    titles = char.get("titles", [])
    archetypes = normalize_tags(char.get("archetype"), "Player Character")
    creature_types = normalize_tags(char.get("creatureType"), "Humanoid")
    archetype = ", ".join(archetypes)
    creature_type = ", ".join(creature_types)
    is_pc = any(a.lower() == "player character" for a in archetypes)
    race = char.get("race", "Unknown")
    class_build = char.get("classBuild", "")
    alignment = char.get("alignment", "")
    background = char.get("background", "")
    deity = char.get("deity", "")
    affiliation = char.get("affiliation", "")
    homes = char.get("home", [])
    campaigns = char.get("campaigns", [])
    abilities = char.get("abilities") or {}
    notable_items = char.get("notableItems") or []
    profile = char.get("profile") or {}
    stats = (char.get("stats") or {}) if is_pc else {}
    artwork = discover_grouped_images(img_category, char.get("imageFolder") or slug, char.get("artwork", []), root_prefix="../")
    summary = char.get("summary", "")
    backstory_paras = char.get("backstory", [])
    notable_events = char.get("notableEvents", [])

    carousel_html = render_carousel(artwork, name)

    def _links_list(items):
        parts = []
        for item in items:
            lbl = html.escape(item["label"])
            href = item.get("href", "")
            if href:
                parts.append(f'<a href="../{html.escape(href, quote=True)}">{lbl}</a>')
            else:
                parts.append(lbl)
        return "<br>".join(parts)

    info_rows = [
        ("Archetype", html.escape(archetype) + (" / God" if char.get("isGod") else "")),
        ("Creature Type", html.escape(creature_type)),
    ]
    if char.get("isGod"):
        pantheon_txt = char.get("pantheon") or "Deity of Athendria"
        info_rows.append(("Divine Status", f'God / Deity (<a href="../gods_of_athendria.html">{html.escape(pantheon_txt)}</a>)'))
        if char.get("domain"):
            info_rows.append(("Divine Domain", html.escape(char["domain"])))
    if titles:
        info_rows.append(("Titles", "<br>".join(html.escape(t) for t in titles)))
    info_rows.append(("Race", html.escape(race)))
    if class_build:
        info_rows.append(("Class / Build", html.escape(class_build)))
    if background:
        info_rows.append(("Background", html.escape(background)))
    if alignment:
        info_rows.append(("Alignment", html.escape(alignment)))
    if deity:
        info_rows.append(("Deity / Patron", html.escape(deity)))
    if affiliation:
        info_rows.append(("Affiliation", html.escape(affiliation)))
    if homes:
        info_rows.append(("Home / Residence", _links_list(homes)))
    if campaigns:
        core_camp = char.get("coreCampaign") or ""
        if is_pc and core_camp and len(campaigns) > 1:
            camp_parts = []
            for item in campaigns:
                lbl = html.escape(item["label"])
                suffix = " (Core Party)" if item["label"] == core_camp else " (NPC Appearance)"
                href = item.get("href", "")
                if href:
                    camp_parts.append(f'<a href="../{html.escape(href, quote=True)}">{lbl}</a><span style="color:var(--text-muted);font-size:0.84em;">{suffix}</span>')
                else:
                    camp_parts.append(lbl + suffix)
            info_rows.append(("Campaigns", "<br>".join(camp_parts)))
        else:
            info_rows.append(("Campaigns", _links_list(campaigns)))
    if is_pc and "Signature Gear" in stats:
        info_rows.append(("Signature Gear", html.escape(stats["Signature Gear"])))

    rows_html = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in info_rows)
    badges_html = f'<div class="infobox-labels">{render_archetype_badge(archetype)}{render_creature_badge(creature_type)}</div>'

    # Snug Ability Scores strip placed right below the carousel and above Archetype
    ability_html = ""
    if abilities:
        ab_boxes = []
        for ab in ("STR", "DEX", "CON", "INT", "WIS", "CHA"):
            if ab in abilities and abilities[ab] is not None:
                val = int(abilities[ab])
                mod = (val - 10) // 2
                mod_str = f"+{mod}" if mod >= 0 else str(mod)
                ab_boxes.append(
                    f'<div class="ability-box"><span class="ability-name">{ab}</span><span class="ability-score">{val}</span><span class="ability-mod">{mod_str}</span></div>'
                )
        if ab_boxes:
            ability_html = f'<div class="infobox-abilities" aria-label="Core Ability Scores">{"".join(ab_boxes)}</div>'

    infobox_html = f"""
      <aside class="wiki-infobox" aria-label="{html.escape(name)} quick facts">
        <div class="infobox-header">
          <h2>{html.escape(name)}</h2>
          {f'<p>{html.escape(epithet)}</p>' if epithet else ''}
          {badges_html}
        </div>
        {carousel_html}
        {ability_html}
        <table class="infobox-table">
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </aside>
    """

    # Campaign Stats ONLY for Player Characters (NPCs and Villains omit stats)
    stat_tiles = []
    if is_pc:
        stat_tiles = [
            f'<div class="stat-tile"><div class="stat-label">{html.escape(k)}</div><div class="stat-value">{html.escape(v)}</div></div>'
            for k, v in stats.items()
            if k != "Signature Gear"
        ]
    stats_section = f"""
      <section id="stats" class="content-card">
        <h2>Campaign Statistics &amp; Feats</h2>
        <div class="stat-grid">{"".join(stat_tiles)}</div>
      </section>
    """ if stat_tiles else ""

    # Notable Items & Equipment section
    items_lis = []
    for it in notable_items:
        if isinstance(it, dict):
            lbl = html.escape(it["name"])
            href = it.get("href", "")
            items_lis.append(f'<li><a href="../{html.escape(href, quote=True)}">{lbl}</a></li>' if href else f"<li>{lbl}</li>")
        else:
            items_lis.append(f"<li>{html.escape(str(it))}</li>")
    notable_items_section = f"""
      <section id="notable-items" class="content-card">
        <h2>Notable Items &amp; Equipment</h2>
        <ul>{''.join(items_lis)}</ul>
      </section>
    """ if items_lis else ""

    # Appearance & Personality section
    profile_parts = []
    for key, label in (
        ("appearance", "Appearance"),
        ("traits", "Personality Traits"),
        ("ideals", "Ideals"),
        ("bonds", "Bonds"),
        ("flaws", "Flaws"),
    ):
        val = (profile.get(key) or "").strip()
        if val:
            profile_parts.append(f'<div class="trait-item"><strong>{label}:</strong> {html.escape(val)}</div>')
    profile_section = f"""
      <section id="personality" class="content-card">
        <h2>Appearance &amp; Personality</h2>
        <div class="trait-list">{''.join(profile_parts)}</div>
      </section>
    """ if profile_parts else ""

    backstory_html = "".join(f"<p>{html.escape(p)}</p>" for p in backstory_paras)
    def _render_event(ev):
        title_h = f'<h3>{html.escape(ev["title"])}</h3>'
        cit = (ev.get("citation") or "").strip()
        cit_h = f'<p class="archive-citation"><em>{html.escape(cit)}</em></p>' if cit else ""
        raw_txt = (ev.get("text") or "").strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", raw_txt) if p.strip()]
        body_h = "".join(
            "<p>" + "<br>".join(html.escape(line) for line in p.splitlines()) + "</p>"
            for p in paras
        )
        if cit:
            return f'{title_h}{cit_h}<blockquote class="archive-quote">{body_h}</blockquote>'
        return f'{title_h}{body_h}'

    events_html = "".join(_render_event(ev) for ev in notable_events)
    events_section = f"""
      <section id="notable-events" class="content-card">
        <h2>Notable Events &amp; Deeds</h2>
        {events_html}
      </section>
    """ if events_html else ""

    appearances_items = []
    for c in campaigns:
        appearances_items.append(
            f'<li><a href="../{html.escape(c["href"], quote=True)}">{html.escape(c["label"])}</a></li>'
        )
    for h in homes:
        if h.get("href"):
            appearances_items.append(
                f'<li>Location: <a href="../{html.escape(h["href"], quote=True)}">{html.escape(h["label"])}</a></li>'
            )
    if char.get("isGod"):
        pantheon_txt = char.get("pantheon") or "Pantheon of Athendria"
        appearances_items.append(
            f'<li>Pantheon: <a href="../gods_of_athendria.html">Gods &amp; Deities ({html.escape(pantheon_txt)})</a></li>'
        )
    for rl in char.get("relatedLinks") or []:
        if rl.get("href"):
            appearances_items.append(
                f'<li>Archive: <a href="../{html.escape(rl["href"], quote=True)}">{html.escape(rl["label"])}</a></li>'
            )
    appearances_section = f"""
      <section id="appearances" class="content-card">
        <h2>Campaigns &amp; Related Pages</h2>
        <ul>
          {''.join(appearances_items)}
        </ul>
      </section>
    """ if appearances_items else ""

    kicker_text = f"{archetype} • God / Deity • {creature_type}" if char.get("isGod") else f"{archetype} • {creature_type}"

    body_html = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="../index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="../lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <a href="../{hub_href}">{html.escape(hub_label)}</a>
        <span aria-hidden="true">/</span>
        <span>{html.escape(name)}</span>
      </nav>

      <div class="wiki-layout">
        <div class="wiki-article">
          <section id="overview" class="page-hero">
            <div class="page-kicker">{html.escape(kicker_text)}</div>
            <h1>{html.escape(name)}</h1>
            {f'<p class="page-subtitle">{html.escape(epithet)}</p>' if epithet else ''}
          </section>

          <section id="summary" class="content-card">
            <h2>Summary</h2>
            <p>{html.escape(summary)}</p>
          </section>

          <section id="backstory" class="content-card">
            <h2>Backstory &amp; Lore</h2>
            {backstory_html}
          </section>

          {profile_section}
          {events_section}
          {stats_section}
          {notable_items_section}
          {appearances_section}
        </div>
        {infobox_html}
      </div>
    """

    toc = [
        ("summary", "Summary", False),
        ("backstory", "Backstory & Lore", False),
    ]
    if profile_parts:
        toc.append(("personality", "Appearance & Personality", False))
    if events_html:
        toc.append(("notable-events", "Notable Events & Deeds", False))
    if stat_tiles:
        toc.append(("stats", "Campaign Statistics & Feats", False))
    if items_lis:
        toc.append(("notable-items", "Notable Items & Equipment", False))
    if appearances_items:
        toc.append(("appearances", "Campaigns & Related Pages", False))

    arch_low = archetype.strip().lower()
    if arch_low == "villain":
        page_theme = "theme-villain"
    elif arch_low == "player character":
        page_theme = "theme-pc"
    else:
        page_theme = "theme-npc"
    out = render_page(hub_href, name, body_html, toc, root_prefix="../", body_class=page_theme)
    dest_dir = target_dir or CHARACTERS_DIR
    target = dest_dir / (output_filename or f"{slug}.html")
    target.write_text(out, encoding="utf-8")


def build_character_templates():
    """Generate standalone visual reference templates for Player Characters and NPCs/Villains."""
    pc_sample = {
        "slug": "_template_pc",
        "name": "Player Character Name",
        "epithet": "Race Class • Primary Epithet",
        "titles": ["Title One", "Title Two"],
        "archetype": "Player Character",
        "creatureType": "Humanoid",
        "race": "Race / Subrace",
        "classBuild": "Class / Subclass (Level)",
        "deity": "Deity or Patron",
        "affiliation": "Party / Guild / Faction",
        "home": [{"label": "Home City (Continent)", "href": "geography.html"}],
        "campaigns": [{"label": "Campaign Name", "href": "campaigns.html"}],
        "stats": {
            "Final Level": "Level X",
            "Kill Count": "0",
            "Max Round Damage": "0",
            "Signature Gear": "Weapon, Armor, Iconic Relic",
        },
        "artwork": [],
        "summary": "Write a 2–3 sentence wiki overview summarizing who this player character is and their legacy in Athendria.",
        "backstory": [
            "Paragraph 1 of the character's origin and early life.",
            "Paragraph 2 describing how they joined the party.",
        ],
        "notableEvents": [
            {"title": "Major Deed or Personal Quest", "text": "Summarize a defining campaign moment."}
        ],
    }
    npc_sample = {
        "slug": "_template_npc",
        "name": "NPC or Villain Name",
        "epithet": "Species / Role • Epithet",
        "titles": ["Title One", "Title Two"],
        "archetype": "Villain",
        "creatureType": "Dragon",
        "race": "Species / Monster Subtype",
        "classBuild": "",
        "deity": "",
        "affiliation": "Faction / Organization",
        "home": [{"label": "Lair or City", "href": "geography.html"}],
        "campaigns": [{"label": "Campaign Name", "href": "campaigns.html"}],
        "stats": {},
        "artwork": [],
        "summary": "Write a 2–3 sentence wiki overview of this NPC or Villain. Set archetype to 'NPC' or 'Villain' and creatureType to any D&D 5e type (Humanoid, Dragon, Construct, Fiend, Undead, Fey, etc.). NPC and Villain pages intentionally omit the Campaign Statistics section.",
        "backstory": [
            "Paragraph 1 of the NPC's lore, origins, and motivations.",
            "Paragraph 2 of their impact on Athendria.",
        ],
        "notableEvents": [
            {"title": "Key Encounter", "text": "Describe how the party encountered or defeated this NPC."}
        ],
    }
    build_character_subpage(pc_sample, "_template_pc.html")
    build_character_subpage(npc_sample, "_template_npc.html")


def build_key_characters_hub(characters: list, villains: list = None):
    villains = villains or []
    combined = characters + villains
    all_campaigns = sorted({c["label"] for ch in combined for c in ch.get("campaigns", [])})
    all_creatures = sorted({ct for ch in combined for ct in normalize_tags(ch.get("creatureType"), "Humanoid")})

    camp_chips = ['<button type="button" class="filter-chip active" data-campaign-filter="">All Campaigns</button>']
    for camp in all_campaigns:
        camp_chips.append(
            f'<button type="button" class="filter-chip" data-campaign-filter="{html.escape(camp, quote=True)}">{html.escape(camp)}</button>'
        )

    creature_chips = ['<button type="button" class="filter-chip active" data-label-filter="">All Creature Types</button>']
    for ct in all_creatures:
        creature_chips.append(
            f'<button type="button" class="filter-chip" data-label-filter="{html.escape(ct, quote=True)}">{html.escape(ct)}</button>'
        )

    cards_html = []
    idx = 0
    for ch in characters:
        slug = ch["slug"]
        artwork = discover_grouped_images("Characters", ch.get("imageFolder") or slug, ch.get("artwork", []), root_prefix="")
        portrait = artwork[0]["src"] if artwork else ""
        archetypes = normalize_tags(ch.get("archetype"), "Player Character")
        creature_types = normalize_tags(ch.get("creatureType"), "Humanoid")
        is_pc = any(a.lower() == "player character" for a in archetypes)
        camps = [c["label"] for c in ch.get("campaigns", [])]
        core_camp = ch.get("coreCampaign") or (camps[0] if is_pc and camps else "")
        homes = ", ".join(h["label"] for h in ch.get("home", [])[:1])
        tags_html = "".join(f'<span class="char-tag">{html.escape(c)}</span>' for c in camps)
        badges_html = "".join(render_archetype_badge(a) for a in archetypes) + "".join(render_creature_badge(ct) for ct in creature_types)
        card_theme = "theme-pc" if is_pc else "theme-npc"
        cards_html.append(f"""
          <a class="char-card {card_theme}" href="characters/{slug}.html" data-orig-index="{idx}" data-role="{html.escape('|'.join(archetypes), quote=True)}" data-core-campaign="{html.escape(core_camp, quote=True)}" data-labels="{html.escape('|'.join(creature_types), quote=True)}" data-campaigns="{html.escape('|'.join(camps), quote=True)}">
            <div class="char-card-media">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(ch["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <div class="char-badges">{badges_html}</div>
            </div>
            <div class="char-card-body">
              <h3>{html.escape(ch["name"])}</h3>
              <p class="char-card-epithet">{html.escape(ch.get("epithet", ""))}</p>
              <p class="char-card-meta"><strong>Race:</strong> {html.escape(ch.get("race", "Unknown"))}</p>
              {f'<p class="char-card-meta"><strong>Home:</strong> {html.escape(homes)}</p>' if homes else ''}
              <div class="char-card-tags">{tags_html}</div>
            </div>
          </a>
        """)
        idx += 1

    for v in villains:
        slug = v["slug"]
        artwork = discover_grouped_images("Villains", v.get("imageFolder") or slug, v.get("artwork", []), root_prefix="")
        portrait = artwork[0]["src"] if artwork else ""
        creature_types = normalize_tags(v.get("creatureType"), "Humanoid")
        creature_type = ", ".join(creature_types)
        camps = [c["label"] for c in v.get("campaigns", [])]
        homes = ", ".join(h["label"] for h in v.get("home", [])[:1])
        tags_html = "".join(f'<span class="char-tag">{html.escape(c)}</span>' for c in camps)
        god_badge = '<span class="char-label-badge god">God</span>' if v.get("isGod") else ""
        badges_html = f'{render_archetype_badge("Villain")}{god_badge}' + "".join(render_creature_badge(ct) for ct in creature_types)
        cards_html.append(f"""
          <a class="char-card theme-villain" href="villains/{slug}.html" data-orig-index="{idx}" data-role="Villain" data-core-campaign="" data-labels="{html.escape('|'.join(creature_types), quote=True)}" data-campaigns="{html.escape('|'.join(camps), quote=True)}">
            <div class="char-card-media">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(v["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <div class="char-badges">{badges_html}</div>
            </div>
            <div class="char-card-body">
              <h3>{html.escape(v["name"])}</h3>
              <p class="char-card-epithet">{html.escape(v.get("epithet", ""))}</p>
              <p class="char-card-meta"><strong>Race / Type:</strong> {html.escape(v.get("race", creature_type))}</p>
              {f'<p class="char-card-meta"><strong>Domain / Lair:</strong> {html.escape(homes)}</p>' if homes else ''}
              <div class="char-card-tags">{tags_html}</div>
            </div>
          </a>
        """)
        idx += 1

    body_html = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <span>Key Characters</span>
      </nav>

      <section class="page-hero">
        <div class="page-kicker">Lore &bull; Dramatis Personae</div>
        <h1>Key Characters of Athendria</h1>
        <p class="page-subtitle">Wiki dossiers for Player Characters, NPCs, and Villains across Athendria's campaigns.</p>
        <div class="hub-sublinks">
          <a class="hub-pill" href="characters/_template_pc.html">PC Template</a>
          <a class="hub-pill" href="characters/_template_npc.html">NPC / Villain Template</a>
        </div>
      </section>

      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search characters by name, title, race, or creature type…" aria-label="Filter characters">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>

      <div class="search-filters" aria-label="Filter by archetype">
        <button type="button" class="filter-chip active" data-role-filter="">All Archetypes</button>
        <button type="button" class="filter-chip" data-role-filter="Player Character">Player Character</button>
        <button type="button" class="filter-chip" data-role-filter="NPC">NPC</button>
        <button type="button" class="filter-chip" data-role-filter="Villain">Villain</button>
      </div>

      <div class="search-filters" aria-label="Filter by creature type">
        {''.join(creature_chips)}
      </div>

      <div class="search-filters" aria-label="Filter by campaign">
        {''.join(camp_chips)}
      </div>

      <div id="characterGrid" class="char-grid" data-noun="character">
        {''.join(cards_html)}
      </div>
    """

    out = render_page("key_characters.html", "Key Characters", body_html, [], no_sidebar=True)
    (OUT_DIR / "key_characters.html").write_text(out, encoding="utf-8")


def build_character_pages(villains: list = None) -> list:
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    characters = load_json_list(CHARACTERS_DIR / "characters.json")
    build_key_characters_hub(characters, villains or [])
    for ch in characters:
        build_character_subpage(ch)
    build_character_templates()
    return characters


def build_villains_section() -> list:
    """Build villains/<slug>.html pages from villains/villains.json (directory merged into key_characters.html)."""
    VILLAINS_DIR.mkdir(parents=True, exist_ok=True)
    villains = load_json_list(VILLAINS_DIR / "villains.json")

    for v in villains:
        build_character_subpage(
            v,
            target_dir=VILLAINS_DIR,
            img_category="Villains",
            hub_href="key_characters.html",
            hub_label="Key Characters",
        )

    all_campaigns = sorted({c["label"] for v in villains for c in v.get("campaigns", [])})
    all_creatures = sorted({ct for v in villains for ct in normalize_tags(v.get("creatureType"), "Humanoid")})

    camp_chips = ['<button type="button" class="filter-chip active" data-campaign-filter="">All Campaigns</button>']
    for camp in all_campaigns:
        camp_chips.append(
            f'<button type="button" class="filter-chip" data-campaign-filter="{html.escape(camp, quote=True)}">{html.escape(camp)}</button>'
        )

    creature_chips = ['<button type="button" class="filter-chip active" data-label-filter="">All Creature Types</button>']
    for ct in all_creatures:
        creature_chips.append(
            f'<button type="button" class="filter-chip" data-label-filter="{html.escape(ct, quote=True)}">{html.escape(ct)}</button>'
        )

    cards_html = []
    for v in villains:
        slug = v["slug"]
        artwork = discover_grouped_images("Villains", v.get("imageFolder") or slug, v.get("artwork", []), root_prefix="")
        portrait = artwork[0]["src"] if artwork else ""
        creature_types = normalize_tags(v.get("creatureType"), "Humanoid")
        creature_type = ", ".join(creature_types)
        camps = [c["label"] for c in v.get("campaigns", [])]
        homes = ", ".join(h["label"] for h in v.get("home", [])[:1])
        tags_html = "".join(f'<span class="char-tag">{html.escape(c)}</span>' for c in camps)
        god_badge = '<span class="char-label-badge god">God</span>' if v.get("isGod") else ""
        badges_html = f'{render_archetype_badge("Villain")}{god_badge}' + "".join(render_creature_badge(ct) for ct in creature_types)
        cards_html.append(f"""
          <a class="char-card theme-villain" href="villains/{slug}.html" data-role="Villain" data-labels="{html.escape('|'.join(creature_types), quote=True)}" data-campaigns="{html.escape('|'.join(camps), quote=True)}">
            <div class="char-card-media">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(v["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <div class="char-badges">{badges_html}</div>
            </div>
            <div class="char-card-body">
              <h3>{html.escape(v["name"])}</h3>
              <p class="char-card-epithet">{html.escape(v.get("epithet", ""))}</p>
              <p class="char-card-meta"><strong>Race / Type:</strong> {html.escape(v.get("race", creature_type))}</p>
              {f'<p class="char-card-meta"><strong>Domain / Lair:</strong> {html.escape(homes)}</p>' if homes else ''}
              <div class="char-card-tags">{tags_html}</div>
            </div>
          </a>
        """)

    hub_body = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <span>Villains</span>
      </nav>

      <section class="page-hero">
        <div class="page-kicker">Lore &bull; Antagonists &amp; Threats</div>
        <h1>Villains of Athendria</h1>
        <p class="page-subtitle">Evil dragons, campaign antagonists, infernal patrons, and powerful enemies who have threatened the realms of Athendria.</p>
      </section>

      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search villains by name, title, or creature type…" aria-label="Filter villains">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>

      <div class="search-filters" aria-label="Filter by creature type">
        {''.join(creature_chips)}
      </div>

      <div class="search-filters" aria-label="Filter by campaign">
        {''.join(camp_chips)}
      </div>

      <div id="characterGrid" class="char-grid" data-noun="villain">
        {''.join(cards_html)}
      </div>

      <section id="campaign-antagonists" class="content-card" style="margin-top:28px;">
        <h2>Major Antagonists &amp; Threats by Campaign</h2>
        <p class="chapter-subtitle">Chronological progression of the major villains, factions, artifacts, and world-shaking threats faced by each adventuring party.</p>
        <div class="quick-grid">
          <div class="quick-card">
            <h3><a href="capable_crew_summary.html">The Capable Crew</a></h3>
            <ul>
              <li><a href="villains/hemdorak.html">Hemdorak the Merciless</a></li>
              <li>The Velkian Dissidents (<a href="villains/zeano.html">Zeano</a>, <a href="villains/luther-noxis.html">Luther Noxis</a>, &amp; <a href="villains/sable-le-rogue.html">Sable le Rogue</a>)</li>
              <li><a href="villains/syvleth.html">Syvleth the Rotten</a></li>
              <li><a href="villains/the-kraken.html">The Kraken</a></li>
              <li><a href="villains/commander-bael.html">Commander Bael</a></li>
              <li><a href="gods/shar.html">Shar</a></li>
            </ul>
          </div>
          <div class="quick-card">
            <h3><a href="heroes_of_harmstead_summary.html">The Heroes of Harmstead / Gateholders</a></h3>
            <ul>
              <li><a href="villains/bezilak.html">The Glabrezu / Rogue Wizard in Brooksburg</a></li>
              <li><a href="villains/old-thrush.html">Old Thrush</a> (Venomous Vultures Bandit Guild)</li>
              <li><a href="characters/brillin-corkas.html">Brillin Corkas</a> in Gnomeopolis</li>
              <li><a href="villains/borglyn.html">Borglyn the Boytrose</a></li>
              <li><a href="villains/gellureth.html">Gellureth, the Ivory Demise</a></li>
              <li><a href="villains/commander-gunderson.html">Commander Edrik Gunderson</a></li>
              <li><a href="villains/avigario.html">Avigario the Archlich</a></li>
              <li>The Pursuers</li>
              <li>The Nightshade Guild</li>
              <li><a href="gods/hexamanus-the-god-of-strife.html">Hexamanus</a> and his <a href="items/fists-of-hextor.html">Fists</a></li>
              <li><a href="villains/umbralax.html">Umbralax the Banished</a></li>
              <li><a href="villains/aboleth-queen.html">The Aboleth Queen</a></li>
            </ul>
          </div>
          <div class="quick-card">
            <h3><a href="greymoore_gang_summary.html">The Greymoore Gang</a></h3>
            <ul>
              <li>The Hollows</li>
              <li><a href="villains/the-ox.html">The Ox</a></li>
              <li><a href="greymoore_gang_summary.html#chapter-4-roxton">The Gangs of Roxton</a></li>
              <li><a href="greymoore_gang_summary.html#chapter-9-deeper-darkness">The Darkness</a></li>
              <li><a href="villains/vivian.html">Vivian</a></li>
              <li><a href="villains/archmage-thariune.html">Archmage Thariune</a></li>
              <li><a href="villains/byvorus.html">Byvorus the Gale-Eater</a></li>
              <li><a href="villains/high-weaver.html">The High Weaver</a></li>
              <li><a href="items/coronet-of-lolth.html">The Coronet of Nethrix</a></li>
              <li><a href="villains/olonida-daetoris.html">Duchess Olonida Daetoris</a></li>
              <li><a href="villains/blue-duke.html">The Blue Duke</a></li>
              <li><a href="villains/atrexalon.html">Atrexalon the Awakened</a></li>
            </ul>
          </div>
        </div>
      </section>
    """
    (OUT_DIR / "villains.html").write_text(
        render_page("villains.html", "Villains", hub_body, [], no_sidebar=True, body_class="theme-villain"),
        encoding="utf-8",
    )
    return villains


# ==========================================================================
# Lore Subsections: Gods, Races, Magic Items (Hub + Wiki Subpages)
# ==========================================================================

def build_gods_section() -> list:
    GODS_DIR.mkdir(parents=True, exist_ok=True)
    gods = load_json_list(GODS_DIR / "gods.json")
    pantheons = list(dict.fromkeys(g["pantheon"] for g in gods))

    # Build individual deity wiki pages
    for g in gods:
        if g.get("canonicalHref"):
            continue
        slug = g["slug"]
        name = g["name"]
        artwork = discover_grouped_images("Gods", g.get("imageFolder") or slug, g.get("artwork", []), root_prefix="../")
        carousel_html = render_carousel(artwork, name)

        info_rows = [
            ("Pantheon", html.escape(g["pantheon"])),
            ("Domain", html.escape(g.get("domain", "Unknown"))),
        ]
        if g.get("subdomains"):
            info_rows.append(("Subdomains", html.escape(g["subdomains"])))
        rows_html = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in info_rows)

        infobox_html = f"""
          <aside class="wiki-infobox" aria-label="{html.escape(name)} quick facts">
            <div class="infobox-header">
              <h2>{html.escape(name)}</h2>
              <p>{html.escape(g["pantheon"])}</p>
            </div>
            {carousel_html}
            <table class="infobox-table"><tbody>{rows_html}</tbody></table>
          </aside>
        """

        desc_html = "".join(f"<p>{html.escape(p)}</p>" for p in g.get("description", []))
        body_html = f"""
          <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="../index.html">Home</a>
            <span aria-hidden="true">/</span>
            <a href="../lore.html">Lore</a>
            <span aria-hidden="true">/</span>
            <a href="../gods_of_athendria.html">Gods &amp; Deities</a>
            <span aria-hidden="true">/</span>
            <span>{html.escape(g["shortName"])}</span>
          </nav>
          <div class="wiki-layout">
            <div class="wiki-article">
              <section id="overview" class="page-hero">
                <div class="page-kicker">{html.escape(g["pantheon"])}</div>
                <h1>{html.escape(name)}</h1>
                <p class="page-subtitle">Domain: {html.escape(g.get("domain", "Unknown"))}</p>
              </section>
              <section id="lore" class="content-card">
                <h2>Divine Lore &amp; Worship</h2>
                {desc_html or f'<p>{html.escape(g.get("summary", ""))}</p>'}
              </section>
            </div>
            {infobox_html}
          </div>
        """
        out = render_page("gods_of_athendria.html", name, body_html, [("lore", "Divine Lore & Worship", False)], root_prefix="../", body_class="theme-god")
        (GODS_DIR / f"{slug}.html").write_text(out, encoding="utf-8")

    # Build Gods hub page
    cat_chips = ['<button type="button" class="filter-chip active" data-category-filter="">All Pantheons</button>']
    for pan in pantheons:
        cat_chips.append(
            f'<button type="button" class="filter-chip" data-category-filter="{html.escape(pan, quote=True)}">{html.escape(pan)}</button>'
        )

    cards_html = []
    for g in gods:
        img_cat = g.get("imageCategory") or "Gods"
        artwork = discover_grouped_images(img_cat, g.get("imageFolder") or g["slug"], g.get("artwork", []), root_prefix="")
        portrait = artwork[0]["src"] if artwork else ""
        card_href = g.get("canonicalHref") or f"gods/{g['slug']}.html"
        villain_badge = render_archetype_badge("Villain") if g.get("isVillain") else ""
        cards_html.append(f"""
          <a class="char-card theme-god" href="{html.escape(card_href, quote=True)}" data-category="{html.escape(g['pantheon'], quote=True)}">
            <div class="char-card-media">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(g["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <div class="char-badges">{villain_badge}<span class="char-role-badge">{html.escape(g.get("domain", "Deity"))}</span></div>
            </div>
            <div class="char-card-body">
              <h3>{html.escape(g["name"])}</h3>
              <p class="char-card-epithet">{html.escape(g["pantheon"])}</p>
              {f'<p class="char-card-meta"><strong>Subdomains:</strong> {html.escape(g["subdomains"])}</p>' if g.get("subdomains") else ''}
            </div>
          </a>
        """)

    hub_body = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <span>Gods &amp; Deities</span>
      </nav>
      <section id="pantheon-overview" class="page-hero">
        <div class="page-kicker">Lore &bull; Divine Pantheon</div>
        <h1>The Gods of Athendria</h1>
        <p class="page-subtitle">Twenty-one core deities govern the moral and cosmological axes of Athendria—spanning Lawful to Chaotic and Good to Evil—from <strong>The Seven</strong> (Baharda, Kordon, Raina, Loreus, Iowana, Edyno, and Heironeous), to the <strong>Neutral Deities</strong> who balance nature, fate, oceans, and invention (Voidera, Sélûnar, Aegir/Aegira, Mardolin, Gromm, Nivrag/Ingvar, and Atrexalon), down to the <strong>Evil Deities</strong> of undeath, greed, strife, and ruin (Orkhan, Mammon, Hexamanus, Nethrix, Shar, Ghor-Vashar, and Tarragog). Beyond the wheel stand the <strong>Outsider Deities</strong>—Annam, Bialis Archon, and the Primogenitor—alongside the twin <strong>Drow Exemplars</strong>.</p>
      </section>
      <div class="content-card">
        <div class="divine-domains-wrap">{(OUT_DIR / "assets" / "divine-domains.svg").read_text(encoding="utf-8").split("?>", 1)[-1].strip()}</div>
      </div>
      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search deities by name, domain, or subdomain…" aria-label="Filter deities">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>
      <div class="search-filters" aria-label="Filter by pantheon">
        {''.join(cat_chips)}
      </div>
      <div id="characterGrid" class="char-grid" data-noun="deity">
        {''.join(cards_html)}
      </div>
    """
    (OUT_DIR / "gods_of_athendria.html").write_text(
        render_page("gods_of_athendria.html", "Gods & Deities", hub_body, [], no_sidebar=True, body_class="theme-god"),
        encoding="utf-8",
    )
    return gods


def build_races_section() -> list:
    RACES_DIR.mkdir(parents=True, exist_ok=True)
    races = load_json_list(RACES_DIR / "races.json")

    for r in races:
        slug = r["slug"]
        name = r["name"]
        artwork = discover_grouped_images("Races", slug, r.get("artwork", []), root_prefix="../")
        subentries = r.get("subentries", [])
        desc_html = "".join(f"<p>{html.escape(p)}</p>" for p in r.get("description", []))

        toc_items = [("overview", "Overview", False)]
        sections_html = []

        if subentries:
            # Overview card first (summary + any general intro not duplicated in subentries)
            overview_text = f"<p>{html.escape(r.get('summary', ''))}</p>"
            if slug == "dragonborn" and len(r.get("description", [])) > 1:
                overview_text += f"<p>{html.escape(r['description'][1])}</p>"
            sections_html.append(f"""
              <section id="overview" class="content-card">
                <h2>Overview</h2>
                {overview_text}
              </section>
            """)
            art_by_name = {Path(a["src"]).name.lower(): a for a in artwork}
            for sub in subentries:
                sub_id = sub.get("id") or slugify(sub["title"])
                sub_title = sub["title"]
                toc_items.append((sub_id, sub_title, False))
                img_key = (sub.get("image") or "").lower()
                art_item = art_by_name.get(img_key)
                img_html = ""
                if art_item:
                    img_html = f"""
                      <figure class="race-banner">
                        <img src="{html.escape(art_item['src'], quote=True)}" alt="{html.escape(sub_title, quote=True)}" loading="lazy">
                      </figure>
                    """
                sub_desc = "".join(f"<p>{html.escape(p)}</p>" for p in sub.get("description", []))
                sections_html.append(f"""
                  <section id="{html.escape(sub_id, quote=True)}" class="content-card race-subentry">
                    <h2>{html.escape(sub_title)}</h2>
                    {img_html}
                    {sub_desc}
                  </section>
                """)
        elif len(artwork) > 1:
            sections_html.append(f"""
              <section id="overview" class="content-card">
                <h2>Overview &amp; Lineages</h2>
                {desc_html}
              </section>
            """)
            for idx, art_item in enumerate(artwork, 1):
                sub_title = art_item.get("caption") or f"{name} ({idx})"
                sub_id = f"lineage-{slugify(sub_title)}"
                toc_items.append((sub_id, sub_title, False))
                sections_html.append(f"""
                  <section id="{html.escape(sub_id, quote=True)}" class="content-card race-subentry">
                    <h2>{html.escape(sub_title)}</h2>
                    <figure class="race-banner">
                      <img src="{html.escape(art_item['src'], quote=True)}" alt="{html.escape(sub_title, quote=True)}" loading="lazy">
                    </figure>
                  </section>
                """)
        else:
            banner_html = ""
            if artwork:
                art_item = artwork[0]
                banner_html = f"""
                  <figure class="race-banner">
                    <img src="{html.escape(art_item['src'], quote=True)}" alt="{html.escape(name, quote=True)}" loading="lazy">
                  </figure>
                """
            sections_html.append(f"""
              <section id="overview" class="content-card">
                <h2>Overview &amp; Lineages</h2>
                {banner_html}
                {desc_html}
              </section>
            """)

        body_html = f"""
          <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="../index.html">Home</a>
            <span aria-hidden="true">/</span>
            <a href="../lore.html">Lore</a>
            <span aria-hidden="true">/</span>
            <a href="../races_of_athendria.html">Races &amp; Ancestries</a>
            <span aria-hidden="true">/</span>
            <span>{html.escape(name)}</span>
          </nav>
          <section class="page-hero">
            <div class="page-kicker">Lore &bull; Ancestry</div>
            <h1>{html.escape(name)}</h1>
            <p class="page-subtitle">{html.escape(r.get("summary", ""))}</p>
          </section>
          {''.join(sections_html)}
        """
        out = render_page("races_of_athendria.html", name, body_html, toc_items, root_prefix="../", body_class="theme-race")
        (RACES_DIR / f"{slug}.html").write_text(out, encoding="utf-8")

    cards_html = []
    for r in races:
        artwork = discover_grouped_images("Races", r["slug"], r.get("artwork", []), root_prefix="")
        if len(artwork) > 1:
            imgs_html = "".join(
                f'<img class="cycle-img{" active" if idx == 0 else ""}" src="{html.escape(art["src"], quote=True)}" alt="{html.escape(art.get("caption") or r["name"], quote=True)}" loading="lazy">'
                for idx, art in enumerate(artwork)
            )
            media_cls = 'char-card-media has-cycle" data-cycle-interval="3000'
        else:
            portrait = artwork[0]["src"] if artwork else ""
            imgs_html = f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(r["name"], quote=True)}" loading="lazy">' if portrait else ""
            media_cls = "char-card-media"
        cards_html.append(f"""
          <a class="char-card" href="races/{r['slug']}.html">
            <div class="{media_cls}">
              {imgs_html}
              <div class="char-badges"><span class="char-role-badge">{len(artwork)} Art</span></div>
            </div>
            <div class="char-card-body">
              <h3>{html.escape(r["name"])}</h3>
              <p class="char-card-meta">{html.escape(r.get("summary", ""))}</p>
            </div>
          </a>
        """)

    hub_body = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <span>Races &amp; Ancestries</span>
      </nav>
      <section class="page-hero">
        <div class="page-kicker">Lore &bull; Peoples of the Realm</div>
        <h1>Athendria's Magical Ancestries</h1>
        <p class="page-subtitle">Ancestries, evolutionary lineages, demographics, and cultures across Kamuin, Ebrea, and Ikesh.</p>
      </section>

      <section class="content-card" id="phylogeny-analysis">
        <div class="phylo-header">
          <div>
            <h2 style="margin:0 0 4px;">Evolutionary Phylogeny of Athendria</h2>
            <p class="chapter-subtitle" style="margin:0;">Hover any lineage or branch to trace its ancestry; click any linked ancestry to open its wiki page.</p>
          </div>
          <div class="phylo-mode-toggle" role="group" aria-label="Phylogeny layout">
            <button type="button" class="phylo-mode-btn active" data-phylo-mode="radial">Radial Cladogram</button>
            <button type="button" class="phylo-mode-btn" data-phylo-mode="horizontal">Horizontal Tree</button>
          </div>
        </div>
        <p>Scholars of Athendria classify the mortal peoples of the realm into two overarching phylogenetic trees:</p>
        <ul>
          <li><strong>Ascendant Lineage:</strong> Descended from the ancient <em>Ascendants</em> reshaped during the Cataclysm—branching first into <strong>Elves</strong>, then <strong>Humans</strong>, and subsequently splitting into the <strong>Dwarves &amp; Stoutlings</strong> clade and the <strong>Orcs &rarr; Hobgoblins &rarr; Bugbears &amp; Goblins</strong> goblinoid clade.</li>
          <li><strong>Extraplanar Lineage:</strong> Beastfolk and aquatic ancestries radiating into four major branches—<strong>Avian</strong> (<em>Winged &amp; Wingless Birdfolk</em>), <strong>Reptilia &amp; Amphibians</strong> (<em>Froglin</em> sister to <em>Lizardfolk, Yuan-Ti, and Tortles</em>), <strong>Mammalian Beastfolk</strong> (<em>Catfolk, Gnolls, Oxenfolk</em>), and <strong>Aquaan</strong> (<em>Tritons, Merfolk, Octarians</em>).</li>
        </ul>
        <div id="racesPhylogenyStage" class="phylogeny-grid">
          <div id="phyloAscendant" class="phylo-card"></div>
          <div id="phyloExtraplanar" class="phylo-card"></div>
        </div>
        <div id="phyloInfoBar" class="phylo-info-bar" aria-live="polite">
          <div class="phylo-info-copy">
            <div class="phylo-info-kicker">Interactive Phylogeny Explorer</div>
            <div class="phylo-info-title">Hover or click any node in either tree</div>
            <p class="phylo-info-note">Trace evolutionary paths back to the Ascendant or Extraplanar root and jump straight to any ancestry's dossier.</p>
          </div>
        </div>
        <script src="assets/phylogeny.js" defer></script>
      </section>

      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search ancestries and lineages…" aria-label="Filter ancestries">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>
      <div id="characterGrid" class="char-grid" data-noun="ancestry">
        {''.join(cards_html)}
      </div>
    """
    (OUT_DIR / "races_of_athendria.html").write_text(
        render_page("races_of_athendria.html", "Races & Ancestries", hub_body, [], no_sidebar=True, body_class="theme-race"),
        encoding="utf-8",
    )
    return races


def build_magic_items_section() -> list:
    ITEMS_DIR.mkdir(parents=True, exist_ok=True)
    items = load_json_list(ITEMS_DIR / "items.json")
    rarity_order = ["Common", "Uncommon", "Rare", "Very Rare", "Legendary"]
    rarities = sorted(
        {it.get("rarity", "Rare") for it in items},
        key=lambda r: (rarity_order.index(r) if r in rarity_order else 99, r),
    )
    all_campaigns = sorted({c["label"] for it in items for c in it.get("campaigns", [])})
    tag_order = ["Weapon", "Armor", "Vehicle", "Wondrous Item", "Consumable", "Artifact"]
    all_tags = sorted(
        {tg for it in items for tg in it.get("tags", []) if tg},
        key=lambda tg: (tag_order.index(tg) if tg in tag_order else 99, tg),
    )

    for it in items:
        slug = it["slug"]
        name = it["name"]
        artwork = discover_grouped_images("Items", it.get("imageFolder") or slug, it.get("artwork", []), root_prefix="../")
        carousel_html = render_carousel(artwork, name)

        def _links(lst):
            return "<br>".join(
                f'<a href="../{html.escape(x["href"], quote=True)}">{html.escape(x["label"])}</a>' if x.get("href") else html.escape(x["label"])
                for x in lst
            )

        info_rows = [
            ("Type", html.escape(it.get("itemType", "Wondrous Item"))),
            ("Rarity", html.escape(it.get("rarity", "Rare"))),
            ("Attunement", html.escape(it.get("attunement", "None"))),
        ]
        if it.get("tags"):
            info_rows.append(("Tags", html.escape(", ".join(it["tags"]))))
        mech = it.get("mechanics") or {}
        if mech.get("bonus"):
            info_rows.append(("Magic Bonus", html.escape(mech["bonus"])))
        if mech.get("damage"):
            info_rows.append(("Damage", html.escape(mech["damage"])))
        if mech.get("properties"):
            info_rows.append(("Properties", html.escape(", ".join(mech["properties"]))))
        if mech.get("charges"):
            info_rows.append(("Charges", html.escape(mech["charges"])))
        if mech.get("weight"):
            info_rows.append(("Weight", html.escape(mech["weight"])))
        if it.get("wielders"):
            info_rows.append(("Notable Wielders", _links(it["wielders"])))
        if it.get("campaigns"):
            info_rows.append(("Campaigns", _links(it["campaigns"])))
        rows_html = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in info_rows)

        infobox_html = f"""
          <aside class="wiki-infobox" aria-label="{html.escape(name)} quick facts">
            <div class="infobox-header">
              <h2>{html.escape(name)}</h2>
              <p>{html.escape(it.get("rarity", ""))} {html.escape(it.get("itemType", ""))}</p>
            </div>
            {carousel_html}
            <table class="infobox-table"><tbody>{rows_html}</tbody></table>
          </aside>
        """

        # Mechanics, Spells & Features section (from FoundryVTT item data)
        mech_tiles = []
        for mk, mlbl in (("bonus", "Magic Bonus"), ("damage", "Base Damage"), ("extraDamage", "Special Damage"), ("charges", "Charges & Recovery")):
            if mech.get(mk):
                mech_tiles.append(
                    f'<div class="stat-tile"><div class="stat-label">{mlbl}</div><div class="stat-value">{html.escape(mech[mk])}</div></div>'
                )
        spells_html = ""
        if mech.get("spells"):
            sp_lis = "".join(f"<li>{html.escape(sp)}</li>" for sp in mech["spells"])
            spells_html = f"<h3>Spells &amp; Activations</h3><ul>{sp_lis}</ul>"
        features_html = ""
        if mech.get("features"):
            feat_lis = "".join(f"<li>{html.escape(ft)}</li>" for ft in mech["features"])
            features_html = f"<h3>Properties &amp; Functions</h3><ul>{feat_lis}</ul>"

        mechanics_section = f"""
          <section id="mechanics" class="content-card">
            <h2>Mechanics, Damage &amp; Abilities</h2>
            {f'<div class="stat-grid">{"".join(mech_tiles)}</div>' if mech_tiles else ''}
            {spells_html}
            {features_html}
          </section>
        """ if (mech_tiles or spells_html or features_html) else ""

        desc_html = "".join(f"<p>{html.escape(p)}</p>" for p in it.get("description", []))
        body_html = f"""
          <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="../index.html">Home</a>
            <span aria-hidden="true">/</span>
            <a href="../lore.html">Lore</a>
            <span aria-hidden="true">/</span>
            <a href="../magic_items.html">Magic Items</a>
            <span aria-hidden="true">/</span>
            <span>{html.escape(name)}</span>
          </nav>
          <div class="wiki-layout">
            <div class="wiki-article">
              <section id="overview" class="page-hero">
                <div class="page-kicker">Lore &bull; {html.escape(it.get("rarity", "Magic Item"))}</div>
                <h1>{html.escape(name)}</h1>
                <p class="page-subtitle">{html.escape(it.get("itemType", ""))}</p>
              </section>
              <section id="summary" class="content-card">
                <h2>Summary</h2>
                <p>{html.escape(it.get("summary", ""))}</p>
              </section>
              {mechanics_section}
              <section id="history" class="content-card">
                <h2>History &amp; Lore</h2>
                {desc_html}
              </section>
            </div>
            {infobox_html}
          </div>
        """
        item_toc = [("summary", "Summary", False)]
        if mechanics_section:
            item_toc.append(("mechanics", "Mechanics, Damage & Abilities", False))
        item_toc.append(("history", "History & Lore", False))
        out = render_page("magic_items.html", name, body_html, item_toc, root_prefix="../", body_class="theme-item")
        (ITEMS_DIR / f"{slug}.html").write_text(out, encoding="utf-8")

    rarity_chips = ['<button type="button" class="filter-chip active" data-category-filter="">All Rarities</button>']
    for r in rarities:
        rarity_chips.append(
            f'<button type="button" class="filter-chip" data-category-filter="{html.escape(r, quote=True)}">{html.escape(r)}</button>'
        )
    camp_chips = ['<button type="button" class="filter-chip active" data-campaign-filter="">All Campaigns</button>']
    for c in all_campaigns:
        camp_chips.append(
            f'<button type="button" class="filter-chip" data-campaign-filter="{html.escape(c, quote=True)}">{html.escape(c)}</button>'
        )
    tag_chips = []
    if all_tags:
        tag_chips.append('<button type="button" class="filter-chip active" data-label-filter="">All Categories</button>')
        for tg in all_tags:
            tag_chips.append(
                f'<button type="button" class="filter-chip" data-label-filter="{html.escape(tg, quote=True)}">{html.escape(tg)}</button>'
            )

    cards_html = []
    for it in items:
        artwork = discover_grouped_images("Items", it.get("imageFolder") or it["slug"], it.get("artwork", []), root_prefix="")
        portrait = artwork[0]["src"] if artwork else ""
        camps = [c["label"] for c in it.get("campaigns", [])]
        item_tags = it.get("tags", [])
        tags_html = "".join(f'<span class="char-tag">{html.escape(tg)}</span>' for tg in item_tags) + "".join(f'<span class="char-tag">{html.escape(c)}</span>' for c in camps)
        extra_badges = "".join(f'<span class="char-label-badge">{html.escape(tg)}</span>' for tg in item_tags)
        media_block = f"""
            <div class="char-card-media" style="height:170px;">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(it["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <div class="char-badges"><span class="char-role-badge">{html.escape(it.get("rarity", "Magic"))}</span>{extra_badges}</div>
            </div>
        """ if portrait else ""
        cards_html.append(f"""
          <a class="char-card" href="items/{it['slug']}.html" data-category="{html.escape(it.get('rarity', ''), quote=True)}" data-labels="{html.escape('|'.join(item_tags), quote=True)}" data-campaigns="{html.escape('|'.join(camps), quote=True)}">
            {media_block}
            <div class="char-card-body">
              <h3>{html.escape(it["name"])}</h3>
              <p class="char-card-epithet">{html.escape(it.get("rarity", ""))} &bull; {html.escape(it.get("itemType", ""))}</p>
              <p class="char-card-meta">{html.escape(it.get("summary", ""))}</p>
              <div class="char-card-tags">{tags_html}</div>
            </div>
          </a>
        """)

    tag_filter_row = (
        f'<div class="search-filters" aria-label="Filter by category">{"".join(tag_chips)}</div>'
        if tag_chips else ""
    )

    hub_body = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="lore.html">Lore</a>
        <span aria-hidden="true">/</span>
        <span>Magic Items</span>
      </nav>
      <section class="page-hero">
        <div class="page-kicker">Lore &bull; Relics &amp; Artifacts</div>
        <h1>Magic Items of Athendria</h1>
        <p class="page-subtitle">Legendary weapons, wondrous vehicles, cursed relics, and Ascendant artifacts wielded across the campaigns of Athendria.</p>
      </section>
      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search magic items by name, type, or wielder…" aria-label="Filter magic items">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>
      <div class="search-filters" aria-label="Filter by rarity">
        {''.join(rarity_chips)}
      </div>
      {tag_filter_row}
      <div class="search-filters" aria-label="Filter by campaign">
        {''.join(camp_chips)}
      </div>
      <div id="characterGrid" class="char-grid" data-noun="magic item">
        {''.join(cards_html)}
      </div>
    """
    (OUT_DIR / "magic_items.html").write_text(
        render_page("magic_items.html", "Magic Items", hub_body, [], no_sidebar=True, body_class="theme-item"),
        encoding="utf-8",
    )
    return items


# ==========================================================================
# Cross-Page Navigation Sync, Auto-Linking, and Search Index
# ==========================================================================

LOCALE_SLUG_OVERRIDES = {
    "tropics": "tropics-of-arabangan",
    "isle-of-mists": "nangshi-monastery",
    "iouns-oasis": "iowanas-oasis",
    "blackstone": "blackstone-obelisk",
    "highdrift": "highdrift-herd",
    "godsgate": "godsgate-caldera",
    "teyaco": "teyaco-mire",
    "alder-conclave": "great-alder",
    "burstpot": "burstpot-valley",
    "ruins-of-thamdural": "ruins-of-thaumdural",
    "stillwood": "stillwood-arboretum",
    "the-basalt-sprawl": "basalt-sprawl",
    "the-balmere-plateau": "balmere-plateau",
    "the-rushing-channel": "rushing-channel",
    "the-citadel-of-1000-pearls": "citadel-of-1000-pearls",
    "allfathers-back": "allfathers-back",
    "gelgari-coast": "gelgari-coastline",
    "watchers-pass": "watcher-s-pass",
    "the-barrens": "barrens",
    "the-far-steppes": "far-steppes",
    "the-cratered-lowlands": "cratered-lowlands",
    "the-vanjan-sea": "vanjan-sea",
    "the-levitoka-depths": "levitoka-depths",
}


def sync_locale_and_faction_galleries():
    """
    Wire local Images/Locales/<slug>/ + Images/Maps/<slug>/ carousels into
    ebrea.html, kamuin.html, and ikesh.html, and Images/Factions/<slug>/
    emblems into guilds_of_athendria.html.
    """
    updated_locales = 0
    for fn in ("ebrea.html", "kamuin.html", "ikesh.html"):
        p = OUT_DIR / fn
        if not p.exists():
            continue
        soup = BeautifulSoup(p.read_text(encoding="utf-8", errors="replace"), "html.parser")
        changed = False
        for li in soup.select("li.entry-card"):
            headings = [h for h in li.find_all(["h2", "h3"], recursive=False) if h.name == "h2" or h.get("id")]
            for heading in headings:
                raw_id = (heading.get("id") or "").lower()
                base_slug = raw_id[len("section-"):] if raw_id.startswith("section-") else slugify(heading.get_text(" "))
                folder_slug = LOCALE_SLUG_OVERRIDES.get(base_slug, base_slug)

                # Try both folder_slug and normalized heading slug
                candidates = list(dict.fromkeys([folder_slug, base_slug, slugify(heading.get_text(" ").split("(")[0])]))
                slides = []
                seen_src = set()
                for cand in candidates:
                    for item in discover_grouped_images("Locales", cand, [], root_prefix=""):
                        if item["src"] not in seen_src:
                            slides.append({"src": item["src"], "caption": f"Vista — {item['caption']}"})
                            seen_src.add(item["src"])
                for cand in candidates:
                    for item in discover_grouped_images("Maps", cand, [], root_prefix=""):
                        if item["src"] not in seen_src:
                            slides.append({"src": item["src"], "caption": f"Map — {item['caption']}"})
                            seen_src.add(item["src"])

                if not slides:
                    continue

                # Remove previous injected carousel immediately following this heading
                nxt = heading.find_next_sibling()
                if nxt and nxt.name == "div" and "locale-carousel" in (nxt.get("class") or []):
                    nxt.decompose()
                if heading.name == "h2":
                    for old_img in li.find_all("img", recursive=False):
                        old_img.decompose()

                wrapper_html = f'<div class="locale-carousel">{render_carousel(slides, heading.get_text(" ", strip=True))}</div>'
                heading.insert_after(BeautifulSoup(wrapper_html, "html.parser").div)
                updated_locales += 1
                changed = True

        if changed:
            p.write_text(str(soup), encoding="utf-8")

    faction_slug_overrides = {
        "order-of-the-humble-palm": "humble-palm",
        "the-sovereign-nation-of-bulghraz": "bulghraz",
    }
    updated_factions = 0
    gp = OUT_DIR / "guilds_of_athendria.html"
    if gp.exists():
        soup = BeautifulSoup(gp.read_text(encoding="utf-8", errors="replace"), "html.parser")
        changed = False
        for li in soup.select("li.entry-card"):
            h2 = li.find("h2")
            if not h2:
                continue
            raw_id = (h2.get("id") or "").lower()
            base_slug = raw_id[len("guild-"):] if raw_id.startswith("guild-") else slugify(h2.get_text(" "))
            folder_slug = faction_slug_overrides.get(base_slug, base_slug)
            slides = discover_grouped_images("Factions", folder_slug, [], root_prefix="")
            if not slides:
                continue
            for old_c in li.find_all("div", class_="locale-carousel"):
                old_c.decompose()
            for old_img in li.find_all("img", recursive=False):
                old_img.decompose()
            wrapper_html = f'<div class="locale-carousel faction-emblem-carousel">{render_carousel(slides, h2.get_text(" ", strip=True))}</div>'
            anchor = li.find("div", class_="org-card-head", recursive=False) or h2
            anchor.insert_after(BeautifulSoup(wrapper_html, "html.parser").div)
            updated_factions += 1
            changed = True
        if changed:
            gp.write_text(str(soup), encoding="utf-8")

    return updated_locales, updated_factions


def sync_navigation_and_home():
    """Update dropdown navigation on all non-frozen root pages and streamline index.html."""
    for html_path in sorted(OUT_DIR.glob("*.html")):
        filename = html_path.name
        if filename in FROZEN_FILES:
            continue
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")

        brand_mark = soup.find("span", class_="brand-mark")
        if brand_mark:
            brand_mark.clear()
            brand_img = soup.new_tag(
                "img",
                src="assets/athendria-globe.webp",
                alt="",
                width="34",
                height="34",
            )
            brand_mark.append(brand_img)

        nav = soup.find("nav", id="siteNav")
        if nav:
            nav.clear()
            nav_frag = BeautifulSoup(render_nav_links(filename, root_prefix=""), "html.parser")
            for child in list(nav_frag.children):
                nav.append(child)

        # Apply topic-specific body theme classes on static root pages
        page_theme_map = {
            "ikesh.html": "theme-ikesh",
            "kamuin.html": "theme-kamuin",
            "ebrea.html": "theme-ebrea",
            "extraplanar.html": "theme-extraplanar",
            "capable_crew_summary.html": "theme-campaign",
            "heroes_of_harmstead_summary.html": "theme-campaign",
            "greymoore_gang_summary.html": "theme-campaign",
            "ven_menagium_summary.html": "theme-campaign",
            "notton_adventure_summary.html": "theme-campaign",
        }
        body_el = soup.find("body")
        if body_el and filename in page_theme_map:
            existing_cls = [c for c in (body_el.get("class") or []) if not c.startswith("theme-")]
            existing_cls.append(page_theme_map[filename])
            body_el["class"] = existing_cls

        html_path.write_text(str(soup), encoding="utf-8")


def build_featured_spotlight_data(characters: list, villains: list, gods: list, races: list, items: list) -> int:
    """Generate assets/featured-pages.js powering the home page random discovery carousel."""
    featured = []

    def _clean_teaser(text: str, limit: int = 210) -> str:
        t = clean_whitespace(text or "")
        if len(t) > limit:
            t = t[: limit - 3].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
        return t

    # Continents
    for title, sub, theme, href, img, desc in (
        (
            "Kamuin — The Grand East",
            "Continent Atlas • 54 Locales",
            "theme-kamuin",
            "kamuin.html",
            "Images/Maps/continents_hd/Kamuin_HD.webp",
            "A well-explored, civilized continent of temperate kingdoms, imperial capitals, and legendary starting grounds—from Lutetia and Uthorim to Allfather's Back and the Ruins of Thaumdural.",
        ),
        (
            "Ebrea — The Untamed West",
            "Continent Atlas • 28 Locales",
            "theme-ebrea",
            "ebrea.html",
            "Images/Maps/continents_hd/Ebrea_HD.webp",
            "A wild frontier of dense rainforests, bubbling magma at Godsgate Caldera, the floating sky-islands of Aeracrest, the Crystal Sands, and the mysterious town of Notton.",
        ),
        (
            "Ikesh — The Shadowed South",
            "Continent Atlas • 39 Locales",
            "theme-ikesh",
            "ikesh.html",
            "Images/Maps/continents_hd/Ikesh_HD.webp",
            "Dreary southern seas ruled by competing powers—the drow Reznor Dominion, the Drakelords of Drakkengrad, the Magipalities of Lysanor, and the Olmothian Deepwoods.",
        ),
    ):
        if (OUT_DIR / img).exists():
            featured.append({
                "title": title,
                "subtitle": sub,
                "category": "Continent",
                "theme": theme,
                "href": href,
                "image": img,
                "summary": desc,
            })

    # Characters (PCs & NPCs with local artwork)
    for ch in characters:
        slug = ch["slug"]
        art = discover_grouped_images("Characters", ch.get("imageFolder") or slug, [], root_prefix="")
        if not art:
            continue
        archs = normalize_tags(ch.get("archetype"), "NPC")
        is_pc = any(a.lower() == "player character" for a in archs)
        featured.append({
            "title": ch["name"],
            "subtitle": ch.get("epithet") or ch.get("race", ""),
            "category": "Player Character" if is_pc else "Key NPC",
            "theme": "theme-pc" if is_pc else "theme-npc",
            "href": f"characters/{slug}.html",
            "image": art[0]["src"],
            "summary": _clean_teaser(ch.get("summary") or (ch.get("backstory") or [""])[0]),
        })

    # Villains with local artwork
    for v in villains:
        slug = v["slug"]
        art = discover_grouped_images("Villains", v.get("imageFolder") or slug, [], root_prefix="")
        if not art:
            continue
        ct_disp = ", ".join(normalize_tags(v.get("creatureType"), "Threat"))
        featured.append({
            "title": v["name"],
            "subtitle": v.get("epithet") or ct_disp,
            "category": f"Villain • {ct_disp}",
            "theme": "theme-villain",
            "href": f"villains/{slug}.html",
            "image": art[0]["src"],
            "summary": _clean_teaser(v.get("summary") or (v.get("backstory") or [""])[0]),
        })

    # Gods with local artwork (skip entries whose canonical page is in another section, e.g. Atrexalon)
    for g in gods:
        if g.get("canonicalHref"):
            continue
        slug = g["slug"]
        art = discover_grouped_images("Gods", g.get("imageFolder") or slug, [], root_prefix="")
        if not art:
            continue
        featured.append({
            "title": g["name"],
            "subtitle": g.get("group") or g.get("alignment", "Deity"),
            "category": "God / Deity",
            "theme": "theme-god",
            "href": f"gods/{slug}.html",
            "image": art[0]["src"],
            "summary": _clean_teaser(g.get("summary") or (g.get("lore") or [""])[0]),
        })

    # Magic Items with local artwork (Races / Ancestries intentionally excluded from home spotlight)
    for it in items:
        slug = it["slug"]
        art = discover_grouped_images("Items", it.get("imageFolder") or slug, [], root_prefix="")
        if not art:
            continue
        featured.append({
            "title": it["name"],
            "subtitle": f"{it.get('rarity', 'Magic Item')} • {it.get('type', '')}".strip(" •"),
            "category": "Magic Item",
            "theme": "theme-item",
            "href": f"items/{slug}.html",
            "image": art[0]["src"],
            "summary": _clean_teaser(it.get("summary") or (it.get("description") or [""])[0]),
        })

    js_out = "window.ATHENDRIA_FEATURED = " + json.dumps(featured, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (OUT_DIR / "assets" / "featured-pages.js").write_text(js_out, encoding="utf-8")
    return len(featured)


def _moon_phase_svg(phase: float, color: str, r: float = 4.5) -> str:
    """Return a crisp tiny inline SVG moon disc for phase in [0, 1) (0=New, 0.25=First Q, 0.5=Full, 0.75=Last Q)."""
    # Quantize to 8 clean visual phases so every day is unmistakable at small size
    idx = int((phase * 8.0 + 0.5) % 8)
    cx = cy = 6
    bg = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#1b2434" stroke="{color}" stroke-width="0.9"/>'
    if idx == 0:
        # New Moon
        inner = ""
    elif idx == 4:
        # Full Moon
        inner = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>'
    elif idx == 2:
        # First Quarter (right half lit)
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,1 {cx},{cy+r} Z" fill="{color}"/>'
    elif idx == 6:
        # Last Quarter (left half lit)
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,0 {cx},{cy+r} Z" fill="{color}"/>'
    elif idx == 1:
        # Waxing Crescent (right sliver lit)
        rx = r * 0.45
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,1 {cx},{cy+r} A {rx},{r} 0 0,0 {cx},{cy-r} Z" fill="{color}"/>'
    elif idx == 3:
        # Waxing Gibbous (mostly lit on right)
        rx = r * 0.45
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,1 {cx},{cy+r} A {rx},{r} 0 0,1 {cx},{cy-r} Z" fill="{color}"/>'
    elif idx == 5:
        # Waning Gibbous (mostly lit on left)
        rx = r * 0.45
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,0 {cx},{cy+r} A {rx},{r} 0 0,0 {cx},{cy-r} Z" fill="{color}"/>'
    else:
        # Waning Crescent (left sliver lit)
        rx = r * 0.45
        inner = f'<path d="M {cx},{cy-r} A {r},{r} 0 0,0 {cx},{cy+r} A {rx},{r} 0 0,1 {cx},{cy-r} Z" fill="{color}"/>'
    return f'<svg class="moon-svg" viewBox="0 0 12 12" width="11" height="11" aria-hidden="true">{bg}{inner}</svg>'


def _moon_phase_name(phase: float) -> str:
    names = [
        "New Moon",
        "Waxing Crescent",
        "First Quarter",
        "Waxing Gibbous",
        "Full Moon",
        "Waning Gibbous",
        "Last Quarter",
        "Waning Crescent",
    ]
    return names[int((phase * 8.0 + 0.5) % 8)]


def build_home_page(counts: dict):
    """Build the redesigned visually rich index.html with random discovery carousel & Velkian calendar."""
    weekdays = [
        ("Ios", "Iosday"),
        ("Reu", "Reusday"),
        ("Kor", "Korday"),
        ("Bah", "Baharday"),
        ("Dyn", "Dynosday"),
        ("Hie", "Hierosday"),
        ("Rai", "Rainasday"),
    ]
    weekday_headers = "".join(
        f'<div class="cal-dow" title="{full}">{abbr}</div>' for abbr, full in weekdays
    )

    months = [
        ("01", "Nimbus", "winter", "Winter", "Cold, Ice", ""),
        ("02", "Mistro", "winter", "Winter", "Cold, Rain", ""),
        ("03", "Durak", "spring", "Spring", "Warm, Rain", "Festival of Growth"),
        ("04", "Isoldre", "spring", "Spring", "Warm, Temperate", ""),
        ("05", "Ahwa", "summer", "Summer", "Hot, Temperate", ""),
        ("06", "Silvara", "summer", "Summer", "Hot, Dry", "Festival of Warmth"),
        ("07", "Sevana", "summer", "Summer", "Warm, Dry", ""),
        ("08", "Sirius", "autumn", "Autumn", "Cool, Dry", ""),
        ("09", "Navar", "autumn", "Autumn", "Cool, Rain", "Festival of Harvest"),
        ("10", "Nanook", "autumn", "Autumn", "Chill, Dry", ""),
        ("11", "Eben", "winter", "Winter", "Cold, Snow", "Festival of Night"),
    ]

    # Exact 308-day year-over-year looping lunar cycles:
    # - Onia: 44-day period (308 / 44 = 7 exact cycles/year), starts New Moon on Day 1
    # - Marius: 28-day period (308 / 28 = 11 exact cycles/year), offset by half-cycle (Full Moon on Day 1)
    ONIA_PERIOD = 44.0
    MARIUS_PERIOD = 28.0
    MARIUS_OFFSET = 14.0  # starts at Full Moon while Onia starts at New Moon

    month_cards = []
    for m_idx, (num, name, season_key, season_lbl, weather, holiday) in enumerate(months):
        fest_slug = holiday.lower().replace("festival of ", "festival-") if holiday else ""
        fest_html = (
            f'<button type="button" class="month-festival-pill" data-festival-target="{fest_slug}">{html.escape(holiday)}</button>'
            if holiday
            else '<span class="month-quiet">28 Days &middot; 4 Weeks</span>'
        )
        day_cells = []
        for day in range(1, 29):
            doy = m_idx * 28 + (day - 1)  # 0..307
            dow_full = weekdays[(day - 1) % 7][1]
            onia_phase = (doy % ONIA_PERIOD) / ONIA_PERIOD
            marius_phase = ((doy + MARIUS_OFFSET) % MARIUS_PERIOD) / MARIUS_PERIOD
            onia_lbl = _moon_phase_name(onia_phase)
            marius_lbl = _moon_phase_name(marius_phase)
            tip = f"{name} {day} ({dow_full}) — Onia: {onia_lbl} | Marius: {marius_lbl}"
            onia_svg = _moon_phase_svg(onia_phase, "#60a5fa")
            marius_svg = _moon_phase_svg(marius_phase, "#fb923c")
            is_both_full = (onia_lbl == "Full Moon" and marius_lbl == "Full Moon")
            cell_cls = "cal-day both-full" if is_both_full else "cal-day"
            day_cells.append(
                f'<div class="{cell_cls}" title="{html.escape(tip, quote=True)}">'
                f'<span class="cal-day-num">{day}</span>'
                f'<span class="cal-moons">{onia_svg}{marius_svg}</span>'
                f'</div>'
            )

        month_cards.append(f"""
          <div class="month-card season-{season_key}" data-season="{season_key}">
            <div class="month-card-top">
              <span class="month-num">{num}</span>
              <span class="month-season-tag">{season_lbl}</span>
            </div>
            <h3 class="month-name">{html.escape(name)}</h3>
            <p class="month-weather">{html.escape(weather)}</p>
            <div class="month-actions">
              {fest_html}
              <button type="button" class="month-expand-btn" aria-expanded="false">View 28 Days &amp; Moons</button>
            </div>
            <div class="cal-month-panel" hidden>
              <div class="cal-month-grid">
                {weekday_headers}
                {''.join(day_cells)}
              </div>
            </div>
          </div>
        """)

    toc = [
        ("discover-athendria", "Random Spotlight", False),
        ("explore-realm", "Explore the Realm", False),
        ("the-multiverse", "The Multiverse & Cosmos", False),
        ("velkian-calendar", "The Velkian Calendar", False),
        ("festivals", "Seasonal Festivals", False),
    ]

    body_html = f"""
      <section class="home-hero">
        <div class="home-hero-copy">
          <div class="page-kicker">An Exhaustive Guide to Athendria &bull; 1095+ PC</div>
          <h1>Welcome to Athendria</h1>
          <p class="home-hero-lead">This is a document crafted with love by me, Nicholas Bira, during the past few years while I pursue a Ph.D. in Robotics at Oregon State University. It is the result of many creative choices made by myself, as well as by many of my friends and peers whom I've had the honor of being a Game Master for. Please immerse yourself in the following, and enjoy what we have crafted together.</p>
          <p class="home-hero-note">Enter the mythic realm of Athendria—where heroes and villains clash, ancient dragon gods awaken, and forgotten Ascendant relics sleep beneath three sprawling continents and the planes beyond.</p>
          <div class="home-hero-actions">
            <a class="btn btn-primary" href="#discover-athendria">Explore Random Pages &darr;</a>
            <button type="button" class="btn" id="heroSurpriseBtn">Take Me Somewhere Random</button>
            <a class="btn" href="geography.html">Open Continent Atlases</a>
          </div>
          <div class="home-stats-bar" aria-label="Compendium statistics">
            <a class="home-stat" href="key_characters.html"><strong>{counts['characters'] + counts['villains']}</strong><span>Characters</span></a>
            <a class="home-stat" href="gods_of_athendria.html"><strong>{counts['gods']}</strong><span>Deities</span></a>
            <a class="home-stat" href="races_of_athendria.html"><strong>19</strong><span>Ancestries</span></a>
            <a class="home-stat" href="magic_items.html"><strong>{counts['items']}</strong><span>Magic Items</span></a>
            <a class="home-stat" href="geography.html"><strong>{counts['locales']}</strong><span>Locales</span></a>
            <a class="home-stat" href="campaigns.html"><strong>5</strong><span>Campaigns</span></a>
          </div>
        </div>
        <div class="home-hero-art">
          <img src="Images/Artwork/Art_Nick is the DM.webp" alt="Athendria — Nick is the DM" loading="eager">
        </div>
      </section>

      <section id="discover-athendria" class="spotlight-section">
        <div class="spotlight-header">
          <div>
            <div class="page-kicker" style="margin-bottom:2px;">Discover the Compendium</div>
            <h2 style="margin:0;">Random Page Spotlight</h2>
          </div>
          <div class="spotlight-controls">
            <button type="button" class="btn" id="spotlightShuffleBtn" title="Shuffle random pages">Shuffle</button>
            <button type="button" class="btn spotlight-nav-btn" id="spotlightPrevBtn" aria-label="Previous spotlight">&lsaquo;</button>
            <button type="button" class="btn spotlight-nav-btn" id="spotlightNextBtn" aria-label="Next spotlight">&rsaquo;</button>
          </div>
        </div>
        <div id="spotlightStage" class="spotlight-stage" aria-live="polite">
          <p style="padding:24px;color:var(--text-muted);">Loading random spotlight…</p>
        </div>
        <div id="spotlightDots" class="spotlight-dots" aria-label="Spotlight slides"></div>
        <div class="spotlight-mini-heading">More Random Discoveries</div>
        <div id="spotlightMiniGrid" class="spotlight-mini-grid"></div>
      </section>

      <section id="explore-realm" aria-label="Explore Athendria" class="quick-grid">
        <div class="quick-card kamuin">
          <h3><a href="geography.html">Geography &amp; Continents</a></h3>
          <p>Interactive FoundryVTT continent atlases with pan, zoom, distance ruler, and illustrated locale dossiers.</p>
          <div class="hub-sublinks">
            <a class="hub-pill" href="kamuin.html">Kamuin</a>
            <a class="hub-pill" href="ebrea.html">Ebrea</a>
            <a class="hub-pill" href="ikesh.html">Ikesh</a>
            <a class="hub-pill" href="extraplanar.html">Extraplanar</a>
          </div>
        </div>
        <div class="quick-card theme-pc">
          <h3><a href="lore.html">Lore &amp; Worldbuilding</a></h3>
          <p>Wiki dossiers for heroes, villains, deities, ancestries, legendary artifacts, history, and guilds.</p>
          <div class="hub-sublinks">
            <a class="hub-pill" href="key_characters.html">Key Characters</a>
            <a class="hub-pill" href="gods_of_athendria.html">Gods</a>
            <a class="hub-pill" href="races_of_athendria.html">Races</a>
            <a class="hub-pill" href="magic_items.html">Magic Items</a>
            <a class="hub-pill" href="history_of_athendria.html">History</a>
            <a class="hub-pill" href="guilds_of_athendria.html">Guilds</a>
          </div>
        </div>
        <div class="quick-card theme-campaign">
          <h3><a href="campaigns.html">Campaign Chronicles</a></h3>
          <p>Full illustrated travel logs, player journals, session summaries, and epilogues across five campaigns.</p>
          <div class="hub-sublinks">
            <a class="hub-pill" href="capable_crew_summary.html">Capable Crew</a>
            <a class="hub-pill" href="heroes_of_harmstead_summary.html">Harmstead</a>
            <a class="hub-pill" href="greymoore_gang_summary.html">Greymoore Gang</a>
            <a class="hub-pill" href="ven_menagium_summary.html">Ven Menagium</a>
            <a class="hub-pill" href="notton_adventure_summary.html">Notton</a>
          </div>
        </div>
      </section>

      <section class="content-card">
        <h2 id="the-multiverse">The Multiverse &amp; Celestial Spheres</h2>
        <div class="celestial-grid">
          <div class="celestial-card sun">
            <div class="celestial-art"><img src="assets/planets/Sol.webp" alt="Du, the yellow sun" loading="lazy"></div>
            <h4>Du</h4>
            <span class="celestial-tag">Yellow Sun</span>
            <p>The radiant heart of the system, source of warmth and life, revered alongside the gods of light and growth.</p>
          </div>
          <div class="celestial-card planet-niri">
            <div class="celestial-art"><img src="assets/planets/Niri.webp" alt="Niri, inner rocky planet" loading="lazy"></div>
            <h4>Niri</h4>
            <span class="celestial-tag">1st Planet &bull; Inner Rocky World</span>
            <p>A small, cratered world orbiting close to Du—so diminutive that it is scarcely noticed in Athendria's night sky.</p>
          </div>
          <div class="celestial-card planet-athendria">
            <div class="celestial-art"><img src="assets/planets/Athendria.webp" alt="Athendria" loading="lazy"></div>
            <h4>Athendria</h4>
            <span class="celestial-tag">2nd Planet &bull; The Realm</span>
            <p>A thriving world of oceans and three great continents situated in the sweet spot for life, orbited by two moons: blue Onia (44-day cycle) and dim orange Marius.</p>
          </div>
          <div class="celestial-card giant-yoria">
            <div class="celestial-art"><img src="assets/planets/Yoria.webp" alt="Yoria, purple gas giant" loading="lazy"></div>
            <h4>Yoria</h4>
            <span class="celestial-tag">3rd Planet &bull; Purple Gas Giant</span>
            <p>Visible half the year and looming larger than Onia at peak periapsis—driving fierce tides and storms, and tied to ancient ocean gods and the Blood Queen.</p>
          </div>
          <div class="celestial-card giant-xophus">
            <div class="celestial-art"><img src="assets/planets/Xophus.webp" alt="Xophus, ringed outer planet" loading="lazy"></div>
            <h4>Xophus</h4>
            <span class="celestial-tag">4th Planet &bull; Ringed Outer Giant</span>
            <p>A distant, banded gas giant encircled by pale-green rings, drifting so far from Du that it resembles only a faint star to the naked eye.</p>
          </div>
        </div>
        <p>In this D&amp;D-inspired fantasy setting, Athendria is but one planet in a sea of stars, situated in the sweet spot for life between the yellow sun <strong>Du</strong> and the third planet from its light, <strong>Yoria</strong>. Distant <strong>Xophus</strong> resembles only a faint star to the naked eye, and diminutive <strong>Niri</strong> is scarcely noticed in the night sky.</p>
        <p>The galaxy has been spinning long before sentient life came to dwell upon Athendria, and since then the world has flourished through waxing and waning civilizations, technologies, eras, and cultures. Currently, the calendar year stands in the Post-Cataclysm era (1095–1150 PC), a dramatic age of exploration, resurgent ancient powers, and legendary heroes.</p>
        <div class="continent-blurb-grid">
          <a class="continent-blurb kamuin" href="kamuin.html">
            <h4>Kamuin <small>The East</small></h4>
            <p>Well-explored, temperate, and civilized—filled with kingdoms, imperial cities, and iconic starting grounds from Lutetia to Grozmirlun.</p>
          </a>
          <a class="continent-blurb ebrea" href="ebrea.html">
            <h4>Ebrea <small>The West</small></h4>
            <p>Wild and largely untamed—dense rainforests, bubbling magma at Godsgate Mountain, frozen tundras, blistering deserts, and scattered bastions.</p>
          </a>
          <a class="continent-blurb ikesh" href="ikesh.html">
            <h4>Ikesh <small>The South</small></h4>
            <p>A dark, stormy southern continent dominated by rival powers including the expansionist drow Reznor Dominion, Drakelords, and Magipalities.</p>
          </a>
        </div>
        <p style="margin-bottom:0;">Beyond the Big Three Continents lie countless islands, archipelagos, and hidden realms—from the subzero ice caps and the crushing depths of the Vanjan Sea to the towering pines of the Killifyn Wilds and the deep mines of Grozmirlun.</p>
      </section>

      <section class="content-card">
        <div class="calendar-header">
          <div>
            <h2 id="velkian-calendar" style="margin-top:0;margin-bottom:4px;">The Velkian Calendar &amp; Seasons</h2>
            <p class="chapter-subtitle" style="margin:0;">11 Months &middot; 28 Days Each &middot; 308 Days per Year &middot; 7 Lunar Cycles of Onia (44 Days)</p>
          </div>
          <div class="season-tabs" role="tablist" aria-label="Filter calendar by season">
            <button type="button" class="season-tab active" data-season-filter="all">All Year (11)</button>
            <button type="button" class="season-tab season-winter" data-season-filter="winter">Winter</button>
            <button type="button" class="season-tab season-spring" data-season-filter="spring">Spring</button>
            <button type="button" class="season-tab season-summer" data-season-filter="summer">Summer</button>
            <button type="button" class="season-tab season-autumn" data-season-filter="autumn">Autumn</button>
          </div>
        </div>
        <div class="calendar-legend">
          <div class="calendar-legend-group">
            <strong>Days of the Week:</strong>
            <span>Iosday &middot; Reusday &middot; Korday &middot; Baharday &middot; Dynosday &middot; Hierosday &middot; Rainasday</span>
          </div>
          <div class="calendar-legend-group">
            <span class="moon-legend-item"><span class="moon-dot onia"></span><strong>Onia</strong> (Blue &middot; 44-day cycle, 7/yr)</span>
            <span class="moon-legend-item"><span class="moon-dot marius"></span><strong>Marius</strong> (Orange &middot; 28-day cycle, 11/yr)</span>
            <span class="moon-legend-hint">Click any month card to expand all 28 days &amp; lunar phases</span>
          </div>
        </div>
        <div class="calendar-grid" id="velkianCalendarGrid">
          {''.join(month_cards)}
        </div>
      </section>

      <section class="content-card">
        <h2 id="festivals">The Four Seasonal Festivals</h2>
        <p class="chapter-subtitle">Four grand celebrations anchor the turning of the Velkian year across Athendria.</p>
        <div class="festival-grid">
          <article class="festival-card season-spring" id="festival-growth">
            <div class="festival-head">
              <span class="festival-monogram" aria-hidden="true">03</span>
              <div>
                <h3>Festival of Growth</h3>
                <span class="festival-meta">Month 03: Durak &bull; Spring &bull; Warm, Rain</span>
              </div>
            </div>
            <p>As the snow and ice begin to melt, celebrants spend the mornings working hard to plant and till the earth. Evenings are spent wearing lavish colors, decorating, and creating flamboyant costumes. Each partier attempts to draw attention to their own appearance, and casks of wine and ale—aged through the winter—are opened as hedonism reigns supreme.</p>
          </article>
          <article class="festival-card season-summer" id="festival-warmth">
            <div class="festival-head">
              <span class="festival-monogram" aria-hidden="true">06</span>
              <div>
                <h3>Festival of Warmth</h3>
                <span class="festival-meta">Month 06: Silvara &bull; Summer &bull; Hot, Dry</span>
              </div>
            </div>
            <p>To evade the summer heat, most activities focus on the outdoors and water-related competitions. Across the continent, participants gather at rivers, lakes, and coasts for spirited contests of endurance, dexterity, and strength—including swimming races, log rolling, and basket weaving—while devouring early crops and summer harvests.</p>
          </article>
          <article class="festival-card season-autumn" id="festival-harvest">
            <div class="festival-head">
              <span class="festival-monogram" aria-hidden="true">09</span>
              <div>
                <h3>Festival of Harvest</h3>
                <span class="festival-meta">Month 09: Navar &bull; Autumn &bull; Cool, Rain</span>
              </div>
            </div>
            <p>A celebration of the coming of fall and the end of the warm months. This week of festivities is marked by autumnal decorations, bountiful feasting, and traveling troupes of circus performers who visit numerous cities and rural towns sharing their curiosities. In larger cities, whole districts are cordoned off as grand fairgrounds where anyone may partake.</p>
          </article>
          <article class="festival-card season-winter" id="festival-night">
            <div class="festival-head">
              <span class="festival-monogram" aria-hidden="true">11</span>
              <div>
                <h3>Festival of Night</h3>
                <span class="festival-meta">Month 11: Eben &bull; Winter &bull; Cold, Snow</span>
              </div>
            </div>
            <p>An acknowledgement of the closing of the year and the longest nights of the season. Each sunset marks the start of celebrations as people contribute bright lights—magical or mundane—to illuminate the long darkness. Regional feasts tap brimming food stores before winter settles in, paired with traditions of gift giving and charity for those less fortunate.</p>
          </article>
        </div>
      </section>
    """

    extra_scripts = '<script src="assets/featured-pages.js"></script>\n'
    out = render_page("index.html", "Home", body_html, toc, extra_scripts=extra_scripts)
    (OUT_DIR / "index.html").write_text(out, encoding="utf-8")


def auto_link_character_mentions(characters: list, villains: list = None):
    """
    Hyperlink character AND villain mentions across non-frozen root pages and wiki subpages.
    Characters link to characters/<slug>.html; villains link to villains/<slug>.html.
    """
    villains = villains or []
    combined = [(ch, "characters") for ch in characters] + [(v, "villains") for v in villains]
    if not combined:
        return 0

    def build_matcher(page_key: str):
        pairs = []
        for ch, folder in combined:
            slug = ch["slug"]
            aliases = list(ch.get("aliases", [ch["name"]]))
            scoped = ch.get("scopedAliases") or {}
            if page_key in scoped:
                aliases.extend(scoped[page_key])
            for alias in aliases:
                pairs.append((alias, folder, slug, ch["name"]))
        pairs.sort(key=lambda x: len(x[0]), reverse=True)
        a2i = {a.lower(): (folder, slug, full_name) for a, folder, slug, full_name in pairs}
        pat = re.compile(r"\b(" + "|".join(re.escape(a) for a, _, _, _ in pairs) + r")\b")
        return pat, a2i

    skip_tags = {"a", "script", "style", "code", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "title"}

    def process_file(html_path: Path, root_prefix: str, page_key: str, own_key: str = ""):
        pattern, alias_to_info = build_matcher(page_key)
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            return 0

        for old_a in main_el.find_all("a", class_="char-link"):
            if not ({"item-link", "god-link"} & set(old_a.get("class") or [])):
                old_a.unwrap()

        links_added = 0
        text_nodes = [
            node for node in main_el.descendants
            if isinstance(node, NavigableString) and str(node).strip()
        ]

        for node in text_nodes:
            blocked = False
            for parent in node.parents:
                if not isinstance(parent, Tag):
                    continue
                if parent.name in skip_tags:
                    blocked = True
                    break
                p_classes = set(parent.get("class") or [])
                if p_classes & {"breadcrumb", "infobox-header", "page-hero", "carousel-caption", "char-grid", "quick-grid"}:
                    blocked = True
                    break
            if blocked:
                continue

            raw_str = str(node)
            if not pattern.search(raw_str):
                continue

            parts = []
            last_end = 0
            changed = False
            for m in pattern.finditer(raw_str):
                matched_text = m.group(0)
                folder, slug, full_name = alias_to_info[matched_text.lower()]
                if f"{folder}/{slug}" == own_key:
                    continue
                # Context-aware proper-noun guard for ambiguous single-word character aliases
                if matched_text == "Sable":
                    ctx_window = (node.parent.get_text(" ", strip=True) if node.parent else raw_str)
                    if not (
                        page_key == "capable_crew_summary.html"
                        or page_key.startswith(("villains/", "items/"))
                        or re.search(r"\b(Dissident|le Rogue|le Rouge|Magi Occularis|Zeano|Luther|Janos|Notrick|Knotrick|Spinel|Nameless|Abdiel|Gowron|shadow blades)\b", ctx_window, re.I)
                    ):
                        continue
                if m.start() > last_end:
                    parts.append(NavigableString(raw_str[last_end:m.start()]))
                a_tag = soup.new_tag(
                    "a",
                    href=f"{root_prefix}{folder}/{slug}.html",
                    attrs={"class": "char-link", "title": f"View {full_name} wiki"},
                )
                a_tag.string = matched_text
                parts.append(a_tag)
                last_end = m.end()
                changed = True
                links_added += 1

            if changed:
                if last_end < len(raw_str):
                    parts.append(NavigableString(raw_str[last_end:]))
                first = parts[0]
                node.replace_with(first)
                cur = first
                for p in parts[1:]:
                    cur.insert_after(p)
                    cur = p

        if links_added:
            html_path.write_text(str(soup), encoding="utf-8")
        return links_added

    total_links = 0
    skip_root = FROZEN_FILES | {"search.html", "key_characters.html", "villains.html", "gods_of_athendria.html", "races_of_athendria.html", "magic_items.html", "geography.html", "lore.html", "campaigns.html"}
    for html_path in sorted(OUT_DIR.glob("*.html")):
        if html_path.name in skip_root:
            continue
        total_links += process_file(html_path, "", page_key=html_path.name)

    for char_path in sorted(CHARACTERS_DIR.glob("*.html")):
        if char_path.name.startswith("_template"):
            continue
        total_links += process_file(char_path, "../", page_key=f"characters/{char_path.name}", own_key=f"characters/{char_path.stem}")

    for v_path in sorted(VILLAINS_DIR.glob("*.html")):
        total_links += process_file(v_path, "../", page_key=f"villains/{v_path.name}", own_key=f"villains/{v_path.stem}")

    for sub_dir in (GODS_DIR, RACES_DIR, ITEMS_DIR):
        if sub_dir.exists():
            for sub_path in sorted(sub_dir.glob("*.html")):
                total_links += process_file(sub_path, "../", page_key=f"{sub_dir.name}/{sub_path.name}")

    return total_links


def auto_link_item_mentions(items: list):
    """Hyperlink magic item mentions across non-frozen root pages and wiki subpages."""
    if not items:
        return 0

    pairs = []
    for it in items:
        slug = it["slug"]
        for alias in it.get("aliases", [it["name"]]):
            if len(alias.strip()) >= 4:
                pairs.append((alias.strip(), slug, it["name"]))
    pairs.sort(key=lambda x: len(x[0]), reverse=True)
    if not pairs:
        return 0

    alias_to_info = {a.lower(): (slug, full_name) for a, slug, full_name in pairs}
    pattern = re.compile(r"\b(" + "|".join(re.escape(a) for a, _, _ in pairs) + r")\b", flags=re.I)
    skip_tags = {"a", "script", "style", "code", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "title"}

    def process_file(html_path: Path, href_prefix: str, own_slug: str = ""):
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            return 0

        for old_a in main_el.find_all("a", class_="item-link"):
            old_a.unwrap()

        links_added = 0
        text_nodes = [
            node for node in main_el.descendants
            if isinstance(node, NavigableString) and str(node).strip()
        ]
        for node in text_nodes:
            blocked = False
            for parent in node.parents:
                if not isinstance(parent, Tag):
                    continue
                if parent.name in skip_tags:
                    blocked = True
                    break
                p_classes = set(parent.get("class") or [])
                if p_classes & {"breadcrumb", "infobox-header", "page-hero", "carousel-caption", "char-grid", "quick-grid"}:
                    blocked = True
                    break
            if blocked:
                continue

            raw_str = str(node)
            if not pattern.search(raw_str):
                continue

            parts = []
            last_end = 0
            changed = False
            for m in pattern.finditer(raw_str):
                matched_text = m.group(0)
                slug, full_name = alias_to_info[matched_text.lower()]
                if slug == own_slug:
                    continue
                # Proper-noun & context-aware guard for single-word common English nouns (e.g. "Ambition")
                if " " not in matched_text and matched_text[0].islower():
                    continue
                if slug == "ambition":
                    if not matched_text[0].isupper():
                        continue
                    ctx_window = (node.parent.get_text(" ", strip=True) if node.parent else raw_str)
                    is_quoted = (
                        (m.start() > 0 and raw_str[m.start() - 1] in ('"', "'", "\u201c", "\u2018"))
                        or (m.end() < len(raw_str) and raw_str[m.end()] in ('"', "'", "\u201d", "\u2019"))
                    )
                    has_item_ctx = bool(re.search(
                        r"\b(sword|blade|greatsword|longsword|weapon|wield|attune|gift|gifts|patron|Kaz|Kazbiel|Blue Duke|flame|legendary|relic|magic item|sheath|unsheath)\b",
                        ctx_window,
                        re.I,
                    ))
                    if not (is_quoted or has_item_ctx):
                        continue
                if m.start() > last_end:
                    parts.append(NavigableString(raw_str[last_end:m.start()]))
                a_tag = soup.new_tag(
                    "a",
                    href=f"{href_prefix}{slug}.html",
                    attrs={"class": "char-link item-link", "title": f"View {full_name} magic item wiki"},
                )
                a_tag.string = matched_text
                parts.append(a_tag)
                last_end = m.end()
                changed = True
                links_added += 1

            if changed:
                if last_end < len(raw_str):
                    parts.append(NavigableString(raw_str[last_end:]))
                first = parts[0]
                node.replace_with(first)
                cur = first
                for p in parts[1:]:
                    cur.insert_after(p)
                    cur = p

        if links_added:
            html_path.write_text(str(soup), encoding="utf-8")
        return links_added

    total_links = 0
    skip_root = FROZEN_FILES | {"search.html", "key_characters.html", "villains.html", "gods_of_athendria.html", "races_of_athendria.html", "magic_items.html", "geography.html", "lore.html", "campaigns.html"}
    for html_path in sorted(OUT_DIR.glob("*.html")):
        if html_path.name in skip_root:
            continue
        total_links += process_file(html_path, "items/")

    for sub_dir in (CHARACTERS_DIR, VILLAINS_DIR, GODS_DIR, RACES_DIR):
        if sub_dir.exists():
            for sub_path in sorted(sub_dir.glob("*.html")):
                if sub_path.name.startswith("_template"):
                    continue
                total_links += process_file(sub_path, "../items/")

    for item_path in sorted(ITEMS_DIR.glob("*.html")):
        total_links += process_file(item_path, "", own_slug=item_path.stem)

    return total_links


def rebuild_search_index():
    """Index all HTML pages across root, characters/, villains/, gods/, races/, and items/."""
    entries = []
    all_pages = [(p, p.name) for p in sorted(OUT_DIR.glob("*.html"))]
    for folder, prefix in ((CHARACTERS_DIR, "characters"), (VILLAINS_DIR, "villains"), (GODS_DIR, "gods"), (RACES_DIR, "races"), (ITEMS_DIR, "items")):
        if folder.exists():
            for p in sorted(folder.glob("*.html")):
                if not p.name.startswith("_template"):
                    all_pages.append((p, f"{prefix}/{p.name}"))

    sub_labels = {
        "characters/": "Key Characters",
        "villains/": "Villains",
        "gods/": "Gods & Deities",
        "races/": "Races & Ancestries",
        "items/": "Magic Items",
    }

    for html_path, rel_page in all_pages:
        if rel_page in ("search.html", "geography.html", "lore.html", "campaigns.html", "key_characters.html", "villains.html", "gods_of_athendria.html", "races_of_athendria.html", "magic_items.html"):
            continue
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            continue

        matched_prefix = next((k for k in sub_labels if rel_page.startswith(k)), None)
        if matched_prefix:
            h1 = main_el.find("h1")
            title = clean_whitespace(h1.get_text(" ")) if h1 else html_path.stem.title()
            article_el = main_el.find("div", class_="wiki-article") or main_el
            entries.append({
                "page": rel_page,
                "pageTitle": sub_labels[matched_prefix],
                "title": title,
                "anchor": "overview",
                "content": clean_whitespace(article_el.get_text(" ", strip=True))[:3000],
            })
            continue

        page_title = PAGE_TITLES.get(rel_page, rel_page.replace(".html", "").replace("_", " ").title())
        cards = main_el.find_all(class_="entry-card")
        if cards:
            overview = main_el.find(id="continent-overview")
            if overview:
                ov_text = clean_whitespace(overview.get_text(" ", strip=True))
                if ov_text:
                    entries.append({
                        "page": rel_page,
                        "pageTitle": page_title,
                        "title": f"{page_title} Overview",
                        "anchor": overview.get("id", ""),
                        "content": ov_text[:3000],
                    })
            for card in cards:
                h = card.find(["h2", "h3"])
                if not h:
                    continue
                entries.append({
                    "page": rel_page,
                    "pageTitle": page_title,
                    "title": clean_whitespace(h.get_text(" ", strip=True)),
                    "anchor": h.get("id", ""),
                    "content": clean_whitespace(card.get_text(" ", strip=True))[:3000],
                })
        else:
            headings = main_el.find_all(["h1", "h2", "h3"])
            for h in headings:
                if h.find_parent(class_="page-hero") or h.find_parent(class_="quick-grid"):
                    continue
                htext = clean_whitespace(h.get_text(" ", strip=True))
                if not htext:
                    continue
                hid = h.get("id", "") or (h.parent.get("id", "") if h.parent else "")
                chunk_parts = []
                sib = h.find_next_sibling()
                while sib and not (isinstance(sib, Tag) and sib.name in ("h1", "h2", "h3")):
                    if isinstance(sib, Tag):
                        chunk_parts.append(sib.get_text(" ", strip=True))
                    sib = sib.find_next_sibling()
                entries.append({
                    "page": rel_page,
                    "pageTitle": page_title,
                    "title": htext,
                    "anchor": hid,
                    "content": clean_whitespace(" ".join(chunk_parts))[:3000],
                })

    js_path = OUT_DIR / "assets" / "search-index.js"
    payload = json.dumps(entries, ensure_ascii=False)
    js_path.write_text(f"window.ATHENDRIA_SEARCH_INDEX = {payload};\n", encoding="utf-8")
    return len(entries)


def ensure_artwork_folders(characters, gods, races, items):
    for sub in ("Characters", "Gods", "Races", "Items"):
        (IMAGES_DIR / sub).mkdir(parents=True, exist_ok=True)
    # Create per-character drop-in folders for PCs so the user can drop images right in
    for ch in characters:
        (IMAGES_DIR / "Characters" / ch["slug"]).mkdir(parents=True, exist_ok=True)


def clean_foundry_markup(raw_html: str) -> str:
    """Strip FoundryVTT @UUID[...] / &Reference[...] / [[/...]] inline tags and fix internal worlds/ img paths."""
    text = raw_html or ""
    text = re.sub(r"@UUID\[[^\]]+\]\{([^}]+)\}", r"\1", text)
    text = re.sub(r"@UUID\[[^\]]+\]", "", text)
    text = re.sub(r"&Reference\[[^\]]+\]\{([^}]+)\}", r"\1", text)
    text = re.sub(r"\[\[/[^\]]+\]\]", "", text)
    text = text.replace(
        "worlds/adventures-in-athendria/Art/Worldbuilding/Points%20of%20Interest/Isle%20of%20Mists.png",
        "Images/Locales/nangshi-monastery/Isle of Mists.webp",
    )
    text = text.replace(
        "worlds/adventures-in-athendria/Art/Worldbuilding/Points%20of%20Interest/Nangshi%20Monastery.png",
        "Images/Locales/nangshi-monastery/Nangshi_Monastery.webp",
    )
    text = re.sub(r'<img[^>]+src=["\']worlds/[^"\']+["\'][^>]*>', "", text, flags=re.I)
    return text


def build_ven_menagium_page():
    """Build ven_menagium_summary.html from Orator's Notes (Prologue) and Gro'huitzi's Journal."""
    foundry_dir = SOURCES_DIR / "foundry"
    orator_files = sorted(foundry_dir.glob("fvtt-JournalEntry-orator-content-*.json"))
    gro_files = sorted(foundry_dir.glob("fvtt-JournalEntry-gro*journal-*.json"))
    if not orator_files and not gro_files:
        return

    toc = []
    sections_html = []
    used_ids = set()

    # Part 1: Prologue & Orator's Notes
    if orator_files:
        orator = json.loads(orator_files[0].read_text(encoding="utf-8", errors="replace"))
        orator_pages = sorted(orator.get("pages", []), key=lambda x: x.get("sort", 0))
        pro_blocks = []
        for pg in orator_pages:
            raw = clean_foundry_markup(pg.get("text", {}).get("content", ""))
            if not clean_whitespace(BeautifulSoup(raw, "html.parser").get_text(" ")):
                continue
            pg_title = pg.get("name", "Prologue")
            pg_id = unique_id(slugify(pg_title), used_ids)
            toc.append((pg_id, pg_title, False))
            pro_blocks.append(f'<section id="{pg_id}" class="content-card"><h2>{html.escape(pg_title)}</h2>{raw}</section>')
        sections_html.extend(pro_blocks)

    # Part 2: Events as Recorded by Gro'huitzi
    if gro_files:
        gro = json.loads(gro_files[0].read_text(encoding="utf-8", errors="replace"))
        gro_pages = sorted(gro.get("pages", []), key=lambda x: x.get("sort", 0))
        date_pat = re.compile(
            r"^\s*(\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:nimbus|mistro|durak|isoldre|ahwa|silvara|sevana|sirius|nevar|nanook|eben)\b.*)",
            re.I,
        )
        gro_id = unique_id("events-recorded-by-grohuitzi", used_ids)
        toc.append((gro_id, "Events as Recorded by Gro'huitzi", False))
        entries_html = []
        for pg in gro_pages:
            raw = clean_foundry_markup(pg.get("text", {}).get("content", ""))
            soup = BeautifulSoup(raw, "html.parser")
            current_bullets = []

            def flush_bullets():
                nonlocal current_bullets
                if current_bullets:
                    entries_html.append("<ul>" + "".join(f"<li>{b}</li>" for b in current_bullets) + "</ul>")
                    current_bullets = []

            for el in soup.find_all(["p", "h1", "h2", "h3", "h4", "ul", "ol"]):
                if el.find_parent(["ul", "ol"]):
                    continue
                if el.name in ("ul", "ol"):
                    flush_bullets()
                    entries_html.append(str(el))
                    continue
                txt = clean_whitespace(el.get_text(" ", strip=True))
                if not txt:
                    continue
                if date_pat.match(txt) and len(txt) < 90:
                    flush_bullets()
                    hid = unique_id(slugify(txt), used_ids)
                    toc.append((hid, txt.title(), True))
                    entries_html.append(f'<h3 id="{hid}">{html.escape(txt.title())}</h3>')
                else:
                    current_bullets.append(el.decode_contents())
            flush_bullets()

        sections_html.append(f"""
          <section id="{gro_id}" class="content-card">
            <h2>Events as Recorded by Gro'huitzi</h2>
            <p class="chapter-subtitle">Firsthand campaign log recorded by Gro'huitzi beginning in 1150 PC.</p>
            {''.join(entries_html)}
          </section>
        """)

    hero = """
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="campaigns.html">Campaigns</a>
        <span aria-hidden="true">/</span>
        <span>The Adventure of Ven Menagium</span>
      </nav>
      <section class="page-hero">
        <div class="page-kicker">Campaign Chronicle &bull; 1150 PC</div>
        <h1>The Adventure of Ven Menagium</h1>
        <p class="page-subtitle">Opening with the Orator's Prologue and the Trial of Octavian, followed by the firsthand chronicle of events recorded in Gro'huitzi's Journal.</p>
      </section>
    """

    out = render_page("ven_menagium_summary.html", "The Adventure of Ven Menagium", hero + "\n".join(sections_html), toc, body_class="theme-campaign")
    (OUT_DIR / "ven_menagium_summary.html").write_text(out, encoding="utf-8")


def build_greymoore_journal_pages():
    """Generate full-text verbatim player journal archive pages for Ser Primus and Zephyr Cy."""
    archive_dir = OUT_DIR / "sources" / "greymoore_archive"
    if not archive_dir.exists():
        return

    date_pat = re.compile(
        r"^(?:\d{1,2}(?:st|nd|rd|th)\s+(?:of\s+)?[A-Za-z]+|\d{1,2}(?:st|nd|rd|th),\s*Part\s*\d+|"
        r"Year:\s*\d+|Day\s+\d+|Session\s+\d+|Graymoore|Greymoore|Leafside|Drakkengrad|Lysanor|"
        r"Slateway|Bhulgraz|Aeracrest|Stjarnaheim|Avernus|Olmothia|Nyumbani|Kellanora|Shelthalas)",
        re.I,
    )

    specs = [
        (
            "sers_journal.html",
            "Ser's Journals.txt",
            "Ser Primus's Campaign Journal",
            "Player-Authored Verbatim Archive &bull; The Greymoore Gang",
            "First-person campaign journal written from Ser Primus's perspective across the Greymoore Gang campaign. Preserved verbatim from the Greymoore Gang Campaign Archive.",
            "characters/ser.html",
            "Ser Primus",
        ),
        (
            "zephyrs_journal.html",
            "Zephyr's Journals.txt",
            "Zephyr Cy's Campaign Journal",
            "Player-Authored Verbatim Archive &bull; The Greymoore Gang",
            "First-person campaign journal written from Zephyr Cy's perspective across the Greymoore Gang campaign. Preserved verbatim from the Greymoore Gang Campaign Archive.",
            "characters/zephyr.html",
            "Zephyr Cy",
        ),
    ]

    for out_name, src_name, title, kicker, subtitle, char_href, char_name in specs:
        src_path = archive_dir / src_name
        if not src_path.exists():
            continue
        raw = src_path.read_text(encoding="utf-8").strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]

        used_ids = set()
        toc = []
        blocks = []
        current_group = []
        current_title = "Opening Entries"
        current_id = unique_id("opening-entries", used_ids)

        def flush_group():
            nonlocal current_group
            if current_group:
                toc.append((current_id, current_title, False))
                blocks.append(
                    f'<section id="{current_id}" class="content-card">'
                    f'<h2>{html.escape(current_title)}</h2>'
                    + "".join(current_group)
                    + "</section>"
                )
                current_group = []

        for p in paras:
            if len(p) <= 75 and date_pat.match(p) and not p.endswith("."):
                flush_group()
                current_title = p
                current_id = unique_id(slugify(p), used_ids)
            else:
                lines_html = "<br>".join(html.escape(ln) for ln in p.splitlines())
                current_group.append(f"<p>{lines_html}</p>")
        flush_group()

        # Keep TOC compact if there are many entries (cap at ~60 top entries or keep all h2s)
        hero = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="campaigns.html">Campaigns</a>
        <span aria-hidden="true">/</span>
        <a href="greymoore_gang_summary.html">The Greymoore Gang</a>
        <span aria-hidden="true">/</span>
        <span>{html.escape(title)}</span>
      </nav>
      <section class="page-hero">
        <div class="page-kicker">{kicker}</div>
        <h1>{html.escape(title)}</h1>
        <p class="page-subtitle">{html.escape(subtitle)}</p>
        <p><a href="{char_href}">&larr; Back to {html.escape(char_name)}'s Character Page</a> &middot; <a href="greymoore_gang_summary.html">The Greymoore Gang Chronicle</a></p>
      </section>
    """
        out_html = render_page(out_name, title, hero + "\n".join(blocks), toc)
        (OUT_DIR / out_name).write_text(out_html, encoding="utf-8")


def build_interactive_continent_maps():
    """Build assets/map-data.js from FoundryVTT Scene JSONs and upgrade continent map cards."""
    maps_dir = OUT_DIR / "sources" / "foundry_maps"
    foundry_dir = OUT_DIR / "sources" / "foundry"
    if not maps_dir.exists():
        return 0

    # Load Foundry JournalEntry pages for pin names & excerpts
    pages_by_id = {}
    if foundry_dir.exists():
        for jf in foundry_dir.glob("fvtt-JournalEntry-*.json"):
            try:
                d = json.loads(jf.read_text(encoding="utf-8"))
            except Exception:
                continue
            for pg in d.get("pages", []):
                pid = pg.get("_id")
                if not pid:
                    continue
                raw_html = (pg.get("text") or {}).get("content") or ""
                plain = clean_whitespace(BeautifulSoup(raw_html, "html.parser").get_text(" ", strip=True))
                if len(plain) > 260:
                    plain = plain[:257].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
                pages_by_id[pid] = {"name": (pg.get("name") or "").strip(), "excerpt": plain}

    def norm_key(s: str) -> str:
        s = re.sub(r"^the\s+", "", (s or "").strip().lower())
        return re.sub(r"[^a-z0-9]+", "", s)

    # Smart aliases for slightly differing Foundry pin names vs HTML section IDs
    PIN_ALIASES = {
        "ikesh": {
            "greatalder": "section-Alder-Conclave",
            "burstpotvalley": "section-Burstpot",
            "mistweald": "section-Mist-Wilds",
            "olmothianwoods": "section-Olmoth-Woods",
            "twilightarchipelago": "section-Twilight-Archipelligo",
            "buhlgraz": "section-Bhulgraz",
            "greymoore": "section-Graymoore",
            "kellenora": "section-Kellanora",
        },
        "kamuin": {
            "moduli": "section-modouli",
            "allfathersback": "section-allfathers-back",
            "annamsspine": "section-allfathers-back",
            "annamsspinemountains": "section-allfathers-back",
            "attawichloch": "section-attiwich-loch",
            "stillwoodarboretum": "section-stillwood",
            "ruinsofthaumdural": "section-ruins-of-thamdural",
            "ruinsofthamdural": "section-ruins-of-thamdural",
            "citadelof1000pearls": "section-the-citadel-of-1000-pearls",
            "balmereplateau": "section-the-balmere-plateau",
            "basaltsprawl": "section-the-basalt-sprawl",
            "rushingchannel": "section-the-rushing-channel",
        },
        "ebrea": {
            "nullfields": "section-null-plains",
            "godsgatecaldera": "section-godsgate",
            "godsgatemountain": "section-godsgate",
            "iowanasoasis": "section-iouns-oasis",
            "iounsoasis": "section-iouns-oasis",
            "tropicsofarabangan": "section-tropics",
            "arabangancoasts": "section-arabangan-coasts",
            "ventureslanding": "section-ventures-landing",
            "blackstoneobelisk": "section-blackstone",
            "islesgravitaas": "section-isles-gravitaas",
            "islesgravitas": "section-isles-gravitaas",
            "astralarcaneum": "ikesh.html#section-Astral-Arcaneum",
            "nangshimonastery": "extraplanar.html#section-nangshi-monastery",
            "isleofmists": "extraplanar.html#section-nangshi-monastery",
            "highdriftherd": "section-highdrift",
            "sway": "section-sway",
        },
    }

    FACTION_BY_TINT = {
        "ikesh": {
            "#d46868": "Drakelords Domain",
            "#75d0db": "The Magipalities",
            "#bababa": "The Reznor Dominion",
            "#e8b13b": "Independent",
            "#8cc97f": "Olmothia",
            "#96d687": "Olmothia",
            "#5aa65a": "Olmothia",
        },
        "kamuin": {
            "#a671ad": "Empire of Birunduul",
            "#91da8b": "Elven Court of Uthor",
            "#e4793f": "Dwarven Kingdom of Groz",
            "#d2bc2d": "Independent",
            "#dabf8c": "Landmark / Ruins",
        },
        "ebrea": {},
    }

    LEGEND_SPECS = {
        "ikesh": [
            {"label": "Drakelords Domain", "color": "#d46868"},
            {"label": "The Magipalities", "color": "#75d0db"},
            {"label": "The Reznor Dominion", "color": "#bababa"},
            {"label": "Olmothia", "color": "#8cc97f"},
            {"label": "Independent", "color": "#e8b13b"},
        ],
        "kamuin": [
            {"label": "Empire of Birunduul", "color": "#a671ad"},
            {"label": "Elven Court of Uthor", "color": "#91da8b"},
            {"label": "Dwarven Kingdom of Groz", "color": "#e4793f"},
            {"label": "Independent", "color": "#d2bc2d"},
            {"label": "Landmark / Ruins", "color": "#dabf8c"},
        ],
        "ebrea": [
            {"label": "City / Settlement", "color": "#feeb8b"},
            {"label": "Region / Wilds", "color": "#97a85d"},
            {"label": "Volcano / Peak", "color": "#ff6161"},
            {"label": "Temple / Ruin", "color": "#ffccec"},
        ],
    }

    SKIP_LABELS = {
        "0", "90", "120", "180", "240", "270", "360", "450", "480", "540", "600", "600 mi",
        "water", "land", "village/town", "city", "independent", "legend", "key",
        "the shadowed south, known as", "the grand east, known as:",
        "the reznor dominion", "the drakelords domain", "empire of birunduul",
        "elven court of uthor", "dwarven kingdom of groz",
    }

    SPECS = [
        ("ikesh", "ikesh.html", "Ikesh", "fvtt-Scene-map-of-ikesh-7BaVubSuCcGw7Hta.json", "Images/Maps/continents_hd/Ikesh_HD.webp"),
        ("kamuin", "kamuin.html", "Kamuin", "fvtt-Scene-map-of-kamuin-tAuRnFGd75YATuzJ.json", "Images/Maps/continents_hd/Kamuin_HD.webp"),
        ("ebrea", "ebrea.html", "Ebrea", "fvtt-Scene-map-of-ebrea-(detailed)-zirHWY5z7vbPHoNz.json", "Images/Maps/continents_hd/Ebrea_HD.webp"),
    ]

    all_maps = {}
    total_pins = 0

    for key, html_fn, title, scene_fn, img_rel in SPECS:
        scene_path = maps_dir / scene_fn
        html_path = OUT_DIR / html_fn
        if not scene_path.exists() or not html_path.exists():
            continue

        scene = json.loads(scene_path.read_text(encoding="utf-8"))
        html_txt = html_path.read_text(encoding="utf-8")
        soup = BeautifulSoup(html_txt, "html.parser")

        # Build section ID lookup + local excerpts from the wiki page itself
        sec_map = {}
        sec_excerpts = {}
        for h in soup.find_all(["h2", "h3"], id=True):
            sid = h["id"]
            if sid.startswith("section-"):
                sec_map[norm_key(sid[len("section-"):])] = sid
                card = h.find_parent("li", class_="entry-card")
                if card:
                    p_el = card.find("p")
                    if p_el:
                        ex = clean_whitespace(p_el.get_text(" ", strip=True))
                        if len(ex) > 260:
                            ex = ex[:257].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
                        sec_excerpts[sid] = ex

        # Extract pins
        pins = []
        tint_map = FACTION_BY_TINT.get(key, {})
        alias_map = PIN_ALIASES.get(key, {})
        for n in scene.get("notes", []):
            pg = pages_by_id.get(n.get("pageId") or "")
            name = (n.get("text") or "").strip() or (pg["name"] if pg else "")
            if not name:
                continue
            # Clean deity canon in pin labels just in case
            name = re.sub(r"\bIoun\b", "Iowana", name)
            tex = n.get("texture") or {}
            icon_src = (tex.get("src") or n.get("icon") or "").lower()
            tint = (tex.get("tint") or "#d8a648").lower()
            if not tint.startswith("#"):
                tint = "#d8a648"

            if "star" in icon_src:
                kind = "star"
            elif "caldera" in icon_src or "mountain" in icon_src or "hills" in icon_src:
                kind = "caldera"
            elif "pyramid" in icon_src or "pagoda" in icon_src or "tower" in icon_src:
                kind = "pyramid"
            elif "skull" in icon_src or "tusks" in icon_src:
                kind = "skull"
            elif "chunk" in icon_src or "diamond" in icon_src or "grass" in icon_src or "feather" in icon_src:
                kind = "diamond"
            else:
                kind = "marker"

            nk = norm_key(name)
            target = alias_map.get(nk) or sec_map.get(nk) or ""
            if not target:
                for sk, sv in sec_map.items():
                    if sk and nk and (sk in nk or nk in sk) and abs(len(sk) - len(nk)) <= 5:
                        target = sv
                        break

            faction = tint_map.get(tint, "")
            if key == "ebrea":
                if kind == "caldera":
                    faction = "Volcano / Peak"
                elif kind == "pyramid":
                    faction = "Temple / Ruin"
                elif kind in ("diamond", "skull"):
                    faction = "Region / Wilds"
                else:
                    faction = "City / Settlement"

            excerpt = (pg["excerpt"] if pg and pg.get("excerpt") else "") or sec_excerpts.get(target, "")
            pins.append({
                "name": name,
                "x": round(float(n.get("x", 0)), 1),
                "y": round(float(n.get("y", 0)), 1),
                "color": tint,
                "kind": kind,
                "faction": faction,
                "target": target,
                "excerpt": excerpt,
            })

        w_scene = int(scene.get("width", 4000))
        h_scene = int(scene.get("height", 4000))

        grid = scene.get("grid") or {}
        all_maps[key] = {
            "title": title,
            "image": img_rel,
            "width": w_scene,
            "height": h_scene,
            "gridSize": float(grid.get("size") or 150),
            "gridDistance": float(grid.get("distance") or 60),
            "legend": LEGEND_SPECS.get(key, []),
            "pins": pins,
        }
        total_pins += len(pins)

        # Upgrade <section class="map-card"> in continent HTML
        map_card = soup.find("section", class_="map-card")
        if map_card:
            new_card = BeautifulSoup(
                f'<section class="map-card" id="interactive-map">'
                f'<div data-continent-map="{key}"></div>'
                f'</section>',
                "html.parser",
            ).find("section")
            map_card.replace_with(new_card)

        # Ensure map-data.js and continent-map.js scripts are loaded once
        body = soup.find("body")
        if body:
            for sc_src in ("assets/map-data.js", "assets/continent-map.js"):
                if not soup.find("script", src=sc_src):
                    sc_tag = soup.new_tag("script", src=sc_src)
                    body.append(sc_tag)

        html_path.write_text(str(soup), encoding="utf-8")

    # Write assets/map-data.js
    js_out = "window.ATHENDRIA_MAPS = " + json.dumps(all_maps, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (OUT_DIR / "assets" / "map-data.js").write_text(js_out, encoding="utf-8")
    return total_pins


def build_extraplanar_page():
    """Generate extraplanar.html covering the Elemental Planes, Feywild, Shadowfell, and Empty Realm."""
    fire_slides = []
    seen_fire = set()
    for item in discover_grouped_images("Locales", "plane-of-fire", [], root_prefix=""):
        if item["src"] not in seen_fire:
            fire_slides.append({"src": item["src"], "caption": f"Vista — {item['caption']}"})
            seen_fire.add(item["src"])

    brass_slides = []
    seen_brass = set()
    for item in discover_grouped_images("Locales", "city-of-brass", [], root_prefix=""):
        if item["src"] not in seen_brass:
            brass_slides.append({"src": item["src"], "caption": f"Vista — {item['caption']}"})
            seen_brass.add(item["src"])

    pearl_slides = []
    seen_pearl = set()
    for cat, prefix in (("Locales", "Vista"), ("Maps", "Map")):
        for item in discover_grouped_images(cat, "citadel-of-1000-pearls", [], root_prefix=""):
            if item["src"] not in seen_pearl:
                pearl_slides.append({"src": item["src"], "caption": f"{prefix} — {item['caption']}"})
                seen_pearl.add(item["src"])

    nangshi_slides = []
    seen_nangshi = set()
    for cat, prefix in (("Locales", "Vista"), ("Maps", "Map")):
        for item in discover_grouped_images(cat, "nangshi-monastery", [], root_prefix=""):
            if item["src"] not in seen_nangshi:
                nangshi_slides.append({"src": item["src"], "caption": f"{prefix} — {item['caption']}"})
                seen_nangshi.add(item["src"])

    def plane_gallery(slug: str, label: str) -> str:
        slides = []
        seen = set()
        for item in discover_grouped_images("Planes", slug, [], root_prefix=""):
            if item["src"] not in seen:
                slides.append({"src": item["src"], "caption": f"{label} — {item['caption']}"})
                seen.add(item["src"])
        return (
            f'<div class="locale-carousel">{render_carousel(slides, label)}</div>'
            if slides else ""
        )

    fire_gallery = (
        f'<div class="locale-carousel">{render_carousel(fire_slides, "The Elemental Plane of Fire")}</div>'
        if fire_slides else ""
    )
    brass_gallery = (
        f'<div class="locale-carousel">{render_carousel(brass_slides, "The City of Brass")}</div>'
        if brass_slides else ""
    )
    pearl_gallery = (
        f'<div class="locale-carousel">{render_carousel(pearl_slides, "The Citadel of Ten Thousand Pearls")}</div>'
        if pearl_slides else ""
    )
    water_gallery = plane_gallery("plane-of-water", "The Plane of Water")
    earth_gallery = plane_gallery("plane-of-earth", "The Plane of Earth")
    air_gallery = plane_gallery("plane-of-air", "The Plane of Air")
    feywild_gallery = plane_gallery("feywild", "The Feywild")
    shadowfell_gallery = plane_gallery("shadowfell", "The Shadowfell")
    avernus_slides = [
        {"src": item["src"], "caption": f"Map — {item['caption']}"}
        for item in discover_grouped_images("Maps", "avernus", [], root_prefix="")
    ]
    avernus_gallery = (
        f'<div class="locale-carousel">{render_carousel(avernus_slides, "Avernus")}</div>'
        if avernus_slides else ""
    )
    all_hells_imgs = discover_grouped_images("Planes", "hells", [], root_prefix="")
    minauros_slides = [
        {"src": item["src"], "caption": f"Minauros — {item['caption']}"}
        for item in all_hells_imgs if "stygia" not in item["src"].lower()
    ]
    stygia_slides = [
        {"src": item["src"], "caption": f"Stygia — {item['caption']}"}
        for item in all_hells_imgs if "stygia" in item["src"].lower()
    ]
    hells_gallery = (
        f'<div class="locale-carousel">{render_carousel(minauros_slides, "Minauros & Mammon\'s Archives")}</div>'
        if minauros_slides else ""
    )
    stygia_gallery = (
        f'<div class="locale-carousel">{render_carousel(stygia_slides, "Stygia")}</div>'
        if stygia_slides else ""
    )
    ysgard_gallery = plane_gallery("ysgard", "Ysgard")
    limbo_gallery = plane_gallery("limbo", "Limbo")
    river_styxx_gallery = plane_gallery("river-styxx", "The River Styxx")
    nangshi_gallery = (
        f'<div class="locale-carousel">{render_carousel(nangshi_slides, "Nangshi Monastery")}</div>'
        if nangshi_slides else ""
    )

    toc = [
        ("section-plane-of-fire", "The Plane of Fire", False),
        ("section-city-of-brass", "The City of Brass", True),
        ("section-plane-of-water", "The Plane of Water", False),
        ("section-citadel-of-10000-pearls", "The Citadel of Ten Thousand Pearls", True),
        ("section-plane-of-earth", "The Plane of Earth", False),
        ("section-plane-of-air", "The Plane of Air", False),
        ("section-feywild", "The Feywild", False),
        ("section-shadowfell", "The Shadowfell", False),
        ("section-nine-hells", "The Nine Hells (Baator)", False),
        ("section-avernus", "1. Avernus", True),
        ("section-dis", "2. Dis", True),
        ("section-minauros", "3. Minauros", True),
        ("section-phlegethos", "4. Phlegethos", True),
        ("section-stygia", "5. Stygia", True),
        ("section-malbolge", "6. Malbolge", True),
        ("section-maladomini", "7. Maladomini", True),
        ("section-cania", "8. Cania", True),
        ("section-nessus", "9. Nessus", True),
        ("section-ysgard", "Ysgard", False),
        ("section-limbo", "Limbo", False),
        ("section-astral-sea", "The Astral Sea", False),
        ("section-nangshi-monastery", "Nangshi Monastery", True),
        ("section-river-styxx", "The River Styxx", False),
        ("section-empty-realm", "The Empty Realm", False),
    ]

    body_html = f"""
      <section class="page-hero theme-extraplanar">
        <div class="page-kicker">Beyond the Material Plane</div>
        <h1>Extraplanar Realms</h1>
        <p class="page-subtitle">Elemental planes, mirror dimensions, and demiplanes beyond Athendria—reopened as Emperor Birru's Mass Sealing and the Lapis Arcanum waned.</p>
      </section>

      <section class="content-card">
        <p>Exploration beyond the realm of Athendria leads to alien worlds and alternate dimensions. Birru's meddling in the natural order of the universe during the Mass Sealing has only recently come undone with the waning power of the <em>Lapis Arcanum</em>. With the reopening of portals and other connections between the planes of existence, ancient entities and unexpected encounters await.</p>
      </section>

      <div class="list-controls">
        <input aria-label="Filter extraplanar realms" class="filter-input" data-filter-target="locationList" placeholder="Filter planes and realms…" type="search"/>
      </div>

      <ul class="entry-list" id="locationList">
        <li class="entry-card">
          <h2 id="section-plane-of-fire">The Plane of Fire</h2>
          {fire_gallery}
          <p>A blazing elemental expanse of magma seas, cinder plains, and searing obsidian horizons. Centuries ago, Emperor Birru used the <em>Lapis Arcanum</em> to banish the ancient red dragon Hemdorak the Merciless to the Plane of Fire. When Birru's planar seals finally failed in 1075 PC, a burning portal tore open atop Mount Strohlcairn in the Ruins of Thaumdural—allowing Hemdorak's return and leaving an active rift between Athendria and the elemental realm.</p>
          <hr/>
          <h3 id="section-city-of-brass">The City of Brass</h3>
          {brass_gallery}
          <p>A sprawling, scorching brass metropolis rising above the magma seas of the Elemental Plane of Fire, renowned across the multiverse as a grand planar trade hub. Visited by the Gateholders during the Heroes of Harmstead campaign, the City of Brass also sits near the unstable rift opened by Hemdorak's return—a breach that entrepreneurial devils and planar powers have since sought to exploit.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-plane-of-water">The Plane of Water</h2>
          {water_gallery}
          <p>A boundless oceanic realm of sunlit shallows, crushing abyssal trenches, and endless currents. Ages ago, after Aegir led the aquatic races in an uprising that banished the Aboleths and their Blood Queen to Yoria, the losses were so immense that Aegir and their followers fled Athendria to take refuge within the Plane of Water.</p>
          <p>The plane also harbors perilous islands and sunken strongholds, including the <strong>Isle of Dread</strong>—where the Capable Crew journeyed to recover the legendary dragon-slaying blade Dragonsbane—and the shimmering undersea metropolis of the Citadel of Ten Thousand Pearls.</p>
          <hr/>
          <h3 id="section-citadel-of-10000-pearls">The Citadel of Ten Thousand Pearls</h3>
          {pearl_gallery}
          <p>Located in the heart of the <strong>Great Oswa Reef</strong> within the Plane of Water, this luminous underwater city is home to the Marids, Tritons, and Merfolk united as the <strong>Vapos Coalition</strong>. Aegir directed Galaxea Elsinor to seek out the Citadel when warning her of the impending return of the Aboleths, and the Gateholders traveled here for answers and guidance before the Yorian Invasion.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-plane-of-earth">The Plane of Earth</h2>
          {earth_gallery}
          <p>A vast, subterranean expanse of living stone, glittering gemstone caverns, boulder rivers, and crushing tectonic vaults ruled by the genie nobility of the Dao. Its sprawling network of canyons and tunnels—known as the <strong>Great Dismal Delve</strong>—leads to the illuminated ziggurat metropolis of the <strong>Sevenfold Mazework</strong>, governed by the Grand Council of the noble houses of Chromium, Fermium, Tantalum, and Nobelium, as well as the mushroom-lit outpost of the <strong>Ceaseless Delve</strong>.</p>
          <p>During the Capable Crew campaign, Duchess Spinel dove through a planar junction near Lubdin into the Plane of Earth, reuniting with her banished Dao father <strong>Crayg Iolite</strong> and journeying to the Sevenfold Mazework to heal the ancient zaratan titan Geos—dislodging the stolen <strong>Grand Zirconium</strong> from his gut to save the city and redeem her father. Years later during the Greymoore Gang campaign, the devil Demiurge hired the party to venture past magma bulette pits outside the Ceaseless Delve and win an Iron Jar from the eccentric Dao hermit known as The Collector in his arena.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-plane-of-air">The Plane of Air</h2>
          {air_gallery}
          <p>An endless expanse of open skies, towering thunderheads, drifting cloud-isles, and raging tempest currents. Home to djinn, wind elementals, and sky-borne creatures, its elemental energies are invoked by storm clerics, aeromancers, and airship artificers across Athendria.</p>
          <p>During the Greymoore Gang campaign, the party uncovered a blue, lightning-crackling <strong>Quintessahedron</strong> (the Levitation Core supporting the Isles Gravitaas) deep within an Ascendant vault beneath Aeracrest. Recognizing that it was attuned to the Elemental Plane of Air, Zephyr Cy and Archmage Vexyll identified the Plane of Air as a potential source to recharge the waning artifact.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-feywild">The Feywild</h2>
          {feywild_gallery}
          <p>A vibrant, twilight-drenched mirror of the Material Plane filled with towering purple forests, shifting time, and capricious archfey. Deep within its gargantuan woods sits the <strong>Seelie Court</strong>, ruled by Queen Titania and attended by nobles such as Prince Fenthrir, where Thuzzal once fought in a gladiatorial display and rescued the Queen's giant cricket at Ragnadod's urging.</p>
          <p>The Feywild also sheltered the ancient tabaxi druid Renchax after the Mass Sealing, holds ties to the moon goddess Selûne, and was postulated by Horrister the Wise as one of the planes to which Awyn's missing Tablet was banished.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-shadowfell">The Shadowfell</h2>
          {shadowfell_gallery}
          <p>A bleak, ash-choked reflection of Athendria bathed in perpetual overcast gloom, where melancholy saps the will of travelers and undead legions—including Death Giants, Sorrowsworn, and Skull Lords—roam the wastes outside the ruined city of <strong>Evernight</strong> and its Shadar-Kai enclaves.</p>
          <p>It is the domain of Shar, Goddess of Night and Shadow, whose gargantuan <strong>Obsidian Palace</strong> shifts unpredictably across the desolate horizon. Both Abdiel Lutair (Nameless)—who awakened here stripped of his memories—and the Capable Crew braved the Shadowfell, alongside Clearwater Academy's Shadowfell expert Professor Pergolor.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-nine-hells">The Nine Hells (Baator)</h2>
          <p>A rigid, nine-layered hierarchy of infernal tyranny, soul contracts, and eternal war against the Abyss, ordered from the outermost battlefields down to the seat of ultimate power:</p>
          <ol>
            <li><strong><a href="#section-avernus">Avernus</a></strong> — The First Layer (Blood War battleground)</li>
            <li><strong><a href="#section-dis">Dis</a></strong> — The Second Layer (domain of Zagum)</li>
            <li><strong><a href="#section-minauros">Minauros</a></strong> — The Third Layer (domain of Mammon)</li>
            <li><strong><a href="#section-phlegethos">Phlegethos</a></strong> — The Fourth Layer</li>
            <li><strong><a href="#section-stygia">Stygia</a></strong> — The Fifth Layer (domain of Levistus)</li>
            <li><strong><a href="#section-malbolge">Malbolge</a></strong> — The Sixth Layer</li>
            <li><strong><a href="#section-maladomini">Maladomini</a></strong> — The Seventh Layer</li>
            <li><strong><a href="#section-cania">Cania</a></strong> — The Eighth Layer</li>
            <li><strong><a href="#section-nessus">Nessus</a></strong> — The Ninth Layer (domain of Asmodeus)</li>
          </ol>

          <hr/>
          <h3 id="section-avernus">1. Avernus</h3>
          {avernus_gallery}
          <p>The First Layer of Baator—a scorched, war-torn wasteland serving as the primary front of the Blood War against invading demon hordes. Traversed by the Greymoore Gang during their descent down Vexyll's Pit, Avernus held the ancient mountain temple where angels sealed away the <em>Mighty Servant</em> millennia ago, alongside infernal war machines such as the Spawn Grinder. Following the fall of Zariel and the Blue Duke, Duke Janos Dragonslayer and his forces gained control of the Mighty Servant, propelling them into a commanding position in Avernus and enriching Mammon with the spoils of war.</p>

          <hr/>
          <h3 id="section-dis">2. Dis</h3>
          <p>The Second Layer of Baator, ruled by the archdevil <strong>Zagum</strong>. Both Demiurge and his associate Rain operated out of the ruins of Thaumdural to advance Zagum's interests, later dispatching Rain across Athendria and the outer planes to research the Quintessahedrons.</p>

          <hr/>
          <h3 id="section-minauros">3. Minauros &amp; Mammon's Archives</h3>
          {hells_gallery}
          <p>The Third Layer of Baator, ruled by <strong>Mammon</strong>, Archdevil of Greed, and patrolled by the armies of his general Commander Bael. A stinking bog of burning steam and piercing hail known as the <strong>Great Mire</strong> surrounds the <strong>Sinking City of Minauros</strong>, above which <strong>Jangling Hiter</strong> (the City of Chains) hangs suspended in the clouds while lemures and fallen souls—including Racknar—toil in the labor camps below.</p>
          <p>During the Capable Crew campaign, Duke Janos Dragonslayer planeshifted to Minauros to confront his infernal pact. Striking a deal with the cambion <strong>Jara'din</strong>, Janos infiltrated the tiered pit of <strong>Mammon's Archives</strong> beneath the Halls of Avarice—slipping past wandering Spectators, Minotaurs, and a sleeping Manticore to steal the <em>Stalwart Beacon</em>—before filing 800 pages of infernal bureaucracy to challenge Commander Bael directly in three trials.</p>

          <hr/>
          <h3 id="section-phlegethos">4. Phlegethos</h3>
          <p>The Fourth Layer of Baator. <em>Further details on Phlegethos have not yet been recorded in the archives of Athendria.</em></p>

          <hr/>
          <h3 id="section-stygia">5. Stygia</h3>
          {stygia_gallery}
          <p>The Fifth Layer of Baator—a frozen abyssal ocean of jagged icebergs and crushing glacial storms. Deep within its heart, the archdevil <strong>Levistus</strong> lies entombed inside a colossal glacier of solid ice, ruling through schemes, telepathy, and loyal servants from his frozen prison. Levistus served as the infernal patron of the pit fiend <a class="char-link" href="villains/goht-gumag.html" title="View Goht Du'mag wiki">Goht Dumag</a>.</p>

          <hr/>
          <h3 id="section-malbolge">6. Malbolge</h3>
          <p>The Sixth Layer of Baator. <em>Further details on Malbolge have not yet been recorded in the archives of Athendria.</em></p>

          <hr/>
          <h3 id="section-maladomini">7. Maladomini</h3>
          <p>The Seventh Layer of Baator. <em>Further details on Maladomini have not yet been recorded in the archives of Athendria.</em></p>

          <hr/>
          <h3 id="section-cania">8. Cania</h3>
          <p>The Eighth Layer of Baator. <em>Further details on Cania have not yet been recorded in the archives of Athendria.</em></p>

          <hr/>
          <h3 id="section-nessus">9. Nessus</h3>
          <p>The Ninth and deepest Layer of Baator, the seat of power of <strong>Asmodeus</strong>, supreme archdevil and ruler of the Nine Hells.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-ysgard">Ysgard</h2>
          {ysgard_gallery}
          <p>A tempestuous outer plane of heroic combat, endless rolling grasslands, and drifting continents—known as the <strong>Floating Lands</strong> of earthburgs—suspended above storm-wracked volcanic strata. On the <strong>Glory Fields</strong>, armies of warriors clash daily in exhilarating battle, only to be restored in triumph inside the <strong>Valiant Halls</strong> to feast and celebrate their valor.</p>
          <p>Beneath Ysgard's floating earthburgs lies <strong>Muspelheim</strong>, home to the colossal wrought-iron and lava-fed <strong>Forge of Kordon</strong>, guarded by iron golems and tended by Kordon's fire-giant assistant <strong>Shuloc</strong>. Farther still below the storm clouds winds the fiery, serpent-like chasm of <strong>Nifelheim</strong>, where oceans of boiling lava expose the onyx bones of an ancient celestial being—<strong>Primordial Ossein</strong>, the hardest material in the multiverse. During the Capable Crew campaign, King Knotrick the Brave fought on the Glory Fields, met Kordon at his Forge, braved Nifelheim's salamanders to mine a shard of Primordial Ossein, and earned Kordon's blessing to complete his legendary greatsword <em>Thunderfury</em>.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-limbo">Limbo</h2>
          {limbo_gallery}
          <p>A churning, gravity-less expanse of raw elemental chaos—the <strong>Chaos Wastes</strong>—where lightning arcs through the void, fire spirals freely, and only sheer force of will can shape drifting stone into stable ground. Inhabited by frog-like Slaadi and isolated floating githyanki cities, Limbo's shifting tides also distort the passage of time relative to Athendria.</p>
          <p>During the Capable Crew campaign, the party pursued the Velkian Dissidents into Limbo, shaping a rock platform by willpower to reach the <strong>Dissidents' Refuge</strong>—a floating mountain fortress powered by a Cubic Gate—where they rescued Gowron, claimed Umbrix Harnesses, shattered clone vats, and slew Sable le Rogue. Decades later during the Greymoore Gang campaign, the party and an allied gathering of mages lured the awakened dragon god Atrexalon to the Stonefields of southern Ikesh and banished him forever into Limbo.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-astral-sea">The Astral Sea</h2>
          <p>An endless, starry void of drifting silver mists and timeless expanses bridging the Material Plane and the Outer Planes. Following his blinding, binding, and banishment by the Archmages of Ikesh and the Greymoore Gang, the gemstone dragon god Atrexalon (the Sightless) was cast out to wander the Astral Sea and Limbo, while secret sanctuaries such as Nangshi Monastery float suspended amid its starlit depths.</p>
          <hr/>
          <h3 id="section-nangshi-monastery">Nangshi Monastery</h3>
          {nangshi_gallery}
          <p>Reached through the mist-shrouded <strong>Isle of Mists</strong> off the western edge of Ebrea, Nangshi Monastery is a towering Mughal-style sanctuary of domes and spires resting upon a manicured lawn that drops away into an endless expanse of stars and grey mist within the Astral Sea.</p>
          <p>Led by a fire-wreathed Grandmaster and tended by clerics, paladins, and monks drawn from all the major faiths, the monastery serves as a planar vault dedicated to containing artifacts too dangerous for the Material Plane. During the Heroes of Harmstead campaign, Chad Broheart and the Gateholders used Nangshi Monastery as their planar refuge and sealed all six Fists of Hexamanus within its Inner Sanctum.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-river-styxx">The River Styxx</h2>
          {river_styxx_gallery}
          <p>A dark, timeless planar waterway that winds across all domains and planes of existence, linking mortal realms, outer wastes, and the afterlife along a single relentless current. Whatever drifts along its shores eventually reaches the river's terminus in the realm of <a class="char-link god-link" href="gods/voidera.html" title="View Voidera (the Shepardess) wiki">Voidera (the Shepardess)</a>, where departed souls and dangerous relics alike are received at the end of their passage.</p>
          <p>During the Greymoore Gang campaign, the party sailed the treacherous currents of the River Styxx to deliver <a class="char-link item-link" href="items/coronet-of-lolth.html" title="View The Barbed Coronet of Nethrix magic item wiki">The Barbed Coronet of Nethrix</a> directly into Voidera's custody for safekeeping—fulfilling the generational vow of the Kubiri people of Nyumbani and ensuring the Spider Queen's artifact could never be claimed by mortals or fiends.</p>
        </li>

        <li class="entry-card">
          <h2 id="section-empty-realm">The Empty Realm</h2>
          <p>An expanse of mist and distant flitting lights with no substance save an ever-changing battle arena where champions across the eons gather to fight and prove their worth. This demiplane is constructed by the mysterious forgotten deity Bialis Archon to provide himself with endless entertainment—summoning heroes and villains into mortal combat and rewarding victors with wealth or good fortune upon returning to Athendria—and serves as his secluded observatory of other worlds.</p>
        </li>
      </ul>
    """

    html_out = render_page(
        "extraplanar.html",
        "Extraplanar Realms",
        body_html,
        toc,
        body_class="theme-extraplanar",
    )
    (OUT_DIR / "extraplanar.html").write_text(html_out, encoding="utf-8")


def main():
    build_section_hubs()
    build_extraplanar_page()
    build_ven_menagium_page()
    build_greymoore_journal_pages()
    map_pins = build_interactive_continent_maps()
    villains = build_villains_section()
    characters = build_character_pages(villains)
    gods = build_gods_section()
    races = build_races_section()
    items = build_magic_items_section()
    ensure_artwork_folders(characters, gods, races, items)
    sync_navigation_and_home()
    loc_count, fac_count = sync_locale_and_faction_galleries()
    featured_count = build_featured_spotlight_data(characters, villains, gods, races, items)
    build_home_page({
        "characters": len(characters),
        "villains": len(villains),
        "gods": len(gods),
        "items": len(items),
        "locales": loc_count,
    })
    linked = auto_link_character_mentions(characters, villains)
    item_linked = auto_link_item_mentions(items)
    indexed = rebuild_search_index()

    print(
        f"Built {len(characters)} characters (incl. PC/NPC templates), {len(villains)} villains, "
        f"{len(gods)} gods, {len(races)} races, {len(items)} magic items | "
        f"{loc_count} locale galleries, {fac_count} faction emblems | "
        f"{linked} character/villain cross-links, {item_linked} item cross-links | {indexed} indexed search entries."
    )


if __name__ == "__main__":
    main()
