// Interactive map of Switzerland for the landing page (hand-written SVG, no libraries).
//
// Two views of the same 26 cantons (BFS ThemaKart 2026 geometry, site/data/canton_map.json):
//   * "coverage": which cantons this project compares (the four multilingual cantons) and
//     which have one official language (nothing to compare at cantonal level);
//   * "languages": the four language regions (site/data/language_map.json, same projection)
//     under the canton borders.
// Hover or focus a canton for a tooltip; click / Enter selects it, zooms to it and fills the
// side panel with its numbers (site/data/cantons/summary.json) and links. Zoom with the
// buttons or Ctrl/Cmd + wheel, drag to pan, Escape to reset. Respects prefers-reduced-motion.

import { escHtml } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";

// Official languages of each canton (cantonal constitutions; order = main language first).
const OFFICIAL = {
  ZH: ["de"], BE: ["de", "fr"], LU: ["de"], UR: ["de"], SZ: ["de"], OW: ["de"], NW: ["de"],
  GL: ["de"], ZG: ["de"], FR: ["fr", "de"], SO: ["de"], BS: ["de"], BL: ["de"], SH: ["de"],
  AR: ["de"], AI: ["de"], SG: ["de"], GR: ["de", "rm", "it"], AG: ["de"], TG: ["de"],
  TI: ["it"], VD: ["fr"], VS: ["fr", "de"], NE: ["fr"], GE: ["fr"], JU: ["fr"],
};
const CHECKED = ["BE", "FR", "VS", "GR"];
const NOT_IN_SECOND_READER = ["SZ", "TI"];
const SVGNS = "http://www.w3.org/2000/svg";

// Replaced by the commit id at deploy time (see app.js)
const ASSET_VERSION = "dev";

/** site/data/cantons/consistency.json (numbering view), or null if absent. */
export function loadConsistency() {
  const v = ASSET_VERSION === "dev" ? "" : `?v=${ASSET_VERSION}`;
  const get = (name) => fetch(`./data/cantons/${name}.json${v}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  // the text checks (site/data/cantons/textchecks.json) ride along with the numbering data
  return Promise.all([get("consistency"), get("textchecks")]).then(([c, tc]) => {
    if (c && tc) c.textchecks = tc;
    return c;
  });
}

let instances = 0;

export function renderExploreMap(mount, { cantonMap, langMap, cantonSummary, consistency, t, lang, initialMode = "coverage", variant = "default" }) {
  const uid = `xm${++instances}`;  // unique ids for SVG defs when several maps are on one page
  const W = cantonMap.width;
  const H = cantonMap.height;
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sums = (cantonSummary && cantonSummary.cantons) || {};
  const cons = (consistency && consistency.cantons) || {};
  const consKinds = (consistency && consistency.kinds) || {};
  // numbering view: bucket of acts with an article-numbering gap per 100 acts
  const numBucket = (id) => {
    const c = cons[id];
    if (!c || c.status !== "checked") return "na";
    const v = c.article_gap_per_100_acts || 0;
    return v === 0 ? "0" : v < 0.3 ? "1" : v < 0.6 ? "2" : "3";
  };
  const snapshot = (cantonSummary && cantonSummary.sources && cantonSummary.sources.snapshot_date) || "";
  let mode = "coverage";
  let selected = null;
  let view = { x: 0, y: 0, w: W, h: H };
  let anim = null;

  const langLabel = (l) => t(`xmap_lang_${l}`);
  const chips = (ls) => ls.map((l) => `<span class="xmap-chip xmap-chip-${l}">${escHtml(l.toUpperCase())}</span>`).join("");

  mount.innerHTML = `
    <div class="xmap xmap--${variant} xmap-intro" data-mode="coverage">
      <div class="xmap-head">
        <div class="${variant === "hero" ? "sr-only" : ""}">
          <p class="eyebrow" style="margin-bottom:0.2rem">${escHtml(t("xmap_eyebrow"))}</p>
          <h2 id="xmap-title" style="margin:0">${escHtml(t("xmap_title"))}</h2>
          <p class="muted xmap-sub">${escHtml(t("xmap_sub"))}</p>
        </div>
        <div class="xmap-controls">
          <div class="xmap-seg" role="radiogroup" aria-label="${escHtml(t("xmap_view"))}">
            <button type="button" role="radio" aria-checked="true" data-mode="coverage">${escHtml(t("xmap_mode_coverage"))}</button>
            <button type="button" role="radio" aria-checked="false" data-mode="languages">${escHtml(t("xmap_mode_languages"))}</button>
            ${consistency ? `<button type="button" role="radio" aria-checked="false" data-mode="numbering">${escHtml(t("xmap_mode_numbering"))}</button>` : ""}
          </div>
          <button type="button" class="btn btn-sm" data-act="table" aria-expanded="false">${escHtml(t("show_as_table"))}</button>
        </div>
      </div>
      <div class="xmap-body">
        <div class="xmap-stage">
          <svg class="xmap-svg" viewBox="0 0 ${W} ${H}" role="group" aria-labelledby="xmap-title" aria-describedby="xmap-desc">
            <desc id="xmap-desc">${escHtml(t("xmap_desc"))}</desc>
            <defs>
              <pattern id="${uid}-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <line x1="0" y1="0" x2="0" y2="5" class="xmap-hatch-line"/>
              </pattern>
              <filter id="${uid}-shadow" x="-10%" y="-10%" width="120%" height="140%">
                <feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity="0.35"/>
              </filter>
              <filter id="${uid}-glow" x="-30%" y="-30%" width="160%" height="160%">
                <feDropShadow dx="0" dy="5" stdDeviation="4" flood-color="#000" flood-opacity="0.45"/>
              </filter>
            </defs>
            <g class="xmap-viewport">
              <g class="xmap-langs" aria-hidden="true">
                ${(langMap.regions || []).map((r) => `<path d="${r.d}" class="xmap-lang xmap-lang-${r.id}"/>`).join("")}
              </g>
              <g class="xmap-depth" aria-hidden="true" filter="url(#${uid}-shadow)"></g>
              <g class="xmap-cantons"></g>
              <path class="xmap-lakes" d="${langMap.lakes_d || ""}" aria-hidden="true"/>
              <g class="xmap-labels" aria-hidden="true"></g>
            </g>
          </svg>
          <div class="xmap-zoom" role="group" aria-label="${escHtml(t("xmap_zoom"))}">
            <button type="button" data-act="in" aria-label="${escHtml(t("xmap_zoom_in"))}">+</button>
            <button type="button" data-act="out" aria-label="${escHtml(t("xmap_zoom_out"))}">−</button>
            <button type="button" data-act="reset" aria-label="${escHtml(t("xmap_reset"))}">⟲</button>
          </div>
          <div class="xmap-tip" role="tooltip" hidden></div>
          <p class="xmap-hint">${escHtml(t("xmap_hint"))}</p>
        </div>
        <aside class="xmap-panel" aria-live="polite"></aside>
      </div>
      ${variant === "hero" ? '<div class="xmap-summary" aria-live="polite"></div>' : ""}
      <div class="xmap-legend"></div>
      <div class="xmap-table-wrap" hidden></div>
      <p class="xmap-source">${escHtml(t("xmap_source", { snapshot }))}</p>
    </div>`;

  const root = mount.querySelector(".xmap");
  const svg = root.querySelector(".xmap-svg");
  const cantonsG = root.querySelector(".xmap-cantons");
  const depthG = root.querySelector(".xmap-depth");
  // the hatch pattern id is per instance
  root.style.setProperty("--xmap-hatch", `url(#${uid}-hatch)`);
  root.style.setProperty("--xmap-glow", `url(#${uid}-glow)`);
  const labelsG = root.querySelector(".xmap-labels");
  const tip = root.querySelector(".xmap-tip");
  const panelEl = root.querySelector(".xmap-panel");
  const summaryEl = root.querySelector(".xmap-summary");
  let panel = panelEl;  // where renderPanel writes: the hero shows the overview in a strip under the map
  const stage = root.querySelector(".xmap-stage");
  const legend = root.querySelector(".xmap-legend");
  const tableWrap = root.querySelector(".xmap-table-wrap");

  // ---- cantons -----------------------------------------------------------
  const pathById = {};
  // intro order: west to east (by label x), so the country assembles like a wave
  const order = [...cantonMap.cantons].sort((a, b) => a.lx - b.lx).map((c) => c.id);
  for (const c of cantonMap.cantons) {
    const d = document.createElementNS(SVGNS, "path");  // the side face (depth) under each canton
    d.setAttribute("d", c.d);
    d.setAttribute("class", "xmap-side");
    d.setAttribute("transform", "translate(0 4)");
    d.style.setProperty("--i", order.indexOf(c.id));
    depthG.appendChild(d);
    const p = document.createElementNS(SVGNS, "path");
    p.style.setProperty("--i", order.indexOf(c.id));
    p.setAttribute("d", c.d);
    p.setAttribute("class", `xmap-canton ${CHECKED.includes(c.id) ? "is-checked" : "is-single"}`);
    p.dataset.num = numBucket(c.id);
    p.setAttribute("tabindex", "0");
    p.setAttribute("role", "button");
    p.setAttribute("aria-label", `${cantonName(c.id, lang)} (${c.id}): ${statusShort(c.id)}`);
    p.dataset.id = c.id;
    cantonsG.appendChild(p);
    pathById[c.id] = p;
    const tx = document.createElementNS(SVGNS, "text");
    tx.setAttribute("x", c.lx);
    tx.setAttribute("y", c.ly + 3);
    tx.setAttribute("class", `xmap-label${CHECKED.includes(c.id) ? " is-checked" : ""}`);
    tx.style.setProperty("--i", order.indexOf(c.id));
    tx.textContent = c.id;
    labelsG.appendChild(tx);
  }

  function statusShort(id) {
    if (id === "GR") return t("xmap_status_gr");
    if (CHECKED.includes(id)) return t("xmap_status_checked");
    return t("xmap_status_single");
  }

  // ---- tooltip -----------------------------------------------------------
  function numTip(id) {
    const c = cons[id];
    if (!c || c.status !== "checked") return t("xmap_num_not_checkable", { reason: numReason(id) });
    return t("xmap_num_tip", { n: fmtNum(c.acts_with_article_gap, lang), acts: fmtNum(c.acts_checked, lang) });
  }
  function numReason(id) {
    const r = (cons[id] && cons[id].reason) || "";
    if (r.includes("PDF only")) return t("xmap_num_reason_pdf_official");
    if (r.includes("robots")) return t("xmap_num_reason_robots");
    if (r.startsWith("PDF")) return t("xmap_num_reason_pdf");
    return t("xmap_num_reason_none");
  }
  const srcLabel = (src) =>
    t(
      src === "arfa"
        ? "xmap_src_arfa"
        : src === "pdf-layout"
          ? "xmap_src_pdf_layout"
          : src === "lexfind-pdf"
            ? "xmap_src_lexfind_pdf"
            : "xmap_src_official",
    );
  function showTip(id, evt) {
    if (mode === "numbering") {
      tip.innerHTML = `<strong>${escHtml(cantonName(id, lang))}</strong> ${chips(OFFICIAL[id] || [])}<div class="xmap-tip-status">${escHtml(numTip(id))}</div>`;
      tip.hidden = false;
      placeTip(id, evt);
      return;
    }
    const s = sums[id];
    const extra = s
      ? `<div class="xmap-tip-num">${escHtml(t("xmap_tip_acts", { n: fmtNum(s.acts.compared, lang) }))}</div>`
      : "";
    tip.innerHTML = `<strong>${escHtml(cantonName(id, lang))}</strong> ${chips(OFFICIAL[id] || [])}
      <div class="xmap-tip-status">${escHtml(statusShort(id))}</div>${extra}`;
    tip.hidden = false;
    placeTip(id, evt);
  }
  function placeTip(id, evt) {
    const r = stage.getBoundingClientRect();
    let x, y;
    if (evt && evt.clientX) {
      x = evt.clientX - r.left;
      y = evt.clientY - r.top;
    } else {
      const b = pathById[id].getBoundingClientRect();
      x = b.left - r.left + b.width / 2;
      y = b.top - r.top + b.height / 2;
    }
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.min(Math.max(8, x + 14), r.width - tw - 8)}px`;
    tip.style.top = `${Math.max(8, y - tip.offsetHeight - 12)}px`;
  }
  const hideTip = () => { tip.hidden = true; };

  // ---- zoom / pan via viewBox ---------------------------------------------
  function applyView(v) {
    view = v;
    svg.setAttribute("viewBox", `${v.x.toFixed(2)} ${v.y.toFixed(2)} ${v.w.toFixed(2)} ${v.h.toFixed(2)}`);
    root.classList.toggle("is-zoomed", v.w < W * 0.98);
    // keep strokes and labels readable at any zoom
    root.style.setProperty("--xmap-k", (v.w / W).toFixed(4));
  }
  function clampView(v) {
    const w = Math.min(W, Math.max(W / 8, v.w));
    const h = (w * H) / W;
    const x = Math.min(W - w * 0.5, Math.max(-w * 0.5, v.x));
    const y = Math.min(H - h * 0.5, Math.max(-h * 0.5, v.y));
    return { x, y, w, h };
  }
  function animateTo(target) {
    target = clampView(target);
    if (anim) cancelAnimationFrame(anim);
    if (reduce) return applyView(target);
    const from = { ...view };
    const t0 = performance.now();
    const dur = 520;
    const step = (now) => {
      const k = Math.min(1, (now - t0) / dur);
      const e = 1 - Math.pow(1 - k, 3);
      applyView({
        x: from.x + (target.x - from.x) * e, y: from.y + (target.y - from.y) * e,
        w: from.w + (target.w - from.w) * e, h: from.h + (target.h - from.h) * e,
      });
      if (k < 1) anim = requestAnimationFrame(step);
    };
    anim = requestAnimationFrame(step);
  }
  function zoomBy(f, cx, cy) {
    const w = view.w / f;
    const h = view.h / f;
    cx = cx ?? view.x + view.w / 2;
    cy = cy ?? view.y + view.h / 2;
    animateTo({ x: cx - ((cx - view.x) / view.w) * w, y: cy - ((cy - view.y) / view.h) * h, w, h });
  }
  function zoomToCanton(id) {
    const b = pathById[id].getBBox();
    const pad = Math.max(b.width, b.height) * 0.35 + 8;
    let w = b.width + 2 * pad;
    let h = b.height + 2 * pad;
    if (w / h > W / H) h = (w * H) / W; else w = (h * W) / H;
    // hero: the panel covers the right part of the map, so put the canton in the left part
    const shift = summaryEl && window.matchMedia("(min-width: 1101px)").matches ? w * 0.2 : 0;
    animateTo({ x: b.x + b.width / 2 - w / 2 + shift, y: b.y + b.height / 2 - h / 2, w, h });
  }
  function reset() {
    select(null);
    animateTo({ x: 0, y: 0, w: W, h: H });
  }

  // ---- selection + panel --------------------------------------------------
  function select(id) {
    selected = id;
    for (const [cid, p] of Object.entries(pathById)) {
      p.classList.toggle("is-selected", cid === id);
      p.setAttribute("aria-pressed", String(cid === id));
    }
    root.classList.toggle("has-selection", !!id);
    renderPanel();
    if (id) zoomToCanton(id);
  }

  function stat(label, value, accent) {
    return `<div class="xmap-stat${accent ? " is-accent" : ""}"><dt>${escHtml(label)}</dt><dd>${escHtml(value)}</dd></div>`;
  }

  // ---- text checks (dates, references) in the numbering panel ---------------
  const TC = (consistency && consistency.textchecks) || null;
  const FED_CLS = ["act_repealed", "act_no_longer_in_sr", "article_repealed", "article_absent", "recent_lt_1y"];
  const CAN_CLS = ["target_repealed", "target_not_found", "target_not_in_force", "recent_lt_1y"];
  function pubBadge(p) {
    if (!p) return "";
    const pub = p.startsWith("findings");
    return `<span class="xmap-pub ${pub ? "is-pub" : ""}">${escHtml(pub ? t("xmap_pub_findings") : t("xmap_pub_unverified"))}</span>`;
  }
  function clsList(classes, names, published) {
    const items = names.filter((k) => (classes[k] || 0) > 0)
      .map((k) => `<li>${escHtml(t(`tc_cls_${k}`))}: <strong>${escHtml(fmtNum(classes[k], lang))}</strong> ${pubBadge(published[k])}</li>`);
    return items.length ? `<ul class="xmap-gaps">${items.join("")}</ul>` : "";
  }
  function textBlock(id) {
    if (!TC) return "";
    const c = TC.cantons[id] || {};
    const out = [];
    const st = c.status;
    if (!st || st.source === "none") out.push(`<p class="muted">${escHtml(t("tc_status_none", { reason: (st && st.reason) || "" }))}</p>`);
    else if (st.source === "page") out.push(`<p>${escHtml(t("tc_status_page", { n: fmtNum(st.checked_not_in_force, lang) }))}</p>`);
    else if (st.source === "ti-index") out.push(`<p>${escHtml(t("tc_status_ti", { inforce: fmtNum(st.official_in_force, lang), repealed: fmtNum(st.official_abrogated, lang),
      n: fmtNum(st.checked_not_in_force, lang) }))}</p>`);
    else out.push(`<p>${escHtml(t("tc_status_line", { inforce: fmtNum(st.official_in_force, lang), repealed: fmtNum(st.official_abrogated, lang),
      dis: fmtNum(st.rendering_in_force_official_repealed + st.rendering_repealed_official_in_force, lang), n: fmtNum(st.checked_not_in_force, lang) }))}</p>`);
    if (c.dates) {
      const items = (c.dates.items || []).map((i) => `<li><span class="mono">${escHtml(id)} ${escHtml(i.number)}</span> ${escHtml(i.where)}: «${escHtml(i.written)}»
        ${i.portal === "official" || i.portal === "official_source" ? `<span class="badge badge-portal badge-portal-confirmed">${escHtml(t("xmap_gap_official"))}</span>` : ""}
        ${i.page ? `<a href="${escHtml(i.page)}" target="_blank" rel="noopener noreferrer">↗</a>` : ""}</li>`).join("");
      out.push(`<p>${escHtml(t("tc_dates_line", { dates: fmtNum(c.dates.dates, lang), imp: fmtNum(c.dates.impossible, lang), conf: fmtNum(c.dates.confirmed, lang) }))}
        ${c.dates.impossible ? pubBadge(TC.dates.published_as) : ""}</p>${items ? `<ul class="xmap-gaps">${items}</ul>` : ""}`);
    }
    if (c.fedrefs) {
      out.push(`<p>${escHtml(t("tc_fed_line", { refs: fmtNum(c.fedrefs.references, lang), res: fmtNum(c.fedrefs.resolved, lang) }))}</p>`
        + clsList(c.fedrefs.classes, FED_CLS, TC.fedrefs.published));
    }
    if (c.canrefs) {
      out.push(`<p>${escHtml(t("tc_can_line", { refs: fmtNum(c.canrefs.references, lang), res: fmtNum(c.canrefs.resolved, lang) }))}</p>`
        + clsList(c.canrefs.classes, CAN_CLS, TC.canrefs.published));
    } else if (TC.canrefs.not_checkable[id]) {
      out.push(`<p class="muted">${escHtml(t("tc_can_none", { reason: TC.canrefs.not_checkable[id] }))}</p>`);
    }
    const to = c.textonly;
    if (to && to.acts) {
      out.push(`<p>${escHtml(t("tc_textonly_line", { acts: fmtNum(to.acts, lang), refs: fmtNum(to.references, lang),
        fed: fmtNum(to.fed_alerts, lang), can: fmtNum(to.can_alerts, lang) }))}</p>`);
    }
    return `<h4 class="xmap-subhead">${escHtml(t("tc_title"))}</h4>${out.join("")}<p class="muted xmap-caveat">${escHtml(t("tc_caveat"))}</p>`;
  }
  function textOverview() {
    if (!TC) return "";
    const sum = (blk, names) => Object.values(TC.cantons).reduce((a, c) => a + (c[blk] ? names.reduce((b, k) => b + (c[blk].classes[k] || 0), 0) : 0), 0);
    return `<h4 class="xmap-subhead">${escHtml(t("tc_title"))}</h4>
      <p>${escHtml(t("tc_overview", { dates: fmtNum(TC.dates.impossible, lang), fed: fmtNum(sum("fedrefs", FED_CLS), lang), can: fmtNum(sum("canrefs", CAN_CLS), lang) }))}</p>
      <p class="muted xmap-caveat">${escHtml(t("tc_caveat"))}</p>`;
  }

  function supplementLine(sp) {
    if (!sp) return "";
    const n = (k) => fmtNum(sp[k] || 0, lang);
    const out = [];
    if (sp.versions)
      out.push(t("xmap_num_supplement", { versions: n("versions"), pdf: n("pdf"), portal: n("portal"), items: n("items") }));
    if (sp.nothing || sp.unreadable) out.push(t("xmap_num_nothing", { nothing: n("nothing"), unreadable: n("unreadable") }));
    return out.map((x) => `<p class="muted xmap-caveat">${escHtml(x)}</p>`).join("");
  }

  function renderNumberingPanel() {
    const kindLine = (k) => {
      const v = consKinds[k];
      if (!v) return "";
      return `<li><strong>${escHtml(t(`xmap_kind_${k}`))}</strong>: ${escHtml(t("xmap_kind_line", {
        n: fmtNum(v.population, lang), prec: v.precision == null ? "—" : String(v.precision),
        lo: String(v.wilson_low ?? "—"), hi: String(v.wilson_high ?? "—"), judged: fmtNum(v.official + v.rendering, lang) }))}
        <span class="xmap-pub ${v.published_as === "findings" ? "is-pub" : ""}">${escHtml(v.published_as === "findings" ? t("xmap_pub_findings") : t("xmap_pub_unverified"))}</span></li>`;
    };
    if (!selected) {
      const checked = Object.values(cons).filter((c) => c.status === "checked");
      panel.innerHTML = `
        <h3>${escHtml(t("xmap_num_intro_title"))}</h3>
        <p class="muted">${escHtml(t("xmap_num_intro"))}</p>
        <dl class="xmap-stats">
          ${stat(t("xmap_num_stat_cantons"), `${Object.values(cons).filter((c) => c.status === "checked").length} / 26`)}
          ${stat(t("xmap_num_stat_acts"), fmtNum(checked.reduce((a, c) => a + c.acts_checked, 0), lang))}
          ${stat(t("xmap_num_stat_gap_acts"), fmtNum(checked.reduce((a, c) => a + c.acts_with_article_gap, 0), lang), true)}
        </dl>
        <ul class="xmap-kinds">${["article_gap", "paragraph_gap", "label_gap", "article_order"].map(kindLine).join("")}</ul>
        <p class="muted xmap-caveat">${escHtml(t("xmap_num_prec_note"))}</p>
        <p class="muted xmap-caveat">${escHtml(t("xmap_num_caveat"))}</p>
        ${textOverview()}`;
      return;
    }
    const id = selected;
    const c = cons[id];
    const head = `
      <div class="xmap-panel-head">
        <span class="xmap-code">${escHtml(id)}</span>
        <div><h3>${escHtml(cantonName(id, lang))}</h3>
          <div class="xmap-langs-line">${escHtml(t("xmap_official"))} ${chips(OFFICIAL[id] || [])}</div></div>
        <button type="button" class="xmap-close" aria-label="${escHtml(t("xmap_reset"))}">×</button>
      </div>`;
    let body;
    if (!c || c.status !== "checked") {
      body = `<p>${escHtml(t("xmap_num_not_checkable", { reason: numReason(id) }))}</p>`;
    } else {
      const bl = Object.values(c.by_language);
      const sum = (k) => bl.reduce((a, x) => Math.max(a, x[k] || 0), 0);
      const gaps = c.article_gaps.slice(0, 8).map((g) => `<li><span class="mono">${escHtml(id)} ${escHtml(g.number)}</span> (${escHtml(g.lang.toUpperCase())}): ${escHtml(t("xmap_gap_line", { from: String(g.from), to: String(g.to) }))}
          ${g.portal === "official" ? `<span class="badge badge-portal badge-portal-confirmed">${escHtml(t("xmap_gap_official"))}</span>`
            : g.portal === "read_from_official" ? `<span class="badge badge-portal badge-portal-confirmed">${escHtml(t("xmap_gap_read_official"))}</span>`
            : g.portal === "rendering" ? `<span class="badge badge-portal badge-portal-not-confirmed">${escHtml(t("xmap_gap_rendering"))}</span>`
            : g.portal === "portal_unreachable" || g.portal === "read_from_copy" ? `<span class="badge badge-portal badge-portal-unchecked">${escHtml(t("xmap_gap_unverified"))}</span>` : ""}
          ${g.portal_page ? `<a href="${escHtml(g.portal_page)}" target="_blank" rel="noopener noreferrer">↗</a>` : ""}</li>`).join("");
      body = `
        <p class="xmap-compared">${escHtml(t("xmap_num_checked_langs"))} ${chips(c.languages)}<span class="xmap-note">${escHtml(t("xmap_num_read_from"))} ${escHtml(srcLabel(c.source))}</span></p>
        ${supplementLine(c.supplement)}
        <dl class="xmap-stats">
          ${stat(t("xmap_num_stat_acts"), fmtNum(c.acts_checked, lang))}
          ${stat(t("xmap_num_stat_gap_acts"), fmtNum(c.acts_with_article_gap, lang), true)}
          ${stat(t("xmap_num_stat_para"), fmtNum(sum("paragraph_gap"), lang))}
          ${stat(t("xmap_num_stat_label"), fmtNum(sum("label_gap"), lang))}
        </dl>
        ${gaps ? `<ul class="xmap-gaps">${gaps}</ul>` : `<p class="muted">${escHtml(t("xmap_num_none"))}</p>`}
        <p class="muted xmap-caveat">${escHtml(t("xmap_num_caveat"))}</p>`;
    }
    panel.innerHTML = head + body + textBlock(id);
    panel.querySelector(".xmap-close").addEventListener("click", reset);
  }

  function renderPanel() {
    if (summaryEl) {
      // hero: the overview always sits in a strip under the map; the canton panel slides in over
      // the map only while a canton is selected
      const keep = selected;
      selected = null;
      panel = summaryEl;
      renderPanelInner();
      selected = keep;
      panelEl.hidden = !selected;
      if (!selected) { panelEl.innerHTML = ""; return; }
      panel = panelEl;
    }
    renderPanelInner();
  }
  function renderPanelInner() {
    if (mode === "numbering") return renderNumberingPanel();
    if (!selected) {
      const totalActs = CHECKED.reduce((a, c) => a + ((sums[c] && sums[c].acts.compared) || 0), 0);
      const totalProv = CHECKED.reduce((a, c) => a + ((sums[c] && sums[c].provisions.compared) || 0), 0);
      panel.innerHTML = `
        <h3>${escHtml(t("xmap_panel_intro_title"))}</h3>
        <p class="muted">${escHtml(t("xmap_panel_intro"))}</p>
        <dl class="xmap-stats">
          ${stat(t("xmap_stat_cantons"), "4 / 26")}
          ${stat(t("xmap_stat_acts"), fmtNum(totalActs, lang))}
          ${stat(t("xmap_stat_provisions"), fmtNum(totalProv, lang))}
        </dl>
        <div class="xmap-quick">${CHECKED.map((c) => `<button type="button" class="btn btn-sm" data-pick="${c}">${escHtml(cantonName(c, lang))}</button>`).join("")}</div>`;
      panel.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => select(b.dataset.pick)));
      return;
    }
    const id = selected;
    const s = sums[id];
    const head = `
      <div class="xmap-panel-head">
        <span class="xmap-code">${escHtml(id)}</span>
        <div><h3>${escHtml(cantonName(id, lang))}</h3>
          <div class="xmap-langs-line">${escHtml(t("xmap_official"))} ${chips(OFFICIAL[id] || [])}</div></div>
        <button type="button" class="xmap-close" aria-label="${escHtml(t("xmap_reset"))}">×</button>
      </div>`;
    let body;
    if (s) {
      const pc = (s.portal_confirmation || {}).recall_sample || {};
      const hl = (s.corroboration && s.corroboration.headline) || {};
      body = `
        <p class="xmap-compared">${escHtml(t("xmap_compared_langs"))} ${chips(s.languages || [])}${id === "GR" ? `<span class="xmap-note">${escHtml(t("xmap_gr_note"))}</span>` : ""}</p>
        <dl class="xmap-stats">
          ${stat(t("xmap_stat_acts"), fmtNum(s.acts.compared, lang))}
          ${stat(t("xmap_stat_provisions"), fmtNum(s.provisions.compared, lang))}
          ${stat(t("xmap_stat_listed"), fmtNum(s.findings.total, lang))}
          ${stat(t("xmap_stat_headline"), fmtNum(hl.total || 0, lang), true)}
        </dl>
        <p class="xmap-portal">${escHtml(t("xmap_portal_line", { checked: fmtNum(pc.acts || 0, lang), diff: fmtNum(pc.acts_with_official_differences || 0, lang) }))}</p>
        <p class="muted xmap-caveat">${escHtml(t("xmap_caveat"))}</p>
        <div class="xmap-links">
          <a class="btn btn-sm btn-primary" href="#/canton/${id.toLowerCase()}">${escHtml(t("xmap_open_canton"))}</a>
          <a class="btn btn-sm" href="#/authority/canton-${id.toLowerCase()}">${escHtml(t("xmap_open_authority"))}</a>
          ${s.portal && s.portal.url ? `<a class="btn btn-sm btn-ghost" href="${escHtml(s.portal.url)}" target="_blank" rel="noopener noreferrer">${escHtml(s.portal.name || "Portal")} ↗</a>` : ""}
        </div>`;
    } else {
      const ls = OFFICIAL[id] || [];
      body = `
        <p>${escHtml(t("xmap_single_body", { lang: ls.map(langLabel).join(", ") }))}</p>
        <p class="muted">${escHtml(t("xmap_single_federal"))}</p>
        ${NOT_IN_SECOND_READER.includes(id) ? `<p class="muted xmap-note">${escHtml(t("xmap_not_in_second"))}</p>` : ""}
        <div class="xmap-links"><a class="btn btn-sm" href="#/explore?focus=structure">${escHtml(t("xmap_browse_federal"))}</a></div>`;
    }
    panel.innerHTML = head + body;
    panel.querySelector(".xmap-close").addEventListener("click", reset);
  }

  // ---- legend, table, modes -----------------------------------------------
  function renderLegend() {
    if (mode === "numbering") {
      legend.innerHTML = `<span><i class="xl xl-num0"></i>0</span><span><i class="xl xl-num1"></i>&lt; 0.3</span>
        <span><i class="xl xl-num2"></i>0.3–0.6</span><span><i class="xl xl-num3"></i>≥ 0.6</span>
        <span class="muted">${escHtml(t("xmap_num_leg_unit"))}</span>
        ${Object.values(cons).some((c) => c.status !== "checked") ? `<span><i class="xl xl-single"></i>${escHtml(t("xmap_num_leg_na"))}</span>` : ""}`;
      return;
    }
    legend.innerHTML = mode === "coverage"
      ? `<span><i class="xl xl-checked"></i>${escHtml(t("xmap_leg_checked"))}</span>
         <span><i class="xl xl-single"></i>${escHtml(t("xmap_leg_single"))}</span>
`
      : ["de", "fr", "it", "rm"].map((l) => {
          const r = (langMap.regions || []).find((x) => x.id === l);
          return `<span><i class="xl xl-lang-${l}"></i>${escHtml(langLabel(l))}${r && r.share_pct != null ? ` <span class="muted">${escHtml(String(r.share_pct))} %</span>` : ""}</span>`;
        }).join("") + `<span class="muted">${escHtml(t("xmap_leg_pop", { year: langMap.population_year || "" }))}</span>`;
  }
  function setMode(m) {
    mode = m;
    root.dataset.mode = m;
    root.querySelectorAll(".xmap-seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.mode === m)));
    renderLegend();
    renderPanel();
  }
  function renderTable() {
    const rows = cantonMap.cantons
      .slice()
      .sort((a, b) => (CHECKED.includes(b.id) - CHECKED.includes(a.id)) || a.bfs - b.bfs)
      .map((c) => {
        const s = sums[c.id];
        return `<tr><th scope="row">${escHtml(cantonName(c.id, lang))} (${c.id})</th>
          <td>${(OFFICIAL[c.id] || []).map((l) => l.toUpperCase()).join(", ")}</td>
          <td>${escHtml(statusShort(c.id))}</td>
          <td class="num">${s ? escHtml(fmtNum(s.acts.compared, lang)) : "—"}</td>
          <td class="num">${s ? escHtml(fmtNum(s.provisions.compared, lang)) : "—"}</td>
          <td class="num">${s ? escHtml(fmtNum((s.corroboration.headline || {}).total || 0, lang)) : "—"}</td>
          <td class="num">${cons[c.id] && cons[c.id].status === "checked" ? escHtml(`${fmtNum(cons[c.id].acts_with_article_gap, lang)} / ${fmtNum(cons[c.id].acts_checked, lang)}`) : escHtml(t("xmap_num_na_short"))}</td></tr>`;
      }).join("");
    tableWrap.innerHTML = `<div class="table-scroll"><table class="data-table">
      <thead><tr><th>${escHtml(t("xmap_th_canton"))}</th><th>${escHtml(t("xmap_official"))}</th><th>${escHtml(t("xmap_th_status"))}</th>
      <th class="num">${escHtml(t("xmap_stat_acts"))}</th><th class="num">${escHtml(t("xmap_stat_provisions"))}</th><th class="num">${escHtml(t("xmap_stat_headline"))}</th><th class="num">${escHtml(t("xmap_num_stat_gap_acts"))}</th></tr></thead>
      <tbody>${rows}</tbody></table></div>`;
  }

  // ---- events --------------------------------------------------------------
  cantonsG.addEventListener("pointermove", (e) => {
    const id = e.target.dataset && e.target.dataset.id;
    if (id && !dragging) showTip(id, e); else if (!id) hideTip();
  });
  cantonsG.addEventListener("pointerleave", hideTip);
  cantonsG.addEventListener("click", (e) => {
    if (moved) return;
    const id = e.target.dataset && e.target.dataset.id;
    if (!id) return;
    if (id === selected) reset(); else select(id);
  });
  cantonsG.addEventListener("focusin", (e) => { if (e.target.dataset.id) showTip(e.target.dataset.id); });
  cantonsG.addEventListener("focusout", hideTip);
  cantonsG.addEventListener("keydown", (e) => {
    const id = e.target.dataset && e.target.dataset.id;
    if (!id) return;
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(id); }
  });
  root.addEventListener("keydown", (e) => { if (e.key === "Escape" && (selected || view.w < W)) { reset(); } });
  root.querySelectorAll(".xmap-seg button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  root.querySelector('[data-act="in"]').addEventListener("click", () => zoomBy(1.6));
  root.querySelector('[data-act="out"]').addEventListener("click", () => zoomBy(1 / 1.6));
  root.querySelector('[data-act="reset"]').addEventListener("click", reset);
  const tableBtn = root.querySelector('[data-act="table"]');
  tableBtn.addEventListener("click", () => {
    const open = tableWrap.hidden;
    if (open) renderTable();
    tableWrap.hidden = !open;
    tableBtn.setAttribute("aria-expanded", String(open));
    tableBtn.textContent = open ? t("xmap_hide_table") : t("show_as_table");
  });

  // Ctrl/Cmd + wheel zooms (plain wheel keeps scrolling the page)
  svg.addEventListener("wheel", (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    const pt = toSvg(e.clientX, e.clientY);
    const f = e.deltaY < 0 ? 1.25 : 0.8;
    const w = view.w / f, h = view.h / f;
    applyView(clampView({ x: pt.x - ((pt.x - view.x) / view.w) * w, y: pt.y - ((pt.y - view.y) / view.h) * h, w, h }));
  }, { passive: false });

  // Drag to pan
  let dragging = false, moved = false, start = null;
  function toSvg(cx, cy) {
    const r = svg.getBoundingClientRect();
    return { x: view.x + ((cx - r.left) / r.width) * view.w, y: view.y + ((cy - r.top) / r.height) * view.h };
  }
  svg.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    dragging = true; moved = false;
    start = { cx: e.clientX, cy: e.clientY, v: { ...view } };
  });
  window.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const r = svg.getBoundingClientRect();
    const dx = ((e.clientX - start.cx) / r.width) * start.v.w;
    const dy = ((e.clientY - start.cy) / r.height) * start.v.h;
    if (Math.abs(e.clientX - start.cx) + Math.abs(e.clientY - start.cy) > 4) {
      if (!moved && start.v.w >= W * 0.98) { return; } // no panning at full extent
      moved = true;
      hideTip();
      svg.classList.add("is-dragging");
      applyView(clampView({ ...start.v, x: start.v.x - dx, y: start.v.y - dy }));
    }
  });
  window.addEventListener("pointerup", () => {
    if (!dragging) return;
    dragging = false;
    svg.classList.remove("is-dragging");
    setTimeout(() => { moved = false; }, 0);
  });

  applyView(view);
  setMode(consistency || initialMode !== "numbering" ? initialMode : "coverage");
  // drop the intro class once the entrance has played, so hover transforms are not overridden
  setTimeout(() => root.classList.remove("xmap-intro"), reduce ? 0 : 1600);
}
