/* ==========================================================================
   Athendria Interactive Continent Atlas (FoundryVTT-Powered)
   Features: Pan & Zoom, Foundry Pins & Text Labels, Faction Filter Chips,
             Live Pin Search + Fly-To, Distance Ruler (Miles & Travel Time),
             Dynamic Scale Bar, Fullscreen, and Location Preview Drawer.
   ========================================================================== */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgEl(tag, attrs, parent) {
    const el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v !== undefined && v !== null) el.setAttribute(k, String(v));
      }
    }
    if (parent) parent.appendChild(el);
    return el;
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Crisp vector glyph paths centered at (0,0) in a -12..12 coordinate box
  function renderPinGlyph(g, kind, color) {
    const fill = color || "#d8a648";
    // Subtle dark halo ring for contrast against any terrain
    svgEl("circle", { cx: 0, cy: 0, r: 12.5, fill: "rgba(15, 21, 32, 0.72)", stroke: fill, "stroke-width": 1.6 }, g);

    if (kind === "star") {
      // Capital / Major City star
      svgEl("path", {
        d: "M 0,-9.5 L 2.7,-3.1 L 9.5,-2.5 L 4.2,2 L 5.9,8.8 L 0,5.2 L -5.9,8.8 L -4.2,2 L -9.5,-2.5 L -2.7,-3.1 Z",
        fill: fill,
        stroke: "#101622",
        "stroke-width": 1.1,
        "stroke-linejoin": "round",
      }, g);
    } else if (kind === "diamond") {
      // Region / Landmark / Point of Interest
      svgEl("path", {
        d: "M 0,-9 L 8.5,0 L 0,9 L -8.5,0 Z",
        fill: fill,
        stroke: "#101622",
        "stroke-width": 1.2,
      }, g);
      svgEl("circle", { cx: 0, cy: 0, r: 2.5, fill: "#101622" }, g);
    } else if (kind === "caldera") {
      // Volcano / Mountain / Peak
      svgEl("path", {
        d: "M -9,7 L -2.5,-7 L 2.5,-7 L 9,7 Z",
        fill: fill,
        stroke: "#101622",
        "stroke-width": 1.2,
        "stroke-linejoin": "round",
      }, g);
      svgEl("path", { d: "M -2.5,-7 L 0,-4.5 L 2.5,-7", fill: "none", stroke: "#101622", "stroke-width": 1.3 }, g);
    } else if (kind === "pyramid") {
      // Temple / Pagoda / Ruin / Tower
      svgEl("path", {
        d: "M 0,-9 L 9,7 L -9,7 Z",
        fill: fill,
        stroke: "#101622",
        "stroke-width": 1.2,
        "stroke-linejoin": "round",
      }, g);
      svgEl("line", { x1: -5, y1: 1, x2: 5, y2: 1, stroke: "#101622", "stroke-width": 1.2 }, g);
    } else if (kind === "skull") {
      // Danger / Ruins / Monster Lair
      svgEl("circle", { cx: 0, cy: -1.5, r: 6.5, fill: fill, stroke: "#101622", "stroke-width": 1.2 }, g);
      svgEl("rect", { x: -3.5, y: 3.5, width: 7, height: 4, rx: 1, fill: fill, stroke: "#101622", "stroke-width": 1.1 }, g);
      svgEl("circle", { cx: -2.4, cy: -2, r: 1.5, fill: "#101622" }, g);
      svgEl("circle", { cx: 2.4, cy: -2, r: 1.5, fill: "#101622" }, g);
    } else {
      // Town / Settlement / Standard marker
      svgEl("circle", { cx: 0, cy: 0, r: 6.8, fill: fill, stroke: "#101622", "stroke-width": 1.3 }, g);
      svgEl("circle", { cx: 0, cy: 0, r: 2.3, fill: "#ffffff", opacity: 0.9 }, g);
    }
  }

  function initContinentMap(container) {
    const mapKey = container.dataset.continentMap;
    const allMaps = window.ATHENDRIA_MAPS || {};
    const data = allMaps[mapKey];
    if (!data) return;

    const W = data.width;
    const H = data.height;
    const miPerPx = (data.gridDistance || 60) / (data.gridSize || 150);

    // State
    let scale = 1;
    let tx = 0;
    let ty = 0;
    let showPins = true;
    let activeFaction = "";
    let searchQuery = "";
    let measureMode = false;
    let measurePts = [];
    let selectedPin = null;

    const MIN_SCALE = 1;
    const MAX_SCALE = 5;

    // Build DOM
    container.innerHTML = "";
    container.classList.add("atlas-root");

    // Top control bar
    const toolbar = document.createElement("div");
    toolbar.className = "atlas-toolbar";
    toolbar.innerHTML = `
      <div class="atlas-toolbar-left">
        <div class="atlas-search-wrap">
          <input type="search" class="atlas-search" placeholder="Find a location on ${escapeHtml(data.title)}…" aria-label="Search map pins" autocomplete="off" />
          <div class="atlas-search-results" role="listbox"></div>
        </div>
        <span class="atlas-count">${data.pins.length} locations</span>
      </div>
      <div class="atlas-toolbar-right">
        <button type="button" class="atlas-btn active" data-action="toggle-pins" title="Toggle location pins">Pins</button>
        <button type="button" class="atlas-btn" data-action="measure" title="Click two points to measure distance in miles">Measure</button>
        <span class="atlas-sep" aria-hidden="true"></span>
        <button type="button" class="atlas-btn atlas-icon-btn" data-action="zoom-in" title="Zoom in" aria-label="Zoom in">+</button>
        <button type="button" class="atlas-btn atlas-icon-btn" data-action="zoom-out" title="Zoom out" aria-label="Zoom out">&minus;</button>
        <button type="button" class="atlas-btn" data-action="reset" title="Reset view">Reset</button>
        <button type="button" class="atlas-btn" data-action="fullscreen" title="Toggle fullscreen">Fullscreen</button>
      </div>
    `;
    container.appendChild(toolbar);

    // Faction / Legend filter chips
    if (data.legend && data.legend.length > 0) {
      const legendBar = document.createElement("div");
      legendBar.className = "atlas-legend";
      const allBtn = document.createElement("button");
      allBtn.type = "button";
      allBtn.className = "atlas-chip active";
      allBtn.dataset.faction = "";
      allBtn.textContent = "All Regions";
      legendBar.appendChild(allBtn);

      data.legend.forEach((lg) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "atlas-chip";
        btn.dataset.faction = lg.label;
        btn.innerHTML = `<span class="atlas-swatch" style="background:${escapeHtml(lg.color)}"></span>${escapeHtml(lg.label)}`;
        legendBar.appendChild(btn);
      });

      legendBar.addEventListener("click", (e) => {
        const btn = e.target.closest(".atlas-chip");
        if (!btn) return;
        activeFaction = btn.dataset.faction || "";
        legendBar.querySelectorAll(".atlas-chip").forEach((b) => b.classList.toggle("active", b === btn));
        updateVisibility();
      });
      container.appendChild(legendBar);
    }

    // Viewport
    const viewport = document.createElement("div");
    viewport.className = "atlas-viewport";
    viewport.style.aspectRatio = `${W} / ${H}`;
    container.appendChild(viewport);

    // SVG Stage
    const svg = svgEl("svg", {
      class: "atlas-svg",
      viewBox: `0 0 ${W} ${H}`,
      preserveAspectRatio: "xMidYMid meet",
    }, viewport);

    const worldG = svgEl("g", { class: "atlas-world" }, svg);

    // Base map image stretched to exact Foundry canvas dimensions
    svgEl("image", {
      href: data.image,
      x: 0,
      y: 0,
      width: W,
      height: H,
      preserveAspectRatio: "none",
    }, worldG);

    // Measure overlay layer
    const measureG = svgEl("g", { class: "atlas-measure-layer" }, worldG);

    // Pins layer
    const pinsG = svgEl("g", { class: "atlas-pins-layer" }, worldG);
    const basePinScale = Math.max(W, H) / 1450; // scales glyph cleanly to 4000-6000px scene
    const pinEls = [];

    data.pins.forEach((pin, idx) => {
      const pg = svgEl("g", {
        class: "atlas-pin" + (pin.target ? " has-link" : ""),
        transform: `translate(${pin.x}, ${pin.y})`,
        "data-idx": idx,
        tabindex: "0",
        role: "button",
        "aria-label": pin.name,
      }, pinsG);

      const inner = svgEl("g", {
        class: "atlas-pin-glyph",
        transform: `scale(${basePinScale.toFixed(3)})`,
      }, pg);
      renderPinGlyph(inner, pin.kind, pin.color);

      // Pin label caption (shown smoothly when zoomed in or hovered)
      const cap = svgEl("text", {
        x: 0,
        y: (19 * basePinScale).toFixed(1),
        "text-anchor": "middle",
        "font-size": (12.5 * basePinScale).toFixed(1),
        class: "atlas-pin-caption",
      }, pg);
      cap.textContent = pin.name;

      pinEls.push({ pin, el: pg, inner, cap });
    });

    // Tooltip
    const tooltip = document.createElement("div");
    tooltip.className = "atlas-tooltip";
    viewport.appendChild(tooltip);

    // Measure banner
    const measureBanner = document.createElement("div");
    measureBanner.className = "atlas-measure-banner";
    measureBanner.style.display = "none";
    viewport.appendChild(measureBanner);

    // Scale bar
    const scaleBar = document.createElement("div");
    scaleBar.className = "atlas-scalebar";
    scaleBar.innerHTML = `<div class="atlas-scalebar-line"></div><span class="atlas-scalebar-text"></span>`;
    viewport.appendChild(scaleBar);

    // Detail drawer (bottom-left overlay inside viewport)
    const drawer = document.createElement("aside");
    drawer.className = "atlas-drawer";
    drawer.setAttribute("aria-live", "polite");
    viewport.appendChild(drawer);

    // Hint bar
    const hint = document.createElement("div");
    hint.className = "atlas-hint";
    hint.textContent = "Scroll to zoom · Drag to pan · Click any pin for lore & jump link · Use Measure to calculate travel miles";
    container.appendChild(hint);

    // ---------------- Transform & Scale Math ----------------

    function clampPan() {
      const maxTx = 0;
      const minTx = W - W * scale;
      const maxTy = 0;
      const minTy = H - H * scale;
      tx = Math.min(maxTx, Math.max(minTx, tx));
      ty = Math.min(maxTy, Math.max(minTy, ty));
    }

    function applyTransform(animated) {
      clampPan();
      worldG.style.transition = animated ? "transform 0.32s cubic-bezier(0.22, 1, 0.36, 1)" : "none";
      worldG.setAttribute("transform", `translate(${tx.toFixed(2)}, ${ty.toFixed(2)}) scale(${scale.toFixed(4)})`);

      // Counter-scale pin glyphs slightly as user zooms in so they stay crisp and don't crowd
      const pinFactor = basePinScale / Math.pow(scale, 0.58);
      const capSize = (12.5 * pinFactor).toFixed(1);
      const capY = (19.5 * pinFactor).toFixed(1);
      pinEls.forEach(({ inner, cap }) => {
        inner.setAttribute("transform", `scale(${pinFactor.toFixed(3)})`);
        cap.setAttribute("font-size", capSize);
        cap.setAttribute("y", capY);
      });

      viewport.classList.toggle("atlas-zoomed-in", scale >= 1.55);
      updateScaleBar();
      renderMeasure();
    }

    function updateScaleBar() {
      const rect = viewport.getBoundingClientRect();
      if (!rect.width) return;
      // 1 SVG unit in screen pixels:
      const pxPerSvgUnit = (rect.width / W) * scale;
      const targetScreenPx = 110;
      const rawMiles = (targetScreenPx / pxPerSvgUnit) * miPerPx;
      // Snap to a nice round number
      const steps = [10, 20, 25, 50, 100, 150, 200, 250, 300, 500, 750, 1000];
      let nice = steps[0];
      for (const s of steps) {
        if (s <= rawMiles * 1.25) nice = s;
      }
      const barPx = Math.max(36, Math.min(180, (nice / miPerPx) * pxPerSvgUnit));
      scaleBar.querySelector(".atlas-scalebar-line").style.width = `${barPx.toFixed(0)}px`;
      scaleBar.querySelector(".atlas-scalebar-text").textContent = `${nice} mi`;
    }

    function clientToSvg(clientX, clientY) {
      const rect = svg.getBoundingClientRect();
      const sx = ((clientX - rect.left) / rect.width) * W;
      const sy = ((clientY - rect.top) / rect.height) * H;
      return {
        x: (sx - tx) / scale,
        y: (sy - ty) / scale,
        viewX: sx,
        viewY: sy,
      };
    }

    function zoomAt(factor, viewX, viewY, animated) {
      const newScale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale * factor));
      if (newScale === scale) return;
      const ratio = newScale / scale;
      tx = viewX - (viewX - tx) * ratio;
      ty = viewY - (viewY - ty) * ratio;
      scale = newScale;
      applyTransform(animated);
    }

    function flyTo(x, y, targetScale) {
      const s = Math.max(scale, targetScale || 2.4);
      scale = Math.min(MAX_SCALE, s);
      tx = W / 2 - x * scale;
      ty = H / 2 - y * scale;
      applyTransform(true);
    }

    // ---------------- Pan & Zoom Interactions ----------------

    let dragging = false;
    let moved = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let startTx = 0;
    let startTy = 0;

    viewport.addEventListener("wheel", (e) => {
      e.preventDefault();
      const pt = clientToSvg(e.clientX, e.clientY);
      const factor = e.deltaY < 0 ? 1.22 : 1 / 1.22;
      zoomAt(factor, pt.viewX, pt.viewY, false);
    }, { passive: false });

    viewport.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".atlas-drawer") || e.target.closest(".atlas-scalebar")) return;
      if (e.button !== 0) return;
      dragging = true;
      moved = false;
      dragStartX = e.clientX;
      dragStartY = e.clientY;
      startTx = tx;
      startTy = ty;
      viewport.classList.add("is-dragging");
    });

    window.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - dragStartX;
      const dy = e.clientY - dragStartY;
      if (Math.abs(dx) > 4 || Math.abs(dy) > 4) moved = true;
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      tx = startTx + (dx / rect.width) * W;
      ty = startTy + (dy / rect.height) * H;
      applyTransform(false);
    });

    window.addEventListener("pointerup", () => {
      if (!dragging) return;
      dragging = false;
      viewport.classList.remove("is-dragging");
    });

    // ---------------- Measure Tool ----------------

    function renderMeasure() {
      measureG.innerHTML = "";
      if (!measurePts.length) {
        if (measureMode) {
          measureBanner.style.display = "block";
          measureBanner.innerHTML = `<strong>Measure Mode:</strong> Click a starting point on the map…`;
        } else {
          measureBanner.style.display = "none";
        }
        return;
      }
      const r = (9 * basePinScale) / Math.pow(scale, 0.6);
      const sw = (4.5 * basePinScale) / Math.pow(scale, 0.6);
      measurePts.forEach((pt) => {
        svgEl("circle", { cx: pt.x, cy: pt.y, r, fill: "#f7d996", stroke: "#101622", "stroke-width": sw * 0.6 }, measureG);
      });
      if (measurePts.length === 2) {
        const [a, b] = measurePts;
        svgEl("line", {
          x1: a.x, y1: a.y, x2: b.x, y2: b.y,
          stroke: "#101622", "stroke-width": sw * 1.5, "stroke-dasharray": `${sw * 3} ${sw * 2}`,
        }, measureG);
        svgEl("line", {
          x1: a.x, y1: a.y, x2: b.x, y2: b.y,
          stroke: "#f7d996", "stroke-width": sw, "stroke-dasharray": `${sw * 3} ${sw * 2}`,
        }, measureG);
        const distPx = Math.hypot(b.x - a.x, b.y - a.y);
        const miles = Math.round(distPx * miPerPx);
        const footDays = (miles / 24).toFixed(1);
        const horseDays = (miles / 40).toFixed(1);
        const airshipDays = (miles / 192).toFixed(1);
        measureBanner.style.display = "block";
        measureBanner.innerHTML = `
          <strong>Distance: ${miles.toLocaleString()} miles</strong>
          <span class="atlas-measure-meta">On foot: ~${footDays}d · Horse: ~${horseDays}d · Airship: ~${airshipDays}d</span>
          <button type="button" class="atlas-measure-clear" title="Clear measurement">&times;</button>
        `;
        measureBanner.querySelector(".atlas-measure-clear").addEventListener("click", () => {
          measurePts = [];
          renderMeasure();
        });
      } else {
        measureBanner.style.display = "block";
        measureBanner.innerHTML = `<strong>Measure Mode:</strong> Click a destination point…`;
      }
    }

    svg.addEventListener("click", (e) => {
      if (moved) return;
      if (measureMode) {
        const pinEl = e.target.closest(".atlas-pin");
        let pt;
        if (pinEl) {
          const p = data.pins[Number(pinEl.dataset.idx)];
          pt = { x: p.x, y: p.y };
        } else {
          const c = clientToSvg(e.clientX, e.clientY);
          pt = { x: c.x, y: c.y };
        }
        if (measurePts.length >= 2) measurePts = [];
        measurePts.push(pt);
        renderMeasure();
        return;
      }

      const pinEl = e.target.closest(".atlas-pin");
      if (pinEl) {
        openDrawer(Number(pinEl.dataset.idx));
      } else if (selectedPin !== null) {
        closeDrawer();
      }
    });

    // ---------------- Pin Hover & Drawer ----------------

    pinsG.addEventListener("pointerover", (e) => {
      const pinEl = e.target.closest(".atlas-pin");
      if (!pinEl) return;
      const p = data.pins[Number(pinEl.dataset.idx)];
      tooltip.innerHTML = `<strong>${escapeHtml(p.name)}</strong>${p.faction ? ` <span>· ${escapeHtml(p.faction)}</span>` : ""}`;
      tooltip.style.display = "block";
    });

    pinsG.addEventListener("pointermove", (e) => {
      if (tooltip.style.display !== "block") return;
      const rect = viewport.getBoundingClientRect();
      tooltip.style.left = `${Math.min(rect.width - 180, e.clientX - rect.left + 14)}px`;
      tooltip.style.top = `${Math.max(8, e.clientY - rect.top - 36)}px`;
    });

    pinsG.addEventListener("pointerout", (e) => {
      if (!e.target.closest(".atlas-pin")) return;
      tooltip.style.display = "none";
    });

    function openDrawer(idx) {
      selectedPin = idx;
      const p = data.pins[idx];
      pinEls.forEach(({ el }, i) => el.classList.toggle("is-selected", i === idx));

      let jumpBtnHtml = "";
      if (p.target) {
        const isExternal = p.target.includes(".html");
        const href = isExternal ? p.target : `#${p.target}`;
        jumpBtnHtml = `<a class="btn btn-primary atlas-jump-btn" href="${escapeHtml(href)}">${isExternal ? "Open Wiki Entry &rarr;" : "Jump to Wiki Entry &darr;"}</a>`;
      }

      drawer.innerHTML = `
        <div class="atlas-drawer-head">
          <div>
            ${p.faction ? `<span class="atlas-drawer-badge"><span class="atlas-swatch" style="background:${escapeHtml(p.color)}"></span>${escapeHtml(p.faction)}</span>` : ""}
            <h3>${escapeHtml(p.name)}</h3>
          </div>
          <button type="button" class="atlas-drawer-close" aria-label="Close">&times;</button>
        </div>
        ${p.excerpt ? `<p class="atlas-drawer-excerpt">${escapeHtml(p.excerpt)}</p>` : `<p class="atlas-drawer-excerpt atlas-muted">Marked location on ${escapeHtml(data.title)}.</p>`}
        <div class="atlas-drawer-actions">
          ${jumpBtnHtml}
          <button type="button" class="btn atlas-center-btn">Center Map</button>
        </div>
      `;
      drawer.classList.add("open");

      drawer.querySelector(".atlas-drawer-close").addEventListener("click", closeDrawer);
      drawer.querySelector(".atlas-center-btn").addEventListener("click", () => flyTo(p.x, p.y, 2.5));

      const jumpLink = drawer.querySelector(".atlas-jump-btn");
      if (jumpLink && !p.target.includes(".html")) {
        jumpLink.addEventListener("click", (ev) => {
          ev.preventDefault();
          const targetEl = document.getElementById(p.target);
          if (targetEl) {
            if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
            targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
            const card = targetEl.closest(".entry-card") || targetEl;
            card.classList.remove("search-target-highlight");
            void card.offsetWidth;
            card.classList.add("search-target-highlight");
          }
        });
      }
    }

    function closeDrawer() {
      selectedPin = null;
      drawer.classList.remove("open");
      pinEls.forEach(({ el }) => el.classList.remove("is-selected"));
    }

    // ---------------- Filtering & Search ----------------

    const searchInput = toolbar.querySelector(".atlas-search");
    const searchDropdown = toolbar.querySelector(".atlas-search-results");
    const countLabel = toolbar.querySelector(".atlas-count");

    function updateVisibility() {
      pinsG.style.display = showPins ? "" : "none";
      let visible = 0;
      const q = searchQuery.toLowerCase();
      pinEls.forEach(({ pin, el }) => {
        const matchFaction = !activeFaction || pin.faction === activeFaction;
        const matchSearch = !q || pin.name.toLowerCase().includes(q) || (pin.faction || "").toLowerCase().includes(q);
        const show = matchFaction && matchSearch;
        el.style.display = show ? "" : "none";
        if (show) visible++;
      });
      countLabel.textContent = `${visible} / ${data.pins.length} locations`;
    }

    searchInput.addEventListener("input", () => {
      searchQuery = searchInput.value.trim();
      updateVisibility();
      const q = searchQuery.toLowerCase();
      if (!q) {
        searchDropdown.classList.remove("open");
        searchDropdown.innerHTML = "";
        return;
      }
      const matches = data.pins
        .map((p, idx) => ({ p, idx }))
        .filter(({ p }) => p.name.toLowerCase().includes(q) || (p.faction || "").toLowerCase().includes(q))
        .slice(0, 8);
      if (!matches.length) {
        searchDropdown.innerHTML = `<div class="atlas-search-empty">No matching locations</div>`;
      } else {
        searchDropdown.innerHTML = matches
          .map(({ p, idx }) => `
            <button type="button" class="atlas-search-item" data-idx="${idx}">
              <span class="atlas-swatch" style="background:${escapeHtml(p.color)}"></span>
              <span>${escapeHtml(p.name)}</span>
              ${p.faction ? `<small>${escapeHtml(p.faction)}</small>` : ""}
            </button>
          `)
          .join("");
      }
      searchDropdown.classList.add("open");
    });

    searchDropdown.addEventListener("click", (e) => {
      const item = e.target.closest(".atlas-search-item");
      if (!item) return;
      const idx = Number(item.dataset.idx);
      const p = data.pins[idx];
      searchDropdown.classList.remove("open");
      searchInput.value = p.name;
      searchQuery = "";
      updateVisibility();
      flyTo(p.x, p.y, 2.6);
      openDrawer(idx);
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".atlas-search-wrap")) searchDropdown.classList.remove("open");
    });

    // ---------------- Toolbar Buttons ----------------

    toolbar.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const act = btn.dataset.action;
      if (act === "toggle-pins") {
        showPins = !showPins;
        btn.classList.toggle("active", showPins);
        updateVisibility();
      } else if (act === "measure") {
        measureMode = !measureMode;
        btn.classList.toggle("active", measureMode);
        viewport.classList.toggle("is-measuring", measureMode);
        if (!measureMode) measurePts = [];
        renderMeasure();
      } else if (act === "zoom-in") {
        zoomAt(1.35, W / 2, H / 2, true);
      } else if (act === "zoom-out") {
        zoomAt(1 / 1.35, W / 2, H / 2, true);
      } else if (act === "reset") {
        scale = 1;
        tx = 0;
        ty = 0;
        activeFaction = "";
        searchQuery = "";
        searchInput.value = "";
        container.querySelectorAll(".atlas-chip").forEach((b) => b.classList.toggle("active", !b.dataset.faction));
        updateVisibility();
        applyTransform(true);
      } else if (act === "fullscreen") {
        if (!document.fullscreenElement) {
          container.requestFullscreen && container.requestFullscreen().catch(() => {});
        } else {
          document.exitFullscreen && document.exitFullscreen().catch(() => {});
        }
      }
    });

    window.addEventListener("resize", updateScaleBar);
    document.addEventListener("fullscreenchange", () => setTimeout(updateScaleBar, 80));

    // Initial render
    applyTransform(false);
    updateVisibility();
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-continent-map]").forEach(initContinentMap);
  });
})();
