// Hand-written accessible SVG & Canvas charts (zero dependencies, zero external URLs).
// Every visual has an accessible text alternative and a "Show as table" toggle.

import { escHtml, squarify } from "./state.js";
import { cantonName, fmtNum, srChapterName } from "./i18n.js";

function cssVar(name, fallback) {
  if (typeof document === "undefined") return fallback;
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

function isDark() {
  if (typeof document === "undefined") return false;
  return document.documentElement.getAttribute("data-theme") === "dark";
}

function bindTableToggle(card, chartEl, tableEl, btn, t) {
  let showingTable = false;
  btn.addEventListener("click", () => {
    showingTable = !showingTable;
    chartEl.hidden = showingTable;
    tableEl.hidden = !showingTable;
    btn.textContent = showingTable ? t("show_as_chart") : t("show_as_table");
    btn.setAttribute("aria-pressed", String(showingTable));
  });
}

// ---------------------------------------------------------------------------
// 1. Pipeline Funnel Chart
// ---------------------------------------------------------------------------
export function renderFunnelChart(mount, summary, t, lang) {
  const f = summary.funnel;
  const steps = [
    { label: t("funnel_step_1"), val: f.acts_in_force, color: "var(--cb-slate)" },
    { label: t("funnel_step_2"), val: f.downloaded_3_langs, color: "var(--cb-blue)" },
    { label: t("funnel_step_3"), val: f.checked, color: "var(--cb-teal)" },
    { label: t("funnel_step_4"), val: f.with_headline_finding, color: "var(--cb-vermilion)" },
  ];
  const maxVal = Math.max(1, steps[0].val);
  const W = 680;
  const rowH = 44;
  const padL = 240;
  const padR = 115;
  const barMax = W - padL - padR;
  const H = steps.length * rowH + 18;

  const barsSvg = steps
    .map((s, i) => {
      const y = 10 + i * rowH;
      const bw = Math.max(8, Math.round((s.val / maxVal) * barMax));
      const pct = ((s.val / maxVal) * 100).toFixed(1);
      return `
        <g transform="translate(0,${y})">
          <text x="${padL - 10}" y="22" text-anchor="end" font-size="12.5" fill="var(--ink)">${escHtml(s.label)}</text>
          <rect x="${padL}" y="6" width="${barMax}" height="24" rx="3" fill="var(--surface-alt)" />
          <rect x="${padL}" y="6" width="${bw}" height="24" rx="3" fill="${s.color}" />
          <text x="${padL + bw + 8}" y="22" font-size="12.5" font-weight="700" fill="var(--ink)">${escHtml(fmtNum(s.val, lang))} (${pct}%)</text>
        </g>`;
    })
    .join("");

  const altText = steps.map((s) => `${s.label}: ${s.val}`).join("; ");
  const tableRows = steps
    .map((s) => {
      const pct = ((s.val / maxVal) * 100).toFixed(1);
      return `<tr><td>${escHtml(s.label)}</td><td class="num">${escHtml(fmtNum(s.val, lang))}</td><td class="num">${pct}%</td></tr>`;
    })
    .join("");

  mount.innerHTML = `
    <div class="chart-head">
      <div>
        <h3 class="chart-title">${escHtml(t("funnel_title"))}</h3>
        <p class="chart-sub">${escHtml(t("funnel_sub"))}</p>
      </div>
      <div class="chart-actions">
        <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
      </div>
    </div>
    <div class="chart-body js-chart">
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(altText)}">
        <desc>${escHtml(altText)}</desc>
        ${barsSvg}
      </svg>
    </div>
    <div class="table-wrap js-table" hidden>
      <table class="data-table">
        <thead><tr><th>Step</th><th class="num">Acts</th><th class="num">%</th></tr></thead>
        <tbody>${tableRows}</tbody>
      </table>
    </div>`;

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );
}

// ---------------------------------------------------------------------------
// 2. Corpus Map (1,761 acts, squarified treemap on HTML5 Canvas)
// ---------------------------------------------------------------------------
// Colour-blind-safe rate ramp (per 1,000 provisions)
function rateColor(rate, isDup, dark) {
  if (isDup) {
    return dark ? "#2f3744" : "#dde2e8";
  }
  if (rate <= 0) {
    return dark ? "#222933" : "#e7eaee";
  }
  if (rate < 2) return dark ? "#1f5a7a" : "#7ec4e6";
  if (rate < 10) return dark ? "#0072b2" : "#2b8cbe";
  if (rate < 30) return dark ? "#d99100" : "#e69f00";
  return dark ? "#e36426" : "#c44500";
}

export function renderCorpusMap(mount, mapData, summary, t, lang, onSelectAct) {
  let activeChapter = ""; // "" = all 1..9
  const rows = mapData.rows; // [actid, sr, sr1, sr2, s_de, s_fr, s_it, t_de, nodes, hl_m, hl_r, ka, dup]

  const chapterButtons = [
    `<button type="button" class="pill active" data-ch="">${escHtml(t("map_filter_all"))}</button>`,
    ...summary.chapters.map(
      (c) =>
        `<button type="button" class="pill" data-ch="${c.sr1}">SR ${c.sr1} (${c.acts_with_headline})</button>`
    ),
  ].join("");

  // Accessible fallback table: acts with >= 1 headline finding sorted by total desc
  const withHl = rows
    .filter((r) => r[9] + r[10] > 0)
    .slice()
    .sort((a, b) => b[9] + b[10] - (a[9] + a[10]) || b[8] - a[8]);

  const tableRows = withHl
    .map((r) => {
      const hl = r[9] + r[10];
      const rate = r[8] > 0 ? ((hl * 1000) / r[8]).toFixed(1) : "0.0";
      const abbr = r[4] || r[5] || r[6] || "";
      return `<tr>
        <td><a href="#/act/${encodeURIComponent(r[0])}" class="mono">${escHtml(r[1])}</a></td>
        <td>${escHtml(abbr)}</td>
        <td>${escHtml(r[7])}</td>
        <td class="num">${escHtml(fmtNum(r[8], lang))}</td>
        <td class="num">${escHtml(fmtNum(r[9], lang))}</td>
        <td class="num">${escHtml(fmtNum(r[10], lang))}</td>
        <td class="num">${rate}</td>
      </tr>`;
    })
    .join("");

  mount.innerHTML = `
    <div class="chart-head">
      <div>
        <h2 class="chart-title" style="margin-top:0">${escHtml(t("map_title"))}</h2>
        <p class="chart-sub">${escHtml(t("map_sub"))}</p>
      </div>
      <div class="chart-actions">
        <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
      </div>
    </div>
    <div class="pill-row js-ch-pills">${chapterButtons}</div>
    <div class="corpus-map-wrap js-chart">
      <canvas class="corpus-map-canvas js-canvas" height="460" aria-label="${escHtml(t("map_title"))}"></canvas>
      <div class="corpus-legend js-legend"></div>
    </div>
    <div class="table-wrap js-table" hidden>
      <table class="data-table">
        <thead>
          <tr>
            <th>${escHtml(t("col_sr"))}</th>
            <th>${escHtml(t("col_abbr"))}</th>
            <th>${escHtml(t("col_title"))}</th>
            <th class="num">${escHtml(t("col_nodes"))}</th>
            <th class="num">${escHtml(t("col_hl_m"))}</th>
            <th class="num">${escHtml(t("col_hl_r"))}</th>
            <th class="num">/ 1,000</th>
          </tr>
        </thead>
        <tbody>${tableRows}</tbody>
      </table>
    </div>`;

  const canvas = mount.querySelector(".js-canvas");
  const legendEl = mount.querySelector(".js-legend");
  let cellRects = [];
  let hovered = null;

  // Shared floating tooltip
  let tooltip = document.getElementById("corpus-map-tooltip");
  if (!tooltip) {
    tooltip = document.createElement("div");
    tooltip.id = "corpus-map-tooltip";
    tooltip.className = "map-tooltip";
    tooltip.hidden = true;
    document.body.appendChild(tooltip);
  }

  function renderLegend() {
    const dark = isDark();
    const swatches = [
      { c: rateColor(0, false, dark), label: t("map_legend_zero") },
      { c: rateColor(1, false, dark), label: ">0–2" },
      { c: rateColor(5, false, dark), label: "2–10" },
      { c: rateColor(20, false, dark), label: "10–30" },
      { c: rateColor(50, false, dark), label: "30+ " + t("map_rate_unit") },
      { c: rateColor(0, true, dark), label: t("map_legend_dup"), hatched: true },
    ];
    legendEl.innerHTML = swatches
      .map(
        (s) =>
          `<span><span class="legend-swatch" style="background:${s.c}${
            s.hatched
              ? ";background-image:repeating-linear-gradient(45deg,transparent,transparent 3px,rgba(128,128,128,.45) 3px,rgba(128,128,128,.45) 5px)"
              : ""
          }"></span>${escHtml(s.label)}</span>`
      )
      .join("");
  }

  function draw() {
    const dark = isDark();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const width = Math.max(320, Math.floor(canvas.parentElement.clientWidth || 900));
    const height = width < 600 ? 400 : 480;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;

    const ctx = canvas.getContext("2d");
    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.fillStyle = cssVar("--surface-alt", dark ? "#20262e" : "#f1f2ef");
    ctx.fillRect(0, 0, width, height);

    const filtered = activeChapter ? rows.filter((r) => r[2] === activeChapter) : rows;
    const byChap = new Map();
    for (const r of filtered) {
      const ch = r[2];
      if (!byChap.has(ch)) byChap.set(ch, []);
      byChap.get(ch).push(r);
    }

    const chapItems = [];
    for (const [ch, list] of byChap.entries()) {
      const val = list.reduce((s, r) => s + Math.max(1, r[8]), 0);
      chapItems.push({ ch, list, value: val });
    }

    const pad = 4;
    const chapRects = squarify(chapItems, pad, pad, width - pad * 2, height - pad * 2);
    cellRects = [];

    const borderCol = dark ? "#111418" : "#ffffff";
    const chapBorder = cssVar("--border-strong", dark ? "#536071" : "#8b949e");
    const labelBg = dark ? "rgba(17,20,24,0.82)" : "rgba(255,255,255,0.88)";
    const labelInk = cssVar("--ink", dark ? "#edf0f3" : "#161a1d");

    for (const cr of chapRects) {
      const headerH = cr.h > 44 && cr.w > 70 ? 18 : 0;
      const innerX = cr.x + 2;
      const innerY = cr.y + 2 + headerH;
      const innerW = Math.max(0, cr.w - 4);
      const innerH = Math.max(0, cr.h - 4 - headerH);

      const actItems = cr.item.list.map((r) => ({ row: r, value: Math.max(1, r[8]) }));
      const actRects = squarify(actItems, innerX, innerY, innerW, innerH);

      for (const ar of actRects) {
        const r = ar.item.row;
        const hl = r[9] + r[10];
        const rate = r[8] > 0 ? (hl * 1000) / r[8] : 0;
        const isDup = r[12] === 1;
        ctx.fillStyle = rateColor(rate, isDup, dark);
        ctx.fillRect(ar.x, ar.y, ar.w, ar.h);

        // Subtle hatch for duplicate-eId conflict acts
        if (isDup && ar.w > 5 && ar.h > 5) {
          ctx.save();
          ctx.beginPath();
          ctx.rect(ar.x, ar.y, ar.w, ar.h);
          ctx.clip();
          ctx.strokeStyle = dark ? "rgba(255,255,255,0.18)" : "rgba(0,0,0,0.18)";
          ctx.lineWidth = 1;
          for (let d = -ar.h; d < ar.w + ar.h; d += 6) {
            ctx.beginPath();
            ctx.moveTo(ar.x + d, ar.y);
            ctx.lineTo(ar.x + d + ar.h, ar.y + ar.h);
            ctx.stroke();
          }
          ctx.restore();
        }

        if (ar.w > 2 && ar.h > 2) {
          ctx.strokeStyle = borderCol;
          ctx.lineWidth = 0.7;
          ctx.strokeRect(ar.x, ar.y, ar.w, ar.h);
        }

        // Draw SR or abbr inside large enough tiles
        if (ar.w > 44 && ar.h > 22) {
          const txt = r[4] || r[1];
          ctx.fillStyle = rate >= 10 && !isDup ? "#ffffff" : labelInk;
          ctx.font = "600 10.5px -apple-system, BlinkMacSystemFont, sans-serif";
          ctx.textBaseline = "top";
          ctx.fillText(txt.slice(0, Math.floor((ar.w - 6) / 6.5)), ar.x + 3, ar.y + 3);
          if (ar.h > 36 && hl > 0) {
            ctx.font = "500 9.5px -apple-system, BlinkMacSystemFont, sans-serif";
            ctx.fillText(`${hl}`, ar.x + 3, ar.y + 16);
          }
        }

        cellRects.push({ x: ar.x, y: ar.y, w: ar.w, h: ar.h, row: r, rate });
      }

      // Chapter border & header
      ctx.strokeStyle = chapBorder;
      ctx.lineWidth = 1.25;
      ctx.strokeRect(cr.x + 1, cr.y + 1, Math.max(0, cr.w - 2), Math.max(0, cr.h - 2));
      if (headerH > 0) {
        ctx.fillStyle = labelBg;
        ctx.fillRect(cr.x + 2, cr.y + 2, Math.max(0, cr.w - 4), headerH);
        ctx.fillStyle = labelInk;
        ctx.font = "700 11px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.textBaseline = "middle";
        const chTitle = `SR ${cr.item.ch} · ${srChapterName(cr.item.ch, lang)}`;
        const maxChars = Math.max(5, Math.floor((cr.w - 10) / 6.4));
        ctx.fillText(
          chTitle.length > maxChars ? chTitle.slice(0, maxChars - 1) + "…" : chTitle,
          cr.x + 6,
          cr.y + 2 + headerH / 2
        );
      }
    }

    if (hovered) {
      ctx.strokeStyle = cssVar("--ink", dark ? "#ffffff" : "#000000");
      ctx.lineWidth = 2;
      ctx.strokeRect(hovered.x + 0.5, hovered.y + 0.5, Math.max(0, hovered.w - 1), Math.max(0, hovered.h - 1));
    }

    ctx.restore();
    renderLegend();
  }

  function hitTest(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    for (let i = cellRects.length - 1; i >= 0; i--) {
      const c = cellRects[i];
      if (x >= c.x && x <= c.x + c.w && y >= c.y && y <= c.y + c.h) {
        return c;
      }
    }
    return null;
  }

  canvas.addEventListener("mousemove", (ev) => {
    const hit = hitTest(ev.clientX, ev.clientY);
    if (hit !== hovered) {
      hovered = hit;
      draw();
    }
    if (hit) {
      const r = hit.row;
      const hl = r[9] + r[10];
      const abbr = [r[4], r[5], r[6]].filter(Boolean).join(" / ");
      tooltip.innerHTML = `
        <div><strong class="mono">SR ${escHtml(r[1])}</strong> ${abbr ? `· <strong>${escHtml(abbr)}</strong>` : ""}</div>
        <div class="muted" style="margin:2px 0 4px">${escHtml(r[7])}</div>
        <div>${escHtml(t("col_nodes"))}: <strong>${escHtml(fmtNum(r[8], lang))}</strong></div>
        <div>${escHtml(t("col_hl_m"))}: <strong>${escHtml(fmtNum(r[9], lang))}</strong> · ${escHtml(t("col_hl_r"))}: <strong>${escHtml(fmtNum(r[10], lang))}</strong></div>
        <div>${hit.rate.toFixed(1)} ${escHtml(t("map_rate_unit"))}${r[12] ? ` · <em>${escHtml(t("map_legend_dup"))}</em>` : ""}</div>`;
      tooltip.hidden = false;
      const tw = tooltip.offsetWidth || 260;
      const th = tooltip.offsetHeight || 110;
      const left = Math.min(window.innerWidth - tw - 12, ev.clientX + 14);
      const top = Math.min(window.innerHeight - th - 12, ev.clientY + 14);
      tooltip.style.left = `${Math.max(8, left)}px`;
      tooltip.style.top = `${Math.max(8, top)}px`;
    } else {
      tooltip.hidden = true;
    }
  });

  canvas.addEventListener("mouseleave", () => {
    hovered = null;
    tooltip.hidden = true;
    draw();
  });

  canvas.addEventListener("click", (ev) => {
    const hit = hitTest(ev.clientX, ev.clientY);
    if (hit) {
      tooltip.hidden = true;
      onSelectAct(hit.row[0]);
    }
  });

  mount.querySelectorAll(".js-ch-pills .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeChapter = btn.dataset.ch || "";
      mount.querySelectorAll(".js-ch-pills .pill").forEach((b) => b.classList.toggle("active", b === btn));
      hovered = null;
      draw();
    });
  });

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );

  // Redraw on resize and theme switch
  const onResize = () => {
    if (document.body.contains(canvas) && !mount.querySelector(".js-chart").hidden) {
      draw();
    }
  };
  window.addEventListener("resize", onResize);
  window.addEventListener("lsl-theme-change", onResize);
  draw();
}

// ---------------------------------------------------------------------------
// 3. Language 3x3 Matrix + Odd-One-Out Breakdown
// ---------------------------------------------------------------------------
export function renderLanguageMatrix(mount, summary, t, lang, onSelectPair) {
  let activeCls = "missing";
  const langs = ["de", "fr", "it"];

  function draw() {
    const byPair =
      activeCls === "missing" ? summary.headline.missing_by_pair : summary.headline.repealed_live_by_pair;
    const oddData = summary.headline.odd_one_out[activeCls];
    const maxPair = Math.max(1, ...Object.values(byPair));

    const matrixBody = langs
      .map((src) => {
        const cells = langs
          .map((dst) => {
            if (src === dst) return `<td class="matrix-diag">—</td>`;
            const key = `${src}-${dst}`;
            const val = byPair[key] || 0;
            const alpha = (0.12 + 0.58 * (val / maxPair)).toFixed(2);
            const bg =
              activeCls === "missing"
                ? `rgba(0, 102, 161, ${alpha})`
                : `rgba(109, 59, 142, ${alpha})`;
            return `<td style="background:${bg}"><button type="button" class="matrix-cell-btn" data-pair="${key}" title="${src.toUpperCase()} → ${dst.toUpperCase()}">${escHtml(fmtNum(val, lang))}</button></td>`;
          })
          .join("");
        return `<tr><th>${src.toUpperCase()}</th>${cells}</tr>`;
      })
      .join("");

    // Odd-one-out SVG bars
    const kA = activeCls === "missing" ? "only" : "only_stub";
    const kB = activeCls === "missing" ? "lacks" : "only_live";
    const lblA = activeCls === "missing" ? t("odd_only") : t("odd_only_stub");
    const lblB = activeCls === "missing" ? t("odd_lacks") : t("odd_only_live");
    const maxOdd = Math.max(1, ...langs.map((l) => oddData[l].total));
    const W = 460;
    const barMax = 270;
    const padL = 48;
    const H = 122;

    const oddBars = langs
      .map((l, i) => {
        const y = 8 + i * 34;
        const a = oddData[l][kA];
        const b = oddData[l][kB];
        const wA = Math.round((a / maxOdd) * barMax);
        const wB = Math.round((b / maxOdd) * barMax);
        return `<g transform="translate(0,${y})">
          <text x="${padL - 8}" y="17" text-anchor="end" font-size="12.5" font-weight="700" fill="var(--ink)">${l.toUpperCase()}</text>
          <rect x="${padL}" y="3" width="${wA}" height="20" rx="2" fill="var(--cb-blue)" />
          <rect x="${padL + wA}" y="3" width="${wB}" height="20" rx="2" fill="var(--cb-vermilion)" />
          <text x="${padL + wA + wB + 8}" y="17" font-size="12" font-weight="600" fill="var(--ink)">${escHtml(fmtNum(a + b, lang))} (${a} / ${b})</text>
        </g>`;
      })
      .join("");

    const oddAlt = langs.map((l) => `${l.toUpperCase()}: ${oddData[l][kA]} ${lblA}, ${oddData[l][kB]} ${lblB}`).join("; ");

    const fullTableRows = langs
      .flatMap((src) =>
        langs
          .filter((dst) => dst !== src)
          .map((dst) => `<tr><td>${src.toUpperCase()} → ${dst.toUpperCase()}</td><td class="num">${escHtml(fmtNum(byPair[`${src}-${dst}`] || 0, lang))}</td></tr>`)
      )
      .join("");

    const oddTableRows = langs
      .map(
        (l) =>
          `<tr><td><strong>${l.toUpperCase()}</strong></td><td class="num">${escHtml(fmtNum(oddData[l][kA], lang))}</td><td class="num">${escHtml(fmtNum(oddData[l][kB], lang))}</td><td class="num">${escHtml(fmtNum(oddData[l].total, lang))}</td></tr>`
      )
      .join("");

    mount.innerHTML = `
      <div class="chart-head">
        <div>
          <h3 class="chart-title">${escHtml(t("matrix_title"))}</h3>
          <p class="chart-sub">${escHtml(t("matrix_sub"))}</p>
        </div>
        <div class="chart-actions">
          <button type="button" class="btn btn-sm js-cls" data-cls="missing" aria-pressed="${activeCls === "missing"}">${escHtml(t("cls_missing"))}</button>
          <button type="button" class="btn btn-sm js-cls" data-cls="repealed_live" aria-pressed="${activeCls === "repealed_live"}">${escHtml(t("cls_repealed_live"))}</button>
          <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
        </div>
      </div>
      <div class="chart-body js-chart">
        <table class="matrix-table" aria-label="${escHtml(t("matrix_title"))}">
          <thead>
            <tr><th>${escHtml(t("matrix_row_col"))}</th><th>DE</th><th>FR</th><th>IT</th></tr>
          </thead>
          <tbody>${matrixBody}</tbody>
        </table>
        <h4 style="font-size:0.88rem;margin:0.5rem 0 0.25rem">${escHtml(t("odd_title"))}</h4>
        <div class="corpus-legend" style="margin:0 0 0.4rem">
          <span><span class="legend-swatch" style="background:var(--cb-blue)"></span>${escHtml(lblA)}</span>
          <span><span class="legend-swatch" style="background:var(--cb-vermilion)"></span>${escHtml(lblB)}</span>
        </div>
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(oddAlt)}">
          <desc>${escHtml(oddAlt)}</desc>
          ${oddBars}
        </svg>
      </div>
      <div class="table-wrap js-table" hidden>
        <table class="data-table">
          <thead><tr><th>Pair</th><th class="num">Count</th></tr></thead>
          <tbody>${fullTableRows}</tbody>
        </table>
        <table class="data-table" style="margin-top:0.5rem">
          <thead><tr><th>Lang</th><th class="num">${escHtml(lblA)}</th><th class="num">${escHtml(lblB)}</th><th class="num">Total</th></tr></thead>
          <tbody>${oddTableRows}</tbody>
        </table>
      </div>`;

    mount.querySelectorAll(".js-cls").forEach((b) => {
      if (b.dataset.cls === activeCls) b.classList.add("btn-primary");
      b.addEventListener("click", () => {
        activeCls = b.dataset.cls;
        draw();
      });
    });
    mount.querySelectorAll(".matrix-cell-btn").forEach((b) => {
      b.addEventListener("click", () => onSelectPair(activeCls, b.dataset.pair));
    });
    bindTableToggle(
      mount,
      mount.querySelector(".js-chart"),
      mount.querySelector(".js-table"),
      mount.querySelector(".js-toggle"),
      t
    );
  }

  draw();
}

// ---------------------------------------------------------------------------
// 4. Findings by SR Chapter Bar Chart
// ---------------------------------------------------------------------------
export function renderChapterBarChart(mount, summary, t, lang, onSelectChapter) {
  let mode = "count"; // "count" | "rate"

  function draw() {
    const chaps = summary.chapters.map((c) => {
      const total = c.headline_missing + c.headline_repealed_live;
      const rate = c.nodes_max_sum > 0 ? (total * 1000) / c.nodes_max_sum : 0;
      return { ...c, total, rate };
    });
    const maxV = Math.max(1, ...chaps.map((c) => (mode === "count" ? c.total : c.rate)));

    const W = 520;
    const padL = 178;
    const padR = 76;
    const barMax = W - padL - padR;
    const rowH = 31;
    const H = chaps.length * rowH + 14;

    const bars = chaps
      .map((c, i) => {
        const y = 8 + i * rowH;
        const val = mode === "count" ? c.total : c.rate;
        const wTot = Math.max(val > 0 ? 4 : 0, Math.round((val / maxV) * barMax));
        const wM =
          mode === "count"
            ? Math.round((c.headline_missing / maxV) * barMax)
            : Math.round(((c.headline_missing * 1000) / Math.max(1, c.nodes_max_sum) / maxV) * barMax);
        const wR = Math.max(0, wTot - wM);
        const nm = srChapterName(c.sr1, lang);
        const shortNm = nm.length > 22 ? nm.slice(0, 21) + "…" : nm;
        const valTxt = mode === "count" ? fmtNum(c.total, lang) : c.rate.toFixed(2);
        return `<g class="js-ch-bar" data-ch="${c.sr1}" transform="translate(0,${y})" style="cursor:pointer">
          <text x="${padL - 8}" y="17" text-anchor="end" font-size="11.5" fill="var(--ink)"><tspan font-weight="700">SR ${c.sr1}</tspan> ${escHtml(shortNm)}</text>
          <rect x="${padL}" y="4" width="${barMax}" height="19" rx="2" fill="var(--surface-alt)" />
          <rect x="${padL}" y="4" width="${wM}" height="19" rx="2" fill="var(--cb-blue)" />
          <rect x="${padL + wM}" y="4" width="${wR}" height="19" rx="2" fill="var(--diff-stub-border)" />
          <text x="${padL + wTot + 6}" y="17" font-size="11.5" font-weight="600" fill="var(--ink)">${escHtml(valTxt)}</text>
        </g>`;
      })
      .join("");

    const alt = chaps.map((c) => `SR ${c.sr1}: ${c.total} headline (${c.rate.toFixed(2)} per 1000)`).join("; ");
    const tRows = chaps
      .map(
        (c) => `<tr>
        <td><a href="#/explore?focus=structure&node=CH|${c.sr1}"><strong>SR ${c.sr1}</strong> · ${escHtml(srChapterName(c.sr1, lang))}</a></td>
        <td class="num">${escHtml(fmtNum(c.acts, lang))}</td>
        <td class="num">${escHtml(fmtNum(c.headline_missing, lang))}</td>
        <td class="num">${escHtml(fmtNum(c.headline_repealed_live, lang))}</td>
        <td class="num">${c.rate.toFixed(2)}</td>
      </tr>`
      )
      .join("");

    mount.innerHTML = `
      <div class="chart-head">
        <div>
          <h3 class="chart-title">${escHtml(t("chapter_chart_title"))}</h3>
          <p class="chart-sub">${escHtml(t("chapter_chart_sub"))}</p>
        </div>
        <div class="chart-actions">
          <button type="button" class="btn btn-sm js-mode" data-mode="count" aria-pressed="${mode === "count"}">${escHtml(t("chapter_mode_count"))}</button>
          <button type="button" class="btn btn-sm js-mode" data-mode="rate" aria-pressed="${mode === "rate"}">${escHtml(t("chapter_mode_rate"))}</button>
          <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
        </div>
      </div>
      <div class="chart-body js-chart">
        <div class="corpus-legend" style="margin:0 0 0.4rem">
          <span><span class="legend-swatch" style="background:var(--cb-blue)"></span>${escHtml(t("cls_missing"))}</span>
          <span><span class="legend-swatch" style="background:var(--diff-stub-border)"></span>${escHtml(t("cls_repealed_live"))}</span>
        </div>
        <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(alt)}">
          <desc>${escHtml(alt)}</desc>
          ${bars}
        </svg>
      </div>
      <div class="table-wrap js-table" hidden>
        <table class="data-table">
          <thead><tr><th>SR</th><th class="num">Acts</th><th class="num">${escHtml(t("col_hl_m"))}</th><th class="num">${escHtml(t("col_hl_r"))}</th><th class="num">/ 1,000</th></tr></thead>
          <tbody>${tRows}</tbody>
        </table>
      </div>`;

    mount.querySelectorAll(".js-mode").forEach((b) => {
      if (b.dataset.mode === mode) b.classList.add("btn-primary");
      b.addEventListener("click", () => {
        mode = b.dataset.mode;
        draw();
      });
    });
    mount.querySelectorAll(".js-ch-bar").forEach((g) => {
      g.addEventListener("click", () => onSelectChapter(g.dataset.ch));
    });
    bindTableToggle(
      mount,
      mount.querySelector(".js-chart"),
      mount.querySelector(".js-table"),
      mount.querySelector(".js-toggle"),
      t
    );
  }

  draw();
}

// ---------------------------------------------------------------------------
// 5. Body Headline vs. Kept-Apart Context Chart (strictly disjoint Tier A)
// ---------------------------------------------------------------------------
export function renderContextChart(mount, summary, t, lang) {
  const d = summary.kept_apart.disjoint;
  const rows = [
    { label: t("ctx_headline_missing"), val: d.headline_missing, group: "headline", color: "var(--cb-blue)" },
    { label: t("ctx_headline_repealed"), val: d.headline_repealed_live, group: "headline", color: "var(--diff-stub-border)" },
    { label: t("ctx_body_gen"), val: d.body_generated_id, group: "kept_apart", color: "var(--cb-slate)" },
    { label: t("ctx_annex"), val: d.annex, group: "kept_apart", color: "var(--cb-slate)" },
    { label: t("ctx_body_dup"), val: d.body_dup_conflict, group: "kept_apart", color: "var(--cb-slate)" },
    { label: t("ctx_tf"), val: d.transitional_final, group: "kept_apart", color: "var(--cb-slate)" },
    { label: t("ctx_amending"), val: d.amending, group: "kept_apart", color: "var(--cb-slate)" },
    { label: t("ctx_preamble"), val: d.preamble, group: "kept_apart", color: "var(--cb-slate)" },
  ];
  const maxVal = Math.max(1, ...rows.map((r) => r.val));
  const W = 540;
  const padL = 232;
  const padR = 72;
  const barMax = W - padL - padR;
  const rowH = 30;
  const sepGap = 18;
  const H = rows.length * rowH + sepGap + 16;

  let y = 10;
  const parts = [];
  rows.forEach((r, idx) => {
    if (idx === 2) {
      parts.push(`<line x1="8" y1="${y + 4}" x2="${W - 8}" y2="${y + 4}" stroke="var(--border-strong)" stroke-dasharray="4 3" />`);
      y += sepGap;
    }
    const bw = Math.max(r.val > 0 ? 4 : 0, Math.round((r.val / maxVal) * barMax));
    parts.push(`<g transform="translate(0,${y})">
      <text x="${padL - 8}" y="17" text-anchor="end" font-size="11.5" fill="var(--ink)" ${r.group === "headline" ? 'font-weight="700"' : ""}>${escHtml(r.label)}</text>
      <rect x="${padL}" y="4" width="${barMax}" height="18" rx="2" fill="var(--surface-alt)" />
      <rect x="${padL}" y="4" width="${bw}" height="18" rx="2" fill="${r.color}" />
      <text x="${padL + bw + 6}" y="17" font-size="11.5" font-weight="600" fill="var(--ink)">${escHtml(fmtNum(r.val, lang))}</text>
    </g>`);
    y += rowH;
  });

  const alt = rows.map((r) => `${r.label}: ${r.val}`).join("; ");
  const tRows = rows
    .map(
      (r) =>
        `<tr><td>${escHtml(r.label)}</td><td>${r.group === "headline" ? "Headline" : "Kept apart"}</td><td class="num">${escHtml(fmtNum(r.val, lang))}</td></tr>`
    )
    .join("");

  mount.innerHTML = `
    <div class="chart-head">
      <div>
        <h3 class="chart-title">${escHtml(t("context_chart_title"))}</h3>
        <p class="chart-sub">${escHtml(t("context_chart_sub", { total: fmtNum(summary.kept_apart.total_all_structural, lang) }))}</p>
      </div>
      <div class="chart-actions">
        <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
      </div>
    </div>
    <div class="chart-body js-chart">
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(alt)}">
        <desc>${escHtml(alt)}</desc>
        ${parts.join("")}
      </svg>
    </div>
    <div class="table-wrap js-table" hidden>
      <table class="data-table">
        <thead><tr><th>Bucket</th><th>Group</th><th class="num">Rows (pairs)</th></tr></thead>
        <tbody>${tRows}</tbody>
      </table>
    </div>`;

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );
}

// ---------------------------------------------------------------------------
// 6. Council Precision with 95% Wilson Intervals (Tier A vs Tier B separated)
// ---------------------------------------------------------------------------
export function renderPrecisionChart(mount, summary, t, lang) {
  const items = summary.precision;
  const kernel = items.filter((p) => p.tier === "kernel");
  const heur = items.filter((p) => p.tier === "heuristic");

  function classLabel(p) {
    const base = t(`cls_${p.class}`) || p.class;
    return p.round ? `${base} (r${p.round})` : base;
  }

  const W = 680;
  const padL = 265;
  const padR = 135;
  const plotW = W - padL - padR;
  const rowH = 34;
  const bandH = 26;
  const H = bandH * 2 + (kernel.length + heur.length) * rowH + 40;

  const xOf = (pct) => padL + (pct / 100) * plotW;

  const gridLines = [0, 25, 50, 75, 100]
    .map(
      (g) => `<g>
        <line x1="${xOf(g)}" y1="8" x2="${xOf(g)}" y2="${H - 26}" stroke="var(--border)" stroke-dasharray="${g === 0 || g === 100 ? "" : "3 3"}" />
        <text x="${xOf(g)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--ink-faint)">${g}%</text>
      </g>`
    )
    .join("");

  let y = 10;
  const rowsSvg = [];

  function addBand(title, color) {
    rowsSvg.push(
      `<rect x="4" y="${y}" width="${W - 8}" height="${bandH - 4}" rx="3" fill="${color}" />` +
        `<text x="12" y="${y + 15}" font-size="11.5" font-weight="700" fill="var(--ink)">${escHtml(title)}</text>`
    );
    y += bandH;
  }

  function addRow(p, color) {
    const lo = xOf(p.ci95[0]);
    const hi = xOf(p.ci95[1]);
    const pt = xOf(p.pct);
    const cy = y + 16;
    rowsSvg.push(`<g>
      <text x="${padL - 10}" y="${cy + 4}" text-anchor="end" font-size="11.8" fill="var(--ink)">${escHtml(classLabel(p))}</text>
      <line x1="${lo}" y1="${cy}" x2="${hi}" y2="${cy}" stroke="${color}" stroke-width="3" stroke-linecap="round" />
      <line x1="${lo}" y1="${cy - 5}" x2="${lo}" y2="${cy + 5}" stroke="${color}" stroke-width="2" />
      <line x1="${hi}" y1="${cy - 5}" x2="${hi}" y2="${cy + 5}" stroke="${color}" stroke-width="2" />
      <circle cx="${pt}" cy="${cy}" r="5" fill="${color}" stroke="var(--surface)" stroke-width="1.5" />
      <text x="${padL + plotW + 10}" y="${cy + 4}" font-size="11.5" font-weight="700" fill="var(--ink)">${p.pct.toFixed(1)}% <tspan font-weight="400" fill="var(--ink-muted)">(${p.real}/${p.n})</tspan></text>
    </g>`);
    y += rowH;
  }

  addBand(t("tier_kernel"), "var(--cb-blue-soft)");
  kernel.forEach((p) => addRow(p, "var(--cb-blue)"));
  addBand(t("tier_heuristic"), "var(--cb-amber-soft)");
  heur.forEach((p) => addRow(p, "var(--cb-amber)"));

  const alt = items
    .map((p) => `${classLabel(p)} [${p.tier}]: ${p.pct}% (${p.real}/${p.n}, 95% CI ${p.ci95[0]}-${p.ci95[1]}%)`)
    .join("; ");

  const tRows = items
    .map(
      (p) => `<tr>
      <td>${escHtml(classLabel(p))}</td>
      <td><span class="badge ${p.tier === "kernel" ? "badge-kernel" : "badge-heuristic"}">${p.tier === "kernel" ? "Tier A (kernel)" : "Tier B (unverified)"}</span></td>
      <td class="num">${escHtml(fmtNum(p.population_now, lang))}</td>
      <td class="num">${p.real}/${p.n}</td>
      <td class="num"><strong>${p.pct.toFixed(1)}%</strong></td>
      <td class="num">${p.ci95[0].toFixed(1)}–${p.ci95[1].toFixed(1)}%</td>
      <td>${escHtml(p.status === "faults" ? "faults" : "unverified candidates")}</td>
    </tr>`
    )
    .join("");

  mount.innerHTML = `
    <div class="chart-head">
      <div>
        <h3 class="chart-title">${escHtml(t("precision_title"))}</h3>
        <p class="chart-sub">${escHtml(t("precision_sub"))}</p>
      </div>
      <div class="chart-actions">
        <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
      </div>
    </div>
    <div class="chart-body js-chart">
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(alt)}">
        <desc>${escHtml(alt)}</desc>
        ${gridLines}
        ${rowsSvg.join("")}
      </svg>
      <p class="faint" style="font-size:0.78rem;margin:0.45rem 0 0">${escHtml(t("precision_council_note"))}</p>
    </div>
    <div class="table-wrap js-table" hidden>
      <table class="data-table">
        <thead><tr><th>Class</th><th>Tier</th><th class="num">Population</th><th class="num">Real / n</th><th class="num">Precision</th><th class="num">95% Wilson CI</th><th>Published as</th></tr></thead>
        <tbody>${tRows}</tbody>
      </table>
      <p class="faint" style="font-size:0.78rem;padding:0.5rem 0.65rem;margin:0">${escHtml(t("precision_council_note"))}</p>
    </div>`;

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );
}

// ---------------------------------------------------------------------------
// 7. Swiss Language Regions Illustrative Map (hand-written SVG, BFS ThemaKart)
// ---------------------------------------------------------------------------
export function renderLanguageRegionsMap(mount, mapData, t, lang) {
  const regions = mapData.regions || [];
  const year = mapData.population_year || 2025;
  const totalPop = mapData.population_total || 0;

  const colorVar = {
    de: "var(--map-de)",
    fr: "var(--map-fr)",
    it: "var(--map-it)",
    rm: "var(--map-rm)",
  };

  function fmtPct(pct) {
    const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
    const num = new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(pct);
    return lang === "fr" ? `${num} %` : `${num}%`;
  }

  const pathsSvg = regions
    .map((r) => {
      const label = t(`lang_map_${r.id}`);
      const shareStr = fmtPct(r.share_pct);
      return `<path class="lang-map-region" data-lang="${escHtml(r.id)}" d="${escHtml(r.d)}" fill="${colorVar[r.id] || "var(--cb-slate)"}" fill-rule="evenodd"><title>${escHtml(label)} (${escHtml(shareStr)})</title></path>`;
    })
    .join("");

  const lakesSvg = mapData.lakes_d
    ? `<path class="lang-map-lakes" d="${escHtml(mapData.lakes_d)}" fill-rule="evenodd" aria-hidden="true" />`
    : "";

  const altParts = regions.map((r) => `${t(`lang_map_${r.id}`)}: ${fmtPct(r.share_pct)}`);
  const altText = `${t("lang_map_title")} (${altParts.join(", ")}).`;

  const legendItems = regions
    .map((r) => {
      const label = t(`lang_map_${r.id}`);
      return `<span class="lang-map-legend-item" data-lang="${escHtml(r.id)}"><span class="legend-swatch" style="background:${colorVar[r.id] || "var(--cb-slate)"}"></span>${escHtml(label)}</span>`;
    })
    .join("");

  const tableRows = regions
    .map((r) => {
      const label = t(`lang_map_${r.id}`);
      const status = r.id === "rm" ? t("lang_map_status_rm") : t("lang_map_status_official");
      return `<tr>
        <td><span class="legend-swatch" style="background:${colorVar[r.id] || "var(--cb-slate)"}"></span><strong>${escHtml(label)}</strong></td>
        <td class="num">${escHtml(fmtNum(r.population, lang))}</td>
        <td class="num">${escHtml(fmtPct(r.share_pct))}</td>
        <td>${escHtml(status)}</td>
      </tr>`;
    })
    .join("");

  mount.innerHTML = `
    <div class="lang-map-head">
      <h4 class="lang-map-title">${escHtml(t("lang_map_title"))}</h4>
      <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
    </div>
    <div class="js-chart">
      <div class="lang-map-svg-wrap">
        <svg class="lang-map-svg" viewBox="${escHtml(mapData.viewBox || "0 0 600 390")}" role="img" aria-label="${escHtml(altText)}">
          <desc>${escHtml(altText)}</desc>
          <g class="lang-map-regions">${pathsSvg}</g>
          ${lakesSvg}
        </svg>
      </div>
      <div class="lang-map-legend" aria-label="${escHtml(t("lang_map_title"))}">${legendItems}</div>
    </div>
    <div class="table-wrap lang-map-table-wrap js-table" hidden>
      <table class="data-table">
        <thead>
          <tr>
            <th>${escHtml(t("lang_map_col_region"))}</th>
            <th class="num">${escHtml(t("lang_map_col_pop", { year }))}</th>
            <th class="num">${escHtml(t("lang_map_col_share"))}</th>
            <th>${escHtml(t("lang_map_col_status"))}</th>
          </tr>
        </thead>
        <tbody>${tableRows}</tbody>
      </table>
      <p class="faint" style="font-size:0.74rem;padding:0.45rem 0.55rem;margin:0">${escHtml(t("lang_map_table_note", { year, total: fmtNum(totalPop, lang) }))}</p>
    </div>
    <p class="lang-map-source">${escHtml(t("lang_map_source", { year }))}</p>`;

  const svgEl = mount.querySelector(".lang-map-svg");
  const regionEls = mount.querySelectorAll(".lang-map-region");
  const legendEls = mount.querySelectorAll(".lang-map-legend-item");

  function setHighlight(code) {
    if (!svgEl) return;
    svgEl.classList.toggle("has-highlight", Boolean(code));
    regionEls.forEach((el) => el.classList.toggle("is-active", el.dataset.lang === code));
    legendEls.forEach((el) => el.classList.toggle("is-active", el.dataset.lang === code));
  }

  regionEls.forEach((el) => {
    el.addEventListener("mouseenter", () => setHighlight(el.dataset.lang));
    el.addEventListener("mouseleave", () => setHighlight(""));
  });
  legendEls.forEach((el) => {
    el.addEventListener("mouseenter", () => setHighlight(el.dataset.lang));
    el.addEventListener("mouseleave", () => setHighlight(""));
  });

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );
}

// ---------------------------------------------------------------------------
// 8. Swiss Cantons Map (hand-written SVG from BFS ThemaKart 2026 canton_map.json)
// ---------------------------------------------------------------------------
let cantonMapSeq = 0;

function fmtRate(rate, lang) {
  const val = Number(rate ?? 0);
  const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
  return new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 2 }).format(val);
}

function cantonRateColorVar(rate) {
  const r = Number(rate ?? 0);
  if (r <= 0) return "var(--canton-rate-0)";
  if (r < 0.5) return "var(--canton-rate-1)";
  if (r < 2.0) return "var(--canton-rate-2)";
  if (r < 5.0) return "var(--canton-rate-3)";
  return "var(--canton-rate-4)";
}

export function renderCantonMap(mount, mapData, cantonSummary, t, lang, opts = {}) {
  const seq = ++cantonMapSeq;
  const hatchId = `canton-hatch-${seq}`;
  const W = mapData.width || 600;
  const H = mapData.height || 390;
  const cantonsGeo = mapData.cantons || [];
  const multiMap = cantonSummary.cantons || {};
  const multiOrder = cantonSummary.canton_order || ["BE", "FR", "VS", "GR"];
  const multiSet = new Set(multiOrder);
  const primaryOnlySingle = new Set(["SZ", "TI"]);
  const showOverviewLink = Boolean(opts.showOverviewLink);

  const singleCantons = cantonsGeo.filter((c) => !multiSet.has(c.id));

  // Build SVG shapes: 22 single-official-language cantons first, then 4 multilingual cantons on top
  const singlePaths = singleCantons
    .map((c) => {
      const cname = cantonName(c.id, lang) || c.name;
      const extra = primaryOnlySingle.has(c.id) ? ` ${t("canton_map_sz_ti_note")}` : "";
      const aria = `${cname} (${c.id}): ${t("canton_map_one_lang")}.${extra}`;
      return `<path class="canton-shape canton-shape-single" data-ct="${escHtml(c.id)}" d="${escHtml(c.d)}" fill="url(#${hatchId})" tabindex="0" role="img" aria-label="${escHtml(aria)}"><title>${escHtml(aria)}</title></path>`;
    })
    .join("");

  const multiShapes = cantonsGeo
    .filter((c) => multiSet.has(c.id))
    .map((c) => {
      const info = multiMap[c.id];
      const cname = cantonName(c.id, lang) || c.name;
      const rate = info?.corroboration?.headline?.per_1000_compared_provisions ?? 0;
      const rateStr = fmtRate(rate, lang);
      const fill = cantonRateColorVar(rate);
      const langsStr = (info?.languages || []).map((l) => l.toUpperCase()).join("/");
      const grExtra = c.id === "GR" ? ` — ${t("canton_map_gr_note")}` : "";
      const aria = `${cname} (${c.id}): ${langsStr}, ${fmtNum(info?.acts?.compared || 0, lang)} ${t("canton_map_col_acts").toLowerCase()}, ${rateStr} / 1,000${grExtra}. ${t("canton_map_click_hint")}`;
      const href = `#/canton/${encodeURIComponent(c.id.toLowerCase())}`;
      const lx = Number(c.lx);
      const ly = Number(c.ly);
      const pillH = c.id === "GR" ? 31 : 23;
      const pillW = c.id === "GR" ? 42 : 38;
      return `<a href="${href}" class="canton-map-link" data-ct="${escHtml(c.id)}" tabindex="0" aria-label="${escHtml(aria)}">
        <path class="canton-shape canton-shape-multi" d="${escHtml(c.d)}" fill="${fill}" />
        <g class="canton-label-group" pointer-events="none">
          <rect class="canton-label-pill" x="${(lx - pillW / 2).toFixed(1)}" y="${(ly - pillH / 2).toFixed(1)}" width="${pillW}" height="${pillH}" rx="4" />
          <text class="canton-label-code" x="${lx.toFixed(1)}" y="${(ly - (c.id === "GR" ? 4 : 1)).toFixed(1)}" text-anchor="middle">${escHtml(c.id)}</text>
          <text class="canton-label-val" x="${lx.toFixed(1)}" y="${(ly + (c.id === "GR" ? 5.5 : 8.5)).toFixed(1)}" text-anchor="middle">${escHtml(rateStr)}</text>
          ${c.id === "GR" ? `<text class="canton-label-note" x="${lx.toFixed(1)}" y="${(ly + 13).toFixed(1)}" text-anchor="middle">de/it</text>` : ""}
        </g>
        <title>${escHtml(aria)}</title>
      </a>`;
    })
    .join("");

  const summaryVars = {};
  for (const ct of ["BE", "FR", "VS", "GR"]) {
    const k = ct.toLowerCase();
    const info = multiMap[ct];
    summaryVars[`${k}_acts`] = fmtNum(info?.acts?.compared || 0, lang);
    summaryVars[`${k}_rate`] = fmtRate(info?.corroboration?.headline?.per_1000_compared_provisions ?? 0, lang);
  }
  const summaryText = t("canton_map_summary", summaryVars);

  const srcGeo = mapData.source || {};
  const srcCanton = cantonSummary.sources || {};
  const geodataLine = t("canton_map_geodata", {
    dataset: srcGeo.dataset || "BFS ThemaKart Set 2026",
    publisher: srcGeo.publisher || "BFS/OFS",
    year: srcGeo.year || 2026,
    licence: srcGeo.licence || "Swiss OGD OPEN-BY",
  });
  const renderingLine = t("canton_map_rendering", {
    primary_repo: srcCanton.primary?.repo || "benjamin-arfa/swiss-law",
    primary_licence: srcCanton.primary?.licence || "MIT",
    snapshot: srcCanton.snapshot_date || "",
    second_repo: srcCanton.second_reader?.repo || "jonashertner/swisslaw-git",
    second_licence: srcCanton.second_reader?.licence || "CC0",
  });

  // Table fallback rows
  const tableRows = multiOrder
    .map((ct) => {
      const info = multiMap[ct];
      if (!info) return "";
      const cname = cantonName(ct, lang);
      const rate = info.corroboration?.headline?.per_1000_compared_provisions ?? 0;
      const langsStr = (info.languages || []).map((l) => l.toUpperCase()).join(" / ");
      const note = ct === "GR" ? t("canton_map_gr_note") : `${info.portal?.name || ""} (${info.portal?.host || ""})`;
      return `<tr>
        <td><a href="#/canton/${encodeURIComponent(ct.toLowerCase())}"><strong>${escHtml(ct)}</strong> · ${escHtml(cname)}</a></td>
        <td class="mono">${escHtml(langsStr)}</td>
        <td class="num">${escHtml(fmtNum(info.acts.compared, lang))}</td>
        <td class="num">${escHtml(fmtNum(info.provisions.compared, lang))}</td>
        <td class="num"><strong>${escHtml(fmtNum(info.corroboration.headline.total, lang))}</strong></td>
        <td class="num mono">${escHtml(fmtRate(rate, lang))}</td>
        <td>${escHtml(note)}</td>
      </tr>`;
    })
    .join("");

  const singleCodes = singleCantons.map((c) => c.id).sort().join(", ");
  const singleRow = `<tr class="muted">
    <td><strong>${escHtml(t("canton_map_other_22"))}</strong><div class="faint mono" style="font-size:0.74rem">${escHtml(singleCodes)}</div></td>
    <td>—</td>
    <td class="num">—</td>
    <td class="num">—</td>
    <td class="num">—</td>
    <td class="num">—</td>
    <td>${escHtml(t("canton_map_one_lang_note"))}</td>
  </tr>`;

  mount.innerHTML = `
    <div class="chart-head">
      <div>
        <h3 class="chart-title">${escHtml(t("canton_map_title"))}</h3>
        <p class="chart-sub">${escHtml(t("canton_map_sub"))}</p>
      </div>
      <div class="chart-actions">
        ${showOverviewLink ? `<a class="btn btn-sm btn-primary" href="#/explore?focus=map">${escHtml(t("canton_map_open_page"))}</a>` : ""}
        <button type="button" class="btn btn-sm js-toggle" aria-pressed="false">${escHtml(t("show_as_table"))}</button>
      </div>
    </div>
    <div class="js-chart">
      <div class="canton-map-svg-wrap">
        <svg class="canton-map-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escHtml(summaryText)}">
          <desc>${escHtml(summaryText)}</desc>
          <defs>
            <pattern id="${hatchId}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="6" fill="var(--canton-hatch-bg)" />
              <line x1="0" y1="0" x2="0" y2="6" stroke="var(--canton-hatch-line)" stroke-width="1.6" />
            </pattern>
          </defs>
          <g class="canton-layer-single">${singlePaths}</g>
          <g class="canton-layer-multi">${multiShapes}</g>
        </svg>
        <div class="canton-tooltip" role="tooltip" hidden></div>
      </div>

      <div class="canton-map-legend" aria-label="Map legend">
        <div class="canton-legend-group">
          <span class="canton-legend-title">${escHtml(t("canton_map_scale_label"))}</span>
          <span class="canton-legend-item"><span class="legend-swatch" style="background:var(--canton-rate-0)"></span>${escHtml(t("canton_map_zero_label"))}</span>
          <span class="canton-legend-item"><span class="legend-swatch" style="background:var(--canton-rate-1)"></span>&gt;0–0.5</span>
          <span class="canton-legend-item"><span class="legend-swatch" style="background:var(--canton-rate-2)"></span>0.5–2</span>
          <span class="canton-legend-item"><span class="legend-swatch" style="background:var(--canton-rate-3)"></span>2–5</span>
          <span class="canton-legend-item"><span class="legend-swatch" style="background:var(--canton-rate-4)"></span>&ge;5</span>
        </div>
        <div class="canton-legend-group">
          <span class="canton-legend-item"><span class="legend-swatch legend-swatch-hatch"></span>${escHtml(t("canton_map_one_lang_note"))}</span>
        </div>
      </div>
      <p class="canton-map-summary">${escHtml(summaryText)}</p>
    </div>

    <div class="table-wrap js-table" hidden>
      <table class="data-table">
        <thead>
          <tr>
            <th>${escHtml(t("canton_map_col_canton"))}</th>
            <th>${escHtml(t("canton_map_col_langs"))}</th>
            <th class="num">${escHtml(t("canton_map_col_acts"))}</th>
            <th class="num">${escHtml(t("canton_map_col_provs"))}</th>
            <th class="num">${escHtml(t("canton_map_col_hl"))}</th>
            <th class="num">${escHtml(t("canton_map_col_rate"))}</th>
            <th>${escHtml(t("canton_map_col_note"))}</th>
          </tr>
        </thead>
        <tbody>${tableRows}${singleRow}</tbody>
      </table>
    </div>

    <div class="canton-map-attribution">
      <div>${escHtml(geodataLine)}</div>
      <div>${escHtml(renderingLine)}</div>
    </div>`;

  // Wire hover + keyboard focus tooltips
  const wrapEl = mount.querySelector(".canton-map-svg-wrap");
  const tooltipEl = mount.querySelector(".canton-tooltip");

  function buildTooltipHtml(ct) {
    const cname = cantonName(ct, lang);
    if (multiSet.has(ct) && multiMap[ct]) {
      const info = multiMap[ct];
      const rate = info.corroboration?.headline?.per_1000_compared_provisions ?? 0;
      const langsStr = (info.languages || []).map((l) => l.toUpperCase()).join(" / ");
      return `<strong>${escHtml(ct)} · ${escHtml(cname)}</strong>
        <div class="canton-tip-line">${escHtml(t("canton_map_col_langs"))}: <span class="mono">${escHtml(langsStr)}</span></div>
        <div class="canton-tip-line">${escHtml(t("canton_map_col_acts"))}: <strong>${escHtml(fmtNum(info.acts.compared, lang))}</strong> · ${escHtml(t("canton_map_col_provs"))}: <strong>${escHtml(fmtNum(info.provisions.compared, lang))}</strong></div>
        <div class="canton-tip-line">${escHtml(t("canton_map_col_hl"))}: <strong>${escHtml(fmtNum(info.corroboration.headline.total, lang))}</strong> (${escHtml(fmtRate(rate, lang))} / 1,000)</div>
        ${ct === "GR" ? `<div class="canton-tip-note">${escHtml(t("canton_map_gr_note"))}</div>` : ""}
        <div class="canton-tip-hint">${escHtml(t("canton_map_click_hint"))}</div>`;
    }
    const szTiExtra = primaryOnlySingle.has(ct)
      ? `<div class="canton-tip-note">${escHtml(t("canton_map_sz_ti_note"))}</div>`
      : "";
    return `<strong>${escHtml(ct)} · ${escHtml(cname)}</strong>
      <div class="canton-tip-line">${escHtml(t("canton_map_one_lang"))}</div>
      ${szTiExtra}`;
  }

  function positionTooltip(targetEl, clientX, clientY) {
    if (!wrapEl || !tooltipEl) return;
    const wrapRect = wrapEl.getBoundingClientRect();
    let x;
    let y;
    if (typeof clientX === "number" && typeof clientY === "number") {
      x = clientX - wrapRect.left + 12;
      y = clientY - wrapRect.top + 12;
    } else {
      const elRect = targetEl.getBoundingClientRect();
      x = elRect.left - wrapRect.left + elRect.width / 2;
      y = elRect.top - wrapRect.top + elRect.height / 2 + 12;
    }
    tooltipEl.hidden = false;
    const tw = tooltipEl.offsetWidth || 220;
    const th = tooltipEl.offsetHeight || 80;
    const maxX = Math.max(8, wrapRect.width - tw - 8);
    const maxY = Math.max(8, wrapRect.height - th - 8);
    tooltipEl.style.left = `${Math.max(8, Math.min(x, maxX))}px`;
    tooltipEl.style.top = `${Math.max(8, Math.min(y, maxY))}px`;
  }

  function hideTooltip() {
    if (tooltipEl) tooltipEl.hidden = true;
  }

  mount.querySelectorAll(".canton-map-link, .canton-shape-single").forEach((el) => {
    const ct = el.dataset.ct;
    el.addEventListener("mouseenter", (e) => {
      tooltipEl.innerHTML = buildTooltipHtml(ct);
      positionTooltip(el, e.clientX, e.clientY);
    });
    el.addEventListener("mousemove", (e) => {
      if (!tooltipEl.hidden) positionTooltip(el, e.clientX, e.clientY);
    });
    el.addEventListener("mouseleave", hideTooltip);
    el.addEventListener("focus", () => {
      tooltipEl.innerHTML = buildTooltipHtml(ct);
      positionTooltip(el);
    });
    el.addEventListener("blur", hideTooltip);
    el.addEventListener("keydown", (e) => {
      if (e.key === "Escape") hideTooltip();
    });
  });

  bindTableToggle(
    mount,
    mount.querySelector(".js-chart"),
    mount.querySelector(".js-table"),
    mount.querySelector(".js-toggle"),
    t
  );
}


