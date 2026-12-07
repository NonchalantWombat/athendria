"""
Athendria Wiki Standalone Updater & Chronicle Builder
Builds GM Binder campaign chronicles from sources/, syncs site-wide navigation
and cross-links across all HTML pages, and regenerates assets/search-index.js.
"""

import html
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, Tag

OUT_DIR = Path(__file__).resolve().parent
SOURCES_DIR = OUT_DIR / "sources"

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


def render_nav_links(active_page: str) -> str:
    links_html = []
    for href, label, dot_cls in NAV_ITEMS:
        active = " active" if href == active_page else ""
        dot = f'<span class="nav-dot {dot_cls}"></span>' if dot_cls else ""
        links_html.append(
            f'<a class="nav-link{active}" href="{href}">{dot}{html.escape(label)}</a>'
        )
    return "".join(links_html)


def render_header(active_page: str) -> str:
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="index.html">
      <span class="brand-mark">A</span>
      <span>Athendria</span>
    </a>
    <button id="navToggle" class="nav-toggle" aria-label="Toggle navigation" aria-expanded="false">☰</button>
    <nav id="siteNav" class="site-nav" aria-label="Primary navigation">
      {render_nav_links(active_page)}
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


def sync_navigation_and_crosslinks():
    """Update header nav across all pages, plus quick-cards on index.html and chronicle links on heroes_of_athendria.html."""
    for html_path in sorted(OUT_DIR.glob("*.html")):
        filename = html_path.name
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
    """Index all HTML pages in OUT_DIR (excluding search.html) into assets/search-index.js."""
    entries = []
    for html_path in sorted(OUT_DIR.glob("*.html")):
        filename = html_path.name
        if filename == "search.html":
            continue
        page_title = PAGE_TITLES.get(filename, filename.replace(".html", "").replace("_", " ").title())
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        main_el = soup.find("main", class_="main-content")
        if not main_el:
            continue

        # 1) Index .entry-card items (continents, gods, guilds, races, dragons, heroes)
        cards = main_el.find_all(class_="entry-card")
        if cards:
            # Also capture overview card if present
            overview = main_el.find(id="continent-overview") or main_el.find(id="pantheon-overview")
            if overview:
                ov_text = clean_whitespace(overview.get_text(" ", strip=True))
                if ov_text:
                    entries.append({
                        "page": filename,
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
                    "page": filename,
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
                    "page": filename,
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
    build_gmbinder_chronicle_page(
        SOURCES_DIR / "Heroes of Harmstead Summary.txt",
        "heroes_of_harmstead_summary.html",
        "Heroes of Harmstead Summary",
        "The Heroes of Harmstead — Campaign Summary",
        "Annals of Adventure for the Gateholders: party backstories, Parts I–VI, personal quests, and campaign statistics.",
    )
    build_gmbinder_chronicle_page(
        SOURCES_DIR / "Greymoore Gang Summary.txt",
        "greymoore_gang_summary.html",
        "Greymoore Gang Summary",
        "The Greymoore Gang — Campaign Summary",
        "A firsthand account of the galavanting adventures of four rising heroes across the continent of Ikesh and beyond.",
    )
    sync_navigation_and_crosslinks()
    indexed = rebuild_search_index()
    print(f"Updated all {len(list(OUT_DIR.glob('*.html')))} pages and indexed {indexed} searchable sections.")


if __name__ == "__main__":
    main()
