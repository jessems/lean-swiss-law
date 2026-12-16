// All dashboard page renderers and reusable 3-column provision comparison component.

import { reviewHighlights } from "./review.js";
import { mountActChecks } from "./actChecks.js";
import {
  authorityAbbr,
  authorityName,
  buildHash,
  compareSr,
  escHtml,
  filterHeadlineFindings,
  filterKeptApartRows,
  foldText,
  searchAuthorities,
  sortRows,
  toCsv,
} from "./state.js";
import { LANG_NAMES, fmtBytes, fmtNum, srChapterName } from "./i18n.js";
import {
  renderChapterBarChart,
  renderContextChart,
  renderCorpusMap,
  renderFunnelChart,
  renderLanguageMatrix,
  renderLanguageRegionsMap,
  renderPrecisionChart,
} from "./charts.js";

const LANGS = ["de", "fr", "it"];

function triggerCsvDownload(filename, headers, rows) {
  const csv = toCsv(headers, rows);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copyText(text, btn, copiedLabel) {
  const prev = btn.textContent;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    btn.textContent = copiedLabel;
    setTimeout(() => {
      btn.textContent = prev;
    }, 1600);
  } catch {
    btn.textContent = prev;
  }
}

function getTierBPrecision(summary) {
  const fig = summary.precision.find((p) => p.class === "tierb_figures") || { pct: 0, ci95: [0, 0] };
  const ref = summary.precision.find((p) => p.class === "tierb_refs_de") || { pct: 0, ci95: [0, 0] };
  return {
    fig_pct: fig.pct.toFixed(1),
    fig_lo: fig.ci95[0].toFixed(1),
    fig_hi: fig.ci95[1].toFixed(1),
    ref_pct: ref.pct.toFixed(1),
    ref_lo: ref.ci95[0].toFixed(1),
    ref_hi: ref.ci95[1].toFixed(1),
  };
}

// ---------------------------------------------------------------------------
// Reusable 3-column DE | FR | IT provision comparison
// ---------------------------------------------------------------------------
export function renderTriColumnComparison(finding, t, uiLang) {
  const cls = finding.cls;
  const cols = LANGS.map((l) => {
    const ex = finding.excerpts[l];
    const link = finding.fedlex_links[l];
    const langLabel = LANG_NAMES[l][uiLang] || l.toUpperCase();

    let statusBadge = "";
    if (!ex.present) {
      statusBadge = `<span class="badge badge-missing">${escHtml(t("status_absent"))}</span>`;
    } else if (cls === "repealed_live") {
      statusBadge = ex.live
        ? `<span class="badge badge-live">${escHtml(t("status_live"))}</span>`
        : `<span class="badge badge-repealed">${escHtml(t("status_stub"))}</span>`;
    } else {
      statusBadge = `<span class="badge badge-kernel">${escHtml(t("status_present"))}</span>`;
    }

    const containerTitle = [ex.container_num, ex.container_heading].filter(Boolean).join(" — ");
    const absentBlock = `
      <div class="prov-absent-box" role="status">
        <span class="prov-absent-title">${escHtml(t("absent_placeholder_title"))}</span>
        <span class="prov-absent-eid">${escHtml(t("absent_placeholder_sub", { eid: finding.eid }))}</span>
      </div>`;

    const renderedItems = [];
    const items = ex.items || [];
    const insIdx = !ex.present ? (ex.insert_idx ?? items.length) : -1;

    for (let i = 0; i <= items.length; i++) {
      if (!ex.present && i === insIdx) {
        renderedItems.push(absentBlock);
      }
      if (i === items.length) break;
      const it = items[i];
      let itemClass = "prov-item";
      if (it.is_target) {
        if (cls === "repealed_live") {
          itemClass += it.live ? " prov-target-live" : " prov-target-stub";
        } else {
          itemClass += " prov-target-missing";
        }
      } else if (!it.live) {
        itemClass += " prov-stub-context";
      }

      const notesHtml = (it.repeal_notes || [])
        .map(
          (n) =>
            `<div class="repeal-note"><strong>${escHtml(t("repeal_note_label"))}:</strong> ${escHtml(n)}</div>`
        )
        .join("");

      renderedItems.push(`
        <div class="${itemClass}" lang="${l}">
          <div class="prov-item-head">
            <span class="prov-num">${escHtml(it.num || it.eid)}${it.heading ? ` ${escHtml(it.heading)}` : ""}</span>
            <span class="prov-eid">${escHtml(it.eid)}</span>
          </div>
          <div class="prov-text">${escHtml(it.text || (it.live ? "" : "…"))}</div>
          ${notesHtml}
        </div>`);
    }

    const omittedBefore = ex.omitted_before > 0 ? `<div class="tri-omitted">${escHtml(t("omitted_before", { n: ex.omitted_before }))}</div>` : "";
    const omittedAfter = ex.omitted_after > 0 ? `<div class="tri-omitted">${escHtml(t("omitted_after", { n: ex.omitted_after }))}</div>` : "";

    return `
      <section class="tri-col" aria-label="${escHtml(langLabel)}">
        <header class="tri-col-head">
          <span class="tri-lang">${escHtml(langLabel)}</span>
          ${statusBadge}
        </header>
        <div class="tri-col-body">
          ${containerTitle ? `<div class="tri-container-title" lang="${l}">${escHtml(containerTitle)}</div>` : ""}
          ${ex.container_intro ? `<div class="tri-intro" lang="${l}">${escHtml(ex.container_intro)}</div>` : ""}
          ${omittedBefore}
          ${renderedItems.join("")}
          ${omittedAfter}
        </div>
        <footer class="tri-col-foot">
          <a href="${escHtml(link)}" target="_blank" rel="noopener noreferrer">${escHtml(t("fedlex_open_lang"))} (${l.toUpperCase()}) ↗</a>
          <span class="faint">${escHtml(t("anchor_best_effort"))}</span>
        </footer>
      </section>`;
  });

  return `<div class="tri-grid">${cols.join("")}</div>`;
}

// ---------------------------------------------------------------------------
// 1. Landing View (#/)
// ---------------------------------------------------------------------------
// ---------------------------------------------------------------------------
// Landing hero: alignment diagram of a real worked example (DE | FR | IT columns,
// connectors between provisions with the same eId, the differing provision highlighted).
// Hand-written SVG; cycles through the examples, pauses on hover/focus, static under
// prefers-reduced-motion.
// ---------------------------------------------------------------------------
let heroTimer = null;
function renderHeroDiagram(fig, exList, t, lang, navigate) {
  if (!fig || !exList.length) return;
  if (heroTimer) { clearInterval(heroTimer); heroTimer = null; }
  const LANGS = ["de", "fr", "it"];
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let idx = 0;
  let paused = false;

  function snippet(txt, max) {
    const s = (txt || "").replace(/\s+/g, " ").trim();
    if (!s || /^[.…\s]+$/.test(s)) return "…";
    if (s.length <= max) return s;
    const cut = s.slice(0, max);
    const sp = cut.lastIndexOf(" ");
    return (sp > max * 0.55 ? cut.slice(0, sp) : cut).replace(/[,;:]$/, "") + "…";
  }

  function draw() {
    const ex = exList[idx];
    // Row order: union of eIds across the three languages, in document order of the richest language
    const cols = {};
    let order = [];
    for (const l of LANGS) {
      const exc = (ex.excerpts || {})[l] || {};
      cols[l] = new Map((exc.items || []).map((it) => [it.eid, it]));
      if ((exc.items || []).length > order.length) order = (exc.items || []).map((it) => it.eid);
    }
    for (const l of LANGS) for (const e of cols[l].keys()) if (!order.includes(e)) order.push(e);
    order = order.slice(0, 7);

    const W = 560, colW = 160, gap = 40, top = 54, rowH = 44, boxH = 34;
    const H = top + order.length * rowH + 16;
    const x0 = (W - (3 * colW + 2 * gap)) / 2;
    const colX = (i) => x0 + i * (colW + gap);
    const target = ex.eid;
    let svg = `<svg viewBox="0 0 ${W} ${H}" class="hero-diagram-svg" role="img" aria-labelledby="hero-dg-title hero-dg-desc">
      <title id="hero-dg-title">${escHtml(t("hero_diagram_title"))}</title>
      <desc id="hero-dg-desc">${escHtml(t(`ex_${ex.key}`))}</desc>
      <defs>
        <pattern id="hero-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="6" class="hd-hatch-line"/>
        </pattern>
      </defs>`;
    LANGS.forEach((l, i) => {
      svg += `<text x="${colX(i) + colW / 2}" y="26" text-anchor="middle" class="hd-col-head hd-${l}">${l.toUpperCase()}</text>
        <line x1="${colX(i)}" x2="${colX(i) + colW}" y1="38" y2="38" class="hd-rule hd-${l}-rule"/>`;
    });
    // connectors first (behind boxes)
    order.forEach((eid, r) => {
      const y = top + r * rowH + boxH / 2;
      for (let i = 0; i < 2; i++) {
        const a = cols[LANGS[i]].get(eid), b = cols[LANGS[i + 1]].get(eid);
        if (!a || !b) continue;
        const mismatch = a.live !== b.live;
        svg += `<path d="M${colX(i) + colW} ${y} C ${colX(i) + colW + gap / 2} ${y}, ${colX(i + 1) - gap / 2} ${y}, ${colX(i + 1)} ${y}"
          class="hd-link${mismatch ? " hd-link-bad" : ""}${eid === target ? " hd-link-target" : ""}" style="--d:${r * 70}ms"/>`;
      }
    });
    order.forEach((eid, r) => {
      const y = top + r * rowH;
      LANGS.forEach((l, i) => {
        const it = cols[l].get(eid);
        const isT = eid === target;
        const x = colX(i);
        if (!it) {
          svg += `<g class="hd-cell hd-absent" style="--d:${r * 70}ms"><rect x="${x}" y="${y}" width="${colW}" height="${boxH}" rx="7"/>
            <text x="${x + colW / 2}" y="${y + boxH / 2 + 4}" text-anchor="middle">${escHtml(t("hero_diagram_absent"))}</text></g>`;
          return;
        }
        const label = (it.num || eid.split("/").pop()).replace(/\s+/g, "");
        svg += `<g class="hd-cell ${it.live ? "hd-live" : "hd-stub"}${isT ? " hd-target" : ""}" style="--d:${r * 70}ms">
          <rect x="${x}" y="${y}" width="${colW}" height="${boxH}" rx="7"/>
          ${it.live ? "" : `<rect x="${x}" y="${y}" width="${colW}" height="${boxH}" rx="7" fill="url(#hero-hatch)" class="hd-hatch"/>`}
          <text x="${x + 10}" y="${y + boxH / 2 + 4}" class="hd-num">${escHtml(label)}</text>
          <text x="${x + 34}" y="${y + boxH / 2 + 4}" class="hd-snip">${escHtml(snippet(it.text, 17))}</text>
        </g>`;
      });
    });
    svg += `</svg>`;

    const short = ex.shorts[lang] || ex.shorts.de || `SR ${ex.sr}`;
    fig.innerHTML = `
      <div class="hero-diagram-card${reduce ? "" : " hd-animate"}">
        <div class="hero-diagram-top">
          <span class="badge ${ex.cls === "repealed_live" ? "badge-repealed" : "badge-missing"}">${escHtml(t(ex.cls === "repealed_live" ? "cls_repealed_live" : "cls_missing"))}</span>
          <span class="mono hero-diagram-where">${escHtml(short)} · SR ${escHtml(ex.sr)} · ${escHtml(ex.where || "")}</span>
        </div>
        ${svg}
        <figcaption class="hero-diagram-caption">${escHtml(t(`ex_${ex.key}`))}</figcaption>
        <div class="hero-diagram-foot">
          <div class="hero-legend">
            <span><i class="lg lg-live"></i>${escHtml(t("hero_diagram_live"))}</span>
            <span><i class="lg lg-stub"></i>${escHtml(t("hero_diagram_stub"))}</span>
            <span><i class="lg lg-absent"></i>${escHtml(t("hero_diagram_absent"))}</span>
          </div>
          <div class="hero-dots" role="tablist" aria-label="${escHtml(t("hero_diagram_title"))}">
            ${exList.map((e, i) => `<button type="button" role="tab" class="hero-dot" aria-selected="${i === idx}" aria-label="${i + 1}" data-i="${i}"></button>`).join("")}
          </div>
          <a class="btn btn-sm" href="#/finding/${encodeURIComponent(ex.fid)}">${escHtml(t("hero_diagram_open"))}</a>
        </div>
      </div>`;
    fig.querySelectorAll(".hero-dot").forEach((b) =>
      b.addEventListener("click", () => { idx = Number(b.dataset.i); draw(); }));
  }

  fig.addEventListener("mouseenter", () => { paused = true; });
  fig.addEventListener("mouseleave", () => { paused = false; });
  fig.addEventListener("focusin", () => { paused = true; });
  fig.addEventListener("focusout", () => { paused = false; });
  draw();
  if (!reduce && exList.length > 1) {
    heroTimer = setInterval(() => {
      if (!document.body.contains(fig)) { clearInterval(heroTimer); heroTimer = null; return; }
      if (paused || document.hidden) return;
      idx = (idx + 1) % exList.length;
      draw();
    }, 7000);
  }
}

// ---------------------------------------------------------------------------
// Hero proof card: real generated theorems (copied verbatim from the Lean sources by
// tools/build_site_consistency.py), typed out, then marked as checked by the kernel.
// ---------------------------------------------------------------------------
let leanTimer = null;
function leanHighlight(src) {
  const esc = escHtml(src);
  return esc
    .replace(/(&quot;.*?&quot;)/g, '<span class="lk-str">$1</span>')
    .replace(/\b(theorem|by|decide)\b/g, '<span class="lk-kw">$1</span>')
    .replace(/(\+kernel)/g, '<span class="lk-kw">$1</span>')
    .replace(/(:=)/g, '<span class="lk-op">$1</span>')
    .replace(/\b(some|crossL|cross|check)\b/g, '<span class="lk-fn">$1</span>')
    .replace(/(⟨|⟩)/g, '<span class="lk-op">$1</span>');
}
function leanFormat(line) {
  // break the one-line theorem at its natural joints for reading (content unchanged)
  return line.replace(/ = /, "\n  = ").replace(/ := by /, "\n  := by ").replace(/⟩, ⟨/g, "⟩,\n      ⟨");
}
function renderLeanCard(card, items, t) {
  if (!card || !items.length) return;
  if (leanTimer) { clearTimeout(leanTimer); leanTimer = null; }
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fileEl = card.querySelector(".lean-file");
  const code = card.querySelector(".lean-code code");
  const status = card.querySelector(".lean-status");
  const cap = card.querySelector(".lean-caption");
  let i = 0;
  const show = () => {
    if (!document.body.contains(card)) return;
    const it = items[i % items.length];
    const text = leanFormat(it.line);
    fileEl.textContent = it.file;
    cap.textContent = t(`lean_caption_${it.kind}`, { where: it.where });
    status.className = "lean-status";
    status.textContent = "";
    const done = () => {
      code.innerHTML = leanHighlight(text);
      status.className = "lean-status is-checking";
      status.textContent = t("lean_checking");
      leanTimer = setTimeout(() => {
        status.className = "lean-status is-ok";
        status.textContent = `✓ ${t("lean_checked")}`;
        i += 1;
        if (!reduce) leanTimer = setTimeout(show, 5200);
      }, reduce ? 0 : 650);
    };
    if (reduce) { done(); return; }
    let n = 0;
    const per = Math.max(2, Math.ceil(text.length / 70));  // about 70 frames per theorem
    const tick = () => {
      if (!document.body.contains(card)) return;
      n = Math.min(text.length, n + per);
      code.textContent = text.slice(0, n);
      if (n < text.length) requestAnimationFrame(tick); else done();
    };
    tick();
  };
  card.addEventListener("click", () => { if (leanTimer) clearTimeout(leanTimer); show(); });
  show();
}

// Replaced by the commit id at deploy time (see app.js)
const ASSET_VERSION = "dev";

export async function renderHomeView(root, ctx) {
  const { summary, examples, t, lang, navigate, loadCorpusMap, loadLanguageMap, loadCantonMap, loadCantonSummary } = ctx;
  const f = summary.funnel;
  const hl = summary.headline;
  const ka = summary.kept_apart;
  const lean = summary.lean;

  root.innerHTML = `
    <div class="container">
      <section class="hero-map" aria-labelledby="hero-title">
        <div class="hero-map-grid">
          <div class="hero-map-copy">
            <p class="eyebrow">${escHtml(t("hero2_eyebrow"))}</p>
            <h1 id="hero-title" class="hero-map-title">${escHtml(t("hero2_title_a"))} <span class="hero-map-accent">${escHtml(t("hero2_title_b"))}</span></h1>
            <p class="hero-lean-stat"><span id="hero-stat-theorems">–</span> ${escHtml(t("hero2_stat_theorems"))}</p>
            <p class="lead hero-map-lead">${escHtml(t("hero2_lead"))}</p>
            <figure class="lean-card" id="lean-card" aria-label="${escHtml(t("lean_card_label"))}">
              <div class="lean-card-bar"><span class="lean-dots" aria-hidden="true"><i></i><i></i><i></i></span><span class="lean-file mono">ChLaw/…</span><span class="lean-tag">Lean 4</span></div>
              <pre class="lean-code"><code>theorem …</code></pre>
              <div class="lean-status" aria-live="polite"></div>
              <figcaption class="lean-caption"></figcaption>
            </figure>
            <dl class="hero-map-stats">
              <div><dd data-count="${f.checked}">${escHtml(fmtNum(f.checked, lang))}</dd><dt>${escHtml(t("hero2_stat_federal"))}</dt></div>
              <div><dd id="hero-stat-cantonal" data-count="0">–</dd><dt>${escHtml(t("hero2_stat_cantonal"))}</dt></div>
              <div><dd id="hero-stat-cantons">–</dd><dt>${escHtml(t("hero2_stat_cantons"))}</dt></div>
            </dl>
            <div class="hero-v2-ctas">
              <a class="btn" href="#/explore">${escHtml(t("nav_coverage"))} →</a>
              <a class="btn btn-primary" href="#/findings?view=reviewed">${escHtml(t("nav_review"))} →</a>
              <a class="btn" href="#/findings?view=classes">${escHtml(t("hero_cta_federal"))}</a>
              <a class="btn" href="#/findings?view=candidates">${escHtml(t("hero_cta_findings"))}</a>
              <a class="btn" href="#/method">${escHtml(t("hero_cta_method"))}</a>
              <a class="btn btn-ghost" href="#/explore?focus=map">${escHtml(t("hero_cta_cantons"))}</a>
            </div>
          </div>
          <div class="hero-map-stage" id="explore-map">
            <p class="muted" style="margin:0;font-size:0.86rem">${escHtml(t("canton_map_loading"))}</p>
          </div>
        </div>
      </section>

      ${reviewHighlights(ctx)}
      <section class="hero-v2 one-law" aria-labelledby="one-law-title">
        <div class="hero-v2-copy">
          <p class="eyebrow">${escHtml(t("landing_eyebrow"))}</p>
          <h2 id="one-law-title" class="hero-v2-title one-law-title">${escHtml(t("hero_title_a"))} <span class="hero-langs" aria-hidden="true"><span class="hl-de">DE</span><span class="hl-fr">FR</span><span class="hl-it">IT</span></span> ${escHtml(t("hero_title_b"))}</h2>
          <p class="lead hero-v2-lead">${escHtml(t("landing_intro"))}</p>
          <dl class="hero-v2-stats">
            <div><dt>${escHtml(t("hero_stat_acts"))}</dt><dd>${escHtml(fmtNum(f.checked, lang))}</dd></div>
            <div><dt>${escHtml(t("hero_stat_provisions"))}</dt><dd>${escHtml(fmtNum(lean.nodes_total, lang))}</dd></div>
            <div class="hero-stat-accent"><dt>${escHtml(t("hero_stat_diffs"))}</dt><dd>${escHtml(fmtNum(hl.unique_provisions, lang))}</dd></div>
          </dl>
        </div>
        <figure class="hero-v2-visual" id="hero-diagram" aria-live="polite"></figure>
      </section>

      <section class="panel" id="worked-examples-panel" aria-labelledby="worked-heading">
        <div class="panel-header">
          <div>
            <p class="eyebrow" style="margin-bottom:0.2rem">${escHtml(t("worked_eyebrow"))}</p>
            <h2 id="worked-heading">${escHtml(t("worked_title"))}</h2>
          </div>
          <p class="muted" style="margin:0;font-size:0.84rem">${escHtml(t("worked_sub", { snapshot: summary.snapshot }))}</p>
        </div>
        <div class="stepper-bar">
          <div class="stepper-tabs" role="tablist" id="example-tabs"></div>
          <div class="stepper-nav">
            <button type="button" class="btn btn-sm" id="ex-prev">${escHtml(t("prev"))}</button>
            <button type="button" class="btn btn-sm" id="ex-next">${escHtml(t("next"))}</button>
          </div>
        </div>
        <div id="example-stage"></div>
      </section>

      <section class="section-block" aria-labelledby="kpi-heading">
        <h2 id="kpi-heading">${escHtml(t("kpi_section"))}</h2>
        <div class="kpi-grid">
          <div class="kpi-tile">
            <div class="kpi-label">${escHtml(t("kpi_checked"))}</div>
            <div class="kpi-val" data-metric="acts_checked">${escHtml(fmtNum(f.checked, lang))}</div>
            <div class="kpi-sub">${escHtml(t("kpi_checked_sub", { corpus: fmtNum(f.acts_in_force, lang) }))}</div>
          </div>
          <div class="kpi-tile">
            <div class="kpi-label">${escHtml(t("kpi_theorems"))}</div>
            <div class="kpi-val" data-metric="theorems">${escHtml(fmtNum(lean.theorems, lang))}</div>
            <div class="kpi-sub">${escHtml(t("kpi_theorems_sub", { nodes: fmtNum(lean.nodes_total, lang) }))}</div>
          </div>
          <div class="kpi-tile kpi-accent">
            <div class="kpi-label">${escHtml(t("kpi_missing"))}</div>
            <div class="kpi-val" data-metric="headline_missing">${escHtml(fmtNum(hl.missing, lang))}</div>
            <div class="kpi-sub">${escHtml(t("kpi_missing_sub", { unique: fmtNum(hl.unique_missing, lang), acts: fmtNum(f.with_headline_finding, lang) }))}</div>
          </div>
          <div class="kpi-tile kpi-stub">
            <div class="kpi-label">${escHtml(t("kpi_repealed"))}</div>
            <div class="kpi-val" data-metric="headline_repealed_live">${escHtml(fmtNum(hl.repealed_live, lang))}</div>
            <div class="kpi-sub">${escHtml(t("kpi_repealed_sub", { unique: fmtNum(hl.unique_repealed_live, lang) }))}</div>
          </div>
          <div class="kpi-tile kpi-muted">
            <div class="kpi-label">${escHtml(t("kpi_kept_apart"))}</div>
            <div class="kpi-val" data-metric="kept_apart">${escHtml(fmtNum(ka.total_kept_apart, lang))}</div>
            <div class="kpi-sub">${escHtml(t("kpi_kept_apart_sub"))}</div>
          </div>
        </div>
        <div class="chart-card" id="chart-funnel"></div>
      </section>

      <section class="section-block">
        <div class="chart-card" id="chart-corpus-map">
          <p class="muted">${escHtml(t("loading"))}</p>
        </div>
      </section>

      <section class="section-block">
        <div class="charts-grid">
          <div class="chart-card" id="chart-matrix"></div>
          <div class="chart-card" id="chart-chapters"></div>
          <div class="chart-card" id="chart-context"></div>
          <div class="chart-card" id="chart-precision"></div>
        </div>
      </section>

      <section class="section-block" aria-label="Explanations">
        <div class="explain-grid">
          <article class="explain-card explain-wide">
            <div class="explain-why-layout">
              <div class="explain-why-prose">
                <h3>${escHtml(t("explain_why_title"))}</h3>
                <p class="muted">${escHtml(t("explain_why_body"))}</p>
                <p class="lang-map-caption">${escHtml(t("lang_map_caption"))}</p>
              </div>
              <figure class="lang-map-box" id="chart-language-map" style="margin:0">
                <p class="muted" style="margin:0;font-size:0.84rem">${escHtml(t("lang_map_loading"))}</p>
              </figure>
            </div>
          </article>
          <article class="explain-card">
            <h3>${escHtml(t("explain_proof_title"))}</h3>
            <p class="muted">${escHtml(t("explain_proof_body"))}</p>
          </article>
          <article class="explain-card">
            <h3>${escHtml(t("explain_not_title"))}</h3>
            <p class="muted">${escHtml(t("explain_not_body"))}</p>
          </article>
        </div>
      </section>

    </div>`;

  renderHeroDiagram(root.querySelector("#hero-diagram"), examples.examples || [], t, lang, navigate);

  // Worked examples stepper
  const exList = examples.examples || [];
  let exIdx = 0;
  const tabsEl = root.querySelector("#example-tabs");
  const stageEl = root.querySelector("#example-stage");
  const prevBtn = root.querySelector("#ex-prev");
  const nextBtn = root.querySelector("#ex-next");

  function renderExample() {
    if (!exList.length) return;
    const ex = exList[exIdx];
    tabsEl.innerHTML = exList
      .map((item, i) => {
        const short = item.shorts[lang] || item.shorts.de || `SR ${item.sr}`;
        return `<button type="button" class="step-tab" role="tab" aria-selected="${i === exIdx}" data-idx="${i}">${i + 1}. ${escHtml(short)} ${escHtml(item.where.split(" ")[0])} ${escHtml(item.where.split(" ")[1] || "")}</button>`;
      })
      .join("");
    tabsEl.querySelectorAll(".step-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        exIdx = Number(btn.dataset.idx);
        renderExample();
      });
    });

    const plainExpl = t(`ex_${ex.key}`);
    const clsBadge =
      ex.cls === "repealed_live"
        ? `<span class="badge badge-repealed">${escHtml(t("cls_repealed_live"))}</span>`
        : `<span class="badge badge-missing">${escHtml(t("cls_missing"))}</span>`;

    stageEl.innerHTML = `
      <div class="example-explainer">
        <div>
          ${clsBadge}
          <span class="mono" style="margin:0 0.45rem">SR ${escHtml(ex.sr)} · ${escHtml(ex.eid)}</span>
          <div class="example-explainer-text" style="margin-top:0.35rem">${escHtml(plainExpl)}</div>
        </div>
        <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
          <a class="btn btn-sm btn-primary" href="#/finding/${encodeURIComponent(ex.fid)}">${escHtml(t("open_finding"))}</a>
          <a class="btn btn-sm" href="#/act/${encodeURIComponent(ex.actid)}">${escHtml(t("open_act"))}</a>
        </div>
      </div>
      ${renderTriColumnComparison(ex, t, lang)}`;

    prevBtn.disabled = exIdx === 0;
    nextBtn.disabled = exIdx === exList.length - 1;
  }

  prevBtn.addEventListener("click", () => {
    if (exIdx > 0) {
      exIdx--;
      renderExample();
    }
  });
  nextBtn.addEventListener("click", () => {
    if (exIdx < exList.length - 1) {
      exIdx++;
      renderExample();
    }
  });
  renderExample();

  // Render synchronous charts from summary.json
  renderFunnelChart(root.querySelector("#chart-funnel"), summary, t, lang);
  renderLanguageMatrix(root.querySelector("#chart-matrix"), summary, t, lang, (cls, pair) => {
    navigate(buildHash("/findings", { view: "candidates", class: cls, pair }));
  });
  renderChapterBarChart(root.querySelector("#chart-chapters"), summary, t, lang, (ch) => {
    navigate(buildHash("/explore", { focus: "structure", node: "CH|" + ch }));
  });
  renderContextChart(root.querySelector("#chart-context"), summary, t, lang);
  renderPrecisionChart(root.querySelector("#chart-precision"), summary, t, lang);

  // Lazy-load language_map.json when scrolled near the "Why three languages matter" section
  const langMapEl = root.querySelector("#chart-language-map");
  if (langMapEl && loadLanguageMap) {
    let langMapStarted = false;
    const triggerLangMap = async () => {
      if (langMapStarted) return;
      langMapStarted = true;
      try {
        const langMapData = await loadLanguageMap();
        if (document.body.contains(langMapEl)) {
          renderLanguageRegionsMap(langMapEl, langMapData, t, lang);
        }
      } catch {
        if (document.body.contains(langMapEl)) {
          langMapEl.innerHTML = `<p class="muted" style="margin:0;font-size:0.84rem">${escHtml(t("lang_map_error"))}</p>`;
        }
      }
    };
    if ("IntersectionObserver" in window) {
      const obs = new IntersectionObserver(
        (entries) => {
          if (entries.some((e) => e.isIntersecting)) {
            obs.disconnect();
            triggerLangMap();
          }
        },
        { rootMargin: "250px 0px" }
      );
      obs.observe(langMapEl);
      window.addEventListener("beforeprint", () => {
        obs.disconnect();
        triggerLangMap();
      }, { once: true });
    } else {
      triggerLangMap();
    }
  }

  // Lazy-load canton_map.json + cantons/summary.json when scrolled near the cantonal map section
  const xmapEl = root.querySelector("#explore-map");
  const countUp = (el, target) => {
    if (!el) return;
    const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) { el.textContent = fmtNum(target, lang); return; }
    const t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 1400);
      el.textContent = fmtNum(Math.round(target * (1 - Math.pow(1 - k, 4))), lang);
      if (k < 1 && document.body.contains(el)) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  root.querySelectorAll(".hero-map-stats dd[data-count]").forEach((el) => {
    const n = Number(el.dataset.count);
    if (n) countUp(el, n);
  });
  if (xmapEl && loadCantonMap && loadCantonSummary && loadLanguageMap) {
    (async () => {
      try {
        const [mod, cantonMap, cantonSummary, langMap] = await Promise.all([
          import("./exploremap.js"), loadCantonMap(), loadCantonSummary(), loadLanguageMap(),
        ]);
        const consistency = await mod.loadConsistency();
        if (!document.body.contains(xmapEl)) return;
        mod.renderExploreMap(xmapEl, { cantonMap, langMap, cantonSummary, consistency, t, lang,
          initialMode: consistency ? "numbering" : "coverage", variant: "hero" });
        if (consistency) {
          const checked = Object.values(consistency.cantons).filter((c) => c.status === "checked");
          const versions = checked.reduce((a, c) => a + Object.values(c.by_language).reduce((x, l) => x + (l.acts || 0), 0), 0);
          countUp(root.querySelector("#hero-stat-cantonal"), versions);
          const cEl = root.querySelector("#hero-stat-cantons");
          if (cEl) cEl.textContent = `${checked.length} / 26`;
          if (consistency.lean) {
            countUp(root.querySelector("#hero-stat-theorems"), consistency.lean.total);
            renderLeanCard(root.querySelector("#lean-card"), consistency.lean.showcase || [], t);
          }
        }
      } catch {
        if (document.body.contains(xmapEl)) {
          xmapEl.innerHTML = `<p class="muted" style="margin:0;font-size:0.86rem">${escHtml(t("canton_map_error"))}</p>`;
        }
      }
    })();
  }


  // Load corpus_map.json lazily (excluded from 300 KB initial bundle)
  const mapEl = root.querySelector("#chart-corpus-map");
  try {
    const mapData = await loadCorpusMap();
    if (document.body.contains(mapEl)) {
      renderCorpusMap(mapEl, mapData, summary, t, lang, (actid) => {
        navigate(`#/act/${encodeURIComponent(actid)}`);
      });
    }
  } catch {
    if (document.body.contains(mapEl)) {
      mapEl.innerHTML = `<p class="muted">Could not load corpus map data.</p>`;
    }
  }
}

// ---------------------------------------------------------------------------
// 2. Browse by SR Chapter View (#/explore?focus=structure)
// ---------------------------------------------------------------------------
export async function renderBrowseView(root, ctx, params) {
  const { summary, t, lang, navigate, loadChapter } = ctx;
  const activeCh = params.ch && /^[1-9]$/.test(params.ch) ? params.ch : "1";
  const activeSub = params.sub || "";
  const activeOnly = params.only || "all";
  const sortCol = params.sort || "sr";
  const sortDir = params.dir === "desc" ? "desc" : "asc";

  const chapterCards = summary.chapters
    .map((c) => {
      const hl = c.headline_missing + c.headline_repealed_live;
      return `<a class="chapter-card ${c.sr1 === activeCh ? "active" : ""}" href="${buildHash("/browse", { ch: c.sr1, only: activeOnly === "all" ? "" : activeOnly })}">
        <span class="chapter-num">SR ${c.sr1}</span>
        <span class="chapter-name">${escHtml(srChapterName(c.sr1, lang))}</span>
        <span class="chapter-meta">${escHtml(fmtNum(c.acts, lang))} acts · <strong>${escHtml(fmtNum(hl, lang))}</strong> headline · ${escHtml(fmtNum(c.kept_apart, lang))} kept apart</span>
      </a>`;
    })
    .join("");

  const chSummary = summary.chapters.find((c) => c.sr1 === activeCh) || summary.chapters[0];
  const subPills = [
    `<a class="pill ${!activeSub ? "active" : ""}" href="${buildHash("/browse", { ch: activeCh, only: activeOnly === "all" ? "" : activeOnly })}">${escHtml(t("all_subchapters"))} (${chSummary.acts})</a>`,
    ...chSummary.subchapters.map((sc) => {
      const hl = sc.headline_missing + sc.headline_repealed_live;
      return `<a class="pill ${activeSub === sc.prefix ? "active" : ""}" href="${buildHash("/browse", { ch: activeCh, sub: sc.prefix, only: activeOnly === "all" ? "" : activeOnly })}">SR ${sc.prefix}x (${sc.acts}${hl ? ` · ${hl}` : ""})</a>`;
    }),
  ].join("");

  root.innerHTML = `
    <div class="container">
      <h1>${escHtml(t("browse_title"))}</h1>
      <p class="muted">${escHtml(t("browse_sub"))}</p>
      <div class="chapter-grid">${chapterCards}</div>
      <div class="panel">
        <div class="panel-header">
          <h2>SR ${activeCh} · ${escHtml(srChapterName(activeCh, lang))}</h2>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
            <select id="browse-only" aria-label="Filter acts">
              <option value="all" ${activeOnly === "all" ? "selected" : ""}>${escHtml(t("filter_all_acts"))}</option>
              <option value="headline" ${activeOnly === "headline" ? "selected" : ""}>${escHtml(t("filter_with_hl"))}</option>
              <option value="dup" ${activeOnly === "dup" ? "selected" : ""}>${escHtml(t("filter_dup_acts"))}</option>
            </select>
            <button type="button" class="btn btn-sm" id="browse-csv">${escHtml(t("download_csv"))}</button>
          </div>
        </div>
        <div class="pill-row">${subPills}</div>
        <div id="browse-table-mount"><p class="muted">${escHtml(t("loading"))}</p></div>
      </div>
    </div>`;

  root.querySelector("#browse-only").addEventListener("change", (ev) => {
    const v = ev.target.value;
    navigate(buildHash("/browse", { ch: activeCh, sub: activeSub, only: v === "all" ? "" : v, sort: sortCol === "sr" ? "" : sortCol, dir: sortDir === "asc" ? "" : sortDir }));
  });

  const chData = await loadChapter(activeCh);
  let acts = chData.acts.slice();
  if (activeSub) acts = acts.filter((a) => a.sr2 === activeSub);
  if (activeOnly === "headline") acts = acts.filter((a) => a.hl_m + a.hl_r > 0);
  if (activeOnly === "dup") acts = acts.filter((a) => a.dup);

  const mult = sortDir === "desc" ? -1 : 1;
  acts.sort((a, b) => {
    let c = 0;
    if (sortCol === "sr") c = compareSr(a.sr, b.sr);
    else if (sortCol === "nodes") c = a.nodes_max - b.nodes_max;
    else if (sortCol === "hl_m") c = a.hl_m - b.hl_m;
    else if (sortCol === "hl_r") c = a.hl_r - b.hl_r;
    else if (sortCol === "ka") c = a.ka - b.ka;
    else if (sortCol === "title") {
      const ta = a.titles[lang] || a.titles.de;
      const tb = b.titles[lang] || b.titles.de;
      c = ta < tb ? -1 : ta > tb ? 1 : 0;
    }
    return c * mult || compareSr(a.sr, b.sr);
  });

  function sortLink(col) {
    const nextDir = sortCol === col && sortDir === "asc" ? "desc" : "asc";
    return buildHash("/browse", {
      ch: activeCh,
      sub: activeSub,
      only: activeOnly === "all" ? "" : activeOnly,
      sort: col,
      dir: nextDir,
    });
  }
  function arrow(col) {
    if (sortCol !== col) return "";
    return sortDir === "asc" ? " ▲" : " ▼";
  }

  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const rowsHtml = acts
    .map((a) => {
      const abbr = a.shorts[titleLang] || a.shorts.de || a.shorts.fr || "";
      const title = a.titles[titleLang] || a.titles.de;
      return `<tr>
        <td class="mono"><a href="#/act/${encodeURIComponent(a.actid)}">${escHtml(a.sr)}</a></td>
        <td><strong>${escHtml(abbr)}</strong></td>
        <td><a href="#/act/${encodeURIComponent(a.actid)}" style="color:var(--ink);text-decoration:none">${escHtml(title)}</a>${a.dup ? ` <span class="badge badge-muted">dup_conflict</span>` : ""}</td>
        <td class="num">${escHtml(fmtNum(a.nodes_max, lang))}</td>
        <td class="num">${a.hl_m ? `<strong style="color:var(--cb-vermilion)">${escHtml(fmtNum(a.hl_m, lang))}</strong>` : "0"}</td>
        <td class="num">${a.hl_r ? `<strong style="color:var(--diff-stub-border)">${escHtml(fmtNum(a.hl_r, lang))}</strong>` : "0"}</td>
        <td class="num">${escHtml(fmtNum(a.ka, lang))}</td>
        <td class="mono">${escHtml(a.cons_date)}</td>
      </tr>`;
    })
    .join("");

  const mount = root.querySelector("#browse-table-mount");
  if (!document.body.contains(mount)) return;

  mount.innerHTML = `
    <p class="faint" style="font-size:0.82rem">${escHtml(t("showing_rows", { shown: fmtNum(acts.length, lang), total: fmtNum(chData.acts.length, lang) }))}</p>
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th><a href="${sortLink("sr")}" style="color:inherit;text-decoration:none">${escHtml(t("col_sr"))}${arrow("sr")}</a></th>
            <th>${escHtml(t("col_abbr"))}</th>
            <th><a href="${sortLink("title")}" style="color:inherit;text-decoration:none">${escHtml(t("col_title"))}${arrow("title")}</a></th>
            <th class="num"><a href="${sortLink("nodes")}" style="color:inherit;text-decoration:none">${escHtml(t("col_nodes"))}${arrow("nodes")}</a></th>
            <th class="num"><a href="${sortLink("hl_m")}" style="color:inherit;text-decoration:none">${escHtml(t("col_hl_m"))}${arrow("hl_m")}</a></th>
            <th class="num"><a href="${sortLink("hl_r")}" style="color:inherit;text-decoration:none">${escHtml(t("col_hl_r"))}${arrow("hl_r")}</a></th>
            <th class="num"><a href="${sortLink("ka")}" style="color:inherit;text-decoration:none">${escHtml(t("col_ka"))}${arrow("ka")}</a></th>
            <th>${escHtml(t("col_cons"))}</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>`;

  root.querySelector("#browse-csv").addEventListener("click", () => {
    const hdr = ["sr", "actid", "short_de", "short_fr", "short_it", "title_de", "title_fr", "title_it", "nodes_max", "headline_missing", "headline_repealed_live", "kept_apart", "dup_conflict", "consolidation_date"];
    const out = acts.map((a) => [
      a.sr,
      a.actid,
      a.shorts.de,
      a.shorts.fr,
      a.shorts.it,
      a.titles.de,
      a.titles.fr,
      a.titles.it,
      a.nodes_max,
      a.hl_m,
      a.hl_r,
      a.ka,
      a.dup ? 1 : 0,
      a.cons_date,
    ]);
    triggerCsvDownload(`lean-swiss-law-sr${activeCh}${activeSub ? "-" + activeSub : ""}.csv`, hdr, out);
  });
}

// ---------------------------------------------------------------------------
// 3. Findings Explorer View (#/findings)
// ---------------------------------------------------------------------------
export async function renderFindingsView(root, ctx, params) {
  const { summary, t, lang, navigate, loadHeadlineFindings, loadKeptApartChapter, loadAuthoritiesIndex } = ctx;
  const scope = params.scope === "kept_apart" ? "kept_apart" : "headline";
  const cls = params.class || "";
  const pair = params.pair || "";
  const odd = params.odd || "";
  const sr1 = params.sr1 || (scope === "kept_apart" ? "1" : "");
  const ctxFilter = params.ctx || "";
  const auth = params.auth || "";
  const q = params.q || "";
  const sortKey = params.sort || "sr";
  const sortDir = params.dir === "desc" ? "desc" : "asc";
  const page = Math.max(1, parseInt(params.page || "1", 10) || 1);
  const pageSize = 50;

  let authIndex = { institutions: [] };
  try {
    authIndex = await loadAuthoritiesIndex();
  } catch {}

  function updateFilters(patch) {
    const merged = {
      scope: scope === "headline" ? "" : scope,
      class: cls,
      pair,
      odd,
      sr1,
      ctx: ctxFilter,
      auth,
      q,
      sort: sortKey === "sr" ? "" : sortKey,
      dir: sortDir === "asc" ? "" : sortDir,
      page: "",
      ...patch,
    };
    if (merged.scope === "headline") merged.scope = "";
    navigate(buildHash("/findings", { view: "candidates", ...merged }));
  }

  const pairs = ["de-fr", "de-it", "fr-de", "fr-it", "it-de", "it-fr"];
  const chapterOpts = summary.chapters
    .map((c) => `<option value="${c.sr1}" ${sr1 === c.sr1 ? "selected" : ""}>SR ${c.sr1} · ${escHtml(srChapterName(c.sr1, lang))}</option>`)
    .join("");

  const sortedInsts = (authIndex.institutions || []).slice().sort((a, b) => {
    const na = authorityName(a, lang).toLowerCase();
    const nb = authorityName(b, lang).toLowerCase();
    return na < nb ? -1 : na > nb ? 1 : 0;
  });
  const authOpts = [
    `<option value="">${escHtml(t("flt_all"))}</option>`,
    `<option value="none" ${auth === "none" ? "selected" : ""}>${escHtml(t("auth_none_name"))}</option>`,
    ...sortedInsts.map((inst) => {
      const abbr = authorityAbbr(inst, lang);
      const label = `${authorityName(inst, lang)}${abbr ? ` (${abbr})` : ""}`;
      return `<option value="${escHtml(inst.id)}" ${auth === inst.id ? "selected" : ""}>${escHtml(label)}</option>`;
    }),
  ].join("");

  const ctxOpts =
    scope === "headline"
      ? `<option value="">body (${escHtml(t("flt_all"))})</option>`
      : `<option value="">${escHtml(t("flt_all"))}</option>
         <option value="generated_id" ${ctxFilter === "generated_id" ? "selected" : ""}>generated_id (body)</option>
         <option value="dup_conflict" ${ctxFilter === "dup_conflict" ? "selected" : ""}>dup_conflict (body)</option>
         <option value="non_body" ${ctxFilter === "non_body" ? "selected" : ""}>non_body (all)</option>
         <option value="non_body:annex" ${ctxFilter === "non_body:annex" ? "selected" : ""}>annex</option>
         <option value="non_body:transitional_final" ${ctxFilter === "non_body:transitional_final" ? "selected" : ""}>transitional_final</option>
         <option value="non_body:amending" ${ctxFilter === "non_body:amending" ? "selected" : ""}>amending</option>
         <option value="non_body:preamble" ${ctxFilter === "non_body:preamble" ? "selected" : ""}>preamble</option>`;

  root.innerHTML = `
    <div class="container">
      <h1>${escHtml(t("findings_title"))}</h1>
      <a class="btn" href="#/findings?view=reviewed">${escHtml(t("nav_review"))} →</a>
      <p class="muted">${escHtml(t("findings_sub"))}</p>

      <div class="tab-bar" role="tablist">
        <button type="button" class="tab-btn" role="tab" aria-selected="${scope === "headline"}" data-scope="headline">${escHtml(t("tab_headline", { n: fmtNum(summary.headline.total_pairs, lang) }))}</button>
        <button type="button" class="tab-btn" role="tab" aria-selected="${scope === "kept_apart"}" data-scope="kept_apart">${escHtml(t("tab_kept_apart", { n: fmtNum(summary.kept_apart.total_kept_apart, lang) }))}</button>
      </div>

      ${scope === "kept_apart" ? `<div class="callout">${escHtml(t("ka_notice"))}</div>` : ""}

      <div class="filters-bar">
        <div class="filter-field">
          <label for="f-cls">${escHtml(t("flt_class"))}</label>
          <select id="f-cls">
            <option value="">${escHtml(t("flt_all"))}</option>
            <option value="missing" ${cls === "missing" ? "selected" : ""}>missing</option>
            <option value="repealed_live" ${cls === "repealed_live" ? "selected" : ""}>repealed_live</option>
          </select>
        </div>
        <div class="filter-field">
          <label for="f-pair">${escHtml(t("flt_pair"))}</label>
          <select id="f-pair">
            <option value="">${escHtml(t("flt_all"))}</option>
            ${pairs.map((p) => `<option value="${p}" ${pair === p ? "selected" : ""}>${p.toUpperCase().replace("-", " → ")}</option>`).join("")}
          </select>
        </div>
        ${
          scope === "headline"
            ? `<div class="filter-field">
                <label for="f-odd">${escHtml(t("flt_odd"))}</label>
                <select id="f-odd">
                  <option value="">${escHtml(t("flt_all"))}</option>
                  <option value="de" ${odd === "de" ? "selected" : ""}>DE</option>
                  <option value="fr" ${odd === "fr" ? "selected" : ""}>FR</option>
                  <option value="it" ${odd === "it" ? "selected" : ""}>IT</option>
                </select>
              </div>`
            : ""
        }
        <div class="filter-field">
          <label for="f-sr1">${escHtml(t("flt_chapter"))}</label>
          <select id="f-sr1">
            ${scope === "headline" ? `<option value="">${escHtml(t("flt_all"))}</option>` : ""}
            ${chapterOpts}
          </select>
        </div>
        <div class="filter-field" style="max-width:17rem">
          <label for="f-auth">${escHtml(t("flt_authority"))}</label>
          <select id="f-auth">${authOpts}</select>
        </div>
        <div class="filter-field">
          <label for="f-ctx">${escHtml(t("flt_ctx"))}</label>
          <select id="f-ctx">${ctxOpts}</select>
        </div>
        <div class="filter-field" style="flex:1;min-width:11rem">
          <label for="f-q">${escHtml(t("flt_search"))}</label>
          <input id="f-q" type="search" value="${escHtml(q)}" placeholder="311.0, art_213…">
        </div>
        <button type="button" class="btn btn-sm" id="f-reset">${escHtml(t("flt_reset"))}</button>
      </div>

      <div class="toolbar">
        <div class="muted" id="f-count">${escHtml(t("loading"))}</div>
        <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
          <button type="button" class="btn btn-sm" id="f-copy-link">${escHtml(t("copy_link"))}</button>
          <button type="button" class="btn btn-sm btn-primary" id="f-csv">${escHtml(t("download_csv"))}</button>
        </div>
      </div>

      <div id="findings-table-mount"><p class="muted">${escHtml(t("loading"))}</p></div>
    </div>`;

  root.querySelectorAll(".tab-btn").forEach((b) => {
    b.addEventListener("click", () => {
      const nextScope = b.dataset.scope;
      navigate(buildHash("/findings", nextScope === "kept_apart" ? { view: "candidates", scope: "kept_apart", sr1: "1", auth } : { view: "candidates", auth }));
    });
  });

  root.querySelector("#f-cls").addEventListener("change", (e) => updateFilters({ class: e.target.value }));
  root.querySelector("#f-pair").addEventListener("change", (e) => updateFilters({ pair: e.target.value }));
  const oddEl = root.querySelector("#f-odd");
  if (oddEl) oddEl.addEventListener("change", (e) => updateFilters({ odd: e.target.value }));
  root.querySelector("#f-sr1").addEventListener("change", (e) => updateFilters({ sr1: e.target.value }));
  root.querySelector("#f-auth").addEventListener("change", (e) => updateFilters({ auth: e.target.value }));
  root.querySelector("#f-ctx").addEventListener("change", (e) => updateFilters({ ctx: e.target.value }));
  let qTimer = null;
  root.querySelector("#f-q").addEventListener("input", (e) => {
    clearTimeout(qTimer);
    qTimer = setTimeout(() => updateFilters({ q: e.target.value.trim() }), 220);
  });
  root.querySelector("#f-reset").addEventListener("click", () => {
    navigate(buildHash("/findings", scope === "kept_apart" ? { view: "candidates", scope: "kept_apart", sr1: sr1 || "1" } : { view: "candidates" }));
  });
  root.querySelector("#f-copy-link").addEventListener("click", (e) => {
    copyText(window.location.href, e.currentTarget, t("copied"));
  });

  const mount = root.querySelector("#findings-table-mount");
  const countEl = root.querySelector("#f-count");
  const csvBtn = root.querySelector("#f-csv");

  if (scope === "headline") {
    const data = await loadHeadlineFindings();
    if (!document.body.contains(mount)) return;
    let filtered = filterHeadlineFindings(data.rows, { cls, pair, odd, sr1, ctx: ctxFilter, auth, q });
    const sortCols = { sr: [2, true, false], cls: [4, false, false], pair: [5, false, false], odd: [7, false, false], eid: [9, false, false], kind: [10, false, false] };
    const [ci, isSr, isNum] = sortCols[sortKey] || sortCols.sr;
    filtered = sortRows(filtered, ci, sortDir, isSr, isNum);

    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const curPage = Math.min(page, totalPages);
    const slice = filtered.slice((curPage - 1) * pageSize, curPage * pageSize);

    countEl.textContent = t("showing_rows", { shown: fmtNum(slice.length, lang), total: fmtNum(total, lang) });

    function sHref(k) {
      const nd = sortKey === k && sortDir === "asc" ? "desc" : "asc";
      return buildHash("/findings", { view: "candidates", class: cls, pair, odd, sr1, ctx: ctxFilter, auth, q, sort: k, dir: nd });
    }
    function sArr(k) {
      return sortKey === k ? (sortDir === "asc" ? " ▲" : " ▼") : "";
    }

    const tbody = slice
      .map((r) => {
        const clsBadge =
          r[4] === "repealed_live"
            ? `<span class="badge badge-repealed">repealed_live</span>`
            : `<span class="badge badge-missing">missing</span>`;
        return `<tr>
          <td class="mono"><a href="#/act/${encodeURIComponent(r[1])}">${escHtml(r[2])}</a></td>
          <td>${clsBadge}</td>
          <td class="mono">${r[5].toUpperCase()} → ${r[6].toUpperCase()}</td>
          <td class="mono">${r[7].toUpperCase()}</td>
          <td class="mono"><a href="#/finding/${encodeURIComponent(r[0])}">${escHtml(r[9])}</a></td>
          <td>${escHtml(r[10])}</td>
          <td>${escHtml(r[11])}</td>
          <td><a class="btn btn-sm" href="#/finding/${encodeURIComponent(r[0])}">${escHtml(t("col_action"))}</a></td>
        </tr>`;
      })
      .join("");

    mount.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th><a href="${sHref("sr")}" style="color:inherit;text-decoration:none">${escHtml(t("col_sr"))}${sArr("sr")}</a></th>
              <th><a href="${sHref("cls")}" style="color:inherit;text-decoration:none">${escHtml(t("col_class"))}${sArr("cls")}</a></th>
              <th><a href="${sHref("pair")}" style="color:inherit;text-decoration:none">${escHtml(t("col_pair"))}${sArr("pair")}</a></th>
              <th><a href="${sHref("odd")}" style="color:inherit;text-decoration:none">${escHtml(t("col_odd"))}${sArr("odd")}</a></th>
              <th><a href="${sHref("eid")}" style="color:inherit;text-decoration:none">${escHtml(t("col_eid"))}${sArr("eid")}</a></th>
              <th><a href="${sHref("kind")}" style="color:inherit;text-decoration:none">${escHtml(t("col_kind"))}${sArr("kind")}</a></th>
              <th>${escHtml(t("col_des"))}</th>
              <th>${escHtml(t("col_action"))}</th>
            </tr>
          </thead>
          <tbody>${tbody || `<tr><td colspan="8" class="muted">No matching findings.</td></tr>`}</tbody>
        </table>
      </div>
      <div class="pagination">
        <span class="muted">Page ${curPage} / ${totalPages} (${fmtNum(total, lang)} rows)</span>
        <div style="display:flex;gap:0.4rem">
          <button type="button" class="btn btn-sm" id="pg-prev" ${curPage <= 1 ? "disabled" : ""}>${escHtml(t("prev"))}</button>
          <button type="button" class="btn btn-sm" id="pg-next" ${curPage >= totalPages ? "disabled" : ""}>${escHtml(t("next"))}</button>
        </div>
      </div>`;

    mount.querySelector("#pg-prev").addEventListener("click", () => updateFilters({ page: String(curPage - 1) }));
    mount.querySelector("#pg-next").addEventListener("click", () => updateFilters({ page: String(curPage + 1) }));

    csvBtn.onclick = () => {
      const hdr = ["finding_id", "actid", "sr", "class", "src", "dst", "odd_lang", "odd_role", "eid", "kind", "des", "ctx", "fedlex_link", "authority_ids"];
      const out = filtered.map((r) => [r[0], r[1], r[2], r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12], r[13], (r[14] || []).join(";")]);
      triggerCsvDownload(`lean-swiss-law-findings-headline-${total}.csv`, hdr, out);
    };
  } else {
    // Kept-apart shard per chapter
    const ch = sr1 || "1";
    const data = await loadKeptApartChapter(ch);
    if (!document.body.contains(mount)) return;
    let filtered = filterKeptApartRows(data.rows, { cls, pair, reason: ctxFilter, auth, q });
    const sortCols = { sr: [1, true, false], cls: [2, false, false], pair: [3, false, false], eid: [5, false, false], reason: [9, false, false] };
    const [ci, isSr, isNum] = sortCols[sortKey] || sortCols.sr;
    filtered = sortRows(filtered, ci, sortDir, isSr, isNum);

    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const curPage = Math.min(page, totalPages);
    const slice = filtered.slice((curPage - 1) * pageSize, curPage * pageSize);

    countEl.textContent = `SR ${ch}: ` + t("showing_rows", { shown: fmtNum(slice.length, lang), total: fmtNum(total, lang) });

    const tbody = slice
      .map(
        (r) => `<tr>
          <td class="mono"><a href="#/act/${encodeURIComponent(r[0])}">${escHtml(r[1])}</a></td>
          <td><span class="badge badge-muted">${escHtml(r[2])}</span></td>
          <td class="mono">${r[3].toUpperCase()} → ${r[4].toUpperCase()}</td>
          <td class="mono">${escHtml(r[5])}</td>
          <td>${escHtml(r[6])}</td>
          <td>${escHtml(r[8])}</td>
          <td class="mono">${escHtml(r[9])}</td>
          <td><a href="${escHtml(r[10])}" target="_blank" rel="noopener noreferrer">Fedlex ↗</a></td>
        </tr>`
      )
      .join("");

    mount.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>${escHtml(t("col_sr"))}</th>
              <th>${escHtml(t("col_class"))}</th>
              <th>${escHtml(t("col_pair"))}</th>
              <th>${escHtml(t("col_eid"))}</th>
              <th>${escHtml(t("col_kind"))}</th>
              <th>${escHtml(t("col_ctx"))}</th>
              <th>Reason</th>
              <th>Fedlex</th>
            </tr>
          </thead>
          <tbody>${tbody || `<tr><td colspan="8" class="muted">No matching rows in SR ${escHtml(ch)}.</td></tr>`}</tbody>
        </table>
      </div>
      <div class="pagination">
        <span class="muted">Page ${curPage} / ${totalPages} (${fmtNum(total, lang)} rows in SR ${ch})</span>
        <div style="display:flex;gap:0.4rem">
          <button type="button" class="btn btn-sm" id="pg-prev" ${curPage <= 1 ? "disabled" : ""}>${escHtml(t("prev"))}</button>
          <button type="button" class="btn btn-sm" id="pg-next" ${curPage >= totalPages ? "disabled" : ""}>${escHtml(t("next"))}</button>
        </div>
      </div>`;

    mount.querySelector("#pg-prev").addEventListener("click", () => updateFilters({ page: String(curPage - 1) }));
    mount.querySelector("#pg-next").addEventListener("click", () => updateFilters({ page: String(curPage + 1) }));

    csvBtn.onclick = () => {
      const hdr = ["actid", "sr", "class", "src", "dst", "eid", "kind", "des", "ctx", "reason", "fedlex_link", "authority_ids"];
      const out = filtered.map((r) => [r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], (r[11] || []).join(";")]);
      triggerCsvDownload(`lean-swiss-law-kept-apart-sr${ch}-${total}.csv`, hdr, out);
    };
  }
}

// ---------------------------------------------------------------------------
// 4. Act Detail View (#/act/<actid>)
// ---------------------------------------------------------------------------
export async function renderActView(root, ctx, actid) {
  const { summary, t, lang, loadAct } = ctx;
  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let act;
  try {
    act = await loadAct(actid);
  } catch {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/">${escHtml(t("back_home"))}</a></div>`;
    return;
  }

  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const mainTitle = act.titles[titleLang] || act.titles.de;
  const abbrs = LANGS.map((l) => (act.shorts[l] ? `${l.toUpperCase()}: ${act.shorts[l]}` : "")).filter(Boolean).join(" · ");

  // Footnote link totals across 3 langs
  const lc = { "0": 0, "1": 0, "2": 0, "3": 0 };
  for (const l of LANGS) {
    for (const k of ["0", "1", "2", "3"]) lc[k] += (act.links_counts[l] && act.links_counts[l][k]) || 0;
  }

  const theoremsList = (act.theorems || [])
    .map((th) => `<code>${escHtml(act.check_module)}.${escHtml(th.theorem)}</code>`)
    .join(", ");

  // Group headline findings by class
  const hlMissing = act.headline.filter((f) => f.cls === "missing");
  const hlRepealed = act.headline.filter((f) => f.cls === "repealed_live");

  function renderHeadlineGroup(title, list, badgeCls) {
    if (!list.length) return "";
    const cards = list
      .map((f) => {
        const pairsStr = f.pairs.map((p) => `${p[0].toUpperCase()} → ${p[1].toUpperCase()}`).join(", ");
        return `
          <article class="panel" style="margin-top:0.85rem">
            <div class="panel-header">
              <div>
                <span class="badge ${badgeCls}">${escHtml(f.cls)}</span>
                <strong class="mono" style="margin-left:0.45rem">${escHtml(f.eid)}</strong>
                ${f.des ? `<span class="muted" style="margin-left:0.4rem">(${escHtml(f.des)})</span>` : ""}
              </div>
              <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap">
                <span class="faint mono" style="font-size:0.78rem">${escHtml(pairsStr)}</span>
                <a class="btn btn-sm btn-primary no-print" href="#/finding/${encodeURIComponent(f.fid)}">${escHtml(t("open_finding"))}</a>
              </div>
            </div>
            ${renderTriColumnComparison(f, t, lang)}
          </article>`;
      })
      .join("");
    return `<h3 style="margin-top:1.1rem">${escHtml(title)} (${list.length})</h3>${cards}`;
  }

  // Kept-apart table (collapsed)
  const kaRowsHtml = act.kept_apart
    .slice(0, 500)
    .map(
      (r) => `<tr>
        <td><span class="badge badge-muted">${escHtml(r[0])}</span></td>
        <td class="mono">${r[1].toUpperCase()} → ${r[2].toUpperCase()}</td>
        <td class="mono">${escHtml(r[3])}</td>
        <td>${escHtml(r[4])}</td>
        <td>${escHtml(r[6])}</td>
        <td class="mono">${escHtml(r[7])}</td>
        <td><a href="${escHtml(r[8])}" target="_blank" rel="noopener noreferrer">Fedlex ↗</a></td>
      </tr>`
    )
    .join("");

  // Tier B heuristic tables
  const tbPrec = getTierBPrecision(summary);
  const figRowsHtml = act.tierb_figures
    .slice(0, 300)
    .map(
      (r) => `<tr>
        <td class="mono">${escHtml(r[0])}</td>
        <td>${escHtml(r[1])}</td>
        <td>${escHtml(r[2])}${r[3] ? ` (${r[3].toUpperCase()})` : ""}</td>
        <td>${escHtml(r[4])}</td>
        <td class="mono">${escHtml(r[5])}</td>
        <td class="mono">${escHtml(r[6])}</td>
        <td class="mono">${escHtml(r[7])}</td>
      </tr>`
    )
    .join("");

  const refRowsHtml = act.tierb_refs
    .slice(0, 300)
    .map(
      (r) => `<tr>
        <td class="mono">${r[0].toUpperCase()}</td>
        <td class="mono">${escHtml(r[1])}</td>
        <td>${escHtml(r[2])}</td>
        <td>${escHtml(r[3])}</td>
        <td class="mono">${escHtml(r[4])}</td>
        <td><span class="badge badge-heuristic">${escHtml(r[6])}</span></td>
      </tr>`
    )
    .join("");

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="#/explore?focus=structure&node=CH|${act.sr1}">${escHtml(t("act_back_browse"))}</a>
        <span>/</span>
        <a href="#/explore?focus=structure&node=CH|${act.sr1}">SR ${act.sr1}</a>
        <span>/</span>
        <span class="mono">SR ${escHtml(act.sr)}</span>
      </nav>

      <div class="panel">
        <div class="panel-header">
          <div>
            <p class="eyebrow">SR ${escHtml(act.sr)}${abbrs ? ` · ${escHtml(abbrs)}` : ""}</p>
            <h1>${escHtml(mainTitle)}</h1>
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap" class="no-print">
            <a class="btn btn-sm" href="#/findings?view=reviewed&sr=${encodeURIComponent(act.sr)}">${escHtml(t("nav_review"))}</a>
            <button type="button" class="btn btn-sm" id="act-print-btn">${escHtml(t("act_print"))}</button>
          </div>
        </div>

        <div style="margin-bottom:0.85rem;font-size:0.86rem">
          <div><strong>DE:</strong> <span lang="de">${escHtml(act.titles.de)}</span>${act.shorts.de ? ` <strong>(${escHtml(act.shorts.de)})</strong>` : ""}</div>
          <div><strong>FR:</strong> <span lang="fr">${escHtml(act.titles.fr)}</span>${act.shorts.fr ? ` <strong>(${escHtml(act.shorts.fr)})</strong>` : ""}</div>
          <div><strong>IT:</strong> <span lang="it">${escHtml(act.titles.it)}</span>${act.shorts.it ? ` <strong>(${escHtml(act.shorts.it)})</strong>` : ""}</div>
        </div>

        ${act.dup_conflict ? `<div class="callout callout-warn">${escHtml(t("act_dup_banner"))}</div>` : ""}

        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("act_consolidation"))}</div>
            <div class="meta-v mono">${escHtml(act.consolidation_date)}</div>
            <div class="faint" style="font-size:0.76rem">${escHtml(act.is_version_in_force ? t("act_in_force_yes") : t("act_in_force_no"))}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("act_nodes_label"))}</div>
            <div class="meta-v mono">${fmtNum(act.nodes.de, lang)} / ${fmtNum(act.nodes.fr, lang)} / ${fmtNum(act.nodes.it, lang)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("act_links_label"))}</div>
            <div class="meta-v mono">${fmtNum(lc["3"], lang)} / ${fmtNum(lc["2"], lang)} / ${fmtNum(lc["1"], lang)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("act_fedlex_links"))}</div>
            <div class="meta-v" style="display:flex;gap:0.65rem;flex-wrap:wrap;font-size:0.84rem">
              <a href="${escHtml(act.fedlex_act_urls.de)}" target="_blank" rel="noopener noreferrer">DE ↗</a>
              <a href="${escHtml(act.fedlex_act_urls.fr)}" target="_blank" rel="noopener noreferrer">FR ↗</a>
              <a href="${escHtml(act.fedlex_act_urls.it)}" target="_blank" rel="noopener noreferrer">IT ↗</a>
            </div>
          </div>
          <div class="meta-box" style="grid-column:1 / -1">
            <div class="meta-k">${escHtml(t("act_responsible_office"))}</div>
            <div style="font-size:0.9rem;margin-top:0.2rem;display:flex;gap:0.5rem;flex-wrap:wrap;align-items:center">
              ${
                act.authorities && act.authorities.length
                  ? act.authorities
                      .map((a) => {
                        const nm = authorityName(a, lang);
                        const ab = authorityAbbr(a, lang);
                        return `<a href="#/authority/${encodeURIComponent(a.id)}"><strong>${escHtml(nm)}</strong>${ab ? ` (${escHtml(ab)})` : ""}</a>${a.deprecated ? ` <span class="badge badge-muted">${escHtml(t("auth_former_badge"))}</span>` : ""}`;
                      })
                      .join(" · ")
                  : `<a href="#/authority/none" class="muted">${escHtml(t("act_no_office_recorded"))}</a>`
              }
            </div>
          </div>
          <div class="meta-box" style="grid-column:1 / -1">
            <div class="meta-k">${escHtml(t("act_lean_label"))} &amp; ${escHtml(t("act_theorems_label"))}</div>
            <div style="font-size:0.83rem;margin-top:0.2rem">
              Data: <code>${escHtml(act.module)}</code> · Check: <code>${escHtml(act.check_module)}</code> · Theorems: ${theoremsList}
            </div>
          </div>
        </div>
      </div>

      <section class="section-block act-checks" id="act-checks" aria-live="polite"></section>

      <section class="section-block">
        <h2>${escHtml(t("act_hl_section"))} <span class="badge badge-kernel">${fmtNum(act.counts.hl_pairs, lang)} pairs / ${fmtNum(act.counts.hl_unique, lang)} provisions</span></h2>
        ${
          act.headline.length
            ? renderHeadlineGroup(t("cls_repealed_live"), hlRepealed, "badge-repealed") +
              renderHeadlineGroup(t("cls_missing"), hlMissing, "badge-missing")
            : `<div class="panel"><p class="muted" style="margin:0">${escHtml(t("act_no_hl"))}</p></div>`
        }
      </section>

      <section class="section-block">
        <details class="panel-details">
          <summary>${escHtml(t("act_ka_section", { n: fmtNum(act.counts.kept_apart, lang) }))}</summary>
          ${
            act.kept_apart.length
              ? `<div class="toolbar no-print">
                   <span class="faint">${act.kept_apart.length > 500 ? `Showing first 500 of ${fmtNum(act.kept_apart.length, lang)} rows (download CSV for all)` : `${fmtNum(act.kept_apart.length, lang)} rows`}</span>
                   <button type="button" class="btn btn-sm" id="act-ka-csv">${escHtml(t("download_csv"))}</button>
                 </div>
                 <div class="table-wrap">
                   <table class="data-table">
                     <thead><tr><th>Class</th><th>Pair</th><th>eId</th><th>Kind</th><th>Context</th><th>Reason</th><th>Fedlex</th></tr></thead>
                     <tbody>${kaRowsHtml}</tbody>
                   </table>
                 </div>`
              : `<p class="muted" style="margin:0">${escHtml(t("act_ka_empty"))}</p>`
          }
        </details>
      </section>

      <section class="section-block">
        <div class="panel" style="border-left:4px solid var(--cb-amber)">
          <div class="panel-header">
            <h2 style="margin:0">${escHtml(t("act_tierb_section"))}</h2>
            <span class="badge badge-heuristic">Unverified candidates · Tier B</span>
          </div>
          <div class="callout callout-warn">${escHtml(t("act_tierb_warn", tbPrec))}</div>

          ${
            act.tierb_figures.length || act.tierb_refs.length
              ? `${
                  act.tierb_figures.length
                    ? `<details class="panel-details" style="margin-bottom:0.75rem">
                         <summary>${escHtml(t("act_tierb_figs", { n: fmtNum(act.tierb_figures.length, lang) }))}</summary>
                         <div class="table-wrap">
                           <table class="data-table">
                             <thead><tr><th>eId</th><th>Context</th><th>Pattern</th><th>Types</th><th>DE</th><th>FR</th><th>IT</th></tr></thead>
                             <tbody>${figRowsHtml}</tbody>
                           </table>
                         </div>
                       </details>`
                    : ""
                }${
                  act.tierb_refs.length
                    ? `<details class="panel-details" style="margin-bottom:0">
                         <summary>${escHtml(t("act_tierb_refs", { n: fmtNum(act.tierb_refs.length, lang) }))}</summary>
                         <div class="table-wrap">
                           <table class="data-table">
                             <thead><tr><th>Lang</th><th>eId</th><th>Context</th><th>Citation text</th><th>Target</th><th>Status</th></tr></thead>
                             <tbody>${refRowsHtml}</tbody>
                           </table>
                         </div>
                       </details>`
                    : ""
                }`
              : `<p class="muted" style="margin:0">${escHtml(t("act_no_tierb"))}</p>`
          }
        </div>
      </section>
    </div>`;

  root.querySelector("#act-print-btn").addEventListener("click", () => window.print());
  mountActChecks(root.querySelector("#act-checks"), ctx, "CH", act.sr);
  const kaCsvBtn = root.querySelector("#act-ka-csv");
  if (kaCsvBtn) {
    kaCsvBtn.addEventListener("click", () => {
      const hdr = ["actid", "sr", "class", "src", "dst", "eid", "kind", "des", "ctx", "reason", "fedlex_link"];
      const out = act.kept_apart.map((r) => [act.actid, act.sr, ...r]);
      triggerCsvDownload(`lean-swiss-law-sr${act.sr}-kept-apart.csv`, hdr, out);
    });
  }
}

// ---------------------------------------------------------------------------
// 5. Finding Detail View (#/finding/<fid>)
// ---------------------------------------------------------------------------
export async function renderFindingView(root, ctx, fid) {
  const { config, t, lang, loadAct } = ctx;
  const tilde = fid.indexOf("~");
  const actid = tilde > 0 ? fid.slice(0, tilde) : "";
  if (!actid) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/">${escHtml(t("back_home"))}</a></div>`;
    return;
  }

  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;
  let act;
  try {
    act = await loadAct(actid);
  } catch {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/">${escHtml(t("back_home"))}</a></div>`;
    return;
  }

  const finding = act.headline.find((f) => f.fid === fid);
  if (!finding) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/act/${encodeURIComponent(actid)}">${escHtml(t("open_act"))}</a></div>`;
    return;
  }

  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const actTitle = act.titles[titleLang] || act.titles.de;
  const pairsText = finding.pairs.map((p) => `${p[0].toUpperCase()} → ${p[1].toUpperCase()}`).join(", ");
  const clsBadge =
    finding.cls === "repealed_live"
      ? `<span class="badge badge-repealed">${escHtml(t("cls_repealed_live"))}</span>`
      : `<span class="badge badge-missing">${escHtml(t("cls_missing"))}</span>`;

  // Report / false positive block — strictly hidden while site/config.json has empty repo_url & contact_url
  const reportBase = config.contact_url || (config.repo_url ? `${config.repo_url.replace(/\/$/, "")}/issues/new` : "");
  const reportBlock = reportBase
    ? `<section class="panel no-print" id="false-positive-box">
         <h3>${escHtml(t("finding_fp_title"))}</h3>
         <p class="muted">${escHtml(t("finding_fp_body", { fid: finding.fid, sr: act.sr, eid: finding.eid }))}</p>
         <a class="btn btn-sm" href="${escHtml(reportBase)}" target="_blank" rel="noopener noreferrer">${escHtml(t("finding_fp_cta"))} ↗</a>
       </section>`
    : "";

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="#/explore?focus=structure&node=CH|${act.sr1}">SR ${act.sr1}</a>
        <span>/</span>
        <a href="#/act/${encodeURIComponent(act.actid)}">SR ${escHtml(act.sr)}</a>
        <span>/</span>
        <span class="mono">${escHtml(finding.eid)}</span>
      </nav>

      <div class="panel">
        <div class="panel-header">
          <div>
            <div style="margin-bottom:0.35rem">${clsBadge} <span class="badge badge-kernel">Tier A · kernel-checked</span></div>
            <h1 class="mono" style="font-size:1.35rem">SR ${escHtml(act.sr)} · ${escHtml(finding.eid)}</h1>
            <p class="muted" style="margin:0.2rem 0 0"><a href="#/act/${encodeURIComponent(act.actid)}">${escHtml(actTitle)}</a></p>
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap" class="no-print">
            <button type="button" class="btn btn-sm" id="copy-permalink-btn">${escHtml(t("finding_copy_permalink"))}</button>
            <a class="btn btn-sm" href="#/act/${encodeURIComponent(act.actid)}">${escHtml(t("open_act"))}</a>
          </div>
        </div>

        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("finding_permalink"))}</div>
            <div class="meta-v mono" id="finding-id-val">${escHtml(finding.fid)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("finding_pairs_label"))}</div>
            <div class="meta-v mono">${escHtml(pairsText)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("finding_odd_label"))}</div>
            <div class="meta-v mono">${finding.odd.toUpperCase()} (${escHtml(finding.odd_role)})</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("col_kind"))} / ${escHtml(t("col_ctx"))}</div>
            <div class="meta-v mono">${escHtml(finding.kind)} · ${escHtml(finding.ctx)}</div>
          </div>
          <div class="meta-box" style="grid-column:1 / -1">
            <div class="meta-k">${escHtml(t("finding_theorem_label"))}</div>
            <div class="meta-v mono"><code>${escHtml(finding.theorem)}</code> (data: <code>${escHtml(finding.data_module)}</code>)</div>
          </div>
        </div>
      </div>

      <section class="section-block">
        <h2>${escHtml(t("finding_side_by_side"))}</h2>
        ${renderTriColumnComparison(finding, t, lang)}
      </section>

      <div class="section-block">${reportBlock}</div>
    </div>`;

  root.querySelector("#copy-permalink-btn").addEventListener("click", (e) => {
    copyText(window.location.href, e.currentTarget, t("copied"));
  });
}

// ---------------------------------------------------------------------------
// 6. Facts & Method View (#/method)
// ---------------------------------------------------------------------------
export function renderMethodView(root, ctx) {
  const { summary, t, lang } = ctx;
  const f = summary.funnel;
  const hl = summary.headline;
  const ka = summary.kept_apart;
  const lean = summary.lean;

  const summaryVars = {
    checked: fmtNum(f.checked, lang),
    snapshot: summary.snapshot,
    hl_missing: fmtNum(hl.missing, lang),
    hl_repealed: fmtNum(hl.repealed_live, lang),
    hl_acts: fmtNum(f.with_headline_finding, lang),
    ka_total: fmtNum(ka.total_kept_apart, lang),
    theorems: fmtNum(lean.theorems, lang),
    commit: summary.git.commit,
  };

  const citeSentence = t("method_cite_text", summaryVars);

  const precRows = summary.precision
    .map(
      (p) => `<tr>
        <td>${escHtml(t(`cls_${p.class}`) || p.class)}${p.round ? ` (round ${p.round})` : ""}</td>
        <td><span class="badge ${p.tier === "kernel" ? "badge-kernel" : "badge-heuristic"}">${p.tier === "kernel" ? "Tier A (kernel)" : "Tier B (unverified)"}</span></td>
        <td class="num">${escHtml(fmtNum(p.population_now, lang))}</td>
        <td class="num">${p.n}</td>
        <td class="num">${p.real}</td>
        <td class="num">${p.artefact}</td>
        <td class="num">${p.legit}</td>
        <td class="num">${p.cannot}</td>
        <td class="num"><strong>${p.pct.toFixed(1)}%</strong></td>
        <td class="num">${p.ci95[0].toFixed(1)}–${p.ci95[1].toFixed(1)}%</td>
        <td>${escHtml(p.status === "faults" ? "faults" : "unverified candidates")}</td>
      </tr>`
    )
    .join("");

  const corrRows = summary.corrections
    .map(
      (c) => `<tr>
        <td class="mono" style="white-space:nowrap">${escHtml(c.when)}</td>
        <td><strong>${escHtml(c.what)}</strong></td>
        <td class="mono">${escHtml(c.old)}</td>
        <td class="mono">${escHtml(c.new)}</td>
        <td>${escHtml(c.why)}</td>
      </tr>`
    )
    .join("");

  const skippedRows = summary.skipped_acts
    .map(
      (s) => `<tr>
        <td class="mono">${escHtml(s.sr)}</td>
        <td class="mono">${escHtml(s.actid)}</td>
        <td class="mono">${escHtml(s.reason)}</td>
      </tr>`
    )
    .join("");

  root.innerHTML = `
    <div class="container">
      <h1>${escHtml(t("method_title"))}</h1>

      <section class="panel">
        <h2>${escHtml(t("method_summary_title"))}</h2>
        <p class="lead" id="plain-summary-text" style="font-size:0.98rem">${escHtml(t("method_summary_text", summaryVars))}</p>
        <h3 style="margin-top:1.1rem">${escHtml(t("method_cite_title"))}</h3>
        <div class="cite-box">
          <p class="cite-text" id="cite-sentence">${escHtml(citeSentence)}</p>
          <button type="button" class="btn btn-sm btn-primary" id="copy-cite-btn">${escHtml(t("method_copy_cite"))}</button>
        </div>
      </section>

      <div id="method-pipeline-mount"></div>

      <section class="panel">
        <h2>${escHtml(t("method_provenance"))}</h2>
        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-k">Source</div>
            <div class="meta-v"><a href="https://www.fedlex.admin.ch" target="_blank" rel="noopener noreferrer">Fedlex</a> (Swiss Federal Chancellery)</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("snapshot_label"))}</div>
            <div class="meta-v mono">${escHtml(summary.snapshot)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("build_label"))}</div>
            <div class="meta-v mono">${escHtml(summary.git.commit)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("built_on"))}</div>
            <div class="meta-v mono">${escHtml(summary.git.commit_date)}</div>
          </div>
        </div>
      </section>

      <div class="explain-grid" style="margin-bottom:1.25rem">
        <section class="panel" style="margin:0">
          <h3>${escHtml(t("method_what_checked"))}</h3>
          <ul style="padding-left:1.15rem;margin:0;font-size:0.88rem">
            <li><strong>${fmtNum(f.acts_in_force, lang)}</strong> non-treaty Swiss federal acts in force (SR 1–9) on ${escHtml(summary.snapshot)}; <strong>${fmtNum(f.downloaded_3_langs, lang)}</strong> with Akoma Ntoso XML in DE, FR, and IT; <strong>${fmtNum(f.checked, lang)}</strong> checked by Lean 4 (<strong>${fmtNum(f.quarantined, lang)}</strong> quarantined, <strong>${fmtNum(f.skipped, lang)}</strong> skipped).</li>
            <li><strong>${fmtNum(lean.nodes_total, lang)}</strong> structural nodes (DE: ${fmtNum(lean.nodes.de, lang)}, FR: ${fmtNum(lean.nodes.fr, lang)}, IT: ${fmtNum(lean.nodes.it, lang)}).</li>
            <li><strong>${fmtNum(summary.links.total, lang)}</strong> tagged footnote links to SR acts (reported as counts, not errors: ${fmtNum(summary.links["0"], lang)} missing from index, ${fmtNum(summary.links["1"], lang)} repealed, ${fmtNum(summary.links["2"], lang)} in force outside corpus, ${fmtNum(summary.links["3"], lang)} in corpus).</li>
          </ul>
        </section>

        <section class="panel" style="margin:0">
          <h3>${escHtml(t("method_what_proved"))}</h3>
          <ul style="padding-left:1.15rem;margin:0;font-size:0.88rem">
            <li><strong>${fmtNum(lean.theorems, lang)}</strong> theorems proved by <code>decide +kernel</code> (core Lean 4 only; no <code>sorry</code>, no <code>native_decide</code>, no custom axioms; at most <code>propext</code>, <code>Classical.choice</code>, <code>Quot.sound</code>).</li>
            <li>For each act, the exact list per ordered pair of missing eIds and empty-stub-vs-live-text mismatches, tagged by context.</li>
            <li>Hand-written correctness lemmas (<code>ChLaw/Correct.lean</code>: <code>cross_spec</code>, <code>linkReport_eq_spec</code>) prove that the comparison returns the exact key-ordered set difference.</li>
            <li>A mutation test flipping one <code>live</code> flag causes the Lean build to fail.</li>
          </ul>
        </section>

        <section class="panel" style="margin:0">
          <h3>${escHtml(t("method_what_not_proved"))}</h3>
          <ul style="padding-left:1.15rem;margin:0;font-size:0.88rem">
            <li><strong>Legal meaning:</strong> a structural difference says nothing about legal effect, intent, or which language is authoritative.</li>
            <li><strong>Fedlex data &amp; parser:</strong> the kernel checks the parsed data; the XML parser and generator rules are tested by golden tests and council sampling, not proved by Lean.</li>
            <li><strong>Parent links &amp; key encoding at corpus scale:</strong> checked by Python scripts and generator (kernel-checked on test fixtures).</li>
            <li><strong>Tier B heuristics:</strong> figures and plain-text references are Python pattern matches, never proved by Lean.</li>
          </ul>
        </section>
      </div>

      <section class="panel">
        <h2>${escHtml(t("method_precision"))}</h2>
        <div class="callout callout-warn">
          <strong>Important:</strong> ${escHtml(t("precision_council_note"))} Models, not lawyers. In an earlier council round, two seats voted "real" on four items that the third seat rightly flagged as parser artefacts — the majority can be wrong, so treat precision figures as model-judged estimates.
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Class</th><th>Tier</th><th class="num">Pop.</th><th class="num">n</th>
                <th class="num">Genuine</th><th class="num">Artefact</th><th class="num">Legit</th><th class="num">Cannot tell</th>
                <th class="num">Precision</th><th class="num">95% Wilson CI</th><th>Published as</th>
              </tr>
            </thead>
            <tbody>${precRows}</tbody>
          </table>
        </div>
      </section>

      <section class="panel">
        <h2>${escHtml(t("method_caveats"))}</h2>
        <ul style="padding-left:1.2rem;margin:0;font-size:0.9rem">
          <li><strong>Snapshot only:</strong> reflects Fedlex consolidations applicable on ${escHtml(summary.snapshot)} with XML in all three languages. No historical versions.</li>
          <li><strong>Federal scope:</strong> federal acts in SR 1–9 only (international treaties SR 0.* excluded). The four multilingual cantons are documented separately in the Cantonal layer section below and never share a total or chart with federal figures.</li>
          <li><strong>Kept-apart differences:</strong> non-body contexts (preamble, transitional/final, amending, annex), Fedlex-generated identifiers (<code>bull_uN</code>, <code>lbl_tab</code>, label-text eIds), and the ${fmtNum(summary.kept_apart.dup_conflict.acts, lang)} acts with conflicting duplicate eIds are never included in headline counts; their precision has not been measured.</li>
          <li><strong>Tier B unverified candidates:</strong> number-word normalisation for figures and the council resolution policy for plain-text references are not yet implemented; both classes have low measured precision and are never mixed into headline totals.</li>
          <li><strong>No human legal review:</strong> neither the full findings list nor the worked examples have been reviewed by a lawyer or Federal Chancellery linguist.</li>
          <li><strong>Best-effort anchors:</strong> Fedlex act URLs are exact; <code>#…</code> provision anchors are best effort.</li>
        </ul>
      </section>

      <div id="method-canton-mount"></div>

      <section class="panel">
        <h2>${escHtml(t("method_corrections"))}</h2>
        <p class="muted" style="font-size:0.86rem">Every number that changed after first measurement during the build (from <code>CORRECTIONS.md</code>).</p>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>When (CET)</th><th>What</th><th>Old</th><th>New</th><th>Why</th></tr></thead>
            <tbody>${corrRows}</tbody>
          </table>
        </div>
      </section>

      <details class="panel-details">
        <summary>${escHtml(t("method_skipped", { n: summary.skipped_acts.length }))}</summary>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>SR</th><th>Act ID</th><th>Reason</th></tr></thead>
            <tbody>${skippedRows}</tbody>
          </table>
        </div>
      </details>
    </div>`;

  root.querySelector("#copy-cite-btn").addEventListener("click", (e) => {
    copyText(citeSentence, e.currentTarget, t("copied"));
  });

  // How the data is ingested and processed, with the numbers of each stage (data/pipeline.json)
  const pipelineMount = root.querySelector("#method-pipeline-mount");
  if (pipelineMount && ctx.loadPipeline) {
    Promise.all([import("./pipeline.js"), ctx.loadPipeline()])
      .then(([mod, data]) => {
        if (document.body.contains(pipelineMount)) mod.renderPipeline(pipelineMount, data, lang);
      })
      .catch(() => {});
  }

  // Lazily populate the separate Cantonal layer section on #/method
  const cantonMount = root.querySelector("#method-canton-mount");
  if (cantonMount && ctx.loadCantonSummary) {
    Promise.all([import("./cantons.js"), ctx.loadCantonSummary()])
      .then(([mod, cs]) => {
        if (document.body.contains(cantonMount)) {
          mod.renderMethodCantonSection(cantonMount, cs, t, lang);
        }
      })
      .catch(() => {});
  }
}

// ---------------------------------------------------------------------------
// 7. Downloads View (#/method?view=downloads)
// ---------------------------------------------------------------------------
export function renderDownloadsView(root, ctx) {
  const { summary, t, lang } = ctx;
  const tbPrec = getTierBPrecision(summary);
  const kernelFiles = summary.downloads.filter((d) => d.tier !== "heuristic");
  const heurFiles = summary.downloads.filter((d) => d.tier === "heuristic");

  function renderTable(files) {
    return `<div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>${escHtml(t("dl_col_file"))}</th>
            <th>${escHtml(t("dl_col_tier"))}</th>
            <th class="num">${escHtml(t("dl_col_size"))}</th>
            <th>${escHtml(t("dl_col_desc"))}</th>
          </tr>
        </thead>
        <tbody>
          ${files
            .map(
              (d) => `<tr>
                <td class="mono"><a href="./data/downloads/${encodeURIComponent(d.name)}" download="${escHtml(d.name)}">${escHtml(d.name)}</a></td>
                <td><span class="badge ${d.tier === "heuristic" ? "badge-heuristic" : d.tier === "kernel" ? "badge-kernel" : "badge-muted"}">${escHtml(d.tier)}</span></td>
                <td class="num mono">${escHtml(fmtBytes(d.bytes))}</td>
                <td>${escHtml(t(d.desc_key, tbPrec))}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;
  }

  root.innerHTML = `
    <div class="container">
      <h1>${escHtml(t("downloads_title"))}</h1>
      <a class="btn" download href="./data/downloads/corrections.csv">${escHtml(t("nav_review"))} · CSV ↓</a>
      <a class="btn" download href="./data/federal-review.json">JSON ↓</a>
      <p class="muted">${escHtml(t("downloads_sub", { snapshot: summary.snapshot }))}</p>

      <section class="panel">
        <h2>${escHtml(t("tier_kernel"))} &amp; Metadata</h2>
        ${renderTable(kernelFiles)}
      </section>

      <section class="panel" style="border-left:4px solid var(--cb-amber)">
        <h2>${escHtml(t("tier_heuristic"))}</h2>
        <div class="callout callout-warn">${escHtml(t("act_tierb_warn", tbPrec))}</div>
        ${renderTable(heurFiles)}
      </section>
    </div>`;
}

// ---------------------------------------------------------------------------
// 8. Authorities Index View (#/findings?view=offices)
// ---------------------------------------------------------------------------
const UI_LANGS = ["de", "fr", "it", "en"];

function formatLangList(codes, uiLang) {
  return (codes || [])
    .map((c) => (LANG_NAMES[c] && LANG_NAMES[c][uiLang]) || c.toUpperCase())
    .join(", ");
}

function getCanonicalAuthorityUrl(authId, langCode) {
  const base = window.location.href.split("#")[0];
  const hash = langCode
    ? `#/authority/${encodeURIComponent(authId)}?lang=${encodeURIComponent(langCode)}`
    : `#/authority/${encodeURIComponent(authId)}`;
  return base + hash;
}

function renderOfficialNotice(summary, config, t) {
  const reportHtml = config && config.contact_url
    ? ` ${escHtml(t("auth_notice_report_prefix"))} <a href="${escHtml(config.contact_url)}" target="_blank" rel="noopener noreferrer">${escHtml(t("auth_notice_report_link"))} ↗</a>.`
    : "";
  return `
    <section class="panel auth-notice" aria-label="${escHtml(t("auth_notice_title"))}">
      <h2 class="auth-notice-title">${escHtml(t("auth_notice_title"))}</h2>
      <p class="auth-notice-body">${escHtml(t("auth_notice_body", { snapshot: summary.snapshot }))}${reportHtml}</p>
    </section>`;
}

function renderReportingStatus(reports, authId, t) {
  const entries = (reports && Array.isArray(reports[authId]) && reports[authId]) || [];
  if (!entries.length) {
    return `<div class="auth-report-status"><span class="meta-k">${escHtml(t("auth_reporting_label"))}:</span> <span class="muted">${escHtml(t("auth_reporting_none"))}</span></div>`;
  }
  const items = entries
    .map((e) => `<li><span class="mono">${escHtml(e.date)}</span> — ${escHtml(e.note)}</li>`)
    .join("");
  return `<div class="auth-report-status"><span class="meta-k">${escHtml(t("auth_reporting_label"))}:</span><ul class="auth-report-list">${items}</ul></div>`;
}

function renderFindingRowHtml(act, f, t, lang) {
  const isRep = f.cls === "repealed_live";
  const badgeCls = isRep ? "badge-repealed" : "badge-missing";
  const statusText = isRep
    ? t("auth_status_repealed", {
        stub: formatLangList(f.stub_langs, lang),
        live: formatLangList(f.live_langs, lang),
      })
    : t("auth_status_missing", {
        present: formatLangList(f.present_langs, lang),
        absent: formatLangList(f.absent_langs, lang),
      });

  const fedlexLinks = LANGS.map(
    (l) =>
      `<a href="${escHtml(f.fedlex_links[l])}" target="_blank" rel="noopener noreferrer">${l.toUpperCase()} ↗</a>`
  ).join(" · ");

  return `
    <div class="auth-finding-row">
      <div class="auth-finding-head">
        <div class="auth-finding-id">
          <span class="badge ${badgeCls}">${escHtml(f.cls)}</span>
          <strong class="mono">${escHtml(f.eid)}</strong>
          ${f.des ? `<span class="muted">(${escHtml(f.des)})</span>` : ""}
          <span class="faint">${escHtml(f.kind)}</span>
        </div>
        <div class="auth-finding-links">
          <a href="#/finding/${encodeURIComponent(f.fid)}">${escHtml(t("auth_permalink"))}</a>
          <span class="faint">·</span>
          <span>Fedlex: ${fedlexLinks} <span class="faint">(${escHtml(t("anchor_best_effort"))})</span></span>
        </div>
      </div>
      <div class="auth-finding-status">${escHtml(statusText)}</div>
      <details class="auth-excerpt-details" data-actid="${escHtml(act.actid)}" data-fid="${escHtml(f.fid)}">
        <summary>${escHtml(t("auth_show_excerpt"))}</summary>
        <div class="auth-excerpt-mount"><p class="muted" style="margin:0.5rem 0 0">${escHtml(t("auth_loading_excerpt"))}</p></div>
      </details>
    </div>`;
}

function wireLazyExcerpts(container, ctx) {
  const { loadAct, t, lang } = ctx;
  const actCache = new Map();

  async function hydrateDetails(det) {
    if (det.dataset.loaded === "1") return;
    const actid = det.dataset.actid;
    const fid = det.dataset.fid;
    const mount = det.querySelector(".auth-excerpt-mount");
    if (!actid || !fid || !mount) return;
    det.dataset.loaded = "loading";
    try {
      let actData = actCache.get(actid);
      if (!actData) {
        actData = await loadAct(actid);
        actCache.set(actid, actData);
      }
      const fullFinding = (actData.headline || []).find((x) => x.fid === fid);
      if (!document.body.contains(mount)) return;
      if (fullFinding) {
        mount.innerHTML = renderTriColumnComparison(fullFinding, t, lang);
      } else {
        mount.innerHTML = `<p class="muted">${escHtml(t("not_found_body"))}</p>`;
      }
      det.dataset.loaded = "1";
    } catch (err) {
      det.dataset.loaded = "";
      if (document.body.contains(mount)) {
        mount.innerHTML = `<p class="muted">${escHtml(err.message)}</p>`;
      }
    }
  }

  container.querySelectorAll(".auth-excerpt-details").forEach((det) => {
    det.addEventListener("toggle", () => {
      if (det.open) hydrateDetails(det);
    });
  });

  return hydrateDetails;
}

export async function renderAuthoritiesView(root, ctx, params) {
  const { summary, t, lang, navigate, loadAuthoritiesIndex } = ctx;
  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let data;
  try {
    data = await loadAuthoritiesIndex();
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p class="muted">${escHtml(err.message)}</p></div>`;
    return;
  }

  const filterMode = params.only || "all";
  const sortCol = params.sort || "hl_unique";
  const sortDir = params.dir || (sortCol === "name" ? "asc" : "desc");
  const initialQ = params.q || "";

  const c = data.counts;
  const allRows = [
    ...(data.institutions || []),
    {
      ...data.unassigned,
      id: "none",
      is_unassigned: true,
    },
  ];

  root.innerHTML = `
    <div class="container">
      <h1>${escHtml(t("auth_index_title"))}</h1>
      <p class="muted">${escHtml(t("auth_index_sub"))}</p>
      <p class="faint" style="font-size:0.84rem;margin-top:-0.35rem">${escHtml(
        t("auth_coverage_line", {
          with_inst: fmtNum(c.acts_with_institution, lang),
          inst_count: fmtNum(c.institutions_with_acts, lang),
          without_inst: fmtNum(c.acts_without_institution, lang),
          total: fmtNum(c.acts_checked, lang),
          query_date: data.query_date,
        })
      )}</p>

      <section class="panel auth-chanc-banner">
        <div>
          <h2 style="margin:0 0 0.25rem;font-size:1.05rem">${escHtml(t("auth_chanc_banner_title"))}</h2>
          <p class="muted" style="margin:0;font-size:0.88rem">${escHtml(
            t("auth_chanc_banner_sub", {
              provs: fmtNum(c.hl_unique, lang),
              acts: fmtNum(c.acts_with_headline, lang),
            })
          )}</p>
        </div>
        <a class="btn btn-primary" href="#/authority/federal-chancellery-publication">${escHtml(t("auth_chanc_banner_cta"))}</a>
      </section>

      <div class="filters-bar">
        <div class="filter-field" style="flex:1;min-width:14rem">
          <label for="auth-q">${escHtml(t("auth_col_office"))}</label>
          <input id="auth-q" type="search" value="${escHtml(initialQ)}" placeholder="${escHtml(t("auth_search_placeholder"))}">
        </div>
        <div class="filter-field">
          <label for="auth-only">${escHtml(t("flt_class"))}</label>
          <select id="auth-only">
            <option value="all" ${filterMode === "all" ? "selected" : ""}>${escHtml(t("auth_filter_all"))}</option>
            <option value="headline" ${filterMode === "headline" ? "selected" : ""}>${escHtml(t("auth_filter_hl"))}</option>
            <option value="deprecated" ${filterMode === "deprecated" ? "selected" : ""}>${escHtml(t("auth_filter_dep"))}</option>
          </select>
        </div>
        <button type="button" class="btn btn-sm btn-primary" id="auth-csv">${escHtml(t("download_csv"))}</button>
      </div>

      <p class="faint" id="auth-shown" style="font-size:0.82rem;margin-top:0.25rem"></p>
      <div id="auth-table-mount"></div>
      <div id="auth-cantons-mount"></div>
    </div>`;

  const qInput = root.querySelector("#auth-q");
  const onlySel = root.querySelector("#auth-only");
  const shownEl = root.querySelector("#auth-shown");
  const mount = root.querySelector("#auth-table-mount");
  const csvBtn = root.querySelector("#auth-csv");

  let curSort = sortCol;
  let curDir = sortDir;
  let curFilter = filterMode;
  let curQ = initialQ;
  let lastFiltered = [];

  function rowDisplayName(row) {
    return row.is_unassigned ? t("auth_none_name") : authorityName(row, lang);
  }

  function renderTable() {
    const qFold = foldText(curQ);
    let rows = allRows.slice();
    if (curFilter === "headline") {
      rows = rows.filter((r) => r.hl_unique > 0);
    } else if (curFilter === "deprecated") {
      rows = rows.filter((r) => !r.is_unassigned && (r.deprecated || r.end_date));
    }

    if (qFold) {
      const tokens = qFold.split(/\s+/).filter(Boolean);
      rows = rows.filter((r) => {
        if (r.is_unassigned) {
          const hay = foldText(`${t("auth_none_name")} none unassigned`);
          return tokens.every((tok) => hay.includes(tok));
        }
        const hay = foldText(
          [
            r.id,
            ...Object.values(r.labels || {}),
            ...Object.values(r.alt_labels || {}),
            ...(r.broader || []).flatMap((b) => [
              ...Object.values(b.labels || {}),
              ...Object.values(b.alt_labels || {}),
            ]),
          ].join(" ")
        );
        return tokens.every((tok) => hay.includes(tok));
      });
    }

    const mult = curDir === "desc" ? -1 : 1;
    rows.sort((a, b) => {
      let d = 0;
      if (curSort === "name") {
        const na = foldText(rowDisplayName(a));
        const nb = foldText(rowDisplayName(b));
        d = na < nb ? -1 : na > nb ? 1 : 0;
      } else if (curSort === "acts_checked") {
        d = a.acts_checked - b.acts_checked;
      } else if (curSort === "acts_with_headline") {
        d = a.acts_with_headline - b.acts_with_headline;
      } else if (curSort === "hl_unique") {
        d = a.hl_unique - b.hl_unique;
      } else if (curSort === "hl_missing_unique") {
        d = a.hl_missing_unique - b.hl_missing_unique;
      } else if (curSort === "hl_repealed_unique") {
        d = a.hl_repealed_unique - b.hl_repealed_unique;
      }
      if (d !== 0) return d * mult;
      return (
        b.hl_unique - a.hl_unique ||
        b.acts_with_headline - a.acts_with_headline ||
        b.acts_checked - a.acts_checked ||
        (a.id < b.id ? -1 : 1)
      );
    });

    lastFiltered = rows;
    shownEl.textContent = t("showing_rows", {
      shown: fmtNum(rows.length, lang),
      total: fmtNum(allRows.length, lang),
    });

    function thBtn(col, label, isNum) {
      const arr = curSort === col ? (curDir === "asc" ? " ▲" : " ▼") : "";
      return `<th class="${isNum ? "num" : ""}"><button type="button" class="th-sort-btn" data-sort="${col}">${escHtml(label)}${arr}</button></th>`;
    }

    const tbody = rows
      .map((r) => {
        const nm = rowDisplayName(r);
        const abbr = r.is_unassigned ? "" : authorityAbbr(r, lang);
        const parentAbbr =
          !r.is_unassigned && r.broader && r.broader.length
            ? authorityAbbr(r.broader[0], lang)
            : "";
        const isFormer = !r.is_unassigned && (r.deprecated || r.end_date);
        const rowCls = r.is_unassigned ? "auth-row-unassigned" : "";
        return `<tr class="${rowCls}">
          <td>
            <a href="#/authority/${encodeURIComponent(r.id)}" style="font-weight:600;color:var(--ink);text-decoration:none">${escHtml(nm)}</a>
            ${abbr ? ` <span class="mono faint" style="font-size:0.8rem">(${escHtml(abbr)})</span>` : ""}
            ${parentAbbr ? ` <span class="faint" style="font-size:0.78rem">· ${escHtml(parentAbbr)}</span>` : ""}
            ${isFormer ? ` <span class="badge badge-muted">${escHtml(t("auth_former_badge"))}</span>` : ""}
          </td>
          <td class="num">${escHtml(fmtNum(r.acts_checked, lang))}</td>
          <td class="num">${r.acts_with_headline ? `<strong>${escHtml(fmtNum(r.acts_with_headline, lang))}</strong>` : "0"}</td>
          <td class="num">${r.hl_unique ? `<strong style="color:var(--cb-vermilion)">${escHtml(fmtNum(r.hl_unique, lang))}</strong>` : "0"}</td>
          <td class="num">${r.hl_missing_unique ? escHtml(fmtNum(r.hl_missing_unique, lang)) : "0"}</td>
          <td class="num">${r.hl_repealed_unique ? `<strong style="color:var(--diff-stub-border)">${escHtml(fmtNum(r.hl_repealed_unique, lang))}</strong>` : "0"}</td>
        </tr>`;
      })
      .join("");

    mount.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              ${thBtn("name", t("auth_col_office"), false)}
              ${thBtn("acts_checked", t("auth_col_acts"), true)}
              ${thBtn("acts_with_headline", t("auth_col_acts_hl"), true)}
              ${thBtn("hl_unique", t("auth_col_provs"), true)}
              ${thBtn("hl_missing_unique", t("auth_col_missing"), true)}
              ${thBtn("hl_repealed_unique", t("auth_col_repealed"), true)}
            </tr>
          </thead>
          <tbody>${tbody || `<tr><td colspan="6" class="muted">${escHtml(t("search_empty"))}</td></tr>`}</tbody>
        </table>
      </div>`;

    mount.querySelectorAll(".th-sort-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const col = btn.dataset.sort;
        if (curSort === col) {
          curDir = curDir === "asc" ? "desc" : "asc";
        } else {
          curSort = col;
          curDir = col === "name" ? "asc" : "desc";
        }
        renderTable();
      });
    });
  }

  qInput.addEventListener("input", () => {
    curQ = qInput.value;
    renderTable();
  });
  onlySel.addEventListener("change", () => {
    curFilter = onlySel.value;
    renderTable();
  });

  csvBtn.addEventListener("click", () => {
    const hdr = [
      "authority_id",
      "name_de",
      "name_fr",
      "name_it",
      "name_en",
      "abbr_de",
      "deprecated",
      "end_date",
      "acts_checked",
      "acts_with_headline",
      "provisions_affected",
      "missing_provisions",
      "repealed_live_provisions",
      "headline_pairs",
      "kept_apart_pairs",
      "vocabulary_uri",
    ];
    const out = lastFiltered.map((r) => [
      r.id,
      r.is_unassigned ? t("auth_none_name") : (r.labels && r.labels.de) || "",
      r.is_unassigned ? "" : (r.labels && r.labels.fr) || "",
      r.is_unassigned ? "" : (r.labels && r.labels.it) || "",
      r.is_unassigned ? "" : (r.labels && r.labels.en) || "",
      r.is_unassigned ? "" : (r.alt_labels && r.alt_labels.de) || "",
      r.deprecated ? 1 : 0,
      r.end_date || "",
      r.acts_checked,
      r.acts_with_headline,
      r.hl_unique,
      r.hl_missing_unique,
      r.hl_repealed_unique,
      r.hl_pairs,
      r.kept_apart,
      r.uri || "",
    ]);
    triggerCsvDownload(`lean-swiss-law-authorities-${summary.snapshot}.csv`, hdr, out);
  });

  renderTable();

  // Populate separate Cantons: systematic collections section (never mixed into federal totals)
  const cantonsMount = root.querySelector("#auth-cantons-mount");
  if (cantonsMount && ctx.loadCantonAuthorities && ctx.loadCantonSummary) {
    try {
      const [mod, cAuth, cSum] = await Promise.all([
        import("./cantons.js"),
        ctx.loadCantonAuthorities(),
        ctx.loadCantonSummary(),
      ]);
      if (document.body.contains(cantonsMount)) {
        mod.renderCantonAuthoritiesSection(cantonsMount, cAuth, cSum, t, lang);
      }
    } catch {}
  }
}

// ---------------------------------------------------------------------------
// 9. Authority Detail View (#/authority/<id>, #/authority/none, #/authority/federal-chancellery-publication)
// ---------------------------------------------------------------------------
async function renderChancelleryOverview(root, ctx, data, reports) {
  const { summary, config, t, lang } = ctx;
  const c = data.counts;
  const tbPrec = getTierBPrecision(summary);
  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const pageUrl = getCanonicalAuthorityUrl("federal-chancellery-publication", lang);
  const publgUrl = `https://www.fedlex.admin.ch/eli/cc/2004/745/${titleLang}`;

  const summaryText = t("auth_summary_tpl", {
    name: t("auth_chanc_title"),
    snapshot: summary.snapshot,
    acts_checked: fmtNum(c.acts_checked, lang),
    acts_hl: fmtNum(c.acts_with_headline, lang),
    provs: fmtNum(c.hl_unique, lang),
    missing: fmtNum(c.hl_missing_unique, lang),
    repealed: fmtNum(c.hl_repealed_unique, lang),
    url: pageUrl,
  });

  const langCopyBtns = UI_LANGS.map(
    (l) =>
      `<button type="button" class="btn btn-sm auth-copy-lang-btn" data-copy-lang="${l}">${l.toUpperCase()}</button>`
  ).join("");

  const groupsHtml = (data.groups || [])
    .map((g) => {
      const gName = g.is_unassigned ? t("auth_none_name") : authorityName(g, lang);
      const gAbbr = g.is_unassigned ? "" : authorityAbbr(g, lang);
      const searchTokens = foldText(
        [
          g.id,
          gName,
          ...Object.values(g.labels || {}),
          ...Object.values(g.alt_labels || {}),
          ...(g.acts || []).map((a) => `${a.sr} ${a.titles.de} ${a.titles.fr} ${a.titles.it}`),
        ].join(" ")
      );

      const actsHtml = (g.acts || [])
        .map((a) => {
          const actTitle = a.titles[titleLang] || a.titles.de;
          const actShort = a.shorts[titleLang] || a.shorts.de || "";
          const fRows = (a.findings || []).map((f) => renderFindingRowHtml(a, f, t, lang)).join("");
          return `
            <article class="auth-act-card">
              <div class="auth-act-head">
                <div>
                  <span class="mono" style="font-weight:700"><a href="#/act/${encodeURIComponent(a.actid)}">SR ${escHtml(a.sr)}</a></span>
                  ${actShort ? ` <strong>(${escHtml(actShort)})</strong>` : ""}
                  <span class="badge badge-kernel" style="margin-left:0.4rem">${escHtml(t("auth_prov_count", { n: a.hl_unique }))}</span>
                  <div class="auth-act-title">${escHtml(actTitle)}</div>
                </div>
                <div class="auth-act-meta">
                  <span class="mono faint">${escHtml(t("act_consolidation"))}: ${escHtml(a.consolidation_date)}</span>
                  <span class="auth-fedlex-row">
                    Fedlex:
                    <a href="${escHtml(a.fedlex_act_urls.de)}" target="_blank" rel="noopener noreferrer">DE ↗</a> ·
                    <a href="${escHtml(a.fedlex_act_urls.fr)}" target="_blank" rel="noopener noreferrer">FR ↗</a> ·
                    <a href="${escHtml(a.fedlex_act_urls.it)}" target="_blank" rel="noopener noreferrer">IT ↗</a>
                  </span>
                </div>
              </div>
              <div class="auth-finding-list">${fRows}</div>
            </article>`;
        })
        .join("");

      return `
        <section class="auth-group-block" data-search="${escHtml(searchTokens)}">
          <div class="auth-group-head">
            <div>
              <h3 style="margin:0">
                <a href="#/authority/${encodeURIComponent(g.id)}">${escHtml(gName)}</a>
                ${gAbbr ? ` <span class="mono faint" style="font-size:0.86rem">(${escHtml(gAbbr)})</span>` : ""}
                ${g.deprecated ? ` <span class="badge badge-muted">${escHtml(t("auth_former_badge"))}</span>` : ""}
              </h3>
            </div>
            <div class="muted" style="font-size:0.84rem">
              ${escHtml(fmtNum(g.acts_with_headline, lang))} / ${escHtml(fmtNum(g.acts_checked, lang))} acts ·
              <strong>${escHtml(fmtNum(g.hl_unique, lang))}</strong> ${escHtml(t("auth_col_provs").toLowerCase())}
            </div>
          </div>
          ${actsHtml}
        </section>`;
    })
    .join("");

  const kaReasons = Object.entries(c.kept_apart_by_reason || {})
    .map(([k, v]) => `<span class="badge badge-muted">${escHtml(k)}: ${escHtml(fmtNum(v, lang))}</span>`)
    .join(" ");

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs no-print" aria-label="Breadcrumb">
        <a href="#/findings?view=offices">${escHtml(t("auth_back_index"))}</a>
        <span>/</span>
        <span>${escHtml(t("auth_chanc_title"))}</span>
      </nav>

      <header class="panel auth-header">
        <p class="eyebrow">SR 170.512 · Fedlex</p>
        <h1>${escHtml(t("auth_chanc_title"))}</h1>
        <p class="muted" style="margin:0.25rem 0 0.75rem">${escHtml(t("auth_chanc_sub"))}</p>
        <div class="callout" style="margin-bottom:0.85rem">
          ${escHtml(t("auth_chanc_legal"))}
          <a href="${escHtml(publgUrl)}" target="_blank" rel="noopener noreferrer">${escHtml(t("auth_chanc_legal_link"))} ↗</a>
        </div>
        ${renderReportingStatus(reports, "federal-chancellery-publication", t)}
        <div class="auth-tools no-print">
          <div class="auth-copy-group">
            <span class="faint" style="font-size:0.8rem">${escHtml(t("auth_copy_lang_links"))}:</span>
            ${langCopyBtns}
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
            <button type="button" class="btn btn-sm" id="auth-copy-summary">${escHtml(t("auth_copy_summary"))}</button>
            <button type="button" class="btn btn-sm btn-primary" id="auth-csv">${escHtml(t("download_csv"))}</button>
            <button type="button" class="btn btn-sm" id="auth-print">${escHtml(t("auth_print_report"))}</button>
          </div>
        </div>
      </header>

      ${renderOfficialNotice(summary, config, t)}

      <section class="kpi-grid auth-kpi-grid">
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_acts"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.acts_checked, lang))}</div>
          <div class="kpi-sub">${escHtml(fmtNum(c.institutions_with_acts, lang))} offices + ${escHtml(fmtNum(c.acts_without_institution, lang))} unassigned</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_acts_hl"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.acts_with_headline, lang))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_provs"))}</div>
          <div class="kpi-val" style="color:var(--cb-vermilion)">${escHtml(fmtNum(c.hl_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_pairs, lang) }))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_missing"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.hl_missing_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_missing_pairs, lang) }))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_repealed"))}</div>
          <div class="kpi-val" style="color:var(--diff-stub-border)">${escHtml(fmtNum(c.hl_repealed_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_repealed_pairs, lang) }))}</div>
        </div>
      </section>

      <div class="toolbar no-print">
        <input id="chanc-filter" type="search" placeholder="${escHtml(t("auth_chanc_filter_placeholder"))}" style="min-width:16rem;max-width:26rem;flex:1">
        <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
          <a class="btn btn-sm" href="#/findings?view=candidates">${escHtml(t("findings_title"))}</a>
        </div>
      </div>

      <section class="section-block" id="chanc-groups-mount">
        ${groupsHtml}
      </section>

      <section class="section-block">
        <details class="panel-details">
          <summary>${escHtml(t("auth_ka_heading", { n: fmtNum(c.kept_apart, lang), acts: fmtNum(c.acts_checked, lang) }))}</summary>
          <p class="muted" style="font-size:0.88rem">${escHtml(t("auth_ka_explain"))}</p>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.6rem">${kaReasons}</div>
          <p style="margin:0;font-size:0.88rem"><a href="#/findings?scope=kept_apart&sr1=1">${escHtml(t("findings_title"))} →</a></p>
        </details>
      </section>

      <section class="section-block">
        <details class="panel-details">
          <summary>${escHtml(t("auth_tierb_heading"))}</summary>
          <p class="muted" style="font-size:0.88rem;margin:0">${escHtml(
            t("auth_tierb_summary", {
              figs: fmtNum(c.tierb_figures, lang),
              refs: fmtNum(c.tierb_refs_flagged, lang),
              acts: fmtNum(c.acts_checked, lang),
              ...tbPrec,
            })
          )} <a href="#/method?view=downloads">${escHtml(t("nav_downloads"))}</a></p>
        </details>
      </section>

      <footer class="print-report-footer">
        ${escHtml(
          t("auth_print_footer", {
            snapshot: summary.snapshot,
            query_date: data.query_date,
            commit: summary.git.commit,
            url: pageUrl,
          })
        )}
      </footer>
    </div>`;

  wireLazyExcerpts(root, ctx);

  root.querySelectorAll(".auth-copy-lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const l = btn.dataset.copyLang;
      copyText(getCanonicalAuthorityUrl("federal-chancellery-publication", l), btn, t("copied"));
    });
  });

  const copySumBtn = root.querySelector("#auth-copy-summary");
  copySumBtn.dataset.copyPayload = summaryText;
  copySumBtn.addEventListener("click", () => copyText(summaryText, copySumBtn, t("copied")));
  root.querySelector("#auth-print").addEventListener("click", () => window.print());

  root.querySelector("#auth-csv").addEventListener("click", () => {
    const hdr = [
      "authority_id",
      "authority_name",
      "sr",
      "actid",
      "title",
      "consolidation_date",
      "eid",
      "kind",
      "des",
      "class",
      "present_langs",
      "absent_langs",
      "stub_langs",
      "live_langs",
      "pairs",
      "finding_id",
      "fedlex_de",
      "fedlex_fr",
      "fedlex_it",
    ];
    const rows = [];
    for (const g of data.groups || []) {
      const gName = g.is_unassigned ? t("auth_none_name") : authorityName(g, lang);
      for (const a of g.acts || []) {
        const title = a.titles[titleLang] || a.titles.de;
        for (const f of a.findings || []) {
          rows.push([
            g.id,
            gName,
            a.sr,
            a.actid,
            title,
            a.consolidation_date,
            f.eid,
            f.kind,
            f.des,
            f.cls,
            (f.present_langs || []).join(";"),
            (f.absent_langs || []).join(";"),
            (f.stub_langs || []).join(";"),
            (f.live_langs || []).join(";"),
            (f.pairs || []).map((p) => `${p[0]}->${p[1]}`).join(";"),
            f.fid,
            f.fedlex_links.de || "",
            f.fedlex_links.fr || "",
            f.fedlex_links.it || "",
          ]);
        }
      }
    }
    triggerCsvDownload(`lean-swiss-law-all-headline-by-office-${summary.snapshot}.csv`, hdr, rows);
  });

  const filterInput = root.querySelector("#chanc-filter");
  if (filterInput) {
    filterInput.addEventListener("input", () => {
      const tokens = foldText(filterInput.value).split(/\s+/).filter(Boolean);
      root.querySelectorAll(".auth-group-block").forEach((sec) => {
        const hay = sec.dataset.search || "";
        sec.hidden = tokens.length > 0 && !tokens.every((tok) => hay.includes(tok));
      });
    });
  }
}

export async function renderAuthorityView(root, ctx, authId, _params) {
  const { summary, config, t, lang, loadAuthority, loadReports } = ctx;
  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let data;
  let reports = {};
  try {
    [data, reports] = await Promise.all([loadAuthority(authId), loadReports()]);
  } catch {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/findings?view=offices">${escHtml(t("auth_back_index"))}</a></div>`;
    return;
  }

  if (data.is_chancellery_overview) {
    await renderChancelleryOverview(root, ctx, data, reports);
    return;
  }

  const inst = data.institution;
  const c = data.counts;
  const tbPrec = getTierBPrecision(summary);
  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const displayName = data.is_unassigned ? t("auth_none_name") : authorityName(inst, lang);
  const displayAbbr = data.is_unassigned ? "" : authorityAbbr(inst, lang);
  const pageUrl = getCanonicalAuthorityUrl(data.id, lang);

  // Other language names (shown small under main title)
  const otherLangItems = [];
  if (inst && inst.labels) {
    for (const l of ["de", "fr", "it", "en", "rm"]) {
      const lbl = inst.labels[l];
      if (!lbl) continue;
      if (l === lang && lbl === displayName) continue;
      const ab = (inst.alt_labels && inst.alt_labels[l]) || "";
      otherLangItems.push(
        `<span class="auth-other-lang"><strong class="mono">${l.toUpperCase()}:</strong> <span lang="${l}">${escHtml(lbl)}</span>${ab ? ` (${escHtml(ab)})` : ""}</span>`
      );
    }
  }

  const isFormer =
    inst && (inst.deprecated || Boolean(inst.end_date) || (inst.history_notes && inst.history_notes.length > 0));

  // Extra vocabulary metadata (only what exists in Fedlex)
  const metaRows = [];
  if (inst) {
    if (inst.uri) {
      metaRows.push(
        `<div><span class="meta-k">${escHtml(t("auth_vocab_link"))}:</span> <a href="${escHtml(inst.uri)}" target="_blank" rel="noopener noreferrer" class="mono">${escHtml(inst.uri)} ↗</a></div>`
      );
    }
    if (inst.broader && inst.broader.length) {
      const bStr = inst.broader
        .map((b) => {
          const bName = authorityName(b, lang);
          const bAbbr = authorityAbbr(b, lang);
          const txt = `${bName}${bAbbr ? ` (${bAbbr})` : ""}`;
          return b.has_page
            ? `<a href="#/authority/${encodeURIComponent(b.id)}">${escHtml(txt)}</a>`
            : `<a href="${escHtml(b.uri)}" target="_blank" rel="noopener noreferrer">${escHtml(txt)} ↗</a>`;
        })
        .join(", ");
      metaRows.push(`<div><span class="meta-k">${escHtml(t("auth_parent_label"))}:</span> ${bStr}</div>`);
    }
    if (inst.start_date || inst.end_date) {
      const parts = [];
      if (inst.start_date) parts.push(t("auth_valid_from", { date: inst.start_date }));
      if (inst.end_date) parts.push(t("auth_valid_until", { date: inst.end_date }));
      metaRows.push(`<div><span class="meta-k">${escHtml(t("auth_validity_label"))}:</span> <span class="mono">${escHtml(parts.join(" · "))}</span></div>`);
    }
    if (inst.replaces && inst.replaces.length) {
      const rStr = inst.replaces
        .map((r) => {
          const rName = authorityName(r, lang);
          return r.has_page
            ? `<a href="#/authority/${encodeURIComponent(r.id)}">${escHtml(rName)}</a>`
            : `<a href="${escHtml(r.uri)}" target="_blank" rel="noopener noreferrer">${escHtml(rName)} ↗</a>`;
        })
        .join(", ");
      metaRows.push(`<div><span class="meta-k">${escHtml(t("auth_replaces_label"))}:</span> ${rStr}</div>`);
    }
    if (inst.replaced_by && inst.replaced_by.length) {
      const rStr = inst.replaced_by
        .map((r) => {
          const rName = authorityName(r, lang);
          return r.has_page
            ? `<a href="#/authority/${encodeURIComponent(r.id)}">${escHtml(rName)}</a>`
            : `<a href="${escHtml(r.uri)}" target="_blank" rel="noopener noreferrer">${escHtml(rName)} ↗</a>`;
        })
        .join(", ");
      metaRows.push(`<div><span class="meta-k">${escHtml(t("auth_replaced_by_label"))}:</span> ${rStr}</div>`);
    }
    if (inst.history_notes && inst.history_notes.length) {
      metaRows.push(
        `<div><span class="meta-k">${escHtml(t("auth_history_label"))}:</span> <span class="muted">${escHtml(inst.history_notes.join(" · "))}</span></div>`
      );
    }
  }

  const summaryText = t("auth_summary_tpl", {
    name: displayName + (displayAbbr ? ` (${displayAbbr})` : ""),
    snapshot: summary.snapshot,
    acts_checked: fmtNum(c.acts_checked, lang),
    acts_hl: fmtNum(c.acts_with_headline, lang),
    provs: fmtNum(c.hl_unique, lang),
    missing: fmtNum(c.hl_missing_unique, lang),
    repealed: fmtNum(c.hl_repealed_unique, lang),
    url: pageUrl,
  });

  const langCopyBtns = UI_LANGS.map(
    (l) =>
      `<button type="button" class="btn btn-sm auth-copy-lang-btn" data-copy-lang="${l}">${l.toUpperCase()}</button>`
  ).join("");

  // Findings grouped by act (most affected first)
  const actsWithHtml = (data.acts_with_findings || [])
    .map((a) => {
      const actTitle = a.titles[titleLang] || a.titles.de;
      const actShort = a.shorts[titleLang] || a.shorts.de || "";
      const otherAuthHtml =
        a.other_authorities && a.other_authorities.length
          ? `<div class="faint" style="font-size:0.8rem;margin-top:0.2rem">${escHtml(t("auth_other_offices"))}: ${a.other_authorities
              .map((oa) => `<a href="#/authority/${encodeURIComponent(oa.id)}">${escHtml(authorityName(oa, lang))}</a>`)
              .join(", ")}</div>`
          : "";
      const fRows = (a.findings || []).map((f) => renderFindingRowHtml(a, f, t, lang)).join("");

      return `
        <article class="auth-act-card">
          <div class="auth-act-head">
            <div>
              <span class="mono" style="font-weight:700"><a href="#/act/${encodeURIComponent(a.actid)}">SR ${escHtml(a.sr)}</a></span>
              ${actShort ? ` <strong>(${escHtml(actShort)})</strong>` : ""}
              <span class="badge badge-kernel" style="margin-left:0.4rem">${escHtml(t("auth_prov_count", { n: a.hl_unique }))}</span>
              <div class="auth-act-title">${escHtml(actTitle)}</div>
              ${otherAuthHtml}
            </div>
            <div class="auth-act-meta">
              <span class="mono faint">${escHtml(t("act_consolidation"))}: ${escHtml(a.consolidation_date)}</span>
              <span class="auth-fedlex-row">
                Fedlex:
                <a href="${escHtml(a.fedlex_act_urls.de)}" target="_blank" rel="noopener noreferrer">DE ↗</a> ·
                <a href="${escHtml(a.fedlex_act_urls.fr)}" target="_blank" rel="noopener noreferrer">FR ↗</a> ·
                <a href="${escHtml(a.fedlex_act_urls.it)}" target="_blank" rel="noopener noreferrer">IT ↗</a>
              </span>
            </div>
          </div>
          <div class="auth-finding-list">${fRows}</div>
        </article>`;
    })
    .join("");

  // Acts without findings (compact list at the end)
  const cleanActs = data.acts_without_findings || [];
  const cleanActsRows = cleanActs
    .map((a) => {
      const actTitle = a.titles[titleLang] || a.titles.de;
      const actShort = a.shorts[titleLang] || a.shorts.de || "";
      return `<tr>
        <td class="mono"><a href="#/act/${encodeURIComponent(a.actid)}">${escHtml(a.sr)}</a></td>
        <td><strong>${escHtml(actShort)}</strong></td>
        <td><a href="#/act/${encodeURIComponent(a.actid)}" style="color:var(--ink);text-decoration:none">${escHtml(actTitle)}</a>${a.dup_conflict ? ` <span class="badge badge-muted">dup_conflict</span>` : ""}</td>
        <td class="mono">${escHtml(a.consolidation_date)}</td>
        <td class="mono" style="white-space:nowrap">
          <a href="${escHtml(a.fedlex_act_urls.de)}" target="_blank" rel="noopener noreferrer">DE</a> ·
          <a href="${escHtml(a.fedlex_act_urls.fr)}" target="_blank" rel="noopener noreferrer">FR</a> ·
          <a href="${escHtml(a.fedlex_act_urls.it)}" target="_blank" rel="noopener noreferrer">IT</a>
        </td>
      </tr>`;
    })
    .join("");

  // Kept-apart collapsed section
  const kaActs = data.kept_apart_acts || [];
  const kaReasonPills = Object.entries(c.kept_apart_by_reason || {})
    .map(([k, v]) => `<span class="badge badge-muted">${escHtml(k)}: ${escHtml(fmtNum(v, lang))}</span>`)
    .join(" ");
  const kaActsRows = kaActs
    .map((a) => {
      const actTitle = a.titles[titleLang] || a.titles.de;
      const reasons = Object.entries(a.by_reason || {})
        .map(([k, v]) => `${k}: ${v}`)
        .join(", ");
      return `<tr>
        <td class="mono"><a href="#/act/${encodeURIComponent(a.actid)}">${escHtml(a.sr)}</a></td>
        <td><a href="#/act/${encodeURIComponent(a.actid)}" style="color:var(--ink);text-decoration:none">${escHtml(actTitle)}</a></td>
        <td class="num">${escHtml(fmtNum(a.total, lang))}</td>
        <td class="mono" style="font-size:0.78rem">${escHtml(reasons)}</td>
      </tr>`;
    })
    .join("");

  // Tier B collapsed notice (links to act pages, never raw Tier B rows)
  const tbActs = data.tierb_acts || [];
  const tbActLinks = tbActs
    .map((a) => {
      const actShort = a.shorts[titleLang] || a.shorts.de || "";
      return `<a class="pill" href="#/act/${encodeURIComponent(a.actid)}">SR ${escHtml(a.sr)}${actShort ? ` (${escHtml(actShort)})` : ""} · ${a.tierb_figures}/${a.tierb_refs_flagged}</a>`;
    })
    .join("");

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs no-print" aria-label="Breadcrumb">
        <a href="#/findings?view=offices">${escHtml(t("auth_back_index"))}</a>
        <span>/</span>
        <span>${escHtml(displayName)}</span>
      </nav>

      <header class="panel auth-header">
        <div class="auth-title-row">
          <div>
            <h1>${escHtml(displayName)}${displayAbbr ? ` <span class="mono faint auth-abbr-title">(${escHtml(displayAbbr)})</span>` : ""}</h1>
            ${data.is_unassigned ? `<p class="muted" style="margin:0.2rem 0 0">${escHtml(t("auth_none_sub"))}</p>` : ""}
            ${otherLangItems.length ? `<div class="auth-other-langs">${otherLangItems.join(" ")}</div>` : ""}
          </div>
          ${isFormer ? `<span class="badge badge-muted">${escHtml(t("auth_former_badge"))}</span>` : ""}
        </div>

        ${isFormer ? `<div class="callout" style="margin:0.75rem 0">${escHtml(t("auth_former_note"))}</div>` : ""}

        ${metaRows.length ? `<div class="auth-vocab-meta">${metaRows.join("")}</div>` : ""}

        ${renderReportingStatus(reports, data.id, t)}

        <div class="auth-tools no-print">
          <div class="auth-copy-group">
            <span class="faint" style="font-size:0.8rem">${escHtml(t("auth_copy_lang_links"))}:</span>
            ${langCopyBtns}
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap">
            <button type="button" class="btn btn-sm" id="auth-copy-summary">${escHtml(t("auth_copy_summary"))}</button>
            <button type="button" class="btn btn-sm btn-primary" id="auth-csv">${escHtml(t("download_csv"))}</button>
            <button type="button" class="btn btn-sm" id="auth-print">${escHtml(t("auth_print_report"))}</button>
          </div>
        </div>
      </header>

      ${renderOfficialNotice(summary, config, t)}

      <section class="kpi-grid auth-kpi-grid">
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_acts"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.acts_checked, lang))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_acts_hl"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.acts_with_headline, lang))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_provs"))}</div>
          <div class="kpi-val" style="color:${c.hl_unique ? "var(--cb-vermilion)" : "var(--ink)"}">${escHtml(fmtNum(c.hl_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_pairs, lang) }))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_missing"))}</div>
          <div class="kpi-val">${escHtml(fmtNum(c.hl_missing_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_missing_pairs, lang) }))}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">${escHtml(t("auth_kpi_repealed"))}</div>
          <div class="kpi-val" style="color:${c.hl_repealed_unique ? "var(--diff-stub-border)" : "var(--ink)"}">${escHtml(fmtNum(c.hl_repealed_unique, lang))}</div>
          <div class="kpi-sub">${escHtml(t("auth_kpi_pairs_sub", { pairs: fmtNum(c.hl_repealed_pairs, lang) }))}</div>
        </div>
      </section>

      <section class="section-block">
        <div class="panel-header" style="margin-bottom:0.75rem">
          <h2 style="margin:0">${escHtml(t("auth_findings_heading"))} <span class="badge badge-kernel">${escHtml(fmtNum(c.hl_unique, lang))}</span></h2>
          ${
            c.hl_unique > 0
              ? `<div style="display:flex;gap:0.4rem;flex-wrap:wrap" class="no-print">
                   <button type="button" class="btn btn-sm" id="auth-expand-all">${escHtml(t("auth_expand_all"))}</button>
                   <button type="button" class="btn btn-sm" id="auth-collapse-all">${escHtml(t("auth_collapse_all"))}</button>
                   <a class="btn btn-sm" href="${buildHash("/findings", { view: "candidates", auth: data.id })}">${escHtml(t("findings_title"))}</a>
                 </div>`
              : ""
          }
        </div>
        ${
          actsWithHtml ||
          `<div class="panel"><p class="muted" style="margin:0">${escHtml(t("auth_findings_empty"))}</p></div>`
        }
      </section>

      <section class="section-block">
        <div class="panel">
          <h2 style="margin-top:0">${escHtml(t("auth_clean_acts_heading", { n: fmtNum(cleanActs.length, lang) }))}</h2>
          ${
            cleanActs.length
              ? `<div class="table-wrap">
                   <table class="data-table auth-compact-table">
                     <thead>
                       <tr>
                         <th>${escHtml(t("col_sr"))}</th>
                         <th>${escHtml(t("col_abbr"))}</th>
                         <th>${escHtml(t("col_title"))}</th>
                         <th>${escHtml(t("col_cons"))}</th>
                         <th>Fedlex</th>
                       </tr>
                     </thead>
                     <tbody>${cleanActsRows}</tbody>
                   </table>
                 </div>`
              : `<p class="muted" style="margin:0">${escHtml(t("auth_clean_acts_empty"))}</p>`
          }
        </div>
      </section>

      <section class="section-block">
        <details class="panel-details">
          <summary>${escHtml(t("auth_ka_heading", { n: fmtNum(c.kept_apart, lang), acts: fmtNum(kaActs.length, lang) }))}</summary>
          <p class="muted" style="font-size:0.88rem">${escHtml(t("auth_ka_explain"))}</p>
          ${
            kaActs.length
              ? `<div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.75rem">${kaReasonPills}</div>
                 <div class="table-wrap">
                   <table class="data-table">
                     <thead><tr><th>${escHtml(t("col_sr"))}</th><th>${escHtml(t("col_title"))}</th><th class="num">${escHtml(t("col_ka"))}</th><th>Breakdown</th></tr></thead>
                     <tbody>${kaActsRows}</tbody>
                   </table>
                 </div>`
              : `<p class="muted" style="margin:0">${escHtml(t("auth_ka_empty"))}</p>`
          }
        </details>
      </section>

      <section class="section-block">
        <details class="panel-details">
          <summary>${escHtml(t("auth_tierb_heading"))}</summary>
          ${
            tbActs.length
              ? `<p class="muted" style="font-size:0.88rem">${escHtml(
                  t("auth_tierb_summary", {
                    figs: fmtNum(c.tierb_figures, lang),
                    refs: fmtNum(c.tierb_refs_flagged, lang),
                    acts: fmtNum(tbActs.length, lang),
                    ...tbPrec,
                  })
                )}</p>
                <div class="pill-row">${tbActLinks}</div>`
              : `<p class="muted" style="margin:0">${escHtml(t("auth_tierb_none"))}</p>`
          }
        </details>
      </section>

      <footer class="print-report-footer">
        ${escHtml(
          t("auth_print_footer", {
            snapshot: summary.snapshot,
            query_date: data.query_date,
            commit: summary.git.commit,
            url: pageUrl,
          })
        )}
      </footer>
    </div>`;

  // Federal numbering findings of this authority's acts (lazy module with its own strings)
  {
    const ids = new Set(["acts_with_findings", "acts_without_findings", "kept_apart_acts", "tierb_acts"]
      .flatMap((k) => (data[k] || []).map((a) => a.actid)));
    import("./numbering.js")
      .then((m) => m.appendAuthorityNumbering(root.querySelector(".container"), ctx, ids))
      .catch(() => {});
  }

  const hydrateDetails = wireLazyExcerpts(root, ctx);

  root.querySelectorAll(".auth-copy-lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const l = btn.dataset.copyLang;
      copyText(getCanonicalAuthorityUrl(data.id, l), btn, t("copied"));
    });
  });

  const copySumBtn = root.querySelector("#auth-copy-summary");
  copySumBtn.dataset.copyPayload = summaryText;
  copySumBtn.addEventListener("click", () => copyText(summaryText, copySumBtn, t("copied")));
  root.querySelector("#auth-print").addEventListener("click", () => window.print());

  const expBtn = root.querySelector("#auth-expand-all");
  if (expBtn) {
    expBtn.addEventListener("click", () => {
      root.querySelectorAll(".auth-excerpt-details").forEach((det) => {
        det.open = true;
        hydrateDetails(det);
      });
    });
  }
  const colBtn = root.querySelector("#auth-collapse-all");
  if (colBtn) {
    colBtn.addEventListener("click", () => {
      root.querySelectorAll(".auth-excerpt-details").forEach((det) => {
        det.open = false;
      });
    });
  }

  root.querySelector("#auth-csv").addEventListener("click", () => {
    const hdr = [
      "authority_id",
      "authority_name",
      "sr",
      "actid",
      "title",
      "consolidation_date",
      "eid",
      "kind",
      "des",
      "class",
      "present_langs",
      "absent_langs",
      "stub_langs",
      "live_langs",
      "pairs",
      "finding_id",
      "fedlex_de",
      "fedlex_fr",
      "fedlex_it",
    ];
    const rows = [];
    for (const a of data.acts_with_findings || []) {
      const title = a.titles[titleLang] || a.titles.de;
      for (const f of a.findings || []) {
        rows.push([
          data.id,
          displayName,
          a.sr,
          a.actid,
          title,
          a.consolidation_date,
          f.eid,
          f.kind,
          f.des,
          f.cls,
          (f.present_langs || []).join(";"),
          (f.absent_langs || []).join(";"),
          (f.stub_langs || []).join(";"),
          (f.live_langs || []).join(";"),
          (f.pairs || []).map((p) => `${p[0]}->${p[1]}`).join(";"),
          f.fid,
          f.fedlex_links.de || "",
          f.fedlex_links.fr || "",
          f.fedlex_links.it || "",
        ]);
      }
    }
    triggerCsvDownload(`lean-swiss-law-authority-${data.id}-${summary.snapshot}.csv`, hdr, rows);
  });
}
