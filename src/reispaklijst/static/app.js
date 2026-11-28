/* Reispaklijst.nl — Interactive World Map, Route Builder & Instant Trip Dossier */
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const STORAGE_ROUTE = "reispaklijst_route_v1";
  const STORAGE_CHECKS = "reispaklijst_checks_v1";
  const STORAGE_CUSTOM = "reispaklijst_custom_v1";

  function readJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }
  function writeJSON(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch {
      /* ignore quota errors */
    }
  }

  function fold(s) {
    return (s || "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function showToast(msg) {
    let el = document.querySelector(".toast");
    if (!el) {
      el = document.createElement("div");
      el.className = "toast";
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(el._timer);
    el._timer = setTimeout(() => {
      el.hidden = true;
    }, 2400);
  }

  // --- 1. STATIC CHECKLIST PERSISTENCE (country, route & style SEO pages) ---
  document.querySelectorAll("[data-static-checklist]").forEach((root) => {
    const checks = readJSON(STORAGE_CHECKS, {});
    root.querySelectorAll("input[type='checkbox'][data-check-id]").forEach((cb) => {
      const id = cb.dataset.checkId;
      if (checks[id]) {
        cb.checked = true;
        cb.closest(".pack-item")?.classList.add("is-checked");
      }
      cb.addEventListener("change", () => {
        const cur = readJSON(STORAGE_CHECKS, {});
        if (cb.checked) cur[id] = true;
        else delete cur[id];
        writeJSON(STORAGE_CHECKS, cur);
        cb.closest(".pack-item")?.classList.toggle("is-checked", cb.checked);
      });
    });
  });

  // --- 2. /landen DIRECTORY LIVE FILTER ---
  const dirFilter = document.getElementById("directory-filter");
  if (dirFilter) {
    dirFilter.addEventListener("input", () => {
      const q = fold(dirFilter.value);
      document.querySelectorAll("[data-dir-section]").forEach((sec) => {
        let visible = 0;
        sec.querySelectorAll("[data-dir-name]").forEach((item) => {
          const ok = !q || item.dataset.dirName.includes(q);
          item.hidden = !ok;
          if (ok) visible++;
        });
        sec.hidden = visible === 0;
      });
    });
  }

  // --- 3. INTERACTIVE ROUTE BUILDER (HOME) ---
  const builderEl = document.querySelector("[data-trip-builder]");
  if (!builderEl) return;

  const initialFromServer = JSON.parse(builderEl.dataset.tripBuilder || "{}");
  const savedRoute = readJSON(STORAGE_ROUTE, null);

  const state = {
    stops: initialFromServer.stops?.length
      ? initialFromServer.stops
      : (savedRoute?.stops?.length ? savedRoute.stops : []),
    styles: new Set(
      initialFromServer.stops?.length
        ? (initialFromServer.styles || [])
        : (savedRoute?.styles || [])
    ),
    month: initialFromServer.stops?.length
      ? (initialFromServer.month || "")
      : (savedRoute?.month || ""),
    handbagage: initialFromServer.stops?.length
      ? Boolean(initialFromServer.handbagage)
      : Boolean(savedRoute?.handbagage),
    gezelschap: initialFromServer.stops?.length
      ? (initialFromServer.gezelschap || "solo")
      : (savedRoute?.gezelschap || "solo"),
    usage: "normaal",
    packFilter: "all",
    activeTab: "paklijst",
  };

  let world = null;
  let countryMap = new Map();
  let shapeMap = new Map();
  let currentDossier = null;
  let esimAbort = null;
  let tripTimer = null;
  let viewBox = [180, 110, 6040, 2944];
  let animFrame = null;

  // DOM refs
  const svg = document.getElementById("world-svg");
  const gOther = document.getElementById("map-other");
  const gCountries = document.getElementById("map-countries");
  const gRoutes = document.getElementById("map-routes");
  const gPins = document.getElementById("map-pins");
  const tooltip = document.getElementById("map-tooltip");
  const mapHint = document.getElementById("map-hint");

  const searchInput = document.getElementById("country-search");
  const searchDropdown = document.getElementById("search-results");
  const stopsList = document.getElementById("route-stops");
  const routeMeta = document.getElementById("route-meta");
  const btnShare = document.getElementById("btn-share");
  const btnClear = document.getElementById("btn-clear-route");

  const dossierSection = document.getElementById("dossier-section");
  const summaryStats = document.getElementById("summary-stats");
  const badgePack = document.getElementById("badge-pack");
  const badgeCountries = document.getElementById("badge-countries");
  const insightsStrip = document.getElementById("insights-strip");
  const packingGrid = document.getElementById("packing-grid");
  const countriesDossier = document.getElementById("countries-dossier");
  const esimContainer = document.getElementById("esim-container");
  const timelineContainer = document.getElementById("timeline-container");

  const packProgressLabel = document.getElementById("pack-progress-label");
  const packProgressPct = document.getElementById("pack-progress-pct");
  const packProgressBar = document.getElementById("pack-progress-bar");
  const customForm = document.getElementById("custom-item-form");
  const customInput = document.getElementById("custom-item-input");

  const selectMonth = document.getElementById("select-month");
  const selectGezelschap = document.getElementById("select-gezelschap");
  const toggleHandbagage = document.getElementById("toggle-handbagage");

  // Sync modifier controls from state
  function syncControlsFromState() {
    document.querySelectorAll("#style-chips .toggle-chip").forEach((btn) => {
      btn.classList.toggle("is-active", state.styles.has(btn.dataset.style));
    });
    if (selectMonth) selectMonth.value = state.month ? String(state.month) : "";
    if (selectGezelschap) selectGezelschap.value = state.gezelschap || "solo";
    if (toggleHandbagage) {
      toggleHandbagage.classList.toggle("is-active", state.handbagage);
      toggleHandbagage.setAttribute("aria-pressed", String(state.handbagage));
    }
  }
  syncControlsFromState();

  function routeKey() {
    return state.stops.map((s) => `${s.code}:${s.days}`).join(",");
  }

  function persistState() {
    writeJSON(STORAGE_ROUTE, {
      stops: state.stops,
      styles: [...state.styles],
      month: state.month || null,
      handbagage: state.handbagage,
      gezelschap: state.gezelschap,
    });
    const params = new URLSearchParams();
    if (state.stops.length) params.set("route", routeKey());
    if (state.styles.size) params.set("stijl", [...state.styles].join(","));
    if (state.month) params.set("maand", String(state.month));
    if (state.handbagage) params.set("handbagage", "1");
    if (state.gezelschap && state.gezelschap !== "solo") params.set("gezelschap", state.gezelschap);
    const qs = params.toString();
    const newUrl = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    window.history.replaceState(null, "", newUrl);
  }

  // --- SVG VIEWBOX ANIMATION & PAN/ZOOM ---
  function applyViewBox(vb) {
    viewBox = vb;
    svg.setAttribute("viewBox", vb.map((n) => Math.round(n)).join(" "));
    drawRouteOverlay();
  }

  function animateViewBox(target, duration = 380) {
    if (animFrame) cancelAnimationFrame(animFrame);
    const start = [...viewBox];
    const t0 = performance.now();
    function step(now) {
      const p = Math.min(1, (now - t0) / duration);
      const ease = 1 - Math.pow(1 - p, 3);
      const next = start.map((v, i) => v + (target[i] - v) * ease);
      applyViewBox(next);
      if (p < 1) animFrame = requestAnimationFrame(step);
    }
    animFrame = requestAnimationFrame(step);
  }

  function clampViewBox(vb) {
    if (!world) return vb;
    const minW = world.width * 0.12;
    const maxW = world.width;
    let [x, y, w, h] = vb;
    w = Math.max(minW, Math.min(maxW, w));
    h = (w * world.height) / world.width;
    x = Math.max(0, Math.min(world.width - w, x));
    y = Math.max(0, Math.min(world.height - h, y));
    return [x, y, w, h];
  }

  function computeFitBox(codes) {
    if (!world || !codes.length) return world ? [...world.whole] : [180, 110, 6040, 2944];
    const boxes = codes.map((c) => shapeMap.get(c)?.box).filter(Boolean);
    if (!boxes.length) return [...world.whole];
    const x0 = Math.min(...boxes.map((b) => b[0]));
    const y0 = Math.min(...boxes.map((b) => b[1]));
    const x1 = Math.max(...boxes.map((b) => b[2]));
    const y1 = Math.max(...boxes.map((b) => b[3]));
    const margin = 0.24;
    let w = (x1 - x0) * (1 + 2 * margin);
    let h = (y1 - y0) * (1 + 2 * margin);
    w = Math.max(w, (h * world.width) / world.height, world.width * 0.22);
    w = Math.min(w, world.width);
    h = (w * world.height) / world.width;
    const x = Math.min(Math.max((x0 + x1) / 2 - w / 2, 0), world.width - w);
    const y = Math.min(Math.max((y0 + y1) / 2 - h / 2, 0), world.height - h);
    return [x, y, w, h];
  }

  function zoomBy(factor, cxRatio = 0.5, cyRatio = 0.5) {
    const [x, y, w, h] = viewBox;
    const newW = w * factor;
    const newH = h * factor;
    const newX = x + (w - newW) * cxRatio;
    const newY = y + (h - newH) * cyRatio;
    animateViewBox(clampViewBox([newX, newY, newW, newH]), 200);
  }

  // Pan & Wheel zoom on SVG
  let dragInfo = null;
  svg.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    dragInfo = {
      startX: e.clientX,
      startY: e.clientY,
      startVB: [...viewBox],
      moved: false,
      pointerId: e.pointerId,
    };
  });
  window.addEventListener("pointermove", (e) => {
    if (!dragInfo) return;
    const dx = e.clientX - dragInfo.startX;
    const dy = e.clientY - dragInfo.startY;
    if (!dragInfo.moved && Math.hypot(dx, dy) > 6) {
      dragInfo.moved = true;
      svg.classList.add("is-dragging");
      tooltip.hidden = true;
    }
    if (dragInfo.moved) {
      const rect = svg.getBoundingClientRect();
      const scaleX = dragInfo.startVB[2] / rect.width;
      const scaleY = dragInfo.startVB[3] / rect.height;
      const next = clampViewBox([
        dragInfo.startVB[0] - dx * scaleX,
        dragInfo.startVB[1] - dy * scaleY,
        dragInfo.startVB[2],
        dragInfo.startVB[3],
      ]);
      applyViewBox(next);
    }
  });
  window.addEventListener("pointerup", () => {
    if (!dragInfo) return;
    const wasDrag = dragInfo.moved;
    dragInfo = null;
    svg.classList.remove("is-dragging");
    if (wasDrag) {
      svg._suppressClickUntil = performance.now() + 80;
    }
  });
  svg.addEventListener(
    "wheel",
    (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const rect = svg.getBoundingClientRect();
      const rx = (e.clientX - rect.left) / rect.width;
      const ry = (e.clientY - rect.top) / rect.height;
      zoomBy(e.deltaY > 0 ? 1.25 : 0.78, rx, ry);
    },
    { passive: false }
  );

  // --- WORLD MAP RENDERING ---
  function renderWorldSVG() {
    if (!world) return;
    if (world.other) {
      const p = document.createElementNS(SVG_NS, "path");
      p.setAttribute("d", world.other);
      p.setAttribute("class", "map-other-land");
      gOther.appendChild(p);
    }
    const frag = document.createDocumentFragment();
    for (const shape of world.shapes) {
      shapeMap.set(shape.code, shape);
      const path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", shape.d);
      path.setAttribute("class", "map-country");
      path.dataset.code = shape.code;
      frag.appendChild(path);

      if (shape.small) {
        const dot = document.createElementNS(SVG_NS, "circle");
        dot.setAttribute("cx", shape.x);
        dot.setAttribute("cy", shape.y);
        dot.setAttribute("r", "24");
        dot.setAttribute("class", "map-small-dot");
        dot.dataset.code = shape.code;
        frag.appendChild(dot);
      }
    }
    gCountries.appendChild(frag);
    updateMapHighlights();
    drawRouteOverlay();
  }

  function updateMapHighlights() {
    const selected = new Set(state.stops.map((s) => s.code));
    gCountries.querySelectorAll("[data-code]").forEach((el) => {
      el.classList.toggle("is-selected", selected.has(el.dataset.code));
    });
    mapHint.classList.toggle("is-hidden", state.stops.length > 0);
  }

  function drawRouteOverlay() {
    gRoutes.innerHTML = "";
    gPins.innerHTML = "";
    if (!world || !state.stops.length) return;

    const pts = state.stops
      .map((s, idx) => {
        const sh = shapeMap.get(s.code);
        return sh ? { x: sh.x, y: sh.y, code: s.code, idx: idx + 1 } : null;
      })
      .filter(Boolean);

    // Draw smooth curved arcs between consecutive stops
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i];
      const b = pts[i + 1];
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy);
      const lift = Math.min(dist * 0.28, 460);
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2 - lift;
      const d = `M ${a.x} ${a.y} Q ${mx} ${my} ${b.x} ${b.y}`;

      const bg = document.createElementNS(SVG_NS, "path");
      bg.setAttribute("d", d);
      bg.setAttribute("class", "route-arc-bg");
      gRoutes.appendChild(bg);

      const fg = document.createElementNS(SVG_NS, "path");
      fg.setAttribute("d", d);
      fg.setAttribute("class", "route-arc");
      gRoutes.appendChild(fg);
    }

    // Scale pin radius smoothly with current viewBox width
    const pinR = Math.max(22, Math.min(72, viewBox[2] * 0.0135));
    const fontSize = pinR * 1.15;

    for (const pt of pts) {
      const g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("class", "route-pin-group");
      const c = document.createElementNS(SVG_NS, "circle");
      c.setAttribute("cx", pt.x);
      c.setAttribute("cy", pt.y);
      c.setAttribute("r", pinR);
      c.setAttribute("class", "route-pin-circle");
      const t = document.createElementNS(SVG_NS, "text");
      t.setAttribute("x", pt.x);
      t.setAttribute("y", pt.y);
      t.setAttribute("font-size", fontSize);
      t.setAttribute("class", "route-pin-text");
      t.textContent = String(pt.idx);
      g.appendChild(c);
      g.appendChild(t);
      gPins.appendChild(g);
    }
  }

  // Hover & click delegation on SVG countries
  gCountries.addEventListener("pointermove", (e) => {
    const code = e.target?.dataset?.code;
    if (!code || dragInfo?.moved) {
      tooltip.hidden = true;
      return;
    }
    const meta = countryMap.get(code);
    if (!meta) return;
    const inRoute = state.stops.some((s) => s.code === code);
    const stageRect = svg.parentElement.getBoundingClientRect();
    let left = e.clientX - stageRect.left;
    const top = e.clientY - stageRect.top;
    const flip = left > stageRect.width - 230;
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top}px`;
    tooltip.style.transform = flip ? "translate(calc(-100% - 14px), -50%)" : "translate(14px, -50%)";
    tooltip.innerHTML = `<strong>${meta.flag} ${meta.name}</strong><span>${
      inRoute ? "✓ In je route · klik om te verwijderen" : "+ Klik om toe te voegen"
    } · ${meta.eu ? "EU-roaming" : "eSIM"}</span>`;
    tooltip.hidden = false;
  });

  gCountries.addEventListener("pointerleave", () => {
    tooltip.hidden = true;
  });

  gCountries.addEventListener("click", (e) => {
    if (performance.now() < (svg._suppressClickUntil || 0)) return;
    const code = e.target?.dataset?.code;
    if (!code || !countryMap.has(code)) return;
    toggleCountry(code);
  });

  // Continent tabs & zoom buttons
  document.querySelectorAll(".continent-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".continent-btn").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      const box = btn.dataset.box.split(",").map(Number);
      animateViewBox(box);
    });
  });

  document.querySelectorAll("[data-zoom]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const act = btn.dataset.zoom;
      if (act === "in") zoomBy(0.72);
      else if (act === "out") zoomBy(1.38);
      else if (act === "fit") animateViewBox(computeFitBox(state.stops.map((s) => s.code)));
      else if (act === "reset") {
        document.querySelectorAll(".continent-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.part === "wereld"));
        animateViewBox(world ? [...world.whole] : [180, 110, 6040, 2944]);
      }
    });
  });

  // --- ROUTE STATE MUTATIONS ---
  function toggleCountry(code, defaultDays = null) {
    const existingIdx = state.stops.findIndex((s) => s.code === code);
    if (existingIdx >= 0) {
      state.stops.splice(existingIdx, 1);
    } else {
      if (state.stops.length >= 16) {
        showToast("Maximaal 16 landen in één route");
        return;
      }
      const meta = countryMap.get(code);
      const days = defaultDays || (meta && !meta.eu ? 10 : 7);
      state.stops.push({ code, days });
    }
    onRouteChanged(true);
  }

  function addCountry(code, defaultDays = null) {
    if (state.stops.some((s) => s.code === code)) {
      showToast(`${countryMap.get(code)?.name || code} staat al in je route`);
      return;
    }
    toggleCountry(code, defaultDays);
  }

  function moveStop(fromIdx, toIdx) {
    if (toIdx < 0 || toIdx >= state.stops.length || fromIdx === toIdx) return;
    const [moved] = state.stops.splice(fromIdx, 1);
    state.stops.splice(toIdx, 0, moved);
    onRouteChanged(false);
  }

  function onRouteChanged(autoZoom) {
    persistState();
    updateMapHighlights();
    drawRouteOverlay();
    renderStopsStrip();
    if (autoZoom && state.stops.length) {
      animateViewBox(computeFitBox(state.stops.map((s) => s.code)));
    }
    scheduleTripFetch();
  }

  // --- ROUTE STOPS STRIP (DRAG REORDER + DAYS STEPPER) ---
  function renderStopsStrip() {
    stopsList.innerHTML = "";
    const hasStops = state.stops.length > 0;
    btnShare.hidden = !hasStops;
    btnClear.hidden = !hasStops;

    if (!hasStops) {
      routeMeta.textContent = "Nog geen landen gekozen — klik op de kaart of zoek een land";
      return;
    }

    const totalDays = state.stops.reduce((sum, s) => sum + s.days, 0);
    routeMeta.textContent = `${state.stops.length} ${state.stops.length === 1 ? "land" : "landen"} · ${totalDays} dagen totaal`;

    state.stops.forEach((stop, idx) => {
      const meta = countryMap.get(stop.code);
      if (!meta) return;
      if (idx > 0) {
        const arrow = document.createElement("li");
        arrow.className = "stop-connector";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = "→";
        stopsList.appendChild(arrow);
      }

      const li = document.createElement("li");
      li.className = "stop-pill";
      li.draggable = true;
      li.dataset.idx = String(idx);
      li.innerHTML = `
        <span class="stop-num">${idx + 1}</span>
        <span class="stop-name">${meta.flag} ${meta.name}</span>
        <span class="day-stepper">
          <button type="button" data-act="dec" aria-label="Minder dagen">−</button>
          <span>${stop.days}d</span>
          <button type="button" data-act="inc" aria-label="Meer dagen">+</button>
        </span>
        ${state.stops.length > 1 ? `<button type="button" class="stop-ctrl-btn" data-act="left" title="Eerder in route" aria-label="Eerder">←</button><button type="button" class="stop-ctrl-btn" data-act="right" title="Later in route" aria-label="Later">→</button>` : ""}
        <button type="button" class="stop-ctrl-btn stop-remove" data-act="remove" title="Verwijder ${meta.name}" aria-label="Verwijder ${meta.name}">×</button>
      `;

      li.addEventListener("click", (e) => {
        const act = e.target?.dataset?.act;
        if (!act) return;
        if (act === "dec") {
          stop.days = Math.max(1, stop.days - (stop.days > 14 ? 2 : 1));
          onRouteChanged(false);
        } else if (act === "inc") {
          stop.days = Math.min(180, stop.days + (stop.days >= 14 ? 2 : 1));
          onRouteChanged(false);
        } else if (act === "left") {
          moveStop(idx, idx - 1);
        } else if (act === "right") {
          moveStop(idx, idx + 1);
        } else if (act === "remove") {
          state.stops.splice(idx, 1);
          onRouteChanged(false);
        }
      });

      // Drag & drop reorder
      li.addEventListener("dragstart", (e) => {
        li.classList.add("is-dragging-pill");
        e.dataTransfer.setData("text/plain", String(idx));
        e.dataTransfer.effectAllowed = "move";
      });
      li.addEventListener("dragend", () => li.classList.remove("is-dragging-pill"));
      li.addEventListener("dragover", (e) => {
        e.preventDefault();
        li.classList.add("is-drag-over");
      });
      li.addEventListener("dragleave", () => li.classList.remove("is-drag-over"));
      li.addEventListener("drop", (e) => {
        e.preventDefault();
        li.classList.remove("is-drag-over");
        const from = Number(e.dataTransfer.getData("text/plain"));
        if (!Number.isNaN(from)) moveStop(from, idx);
      });

      stopsList.appendChild(li);
    });
  }

  // --- INSTANT COUNTRY SEARCH ---
  let focusedIdx = -1;
  let lastMatches = [];

  function renderSearchDropdown() {
    const q = fold(searchInput.value);
    if (!q || !world) {
      searchDropdown.hidden = true;
      lastMatches = [];
      return;
    }
    const matches = world.countries
      .filter((c) => c.search.includes(q))
      .sort((a, b) => {
        const aStarts = fold(a.name).startsWith(q) ? 0 : 1;
        const bStarts = fold(b.name).startsWith(q) ? 0 : 1;
        return aStarts - bStarts || a.name.localeCompare(b.name, "nl");
      })
      .slice(0, 8);

    lastMatches = matches;
    focusedIdx = matches.length ? 0 : -1;
    if (!matches.length) {
      searchDropdown.innerHTML = `<div style="padding:10px 12px;color:var(--ink-3);font-size:.88rem">Geen land gevonden voor "${searchInput.value}"</div>`;
      searchDropdown.hidden = false;
      return;
    }

    const selected = new Set(state.stops.map((s) => s.code));
    searchDropdown.innerHTML = matches
      .map((c, i) => {
        const added = selected.has(c.code);
        const aliasHit = c.aliases?.length ? ` · ${c.aliases.slice(0, 2).join(", ")}` : "";
        return `
          <button type="button" class="search-option${i === 0 ? " is-focused" : ""}" data-code="${c.code}" role="option">
            <span class="search-option-left">
              <span>${c.flag}</span>
              <span>
                <span class="search-option-name">${c.name}</span>
                <span class="search-option-sub">${c.region}${aliasHit}</span>
              </span>
            </span>
            <span class="search-option-tag ${added ? "tag-added" : "tag-eu"}">${added ? "✓ In route" : c.eu ? "EU-roaming" : "eSIM"}</span>
          </button>`;
      })
      .join("");
    searchDropdown.hidden = false;
  }

  searchInput.addEventListener("input", renderSearchDropdown);
  searchInput.addEventListener("focus", renderSearchDropdown);
  searchInput.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" && lastMatches.length) {
      e.preventDefault();
      focusedIdx = (focusedIdx + 1) % lastMatches.length;
      updateSearchFocus();
    } else if (e.key === "ArrowUp" && lastMatches.length) {
      e.preventDefault();
      focusedIdx = (focusedIdx - 1 + lastMatches.length) % lastMatches.length;
      updateSearchFocus();
    } else if (e.key === "Enter" && focusedIdx >= 0 && lastMatches[focusedIdx]) {
      e.preventDefault();
      addCountry(lastMatches[focusedIdx].code);
      searchInput.value = "";
      searchDropdown.hidden = true;
    } else if (e.key === "Escape") {
      searchDropdown.hidden = true;
    }
  });

  function updateSearchFocus() {
    searchDropdown.querySelectorAll(".search-option").forEach((el, i) => {
      el.classList.toggle("is-focused", i === focusedIdx);
    });
  }

  searchDropdown.addEventListener("click", (e) => {
    const btn = e.target.closest(".search-option");
    if (!btn) return;
    addCountry(btn.dataset.code);
    searchInput.value = "";
    searchDropdown.hidden = true;
    searchInput.focus();
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".hero-search-wrap")) searchDropdown.hidden = true;
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
      e.preventDefault();
      searchInput.focus();
    }
  });

  // --- PRESETS, MODIFIERS, TABS ---
  document.querySelectorAll(".preset-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pairs = btn.dataset.preset.split(",").map((chunk) => {
        const [code, d] = chunk.split(":");
        return { code, days: Number(d) || 7 };
      });
      state.stops = pairs;
      state.styles = new Set((btn.dataset.styles || "").split(",").filter(Boolean));
      syncControlsFromState();
      onRouteChanged(true);
      dossierSection.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });

  document.querySelectorAll("#style-chips .toggle-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.style;
      if (state.styles.has(id)) state.styles.delete(id);
      else state.styles.add(id);
      btn.classList.toggle("is-active", state.styles.has(id));
      persistState();
      scheduleTripFetch();
    });
  });

  selectMonth?.addEventListener("change", () => {
    state.month = selectMonth.value ? Number(selectMonth.value) : "";
    persistState();
    scheduleTripFetch();
  });

  selectGezelschap?.addEventListener("change", () => {
    state.gezelschap = selectGezelschap.value;
    persistState();
    scheduleTripFetch();
  });

  toggleHandbagage?.addEventListener("click", () => {
    state.handbagage = !state.handbagage;
    syncControlsFromState();
    persistState();
    scheduleTripFetch();
  });

  btnClear?.addEventListener("click", () => {
    state.stops = [];
    onRouteChanged(false);
    animateViewBox(world ? [...world.whole] : [180, 110, 6040, 2944]);
  });

  btnShare?.addEventListener("click", async () => {
    persistState();
    try {
      await navigator.clipboard.writeText(window.location.href);
      showToast("Link naar jouw reis gekopieerd!");
    } catch {
      showToast("Kopieer de URL uit je adresbalk om te delen");
    }
  });

  // Dossier tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      state.activeTab = tab;
      document.querySelectorAll(".tab-btn").forEach((b) => {
        const active = b.dataset.tab === tab;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        const active = panel.dataset.panel === tab;
        panel.hidden = !active;
        panel.classList.toggle("is-active", active);
      });
    });
  });

  // Packing filters
  document.querySelectorAll("[data-pack-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.packFilter = btn.dataset.packFilter;
      document.querySelectorAll("[data-pack-filter]").forEach((b) =>
        b.classList.toggle("is-active", b.dataset.packFilter === state.packFilter)
      );
      if (currentDossier) renderPackingList(currentDossier);
    });
  });

  // eSIM usage pills
  document.querySelectorAll("[data-usage]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.usage = btn.dataset.usage;
      document.querySelectorAll("[data-usage]").forEach((b) =>
        b.classList.toggle("is-active", b.dataset.usage === state.usage)
      );
      fetchEsimAdvice();
    });
  });

  // Custom packing item
  customForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = customInput.value.trim();
    if (!text) return;
    const list = readJSON(STORAGE_CUSTOM, []);
    list.push({ id: `custom-${Date.now()}`, label: text });
    writeJSON(STORAGE_CUSTOM, list);
    customInput.value = "";
    if (currentDossier) renderPackingList(currentDossier);
  });

  document.getElementById("btn-print-list")?.addEventListener("click", () => window.print());

  document.getElementById("btn-copy-list")?.addEventListener("click", async () => {
    if (!currentDossier) return;
    const checks = readJSON(STORAGE_CHECKS, {});
    const custom = readJSON(STORAGE_CUSTOM, []);
    const lines = [
      `Reispaklijst: ${currentDossier.countries.map((c) => `${c.name} (${c.days}d)`).join(" → ")}`,
      "",
    ];
    for (const cat of currentDossier.categories) {
      lines.push(`## ${cat.title}`);
      for (const it of cat.items) {
        const mark = checks[it.id] ? "x" : " ";
        lines.push(`- [${mark}] ${it.label}${it.reason ? ` (${it.reason})` : ""}`);
      }
      lines.push("");
    }
    if (custom.length) {
      lines.push("## Eigen items");
      for (const it of custom) {
        lines.push(`- [${checks[it.id] ? "x" : " "}] ${it.label}`);
      }
    }
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      showToast("Paklijst gekopieerd — plak in WhatsApp of Notities!");
    } catch {
      showToast("Kopiëren mislukt");
    }
  });

  // --- FETCH TRIP DOSSIER & LIVE ESIM ---
  function scheduleTripFetch() {
    clearTimeout(tripTimer);
    if (!state.stops.length) {
      dossierSection.hidden = true;
      return;
    }
    dossierSection.hidden = false;
    tripTimer = setTimeout(() => {
      fetchTripDossier();
      fetchEsimAdvice();
    }, 35);
  }

  async function fetchTripDossier() {
    const params = new URLSearchParams({ route: routeKey() });
    if (state.styles.size) params.set("stijl", [...state.styles].join(","));
    if (state.month) params.set("maand", String(state.month));
    if (state.handbagage) params.set("handbagage", "true");
    if (state.gezelschap) params.set("gezelschap", state.gezelschap);

    try {
      const resp = await fetch(`/api/trip?${params.toString()}`);
      if (!resp.ok) return;
      currentDossier = await resp.json();
      renderDossier(currentDossier);
    } catch {
      /* silent */
    }
  }

  async function fetchEsimAdvice() {
    if (!state.stops.length) return;
    if (esimAbort) esimAbort.abort();
    esimAbort = new AbortController();
    esimContainer.innerHTML = `<div class="loading-box">Actuele eSIM-prijzen worden opgehaald via esimreisvergelijker.nl…</div>`;
    try {
      const params = new URLSearchParams({ route: routeKey(), verbruik: state.usage });
      const resp = await fetch(`/api/esim/trip?${params.toString()}`, { signal: esimAbort.signal });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const data = await resp.json();
      renderEsimAdvice(data);
    } catch (err) {
      if (err.name === "AbortError") return;
      esimContainer.innerHTML = `<div class="loading-box">Kon eSIM-advies niet laden. <a href="https://esimreisvergelijker.nl" target="_blank" rel="noopener">Bekijk direct op esimreisvergelijker.nl →</a></div>`;
    }
  }

  // --- RENDER DOSSIER ---
  function renderDossier(d) {
    const s = d.summary;
    badgeCountries.textContent = String(s.country_count);

    const pills = [
      `<span class="stat-pill">${s.country_count} ${s.country_count === 1 ? "land" : "landen"} · ${s.total_days} dagen</span>`,
      s.adapter_needed
        ? `<span class="stat-pill is-warn">Wereldstekker: Type ${s.plugs_needed.join("/")}</span>`
        : `<span class="stat-pill is-good">NL-stekker past</span>`,
      s.non_eu_count > 0
        ? `<span class="stat-pill is-warn">${s.non_eu_count}× buiten EU (eSIM)</span>`
        : `<span class="stat-pill is-good">Volledig EU-roaming</span>`,
    ];
    if (s.handbagage) pills.push(`<span class="stat-pill is-good">Handbagage-modus</span>`);
    summaryStats.innerHTML = pills.join("");

    insightsStrip.innerHTML = d.insights
      .map(
        (ins) =>
          `<div class="insight-card tone-${ins.tone}"><strong>${ins.title}</strong><p>${ins.body}</p></div>`
      )
      .join("");

    renderPackingList(d);
    renderCountriesDossier(d);
    renderTimeline(d);
  }

  function renderPackingList(d) {
    const checks = readJSON(STORAGE_CHECKS, {});
    const custom = readJSON(STORAGE_CUSTOM, []);
    const allCats = [...d.categories];
    if (custom.length) {
      allCats.push({
        id: "eigen",
        title: "Jouw eigen items",
        items: custom.map((c) => ({ id: c.id, label: c.label, custom: true })),
      });
    }

    let total = 0;
    let done = 0;
    for (const cat of allCats) {
      for (const it of cat.items) {
        total++;
        if (checks[it.id]) done++;
      }
    }
    const pct = total ? Math.round((done / total) * 100) : 0;
    packProgressLabel.textContent = `${done} van ${total} ingepakt`;
    packProgressPct.textContent = `${pct}%`;
    packProgressBar.style.width = `${pct}%`;
    badgePack.textContent = `${done}/${total}`;

    packingGrid.innerHTML = allCats
      .map((cat) => {
        const visibleItems = cat.items.filter((it) => {
          const isDone = Boolean(checks[it.id]);
          if (state.packFilter === "todo") return !isDone;
          if (state.packFilter === "done") return isDone;
          return true;
        });
        if (!visibleItems.length) return "";
        const catDone = cat.items.filter((it) => checks[it.id]).length;
        return `
          <div class="pack-category">
            <h3><span>${cat.title}</span><span class="cat-count">${catDone}/${cat.items.length}</span></h3>
            <ul class="pack-list">
              ${visibleItems
                .map((it) => {
                  const checked = Boolean(checks[it.id]);
                  return `
                    <li class="pack-item${checked ? " is-checked" : ""}">
                      <label>
                        <input type="checkbox" data-item-id="${it.id}" ${checked ? "checked" : ""}>
                        <span class="pack-item-body">
                          <span class="pack-item-label">${escapeHtml(it.label)}</span>
                          ${it.note ? `<small class="pack-item-note">${escapeHtml(it.note)}</small>` : ""}
                          ${it.reason ? `<span class="reason-tag">${escapeHtml(it.reason)}</span>` : ""}
                        </span>
                        ${it.custom ? `<button type="button" class="custom-del" data-del-custom="${it.id}" title="Verwijder">×</button>` : ""}
                      </label>
                    </li>`;
                })
                .join("")}
            </ul>
          </div>`;
      })
      .join("");
  }

  packingGrid.addEventListener("change", (e) => {
    const id = e.target?.dataset?.itemId;
    if (!id) return;
    const checks = readJSON(STORAGE_CHECKS, {});
    if (e.target.checked) checks[id] = true;
    else delete checks[id];
    writeJSON(STORAGE_CHECKS, checks);
    if (currentDossier) renderPackingList(currentDossier);
  });

  packingGrid.addEventListener("click", (e) => {
    const delId = e.target?.dataset?.delCustom;
    if (!delId) return;
    e.preventDefault();
    const list = readJSON(STORAGE_CUSTOM, []).filter((c) => c.id !== delId);
    writeJSON(STORAGE_CUSTOM, list);
    if (currentDossier) renderPackingList(currentDossier);
  });

  function renderCountriesDossier(d) {
    countriesDossier.innerHTML = d.countries
      .map((c) => {
        const waterLabel =
          c.water === "drinkbaar" ? "Drinkbaar" : c.water === "voorzichtig" ? "Wisselend" : "Niet drinkbaar";
        const plugBadge = c.adapter_needed
          ? `<span class="is-warn">Adapter nodig</span>`
          : c.partial_adapter
          ? `Meestal geen adapter`
          : `<span class="is-good">Geen adapter nodig</span>`;
        return `
          <article class="country-dossier-card">
            <div class="country-dossier-head">
              <div class="country-dossier-title">
                <span class="stop-num">${c.order}</span>
                <h3>${c.flag} <a href="${c.page_url}">${c.name}</a></h3>
                <span class="days-pill">${c.days} dagen</span>
              </div>
              ${c.has_map ? `<img class="dossier-sil" src="/static/maps/${c.code.toLowerCase()}.svg" alt="" width="56" height="40" loading="lazy">` : ""}
            </div>
            <div class="mini-facts-grid">
              <div><span>Stopcontact</span><strong>${c.plugs_label} (${c.voltage}) · ${plugBadge}</strong></div>
              <div><span>Kraanwater</span><strong>${waterLabel}</strong></div>
              <div><span>Valuta</span><strong>${c.currency_code} · ${c.currency_name}</strong></div>
              <div><span>Beste reistijd</span><strong>${c.best_months_label}</strong></div>
            </div>
            <p class="dossier-visa"><strong>Visum &amp; paspoort:</strong> ${escapeHtml(c.visa)}</p>
            <ul class="tips-list">
              ${c.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}
            </ul>
            <div class="dossier-card-foot">
              <a href="${c.page_url}">Volledige pagina ${c.name} →</a>
              <a href="${c.esim_url}" target="_blank" rel="noopener">eSIMs voor ${c.name} ↗</a>
            </div>
          </article>`;
      })
      .join("");
  }

  function renderEsimAdvice(data) {
    const parts = [];

    if (data.multi_bundles?.length) {
      parts.push(`
        <div class="bundle-highlight">
          <strong>Slimme optie: één regionale bundel voor meerdere landen op je route</strong>
          <div class="bundle-grid">
            ${data.multi_bundles
              .map(
                (b) => `
              <div class="bundle-card">
                <div>
                  <strong>${escapeHtml(b.provider_name)} · ${escapeHtml(b.bundle_name)}</strong>
                  <span>Dekt ${escapeHtml(b.covered_names.join(", "))} (${b.bundle_total_countries} landen totaal) · ${escapeHtml(b.data_label)} · ${escapeHtml(b.days_label)}</span>
                </div>
                <a class="esim-price-pill" href="${b.url}" target="_blank" rel="noopener">${b.price_label}</a>
              </div>`
              )
              .join("")}
          </div>
        </div>`);
    }

    const cards = [];
    for (const c of data.eu_stops || []) {
      cards.push(`
        <div class="card-surface">
          <h3>${c.flag} ${escapeHtml(c.name)} <span class="days-pill">${c.days}d</span></h3>
          <div class="esim-eu-box">
            <strong>Geen eSIM nodig — EU-roaming actief</strong>
            <p>Met je Nederlandse bundel internet je hier zonder extra kosten. Check bij lange reizen alleen de fair-use limiet van je provider.</p>
          </div>
        </div>`);
    }

    for (const c of data.non_eu_stops || []) {
      const plansHtml = c.plans?.length
        ? `<ul class="esim-mini-list">
            ${c.plans
              .slice(0, 4)
              .map(
                (p) => `
              <li>
                <div>
                  <strong>${escapeHtml(p.provider_name)}${p.has_5g ? " · 5G" : ""}</strong>
                  <span>${escapeHtml(p.data_label)} · ${escapeHtml(p.days_label)}${p.per_unit_label ? ` (${p.per_unit_label})` : ""}</span>
                  ${p.data_note ? `<small class="plan-note">${escapeHtml(p.data_note)}</small>` : ""}
                  <small class="plan-note">${escapeHtml(p.vat_label)}${p.networks?.length ? ` · ${escapeHtml(p.networks.join(", "))}` : ""}</small>
                </div>
                <a class="esim-price-pill" href="${p.url}" target="_blank" rel="noopener">${p.price_label}</a>
              </li>`
              )
              .join("")}
          </ul>`
        : `<p class="muted" style="margin:12px 0">Bekijk de actuele bundels voor ${escapeHtml(c.name)} (${c.days} dagen, ${c.recommended_label}) direct op esimreisvergelijker.nl.</p>`;

      cards.push(`
        <div class="card-surface">
          <h3>${c.flag} ${escapeHtml(c.name)} <span class="days-pill">${c.days}d · advies ${escapeHtml(c.recommended_label)}</span></h3>
          ${plansHtml}
          <a class="btn-outline btn-sm btn-full" href="${c.compare_url}" target="_blank" rel="noopener">Alle ${c.plan_count ? c.plan_count + " " : ""}eSIMs voor ${escapeHtml(c.name)} vergelijken ↗</a>
        </div>`);
    }

    parts.push(`<div class="esim-stops-grid">${cards.join("")}</div>`);
    if (data.updated_at) {
      parts.push(`<p class="micro-note">Live prijzen via <a href="https://esimreisvergelijker.nl" target="_blank" rel="noopener">esimreisvergelijker.nl</a> · laatst bijgewerkt op ${data.updated_at.slice(0, 10)}</p>`);
    }
    esimContainer.innerHTML = parts.join("");
  }

  function renderTimeline(d) {
    timelineContainer.innerHTML = d.timeline
      .map(
        (ph) => `
        <div class="timeline-card">
          <h3>${escapeHtml(ph.phase)}</h3>
          <ul>${ph.tasks.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
        </div>`
      )
      .join("");
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // --- BOOT ---
  fetch("/api/world")
    .then((r) => r.json())
    .then((data) => {
      world = data;
      for (const c of data.countries) countryMap.set(c.code, c);
      renderWorldSVG();
      renderStopsStrip();
      if (state.stops.length) {
        applyViewBox(computeFitBox(state.stops.map((s) => s.code)));
        scheduleTripFetch();
      }
    })
    .catch(() => {
      mapHint.textContent = "Wereldkaart kon niet laden — ververs de pagina.";
    });
})();
