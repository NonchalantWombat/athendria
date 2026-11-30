"""
Athendria.info Fresh Implementation Generator
Reads the original HTML pages from ../Athendria.info and generates a clean,
modern, searchable, static HTML wiki with preserved links, maps, and lore.
"""

import html
import json
import re
import shutil
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SRC_DIR = Path(r"C:\Users\nbira\Documents\Antigravity_Projects\Athendria.info")
OUT_DIR = Path(r"C:\Users\nbira\Documents\Antigravity_Projects\Athendria_Rebuilt")

NAV_ITEMS = [
    ("index.html", "Home", ""),
    ("ikesh.html", "Ikesh", "ikesh"),
    ("kamuin.html", "Kamuin", "kamuin"),
    ("ebrea.html", "Ebrea", "ebrea"),
    ("races_of_athendria.html", "Races", ""),
    ("history_of_athendria.html", "History", ""),
    ("gods_of_athendria.html", "Gods", ""),
    ("guilds_of_athendria.html", "Guilds", ""),
    ("dragons_of_athendria.html", "Dragons", ""),
    ("heroes_of_athendria.html", "Heroes", ""),
    ("capable_crew_summary.html", "Capable Crew", ""),
]

SEARCH_INDEX = []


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


def add_search_entry(page: str, page_title: str, title: str, anchor: str, content: str):
    clean_title = clean_whitespace(title)
    clean_content = clean_whitespace(content)
    if not clean_title and not clean_content:
        return
    SEARCH_INDEX.append({
        "page": page,
        "pageTitle": page_title,
        "title": clean_title or page_title,
        "anchor": anchor or "",
        "content": clean_content[:3000],
    })


def render_header(active_page: str) -> str:
    links_html = []
    for href, label, dot_cls in NAV_ITEMS:
        active = " active" if href == active_page else ""
        dot = f'<span class="nav-dot {dot_cls}"></span>' if dot_cls else ""
        links_html.append(
            f'<a class="nav-link{active}" href="{href}">{dot}{html.escape(label)}</a>'
        )
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="index.html">
      <span class="brand-mark">A</span>
      <span>Athendria</span>
    </a>
    <button id="navToggle" class="nav-toggle" aria-label="Toggle navigation" aria-expanded="false">☰</button>
    <nav id="siteNav" class="site-nav" aria-label="Primary navigation">
      {''.join(links_html)}
    </nav>
    <div class="header-actions">
      <div class="search-box">
        <form id="globalSearchForm" class="search-form" action="search.html" method="get" role="search">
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
    filename: str,
    title: str,
    body_html: str,
    toc_items: list,
    extra_scripts: str = "",
    no_sidebar: bool = False,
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

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — Athendria Wiki</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
{render_header(filename)}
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
  <div><strong>Athendria Wiki</strong> — Homebrew D&amp;D Setting Reference &middot; <a href="search.html">Full-Site Search</a> &middot; <a href="index.html">Home</a></div>
</footer>

<script src="assets/search-index.js"></script>
{extra_scripts}
<script src="assets/app.js"></script>
</body>
</html>
"""


def strip_inline_image_widths(soup_fragment: Tag):
    for img in soup_fragment.find_all("img"):
        if img.has_attr("style"):
            del img["style"]
        if not img.has_attr("loading"):
            img["loading"] = "lazy"


def extract_heading_and_hoist_images(li: Tag, used_ids: set, fallback_prefix: str = "section"):
    """
    Many original <li> items put <img ...> inside <h2>Name<br><img ...></h2>.
    Cleanly extract the heading text, keep its id (fixing typos like '='),
    and move any nested <img> elements right after the <h2>.
    """
    h = li.find(["h2", "h3"], recursive=False)
    if not h:
        return None, None

    nested_imgs = h.find_all("img")
    for img in nested_imgs:
        img.extract()
    for br in h.find_all("br"):
        br.decompose()

    heading_text = clean_whitespace(h.get_text(" ", strip=True))
    existing_id = h.get("id", "")
    if existing_id:
        # Fix known typo in ebrea.html
        if existing_id == "section-iowanas=oasis":
            existing_id = "section-iouns-oasis"
        hid = existing_id
        used_ids.add(hid)
    else:
        hid = unique_id(f"{fallback_prefix}-{slugify(heading_text)}", used_ids)

    h["id"] = hid
    h.clear()
    h.append(heading_text)

    # Re-insert extracted images right after h
    insert_after = h
    for img in nested_imgs:
        if img.has_attr("style"):
            del img["style"]
        img["loading"] = "lazy"
        insert_after.insert_after(img)
        insert_after = img

    return hid, heading_text


def wrap_tables(container: Tag, soup: BeautifulSoup):
    for tbl in container.find_all("table"):
        if tbl.parent and "table-wrap" in (tbl.parent.get("class") or []):
            continue
        wrapper = soup.new_tag("div", attrs={"class": "table-wrap"})
        tbl.wrap(wrapper)


def build_index():
    src = (SRC_DIR / "index.html").read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(src, "html.parser")
    body = soup.body
    if body.header:
        body.header.decompose()

    h1s = body.find_all("h1")
    lead_1 = clean_whitespace(h1s[0].get_text(" ")) if len(h1s) > 0 else "Welcome to Athendria"
    lead_2 = clean_whitespace(h1s[1].get_text(" ")) if len(h1s) > 1 else ""
    for h1 in h1s:
        h1.decompose()

    used_ids = set()
    toc = []

    # Group remaining body children into sections by <h2>
    sections = []
    current_title = "Overview"
    current_nodes = []
    for child in list(body.children):
        if isinstance(child, NavigableString) and not str(child).strip():
            continue
        if isinstance(child, Tag) and child.name == "h2":
            if current_nodes:
                sections.append((current_title, current_nodes))
            current_title = clean_whitespace(child.get_text(" ")).rstrip(":")
            current_nodes = []
        else:
            current_nodes.append(child)
    if current_nodes:
        sections.append((current_title, current_nodes))

    quick_cards = """
    <section class="quick-grid" aria-label="Explore Athendria">
      <a class="quick-card kamuin" href="kamuin.html">
        <h3>Kamuin (The East)</h3>
        <p>Well-explored temperate kingdoms, cities, and starting adventures.</p>
      </a>
      <a class="quick-card ebrea" href="ebrea.html">
        <h3>Ebrea (The West)</h3>
        <p>Wild jungles, volcanic calderas, floating islands, and untamed frontiers.</p>
      </a>
      <a class="quick-card ikesh" href="ikesh.html">
        <h3>Ikesh (The South)</h3>
        <p>Dreary southern seas, the Reznor Dominion, and ancient Underdark strongholds.</p>
      </a>
      <a class="quick-card" href="races_of_athendria.html">
        <h3>Races &amp; Ancestries</h3>
        <p>Playable peoples and magical lineages across the realm.</p>
      </a>
      <a class="quick-card" href="history_of_athendria.html">
        <h3>Recorded History</h3>
        <p>From the Primogenitor and the First Age to the campaigns of the Fourth Age.</p>
      </a>
      <a class="quick-card" href="gods_of_athendria.html">
        <h3>Gods &amp; Deities</h3>
        <p>The Seven, Neutral, Evil, and Outsider deities of Athendria.</p>
      </a>
      <a class="quick-card" href="guilds_of_athendria.html">
        <h3>Guilds &amp; Kingdoms</h3>
        <p>Factions, orders, empires, and trading syndicates.</p>
      </a>
      <a class="quick-card" href="dragons_of_athendria.html">
        <h3>Dragons</h3>
        <p>Legendary wyrms and draconic threats across the three campaigns.</p>
      </a>
      <a class="quick-card" href="heroes_of_athendria.html">
        <h3>Heroes &amp; Campaigns</h3>
        <p>The Capable Crew, the Gateholders, and the Greymoore Gang.</p>
      </a>
      <a class="quick-card" href="capable_crew_summary.html">
        <h3>Capable Crew Chronicle</h3>
        <p>Complete travel log, party profiles, and campaign summary.</p>
      </a>
    </section>
    """

    cards_html = []
    for sec_title, nodes in sections:
        sec_id = unique_id(slugify(sec_title), used_ids)
        toc.append((sec_id, sec_title, False))
        frag = BeautifulSoup('<div class="content-card"></div>', "html.parser").div
        h2 = soup.new_tag("h2", id=sec_id)
        h2.string = sec_title
        frag.append(h2)
        for n in nodes:
            frag.append(n)
        wrap_tables(frag, soup)
        strip_inline_image_widths(frag)
        cards_html.append(str(frag))
        add_search_entry("index.html", "Home", sec_title, sec_id, frag.get_text(" ", strip=True))

    hero = f"""
    <section class="page-hero">
      <div class="page-kicker">Homebrew D&amp;D Setting Compendium</div>
      <h1>Welcome to Athendria</h1>
      <p class="page-subtitle">{html.escape(lead_1)}</p>
      {f'<p style="margin-top:10px;margin-bottom:0;color:var(--text-muted);">{html.escape(lead_2)}</p>' if lead_2 else ''}
    </section>
    {quick_cards}
    """

    out = render_page("index.html", "Home", hero + "\n".join(cards_html), toc)
    (OUT_DIR / "index.html").write_text(out, encoding="utf-8")


def build_continent_page(filename: str, page_title: str, theme_cls: str, kicker: str):
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body

    # Extract infoText and sectionMap JS objects before stripping scripts
    m_info = re.search(r"const infoText\s*=\s*(\{.*?\});", raw, re.S)
    m_sec = re.search(r"const sectionMap\s*=\s*(\{.*?\});", raw, re.S)
    info_js = m_info.group(1) if m_info else "{}"
    sec_js = m_sec.group(1) if m_sec else "{}"

    # Extract interactive map container (img + svg)
    img_container = body.find("div", class_="image-container")
    map_img_html = ""
    map_svg_html = ""
    if img_container:
        m_img = img_container.find("img")
        m_svg = img_container.find("svg")
        if m_img:
            map_img_html = str(m_img)
        if m_svg:
            map_svg_html = str(m_svg)

    # Extract page H1
    h1 = body.find("h1")
    hero_title = clean_whitespace(h1.get_text(" ")) if h1 else page_title

    # Extract intro paragraphs between script/map and Notable Locales heading
    intro_ps = []
    loc_list = body.find("ul", id="locationList")
    if loc_list:
        for sib in loc_list.find_all_previous("p"):
            if sib.find_parent("ul") or sib.find_parent("header"):
                continue
            intro_ps.insert(0, str(sib))

    used_ids = set()
    toc = []

    map_section_html = ""
    if map_img_html and map_svg_html:
        toc.append(("interactive-map", "Interactive Map", False))
        map_section_html = f"""
        <section id="interactive-map" class="map-card">
          <div class="map-toolbar">
            <span>Hover over any highlighted region to preview its name; click to jump to its lore entry.</span>
            <span id="mapStatus" class="map-status"></span>
          </div>
          <div class="map-stage">
            {map_img_html}
            {map_svg_html}
          </div>
          <div id="mapTooltip" class="map-tooltip"></div>
        </section>
        """

    intro_html = ""
    if intro_ps:
        toc.append(("continent-overview", "Overview", False))
        intro_html = f"""
        <section id="continent-overview" class="content-card">
          <h2>Overview</h2>
          {''.join(intro_ps)}
        </section>
        """
        intro_text = BeautifulSoup("".join(intro_ps), "html.parser").get_text(" ", strip=True)
        add_search_entry(filename, page_title, f"{page_title} Overview", "continent-overview", intro_text)

    entries_html = []
    if loc_list:
        toc.append(("notable-locales", f"Notable Locales ({len(loc_list.find_all('li', recursive=False))})", False))
        for li in loc_list.find_all("li", recursive=False):
            hid, htext = extract_heading_and_hoist_images(li, used_ids, fallback_prefix="section")
            strip_inline_image_widths(li)
            li["class"] = "entry-card"
            entries_html.append(str(li))
            if hid and htext:
                toc.append((hid, htext, True))
                add_search_entry(filename, page_title, htext, hid, li.get_text(" ", strip=True))

    hero = f"""
    <section class="page-hero {theme_cls}">
      <div class="page-kicker">{html.escape(kicker)}</div>
      <h1>{html.escape(hero_title)}</h1>
    </section>
    """

    locales_section = f"""
    <section id="notable-locales">
      <div class="section-heading-bar">
        <h2>Notable Locales of {html.escape(page_title)}</h2>
      </div>
      <div class="list-controls">
        <input class="filter-input" type="search" placeholder="Filter {html.escape(page_title)} locales…" data-filter-target="locationList" aria-label="Filter locales">
        <button class="btn" type="button" data-sort-target="locationList">Sort A–Z</button>
      </div>
      <ul id="locationList" class="entry-list">
        {''.join(entries_html)}
      </ul>
    </section>
    """

    map_script = f"""<script>
window.ATHENDRIA_MAP_DATA = {{
  infoText: {info_js},
  sectionMap: {sec_js}
}};
</script>"""

    out = render_page(
        filename,
        page_title,
        hero + map_section_html + intro_html + locales_section,
        toc,
        extra_scripts=map_script,
    )
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_races_page():
    filename = "races_of_athendria.html"
    page_title = "Races & Ancestries"
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body

    race_list = body.find("ul", id="raceList")
    used_ids = set()
    toc = []
    entries_html = []

    if race_list:
        for li in race_list.find_all("li", recursive=False):
            hid, htext = extract_heading_and_hoist_images(li, used_ids, fallback_prefix="race")
            strip_inline_image_widths(li)
            li["class"] = "entry-card"
            entries_html.append(str(li))
            if hid and htext:
                toc.append((hid, htext, False))
                add_search_entry(filename, page_title, htext, hid, li.get_text(" ", strip=True))

    hero = """
    <section class="page-hero">
      <div class="page-kicker">Peoples of the Realm</div>
      <h1>Athendria's Magical Races</h1>
      <p class="page-subtitle">Ancestries, subraces, and cultures found across Kamuin, Ebrea, and Ikesh.</p>
    </section>
    """

    controls = """
    <div class="list-controls">
      <input class="filter-input" type="search" placeholder="Filter races and ancestries…" data-filter-target="raceList" aria-label="Filter races">
      <button class="btn" type="button" data-sort-target="raceList">Sort A–Z</button>
    </div>
    """

    list_html = f'<ul id="raceList" class="entry-list">{"".join(entries_html)}</ul>'
    out = render_page(filename, page_title, hero + controls + list_html, toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_gods_page():
    filename = "gods_of_athendria.html"
    page_title = "Gods & Deities"
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body
    if body.header:
        body.header.decompose()

    used_ids = set()
    toc = []

    # Intro paragraph & banner image
    intro_p = body.find("p", recursive=False)
    banner_img = body.find("img", recursive=False)
    banner_html = ""
    if banner_img:
        if banner_img.has_attr("style"):
            del banner_img["style"]
        banner_html = f'<div class="content-card">{str(banner_img)}</div>'

    intro_text = clean_whitespace(intro_p.get_text(" ")) if intro_p else ""
    if intro_text:
        add_search_entry(filename, page_title, "Pantheon Overview", "pantheon-overview", intro_text)

    hero = f"""
    <section id="pantheon-overview" class="page-hero">
      <div class="page-kicker">Divine Pantheon</div>
      <h1>The Gods of Athendria</h1>
      {f'<p class="page-subtitle">{html.escape(intro_text)}</p>' if intro_text else ''}
    </section>
    {banner_html}
    <div class="list-controls">
      <input class="filter-input" type="search" placeholder="Filter deities by name or domain…" data-filter-target="godListA,godListB,godListC,godListD" aria-label="Filter deities">
    </div>
    """

    # Find each pantheon group (h1 followed by ul#godList*)
    sections_html = []
    for ul in body.find_all("ul", id=re.compile(r"^godList")):
        ul_id = ul["id"]
        prev_h1 = ul.find_previous("h1")
        group_title = clean_whitespace(prev_h1.get_text(" ")) if prev_h1 else ul_id
        group_id = unique_id(slugify(group_title), used_ids)
        toc.append((group_id, group_title, False))

        items = []
        for li in ul.find_all("li", recursive=False):
            hid, htext = extract_heading_and_hoist_images(li, used_ids, fallback_prefix="god")
            strip_inline_image_widths(li)
            li["class"] = "entry-card"
            items.append(str(li))
            if hid and htext:
                toc.append((hid, htext, True))
                add_search_entry(filename, page_title, htext, hid, li.get_text(" ", strip=True))

        sections_html.append(f"""
        <section id="{group_id}">
          <div class="section-heading-bar">
            <h2>{html.escape(group_title)}</h2>
            <button class="btn" type="button" data-sort-target="{ul_id}">Sort A–Z</button>
          </div>
          <ul id="{ul_id}" class="entry-list">
            {''.join(items)}
          </ul>
        </section>
        """)

    out = render_page(filename, page_title, hero + "\n".join(sections_html), toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_guilds_page():
    filename = "guilds_of_athendria.html"
    page_title = "Guilds & Kingdoms"
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body

    loc_list = body.find("ul", id="locationList")
    used_ids = set()
    toc = []
    entries_html = []

    if loc_list:
        # Fold any stray non-<li> siblings (e.g. h3/ul after Order of the Grasping Fist) into the preceding <li>
        grouped_lis = []
        for child in list(loc_list.children):
            if isinstance(child, NavigableString) and not str(child).strip():
                continue
            if isinstance(child, Tag) and child.name == "li":
                grouped_lis.append(child)
            elif grouped_lis:
                grouped_lis[-1].append(child)

        for li in grouped_lis:
            hid, htext = extract_heading_and_hoist_images(li, used_ids, fallback_prefix="guild")
            strip_inline_image_widths(li)
            li["class"] = "entry-card"
            entries_html.append(str(li))
            if hid and htext:
                toc.append((hid, htext, False))
                add_search_entry(filename, page_title, htext, hid, li.get_text(" ", strip=True))

    hero = """
    <section class="page-hero">
      <div class="page-kicker">Factions &amp; Powers</div>
      <h1>Notable Guilds and Kingdoms</h1>
      <p class="page-subtitle">Orders, nations, syndicates, and realms across Athendria.</p>
    </section>
    <div class="list-controls">
      <input class="filter-input" type="search" placeholder="Filter guilds and kingdoms…" data-filter-target="locationList" aria-label="Filter guilds">
      <button class="btn" type="button" data-sort-target="locationList">Sort A–Z</button>
    </div>
    """

    list_html = f'<ul id="locationList" class="entry-list">{"".join(entries_html)}</ul>'
    out = render_page(filename, page_title, hero + list_html, toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_grouped_articles_page(filename: str, page_title: str, kicker: str, subtitle: str):
    """Used for dragons_of_athendria.html and heroes_of_athendria.html."""
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body
    if body.header:
        body.header.decompose()
    h1 = body.find("h1")
    hero_title = clean_whitespace(h1.get_text(" ")) if h1 else page_title
    if h1:
        h1.decompose()

    used_ids = set()
    toc = []
    sections = []
    current_group = None
    current_card = None

    for child in list(body.children):
        if isinstance(child, NavigableString) and not str(child).strip():
            continue
        if isinstance(child, Tag) and child.name == "h2":
            g_title = clean_whitespace(child.get_text(" "))
            g_id = unique_id(slugify(g_title), used_ids)
            current_group = {"id": g_id, "title": g_title, "cards": []}
            sections.append(current_group)
            current_card = None
            toc.append((g_id, g_title, False))
        elif isinstance(child, Tag) and child.name == "h3":
            if current_group is None:
                current_group = {"id": "entries", "title": page_title, "cards": []}
                sections.append(current_group)
            c_title = clean_whitespace(child.get_text(" ")).rstrip(":")
            c_id = unique_id(slugify(c_title), used_ids)
            current_card = {"id": c_id, "title": c_title, "nodes": []}
            current_group["cards"].append(current_card)
            toc.append((c_id, c_title, True))
        else:
            if current_card is not None:
                current_card["nodes"].append(child)

    sections_html = []
    for g in sections:
        cards_html = []
        for c in g["cards"]:
            card_div = soup.new_tag("article", attrs={"class": "entry-card"})
            h3 = soup.new_tag("h3", id=c["id"])
            h3.string = c["title"]
            card_div.append(h3)
            for n in c["nodes"]:
                card_div.append(n)
            strip_inline_image_widths(card_div)
            cards_html.append(str(card_div))
            add_search_entry(filename, page_title, c["title"], c["id"], card_div.get_text(" ", strip=True))
        sections_html.append(f"""
        <section id="{g['id']}">
          <div class="section-heading-bar">
            <h2>{html.escape(g['title'])}</h2>
          </div>
          <div class="entry-list">
            {''.join(cards_html)}
          </div>
        </section>
        """)

    hero = f"""
    <section class="page-hero">
      <div class="page-kicker">{html.escape(kicker)}</div>
      <h1>{html.escape(hero_title)}</h1>
      <p class="page-subtitle">{html.escape(subtitle)}</p>
    </section>
    """

    out = render_page(filename, page_title, hero + "\n".join(sections_html), toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_history_page():
    filename = "history_of_athendria.html"
    page_title = "Recorded History"
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.body
    if body.header:
        body.header.decompose()

    used_ids = set()
    toc = []
    eras = []
    current = None

    for child in list(body.children):
        if isinstance(child, NavigableString) and not str(child).strip():
            continue
        if isinstance(child, Tag) and child.name == "h2":
            title = clean_whitespace(child.get_text(" ")).rstrip(":")
            eid = unique_id(slugify(title), used_ids)
            current = {"id": eid, "title": title, "nodes": []}
            eras.append(current)
            toc.append((eid, title, False))
        elif current is not None:
            current["nodes"].append(child)

    cards_html = []
    for era in eras:
        sec = soup.new_tag("section", id=era["id"], attrs={"class": "content-card"})
        h2 = soup.new_tag("h2")
        h2.string = era["title"]
        sec.append(h2)
        for n in era["nodes"]:
            if isinstance(n, Tag) and n.name == "h5":
                sub_title = clean_whitespace(n.get_text(" "))
                sub_id = unique_id(slugify(sub_title), used_ids)
                n["id"] = sub_id
                toc.append((sub_id, sub_title, True))
            sec.append(n)
        cards_html.append(str(sec))
        add_search_entry(filename, page_title, era["title"], era["id"], sec.get_text(" ", strip=True))

    hero = """
    <section class="page-hero">
      <div class="page-kicker">Chronicles &amp; Timeline</div>
      <h1>Recorded History of Athendria</h1>
      <p class="page-subtitle">Major ages, cataclysms, and campaign chronicles from the First Age to the present era.</p>
    </section>
    """

    out = render_page(filename, page_title, hero + "\n".join(cards_html), toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_capable_crew_page():
    filename = "capable_crew_summary.html"
    page_title = "Capable Crew Summary"
    raw = (SRC_DIR / filename).read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")

    used_ids = set()
    for el in soup.find_all(id=True):
        used_ids.add(el["id"])

    toc = []
    # Index headings and ensure they have IDs while preserving all existing anchors
    headings = soup.find_all(["h1", "h2", "h3", "h4"])
    for h in headings:
        htext = clean_whitespace(h.get_text(" "))
        if not htext:
            continue
        if h.has_attr("id"):
            hid = h["id"]
        else:
            hid = unique_id(slugify(htext), used_ids)
            h["id"] = hid
        if h.name in ("h1", "h2"):
            toc.append((hid, htext, h.name == "h2"))

    # Repair GM Binder #p<num> TOC links by matching them to actual headings
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if re.match(r"^#p\d+$", href):
            label = clean_whitespace(a.get_text(" "))
            cleaned = re.sub(r"^\d+(?:\.\d+)?:\s*", "", label).replace("???", "").strip().lower()
            matched_id = None
            for h in headings:
                ht = clean_whitespace(h.get_text(" ")).lower()
                if cleaned and (cleaned in ht or ht in cleaned):
                    matched_id = h.get("id")
                    break
            if matched_id:
                a["href"] = f"#{matched_id}"
            elif cleaned == "heroes of the realm":
                first_hero = soup.find(id="knight-of-the-realm-duchess-spinel-the-compassionate-and-wise")
                if first_hero:
                    a["href"] = f"#{first_hero['id']}"
            elif "travel log" in cleaned:
                a["href"] = "#18th-of-sevana-1075-pc-"
            elif "notrick" in cleaned:
                a["href"] = "#notrick-"
            elif "nameless" in cleaned:
                a["href"] = "#nameless-"
            elif "janos" in cleaned:
                a["href"] = "#janos-"
            elif "spinel" in cleaned:
                a["href"] = "#spinel-"
            elif "epilog" in cleaned:
                for h in headings:
                    if "epilog" in h.get_text(" ").lower():
                        a["href"] = f"#{h['id']}"
                        break

    # Build search entries by walking h1/h2 sections
    all_nodes = list(soup.children)
    container = BeautifulSoup('<article class="content-card"></article>', "html.parser").article
    for n in all_nodes:
        container.append(n)
    wrap_tables(container, soup)
    strip_inline_image_widths(container)

    # Index each H1/H2/H3 chunk for search
    for h in container.find_all(["h1", "h2", "h3"]):
        htext = clean_whitespace(h.get_text(" "))
        if not htext:
            continue
        hid = h.get("id", "")
        chunk_parts = []
        sib = h.find_next_sibling()
        while sib and not (isinstance(sib, Tag) and sib.name in ("h1", "h2", "h3")):
            if isinstance(sib, Tag):
                chunk_parts.append(sib.get_text(" ", strip=True))
            sib = sib.find_next_sibling()
        add_search_entry(filename, page_title, htext, hid, " ".join(chunk_parts))

    hero = """
    <section class="page-hero">
      <div class="page-kicker">Campaign Chronicle</div>
      <h1>The Capable Crew — Campaign Summary</h1>
      <p class="page-subtitle">Heroes of the Realm, travel log, character profiles, and campaign milestones.</p>
    </section>
    """

    out = render_page(filename, page_title, hero + str(container), toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def build_search_page():
    body = """
    <section class="page-hero">
      <div class="page-kicker">Full-Site Keyword Search</div>
      <h1>Search Athendria</h1>
      <p id="searchPageSummary" class="page-subtitle">Enter a keyword below to search across every continent, deity, guild, race, dragon, history entry, and campaign log.</p>
      <form id="searchPageForm" class="search-hero-form" action="search.html" method="get" role="search">
        <input id="searchPageInput" class="search-hero-input" type="search" name="q" placeholder="Try: Baharda, Crystallia, Reznor, Syvleth, Janos, Velkian…" autofocus>
        <button class="btn btn-primary" type="submit">Search</button>
      </form>
    </section>
    <div id="searchPageFilters" class="search-filters" aria-label="Filter results by page"></div>
    <div id="searchPageResults" aria-live="polite"></div>
    """
    out = render_page("search.html", "Search", body, [], no_sidebar=True)
    (OUT_DIR / "search.html").write_text(out, encoding="utf-8")


def copy_supporting_files():
    # Copy Images/ and LICENSE if present
    src_images = SRC_DIR / "Images"
    dst_images = OUT_DIR / "Images"
    if src_images.exists():
        if dst_images.exists():
            shutil.rmtree(dst_images)
        shutil.copytree(src_images, dst_images)
    src_license = SRC_DIR / "LICENSE"
    if src_license.exists():
        shutil.copy2(src_license, OUT_DIR / "LICENSE")


def write_search_index():
    js_path = OUT_DIR / "assets" / "search-index.js"
    payload = json.dumps(SEARCH_INDEX, ensure_ascii=False)
    js_path.write_text(f"window.ATHENDRIA_SEARCH_INDEX = {payload};\n", encoding="utf-8")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "assets").mkdir(parents=True, exist_ok=True)

    build_index()
    build_continent_page("ikesh.html", "Ikesh", "theme-ikesh", "The Southern Continent")
    build_continent_page("kamuin.html", "Kamuin", "theme-kamuin", "The Eastern Continent")
    build_continent_page("ebrea.html", "Ebrea", "theme-ebrea", "The Western Continent")
    build_races_page()
    build_history_page()
    build_gods_page()
    build_guilds_page()
    build_grouped_articles_page(
        "dragons_of_athendria.html",
        "Dragons",
        "Draconic Lore",
        "Legendary dragons encountered across the Capable Crew, Gateholders, and Greymoore Gang campaigns.",
    )
    build_grouped_articles_page(
        "heroes_of_athendria.html",
        "Heroes",
        "Champions of the Realm",
        "Notable adventurers and party champions across Athendria's campaigns.",
    )
    build_capable_crew_page()
    build_search_page()
    copy_supporting_files()
    write_search_index()

    print(f"Built {len(NAV_ITEMS) + 1} pages and indexed {len(SEARCH_INDEX)} searchable sections into {OUT_DIR}")


if __name__ == "__main__":
    main()
