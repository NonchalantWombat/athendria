"""
Athendria Wiki Standalone Updater & Chronicle Builder
Builds GM Binder campaign chronicles from sources/, syncs site-wide navigation
and cross-links across all HTML pages, and regenerates assets/search-index.js.
"""

import html
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

OUT_DIR = Path(__file__).resolve().parent
SOURCES_DIR = OUT_DIR / "sources"
CHARACTERS_DIR = OUT_DIR / "characters"
CHARACTERS_JSON = CHARACTERS_DIR / "characters.json"

# Files intentionally excluded from modification for now
FROZEN_FILES = {"heroes_of_harmstead_summary.html"}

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
    ("key_characters.html", "Key Characters", ""),
    ("capable_crew_summary.html", "Capable Crew", ""),
    ("heroes_of_harmstead_summary.html", "Harmstead", ""),
    ("greymoore_gang_summary.html", "Greymoore Gang", ""),
    ("notton_adventure_summary.html", "Notton", ""),
]

PAGE_TITLES = {
    "index.html": "Home",
    "ikesh.html": "Ikesh",
    "kamuin.html": "Kamuin",
    "ebrea.html": "Ebrea",
    "races_of_athendria.html": "Races & Ancestries",
    "history_of_athendria.html": "Recorded History",
    "gods_of_athendria.html": "Gods & Deities",
    "guilds_of_athendria.html": "Guilds & Kingdoms",
    "dragons_of_athendria.html": "Dragons",
    "heroes_of_athendria.html": "Heroes",
    "key_characters.html": "Key Characters",
    "capable_crew_summary.html": "Capable Crew Summary",
    "heroes_of_harmstead_summary.html": "Heroes of Harmstead Summary",
    "greymoore_gang_summary.html": "Greymoore Gang Summary",
    "notton_adventure_summary.html": "The Notton Adventure Summary",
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


def render_nav_links(active_page: str, root_prefix: str = "") -> str:
    links_html = []
    for href, label, dot_cls in NAV_ITEMS:
        active = " active" if href == active_page else ""
        dot = f'<span class="nav-dot {dot_cls}"></span>' if dot_cls else ""
        links_html.append(
            f'<a class="nav-link{active}" href="{root_prefix}{href}">{dot}{html.escape(label)}</a>'
        )
    return "".join(links_html)


def render_header(active_page: str, root_prefix: str = "") -> str:
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{root_prefix}index.html">
      <span class="brand-mark">A</span>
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
    filename: str,
    title: str,
    body_html: str,
    toc_items: list,
    extra_scripts: str = "",
    no_sidebar: bool = False,
    root_prefix: str = "",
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
<body>
{render_header(filename, root_prefix)}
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
  <div><strong>Athendria Wiki</strong> — Homebrew D&amp;D Setting Reference &middot; <a href="{root_prefix}search.html">Full-Site Search</a> &middot; <a href="{root_prefix}index.html">Home</a></div>
</footer>

{prefix_script}<script src="{root_prefix}assets/search-index.js"></script>
{extra_scripts}
<script src="{root_prefix}assets/app.js"></script>
</body>
</html>
"""


def strip_inline_image_widths(soup_fragment: Tag):
    for img in soup_fragment.find_all("img"):
        if img.has_attr("style"):
            del img["style"]
        if not img.has_attr("loading"):
            img["loading"] = "lazy"


def wrap_tables(container: Tag, soup: BeautifulSoup):
    for tbl in container.find_all("table"):
        if tbl.parent and "table-wrap" in (tbl.parent.get("class") or []):
            continue
        wrapper = soup.new_tag("div", attrs={"class": "table-wrap"})
        tbl.wrap(wrapper)


def format_inline_markdown(text: str) -> str:
    """Convert inline markdown (links, bold, italic, code) while preserving safe inline HTML."""
    text = re.sub(r"\s*</?br\s*/?>\s*", " ", text, flags=re.I)

    placeholders = []

    def _stash(match):
        placeholders.append(match.group(0))
        return f"\x00TAG{len(placeholders) - 1}\x00"

    text = re.sub(r"<[^>]+>", _stash, text)

    def _link(m):
        label = m.group(1)
        href = m.group(2).strip()
        target = ' target="_blank" rel="noopener"' if href.startswith(("http://", "https://")) else ""
        return f'<a href="{html.escape(href, quote=True)}"{target}>{label}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, text)

    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    for idx, tag_html in enumerate(placeholders):
        text = text.replace(f"\x00TAG{idx}\x00", tag_html)

    return text


def convert_gmbinder_markdown(raw_text: str) -> str:
    """Convert a GM Binder Markdown document into clean semantic HTML."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

    # Strip <style> blocks and markdown comments
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"^\s*\[//\]:\s*<>.*$", "", text, flags=re.M)

    # Remove GM Binder footnotes, cover diamonds, and empty spacer divs
    text = re.sub(r"<div\s+class=['\"]footnote['\"][^>]*>.*?</div>", "", text, flags=re.S | re.I)
    text = re.sub(r"<div\s+class=['\"]cover-diamond['\"][^>]*>\s*</div>", "", text, flags=re.S | re.I)
    text = re.sub(r"<div\s+style=['\"]margin-top:[^'\"]*['\"][^>]*>\s*</div>", "", text, flags=re.S | re.I)
    text = re.sub(r"<div>\s*&nbsp;\s*</div>", "", text, flags=re.S | re.I)

    # Convert cover-header and cover-footer divs
    def _cover_header(m):
        inner = re.sub(r"\s*</?br\s*/?>\s*", " ", m.group(1), flags=re.I)
        return f"\n# {clean_whitespace(inner)}\n"

    text = re.sub(r"<div\s+class=['\"]cover-header['\"][^>]*>(.*?)</div>", _cover_header, text, flags=re.S | re.I)

    def _cover_footer(m):
        inner = clean_whitespace(re.sub(r"\s*</?br\s*/?>\s*", " ", m.group(1), flags=re.I))
        return f'\n<p class="chapter-subtitle">{inner}</p>\n'

    text = re.sub(r"<div\s+class=['\"]cover-footer['\"][^>]*>(.*?)</div>", _cover_footer, text, flags=re.S | re.I)

    # Collapse multi-line <img ...> tags and strip absolute positioning styles
    def _clean_img(m):
        tag_str = m.group(0)
        src_m = re.search(r"src\s*=\s*['\"]([^'\"]+)['\"]", tag_str, flags=re.I)
        if not src_m:
            return ""
        alt_m = re.search(r"alt\s*=\s*['\"]([^'\"]*)['\"]", tag_str, flags=re.I)
        src_val = src_m.group(1).strip()
        alt_val = alt_m.group(1).strip() if alt_m else "Campaign illustration"
        return f'\n<img class="illustration" src="{html.escape(src_val, quote=True)}" alt="{html.escape(alt_val, quote=True)}" loading="lazy" />\n'

    text = re.sub(r"<img\b[^>]*?>", _clean_img, text, flags=re.S | re.I)

    # Mark descriptive boxes; strip layout wrapper divs
    text = re.sub(r"<div\s+class=['\"]descriptive['\"][^>]*>", "\n@@DESC_OPEN@@\n", text, flags=re.I)
    text = re.sub(r"<div\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</div>", "\n@@DIV_CLOSE@@\n", text, flags=re.I)

    # Remove column breaks
    text = re.sub(r"^\s*\\columnbreak\s*$", "", text, flags=re.M)

    lines = text.split("\n")
    out = []
    page_num = 1
    out.append('<span id="p1" class="page-anchor"></span>')

    in_ul = False
    in_ol = False
    in_quote = False
    in_desc = False
    para_buf = []

    def flush_para():
        nonlocal para_buf
        if para_buf:
            joined = " ".join(para_buf).strip()
            if joined:
                out.append(f"<p>{format_inline_markdown(joined)}</p>")
            para_buf = []

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_quote():
        nonlocal in_quote
        if in_quote:
            out.append("</blockquote>")
            in_quote = False

    for raw_line in lines:
        line = raw_line.strip()

        if not line:
            flush_para()
            close_lists()
            close_quote()
            continue

        if re.match(r"^\\pagebreak(Num)?$", line):
            flush_para()
            close_lists()
            close_quote()
            page_num += 1
            out.append(f'<span id="p{page_num}" class="page-anchor"></span>')
            continue

        if line == "@@DESC_OPEN@@":
            flush_para()
            close_lists()
            close_quote()
            if not in_desc:
                out.append('<div class="descriptive-box">')
                in_desc = True
            continue

        if line == "@@DIV_CLOSE@@":
            flush_para()
            close_lists()
            close_quote()
            if in_desc:
                out.append("</div>")
                in_desc = False
            continue

        if line.startswith(("<img ", '<p class="chapter-subtitle">')):
            flush_para()
            close_lists()
            close_quote()
            out.append(line)
            continue

        if re.match(r"^([-*_])\1{2,}$", line):
            flush_para()
            close_lists()
            close_quote()
            out.append("<hr>")
            continue

        h_m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if h_m:
            flush_para()
            close_lists()
            close_quote()
            level = len(h_m.group(1))
            content = h_m.group(2).strip()
            plain = re.sub(r"[*_`]", "", content).strip()
            if re.match(r"^LEVEL(ED)?\s+UP\b", plain, flags=re.I):
                out.append(f'<div class="level-up-banner">{html.escape(plain)}</div>')
            else:
                out.append(f"<h{level}>{format_inline_markdown(content)}</h{level}>")
            continue

        if line.startswith(">"):
            flush_para()
            close_lists()
            if not in_quote:
                out.append("<blockquote>")
                in_quote = True
            q_text = line.lstrip(">").strip()
            if q_text:
                out.append(f"<p>{format_inline_markdown(q_text)}</p>")
            continue
        else:
            close_quote()

        ul_m = re.match(r"^[-*+]\s+(.+)$", line)
        if ul_m:
            flush_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{format_inline_markdown(ul_m.group(1))}</li>")
            continue

        ol_m = re.match(r"^\d+\.\s+(.+)$", line)
        if ol_m:
            flush_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{format_inline_markdown(ol_m.group(1))}</li>")
            continue

        close_lists()
        para_buf.append(line)

    flush_para()
    close_lists()
    close_quote()
    if in_desc:
        out.append("</div>")

    return "\n".join(out)


def build_gmbinder_chronicle_page(
    source_path: Path,
    filename: str,
    page_title: str,
    hero_heading: str,
    hero_subtitle: str,
):
    raw = source_path.read_text(encoding="utf-8", errors="replace")
    converted_html = convert_gmbinder_markdown(raw)
    soup = BeautifulSoup(converted_html, "html.parser")

    used_ids = {el["id"] for el in soup.find_all(id=True)}
    toc = []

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

    container = BeautifulSoup('<article class="content-card"></article>', "html.parser").article
    for n in list(soup.children):
        container.append(n)
    wrap_tables(container, soup)
    strip_inline_image_widths(container)

    hero = f"""
    <section class="page-hero">
      <div class="page-kicker">Campaign Chronicle</div>
      <h1>{html.escape(hero_heading)}</h1>
      <p class="page-subtitle">{html.escape(hero_subtitle)}</p>
    </section>
    """

    out = render_page(filename, page_title, hero + str(container), toc)
    (OUT_DIR / filename).write_text(out, encoding="utf-8")


def load_characters() -> list:
    if not CHARACTERS_JSON.exists():
        return []
    return json.loads(CHARACTERS_JSON.read_text(encoding="utf-8"))


def build_character_subpage(char: dict):
    """Render a wiki-style character page into characters/<slug>.html."""
    slug = char["slug"]
    name = char["name"]
    epithet = char.get("epithet", "")
    titles = char.get("titles", [])
    role = char.get("role", "Player Character")
    race = char.get("race", "Unknown")
    class_build = char.get("classBuild", "")
    deity = char.get("deity", "")
    affiliation = char.get("affiliation", "")
    homes = char.get("home", [])
    campaigns = char.get("campaigns", [])
    stats = char.get("stats", {})
    artwork = char.get("artwork", [])
    summary = char.get("summary", "")
    backstory_paras = char.get("backstory", [])
    notable_events = char.get("notableEvents", [])

    # Build Artwork Carousel
    slides_html = []
    dots_html = []
    for idx, art in enumerate(artwork):
        active = " active" if idx == 0 else ""
        src = html.escape(art["src"], quote=True)
        cap = html.escape(art.get("caption", name), quote=True)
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

    first_caption = html.escape(artwork[0].get("caption", name)) if artwork else ""
    carousel_html = f"""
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
    """ if artwork else ""

    # Infobox rows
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
        ("Role", html.escape(role)),
    ]
    if titles:
        info_rows.append(("Titles", "<br>".join(html.escape(t) for t in titles)))
    info_rows.append(("Race", html.escape(race)))
    if class_build:
        info_rows.append(("Class / Build", html.escape(class_build)))
    if deity:
        info_rows.append(("Deity / Patron", html.escape(deity)))
    if affiliation:
        info_rows.append(("Affiliation", html.escape(affiliation)))
    if homes:
        info_rows.append(("Home / Residence", _links_list(homes)))
    if campaigns:
        info_rows.append(("Campaigns", _links_list(campaigns)))
    if "Signature Gear" in stats:
        info_rows.append(("Signature Gear", html.escape(stats["Signature Gear"])))

    rows_html = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in info_rows)

    infobox_html = f"""
      <aside class="wiki-infobox" aria-label="{html.escape(name)} quick facts">
        <div class="infobox-header">
          <h2>{html.escape(name)}</h2>
          {f'<p>{html.escape(epithet)}</p>' if epithet else ''}
        </div>
        {carousel_html}
        <table class="infobox-table">
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </aside>
    """

    # Stat tiles (all stats except Signature Gear which is in infobox)
    stat_tiles = [
        f'<div class="stat-tile"><div class="stat-label">{html.escape(k)}</div><div class="stat-value">{html.escape(v)}</div></div>'
        for k, v in stats.items()
        if k != "Signature Gear"
    ]
    stats_section = f"""
      <section id="stats" class="content-card">
        <h2>Campaign Statistics &amp; Feats</h2>
        <div class="stat-grid">
          {''.join(stat_tiles)}
        </div>
      </section>
    """ if stat_tiles else ""

    backstory_html = "".join(f"<p>{html.escape(p)}</p>" for p in backstory_paras)
    events_html = "".join(
        f'<h3>{html.escape(ev["title"])}</h3><p>{html.escape(ev["text"])}</p>'
        for ev in notable_events
    )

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

    body_html = f"""
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="../index.html">Home</a>
        <span aria-hidden="true">/</span>
        <a href="../key_characters.html">Key Characters</a>
        <span aria-hidden="true">/</span>
        <span>{html.escape(name)}</span>
      </nav>

      <div class="wiki-layout">
        <div class="wiki-article">
          <section id="overview" class="page-hero">
            <div class="page-kicker">{html.escape(role)}</div>
            <h1>{html.escape(name)}</h1>
            {f'<p class="page-subtitle">{html.escape(epithet)}</p>' if epithet else ''}
          </section>

          <section id="summary" class="content-card">
            <h2>Summary</h2>
            <p>{html.escape(summary)}</p>
          </section>

          <section id="backstory" class="content-card">
            <h2>Backstory</h2>
            {backstory_html}
          </section>

          <section id="notable-events" class="content-card">
            <h2>Notable Events &amp; Deeds</h2>
            {events_html}
          </section>

          {stats_section}

          <section id="appearances" class="content-card">
            <h2>Campaigns &amp; Related Pages</h2>
            <ul>
              {''.join(appearances_items)}
            </ul>
          </section>
        </div>
        {infobox_html}
      </div>
    """

    toc = [
        ("summary", "Summary", False),
        ("backstory", "Backstory", False),
        ("notable-events", "Notable Events & Deeds", False),
    ]
    if stat_tiles:
        toc.append(("stats", "Campaign Statistics & Feats", False))
    toc.append(("appearances", "Campaigns & Related Pages", False))

    out = render_page(
        "key_characters.html",
        name,
        body_html,
        toc,
        root_prefix="../",
    )
    (CHARACTERS_DIR / f"{slug}.html").write_text(out, encoding="utf-8")


def build_key_characters_hub(characters: list):
    """Render key_characters.html directory page."""
    all_campaigns = sorted({c["label"] for ch in characters for c in ch.get("campaigns", [])})
    camp_chips = ['<button type="button" class="filter-chip active" data-campaign-filter="">All Campaigns</button>']
    for camp in all_campaigns:
        camp_chips.append(
            f'<button type="button" class="filter-chip" data-campaign-filter="{html.escape(camp, quote=True)}">{html.escape(camp)}</button>'
        )

    cards_html = []
    for ch in characters:
        slug = ch["slug"]
        portrait = ch["artwork"][0]["src"] if ch.get("artwork") else ""
        role = ch.get("role", "Player Character")
        camps = [c["label"] for c in ch.get("campaigns", [])]
        homes = ", ".join(h["label"] for h in ch.get("home", [])[:1])
        tags_html = "".join(f'<span class="char-tag">{html.escape(c)}</span>' for c in camps)
        cards_html.append(f"""
          <a class="char-card" href="characters/{slug}.html" data-role="{html.escape(role, quote=True)}" data-campaigns="{html.escape('|'.join(camps), quote=True)}">
            <div class="char-card-media">
              {f'<img src="{html.escape(portrait, quote=True)}" alt="{html.escape(ch["name"], quote=True)}" loading="lazy">' if portrait else ''}
              <span class="char-role-badge">{html.escape(role)}</span>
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

    body_html = f"""
      <section class="page-hero">
        <div class="page-kicker">Dramatis Personae</div>
        <h1>Key Characters of Athendria</h1>
        <p class="page-subtitle">Wiki dossiers for player characters and notable NPCs across Athendria's campaigns—including artwork galleries, stats, origins, backstories, and major deeds.</p>
      </section>

      <div class="list-controls">
        <input id="charFilterInput" class="filter-input" type="search" placeholder="Search characters by name, race, class, or home…" aria-label="Filter characters">
        <span id="charCountLabel" style="font-size:0.86rem;color:var(--text-muted);font-weight:600;"></span>
      </div>

      <div class="search-filters" aria-label="Filter by role">
        <button type="button" class="filter-chip active" data-role-filter="">All Roles</button>
        <button type="button" class="filter-chip" data-role-filter="Player Character">Player Characters</button>
        <button type="button" class="filter-chip" data-role-filter="Key NPC">Key NPCs</button>
      </div>

      <div class="search-filters" aria-label="Filter by campaign">
        {''.join(camp_chips)}
      </div>

      <div id="characterGrid" class="char-grid">
        {''.join(cards_html)}
      </div>
    """

    out = render_page("key_characters.html", "Key Characters", body_html, [], no_sidebar=True)
    (OUT_DIR / "key_characters.html").write_text(out, encoding="utf-8")


def build_character_pages() -> list:
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    characters = load_characters()
    build_key_characters_hub(characters)
    for ch in characters:
        build_character_subpage(ch)
    return characters


def auto_link_character_mentions(characters: list):
    """
    Hyperlink character mentions in prose across wiki pages (excluding FROZEN_FILES,
    search.html, key_characters.html, and each character's own page).
    """
    if not characters:
        return

    # Build alias -> slug lookup, longest alias first so full names win over short names
    alias_pairs = []
    for ch in characters:
        slug = ch["slug"]
        for alias in ch.get("aliases", [ch["name"]]):
            alias_pairs.append((alias, slug, ch["name"]))
    alias_pairs.sort(key=lambda x: len(x[0]), reverse=True)

    alias_to_info = {a.lower(): (slug, full_name) for a, slug, full_name in alias_pairs}
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(a) for a, _, _ in alias_pairs) + r")\b"
    )

    skip_tags = {"a", "script", "style", "code", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "title"}

    def process_file(html_path: Path, href_prefix: str, own_slug: str = ""):
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            return 0

        # Unwrap any previous auto-links first so re-running is 100% idempotent
        for old_a in main_el.find_all("a", class_="char-link"):
            old_a.unwrap()

        links_added = 0
        # Collect text nodes first so modifying DOM doesn't confuse iterator
        text_nodes = [
            node for node in main_el.descendants
            if isinstance(node, NavigableString) and str(node).strip()
        ]

        for node in text_nodes:
            # Skip disallowed ancestor tags or hero/breadcrumb/infobox-header containers
            blocked = False
            for parent in node.parents:
                if not isinstance(parent, Tag):
                    continue
                if parent.name in skip_tags:
                    blocked = True
                    break
                p_classes = set(parent.get("class") or [])
                if p_classes & {"breadcrumb", "infobox-header", "page-hero", "carousel-caption"}:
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
                if m.start() > last_end:
                    parts.append(NavigableString(raw_str[last_end:m.start()]))
                a_tag = soup.new_tag(
                    "a",
                    href=f"{href_prefix}{slug}.html",
                    attrs={"class": "char-link", "title": f"View {full_name} character wiki"},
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
    for html_path in sorted(OUT_DIR.glob("*.html")):
        if html_path.name in FROZEN_FILES or html_path.name in ("search.html", "key_characters.html"):
            continue
        total_links += process_file(html_path, "characters/")

    for char_path in sorted(CHARACTERS_DIR.glob("*.html")):
        total_links += process_file(char_path, "", own_slug=char_path.stem)

    return total_links


def sync_navigation_and_crosslinks():
    """Update header nav across all non-frozen pages, plus quick-cards on index.html and chronicle links on heroes_of_athendria.html."""
    for html_path in sorted(OUT_DIR.glob("*.html")):
        filename = html_path.name
        if filename in FROZEN_FILES:
            continue
        text = html_path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(text, "html.parser")

        nav = soup.find("nav", id="siteNav")
        if nav:
            nav.clear()
            nav_frag = BeautifulSoup(render_nav_links(filename), "html.parser")
            for child in list(nav_frag.children):
                nav.append(child)

        if filename == "index.html":
            grid = soup.find("section", class_="quick-grid")
            if grid:
                existing_hrefs = {a.get("href") for a in grid.find_all("a")}
                additions = [
                    (
                        "key_characters.html",
                        "Key Characters",
                        "Wiki dossiers, artwork galleries, stats, and backstories for PCs and key NPCs.",
                    ),
                    (
                        "heroes_of_harmstead_summary.html",
                        "Heroes of Harmstead Chronicle",
                        "Annals of Adventure for the Gateholders, from Brooksburg to Yoria.",
                    ),
                    (
                        "greymoore_gang_summary.html",
                        "Greymoore Gang Chronicle",
                        "The galavanting adventures across Ikesh, the Underdark, and beyond.",
                    ),
                    (
                        "notton_adventure_summary.html",
                        "The Notton Adventure Chronicle",
                        "Three heroes trapped in a time loop fight to save the town of Notton and return it to Athendria.",
                    ),
                ]
                for href, title, desc in additions:
                    if href not in existing_hrefs:
                        card_html = f'<a class="quick-card" href="{href}"><h3>{html.escape(title)}</h3><p>{html.escape(desc)}</p></a>'
                        grid.append(BeautifulSoup(card_html, "html.parser").a)

        if filename == "heroes_of_athendria.html":
            link_map = {
                "capable": ("capable_crew_summary.html", "Read Capable Crew Chronicle →"),
                "gateholders": ("heroes_of_harmstead_summary.html", "Read Heroes of Harmstead Chronicle →"),
                "harmstead": ("heroes_of_harmstead_summary.html", "Read Heroes of Harmstead Chronicle →"),
                "greymoore": ("greymoore_gang_summary.html", "Read Greymoore Gang Chronicle →"),
                "graymoore": ("greymoore_gang_summary.html", "Read Greymoore Gang Chronicle →"),
            }
            for bar in soup.find_all("div", class_="section-heading-bar"):
                if bar.find("a", class_="chronicle-link"):
                    continue
                h2 = bar.find("h2")
                if not h2:
                    continue
                low = h2.get_text(" ").lower()
                for key, (href, label) in link_map.items():
                    if key in low:
                        a_tag = soup.new_tag("a", href=href, attrs={"class": "chronicle-link"})
                        a_tag.string = label
                        bar.append(a_tag)
                        break

        if filename in (
            "capable_crew_summary.html",
            "heroes_of_harmstead_summary.html",
            "greymoore_gang_summary.html",
            "notton_adventure_summary.html",
        ):
            main_el = soup.find("main", class_="main-content")
            if main_el:
                for img in main_el.find_all("img"):
                    classes = img.get("class") or []
                    if "illustration" not in classes:
                        classes.append("illustration")
                        img["class"] = classes
                    if img.has_attr("style"):
                        del img["style"]
                    if not img.has_attr("loading"):
                        img["loading"] = "lazy"

        html_path.write_text(str(soup), encoding="utf-8")


def rebuild_search_index():
    """Index all HTML pages in OUT_DIR and characters/ (excluding search.html) into assets/search-index.js."""
    entries = []
    all_pages = [(p, p.name) for p in sorted(OUT_DIR.glob("*.html"))]
    if CHARACTERS_DIR.exists():
        all_pages.extend((p, f"characters/{p.name}") for p in sorted(CHARACTERS_DIR.glob("*.html")))

    for html_path, rel_page in all_pages:
        if rel_page == "search.html":
            continue
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            continue

        if rel_page.startswith("characters/"):
            h1 = main_el.find("h1")
            char_name = clean_whitespace(h1.get_text(" ")) if h1 else html_path.stem.title()
            article_el = main_el.find("div", class_="wiki-article") or main_el
            entries.append({
                "page": rel_page,
                "pageTitle": "Key Characters",
                "title": char_name,
                "anchor": "overview",
                "content": clean_whitespace(article_el.get_text(" ", strip=True))[:3000],
            })
            continue

        page_title = PAGE_TITLES.get(rel_page, rel_page.replace(".html", "").replace("_", " ").title())

        # 1) Index .entry-card items (continents, gods, guilds, races, dragons, heroes)
        cards = main_el.find_all(class_="entry-card")
        if cards:
            overview = main_el.find(id="continent-overview") or main_el.find(id="pantheon-overview")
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
                htext = clean_whitespace(h.get_text(" ", strip=True))
                hid = h.get("id", "")
                ctext = clean_whitespace(card.get_text(" ", strip=True))
                entries.append({
                    "page": rel_page,
                    "pageTitle": page_title,
                    "title": htext,
                    "anchor": hid,
                    "content": ctext[:3000],
                })
        else:
            # 2) Index heading-based content pages (index, history, campaign chronicles)
            headings = main_el.find_all(["h1", "h2", "h3"])
            for h in headings:
                if h.find_parent(class_="page-hero") or h.find_parent(class_="quick-grid"):
                    continue
                htext = clean_whitespace(h.get_text(" ", strip=True))
                if not htext:
                    continue
                hid = h.get("id", "")
                if not hid and h.parent and h.parent.get("id"):
                    hid = h.parent.get("id")
                chunk_parts = []
                sib = h.find_next_sibling()
                while sib and not (isinstance(sib, Tag) and sib.name in ("h1", "h2", "h3")):
                    if isinstance(sib, Tag):
                        chunk_parts.append(sib.get_text(" ", strip=True))
                    sib = sib.find_next_sibling()
                ctext = clean_whitespace(" ".join(chunk_parts))
                entries.append({
                    "page": rel_page,
                    "pageTitle": page_title,
                    "title": htext,
                    "anchor": hid,
                    "content": ctext[:3000],
                })

    js_path = OUT_DIR / "assets" / "search-index.js"
    payload = json.dumps(entries, ensure_ascii=False)
    js_path.write_text(f"window.ATHENDRIA_SEARCH_INDEX = {payload};\n", encoding="utf-8")
    return len(entries)


def main():
    if "heroes_of_harmstead_summary.html" not in FROZEN_FILES:
        build_gmbinder_chronicle_page(
            SOURCES_DIR / "Heroes of Harmstead Summary.txt",
            "heroes_of_harmstead_summary.html",
            "Heroes of Harmstead Summary",
            "The Heroes of Harmstead — Campaign Summary",
            "Annals of Adventure for the Gateholders: party backstories, Parts I–VI, personal quests, and campaign statistics.",
        )
    if "greymoore_gang_summary.html" not in FROZEN_FILES:
        build_gmbinder_chronicle_page(
            SOURCES_DIR / "Greymoore Gang Summary.txt",
            "greymoore_gang_summary.html",
            "Greymoore Gang Summary",
            "The Greymoore Gang — Campaign Summary",
            "A firsthand account of the galavanting adventures of four rising heroes across the continent of Ikesh and beyond.",
        )
    characters = build_character_pages()
    sync_navigation_and_crosslinks()
    linked = auto_link_character_mentions(characters)
    indexed = rebuild_search_index()
    total_pages = len(list(OUT_DIR.glob("*.html"))) + len(list(CHARACTERS_DIR.glob("*.html")))
    print(f"Built {len(characters)} character pages, synced {total_pages} total pages, added {linked} character cross-links, indexed {indexed} sections.")


if __name__ == "__main__":
    main()
