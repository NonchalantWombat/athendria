/* ==========================================================================
   Athendria Wiki — Interactive Dual Phylogeny Trees (Ascendant & Extraplanar)
   Pure SVG + Vanilla JS (no external dependencies, light/dark theme aware)
   ========================================================================== */
(function () {
  "use strict";

  const ASCENDANT_TREE = {
    name: "Ascendant Ancestor",
    clade: "Primordial Ascendant Root",
    note: "Common evolutionary root of the peoples reshaped from the ancient Ascendants after the Cataclysm.",
    children: [
      {
        name: "Elves",
        clade: "Elven Lineage",
        href: "races/elves.html",
        color: "#10b981",
        note: "First major divergence from the Ascendant root; encompasses High Elves, Forest Elves, and Dark Elves (Drow)."
      },
      {
        name: "Core Mortal Clade",
        clade: "Human / Stout / Goblinoid Branch",
        note: "Shared branch uniting Humans with the Stout (Dwarven/Stoutling) and Orcish-Goblinoid lineages.",
        children: [
          {
            name: "Humans",
            clade: "Human Lineage",
            href: "races/humans.html",
            color: "#3b82f6",
            note: "Widely adaptable, populous lineage branching directly from the Core Mortal clade."
          },
          {
            name: "Stout & Goblinoid Clade",
            clade: "Deep-Divergent Mortal Branch",
            note: "Splits into the stout subterranean/pastoral peoples and the martial orcish-goblinoid branch.",
            children: [
              {
                name: "Stout Clade",
                clade: "Dwarven & Stoutling Branch",
                note: "Closely related sturdy lineages known for endurance, craft, and resilience.",
                children: [
                  {
                    name: "Dwarves",
                    clade: "Stout Clade",
                    href: "races/dwarves.html",
                    color: "#d97706",
                    note: "Mountain, Hill, and Deep Dwarves; sister lineage to the Stoutlings."
                  },
                  {
                    name: "Stoutlings",
                    clade: "Stout Clade",
                    href: "races/stoutlings.html",
                    color: "#f59e0b",
                    note: "Gnomes, Lightfoots, and Strongarms; closely related to Dwarves."
                  }
                ]
              },
              {
                name: "Orcish-Goblinoid Clade",
                clade: "Orcs & Goblinoids",
                note: "Branches first into Orcs, then successively into Hobgoblins, Bugbears, and Goblins.",
                children: [
                  {
                    name: "Orcs",
                    clade: "Orcish-Goblinoid Clade",
                    href: "races/orcs.html",
                    color: "#ef4444",
                    note: "Kamui Orcs, Ebrean Orcs, and Orogs; basal branch of the Orcish-Goblinoid clade."
                  },
                  {
                    name: "Goblinoid Clade",
                    clade: "Goblinoids",
                    href: "races/goblinoids.html",
                    note: "Disciplined Hobgoblins and the sister pair of Bugbears and Goblins.",
                    children: [
                      {
                        name: "Hobgoblins",
                        clade: "Goblinoid Clade",
                        href: "races/goblinoids.html",
                        color: "#dc2626",
                        note: "Tactical, martial goblinoids (including the firearm-forging dynasties of Shinjiang)."
                      },
                      {
                        name: "Lesser Goblinoids",
                        clade: "Bugbears & Goblins",
                        href: "races/goblinoids.html",
                        note: "Closest sister taxa within the Goblinoid branch.",
                        children: [
                          {
                            name: "Bugbears",
                            clade: "Goblinoid Clade",
                            href: "races/goblinoids.html",
                            color: "#b91c1c",
                            note: "Stealthy, hulking goblinoids closely related to Goblins."
                          },
                          {
                            name: "Goblins",
                            clade: "Goblinoid Clade",
                            href: "races/goblinoids.html",
                            color: "#991b1b",
                            note: "Cinderskins, Bluebrows, and Forestfolk; most derived tip of the Ascendant tree."
                          }
                        ]
                      }
                    ]
                  }
                ]
              }
            ]
          }
        ]
      }
    ]
  };

  const EXTRAPLANAR_TREE = {
    name: "Extraplanar Ancestor",
    clade: "Extraplanar / Animalia Root",
    note: "Four-way basal radiation of beastfolk and aquatic lineages shaped by extraplanar and primal influences.",
    children: [
      {
        name: "Avian Clade",
        clade: "Birdfolk",
        href: "races/birdfolk.html",
        note: "Feathered sky-farers and ground-striders originating from aerial and island realms.",
        children: [
          {
            name: "Birdfolk (Winged)",
            clade: "Avian Clade (Birdfolk)",
            href: "races/birdfolk.html",
            color: "#0ea5e9",
            note: "Flight-capable avian folk such as the Aarakocra of the Isles Gravitaas."
          },
          {
            name: "Birdfolk (Wingless)",
            clade: "Avian Clade (Birdfolk)",
            href: "races/birdfolk.html",
            color: "#38bdf8",
            note: "Landbound avian lineages closely sistered with their winged kin."
          }
        ]
      },
      {
        name: "Reptilia & Amphibian Clade",
        clade: "Reptilia",
        href: "races/reptilia.html",
        note: "Amphibian Froglin branching basally from the scaled Lizardfolk, Yuan-Ti, and Tortles.",
        children: [
          {
            name: "Froglin",
            clade: "Reptilia & Amphibian Clade",
            href: "races/reptilia.html",
            color: "#22c55e",
            note: "Amphibian lineage forming the basal sister group to the scaled reptiles."
          },
          {
            name: "Scaled Clade",
            clade: "Lizardfolk, Yuan-Ti & Tortles",
            note: "Three-way radiation of Athendria's major scaled peoples.",
            children: [
              {
                name: "Lizardfolk",
                clade: "Scaled Clade (Reptilia)",
                href: "races/reptilia.html",
                color: "#16a34a",
                note: "Swamp and jungle-dwelling reptilians prominent in the Tropics of Arabangan."
              },
              {
                name: "Yuan-Ti",
                clade: "Scaled Clade (Reptilia)",
                href: "races/yuan-ti.html",
                color: "#15803d",
                note: "Serpentine peoples of Ilhihuatl and ancient jungle citadels."
              },
              {
                name: "Tortles",
                clade: "Scaled Clade (Reptilia)",
                href: "races/reptilia.html",
                color: "#65a30d",
                note: "Shelled seafarers and tribal elders of Tortoise Bay and Parhua."
              }
            ]
          }
        ]
      },
      {
        name: "Mammalian Beastfolk",
        clade: "Pantheri & Beastfolk",
        note: "Three-way radiation uniting feline, hyena-like, and bovine beastfolk.",
        children: [
          {
            name: "Catfolk",
            clade: "Mammalian Beastfolk (Pantheri)",
            href: "races/pantheri.html",
            color: "#f59e0b",
            note: "Tabaxi and Lionfolk of the Pantheri lineage."
          },
          {
            name: "Gnolls",
            clade: "Mammalian Beastfolk",
            color: "#d97706",
            note: "Fierce hyena-like pack hunters of the untamed frontiers."
          },
          {
            name: "Oxenfolk",
            clade: "Mammalian Beastfolk",
            color: "#b45309",
            note: "Sturdy bovine-featured folk sharing the mammalian beastfolk radiation."
          }
        ]
      },
      {
        name: "Aquatic Clade",
        clade: "Aquaan",
        href: "races/aquaan.html",
        note: "Oceanic peoples allied with Aegir/Aegira and the Vapos Coalition of the Plane of Water.",
        children: [
          {
            name: "Tritons",
            clade: "Aquatic Clade (Aquaan)",
            href: "races/aquaan.html",
            color: "#6366f1",
            note: "Deep-sea guardians and citizens of the Citadel of Ten Thousand Pearls."
          },
          {
            name: "Merfolk",
            clade: "Aquatic Clade (Aquaan)",
            href: "races/aquaan.html",
            color: "#8b5cf6",
            note: "Reef and open-ocean dwellers united within the Vapos Coalition."
          },
          {
            name: "Octarians",
            clade: "Aquatic Clade (Aquaan)",
            href: "races/aquaan.html",
            color: "#a855f7",
            note: "Cephalopod-featured aquatic folk of Athendria's abyssal trenches."
          }
        ]
      }
    ]
  };

  const SVG_NS = "http://www.w3.org/2000/svg";

  function el(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => node.setAttribute(k, String(attrs[k])));
    }
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function annotateTree(root, treeId) {
    let idCounter = 0;
    const allNodes = [];
    const leaves = [];

    function walk(node, parent, depth) {
      node._id = `${treeId}-n${idCounter++}`;
      node._parent = parent;
      node._depth = depth;
      node._isLeaf = !node.children || node.children.length === 0;
      allNodes.push(node);
      if (node._isLeaf) {
        leaves.push(node);
        node._leafStart = leaves.length - 1;
        node._leafEnd = leaves.length - 1;
        node._maxSubDepth = depth;
      } else {
        node._leafStart = leaves.length;
        let maxD = depth;
        node.children.forEach((ch) => {
          walk(ch, node, depth + 1);
          if (ch._maxSubDepth > maxD) maxD = ch._maxSubDepth;
        });
        node._leafEnd = leaves.length - 1;
        node._maxSubDepth = maxD;
      }
    }

    walk(root, null, 0);
    const maxDepth = root._maxSubDepth || 1;
    return { root, allNodes, leaves, maxDepth };
  }

  function getAncestors(node) {
    const ids = new Set();
    let cur = node;
    while (cur) {
      ids.add(cur._id);
      cur = cur._parent;
    }
    return ids;
  }

  function getDescendants(node) {
    const ids = new Set();
    function walk(n) {
      ids.add(n._id);
      if (n.children) n.children.forEach(walk);
    }
    walk(node);
    return ids;
  }

  function getLeafNames(node) {
    const out = [];
    function walk(n) {
      if (n._isLeaf) out.push(n.name);
      else if (n.children) n.children.forEach(walk);
    }
    walk(node);
    return out;
  }

  function renderTree(container, treeData, treeId, title, subtitle, mode, onSelect) {
    container.innerHTML = "";
    const meta = annotateTree(structuredClone(treeData), treeId);
    const { root, allNodes, leaves, maxDepth } = meta;

    const header = document.createElement("div");
    header.className = "phylo-card-head";
    header.innerHTML = `<h3>${title}</h3><span class="phylo-card-sub">${subtitle} &middot; ${leaves.length} taxa</span>`;
    container.appendChild(header);

    const svgWrap = document.createElement("div");
    svgWrap.className = "phylo-svg-wrap";
    container.appendChild(svgWrap);

    const W = 540;
    const H = mode === "radial" ? 490 : Math.max(360, leaves.length * 32 + 56);
    const svg = el("svg", {
      viewBox: `0 0 ${W} ${H}`,
      class: `phylo-svg phylo-mode-${mode}`,
      role: "img",
      "aria-label": `${title} interactive phylogenetic tree`
    });
    svgWrap.appendChild(svg);

    const edgesLayer = el("g", { class: "phylo-edges" });
    const nodesLayer = el("g", { class: "phylo-nodes" });
    svg.appendChild(edgesLayer);
    svg.appendChild(nodesLayer);

    if (mode === "radial") {
      const cx = W / 2;
      const cy = H / 2;
      const maxR = 128;
      const startAngle = -Math.PI / 2;
      const step = (Math.PI * 2) / leaves.length;

      allNodes.forEach((n) => {
        const midIdx = (n._leafStart + n._leafEnd) / 2;
        n._angle = startAngle + midIdx * step;
        n._r = n._isLeaf ? maxR : (n._depth / maxDepth) * maxR * 0.88;
        n._x = cx + n._r * Math.cos(n._angle);
        n._y = cy + n._r * Math.sin(n._angle);
      });

      allNodes.forEach((n) => {
        if (!n._parent) return;
        const p = n._parent;
        const rP = p._r;
        const xArcEnd = cx + rP * Math.cos(n._angle);
        const yArcEnd = cy + rP * Math.sin(n._angle);
        let d;
        if (rP < 0.5) {
          d = `M ${p._x.toFixed(1)} ${p._y.toFixed(1)} L ${n._x.toFixed(1)} ${n._y.toFixed(1)}`;
        } else {
          const delta = n._angle - p._angle;
          const largeArc = Math.abs(delta) > Math.PI ? 1 : 0;
          const sweep = delta >= 0 ? 1 : 0;
          d = `M ${p._x.toFixed(1)} ${p._y.toFixed(1)} A ${rP.toFixed(1)} ${rP.toFixed(1)} 0 ${largeArc} ${sweep} ${xArcEnd.toFixed(1)} ${yArcEnd.toFixed(1)} L ${n._x.toFixed(1)} ${n._y.toFixed(1)}`;
        }
        const path = el("path", {
          d,
          class: "phylo-edge",
          "data-child": n._id,
          "data-parent": p._id
        });
        edgesLayer.appendChild(path);
      });

      allNodes.forEach((n) => {
        const g = el("g", {
          class: `phylo-node ${n._isLeaf ? "is-leaf" : "is-internal"}${n.href ? " has-link" : ""}`,
          "data-node-id": n._id,
          tabindex: "0",
          role: "button",
          "aria-label": `${n.name} (${n.clade})`
        });

        const dot = el("circle", {
          cx: n._x.toFixed(1),
          cy: n._y.toFixed(1),
          r: n._isLeaf ? "6" : (n._depth === 0 ? "5.5" : "4.2"),
          class: "phylo-dot",
          style: n.color ? `--node-color:${n.color}` : ""
        });
        g.appendChild(dot);

        if (n._isLeaf) {
          const deg = (n._angle * 180) / Math.PI;
          const normDeg = ((deg % 360) + 360) % 360;
          const flip = normDeg > 90 && normDeg < 270;
          const labelR = n._r + 13;
          const lx = cx + labelR * Math.cos(n._angle);
          const ly = cy + labelR * Math.sin(n._angle);
          const rot = flip ? deg + 180 : deg;

          const txt = el("text", {
            x: lx.toFixed(1),
            y: ly.toFixed(1),
            class: "phylo-label",
            "text-anchor": flip ? "end" : "start",
            "dominant-baseline": "middle",
            transform: `rotate(${rot.toFixed(1)} ${lx.toFixed(1)} ${ly.toFixed(1)})`
          }, n.name);
          g.appendChild(txt);
        }

        nodesLayer.appendChild(g);
      });
    } else {
      const padL = 36;
      const padR = 175;
      const padT = 26;
      const padB = 26;
      const usableW = W - padL - padR;
      const usableH = H - padT - padB;
      const stepY = leaves.length > 1 ? usableH / (leaves.length - 1) : 0;

      allNodes.forEach((n) => {
        const midIdx = (n._leafStart + n._leafEnd) / 2;
        n._x = padL + (n._isLeaf ? usableW : (n._depth / maxDepth) * usableW * 0.9);
        n._y = padT + midIdx * stepY;
      });

      allNodes.forEach((n) => {
        if (!n._parent) return;
        const p = n._parent;
        const d = `M ${p._x.toFixed(1)} ${p._y.toFixed(1)} L ${p._x.toFixed(1)} ${n._y.toFixed(1)} L ${n._x.toFixed(1)} ${n._y.toFixed(1)}`;
        edgesLayer.appendChild(el("path", {
          d,
          class: "phylo-edge",
          "data-child": n._id,
          "data-parent": p._id
        }));
      });

      allNodes.forEach((n) => {
        const g = el("g", {
          class: `phylo-node ${n._isLeaf ? "is-leaf" : "is-internal"}${n.href ? " has-link" : ""}`,
          "data-node-id": n._id,
          tabindex: "0",
          role: "button",
          "aria-label": `${n.name} (${n.clade})`
        });

        g.appendChild(el("circle", {
          cx: n._x.toFixed(1),
          cy: n._y.toFixed(1),
          r: n._isLeaf ? "5.8" : "4.2",
          class: "phylo-dot",
          style: n.color ? `--node-color:${n.color}` : ""
        }));

        if (n._isLeaf) {
          g.appendChild(el("text", {
            x: (n._x + 12).toFixed(1),
            y: n._y.toFixed(1),
            class: "phylo-label",
            "text-anchor": "start",
            "dominant-baseline": "middle"
          }, n.name));
        }

        nodesLayer.appendChild(g);
      });
    }

    const nodeMap = new Map(allNodes.map((n) => [n._id, n]));
    const edgeEls = Array.from(svg.querySelectorAll(".phylo-edge"));
    const nodeEls = Array.from(svg.querySelectorAll(".phylo-node"));

    function highlightNode(node) {
      if (!node) {
        edgeEls.forEach((e) => e.classList.remove("is-active", "is-dim"));
        nodeEls.forEach((g) => g.classList.remove("is-active", "is-dim"));
        return;
      }
      const anc = getAncestors(node);
      const desc = node._isLeaf ? new Set() : getDescendants(node);
      const activeSet = new Set([...anc, ...desc]);

      edgeEls.forEach((e) => {
        const cId = e.getAttribute("data-child");
        const pId = e.getAttribute("data-parent");
        const active = activeSet.has(cId) && activeSet.has(pId);
        e.classList.toggle("is-active", active);
        e.classList.toggle("is-dim", !active);
      });

      nodeEls.forEach((g) => {
        const id = g.getAttribute("data-node-id");
        const active = activeSet.has(id);
        g.classList.toggle("is-active", active);
        g.classList.toggle("is-dim", !active);
      });
    }

    nodeEls.forEach((g) => {
      const id = g.getAttribute("data-node-id");
      const node = nodeMap.get(id);
      if (!node) return;
      g.addEventListener("mouseenter", () => {
        highlightNode(node);
        onSelect(node, title, false);
      });
      g.addEventListener("focus", () => {
        highlightNode(node);
        onSelect(node, title, false);
      });
      g.addEventListener("click", () => {
        highlightNode(node);
        onSelect(node, title, true);
        if (node._isLeaf && node.href) {
          window.location.href = node.href;
        }
      });
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          g.click();
        }
      });
    });

    svg.addEventListener("mouseleave", () => {
      highlightNode(null);
    });
  }

  function initPhylogenyPlots() {
    const stage = document.getElementById("racesPhylogenyStage");
    if (!stage) return;

    const ascBox = document.getElementById("phyloAscendant");
    const extBox = document.getElementById("phyloExtraplanar");
    const infoBar = document.getElementById("phyloInfoBar");
    const modeBtns = Array.from(document.querySelectorAll("[data-phylo-mode]"));
    let currentMode = "radial";

    function updateInfo(node, treeTitle) {
      if (!infoBar || !node) return;
      const leaves = node._isLeaf ? [] : getLeafNames(node);
      const membersHtml = leaves.length
        ? `<span class="phylo-info-members"><strong>Includes:</strong> ${leaves.join(", ")}</span>`
        : "";
      const linkHtml = node.href
        ? `<a class="btn btn-primary phylo-info-link" href="${node.href}">Open ${node.name} Page &rarr;</a>`
        : "";
      infoBar.innerHTML = `
        <div class="phylo-info-copy">
          <div class="phylo-info-kicker">${treeTitle} &bull; ${node.clade}</div>
          <div class="phylo-info-title">${node.name}</div>
          <p class="phylo-info-note">${node.note || ""}</p>
          ${membersHtml}
        </div>
        ${linkHtml}
      `;
    }

    function renderAll() {
      if (ascBox) {
        renderTree(
          ascBox,
          ASCENDANT_TREE,
          "asc",
          "Ascendant Lineage",
          "Mortal & Goblinoid Clades",
          currentMode,
          updateInfo
        );
      }
      if (extBox) {
        renderTree(
          extBox,
          EXTRAPLANAR_TREE,
          "ext",
          "Extraplanar Lineage",
          "Avian, Reptilian, Mammalian & Aquatic Clades",
          currentMode,
          updateInfo
        );
      }
    }

    modeBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextMode = btn.getAttribute("data-phylo-mode");
        if (!nextMode || nextMode === currentMode) return;
        currentMode = nextMode;
        modeBtns.forEach((b) => b.classList.toggle("active", b === btn));
        renderAll();
      });
    });

    renderAll();
  }

  document.addEventListener("DOMContentLoaded", initPhylogenyPlots);
})();
