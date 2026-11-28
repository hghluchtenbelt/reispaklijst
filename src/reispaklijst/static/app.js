/* Reispaklijst.nl — Interactive World Map Picker (/) & Dedicated Trip Dossier (/reis) */
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const STORAGE_CHECKS = "reispaklijst_checks_v1";
  const STORAGE_CUSTOM = "reispaklijst_custom_v1";

  const CATEGORY_ICONS = {
    documenten:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="3" width="16" height="18" rx="2"/><circle cx="12" cy="10" r="2.5"/><path d="M8.5 16.5h7"/></svg>',
    elektronica:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0V8zM12 18v4"/></svg>',
    kleding:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 4 3 7l3 2v11h12V9l3-2-3-3-3 1.5a4 4 0 0 1-6 0L6 4z"/></svg>',
    gezondheid:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="15" rx="3"/><path d="M12 9v7M8.5 12.5h7"/></svg>',
    onderweg:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 20V9a6 6 0 0 1 12 0v11a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1z"/><path d="M9 9V6a3 3 0 0 1 6 0v3M6 14h12"/></svg>',
    eigen:
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>',
  };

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

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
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

  function buildTripQuery(st) {
    const params = new URLSearchParams();
    if (st.stops.length) {
      params.set("route", st.stops.map((s) => `${s.code}:${s.days}`).join(","));
    }
    if (st.styles && st.styles.size) {
      params.set("stijl", [...st.styles].join(","));
    }
    if (st.month) params.set("maand", String(st.month));
    if (st.handbagage) params.set("handbagage", "1");
    if (st.gezelschap && st.gezelschap !== "solo") params.set("gezelschap", st.gezelschap);
    return params.toString();
  }

  // --- 1. STATIC CHECKLIST PERSISTENCE (SEO pages: country, route, style) ---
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

  // --- 3. HOME PAGE: CALM WORLD MAP ROUTE PICKER -> NAVIGATES TO /reis ---
  const pickerEl = document.querySelector("[data-route-picker]");
  if (pickerEl) {
    initRoutePicker(pickerEl);
  }

  function initRoutePicker(root) {
    const initial = JSON.parse(root.dataset.routePicker || "{}");
    const state = {
      stops: Array.isArray(initial.stops) ? initial.stops : [],
      styles: new Set(initial.styles || []),
      month: initial.month || "",
      handbagage: Boolean(initial.handbagage),
      gezelschap: initial.gezelschap || "solo",
    };

    let world = null;
    const countryMap = new Map();
    const shapeMap = new Map();
    let smallShapes = [];
    let viewBox = [180, 110, 6040, 2944];
    let animFrame = null;

    const svg = document.getElementById("world-svg");
    const gOther = document.getElementById("map-other");
    const gCountries = document.getElementById("map-countries");
    const gDots = document.getElementById("map-dots");
    const gRoutes = document.getElementById("map-routes");
    const gPins = document.getElementById("map-pins");
    const tooltip = document.getElementById("map-tooltip");

    const searchInput = document.getElementById("country-search");
    const btnSearchGo = document.getElementById("btn-search-go");
    const searchDropdown = document.getElementById("search-results");
    const quickPresets = document.getElementById("quick-presets");
    const departureBar = document.getElementById("departure-bar");
    const stopsList = document.getElementById("route-stops");
    const btnOpenDossier = document.getElementById("btn-open-dossier");
    const btnOpenLabel = document.getElementById("btn-open-dossier-label");
    const btnClear = document.getElementById("btn-clear-route");
    const btnMapReset = document.getElementById("btn-map-reset");

    function svgUnitsPerPx() {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return viewBox[2] / 720;
      return viewBox[2] / rect.width;
    }

    function applyViewBox(vb) {
      viewBox = vb;
      svg.setAttribute("viewBox", vb.map((n) => Math.round(n)).join(" "));
      if (btnMapReset && world) {
        btnMapReset.hidden = vb[2] >= world.width * 0.88;
      }
      drawSmallDots();
      drawRouteOverlay();
    }

    function animateViewBox(target, duration = 340) {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        applyViewBox(target);
        return;
      }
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
      const minW = world.width * 0.14;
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
      const margin = 0.4;
      let w = (x1 - x0) * (1 + 2 * margin);
      let h = (y1 - y0) * (1 + 2 * margin);
      w = Math.max(w, (h * world.width) / world.height, world.width * 0.28);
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

    let dragInfo = null;
    svg.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      dragInfo = { startX: e.clientX, startY: e.clientY, startVB: [...viewBox], moved: false };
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
        applyViewBox(
          clampViewBox([
            dragInfo.startVB[0] - dx * scaleX,
            dragInfo.startVB[1] - dy * scaleY,
            dragInfo.startVB[2],
            dragInfo.startVB[3],
          ])
        );
      }
    });
    window.addEventListener("pointerup", () => {
      if (!dragInfo) return;
      const wasDrag = dragInfo.moved;
      dragInfo = null;
      svg.classList.remove("is-dragging");
      if (wasDrag) svg._suppressClickUntil = performance.now() + 80;
    });
    svg.addEventListener(
      "wheel",
      (e) => {
        if (!e.ctrlKey && !e.metaKey) return;
        e.preventDefault();
        const rect = svg.getBoundingClientRect();
        zoomBy(e.deltaY > 0 ? 1.25 : 0.78, (e.clientX - rect.left) / rect.width, (e.clientY - rect.top) / rect.height);
      },
      { passive: false }
    );
    window.addEventListener("resize", () => {
      if (world) {
        drawSmallDots();
        drawRouteOverlay();
      }
    });

    function renderWorldSVG() {
      if (!world) return;
      if (world.other) {
        const p = document.createElementNS(SVG_NS, "path");
        p.setAttribute("d", world.other);
        p.setAttribute("class", "map-other-land");
        gOther.appendChild(p);
      }
      const frag = document.createDocumentFragment();
      smallShapes = [];
      for (const shape of world.shapes) {
        shapeMap.set(shape.code, shape);
        const path = document.createElementNS(SVG_NS, "path");
        path.setAttribute("d", shape.d);
        path.setAttribute("class", "map-country");
        path.dataset.code = shape.code;
        frag.appendChild(path);
        if (shape.small) smallShapes.push(shape);
      }
      gCountries.appendChild(frag);
      updateMapHighlights();
      drawSmallDots();
      drawRouteOverlay();
    }

    function drawSmallDots() {
      gDots.innerHTML = "";
      if (!world || !smallShapes.length) return;
      const selected = new Set(state.stops.map((s) => s.code));
      const isClose = viewBox[2] < world.width * 0.52;
      if (!isClose && selected.size === 0) return;

      const unit = svgUnitsPerPx();
      const dotR = unit * 3.8;
      const frag = document.createDocumentFragment();
      for (const sh of smallShapes) {
        const isSel = selected.has(sh.code);
        if (!isClose && !isSel) continue;
        if (
          sh.x < viewBox[0] - 40 ||
          sh.x > viewBox[0] + viewBox[2] + 40 ||
          sh.y < viewBox[1] - 40 ||
          sh.y > viewBox[1] + viewBox[3] + 40
        ) {
          continue;
        }
        const dot = document.createElementNS(SVG_NS, "circle");
        dot.setAttribute("cx", sh.x);
        dot.setAttribute("cy", sh.y);
        dot.setAttribute("r", String(isSel ? dotR * 1.3 : dotR));
        dot.setAttribute("class", `map-small-dot${isSel ? " is-selected" : ""}`);
        dot.dataset.code = sh.code;
        frag.appendChild(dot);
      }
      gDots.appendChild(frag);
    }

    function updateMapHighlights() {
      const selected = new Set(state.stops.map((s) => s.code));
      gCountries.querySelectorAll("[data-code]").forEach((el) => {
        el.classList.toggle("is-selected", selected.has(el.dataset.code));
      });
    }

    function drawRouteOverlay() {
      gRoutes.innerHTML = "";
      gPins.innerHTML = "";
      if (!world || !state.stops.length) return;

      const pts = state.stops
        .map((s, idx) => {
          const sh = shapeMap.get(s.code);
          const meta = countryMap.get(s.code);
          return sh && meta ? { x: sh.x, y: sh.y, code: s.code, name: meta.name, days: s.days, idx: idx + 1 } : null;
        })
        .filter(Boolean);

      for (let i = 0; i < pts.length - 1; i++) {
        const a = pts[i];
        const b = pts[i + 1];
        const dist = Math.hypot(b.x - a.x, b.y - a.y);
        const lift = Math.min(dist * 0.25, 340);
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

      const unit = svgUnitsPerPx();
      const pinR = unit * 10.5;
      const pinFont = unit * 10.5;
      const labelFont = unit * 11.5;
      const labelPadX = unit * 8;
      const labelH = unit * 22;
      const placedLabels = pts.map((p) => ({
        x: p.x - pinR,
        y: p.y - pinR,
        w: pinR * 2,
        h: pinR * 2,
      }));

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
        t.setAttribute("font-size", pinFont);
        t.setAttribute("class", "route-pin-text");
        t.textContent = String(pt.idx);

        const labelStr = `${pt.name} ${pt.days}d`;
        const estW = Math.max(unit * 54, labelStr.length * unit * 7 + labelPadX * 2);
        const gap = pinR + unit * 6;
        const candidates = [
          { x: pt.x + gap, y: pt.y - labelH / 2 },
          { x: pt.x - gap - estW, y: pt.y - labelH / 2 },
          { x: pt.x - estW / 2, y: pt.y - pinR - labelH - unit * 4 },
          { x: pt.x - estW / 2, y: pt.y + pinR + unit * 4 },
        ];
        let chosen = candidates[0];
        for (const cand of candidates) {
          const overlaps = placedLabels.some(
            (b) =>
              cand.x < b.x + b.w + unit * 4 &&
              cand.x + estW + unit * 4 > b.x &&
              cand.y < b.y + b.h + unit * 4 &&
              cand.y + labelH + unit * 4 > b.y
          );
          const inBounds =
            cand.x > viewBox[0] + unit * 8 && cand.x + estW < viewBox[0] + viewBox[2] - unit * 46;
          if (!overlaps && inBounds) {
            chosen = cand;
            break;
          }
        }
        placedLabels.push({ x: chosen.x, y: chosen.y, w: estW, h: labelH });

        const rect = document.createElementNS(SVG_NS, "rect");
        rect.setAttribute("x", chosen.x);
        rect.setAttribute("y", chosen.y);
        rect.setAttribute("width", estW);
        rect.setAttribute("height", labelH);
        rect.setAttribute("rx", unit * 5);
        rect.setAttribute("class", "route-label-bg");

        const lt = document.createElementNS(SVG_NS, "text");
        lt.setAttribute("x", chosen.x + labelPadX);
        lt.setAttribute("y", chosen.y + labelH / 2);
        lt.setAttribute("font-size", labelFont);
        lt.setAttribute("class", "route-label-text");
        lt.innerHTML = `${escapeHtml(pt.name)} <tspan class="route-label-days">${pt.days}d</tspan>`;

        g.appendChild(rect);
        g.appendChild(lt);
        g.appendChild(c);
        g.appendChild(t);
        gPins.appendChild(g);
      }
    }

    function handleMapHover(e) {
      const code = e.target?.dataset?.code;
      if (!code || dragInfo?.moved) {
        tooltip.hidden = true;
        return;
      }
      const meta = countryMap.get(code);
      if (!meta) return;
      const inRoute = state.stops.some((s) => s.code === code);
      const stageRect = svg.parentElement.getBoundingClientRect();
      const left = e.clientX - stageRect.left;
      const top = e.clientY - stageRect.top;
      const flip = left > stageRect.width - 220;
      tooltip.style.left = `${left}px`;
      tooltip.style.top = `${top}px`;
      tooltip.style.transform = flip ? "translate(calc(-100% - 14px), -50%)" : "translate(14px, -50%)";
      const statusText = inRoute ? "In je route (klik om te verwijderen)" : "Klik om toe te voegen";
      tooltip.innerHTML = `<strong>${escapeHtml(meta.name)} (${meta.code})</strong><span>${statusText} · ${meta.eu ? "EU-roaming" : "eSIM"}</span>`;
      tooltip.hidden = false;
    }

    function handleMapClick(e) {
      if (performance.now() < (svg._suppressClickUntil || 0)) return;
      const code = e.target?.dataset?.code;
      if (!code || !countryMap.has(code)) return;
      toggleCountry(code);
    }

    gCountries.addEventListener("pointermove", handleMapHover);
    gDots.addEventListener("pointermove", handleMapHover);
    svg.addEventListener("pointerleave", () => {
      tooltip.hidden = true;
    });
    gCountries.addEventListener("click", handleMapClick);
    gDots.addEventListener("click", handleMapClick);

    document.querySelectorAll("[data-zoom]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const act = btn.dataset.zoom;
        if (act === "in") zoomBy(0.72);
        else if (act === "out") zoomBy(1.38);
        else if (act === "reset") animateViewBox(world ? [...world.whole] : [180, 110, 6040, 2944]);
      });
    });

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
      onPickerChanged(true);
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
      onPickerChanged(false);
    }

    function onPickerChanged(autoZoom) {
      updateMapHighlights();
      drawSmallDots();
      drawRouteOverlay();
      renderDepartureBar();
      if (autoZoom && state.stops.length) {
        animateViewBox(computeFitBox(state.stops.map((s) => s.code)));
      }
    }

    function renderDepartureBar() {
      stopsList.innerHTML = "";
      const hasStops = state.stops.length > 0;
      if (quickPresets) quickPresets.hidden = hasStops;
      if (departureBar) departureBar.hidden = !hasStops;
      if (!hasStops) return;

      const qs = buildTripQuery(state);
      const totalDays = state.stops.reduce((acc, s) => acc + s.days, 0);
      if (btnOpenDossier) btnOpenDossier.href = `/reis?${qs}`;
      if (btnOpenLabel) {
        btnOpenLabel.textContent =
          state.stops.length === 1
            ? `Open dossier ${countryMap.get(state.stops[0].code)?.name || ""} (${totalDays}d)`
            : `Open mijn reisdossier (${state.stops.length} landen · ${totalDays}d)`;
      }

      state.stops.forEach((stop, idx) => {
        const meta = countryMap.get(stop.code);
        if (!meta) return;

        const li = document.createElement("li");
        li.className = "stop-pill";
        li.draggable = true;
        li.dataset.idx = String(idx);
        li.title = "Sleep om de volgorde aan te passen";
        li.innerHTML = `
          <span class="stop-num">${idx + 1}</span>
          <span class="stop-name">${escapeHtml(meta.name)}</span>
          <span class="day-stepper">
            <button type="button" data-act="dec" aria-label="Minder dagen voor ${escapeHtml(meta.name)}">−</button>
            <span>${stop.days}d</span>
            <button type="button" data-act="inc" aria-label="Meer dagen voor ${escapeHtml(meta.name)}">+</button>
          </span>
          <button type="button" class="stop-remove" data-act="remove" title="Verwijder ${escapeHtml(meta.name)}" aria-label="Verwijder ${escapeHtml(meta.name)}">×</button>
        `;

        li.addEventListener("click", (e) => {
          const act = e.target?.dataset?.act;
          if (!act) return;
          if (act === "dec") {
            stop.days = Math.max(1, stop.days - (stop.days > 14 ? 2 : 1));
            onPickerChanged(false);
          } else if (act === "inc") {
            stop.days = Math.min(180, stop.days + (stop.days >= 14 ? 2 : 1));
            onPickerChanged(false);
          } else if (act === "remove") {
            state.stops.splice(idx, 1);
            onPickerChanged(false);
          }
        });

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

    // Instant country search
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
        searchDropdown.innerHTML = `<div style="padding:10px 14px;color:var(--ink-3);font-size:.88rem">Geen land gevonden voor "${escapeHtml(searchInput.value)}"</div>`;
        searchDropdown.hidden = false;
        return;
      }

      const selected = new Set(state.stops.map((s) => s.code));
      searchDropdown.innerHTML = matches
        .map((c, i) => {
          const added = selected.has(c.code);
          const subText = c.aliases?.length ? `${c.region} (${c.aliases.slice(0, 2).join(", ")})` : c.region;
          return `
            <button type="button" class="search-option${i === 0 ? " is-focused" : ""}" data-code="${c.code}" role="option">
              <span class="search-option-left">
                <span class="iso-code">${c.code}</span>
                <span>
                  <span class="search-option-name">${escapeHtml(c.name)}</span>
                  <span class="search-option-sub">${escapeHtml(subText)}</span>
                </span>
              </span>
              <span class="search-option-tag ${added ? "tag-added" : "tag-eu"}">${added ? "In route" : c.eu ? "EU-roaming" : "eSIM"}</span>
            </button>`;
        })
        .join("");
      searchDropdown.hidden = false;
    }

    function pickFocusedSearch() {
      if (focusedIdx >= 0 && lastMatches[focusedIdx]) {
        addCountry(lastMatches[focusedIdx].code);
        searchInput.value = "";
        searchDropdown.hidden = true;
      } else if (!searchInput.value.trim() && state.stops.length && btnOpenDossier) {
        window.location.href = btnOpenDossier.href;
      } else {
        searchInput.focus();
      }
    }

    searchInput.addEventListener("input", renderSearchDropdown);
    searchInput.addEventListener("focus", renderSearchDropdown);
    btnSearchGo?.addEventListener("click", pickFocusedSearch);
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" && lastMatches.length) {
        e.preventDefault();
        focusedIdx = (focusedIdx + 1) % lastMatches.length;
        searchDropdown.querySelectorAll(".search-option").forEach((el, i) => {
          el.classList.toggle("is-focused", i === focusedIdx);
        });
      } else if (e.key === "ArrowUp" && lastMatches.length) {
        e.preventDefault();
        focusedIdx = (focusedIdx - 1 + lastMatches.length) % lastMatches.length;
        searchDropdown.querySelectorAll(".search-option").forEach((el, i) => {
          el.classList.toggle("is-focused", i === focusedIdx);
        });
      } else if (e.key === "Enter") {
        e.preventDefault();
        pickFocusedSearch();
      } else if (e.key === "Escape") {
        searchDropdown.hidden = true;
      }
    });

    searchDropdown.addEventListener("click", (e) => {
      const btn = e.target.closest(".search-option");
      if (!btn) return;
      addCountry(btn.dataset.code);
      searchInput.value = "";
      searchDropdown.hidden = true;
      searchInput.focus();
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".picker-bar-wrap")) searchDropdown.hidden = true;
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        searchInput.focus();
      }
    });

    document.querySelectorAll(".quick-text-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.stops = btn.dataset.preset.split(",").map((chunk) => {
          const [code, d] = chunk.split(":");
          return { code, days: Number(d) || 7 };
        });
        state.styles = new Set((btn.dataset.styles || "").split(",").filter(Boolean));
        onPickerChanged(true);
      });
    });

    btnClear?.addEventListener("click", () => {
      state.stops = [];
      state.styles.clear();
      onPickerChanged(false);
      animateViewBox(world ? [...world.whole] : [180, 110, 6040, 2944]);
    });

    fetch("/api/world")
      .then((r) => r.json())
      .then((data) => {
        world = data;
        for (const c of data.countries) countryMap.set(c.code, c);
        renderWorldSVG();
        renderDepartureBar();
        if (state.stops.length) {
          applyViewBox(computeFitBox(state.stops.map((s) => s.code)));
        }
      })
      .catch(() => {
        showToast("Wereldkaart kon niet laden — ververs de pagina.");
      });
  }

  // --- 4. DEDICATED /reis TRIP DOSSIER WORKSPACE ---
  const dossierEl = document.querySelector("[data-trip-dossier]");
  if (dossierEl) {
    initTripDossier(dossierEl);
  }

  function initTripDossier(root) {
    const initial = JSON.parse(root.dataset.tripDossier || "{}");
    const state = {
      stops: Array.isArray(initial.stops) ? initial.stops : [],
      styles: new Set(initial.styles || []),
      month: initial.month || "",
      handbagage: Boolean(initial.handbagage),
      gezelschap: initial.gezelschap || "solo",
      usage: initial.usage || "normaal",
      packFilter: "all",
    };

    let currentDossier = null;
    let lastEsimData = null;
    try {
      const ssrDossierEl = document.getElementById("ssr-dossier-data");
      if (ssrDossierEl) currentDossier = JSON.parse(ssrDossierEl.textContent || "null");
      const ssrEsimEl = document.getElementById("ssr-esim-data");
      if (ssrEsimEl) lastEsimData = JSON.parse(ssrEsimEl.textContent || "null");
    } catch {
      /* ignore */
    }

    let esimAbort = null;
    let tripTimer = null;

    const btnEditRoute = document.getElementById("btn-edit-route");
    const miniMapLink = document.querySelector(".mini-map-card");
    const btnToggleOptions = document.getElementById("btn-toggle-options");
    const optionsDrawer = document.getElementById("trip-options-drawer");
    const btnShare = document.getElementById("btn-share");
    const dossierStops = document.getElementById("dossier-stops");
    const sheetTripTitle = document.getElementById("sheet-trip-title");
    const sheetTripSub = document.getElementById("sheet-trip-sub");
    const diagnosticLedger = document.getElementById("diagnostic-ledger");
    const badgePack = document.getElementById("badge-pack");
    const badgeCountries = document.getElementById("badge-countries");
    const badgeEsim = document.getElementById("badge-esim");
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

    function routeKey() {
      return state.stops.map((s) => `${s.code}:${s.days}`).join(",");
    }

    function syncUrl() {
      const qs = buildTripQuery(state);
      const url = qs ? `/reis?${qs}` : "/reis";
      window.history.replaceState(null, "", url);
      const editUrl = qs ? `/?${qs}&edit=1` : "/";
      if (btnEditRoute) btnEditRoute.href = editUrl;
      if (miniMapLink) miniMapLink.href = editUrl;
    }

    function scheduleUpdate(includeEsim = false) {
      syncUrl();
      clearTimeout(tripTimer);
      tripTimer = setTimeout(() => {
        fetchTripDossier();
        if (includeEsim) fetchEsimAdvice();
      }, 60);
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
      if (esimAbort) esimAbort.abort();
      esimAbort = new AbortController();
      esimContainer.innerHTML = `<div class="loading-box">Actuele eSIM-prijzen worden opgehaald via esimreisvergelijker.nl…</div>`;
      try {
        const params = new URLSearchParams({ route: routeKey(), verbruik: state.usage });
        const resp = await fetch(`/api/esim/trip?${params.toString()}`, { signal: esimAbort.signal });
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        lastEsimData = await resp.json();
        if (badgeEsim) {
          if (lastEsimData.non_eu_stops?.length === 0) {
            badgeEsim.textContent = "EU";
            badgeEsim.hidden = false;
          } else if (lastEsimData.separate_total_label) {
            badgeEsim.textContent = `vanaf ${lastEsimData.separate_total_label}`;
            badgeEsim.hidden = false;
          } else {
            badgeEsim.hidden = true;
          }
        }
        renderEsimAdvice(lastEsimData);
        if (currentDossier) renderDiagnosticLedger(currentDossier);
      } catch (err) {
        if (err.name === "AbortError") return;
        esimContainer.innerHTML = `<div class="loading-box">Kon eSIM-advies niet laden. <a href="https://esimreisvergelijker.nl" target="_blank" rel="noopener">Bekijk direct op esimreisvergelijker.nl</a></div>`;
      }
    }

    function renderDiagnosticLedger(d) {
      const s = d.summary;
      const visaNeeded = d.countries.filter((c) => ["eta", "evisa"].includes(c.visa_action));
      const voaCountries = d.countries.filter((c) => c.visa_action === "voa");

      let visaTone = "neutral";
      let visaVal = "Geen visum vooraf";
      let visaSub = s.non_eu_count ? "Geldig NL-paspoort verplicht" : "Paspoort of NL ID-kaart volstaat";
      if (visaNeeded.length) {
        visaTone = "warn";
        visaVal = `Vooraf regelen (${visaNeeded.map((c) => c.name).join(", ")})`;
        visaSub = "Vraag ESTA, eTA of e-visum op tijd aan";
      } else if (voaCountries.length) {
        visaTone = "warn";
        visaVal = `Visum bij aankomst (${voaCountries.map((c) => c.name).join(", ")})`;
        visaSub = "Of regel vooraf online als e-VOA";
      }

      const typeM = d.countries.filter((c) => c.plugs_label.includes("Type M"));
      let plugTone = "good";
      let plugVal = "NL-stekker past overal";
      let plugSub = "Geen reisadapter nodig";
      if (typeM.length) {
        plugTone = "warn";
        plugVal = "Speciale Type M-stekker nodig";
        plugSub = `Voor ${typeM.map((c) => c.name).join(", ")}`;
      } else if (s.adapter_needed) {
        plugTone = "warn";
        plugVal = `Wereldstekker: Type ${s.plugs_needed.join(", ")}`;
        plugSub = "NL-stekkers passen niet direct";
      } else if (s.plugs_needed.length) {
        plugTone = "neutral";
        plugVal = "Platte NL-stekker past";
        plugSub = `Ook Type ${s.plugs_needed.join("/")} op je route`;
      }

      let esimTone = "good";
      let esimVal = "EU-roaming inbegrepen";
      let esimSub = "Eigen NL-bundel werkt zonder extra kosten";
      if (s.non_eu_count > 0) {
        esimTone = s.eu_count > 0 ? "warn" : "neutral";
        esimVal =
          s.eu_count > 0
            ? `Let op grens: ${s.non_eu_count} buiten EU`
            : `${s.non_eu_count} ${s.non_eu_count === 1 ? "land" : "landen"} buiten EU (eSIM)`;
        if (lastEsimData?.separate_total_label) {
          esimSub = `Vanaf ${lastEsimData.separate_total_label} via esimreisvergelijker.nl`;
        } else if (lastEsimData?.multi_bundles?.length) {
          esimSub = `Regionale bundel vanaf ${lastEsimData.multi_bundles[0].price_label}`;
        } else {
          esimSub = "Bekijk live prijzen onder eSIM-advies";
        }
      }

      let tripTone = "neutral";
      const tripVal = `${s.country_count} ${s.country_count === 1 ? "land" : "landen"}, ${s.total_days} dagen`;
      let tripSub = `Valuta: ${s.currencies.slice(0, 3).join(", ")}${s.currencies.length > 3 ? " +" : ""}`;
      if (s.month_name) {
        const off = d.countries.filter((c) => c.month_ok === false).map((c) => c.name);
        if (off.length === 0) {
          tripTone = "good";
          tripSub = `${s.month_name[0].toUpperCase() + s.month_name.slice(1)} is sterke reistijd`;
        } else {
          tripSub = `${s.month_name[0].toUpperCase() + s.month_name.slice(1)}: check weer voor ${off.join(", ")}`;
        }
      }

      const cells = [
        { kicker: "Visum & inreis", val: visaVal, sub: visaSub, tone: visaTone },
        { kicker: "Stopcontact", val: plugVal, sub: plugSub, tone: plugTone },
        { kicker: "Mobiel internet", val: esimVal, sub: esimSub, tone: esimTone },
        { kicker: "Route & valuta", val: tripVal, sub: tripSub, tone: tripTone },
      ];
      diagnosticLedger.innerHTML = cells
        .map(
          (c) => `
          <div class="diag-cell tone-${c.tone}">
            <span class="diag-kicker">${c.kicker}</span>
            <strong class="diag-val">${escapeHtml(c.val)}</strong>
            <span class="diag-sub">${escapeHtml(c.sub)}</span>
          </div>`
        )
        .join("");
    }

    function renderDossier(d) {
      if (badgeCountries) badgeCountries.textContent = String(d.summary.country_count);
      if (sheetTripTitle) sheetTripTitle.textContent = d.countries.map((c) => c.name).join(" → ");
      if (sheetTripSub) {
        const bits = [
          `${d.summary.total_days} dagen`,
          `${d.summary.country_count} ${d.summary.country_count === 1 ? "land" : "landen"}`,
        ];
        if (d.summary.month_name) bits.push(d.summary.month_name);
        if (d.summary.handbagage) bits.push("alleen handbagage");
        sheetTripSub.textContent = bits.join(" · ");
      }
      renderDiagnosticLedger(d);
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
      if (packProgressLabel) packProgressLabel.textContent = `${done} van ${total} ingepakt`;
      if (packProgressPct) packProgressPct.textContent = `${pct}%`;
      if (packProgressBar) packProgressBar.style.transform = `scaleX(${total ? done / total : 0})`;
      if (badgePack) badgePack.textContent = `${done}/${total}`;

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
          const iconSvg = CATEGORY_ICONS[cat.id] || CATEGORY_ICONS.eigen;
          return `
            <div class="pack-category">
              <div class="pack-category-head">
                <h2 class="pack-cat-title"><span class="cat-icon" aria-hidden="true">${iconSvg}</span><span>${escapeHtml(cat.title)}</span></h2>
                <span class="cat-count">${catDone}/${cat.items.length}</span>
              </div>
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

    function renderCountriesDossier(d) {
      countriesDossier.innerHTML = d.countries
        .map((c) => {
          const waterLabel =
            c.water === "drinkbaar" ? "Drinkbaar" : c.water === "voorzichtig" ? "Wisselend" : "Niet drinkbaar";
          return `
            <article class="country-dossier-block">
              <div class="country-dossier-head">
                <div class="country-dossier-title">
                  <span class="stop-num">${c.order}</span>
                  <h2><a href="${c.page_url}">${escapeHtml(c.name)}</a></h2>
                  <span class="days-pill">${c.days} dagen</span>
                </div>
                ${c.has_map ? `<img class="dossier-sil" src="/static/maps/${c.code.toLowerCase()}.svg" alt="" width="54" height="38" loading="lazy">` : ""}
              </div>
              <div class="mini-facts-grid">
                <div><span>Stopcontact</span><strong>${c.plugs_label} (${c.voltage})</strong></div>
                <div><span>Kraanwater</span><strong>${waterLabel}</strong></div>
                <div><span>Valuta</span><strong>${c.currency_code} (${escapeHtml(c.currency_name)})</strong></div>
                <div><span>Beste reistijd</span><strong>${c.best_months_label}</strong></div>
              </div>
              <p class="dossier-visa"><strong>Visum &amp; paspoort:</strong> ${escapeHtml(c.visa)}</p>
              <ul class="tips-list">
                ${c.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}
              </ul>
              <div class="dossier-card-foot">
                <a href="${c.page_url}">Volledige landengids ${escapeHtml(c.name)} →</a>
                <a href="${c.esim_url}" target="_blank" rel="noopener">eSIMs voor ${escapeHtml(c.name)} ↗</a>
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
            <div class="bundle-list">
              ${data.multi_bundles
                .map(
                  (b) => `
                <div class="bundle-row">
                  <div>
                    <strong>${escapeHtml(b.provider_name)} — ${escapeHtml(b.bundle_name)}</strong>
                    <span>Dekt ${escapeHtml(b.covered_names.join(", "))} (${b.bundle_total_countries} landen totaal) · ${escapeHtml(b.data_label)} · ${escapeHtml(b.days_label)}</span>
                  </div>
                  <a class="esim-price-pill" href="${b.url}" target="_blank" rel="noopener">${b.price_label}</a>
                </div>`
                )
                .join("")}
            </div>
          </div>`);
      }

      const blocks = [];
      for (const c of data.eu_stops || []) {
        blocks.push(`
          <div class="esim-stop-block">
            <h3>${escapeHtml(c.name)} <span class="days-pill">${c.days}d</span></h3>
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
                    <strong>${escapeHtml(p.provider_name)}${p.has_5g ? ' <small class="tag-5g">5G</small>' : ""}</strong>
                    <span>${escapeHtml(p.data_label)} · ${escapeHtml(p.days_label)}${p.per_unit_label ? ` (${p.per_unit_label})` : ""}</span>
                    ${p.data_note ? `<small class="plan-note">${escapeHtml(p.data_note)}</small>` : ""}
                    <small class="plan-note">${escapeHtml(p.vat_label)}${p.networks?.length ? ` · ${escapeHtml(p.networks.join(", "))}` : ""}</small>
                  </div>
                  <a class="esim-price-pill" href="${p.url}" target="_blank" rel="noopener">${p.price_label}</a>
                </li>`
                )
                .join("")}
            </ul>`
          : `<p class="muted">Bekijk actuele bundels voor ${escapeHtml(c.name)} direct op esimreisvergelijker.nl.</p>`;

        blocks.push(`
          <div class="esim-stop-block">
            <h3>${escapeHtml(c.name)} <span class="days-pill">${c.days}d · advies ${escapeHtml(c.recommended_label)}</span></h3>
            ${plansHtml}
            <a class="section-more" href="${c.compare_url}" target="_blank" rel="noopener">Alle ${c.plan_count ? c.plan_count + " " : ""}eSIMs voor ${escapeHtml(c.name)} vergelijken ↗</a>
          </div>`);
      }

      parts.push(`<div class="esim-stops-grid">${blocks.join("")}</div>`);
      if (data.updated_at) {
        parts.push(
          `<p class="micro-note">Live prijzen via <a href="https://esimreisvergelijker.nl" target="_blank" rel="noopener">esimreisvergelijker.nl</a> · bijgewerkt op ${data.updated_at.slice(0, 10)}</p>`
        );
      }
      esimContainer.innerHTML = parts.join("");
    }

    function renderTimeline(d) {
      timelineContainer.innerHTML = d.timeline
        .map(
          (ph) => `
          <div class="timeline-col">
            <h3>${escapeHtml(ph.phase)}</h3>
            <ul>${ph.tasks.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
          </div>`
        )
        .join("");
    }

    // Event wiring on /reis
    btnToggleOptions?.addEventListener("click", () => {
      const willOpen = optionsDrawer.hidden;
      optionsDrawer.hidden = !willOpen;
      btnToggleOptions.setAttribute("aria-expanded", String(willOpen));
    });

    dossierStops?.addEventListener("click", (e) => {
      const act = e.target?.dataset?.act;
      const code = e.target?.dataset?.code;
      if (!act || !code) return;
      const stop = state.stops.find((s) => s.code === code);
      if (!stop) return;
      if (act === "dec") stop.days = Math.max(1, stop.days - (stop.days > 14 ? 2 : 1));
      else if (act === "inc") stop.days = Math.min(180, stop.days + (stop.days >= 14 ? 2 : 1));
      const li = e.target.closest(".stop-pill");
      const lbl = li?.querySelector("[data-days-label]");
      if (lbl) lbl.textContent = `${stop.days}d`;
      scheduleUpdate(true);
    });

    document.querySelectorAll("#style-chips .toggle-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.style;
        if (state.styles.has(id)) state.styles.delete(id);
        else state.styles.add(id);
        btn.classList.toggle("is-active", state.styles.has(id));
        scheduleUpdate(false);
      });
    });

    selectMonth?.addEventListener("change", () => {
      state.month = selectMonth.value ? Number(selectMonth.value) : "";
      scheduleUpdate(false);
    });

    selectGezelschap?.addEventListener("change", () => {
      state.gezelschap = selectGezelschap.value;
      scheduleUpdate(false);
    });

    toggleHandbagage?.addEventListener("click", () => {
      state.handbagage = !state.handbagage;
      toggleHandbagage.classList.toggle("is-active", state.handbagage);
      toggleHandbagage.setAttribute("aria-pressed", String(state.handbagage));
      scheduleUpdate(false);
    });

    btnShare?.addEventListener("click", async () => {
      syncUrl();
      try {
        await navigator.clipboard.writeText(window.location.href);
        showToast("Link naar jouw reisdossier gekopieerd");
      } catch {
        showToast("Kopieer de URL uit je adresbalk om te delen");
      }
    });

    document.getElementById("btn-print-list")?.addEventListener("click", () => window.print());

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.dataset.tab;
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

    document.querySelectorAll("[data-pack-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.packFilter = btn.dataset.packFilter;
        document.querySelectorAll("[data-pack-filter]").forEach((b) =>
          b.classList.toggle("is-active", b.dataset.packFilter === state.packFilter)
        );
        if (currentDossier) renderPackingList(currentDossier);
      });
    });

    document.querySelectorAll("[data-usage]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.usage = btn.dataset.usage;
        document.querySelectorAll("[data-usage]").forEach((b) =>
          b.classList.toggle("is-active", b.dataset.usage === state.usage)
        );
        fetchEsimAdvice();
      });
    });

    packingGrid?.addEventListener("change", (e) => {
      const id = e.target?.dataset?.itemId;
      if (!id) return;
      const checks = readJSON(STORAGE_CHECKS, {});
      if (e.target.checked) checks[id] = true;
      else delete checks[id];
      writeJSON(STORAGE_CHECKS, checks);
      if (currentDossier) renderPackingList(currentDossier);
    });

    packingGrid?.addEventListener("click", (e) => {
      const delId = e.target?.dataset?.delCustom;
      if (!delId) return;
      e.preventDefault();
      const list = readJSON(STORAGE_CUSTOM, []).filter((c) => c.id !== delId);
      writeJSON(STORAGE_CUSTOM, list);
      if (currentDossier) renderPackingList(currentDossier);
    });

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

    document.getElementById("btn-copy-list")?.addEventListener("click", async () => {
      if (!currentDossier) return;
      const checks = readJSON(STORAGE_CHECKS, {});
      const custom = readJSON(STORAGE_CUSTOM, []);
      const lines = [
        `Reispaklijst: ${currentDossier.countries.map((c) => `${c.name} (${c.days}d)`).join(" - ")}`,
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
        showToast("Paklijst gekopieerd voor WhatsApp of Notities");
      } catch {
        showToast("Kopiëren mislukt");
      }
    });

    // Hydrate saved localStorage checkmarks & category icons right away on /reis
    if (currentDossier) {
      renderPackingList(currentDossier);
    }
  }
})();
