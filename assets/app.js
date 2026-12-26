/* ==========================================================================
   Athendria Wiki — Navigation, Search, Interactive Maps & Utilities
   ========================================================================== */

(function () {
  "use strict";

  const ROOT_PREFIX = window.ATHENDRIA_ROOT_PREFIX || "";

  /* ---------- Theme Toggle ---------- */
  const THEME_KEY = "athendria-theme";
  const rootEl = document.documentElement;
  const savedTheme = localStorage.getItem(THEME_KEY);
  if (savedTheme === "dark") {
    rootEl.setAttribute("data-theme", "dark");
  }

  function initThemeToggle() {
    const btn = document.getElementById("themeToggle");
    if (!btn) return;
    const syncIcon = () => {
      const isDark = rootEl.getAttribute("data-theme") === "dark";
      btn.textContent = isDark ? "☀" : "☾";
      btn.title = isDark ? "Switch to light theme" : "Switch to dark theme";
    };
    syncIcon();
    btn.addEventListener("click", () => {
      const isDark = rootEl.getAttribute("data-theme") === "dark";
      if (isDark) {
        rootEl.removeAttribute("data-theme");
        localStorage.setItem(THEME_KEY, "light");
      } else {
        rootEl.setAttribute("data-theme", "dark");
        localStorage.setItem(THEME_KEY, "dark");
      }
      syncIcon();
    });
  }

  /* ---------- Desktop Hover-Intent Dropdowns ---------- */
  function initNavDropdowns() {
    const groups = Array.from(document.querySelectorAll(".nav-group"));
    if (!groups.length) return;
    groups.forEach((group) => {
      let closeTimer = null;
      group.addEventListener("mouseenter", () => {
        if (closeTimer) {
          clearTimeout(closeTimer);
          closeTimer = null;
        }
        groups.forEach((other) => {
          if (other !== group) other.classList.remove("open");
        });
        group.classList.add("open");
      });
      group.addEventListener("mouseleave", () => {
        closeTimer = setTimeout(() => {
          group.classList.remove("open");
        }, 200);
      });
    });
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".nav-group")) {
        groups.forEach((g) => g.classList.remove("open"));
      }
    });
  }

  /* ---------- Mobile Nav ---------- */
  function initMobileNav() {
    const toggle = document.getElementById("navToggle");
    const nav = document.getElementById("siteNav");
    if (!toggle || !nav) return;
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }

  /* ---------- Search Helpers ---------- */
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function highlightTerms(text, terms) {
    if (!terms.length) return escapeHtml(text);
    const pattern = new RegExp("(" + terms.map(escapeRegex).join("|") + ")", "gi");
    return escapeHtml(text).replace(pattern, "<mark>$1</mark>");
  }

  function buildSnippet(text, terms, maxLen) {
    maxLen = maxLen || 190;
    const clean = (text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "";
    const lower = clean.toLowerCase();
    let bestIdx = -1;
    for (const t of terms) {
      const idx = lower.indexOf(t);
      if (idx !== -1 && (bestIdx === -1 || idx < bestIdx)) {
        bestIdx = idx;
      }
    }
    if (bestIdx === -1) {
      return clean.length > maxLen ? clean.slice(0, maxLen) + "…" : clean;
    }
    const start = Math.max(0, bestIdx - 55);
    const end = Math.min(clean.length, start + maxLen);
    let slice = clean.slice(start, end);
    if (start > 0) slice = "…" + slice;
    if (end < clean.length) slice = slice + "…";
    return slice;
  }

  function runSearch(rawQuery, pageFilter) {
    const index = window.ATHENDRIA_SEARCH_INDEX || [];
    const query = (rawQuery || "").trim().toLowerCase();
    if (!query) return [];
    const terms = query.split(/\s+/).filter(Boolean);

    const scored = [];
    for (const entry of index) {
      if (pageFilter && entry.page !== pageFilter) continue;
      const titleLow = (entry.title || "").toLowerCase();
      const pageTitleLow = (entry.pageTitle || "").toLowerCase();
      const contentLow = (entry.content || "").toLowerCase();
      const haystack = titleLow + " " + pageTitleLow + " " + contentLow;

      let matchedTerms = 0;
      let score = 0;

      if (titleLow === query) score += 120;
      else if (titleLow.includes(query)) score += 60;
      if (contentLow.includes(query)) score += 25;

      for (const t of terms) {
        if (haystack.includes(t)) {
          matchedTerms++;
          if (titleLow.includes(t)) score += 30;
          if (pageTitleLow.includes(t)) score += 8;
          // Count up to 5 occurrences in body
          let pos = 0;
          let hits = 0;
          while (hits < 5 && (pos = contentLow.indexOf(t, pos)) !== -1) {
            hits++;
            pos += t.length;
          }
          score += hits * 4;
        }
      }

      if (matchedTerms === terms.length && score > 0) {
        scored.push({ entry, score, terms });
      }
    }

    scored.sort((a, b) => b.score - a.score);
    return scored;
  }

  /* ---------- Header Live Search ---------- */
  function initHeaderSearch() {
    const form = document.getElementById("globalSearchForm");
    const input = document.getElementById("globalSearchInput");
    const dropdown = document.getElementById("searchDropdown");
    if (!form || !input || !dropdown) return;

    let activeIndex = -1;

    function closeDropdown() {
      dropdown.classList.remove("open");
      activeIndex = -1;
    }

    function renderDropdown(query) {
      const q = query.trim();
      if (q.length < 2) {
        closeDropdown();
        return;
      }
      const results = runSearch(q);
      if (!results.length) {
        dropdown.innerHTML = `<div class="search-empty">No matches for <strong>${escapeHtml(q)}</strong>.</div>`;
        dropdown.classList.add("open");
        return;
      }
      const top = results.slice(0, 8);
      const html = top
        .map(({ entry, terms }) => {
          const url = ROOT_PREFIX + (entry.anchor ? `${entry.page}#${entry.anchor}` : entry.page);
          const snippet = buildSnippet(entry.content, terms, 140);
          return `
            <a class="search-dropdown-item" href="${url}">
              <div class="search-item-meta">
                <span class="search-item-title">${highlightTerms(entry.title, terms)}</span>
                <span class="search-page-badge">${escapeHtml(entry.pageTitle)}</span>
              </div>
              ${snippet ? `<div class="search-item-snippet">${highlightTerms(snippet, terms)}</div>` : ""}
            </a>
          `;
        })
        .join("");
      const footer = `<a class="search-dropdown-footer" href="${ROOT_PREFIX}search.html?q=${encodeURIComponent(q)}">View all ${results.length} result${results.length === 1 ? "" : "s"} across Athendria →</a>`;
      dropdown.innerHTML = html + footer;
      dropdown.classList.add("open");
      activeIndex = -1;
    }

    input.addEventListener("input", () => renderDropdown(input.value));
    input.addEventListener("focus", () => {
      if (input.value.trim().length >= 2) renderDropdown(input.value);
    });

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (q) {
        window.location.href = `${ROOT_PREFIX}search.html?q=${encodeURIComponent(q)}`;
      }
    });

    input.addEventListener("keydown", (e) => {
      const items = dropdown.querySelectorAll("a");
      if (!dropdown.classList.contains("open") || !items.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        activeIndex = (activeIndex + 1) % items.length;
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activeIndex = (activeIndex - 1 + items.length) % items.length;
      } else if (e.key === "Enter" && activeIndex >= 0) {
        e.preventDefault();
        items[activeIndex].click();
        return;
      } else if (e.key === "Escape") {
        closeDropdown();
        input.blur();
        return;
      }
      items.forEach((el, idx) => el.classList.toggle("selected", idx === activeIndex));
    });

    dropdown.addEventListener("click", (e) => {
      const link = e.target.closest("a.search-dropdown-item");
      if (!link) return;
      try {
        const dest = new URL(link.href, window.location.href);
        if (dest.pathname === window.location.pathname && dest.hash) {
          closeDropdown();
          const targetId = decodeURIComponent(dest.hash.slice(1));
          if (window.location.hash === dest.hash) {
            e.preventDefault();
          }
          if (typeof window.__athendriaScrollToHash === "function") {
            window.__athendriaScrollToHash(targetId);
          }
        }
      } catch (_) {}
    });

    document.addEventListener("click", (e) => {
      if (!form.contains(e.target) && !dropdown.contains(e.target)) {
        closeDropdown();
      }
    });

    document.addEventListener("keydown", (e) => {
      const tag = (document.activeElement && document.activeElement.tagName) || "";
      const typing = tag === "INPUT" || tag === "TEXTAREA";
      if ((e.key === "/" && !typing) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        input.focus();
        input.select();
      }
    });
  }

  /* ---------- Dedicated search.html Page ---------- */
  function initSearchPage() {
    const container = document.getElementById("searchPageResults");
    const pageForm = document.getElementById("searchPageForm");
    const pageInput = document.getElementById("searchPageInput");
    const filtersEl = document.getElementById("searchPageFilters");
    const summaryEl = document.getElementById("searchPageSummary");
    if (!container || !pageForm || !pageInput) return;

    const params = new URLSearchParams(window.location.search);
    let currentQuery = params.get("q") || "";
    let currentFilter = params.get("page") || "";
    pageInput.value = currentQuery;

    function render() {
      const q = currentQuery.trim();
      if (!q) {
        summaryEl.textContent = "Enter a keyword above to search across all continents, deities, guilds, races, dragons, history, and campaign logs.";
        filtersEl.innerHTML = "";
        container.innerHTML = "";
        return;
      }

      const allResults = runSearch(q, "");
      const countsByPage = {};
      for (const r of allResults) {
        const key = r.entry.page;
        if (!countsByPage[key]) {
          countsByPage[key] = { title: r.entry.pageTitle, count: 0 };
        }
        countsByPage[key].count++;
      }

      const filtered = currentFilter
        ? allResults.filter((r) => r.entry.page === currentFilter)
        : allResults;

      summaryEl.innerHTML = `Found <strong>${filtered.length}</strong> match${filtered.length === 1 ? "" : "es"} for <strong>"${escapeHtml(q)}"</strong>${currentFilter && countsByPage[currentFilter] ? ` in ${escapeHtml(countsByPage[currentFilter].title)}` : " across all pages"}.`;

      // Render page filter chips
      const chips = [
        `<button type="button" class="filter-chip ${!currentFilter ? "active" : ""}" data-page="">All (${allResults.length})</button>`
      ];
      Object.entries(countsByPage)
        .sort((a, b) => b[1].count - a[1].count)
        .forEach(([page, info]) => {
          chips.push(
            `<button type="button" class="filter-chip ${currentFilter === page ? "active" : ""}" data-page="${page}">${escapeHtml(info.title)} (${info.count})</button>`
          );
        });
      filtersEl.innerHTML = allResults.length ? chips.join("") : "";
      filtersEl.querySelectorAll(".filter-chip").forEach((btn) => {
        btn.addEventListener("click", () => {
          currentFilter = btn.getAttribute("data-page") || "";
          render();
        });
      });

      if (!filtered.length) {
        container.innerHTML = `<div class="content-card"><p>No entries matched <strong>${escapeHtml(q)}</strong>. Try a shorter or broader keyword (e.g., <em>Baharda</em>, <em>Crystallia</em>, <em>Reznor</em>, <em>Syvleth</em>, <em>Janos</em>).</p></div>`;
        return;
      }

      container.innerHTML = filtered
        .map(({ entry, terms }) => {
          const url = entry.anchor ? `${entry.page}#${entry.anchor}` : entry.page;
          const snippet = buildSnippet(entry.content, terms, 240);
          return `
            <a class="search-result-card" href="${url}">
              <div class="search-item-meta">
                <h3>${highlightTerms(entry.title, terms)}</h3>
                <span class="search-page-badge">${escapeHtml(entry.pageTitle)}</span>
              </div>
              ${snippet ? `<p>${highlightTerms(snippet, terms)}</p>` : ""}
            </a>
          `;
        })
        .join("");
    }

    pageForm.addEventListener("submit", (e) => {
      e.preventDefault();
      currentQuery = pageInput.value;
      currentFilter = "";
      const newUrl = `search.html?q=${encodeURIComponent(currentQuery.trim())}`;
      window.history.replaceState(null, "", newUrl);
      render();
    });

    pageInput.addEventListener("input", () => {
      currentQuery = pageInput.value;
      render();
    });

    render();
  }

  /* ---------- Interactive Continent Maps ---------- */
  function initInteractiveMap() {
    const mapStage = document.querySelector(".map-stage");
    if (!mapStage || !window.ATHENDRIA_MAP_DATA) return;

    const { infoText, sectionMap } = window.ATHENDRIA_MAP_DATA;
    const tooltip = document.getElementById("mapTooltip");
    const statusEl = document.getElementById("mapStatus");

    function slugify(s) {
      return String(s || "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-|-$/g, "");
    }

    function findTargetElement(pathId) {
      const mapped = sectionMap && sectionMap[pathId];
      if (mapped) {
        const direct = document.getElementById(mapped);
        if (direct) return direct;
        const lower = document.getElementById(mapped.toLowerCase());
        if (lower) return lower;
      }
      // Fallback: match against all headings with IDs by slug
      const label = (infoText && infoText[pathId]) || pathId;
      const candidates = [
        "section-" + slugify(pathId),
        "section-" + slugify(label),
        slugify(pathId),
        slugify(label)
      ];
      for (const c of candidates) {
        const el = document.getElementById(c);
        if (el) return el;
      }
      // Fuzzy substring match on heading text
      const cleanLabel = label.toLowerCase().trim();
      const headings = document.querySelectorAll(".main-content h2[id], .main-content h3[id]");
      for (const h of headings) {
        const hText = h.textContent.toLowerCase();
        if (hText.includes(cleanLabel) || cleanLabel.includes(hText.split("(")[0].trim())) {
          return h;
        }
      }
      return null;
    }

    mapStage.querySelectorAll("svg path").forEach((path) => {
      const label = (infoText && infoText[path.id]) || path.id.replace(/[-_]/g, " ");
      path.addEventListener("mousemove", (e) => {
        if (!tooltip) return;
        tooltip.textContent = label;
        tooltip.style.display = "block";
        tooltip.style.left = e.clientX + 14 + "px";
        tooltip.style.top = e.clientY + 14 + "px";
      });
      path.addEventListener("mouseleave", () => {
        if (tooltip) tooltip.style.display = "none";
      });
      path.addEventListener("click", () => {
        const target = findTargetElement(path.id);
        if (target) {
          const card = target.closest(".entry-card") || target;
          card.scrollIntoView({ behavior: "smooth", block: "start" });
          card.classList.remove("search-target-highlight");
          void card.offsetWidth;
          card.classList.add("search-target-highlight");
          if (statusEl) statusEl.textContent = `Jumped to: ${label}`;
        } else {
          if (statusEl) statusEl.textContent = `${label} — no detailed locale entry written yet.`;
        }
      });
    });
  }

  /* ---------- List Sort & Filter Controls ---------- */
  function initListControls() {
    document.querySelectorAll("[data-sort-target]").forEach((btn) => {
      const targetId = btn.getAttribute("data-sort-target");
      const list = document.getElementById(targetId);
      if (!list) return;
      const originalOrder = Array.from(list.children);
      let sorted = false;

      btn.addEventListener("click", () => {
        sorted = !sorted;
        const items = sorted
          ? Array.from(list.children).sort((a, b) => {
              const ha = (a.querySelector("h2, h3") || a).textContent.trim();
              const hb = (b.querySelector("h2, h3") || b).textContent.trim();
              return ha.localeCompare(hb);
            })
          : originalOrder;
        items.forEach((item) => list.appendChild(item));
        btn.textContent = sorted ? "Restore Default Order" : "Sort A–Z";
      });
    });

    document.querySelectorAll("[data-filter-target]").forEach((input) => {
      const targetIds = input.getAttribute("data-filter-target").split(",").map((s) => s.trim());
      const catBtns = Array.from(document.querySelectorAll(`[data-list-category-target="${targetIds[0]}"]`));
      const countEl = document.getElementById("listCountLabel");
      let activeCat = "";

      function applyListFilter() {
        const q = input.value.trim().toLowerCase();
        let shown = 0;
        let total = 0;
        targetIds.forEach((id) => {
          const list = document.getElementById(id);
          if (!list) return;
          Array.from(list.children).forEach((item) => {
            total++;
            const itemCat = (item.getAttribute("data-org-type") || "").toLowerCase();
            const matchText = !q || item.textContent.toLowerCase().includes(q);
            const matchCat = !activeCat || itemCat === activeCat;
            const ok = matchText && matchCat;
            item.style.display = ok ? "" : "none";
            if (ok) shown++;
          });
        });
        if (countEl) {
          countEl.textContent = `Showing ${shown} of ${total} organizations`;
        }
      }

      input.addEventListener("input", applyListFilter);
      catBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
          activeCat = (btn.getAttribute("data-list-category-filter") || "").toLowerCase();
          catBtns.forEach((b) => b.classList.toggle("active", b === btn));
          applyListFilter();
        });
      });
      if (catBtns.length || countEl) applyListFilter();
    });
  }

  /* ---------- Image Lightbox ---------- */
  function initLightbox() {
    const lb = document.getElementById("imageLightbox");
    const lbImg = document.getElementById("lightboxImg");
    const lbCap = document.getElementById("lightboxCaption");
    if (!lb || !lbImg) return;

    document.querySelectorAll(".entry-card img, .content-card img, .carousel-slide img").forEach((img) => {
      img.addEventListener("click", () => {
        lbImg.src = img.src;
        lbImg.alt = img.alt || "";
        if (lbCap) lbCap.textContent = img.getAttribute("data-caption") || img.alt || "";
        lb.classList.add("open");
      });
    });

    lb.addEventListener("click", () => lb.classList.remove("open"));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") lb.classList.remove("open");
    });
  }

  /* ---------- Hash Navigation, Lazy-Image Layout-Shift Guard & Highlight ---------- */
  function initHashHighlight() {
    let activeCleanup = null;

    function scrollToHashTarget(rawId) {
      if (activeCleanup) {
        activeCleanup();
        activeCleanup = null;
      }
      if (!rawId) return;
      const el = document.getElementById(rawId);
      if (!el) return;
      const card = el.closest(".entry-card") || el;

      // Eagerly load all lazy images at or above the target so they don't shift layout piecemeal
      const mainEl = document.querySelector("main.main-content") || document.body;
      const allImgs = Array.from(mainEl.querySelectorAll("img"));
      const pendingImgs = [];
      for (const img of allImgs) {
        const pos = img.compareDocumentPosition(card);
        const isBeforeOrInside = Boolean(
          (pos & Node.DOCUMENT_POSITION_FOLLOWING) || card.contains(img)
        );
        if (isBeforeOrInside) {
          if (img.loading === "lazy") img.loading = "eager";
          if (!img.complete) pendingImgs.push(img);
        }
      }

      function snap() {
        const header = document.querySelector(".site-header");
        const offset = (header ? header.offsetHeight : 64) + 18;
        const top = card.getBoundingClientRect().top + window.scrollY - offset;
        window.scrollTo({ top: Math.max(0, top), behavior: "auto" });
      }

      function pulse() {
        card.classList.remove("search-target-highlight");
        void card.offsetWidth;
        card.classList.add("search-target-highlight");
      }

      snap();
      pulse();

      let userInteracted = false;
      let rafId = null;

      function scheduleSnap() {
        if (userInteracted) return;
        if (rafId) cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(() => {
          if (!userInteracted) snap();
        });
      }

      const stopTracking = () => {
        userInteracted = true;
        cleanup();
      };

      const onKeyCancel = (e) => {
        if (["ArrowDown", "ArrowUp", "PageDown", "PageUp", "Home", "End", " "].includes(e.key)) {
          stopTracking();
        }
      };

      let observer = null;
      if (typeof ResizeObserver !== "undefined" && mainEl) {
        observer = new ResizeObserver(scheduleSnap);
        observer.observe(mainEl);
      }

      pendingImgs.forEach((img) => {
        img.addEventListener("load", scheduleSnap, { once: true });
        img.addEventListener("error", scheduleSnap, { once: true });
      });

      window.addEventListener("load", scheduleSnap, { once: true });
      window.addEventListener("wheel", stopTracking, { passive: true, once: true });
      window.addEventListener("touchstart", stopTracking, { passive: true, once: true });
      window.addEventListener("keydown", onKeyCancel);

      const timer = setTimeout(cleanup, 3500);

      function cleanup() {
        clearTimeout(timer);
        if (rafId) cancelAnimationFrame(rafId);
        if (observer) observer.disconnect();
        window.removeEventListener("wheel", stopTracking);
        window.removeEventListener("touchstart", stopTracking);
        window.removeEventListener("keydown", onKeyCancel);
        if (activeCleanup === cleanup) activeCleanup = null;
      }

      activeCleanup = cleanup;
    }

    window.__athendriaScrollToHash = scrollToHashTarget;

    function handleCurrentHash() {
      if (!window.location.hash) return;
      const id = decodeURIComponent(window.location.hash.slice(1));
      scrollToHashTarget(id);
    }

    // Also guard in-page anchor clicks (TOC links, GM Binder TOC links, etc.)
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#"]');
      if (!a) return;
      const hash = a.getAttribute("href");
      if (!hash || hash === "#") return;
      const id = decodeURIComponent(hash.slice(1));
      if (!document.getElementById(id)) return;
      setTimeout(() => scrollToHashTarget(id), 0);
    });

    window.addEventListener("hashchange", handleCurrentHash);
    if (window.location.hash) {
      requestAnimationFrame(handleCurrentHash);
    }
  }

  /* ---------- Artwork Carousels ---------- */
  function initCarousels() {
    document.querySelectorAll("[data-carousel]").forEach((carousel) => {
      const slides = Array.from(carousel.querySelectorAll(".carousel-slide"));
      if (!slides.length) return;
      const dots = Array.from(carousel.querySelectorAll(".carousel-dot"));
      const captionEl = carousel.querySelector(".carousel-caption");
      const counterEl = carousel.querySelector(".carousel-counter");
      const prevBtn = carousel.querySelector(".carousel-btn.prev");
      const nextBtn = carousel.querySelector(".carousel-btn.next");
      let idx = 0;

      function show(newIdx) {
        idx = (newIdx + slides.length) % slides.length;
        slides.forEach((s, i) => s.classList.toggle("active", i === idx));
        dots.forEach((d, i) => d.classList.toggle("active", i === idx));
        const img = slides[idx].querySelector("img");
        if (captionEl && img) {
          captionEl.textContent = img.getAttribute("data-caption") || img.alt || "";
        }
        if (counterEl) {
          counterEl.textContent = `${idx + 1} / ${slides.length}`;
        }
      }

      if (prevBtn) prevBtn.addEventListener("click", () => show(idx - 1));
      if (nextBtn) nextBtn.addEventListener("click", () => show(idx + 1));
      dots.forEach((d, i) => d.addEventListener("click", () => show(i)));
      show(0);
    });
  }

  /* ---------- Wiki Directory Filters (Characters, Gods, Races, Magic Items) ---------- */
  function initCharacterDirectory() {
    const grid = document.getElementById("characterGrid");
    if (!grid) return;
    const searchInput = document.getElementById("charFilterInput");
    const roleBtns = Array.from(document.querySelectorAll("[data-role-filter]"));
    const labelBtns = Array.from(document.querySelectorAll("[data-label-filter]"));
    const campBtns = Array.from(document.querySelectorAll("[data-campaign-filter]"));
    const catBtns = Array.from(document.querySelectorAll("[data-category-filter]"));
    const countEl = document.getElementById("charCountLabel");
    const cards = Array.from(grid.querySelectorAll(".char-card"));
    const noun = grid.getAttribute("data-noun") || "character";

    let activeRole = "";
    let activeLabel = "";
    let activeCampaign = "";
    let activeCategory = "";

    function applyFilters() {
      const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      let shown = 0;

      // Sort cards: when a specific campaign filter is active, place Core Party PCs first,
      // then returning PCs making an NPC appearance / regular NPCs below them.
      const ordered = cards.slice().sort((a, b) => {
        const idxA = Number(a.getAttribute("data-orig-index") || 0);
        const idxB = Number(b.getAttribute("data-orig-index") || 0);
        if (!activeCampaign) return idxA - idxB;

        const rolesA = (a.getAttribute("data-role") || "").toLowerCase().split("|").filter(Boolean);
        const rolesB = (b.getAttribute("data-role") || "").toLowerCase().split("|").filter(Boolean);
        const coreA = (a.getAttribute("data-core-campaign") || "").toLowerCase();
        const coreB = (b.getAttribute("data-core-campaign") || "").toLowerCase();

        // Tier 0: Core party PC of the selected campaign
        // Tier 1: Returning PC appearing as NPC in the selected campaign
        // Tier 2: Regular NPC of the selected campaign
        // Tier 3: Villain of the selected campaign
        const tierOf = (roles, core) => {
          if (roles.includes("player character")) return core === activeCampaign ? 0 : 1;
          if (roles.includes("villain")) return 3;
          return 2;
        };
        const tierA = tierOf(rolesA, coreA);
        const tierB = tierOf(rolesB, coreB);
        if (tierA !== tierB) return tierA - tierB;
        return idxA - idxB;
      });

      ordered.forEach((card) => {
        grid.appendChild(card);
        const roles = (card.getAttribute("data-role") || "").toLowerCase().split("|").filter(Boolean);
        const core = (card.getAttribute("data-core-campaign") || "").toLowerCase();
        const labels = (card.getAttribute("data-labels") || "").toLowerCase().split("|").filter(Boolean);
        const camps = (card.getAttribute("data-campaigns") || "").toLowerCase().split("|").filter(Boolean);
        const cat = (card.getAttribute("data-category") || "").toLowerCase();
        const text = card.textContent.toLowerCase();
        const ok =
          (!q || text.includes(q)) &&
          (!activeRole || roles.includes(activeRole)) &&
          (!activeLabel || labels.includes(activeLabel)) &&
          (!activeCampaign || camps.includes(activeCampaign)) &&
          (!activeCategory || cat === activeCategory);
        card.style.display = ok ? "" : "none";

        // Update badge subtly when viewing a campaign where a past PC appears as an NPC
        const pcBadge = card.querySelector(".char-label-badge.player-character");
        if (pcBadge) {
          if (activeCampaign && core && core !== activeCampaign) {
            pcBadge.textContent = "NPC Appearance (Past PC)";
            pcBadge.classList.add("npc-appearance");
          } else {
            pcBadge.textContent = "Player Character";
            pcBadge.classList.remove("npc-appearance");
          }
        }
        if (ok) shown++;
      });
      if (countEl) {
        const plural = noun.endsWith("y") && !/[aeiou]y$/i.test(noun) ? `${noun.slice(0, -1)}ies` : `${noun}s`;
        countEl.textContent = `Showing ${shown} of ${cards.length} ${cards.length === 1 ? noun : plural}`;
      }
    }

    if (searchInput) searchInput.addEventListener("input", applyFilters);
    roleBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeRole = (btn.getAttribute("data-role-filter") || "").toLowerCase();
        roleBtns.forEach((b) => b.classList.toggle("active", b === btn));
        applyFilters();
      });
    });
    labelBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeLabel = (btn.getAttribute("data-label-filter") || "").toLowerCase();
        labelBtns.forEach((b) => b.classList.toggle("active", b === btn));
        applyFilters();
      });
    });
    campBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCampaign = (btn.getAttribute("data-campaign-filter") || "").toLowerCase();
        campBtns.forEach((b) => b.classList.toggle("active", b === btn));
        applyFilters();
      });
    });
    catBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCategory = (btn.getAttribute("data-category-filter") || "").toLowerCase();
        catBtns.forEach((b) => b.classList.toggle("active", b === btn));
        applyFilters();
      });
    });
    applyFilters();
  }

  /* ---------- Back to Top ---------- */
  function initBackToTop() {
    const btn = document.getElementById("backToTop");
    if (!btn) return;
    window.addEventListener("scroll", () => {
      btn.classList.toggle("visible", window.scrollY > 400);
    }, { passive: true });
    btn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  /* ---------- Home Page Random Discovery Spotlight & Velkian Calendar ---------- */
  function initHomeSpotlight() {
    const stage = document.getElementById("spotlightStage");
    const miniGrid = document.getElementById("spotlightMiniGrid");
    const dotsWrap = document.getElementById("spotlightDots");
    const pool = Array.isArray(window.ATHENDRIA_FEATURED) ? window.ATHENDRIA_FEATURED.slice() : [];
    if (!stage || !pool.length) return;

    function shuffle(arr) {
      const a = arr.slice();
      for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
      }
      return a;
    }

    let deck = [];
    let current = 0;
    let autoTimer = null;
    const SLIDE_COUNT = Math.min(8, pool.length);

    function pickDeck() {
      const shuffled = shuffle(pool);
      const picked = [];
      const seenCat = {};
      for (const item of shuffled) {
        const c = item.category || "";
        if ((seenCat[c] || 0) < 2) {
          picked.push(item);
          seenCat[c] = (seenCat[c] || 0) + 1;
        }
        if (picked.length >= SLIDE_COUNT + 3) break;
      }
      for (const item of shuffled) {
        if (picked.length >= SLIDE_COUNT + 3) break;
        if (!picked.includes(item)) picked.push(item);
      }
      deck = picked;
      current = 0;
      renderAll();
    }

    function renderStage() {
      const item = deck[current];
      if (!item) return;
      stage.className = `spotlight-stage ${item.theme || ""}`;
      stage.innerHTML = `
        <a class="spotlight-media" href="${escapeHtml(item.href)}">
          <img src="${escapeHtml(item.image)}" alt="${escapeHtml(item.title)}" loading="eager">
        </a>
        <div class="spotlight-body">
          <span class="spotlight-badge">${escapeHtml(item.category)}</span>
          <h3><a href="${escapeHtml(item.href)}">${escapeHtml(item.title)}</a></h3>
          ${item.subtitle ? `<p class="spotlight-sub">${escapeHtml(item.subtitle)}</p>` : ""}
          <p class="spotlight-summary">${escapeHtml(item.summary || "Explore this entry in the Athendria compendium.")}</p>
          <div class="spotlight-cta">
            <a class="btn btn-primary" href="${escapeHtml(item.href)}">Read Entry &rarr;</a>
          </div>
        </div>
      `;
      if (dotsWrap) {
        dotsWrap.querySelectorAll(".spotlight-dot").forEach((d, i) => d.classList.toggle("active", i === current));
      }
    }

    function renderAll() {
      if (dotsWrap) {
        dotsWrap.innerHTML = "";
        for (let i = 0; i < Math.min(SLIDE_COUNT, deck.length); i++) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "spotlight-dot" + (i === current ? " active" : "");
          btn.setAttribute("aria-label", `Spotlight ${i + 1}`);
          btn.addEventListener("click", () => {
            current = i;
            renderStage();
            resetAuto();
          });
          dotsWrap.appendChild(btn);
        }
      }
      renderStage();
      if (miniGrid) {
        const minis = deck.slice(SLIDE_COUNT, SLIDE_COUNT + 3);
        miniGrid.innerHTML = minis
          .map((m) => `
            <a class="spotlight-mini ${escapeHtml(m.theme || "")}" href="${escapeHtml(m.href)}">
              <div class="spotlight-mini-thumb">
                <img src="${escapeHtml(m.image)}" alt="${escapeHtml(m.title)}" loading="lazy">
              </div>
              <div class="spotlight-mini-info">
                <span class="spotlight-mini-cat">${escapeHtml(m.category)}</span>
                <strong>${escapeHtml(m.title)}</strong>
                ${m.subtitle ? `<small>${escapeHtml(m.subtitle)}</small>` : ""}
              </div>
            </a>
          `)
          .join("");
      }
    }

    function nextSlide() {
      const n = Math.min(SLIDE_COUNT, deck.length);
      current = (current + 1) % n;
      renderStage();
    }

    function prevSlide() {
      const n = Math.min(SLIDE_COUNT, deck.length);
      current = (current - 1 + n) % n;
      renderStage();
    }

    function resetAuto() {
      if (autoTimer) clearInterval(autoTimer);
      autoTimer = setInterval(nextSlide, 8000);
    }

    const prevBtn = document.getElementById("spotlightPrevBtn");
    const nextBtn = document.getElementById("spotlightNextBtn");
    const shufBtn = document.getElementById("spotlightShuffleBtn");
    const surpriseBtn = document.getElementById("heroSurpriseBtn");

    if (prevBtn) prevBtn.addEventListener("click", () => { prevSlide(); resetAuto(); });
    if (nextBtn) nextBtn.addEventListener("click", () => { nextSlide(); resetAuto(); });
    if (shufBtn) shufBtn.addEventListener("click", () => { pickDeck(); resetAuto(); });
    if (surpriseBtn) {
      surpriseBtn.addEventListener("click", () => {
        const rnd = pool[Math.floor(Math.random() * pool.length)];
        if (rnd && rnd.href) window.location.href = rnd.href;
      });
    }

    const section = document.getElementById("discover-athendria");
    if (section) {
      section.addEventListener("mouseenter", () => { if (autoTimer) clearInterval(autoTimer); });
      section.addEventListener("mouseleave", resetAuto);
    }

    pickDeck();
    resetAuto();
  }

  function initSeasonCalendar() {
    const grid = document.getElementById("velkianCalendarGrid");
    if (!grid) return;
    const tabs = Array.from(document.querySelectorAll(".season-tab"));
    const cards = Array.from(grid.querySelectorAll(".month-card"));

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        const season = tab.dataset.seasonFilter || "all";
        tabs.forEach((t) => t.classList.toggle("active", t === tab));
        cards.forEach((card) => {
          const match = season === "all" || card.dataset.season === season;
          card.classList.toggle("is-dimmed", !match);
        });
      });
    });

    grid.querySelectorAll("[data-festival-target]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const targetId = btn.dataset.festivalTarget;
        const el = document.getElementById(targetId);
        if (!el) return;
        el.scrollIntoView({ behavior: "smooth", block: "center" });
        el.classList.remove("search-target-highlight");
        void el.offsetWidth;
        el.classList.add("search-target-highlight");
      });
    });

    function toggleMonth(card) {
      const panel = card.querySelector(".cal-month-panel");
      const btn = card.querySelector(".month-expand-btn");
      if (!panel || !btn) return;
      const opening = panel.hasAttribute("hidden");
      // Collapse other expanded months to keep the calendar tidy
      cards.forEach((other) => {
        if (other !== card) {
          other.classList.remove("is-expanded");
          const op = other.querySelector(".cal-month-panel");
          const ob = other.querySelector(".month-expand-btn");
          if (op) op.setAttribute("hidden", "");
          if (ob) {
            ob.setAttribute("aria-expanded", "false");
            ob.textContent = "View 28 Days & Moons";
          }
        }
      });
      if (opening) {
        panel.removeAttribute("hidden");
        card.classList.add("is-expanded");
        btn.setAttribute("aria-expanded", "true");
        btn.textContent = "Hide Days";
      } else {
        panel.setAttribute("hidden", "");
        card.classList.remove("is-expanded");
        btn.setAttribute("aria-expanded", "false");
        btn.textContent = "View 28 Days & Moons";
      }
    }

    cards.forEach((card) => {
      const btn = card.querySelector(".month-expand-btn");
      if (btn) {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          toggleMonth(card);
        });
      }
      card.addEventListener("click", (e) => {
        if (e.target.closest("button") || e.target.closest(".cal-month-panel")) return;
        toggleMonth(card);
      });
    });
  }

  /* ---------- Campaign Summary Narrow Illustration Float-Right ---------- */
  function initCampaignIllustrationWrap() {
    if (!document.body.classList.contains("theme-campaign")) return;
    const imgs = Array.from(document.querySelectorAll(".content-card img.illustration"));
    if (!imgs.length) return;

    function getFloatTarget(img) {
      const parent = img.parentElement;
      if (parent && parent.tagName === "A" && parent.childElementCount === 1) {
        return parent;
      }
      return img;
    }

    function unwrapSoleImgParagraph(img) {
      const target = getFloatTarget(img);
      const parent = target.parentElement;
      if (!parent || parent.tagName !== "P") return;
      const hasOtherContent = Array.from(parent.childNodes).some((node) => {
        if (node === target) return false;
        if (node.nodeType === Node.TEXT_NODE) return node.textContent.trim().length > 0;
        return node.nodeType === Node.ELEMENT_NODE;
      });
      if (!hasOtherContent && parent.parentNode) {
        parent.parentNode.insertBefore(target, parent);
        parent.remove();
      }
    }

    function evaluateImage(img) {
      if (!img.complete || !img.naturalWidth || !img.naturalHeight) return;
      const card = img.closest(".content-card");
      if (!card) return;
      const cs = window.getComputedStyle(card);
      const padL = parseFloat(cs.paddingLeft) || 0;
      const padR = parseFloat(cs.paddingRight) || 0;
      const containerW = card.clientWidth - padL - padR;
      const target = getFloatTarget(img);
      if (containerW < 520) {
        target.classList.remove("illustration-float-right");
        return;
      }
      const styleMaxH = parseFloat(img.style.maxHeight) || 520;
      const styleMaxW = parseFloat(img.style.maxWidth) || containerW;
      const scale = Math.min(1, styleMaxH / img.naturalHeight, Math.min(styleMaxW, containerW) / img.naturalWidth);
      const renderedW = img.naturalWidth * scale;
      if (img.classList.contains("illustration-float-right") || renderedW < containerW * 0.5) {
        unwrapSoleImgParagraph(img);
        target.classList.add("illustration-float-right");
      } else {
        target.classList.remove("illustration-float-right");
      }
    }

    imgs.forEach((img) => {
      if (img.complete && img.naturalWidth > 0) {
        evaluateImage(img);
      } else {
        img.addEventListener("load", () => evaluateImage(img), { once: true });
      }
    });

    let resizeTimer = null;
    window.addEventListener("resize", () => {
      if (resizeTimer) clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        imgs.forEach(evaluateImage);
      }, 150);
    });
  }

  /* ---------- Multi-Image Card Auto-Cycle (Races Directory) ---------- */
  function initCardImageCycling() {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    const containers = Array.from(document.querySelectorAll(".char-card-media[data-cycle-interval]"));
    containers.forEach((box) => {
      const imgs = Array.from(box.querySelectorAll(".cycle-img"));
      if (imgs.length < 2) return;
      const ms = parseInt(box.getAttribute("data-cycle-interval"), 10) || 3000;
      let idx = 0;
      setInterval(() => {
        imgs[idx].classList.remove("active");
        idx = (idx + 1) % imgs.length;
        imgs[idx].classList.add("active");
      }, ms);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initThemeToggle();
    initNavDropdowns();
    initMobileNav();
    initHeaderSearch();
    initSearchPage();
    initInteractiveMap();
    initListControls();
    initLightbox();
    initCarousels();
    initHomeSpotlight();
    initSeasonCalendar();
    initCharacterDirectory();
    initCardImageCycling();
    initCampaignIllustrationWrap();
    initHashHighlight();
    initBackToTop();
  });
})();
