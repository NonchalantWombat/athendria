"""Verify Athendria Wiki integrity: unmatched asset folders, HTML links, local images, and search index."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote
from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent
EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}

# 1. Check unmatched image folders
for cat, jp in [
    ("Characters", OUT / "characters" / "characters.json"),
    ("Villains", OUT / "villains" / "villains.json"),
    ("Gods", OUT / "gods" / "gods.json"),
    ("Races", OUT / "races" / "races.json"),
    ("Items", OUT / "items" / "items.json"),
]:
    entries = json.loads(jp.read_text(encoding="utf-8"))
    mapped = {e.get("imageFolder") or e["slug"] for e in entries}
    d = OUT / "Images" / cat
    unmatched = [
        sub.name
        for sub in sorted(d.iterdir())
        if sub.is_dir()
        and any(f.is_file() and f.suffix.lower() in EXTS for f in sub.iterdir())
        and sub.name not in mapped
    ]
    print(f"{cat}: {len(entries)} entries | unmatched folders: {unmatched}")

# 2. Verify all HTML links, local images, and search index
all_html = sorted(OUT.glob("*.html"))
for sub in ("characters", "villains", "gods", "races", "items"):
    all_html.extend(sorted((OUT / sub).glob("*.html")))

exact_files = {p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file()}
page_ids = {}
for p in all_html:
    rel = p.relative_to(OUT).as_posix()
    soup = BeautifulSoup(p.read_text(encoding="utf-8", errors="replace"), "html.parser")
    page_ids[rel] = {el["id"] for el in soup.find_all(id=True)}

broken_links = []
missing_imgs = []
for p in all_html:
    rel = p.relative_to(OUT).as_posix()
    soup = BeautifulSoup(p.read_text(encoding="utf-8", errors="replace"), "html.parser")
    for img in soup.find_all("img"):
        src = (img.get("src") or "").strip()
        if not src or src.startswith(("http://", "https://", "data:")):
            continue
        clean = unquote(src.split("?")[0].split("#")[0]).lstrip("/")
        target = (OUT / clean).resolve() if src.startswith("/") else (p.parent / clean).resolve()
        try:
            trel = target.relative_to(OUT.resolve()).as_posix()
        except ValueError:
            missing_imgs.append((rel, src))
            continue
        if trel not in exact_files:
            missing_imgs.append((rel, src))
    if rel == "heroes_of_harmstead_summary.html":
        continue
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith(("http://", "https://", "mailto:", "javascript:")):
            continue
        if href.startswith("#"):
            tid = href[1:]
            if tid and tid not in page_ids[rel]:
                broken_links.append((rel, href, "missing local anchor"))
        else:
            fp, _, frag = href.partition("#")
            fp = fp.split("?")[0]
            try:
                trel = (p.parent / fp).resolve().relative_to(OUT.resolve()).as_posix()
            except ValueError:
                broken_links.append((rel, href, "outside root"))
                continue
            if trel not in page_ids:
                broken_links.append((rel, href, f"missing page {trel}"))
            elif frag and frag not in page_ids[trel]:
                broken_links.append((rel, href, f"missing anchor #{frag} in {trel}"))

idx_raw = (OUT / "assets" / "search-index.js").read_text(encoding="utf-8")
entries = json.loads(
    re.sub(r"^window\.ATHENDRIA_SEARCH_INDEX\s*=\s*", "", idx_raw).rstrip(";\n ")
)
broken_search = [
    (e["page"], e["anchor"])
    for e in entries
    if e["page"] not in page_ids or (e["anchor"] and e["anchor"] not in page_ids[e["page"]])
]

print(
    f"Total HTML pages: {len(all_html)} | Broken links: {len(broken_links)} | "
    f"Missing local imgs: {len(missing_imgs)} | Search entries: {len(entries)} "
    f"(broken: {len(broken_search)})"
)
for b in broken_links[:10]:
    print("  BROKEN LINK:", b)
for m in missing_imgs[:10]:
    print("  MISSING IMG:", m)

if broken_links or missing_imgs or broken_search:
    sys.exit(1)
