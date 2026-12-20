/* Configurador Interactivo 1:1 — EL TALLER DE CARLOS
 * Static zero-backend app powered by window.TALLER_CATALOG.
 * Supports Pointer Events (mouse + touch), exact rotated bounding boxes,
 * live rotation handle, real-time screw/gap alerts, modular label splitting,
 * custom tool sketches, WhatsApp URL-hash sharing, and PNG/Print export.
 */
(function () {
  "use strict";

  const CATALOG = window.TALLER_CATALOG;
  if (!CATALOG) {
    console.error("TALLER_CATALOG no se cargó.");
    return;
  }

  const SVG_NS = "http://www.w3.org/2000/svg";
  const STORAGE_KEY = "taller_carlos_state_v2";
  const LEGACY_STORAGE_KEY = "taller_carlos_design_v1";
  const PANELS = CATALOG.panels;
  const PANEL_W = PANELS.width_mm;
  const PANEL_H = PANELS.height_mm;
  const GAP = PANELS.gap_between_panels_mm;
  const TOTAL_W = PANELS.total_width_mm;
  const INSET_X = PANELS.wall_holes.inset_x_mm;
  const INSET_Y = PANELS.wall_holes.inset_y_mm;
  const CAP_R = PANELS.wall_holes.screw_cap_diameter_mm / 2.0;

  // Lookup maps
  const vinylMap = new Map(CATALOG.vinyl_items.map((it) => [it.id, it]));
  const sublabelMap = new Map(CATALOG.sublabel_items.map((it) => [it.id, it]));
  const hardwareMap = new Map(CATALOG.hardware_items.map((it) => [it.id, it]));

  // All 16 corner wall-screw centers in global 1618 x 800 mm coordinates
  const SCREW_CENTERS = [];
  PANELS.definitions.forEach((p) => {
    const ox = p.offset_x_mm;
    SCREW_CENTERS.push(
      { panelId: p.id, panelNum: p.number, x: ox + INSET_X, y: INSET_Y, top: true },
      { panelId: p.id, panelNum: p.number, x: ox + PANEL_W - INSET_X, y: INSET_Y, top: true },
      { panelId: p.id, panelNum: p.number, x: ox + INSET_X, y: PANEL_H - INSET_Y, top: false },
      { panelId: p.id, panelNum: p.number, x: ox + PANEL_W - INSET_X, y: PANEL_H - INSET_Y, top: false }
    );
  });

  // Application state
  let state = {
    headerPanelId: CATALOG.header_default_panel_id || "panel_2",
    items: [], // { uid, def_id, kind: 'vinyl'|'sublabel'|'hardware'|'custom', cx, cy, angle, flipX }
    customDefs: [], // { id, name, width_mm, height_mm, shape, color }
  };

  let ui = {
    selectedUid: null,
    activeTab: "tools",
    gridMm: 10,
    snapMm: 0,
    showClearance: true,
    xrayMode: false,
    zoom: 1.0,
    undoStack: [],
    redoStack: [],
  };

  let interaction = null; // active canvas drag or rotate session
  let catalogDrag = null; // active sidebar-to-canvas drag-and-drop session

  // DOM references
  const svgEl = document.getElementById("plannerSvg");
  const canvasViewport = document.getElementById("canvasViewport");
  const canvasInner = document.getElementById("canvasInner");
  const floatingBar = document.getElementById("floatingBar");
  const fbSplitBtn = document.getElementById("fbSplitBtn");
  const catalogList = document.getElementById("catalogList");
  const catalogDragHint = document.getElementById("catalogDragHint");
  const dragGhost = document.getElementById("dragGhost");
  const customForm = document.getElementById("customToolForm");
  const customSavedList = document.getElementById("customSavedList");
  const placedCounter = document.getElementById("placedCounter");
  const globalAlertsBadge = document.getElementById("globalAlertsBadge");
  const saveStatusBadge = document.getElementById("saveStatusBadge");
  const headerPanelSelect = document.getElementById("headerPanelSelect");
  const gridSelect = document.getElementById("gridSelect");
  const btnClearance = document.getElementById("btnClearance");
  const btnXray = document.getElementById("btnXray");
  const btnUndo = document.getElementById("btnUndo");
  const btnRedo = document.getElementById("btnRedo");

  // Inspector DOM
  const inspEmpty = document.getElementById("inspectorEmpty");
  const inspContent = document.getElementById("inspectorContent");
  const inspBadge = document.getElementById("inspBadge");
  const inspName = document.getElementById("inspName");
  const inspPanelInfo = document.getElementById("inspPanelInfo");
  const inspAlerts = document.getElementById("inspAlerts");
  const inspX = document.getElementById("inspX");
  const inspY = document.getElementById("inspY");
  const inspMmReadout = document.getElementById("inspMmReadout");
  const inspAngleRange = document.getElementById("inspAngleRange");
  const inspAngleNum = document.getElementById("inspAngleNum");
  const inspSplitBtn = document.getElementById("inspSplitBtn");
  const inspDuplicateBtn = document.getElementById("inspDuplicateBtn");
  const inspRemoveBtn = document.getElementById("inspRemoveBtn");

  // ---------- Geometry & Catalog Helpers ----------

  function cloneState(s) {
    return JSON.parse(JSON.stringify(s));
  }

  function getCustomDef(id) {
    return state.customDefs.find((c) => c.id === id) || null;
  }

  function getDefinition(item) {
    if (item.kind === "vinyl") return vinylMap.get(item.def_id) || null;
    if (item.kind === "sublabel") return sublabelMap.get(item.def_id) || null;
    if (item.kind === "hardware") return hardwareMap.get(item.def_id) || null;
    if (item.kind === "custom") return getCustomDef(item.def_id);
    return null;
  }

  function normalizeAngle(deg) {
    const a = Math.round(deg) % 360;
    return a < 0 ? a + 360 : a;
  }

  function getRotatedMetrics(cx, cy, w, h, angleDeg) {
    const rad = ((angleDeg || 0) * Math.PI) / 180;
    const c = Math.abs(Math.cos(rad));
    const s = Math.abs(Math.sin(rad));
    const rotW = w * c + h * s;
    const rotH = w * s + h * c;
    const left = cx - rotW / 2;
    const top = cy - rotH / 2;
    return { left, top, right: left + rotW, bottom: top + rotH, rotW, rotH };
  }

  function getPanelForX(cx) {
    let best = PANELS.definitions[0];
    let bestDist = Infinity;
    for (const p of PANELS.definitions) {
      const center = p.offset_x_mm + PANEL_W / 2;
      const d = Math.abs(cx - center);
      if (d < bestDist) {
        bestDist = d;
        best = p;
      }
    }
    return best;
  }

  function pointToRectDist(px, py, r) {
    const dx = Math.max(r.left - px, 0, px - r.right);
    const dy = Math.max(r.top - py, 0, py - r.bottom);
    return Math.hypot(dx, dy);
  }

  function evaluateItemAlerts(item) {
    const def = getDefinition(item);
    if (!def) return [];
    const m = getRotatedMetrics(item.cx, item.cy, def.width_mm, def.height_mm, item.angle);
    const panel = getPanelForX(item.cx);
    const pLeft = panel.offset_x_mm;
    const pRight = pLeft + PANEL_W;
    const alerts = [];

    // 1. Crosses 10 mm gap between boards?
    for (let i = 0; i < PANELS.definitions.length - 1; i++) {
      const gStart = PANELS.definitions[i].offset_x_mm + PANEL_W;
      const gEnd = gStart + GAP;
      if (m.left < gEnd - 0.2 && m.right > gStart + 0.2) {
        alerts.push({
          level: "error",
          text: `Cruza la junta de 10 mm entre Panel ${i + 1} y Panel ${i + 2}.`,
        });
      }
    }

    // 2. Exceeds board boundaries?
    if (
      m.left < pLeft - 0.5 ||
      m.right > pRight + 0.5 ||
      m.top < -0.5 ||
      m.bottom > PANEL_H + 0.5
    ) {
      if (!alerts.length) {
        alerts.push({
          level: "error",
          text: `Sobresale fuera de los bordes de ${panel.name} (39,7 × 80 cm).`,
        });
      }
    }

    // 3. Corner screw cap interference (18 mm minimum radius from screw center)
    let hitsScrew = false;
    let yeabettTopBonus = false;
    const isYeabett = item.kind === "hardware" && def.hw_type === "yeabett_drill_holder";
    const angleFlat = normalizeAngle(item.angle) % 180 === 0;

    for (const sc of SCREW_CENTERS) {
      const d = pointToRectDist(sc.x, sc.y, m);
      if (d < 18.0) {
        if (isYeabett && sc.top && angleFlat && m.top >= 4 && m.top <= 26 && sc.panelId === panel.id) {
          yeabettTopBonus = true;
        } else {
          hitsScrew = true;
        }
      }
    }

    if (yeabettTopBonus) {
      alerts.push({
        level: "ok",
        text: "Opción A recomendada: los 2 colisos exteriores (35–36 cm) aprovechan los tirafondos largos de pared (Bolsa A) + 2 pasantes centrales (Bolsa C).",
      });
    }
    if (hitsScrew) {
      alerts.push({
        level: "warn",
        text: "Pisa un tapatornillos de esquina (Ø 14 mm a 3 cm de los bordes).",
      });
    }
    return alerts;
  }

  function buildCustomSvgInner(def) {
    const w = def.width_mm;
    const h = def.height_mm;
    const col = def.color || "#F4B41A";
    const label = escapeXml(def.name.slice(0, 18).toUpperCase());
    const fs = Math.max(7.5, Math.min(13, Math.min(w, h) * 0.22));
    if (def.shape === "vertical") {
      const r = Math.min(10, w * 0.3);
      return (
        `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="${r.toFixed(1)}" fill="${col}" fill-opacity="0.88" stroke="#111315" stroke-width="1.2" stroke-dasharray="6 3"/>` +
        `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
      );
    }
    if (def.shape === "horizontal") {
      const r = Math.min(10, h * 0.35);
      return (
        `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="${r.toFixed(1)}" fill="${col}" fill-opacity="0.88" stroke="#111315" stroke-width="1.2" stroke-dasharray="6 3"/>` +
        `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
      );
    }
    return (
      `<rect x="1.5" y="1.5" width="${(w - 3).toFixed(1)}" height="${(h - 3).toFixed(1)}" rx="3" fill="${col}" fill-opacity="0.84" stroke="#111315" stroke-width="1.2" stroke-dasharray="5 3"/>` +
      `<text x="${(w / 2).toFixed(1)}" y="${(h / 2 + fs * 0.35).toFixed(1)}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="${fs.toFixed(1)}" fill="#16181A" text-anchor="middle">${label}</text>`
    );
  }

  function escapeXml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtCm(mm) {
    return (mm / 10).toFixed(1).replace(".", ",");
  }

  // ---------- History & Persistence ----------

  function pushUndo() {
    ui.undoStack.push(cloneState(state));
    if (ui.undoStack.length > 50) ui.undoStack.shift();
    ui.redoStack = [];
    updateUndoButtons();
  }

  function undo() {
    if (!ui.undoStack.length) return;
    ui.redoStack.push(cloneState(state));
    state = ui.undoStack.pop();
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function redo() {
    if (!ui.redoStack.length) return;
    ui.undoStack.push(cloneState(state));
    state = ui.redoStack.pop();
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function updateUndoButtons() {
    btnUndo.disabled = ui.undoStack.length === 0;
    btnRedo.disabled = ui.redoStack.length === 0;
  }

  let saveBadgeTimer = null;
  function saveLocal() {
    try {
      const bundle = {
        headerPanelId: state.headerPanelId,
        items: state.items,
        customDefs: state.customDefs,
        uiPrefs: {
          gridMm: ui.gridMm,
          showClearance: ui.showClearance,
          xrayMode: ui.xrayMode,
          activeTab: ui.activeTab,
        },
        savedAt: Date.now(),
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(bundle));
      if (saveStatusBadge) {
        saveStatusBadge.textContent = "✓ Guardado en navegador";
        saveStatusBadge.classList.add("just-saved");
        clearTimeout(saveBadgeTimer);
        saveBadgeTimer = setTimeout(() => saveStatusBadge.classList.remove("just-saved"), 1100);
      }
    } catch (_e) {
      // Ignore private-mode storage restrictions
    }
  }

  function encodeDesignHash(s) {
    const payload = {
      h: s.headerPanelId,
      i: s.items.map((it) => [
        it.uid,
        it.def_id,
        it.kind[0], // v, s, h, c
        Math.round(it.cx * 10) / 10,
        Math.round(it.cy * 10) / 10,
        normalizeAngle(it.angle || 0),
        it.flipX ? 1 : 0,
      ]),
      c: s.customDefs.map((cd) => [cd.id, cd.name, cd.width_mm, cd.height_mm, cd.shape, cd.color]),
    };
    const json = JSON.stringify(payload);
    const bytes = new TextEncoder().encode(json);
    let bin = "";
    bytes.forEach((b) => {
      bin += String.fromCharCode(b);
    });
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function decodeDesignHash(hashStr) {
    try {
      const clean = hashStr.replace(/^#?design=/, "");
      if (!clean) return null;
      let b64 = clean.replace(/-/g, "+").replace(/_/g, "/");
      while (b64.length % 4) b64 += "=";
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const payload = JSON.parse(new TextDecoder().decode(bytes));
      const kindMap = { v: "vinyl", s: "sublabel", h: "hardware", c: "custom" };
      const customDefs = (payload.c || []).map((arr) => ({
        id: arr[0],
        name: arr[1],
        width_mm: Number(arr[2]),
        height_mm: Number(arr[3]),
        shape: arr[4] || "rect",
        color: arr[5] || "#F4B41A",
      }));
      const items = (payload.i || []).map((arr) => ({
        uid: arr[0],
        def_id: arr[1],
        kind: kindMap[arr[2]] || "vinyl",
        cx: Number(arr[3]),
        cy: Number(arr[4]),
        angle: normalizeAngle(Number(arr[5]) || 0),
        flipX: Boolean(arr[6]),
      }));
      return {
        headerPanelId: payload.h || "panel_2",
        items,
        customDefs,
      };
    } catch (err) {
      console.warn("No se pudo decodificar #design=", err);
      return null;
    }
  }

  function loadInitialState() {
    if (window.location.hash && window.location.hash.startsWith("#design=")) {
      const fromHash = decodeDesignHash(window.location.hash);
      if (fromHash && fromHash.items.length) {
        state = fromHash;
        saveLocal();
        try {
          window.history.replaceState(null, "", window.location.pathname + window.location.search);
        } catch (_e) {
          // ignore on file://
        }
        showToast("Diseño cargado y guardado en tu navegador");
        return;
      }
    }
    try {
      const raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem(LEGACY_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.items)) {
          state = {
            headerPanelId: parsed.headerPanelId || CATALOG.header_default_panel_id || "panel_2",
            items: parsed.items,
            customDefs: Array.isArray(parsed.customDefs) ? parsed.customDefs : [],
          };
          if (parsed.uiPrefs && typeof parsed.uiPrefs === "object") {
            if (typeof parsed.uiPrefs.gridMm === "number") {
              ui.gridMm = parsed.uiPrefs.gridMm;
              gridSelect.value = String(ui.gridMm);
            }
            if (typeof parsed.uiPrefs.showClearance === "boolean") {
              ui.showClearance = parsed.uiPrefs.showClearance;
              btnClearance.classList.toggle("active", ui.showClearance);
            }
            if (typeof parsed.uiPrefs.xrayMode === "boolean") {
              ui.xrayMode = parsed.uiPrefs.xrayMode;
              btnXray.classList.toggle("active", ui.xrayMode);
            }
            if (["tools", "hardware", "custom"].includes(parsed.uiPrefs.activeTab)) {
              ui.activeTab = parsed.uiPrefs.activeTab;
              document.querySelectorAll(".tab").forEach((t) => {
                t.classList.toggle("active", t.getAttribute("data-tab") === ui.activeTab);
              });
            }
          }
          return;
        }
      }
    } catch (_e) {
      // ignore
    }
    state = cloneState(CATALOG.default_layout);
    saveLocal();
  }

  // ---------- Header Board Relocation ----------

  function moveHeaderToPanel(newPanelId) {
    const target = PANELS.definitions.find((p) => p.id === newPanelId);
    if (!target) return;
    pushUndo();
    state.headerPanelId = newPanelId;
    for (const it of state.items) {
      const def = getDefinition(it);
      if (it.kind === "vinyl" && def && def.preinstalled) {
        it.cx = round1(target.offset_x_mm + def.default_x_mm + def.width_mm / 2);
        it.cy = round1(def.default_y_mm + def.height_mm / 2);
        it.angle = 0;
        it.flipX = false;
      }
    }
    saveLocal();
    renderAll();
  }

  function round1(v) {
    return Math.round(v * 10) / 10;
  }

  // ---------- Add / Remove / Split / Transform Items ----------

  function countPlacedByDef(defId) {
    return state.items.filter((it) => it.def_id === defId).length;
  }

  function placeItemAtSvgCoords(kind, defId, svgX, svgY) {
    let def = null;
    if (kind === "vinyl") def = vinylMap.get(defId);
    else if (kind === "sublabel") def = sublabelMap.get(defId);
    else if (kind === "hardware") def = hardwareMap.get(defId);
    else if (kind === "custom") def = getCustomDef(defId);
    if (!def) return false;

    if (kind === "hardware") {
      const maxQty = def.max_qty || 1;
      if (countPlacedByDef(defId) >= maxQty) {
        const existing = state.items.find((it) => it.def_id === defId);
        if (existing) {
          ui.selectedUid = existing.uid;
          renderAll();
        }
        showToast("Ya están colocadas todas las unidades de este soporte");
        return false;
      }
    }

    pushUndo();
    const uid = `${kind[0]}_${defId}_${Date.now().toString(36).slice(-4)}`;
    const clampedX = round1(Math.max(-20, Math.min(TOTAL_W + 20, svgX)));
    const clampedY = round1(Math.max(-20, Math.min(PANEL_H + 20, svgY)));
    const newItem = {
      uid,
      def_id: defId,
      kind,
      cx: clampedX,
      cy: clampedY,
      angle: 0,
      flipX: false,
    };
    state.items.push(newItem);
    ui.selectedUid = uid;
    saveLocal();
    renderAll();
    return true;
  }

  function deleteCustomDef(cid) {
    const def = getCustomDef(cid);
    if (!def) return;
    pushUndo();
    state.customDefs = state.customDefs.filter((c) => c.id !== cid);
    state.items = state.items.filter((it) => !(it.kind === "custom" && it.def_id === cid));
    if (ui.selectedUid && !state.items.some((it) => it.uid === ui.selectedUid)) {
      ui.selectedUid = null;
    }
    saveLocal();
    renderAll();
    showToast(`Herramienta «${def.name}» eliminada`);
  }

  function removeSelected() {
    if (!ui.selectedUid) return;
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) {
      showToast("El rótulo «EL TALLER DE CARLOS» va preinstalado; cámbialo de tablero con el selector Cabecera");
      return;
    }
    pushUndo();
    state.items = state.items.filter((x) => x.uid !== ui.selectedUid);
    ui.selectedUid = null;
    saveLocal();
    renderAll();
  }

  function splitSelectedModular() {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it || it.kind !== "vinyl") return;
    const def = vinylMap.get(it.def_id);
    if (!def || !def.split_ids || !def.split_ids.length) return;

    pushUndo();
    const rad = ((it.angle || 0) * Math.PI) / 180;
    const cosA = Math.cos(rad);
    const sinA = Math.sin(rad);
    const flip = it.flipX ? -1 : 1;

    const newSubs = [];
    def.split_ids.forEach((sid) => {
      const sdef = sublabelMap.get(sid);
      if (!sdef) return;
      const rx = sdef.rel_cx_mm * flip;
      const ry = sdef.rel_cy_mm;
      const ncx = it.cx + rx * cosA - ry * sinA;
      const ncy = it.cy + rx * sinA + ry * cosA;
      newSubs.push({
        uid: `s_${sid}_${Date.now().toString(36).slice(-4)}`,
        def_id: sid,
        kind: "sublabel",
        cx: round1(ncx),
        cy: round1(ncy),
        angle: it.angle || 0,
        flipX: Boolean(it.flipX),
      });
    });

    state.items = state.items.filter((x) => x.uid !== it.uid).concat(newSubs);
    ui.selectedUid = newSubs.length ? newSubs[0].uid : null;
    saveLocal();
    renderAll();
    showToast(`Separado en ${newSubs.length} etiquetas independientes`);
  }

  function rotateSelectedBy(deltaDeg) {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    pushUndo();
    it.angle = normalizeAngle((it.angle || 0) + deltaDeg);
    saveLocal();
    renderAll();
  }

  function setSelectedAngle(absDeg) {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    it.angle = normalizeAngle(absDeg);
    saveLocal();
    renderCanvasAndInspector();
  }

  function flipSelected() {
    const it = state.items.find((x) => x.uid === ui.selectedUid);
    if (!it) return;
    const def = getDefinition(it);
    if (it.kind === "vinyl" && def && def.preinstalled) return;
    pushUndo();
    it.flipX = !it.flipX;
    saveLocal();
    renderAll();
  }

  // ---------- Rendering SVG Workspace ----------

  function buildWorkspaceSvgMarkup(forExport) {
    const gridMm = forExport ? 0 : ui.gridMm;
    const parts = [];

    // Background mat
    parts.push(`<rect x="-50" y="-70" width="1718" height="930" rx="10" fill="${forExport ? "#EEF0F3" : "#16191D"}"/>`);

    // Outer total width & height dimension lines
    const dimCol = forExport ? "#374151" : "#9CA3AF";
    parts.push(
      `<line x1="0" y1="-34" x2="${TOTAL_W}" y2="-34" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="0" y1="-42" x2="0" y2="-26" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="${TOTAL_W}" y1="-42" x2="${TOTAL_W}" y2="-26" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<rect x="${TOTAL_W / 2 - 140}" y="-46" width="280" height="22" rx="4" fill="${forExport ? "#EEF0F3" : "#16191D"}"/>` +
      `<text x="${TOTAL_W / 2}" y="-30" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="16" fill="${forExport ? "#111827" : "#F4F4F0"}" text-anchor="middle">ANCHO TOTAL: 1618 mm (161,8 cm)</text>` +
      `<line x1="-26" y1="0" x2="-26" y2="${PANEL_H}" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="-34" y1="0" x2="-18" y2="0" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<line x1="-34" y1="${PANEL_H}" x2="-18" y2="${PANEL_H}" stroke="${dimCol}" stroke-width="1.6"/>` +
      `<g transform="translate(-33, ${PANEL_H / 2}) rotate(-90)"><text x="0" y="0" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="14" fill="${dimCol}" text-anchor="middle">ALTO: 800 mm (80 cm)</text></g>`
    );

    // 4 Gris Gu melamine boards + optional grid + 16 corner screw caps
    PANELS.definitions.forEach((p, idx) => {
      const ox = p.offset_x_mm;
      parts.push(
        `<rect x="${ox}" y="0" width="${PANEL_W}" height="${PANEL_H}" rx="2" fill="${CATALOG.palette.melamine_gris_gu}" stroke="#111315" stroke-width="2.2"/>`
      );

      // Subtle millimeter grid
      if (gridMm > 0) {
        const lines = [];
        for (let gx = gridMm; gx < PANEL_W; gx += gridMm) {
          const major = gx % 50 === 0;
          lines.push(
            `<line x1="${ox + gx}" y1="0" x2="${ox + gx}" y2="${PANEL_H}" stroke="#FFFFFF" stroke-opacity="${major ? 0.1 : 0.04}" stroke-width="${major ? 0.9 : 0.5}"/>`
          );
        }
        for (let gy = gridMm; gy < PANEL_H; gy += gridMm) {
          const major = gy % 50 === 0;
          lines.push(
            `<line x1="${ox}" y1="${gy}" x2="${ox + PANEL_W}" y2="${gy}" stroke="#FFFFFF" stroke-opacity="${major ? 0.1 : 0.04}" stroke-width="${major ? 0.9 : 0.5}"/>`
          );
        }
        parts.push(`<g pointer-events="none">${lines.join("")}</g>`);
      }

      // Panel footer label
      parts.push(
        `<text x="${ox + PANEL_W / 2}" y="${PANEL_H + 26}" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="15" fill="${forExport ? "#1F2937" : "#E5E7EB"}" text-anchor="middle">PANEL ${p.number} (39,7 × 80 cm)</text>`
      );

      // 10 mm gap marker between boards
      if (idx < PANELS.definitions.length - 1) {
        const gx = ox + PANEL_W + GAP / 2;
        parts.push(
          `<text x="${gx}" y="-8" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="11" fill="#D62828" text-anchor="middle">10</text>`
        );
      }
    });

    // 16 Corner wall-screw caps (Ø 14 mm)
    SCREW_CENTERS.forEach((sc) => {
      parts.push(
        `<g pointer-events="none">` +
        `<circle cx="${sc.x}" cy="${sc.y}" r="${CAP_R}" fill="#1F2225" stroke="#6B7280" stroke-width="1.2"/>` +
        `<circle cx="${sc.x}" cy="${sc.y}" r="2.2" fill="#4B5563"/>` +
        `</g>`
      );
    });

    // Clearance envelopes (drills & screwdrivers) under hardware
    if (ui.showClearance) {
      const clrParts = [];
      state.items.forEach((it) => {
        if (it.kind !== "hardware") return;
        const def = getDefinition(it);
        if (!def || !def.clearance) return;
        const cl = def.clearance;
        const tx = `translate(${it.cx}, ${it.cy}) rotate(${it.angle || 0}) translate(${-def.width_mm / 2}, ${-def.height_mm / 2})`;
        if (cl.below_mm) {
          clrParts.push(
            `<g transform="${tx}" pointer-events="none">` +
            `<rect x="6" y="${def.height_mm}" width="${def.width_mm - 12}" height="${cl.below_mm}" rx="5" fill="#F4B41A" fill-opacity="0.06" stroke="#F4B41A" stroke-opacity="0.45" stroke-width="1.3" stroke-dasharray="7 5"/>` +
            `<text x="${def.width_mm / 2}" y="${def.height_mm + cl.below_mm / 2}" font-family="Helvetica Neue, sans-serif" font-size="11" fill="#FDE68A" fill-opacity="0.75" text-anchor="middle">${escapeXml(cl.label || "")}</text>` +
            `</g>`
          );
        }
        if (cl.above_mm) {
          clrParts.push(
            `<g transform="${tx}" pointer-events="none">` +
            `<rect x="6" y="${-cl.above_mm}" width="${def.width_mm - 12}" height="${cl.above_mm}" rx="5" fill="#F4B41A" fill-opacity="0.06" stroke="#F4B41A" stroke-opacity="0.45" stroke-width="1.3" stroke-dasharray="7 5"/>` +
            `</g>`
          );
        }
      });
      parts.push(`<g id="clearanceLayer">${clrParts.join("")}</g>`);
    }

    // Render vinyls & custom sketches first, then physical hardware, then front-of-plastic overlays (MoKo Zones 2 & 3)
    const vinylLayer = [];
    const hardwareLayer = [];
    const overlayVinylLayer = [];

    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      const w = def.width_mm;
      const h = def.height_mm;
      const isPre = it.kind === "vinyl" && def.preinstalled;
      const alerts = evaluateItemAlerts(it);
      const hasErr = alerts.some((a) => a.level === "error");
      const hasWarn = alerts.some((a) => a.level === "warn");

      const fx = it.flipX ? -1 : 1;
      const tx = `translate(${it.cx}, ${it.cy}) rotate(${it.angle || 0}) scale(${fx}, 1) translate(${-w / 2}, ${-h / 2})`;

      let halo = "";
      if (!forExport && (hasErr || hasWarn)) {
        const hcol = hasErr ? "#EF4444" : "#F59E0B";
        halo = `<rect x="-3" y="-3" width="${w + 6}" height="${h + 6}" rx="4" fill="${hcol}" fill-opacity="0.14" stroke="${hcol}" stroke-width="2" stroke-dasharray="6 4"/>`;
      }

      if (it.kind === "vinyl" && def.svg_overlay_inner) {
        // MoKo 3-zone kit: Zone 1 (wood topper) sits behind MoKo box; Zones 2 & 3 sit visibly ON TOP of plastic!
        vinylLayer.push(
          `<g class="item-group" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
          `<rect x="0" y="0" width="${w}" height="${h}" fill="transparent"/>` +
          halo +
          def.svg_base_inner +
          `</g>`
        );
        overlayVinylLayer.push(
          `<g class="item-group" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
          def.svg_overlay_inner +
          `</g>`
        );
        return;
      }

      const inner = it.kind === "custom" ? buildCustomSvgInner(def) : def.svg_inner;
      const grp =
        `<g class="item-group ${isPre ? "preinstalled-item" : ""}" data-uid="${escapeXml(it.uid)}" transform="${tx}">` +
        `<rect x="0" y="0" width="${w}" height="${h}" fill="transparent"/>` +
        halo +
        inner +
        `</g>`;

      if (it.kind === "hardware") hardwareLayer.push(grp);
      else if (it.kind === "sublabel" && def.overlay_hardware) overlayVinylLayer.push(grp);
      else vinylLayer.push(grp);
    });

    parts.push(`<g id="vinylLayer">${vinylLayer.join("")}</g>`);
    parts.push(`<g id="hardwareLayer" class="hardware-layer-group">${hardwareLayer.join("")}</g>`);
    parts.push(`<g id="overlayVinylLayer">${overlayVinylLayer.join("")}</g>`);

    // Selection overlay & interactive circular rotation handle (never in PNG export)
    if (!forExport && ui.selectedUid) {
      const sel = state.items.find((x) => x.uid === ui.selectedUid);
      const def = sel ? getDefinition(sel) : null;
      if (sel && def) {
        const w = def.width_mm;
        const h = def.height_mm;
        const isPre = sel.kind === "vinyl" && def.preinstalled;
        const m = getRotatedMetrics(sel.cx, sel.cy, w, h, sel.angle);
        const tx = `translate(${sel.cx}, ${sel.cy}) rotate(${sel.angle || 0}) translate(${-w / 2}, ${-h / 2})`;
        const stemLen = 28;
        const handleY = -stemLen;

        parts.push(
          `<g id="selectionOverlay">` +
          // Rotated outer AABB hint (shows exact panel margins)
          `<rect x="${m.left}" y="${m.top}" width="${m.rotW}" height="${m.rotH}" fill="none" stroke="#60A5FA" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="4 4" pointer-events="none"/>` +
          // Tight item frame + rotation handle attached at top-center of piece
          `<g transform="${tx}">` +
          `<rect x="-2" y="-2" width="${w + 4}" height="${h + 4}" rx="3" fill="none" stroke="#F4B41A" stroke-width="2.2" pointer-events="none"/>` +
          (isPre
            ? ""
            : `<line x1="${w / 2}" y1="-2" x2="${w / 2}" y2="${handleY + 11}" stroke="#F4B41A" stroke-width="2" pointer-events="none"/>` +
              `<g class="rot-handle" data-rot-uid="${escapeXml(sel.uid)}" transform="translate(${w / 2}, ${handleY})">` +
              `<circle cx="0" cy="0" r="13" fill="#F4B41A" stroke="#111315" stroke-width="2"/>` +
              `<text x="0" y="5" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="16" fill="#111315" text-anchor="middle" pointer-events="none">⟳</text>` +
              `</g>`) +
          `</g>` +
          // Live angle pill when rotated
          (sel.angle
            ? `<g transform="translate(${sel.cx}, ${m.bottom + 18})" pointer-events="none">` +
              `<rect x="-22" y="-10" width="44" height="18" rx="4" fill="#111315" stroke="#F4B41A" stroke-width="1.2"/>` +
              `<text x="0" y="3" font-family="Helvetica Neue, sans-serif" font-weight="bold" font-size="11" fill="#F4B41A" text-anchor="middle">${sel.angle}°</text>` +
              `</g>`
            : "") +
          `</g>`
        );
      }
    }

    return parts.join("");
  }

  function renderCanvasAndInspector() {
    svgEl.innerHTML = buildWorkspaceSvgMarkup(false);
    svgEl.classList.toggle("xray-mode", ui.xrayMode);
    applyZoom();
    updateFloatingBar();
    renderInspector();
    updateGlobalAlerts();
    updateUndoButtons();
    headerPanelSelect.value = state.headerPanelId;
    placedCounter.textContent = `${state.items.length} colocadas`;
  }

  function renderAll() {
    renderCanvasAndInspector();
    renderCatalog();
  }

  function applyZoom() {
    const vpW = Math.max(320, canvasViewport.clientWidth - 36);
    const vpH = Math.max(260, canvasViewport.clientHeight - 36);
    const baseFit = Math.min(vpW / 1718, vpH / 930);
    const pxW = Math.round(1718 * baseFit * ui.zoom);
    const pxH = Math.round(930 * baseFit * ui.zoom);
    svgEl.style.width = `${pxW}px`;
    svgEl.style.height = `${pxH}px`;
  }

  function updateFloatingBar() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def || (sel.kind === "vinyl" && def.preinstalled)) {
      floatingBar.classList.add("hidden");
      return;
    }

    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    const svgW = parseFloat(svgEl.style.width) || svgEl.clientWidth;
    const svgH = parseFloat(svgEl.style.height) || svgEl.clientHeight;
    const sx = svgW / 1718;
    const sy = svgH / 930;

    const pxX = (sel.cx + 50) * sx;
    const pxY = Math.max(34, (m.top + 70) * sy - 38);

    floatingBar.style.left = `${pxX}px`;
    floatingBar.style.top = `${pxY}px`;
    const canSplit = sel.kind === "vinyl" && def.split_ids && def.split_ids.length > 0;
    fbSplitBtn.classList.toggle("hidden", !canSplit);
    floatingBar.classList.remove("hidden");
  }

  function renderInspector() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def) {
      inspEmpty.classList.remove("hidden");
      inspContent.classList.add("hidden");
      return;
    }

    inspEmpty.classList.add("hidden");
    inspContent.classList.remove("hidden");

    const isPre = sel.kind === "vinyl" && def.preinstalled;
    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    const panel = getPanelForX(sel.cx);
    const localX = m.left - panel.offset_x_mm;
    const localY = m.top;

    inspBadge.textContent =
      sel.kind === "hardware"
        ? "Soporte"
        : sel.kind === "custom"
        ? "Herramienta Propia"
        : isPre
        ? "Cabecera Instalada"
        : sel.kind === "sublabel"
        ? "Etiqueta Suelta"
        : "Herramienta";
    inspName.textContent = def.name;
    inspPanelInfo.textContent = `${panel.name} · ${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm`;

    inspX.value = (localX / 10).toFixed(1);
    inspY.value = (localY / 10).toFixed(1);
    inspX.disabled = isPre;
    inspY.disabled = isPre;
    inspMmReadout.textContent = `X: ${Math.round(localX)} mm · Y: ${Math.round(localY)} mm · Envolvente: ${Math.round(m.rotW)} × ${Math.round(m.rotH)} mm`;

    const ang = normalizeAngle(sel.angle || 0);
    inspAngleRange.value = String(ang);
    inspAngleNum.value = String(ang);
    inspAngleRange.disabled = isPre;
    inspAngleNum.disabled = isPre;

    // Alerts
    const alerts = evaluateItemAlerts(sel);
    inspAlerts.innerHTML = alerts
      .map((a) => `<div class="alert-item alert-${a.level}">${escapeXml(a.text)}</div>`)
      .join("");

    const canSplit = sel.kind === "vinyl" && def.split_ids && def.split_ids.length > 0;
    inspSplitBtn.classList.toggle("hidden", !canSplit);
    inspDuplicateBtn.classList.toggle("hidden", isPre || sel.kind === "hardware");
    inspRemoveBtn.classList.toggle("hidden", isPre);
  }

  function updateGlobalAlerts() {
    let warns = 0;
    let errs = 0;
    state.items.forEach((it) => {
      evaluateItemAlerts(it).forEach((a) => {
        if (a.level === "error") errs++;
        else if (a.level === "warn") warns++;
      });
    });
    if (errs + warns === 0) {
      globalAlertsBadge.textContent = "✓ Sin colisiones con tornillos ni juntas";
      globalAlertsBadge.className = "status-alerts all-ok";
    } else {
      globalAlertsBadge.textContent = `⚠ ${errs + warns} aviso(s) técnico(s) en el panel`;
      globalAlertsBadge.className = "status-alerts has-warn";
    }
  }

  // ---------- Catalog Sidebar Rendering ----------

  function renderCatalog() {
    const isCustomTab = ui.activeTab === "custom";
    catalogList.classList.toggle("hidden", isCustomTab);
    if (catalogDragHint) {
      catalogDragHint.classList.toggle("hidden", isCustomTab && state.customDefs.length === 0);
    }
    customForm.classList.toggle("hidden", !isCustomTab);

    if (isCustomTab) {
      renderCustomSavedList();
      return;
    }

    let entries = [];
    if (ui.activeTab === "hardware") {
      entries = CATALOG.hardware_items.map((hw) => ({ kind: "hardware", def: hw }));
    } else {
      // Unified "Herramientas" section: all vinyl silhouettes + any custom tools saved in browser
      entries = CATALOG.vinyl_items
        .filter((v) => !v.preinstalled)
        .map((v) => ({ kind: "vinyl", def: v }))
        .concat(state.customDefs.map((cd) => ({ kind: "custom", def: cd })));
    }

    catalogList.innerHTML = entries
      .map(({ kind, def }) => {
        const cnt = countPlacedByDef(def.id);
        const maxQty = kind === "hardware" ? def.max_qty || 1 : null;
        const isMaxed = maxQty !== null && cnt >= maxQty;
        const badges = [];
        if (kind === "hardware") {
          badges.push(`<span class="badge badge-hw">${cnt}/${maxQty} en panel</span>`);
        } else {
          if (def.is_new) badges.push('<span class="badge badge-new">¡NUEVA!</span>');
          if (kind === "custom") badges.push('<span class="badge badge-vale">Propia</span>');
          if (cnt > 0) badges.push(`<span class="badge badge-placed">En panel (${cnt})</span>`);
        }

        const innerMarkup = kind === "custom" ? buildCustomSvgInner(def) : def.svg_inner;
        const thumbSvg = `<svg viewBox="0 0 ${def.width_mm} ${def.height_mm}" xmlns="http://www.w3.org/2000/svg">${innerMarkup}</svg>`;
        const tipText = isMaxed
          ? "Ya está colocado en el panel (muévelo directamente allí)"
          : "Arrastra al panel para colocar";
        return (
          `<div class="cat-card ${cnt > 0 ? "is-placed" : ""} ${isMaxed ? "is-maxed" : ""}" data-drag-kind="${kind}" data-drag-id="${escapeXml(def.id)}" title="${tipText}">` +
          `<div class="cat-thumb">${thumbSvg}</div>` +
          `<div class="cat-info">` +
          `<div class="cat-name" title="${escapeXml(def.name)}">${escapeXml(def.name)}</div>` +
          `<div class="cat-dims">${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm</div>` +
          `<div class="cat-badges">${badges.join("")}</div>` +
          `</div>` +
          `<div class="cat-grip" aria-hidden="true">⠿</div>` +
          `</div>`
        );
      })
      .join("");
  }

  function renderCustomSavedList() {
    if (!state.customDefs.length) {
      customSavedList.innerHTML = "";
      return;
    }
    customSavedList.innerHTML =
      `<div class="insp-section-title" style="margin-top:6px;">Tus herramientas guardadas (arrastra al panel)</div>` +
      state.customDefs
        .map((cd) => {
          const cnt = countPlacedByDef(cd.id);
          return (
            `<div class="cat-card ${cnt > 0 ? "is-placed" : ""}" data-drag-kind="custom" data-drag-id="${escapeXml(cd.id)}" title="Arrastra al panel para colocar">` +
            `<div class="cat-thumb"><svg viewBox="0 0 ${cd.width_mm} ${cd.height_mm}">${buildCustomSvgInner(cd)}</svg></div>` +
            `<div class="cat-info"><div class="cat-name">${escapeXml(cd.name)}</div>` +
            `<div class="cat-dims">${fmtCm(cd.width_mm)} × ${fmtCm(cd.height_mm)} cm</div>` +
            `<div class="cat-badges">` +
            (cnt > 0 ? `<span class="badge badge-placed">En panel (${cnt})</span>` : "") +
            `</div></div>` +
            `<button type="button" class="cat-del-btn" data-del-custom="${escapeXml(cd.id)}" title="Eliminar esta herramienta guardada">✕</button>` +
            `</div>`
          );
        })
        .join("");
  }

  // ---------- Pointer Events: Fluid Mouse + Touch Drag & Rotation ----------

  function clientToSvgPoint(clientX, clientY) {
    const pt = svgEl.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svgEl.getScreenCTM();
    return ctm ? pt.matrixTransform(ctm.inverse()) : { x: 0, y: 0 };
  }

  svgEl.addEventListener("pointerdown", (e) => {
    // Check rotation handle first
    const rotTarget = e.target.closest("[data-rot-uid]");
    if (rotTarget) {
      e.preventDefault();
      const uid = rotTarget.getAttribute("data-rot-uid");
      const item = state.items.find((x) => x.uid === uid);
      if (!item) return;
      pushUndo();
      svgEl.setPointerCapture(e.pointerId);
      interaction = {
        mode: "rotate",
        pointerId: e.pointerId,
        uid,
        cx: item.cx,
        cy: item.cy,
      };
      return;
    }

    const grp = e.target.closest(".item-group");
    if (!grp) {
      if (ui.selectedUid !== null) {
        ui.selectedUid = null;
        renderCanvasAndInspector();
      }
      return;
    }

    const uid = grp.getAttribute("data-uid");
    const item = state.items.find((x) => x.uid === uid);
    if (!item) return;
    const def = getDefinition(item);
    ui.selectedUid = uid;

    if (item.kind === "vinyl" && def && def.preinstalled) {
      renderCanvasAndInspector();
      return;
    }

    e.preventDefault();
    svgEl.setPointerCapture(e.pointerId);
    const pt = clientToSvgPoint(e.clientX, e.clientY);
    interaction = {
      mode: "drag",
      pointerId: e.pointerId,
      uid,
      offsetX: item.cx - pt.x,
      offsetY: item.cy - pt.y,
      moved: false,
    };
    renderCanvasAndInspector();
  });

  svgEl.addEventListener("pointermove", (e) => {
    if (!interaction || e.pointerId !== interaction.pointerId) return;
    const item = state.items.find((x) => x.uid === interaction.uid);
    const def = item ? getDefinition(item) : null;
    if (!item || !def) return;

    const pt = clientToSvgPoint(e.clientX, e.clientY);

    if (interaction.mode === "rotate") {
      // Angle where 0° is straight up (-90° in standard atan2); free continuous rotation (Shift snaps 15°)
      let deg = (Math.atan2(pt.y - interaction.cy, pt.x - interaction.cx) * 180) / Math.PI + 90;
      deg = normalizeAngle(deg);
      if (e.shiftKey) {
        deg = normalizeAngle(Math.round(deg / 15) * 15);
      }
      item.angle = deg;
      renderCanvasAndInspector();
      return;
    }

    if (interaction.mode === "drag") {
      if (!interaction.moved) {
        pushUndo();
        interaction.moved = true;
      }
      const ncx = pt.x + interaction.offsetX;
      const ncy = pt.y + interaction.offsetY;

      item.cx = round1(Math.max(-30, Math.min(TOTAL_W + 30, ncx)));
      item.cy = round1(Math.max(-30, Math.min(PANEL_H + 30, ncy)));
      renderCanvasAndInspector();
    }
  });

  function endInteraction(e) {
    if (!interaction || e.pointerId !== interaction.pointerId) return;
    try {
      svgEl.releasePointerCapture(e.pointerId);
    } catch (_err) {
      // ignore
    }
    interaction = null;
    saveLocal();
    renderCatalog();
  }

  svgEl.addEventListener("pointerup", endInteraction);
  svgEl.addEventListener("pointercancel", endInteraction);

  // ---------- Modals: Dimensions Sheet, Share Link, PNG Export ----------

  function openDimensionsModal() {
    const grouped = {};
    PANELS.definitions.forEach((p) => {
      grouped[p.id] = { panel: p, hardware: [], vinyls: [] };
    });

    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      const p = getPanelForX(it.cx);
      const m = getRotatedMetrics(it.cx, it.cy, def.width_mm, def.height_mm, it.angle);
      const row = {
        name: def.name,
        yMm: m.top,
        xCm: fmtCm(m.left - p.offset_x_mm),
        yCm: fmtCm(m.top),
        dimsCm: `${fmtCm(m.rotW)} × ${fmtCm(m.rotH)} cm`,
        angle: it.angle ? `${it.angle}°` : "0°",
        flip: it.flipX ? "Espejo" : "—",
        origin:
          it.kind === "hardware"
            ? "Soporte"
            : it.kind === "custom"
            ? "Herramienta propia"
            : def.preinstalled
            ? "Cabecera instalada"
            : "Herramienta",
      };
      if (it.kind === "hardware") grouped[p.id].hardware.push(row);
      else grouped[p.id].vinyls.push(row);
    });

    const html = PANELS.definitions
      .map((p) => {
        const g = grouped[p.id];
        const all = g.hardware
          .sort((a, b) => a.yMm - b.yMm)
          .concat(g.vinyls.sort((a, b) => a.yMm - b.yMm));
        if (!all.length) {
          return `<div class="dim-panel-block"><div class="dim-panel-title">${escapeXml(p.name)} — Sin elementos colocados</div></div>`;
        }
        const rows = all
          .map(
            (r) =>
              `<tr>` +
              `<td>${escapeXml(r.name)}</td>` +
              `<td>${escapeXml(r.origin)}</td>` +
              `<td class="num">${r.xCm} cm</td>` +
              `<td class="num">${r.yCm} cm</td>` +
              `<td class="num">${r.dimsCm}</td>` +
              `<td class="num">${r.angle}${r.flip !== "—" ? " · " + r.flip : ""}</td>` +
              `</tr>`
          )
          .join("");
        return (
          `<div class="dim-panel-block">` +
          `<div class="dim-panel-title">${escapeXml(p.name)} (39,7 × 80 cm)</div>` +
          `<table class="dim-table"><thead><tr>` +
          `<th>Elemento</th><th>Tipo</th><th style="text-align:right;">X izq.</th><th style="text-align:right;">Y sup.</th><th style="text-align:right;">Ocupación</th><th style="text-align:right;">Giro</th>` +
          `</tr></thead><tbody>${rows}</tbody></table></div>`
        );
      })
      .join("");

    document.getElementById("dimensionsBody").innerHTML = html;
    document.getElementById("dimensionsModal").classList.remove("hidden");
  }

  function openShareModal() {
    const hash = "#design=" + encodeDesignHash(state);
    const isFile = window.location.protocol === "file:";
    const baseUrl = isFile
      ? CATALOG.project.web_url.replace(/\/$/, "") + "/"
      : window.location.origin + window.location.pathname;
    const shareUrl = baseUrl + hash;

    const input = document.getElementById("shareUrlInput");
    input.value = shareUrl;

    let hwCount = 0;
    let toolCount = 0;
    const customUsed = [];
    state.items.forEach((it) => {
      const def = getDefinition(it);
      if (!def) return;
      if (it.kind === "hardware") {
        hwCount++;
      } else if (it.kind === "custom") {
        toolCount++;
        customUsed.push(`${def.name} (${fmtCm(def.width_mm)} × ${fmtCm(def.height_mm)} cm)`);
      } else if (!def.preinstalled) {
        toolCount++;
      }
    });

    const summaryLines = [
      `<strong>Resumen de tu diseño:</strong> ${hwCount} soporte(s) y ${toolCount} herramienta(s) colocadas · Cabecera en <strong>Panel ${state.headerPanelId.slice(-1)}</strong>.`,
    ];
    if (customUsed.length) {
      summaryLines.push(`<strong>Herramientas propias añadidas (${customUsed.length}):</strong> ${escapeXml(customUsed.join(", "))}.`);
    }
    document.getElementById("shareSummaryBox").innerHTML = summaryLines.join("<br/>");

    const waText = `¡Mira mi diseño para EL TALLER DE CARLOS! ${shareUrl}`;
    document.getElementById("btnWhatsAppShare").href =
      `https://wa.me/?text=${encodeURIComponent(waText)}`;

    document.getElementById("shareModal").classList.remove("hidden");

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(shareUrl).then(() => showToast("Enlace copiado al portapapeles")).catch(() => {});
    }
  }

  function exportDesignPng() {
    const cleanSvg =
      `<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1299" viewBox="-50 -70 1718 930">` +
      buildWorkspaceSvgMarkup(true) +
      `</svg>`;
    const blob = new Blob([cleanSvg], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = 2400;
      canvas.height = 1299;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#EEF0F3";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      const a = document.createElement("a");
      a.download = "mi_taller_de_carlos_1a1.png";
      a.href = canvas.toDataURL("image/png");
      a.click();
      showToast("Imagen PNG descargada");
    };
    img.src = url;
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  // ---------- Event Wiring ----------

  headerPanelSelect.addEventListener("change", () => moveHeaderToPanel(headerPanelSelect.value));
  gridSelect.addEventListener("change", () => {
    ui.gridMm = Number(gridSelect.value);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnClearance.addEventListener("click", () => {
    ui.showClearance = !ui.showClearance;
    btnClearance.classList.toggle("active", ui.showClearance);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnXray.addEventListener("click", () => {
    ui.xrayMode = !ui.xrayMode;
    btnXray.classList.toggle("active", ui.xrayMode);
    saveLocal();
    renderCanvasAndInspector();
  });

  btnUndo.addEventListener("click", undo);
  btnRedo.addEventListener("click", redo);

  document.getElementById("btnZoomIn").addEventListener("click", () => {
    ui.zoom = Math.min(2.6, Math.round((ui.zoom + 0.2) * 10) / 10);
    applyZoom();
    updateFloatingBar();
  });
  document.getElementById("btnZoomOut").addEventListener("click", () => {
    ui.zoom = Math.max(0.6, Math.round((ui.zoom - 0.2) * 10) / 10);
    applyZoom();
    updateFloatingBar();
  });
  document.getElementById("btnZoomFit").addEventListener("click", () => {
    ui.zoom = 1.0;
    applyZoom();
    updateFloatingBar();
  });

  document.getElementById("btnExample").addEventListener("click", () => {
    pushUndo();
    state = cloneState(CATALOG.default_layout);
    ui.selectedUid = null;
    saveLocal();
    renderAll();
    showToast("Ejemplo orientativo del manual restaurado");
  });

  document.getElementById("btnClear").addEventListener("click", () => {
    pushUndo();
    state.items = state.items.filter((it) => {
      const def = getDefinition(it);
      return it.kind === "vinyl" && def && def.preinstalled;
    });
    ui.selectedUid = null;
    saveLocal();
    renderAll();
    showToast("Paneles vaciados (solo queda el rótulo preinstalado)");
  });

  document.getElementById("btnDimensions").addEventListener("click", openDimensionsModal);
  document.getElementById("btnPrintDimensions").addEventListener("click", () => window.print());
  document.getElementById("btnExportPng").addEventListener("click", exportDesignPng);
  document.getElementById("btnShare").addEventListener("click", openShareModal);

  document.getElementById("btnCopyShareUrl").addEventListener("click", () => {
    const input = document.getElementById("shareUrlInput");
    input.select();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(input.value).then(() => showToast("Enlace copiado")).catch(() => {});
    } else {
      document.execCommand("copy");
      showToast("Enlace copiado");
    }
  });

  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.getAttribute("data-close")).classList.add("hidden");
    });
  });

  // Tabs & Sidebar Drag-and-Drop to Canvas (no click-to-add)
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      ui.activeTab = tab.getAttribute("data-tab");
      saveLocal();
      renderCatalog();
    });
  });

  function pulseDragHint() {
    if (!catalogDragHint) return;
    catalogDragHint.classList.remove("pulse");
    void catalogDragHint.offsetWidth;
    catalogDragHint.classList.add("pulse");
  }

  function isClientOverStage(clientX, clientY) {
    const vpRect = canvasViewport.getBoundingClientRect();
    if (
      clientX < vpRect.left ||
      clientX > vpRect.right ||
      clientY < vpRect.top ||
      clientY > vpRect.bottom
    ) {
      return false;
    }
    const pt = clientToSvgPoint(clientX, clientY);
    return pt.x >= -35 && pt.x <= TOTAL_W + 35 && pt.y >= -35 && pt.y <= PANEL_H + 35;
  }

  function updateCatalogDragGhost(clientX, clientY) {
    if (!catalogDrag || !dragGhost) return;
    const def = catalogDrag.def;
    const svgRect = svgEl.getBoundingClientRect();
    const pxPerMm = svgRect.width > 0 ? svgRect.width / 1718 : 0.5;
    const gw = Math.max(24, Math.round(def.width_mm * pxPerMm));
    const gh = Math.max(24, Math.round(def.height_mm * pxPerMm));
    dragGhost.style.width = `${gw}px`;
    dragGhost.style.height = `${gh}px`;
    dragGhost.style.left = `${clientX}px`;
    dragGhost.style.top = `${clientY}px`;
    const over = isClientOverStage(clientX, clientY);
    dragGhost.classList.toggle("outside-stage", !over);
    canvasViewport.classList.toggle("drop-ready", over);
  }

  function startCatalogPointerDown(e) {
    const delBtn = e.target.closest("[data-del-custom]");
    if (delBtn) {
      e.stopPropagation();
      deleteCustomDef(delBtn.getAttribute("data-del-custom"));
      return;
    }
    const card = e.target.closest("[data-drag-id]");
    if (!card) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;

    const kind = card.getAttribute("data-drag-kind");
    const defId = card.getAttribute("data-drag-id");
    let def = null;
    if (kind === "vinyl") def = vinylMap.get(defId);
    else if (kind === "hardware") def = hardwareMap.get(defId);
    else if (kind === "custom") def = getCustomDef(defId);
    if (!def) return;

    if (kind === "hardware" && countPlacedByDef(defId) >= (def.max_qty || 1)) {
      const existing = state.items.find((it) => it.def_id === defId);
      if (existing) {
        ui.selectedUid = existing.uid;
        renderCanvasAndInspector();
      }
      showToast("Ya está colocado en el panel (arrástralo directamente allí)");
      return;
    }

    if (e.pointerType === "mouse") {
      e.preventDefault();
    }

    catalogDrag = {
      pointerId: e.pointerId,
      pointerType: e.pointerType,
      kind,
      defId,
      def,
      startX: e.clientX,
      startY: e.clientY,
      started: false,
    };
  }

  catalogList.addEventListener("pointerdown", startCatalogPointerDown);
  customSavedList.addEventListener("pointerdown", startCatalogPointerDown);

  window.addEventListener("pointermove", (e) => {
    if (!catalogDrag || e.pointerId !== catalogDrag.pointerId) return;
    const dx = e.clientX - catalogDrag.startX;
    const dy = e.clientY - catalogDrag.startY;

    if (!catalogDrag.started) {
      // On touch, allow normal vertical list scrolling if user swipes vertically first
      if (catalogDrag.pointerType !== "mouse" && Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) {
        catalogDrag = null;
        return;
      }
      if (Math.hypot(dx, dy) < 6) return;

      catalogDrag.started = true;
      document.body.classList.add("is-dragging-catalog");
      const innerMarkup =
        catalogDrag.kind === "custom"
          ? buildCustomSvgInner(catalogDrag.def)
          : catalogDrag.def.svg_inner;
      dragGhost.innerHTML = `<svg viewBox="0 0 ${catalogDrag.def.width_mm} ${catalogDrag.def.height_mm}" xmlns="http://www.w3.org/2000/svg">${innerMarkup}</svg>`;
      dragGhost.classList.remove("hidden");
    }

    e.preventDefault();
    updateCatalogDragGhost(e.clientX, e.clientY);
  }, { passive: false });

  function finishCatalogDrag(e, cancelled) {
    if (!catalogDrag || e.pointerId !== catalogDrag.pointerId) return;
    const session = catalogDrag;
    catalogDrag = null;

    document.body.classList.remove("is-dragging-catalog");
    if (dragGhost) {
      dragGhost.classList.add("hidden");
      dragGhost.innerHTML = "";
    }
    canvasViewport.classList.remove("drop-ready");

    if (cancelled) return;

    if (!session.started) {
      // Pure click on sidebar card: do NOT add, gently highlight drag hint
      pulseDragHint();
      return;
    }

    if (isClientOverStage(e.clientX, e.clientY)) {
      const pt = clientToSvgPoint(e.clientX, e.clientY);
      placeItemAtSvgCoords(session.kind, session.defId, pt.x, pt.y);
    }
  }

  window.addEventListener("pointerup", (e) => finishCatalogDrag(e, false));
  window.addEventListener("pointercancel", (e) => finishCatalogDrag(e, true));

  // Custom tool form submit: save definition in browser storage so user can drag it onto any panel
  customForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const name = document.getElementById("customName").value.trim();
    const wMm = Math.round(parseFloat(document.getElementById("customWidth").value) * 10);
    const hMm = Math.round(parseFloat(document.getElementById("customHeight").value) * 10);
    const shape = document.getElementById("customShape").value;
    const color = document.getElementById("customColor").value;
    if (!name || !wMm || !hMm) return;

    const cid = "custom_" + Date.now().toString(36);
    pushUndo();
    state.customDefs.push({ id: cid, name, width_mm: wMm, height_mm: hMm, shape, color });
    document.getElementById("customName").value = "";
    saveLocal();
    renderAll();
    pulseDragHint();
    showToast(`«${name}» guardada · Arrástrala al panel para colocarla`);
  });

  // Floating bar actions
  floatingBar.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const act = btn.getAttribute("data-act");
    if (act === "rot-90") rotateSelectedBy(-90);
    else if (act === "rot+90") rotateSelectedBy(90);
    else if (act === "rot180") rotateSelectedBy(180);
    else if (act === "flip") flipSelected();
    else if (act === "split") splitSelectedModular();
    else if (act === "remove") removeSelected();
  });

  // Inspector controls
  function applyCoordInputs() {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    const def = sel ? getDefinition(sel) : null;
    if (!sel || !def) return;
    const xMm = parseFloat(inspX.value) * 10;
    const yMm = parseFloat(inspY.value) * 10;
    if (Number.isNaN(xMm) || Number.isNaN(yMm)) return;
    pushUndo();
    const p = getPanelForX(sel.cx);
    const m = getRotatedMetrics(sel.cx, sel.cy, def.width_mm, def.height_mm, sel.angle);
    sel.cx = round1(p.offset_x_mm + xMm + m.rotW / 2);
    sel.cy = round1(yMm + m.rotH / 2);
    saveLocal();
    renderCanvasAndInspector();
  }

  inspX.addEventListener("change", applyCoordInputs);
  inspY.addEventListener("change", applyCoordInputs);

  document.getElementById("inspRotM90").addEventListener("click", () => rotateSelectedBy(-90));
  document.getElementById("inspRotP90").addEventListener("click", () => rotateSelectedBy(90));
  document.getElementById("inspRot180").addEventListener("click", () => rotateSelectedBy(180));
  document.getElementById("inspRotReset").addEventListener("click", () => {
    pushUndo();
    setSelectedAngle(0);
  });
  document.getElementById("inspRotM15").addEventListener("click", () => rotateSelectedBy(-15));
  document.getElementById("inspRotP15").addEventListener("click", () => rotateSelectedBy(15));
  document.getElementById("inspFlipBtn").addEventListener("click", flipSelected);

  inspAngleRange.addEventListener("pointerdown", () => pushUndo());
  inspAngleRange.addEventListener("input", () => setSelectedAngle(Number(inspAngleRange.value)));
  inspAngleNum.addEventListener("change", () => {
    pushUndo();
    setSelectedAngle(Number(inspAngleNum.value));
  });

  inspSplitBtn.addEventListener("click", splitSelectedModular);
  inspRemoveBtn.addEventListener("click", removeSelected);
  inspDuplicateBtn.addEventListener("click", () => {
    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    if (!sel) return;
    pushUndo();
    const copy = cloneState(sel);
    copy.uid = `${sel.kind[0]}_${sel.def_id}_${Date.now().toString(36).slice(-4)}`;
    copy.cx = round1(copy.cx + 15);
    copy.cy = round1(copy.cy + 15);
    state.items.push(copy);
    ui.selectedUid = copy.uid;
    saveLocal();
    renderAll();
  });

  // Keyboard shortcuts
  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      if (e.shiftKey) redo();
      else undo();
      return;
    }
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "y") {
      e.preventDefault();
      redo();
      return;
    }

    const sel = state.items.find((x) => x.uid === ui.selectedUid);
    if (!sel) return;
    const def = getDefinition(sel);
    const isPre = sel.kind === "vinyl" && def && def.preinstalled;

    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removeSelected();
    } else if (!isPre && e.key.toLowerCase() === "r") {
      e.preventDefault();
      rotateSelectedBy(e.shiftKey ? -90 : 90);
    } else if (!isPre && ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
      e.preventDefault();
      pushUndo();
      const step = e.shiftKey ? 1 : 5;
      if (e.key === "ArrowLeft") sel.cx = round1(sel.cx - step);
      if (e.key === "ArrowRight") sel.cx = round1(sel.cx + step);
      if (e.key === "ArrowUp") sel.cy = round1(sel.cy - step);
      if (e.key === "ArrowDown") sel.cy = round1(sel.cy + step);
      saveLocal();
      renderCanvasAndInspector();
    }
  });

  window.addEventListener("resize", () => {
    applyZoom();
    updateFloatingBar();
  });

  window.addEventListener("beforeunload", saveLocal);

  // Boot
  loadInitialState();
  renderAll();
})();
