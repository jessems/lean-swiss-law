// Cantonal layer views: Cantons overview (#/cantons), Canton detail (#/canton/<ct>),
// Cantonal act detail (#/cact/<ct>/<number>), Cantonal finding detail (#/cfinding/<ct>/<number>/<fid>),
// reusable 2-column side-by-side comparison, and Method page cantonal section.

import { escHtml, foldText, toCsv } from "./state.js";
import { LANG_NAMES, cantonName, fmtNum } from "./i18n.js";
import { renderCantonMap } from "./charts.js";

const VALID_CANTONS = new Set(["BE", "FR", "VS", "GR"]);

function fmtRate(rate, lang) {
  const val = Number(rate ?? 0);
  const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
  return new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 2 }).format(val);
}

function fmtPctVal(val, lang) {
  const num = Number(val ?? 0);
  const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
  return new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(num) + "%";
}

function slugifyNumber(num) {
  return String(num || "").replace(/[^A-Za-z0-9._-]/g, "_");
}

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

function isHeadlineFinding(f) {
  return Boolean(f && f.is_headline && f.group === "candidate");
}

function statusBadgeHtml(f, t) {
  if (isHeadlineFinding(f)) {
    return `<span class="badge badge-kernel">${escHtml(t("cfinding_status_corroborated"))}</span>`;
  }
  if (f.second_status === "contradicted") {
    return `<span class="badge badge-heuristic">${escHtml(t("cfinding_status_contradicted"))}</span>`;
  }
  if (f.second_status === "not_comparable") {
    const why = f.second_reason ? ` (${escHtml(f.second_reason)})` : "";
    return `<span class="badge badge-muted">${escHtml(t("cfinding_status_not_comparable"))}${why}</span>`;
  }
  return `<span class="badge badge-muted">${escHtml(f.second_status || t("cfinding_status_kept_apart"))}</span>`;
}

function portalStatusBadgeHtml(portalStatus, t) {
  const st = portalStatus || "not_checked";
  if (st === "confirmed") {
    return `<span class="badge badge-portal badge-portal-confirmed">${escHtml(t("portal_status_confirmed"))}</span>`;
  }
  if (st === "not_confirmed") {
    return `<span class="badge badge-portal badge-portal-not-confirmed">${escHtml(t("portal_status_not_confirmed"))}</span>`;
  }
  if (st === "not_found") {
    return `<span class="badge badge-portal badge-portal-not-found">${escHtml(t("portal_status_not_found"))}</span>`;
  }
  if (st === "pdf_only") {
    return `<span class="badge badge-portal badge-portal-pdf">${escHtml(t("portal_status_pdf_only"))}</span>`;
  }
  return `<span class="badge badge-portal badge-portal-unchecked">${escHtml(t("portal_status_not_checked"))}</span>`;
}

// ---------------------------------------------------------------------------
// Reusable 2-column side-by-side comparison (DE | FR or DE | IT)
// ---------------------------------------------------------------------------
export function renderBiColumnComparison(finding, languages, portal, t, uiLang) {
  const cls = finding.cls;
  const portalName = (portal && portal.name) || "Official portal";

  const cols = languages.map((l) => {
    const ex = (finding.excerpts && finding.excerpts[l]) || { present: false, items: [], insert_idx: 0 };
    const link = (finding.portal_urls && finding.portal_urls[l]) || (portal && portal.url) || "";
    const langLabel = (LANG_NAMES[l] && LANG_NAMES[l][uiLang]) || l.toUpperCase();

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

    const pa = ex.parent_article;
    const parentHtml = pa
      ? `<div class="tri-parent-box" lang="${l}">
           <div class="tri-container-title">${escHtml([pa.des || pa.eid, pa.heading].filter(Boolean).join(" — "))}</div>
           ${pa.text ? `<div class="tri-intro">${escHtml(pa.text)}</div>` : ""}
         </div>`
      : "";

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

      const fnHtml = (it.fn || [])
        .map((n) => `<div class="repeal-note"><strong>${escHtml(t("repeal_note_label"))}:</strong> ${escHtml(n)}</div>`)
        .join("");

      const numHead = [it.des || it.eid, it.heading].filter(Boolean).join(" ");
      renderedItems.push(`
        <div class="${itemClass}" lang="${l}">
          <div class="prov-item-head">
            <span class="prov-num">${escHtml(numHead)}</span>
            <span class="prov-eid">${escHtml(it.eid)}</span>
          </div>
          <div class="prov-text">${it.text ? escHtml(it.text) : (it.live ? "" : `<em class="muted">${escHtml(t("cantons_no_own_text"))}</em>`)}</div>
          ${fnHtml}
        </div>`);
    }

    const omittedBefore =
      ex.omitted_before > 0
        ? `<div class="tri-omitted">${escHtml(t("omitted_before", { n: ex.omitted_before }))}</div>`
        : "";
    const omittedAfter =
      ex.omitted_after > 0
        ? `<div class="tri-omitted">${escHtml(t("omitted_after", { n: ex.omitted_after }))}</div>`
        : "";

    return `
      <section class="tri-col" aria-label="${escHtml(langLabel)}">
        <header class="tri-col-head">
          <span class="tri-lang">${escHtml(langLabel)}</span>
          ${statusBadge}
        </header>
        <div class="tri-col-body">
          ${parentHtml}
          ${omittedBefore}
          ${renderedItems.join("")}
          ${omittedAfter}
        </div>
        <footer class="tri-col-foot">
          ${
            link
              ? `<a href="${escHtml(link)}" target="_blank" rel="noopener noreferrer">${escHtml(t("cact_portal_open_lang", { portal: portalName }))} (${l.toUpperCase()}) ↗</a>`
              : `<span class="faint">${escHtml(portalName)}</span>`
          }
          <span class="faint mono">${escHtml(portal && portal.host ? portal.host : "")}</span>
        </footer>
      </section>`;
  });

  return `<div class="bi-grid">${cols.join("")}</div>`;
}

// ---------------------------------------------------------------------------
// 1. Cantons Overview Page (#/cantons)
// ---------------------------------------------------------------------------
export async function renderCantonsView(root, ctx) {
  const { t, lang, loadCantonMap, loadCantonSummary } = ctx;
  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let mapData;
  let cs;
  try {
    [mapData, cs] = await Promise.all([loadCantonMap(), loadCantonSummary()]);
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("cantons_page_title"))}</h1><p class="muted">${escHtml(t("canton_map_error"))} (${escHtml(err.message)})</p></div>`;
    return;
  }

  const snap = cs.sources?.snapshot_date || "";
  const order = cs.canton_order || ["BE", "FR", "VS", "GR"];

  const cardsHtml = order
    .map((ct) => {
      const info = cs.cantons[ct];
      if (!info) return "";
      const cname = cantonName(ct, lang);
      const langsStr = (info.languages || []).map((l) => l.toUpperCase()).join(" / ");
      const rate = info.corroboration?.headline?.per_1000_compared_provisions ?? 0;
      const htmlCnt = info.acts.compared_by_class?.html || 0;
      const pdfCnt = info.acts.compared_by_class?.pdf || 0;
      return `
        <article class="panel canton-overview-card">
          <div class="panel-header" style="margin-bottom:0.65rem">
            <div>
              <p class="eyebrow" style="margin-bottom:0.15rem">${escHtml(ct)} · <span class="mono">${escHtml(langsStr)}</span></p>
              <h2 style="margin:0"><a href="#/canton/${encodeURIComponent(ct.toLowerCase())}" style="color:var(--ink);text-decoration:none">${escHtml(cname)}</a></h2>
            </div>
            <a class="btn btn-sm btn-primary" href="#/canton/${encodeURIComponent(ct.toLowerCase())}">${escHtml(t("cantons_card_open"))}</a>
          </div>
          ${ct === "GR" ? `<div class="callout callout-info" style="margin-bottom:0.75rem;font-size:0.82rem">${escHtml(t("canton_map_gr_note"))}</div>` : ""}
          <div class="canton-card-stats">
            <div><span class="faint">${escHtml(t("canton_kpi_compared"))}</span><strong>${escHtml(fmtNum(info.acts.compared, lang))}</strong> <span class="faint" style="font-size:0.78rem">(HTML ${fmtNum(htmlCnt, lang)}${pdfCnt ? `, PDF ${fmtNum(pdfCnt, lang)}` : ""})</span></div>
            <div><span class="faint">${escHtml(t("canton_kpi_provs"))}</span><strong>${escHtml(fmtNum(info.provisions.compared, lang))}</strong></div>
            <div><span class="faint">${escHtml(t("canton_kpi_headline"))}</span><strong>${escHtml(fmtNum(info.corroboration.headline.total, lang))}</strong> <span class="mono faint">(${escHtml(fmtRate(rate, lang))} / 1,000)</span></div>
            <div><span class="faint">${escHtml(t("canton_kpi_kept_apart"))}</span><strong>${escHtml(fmtNum(info.kept_apart.total, lang))}</strong></div>
            <div><span class="faint">${escHtml(t("canton_drift_primary_newer"))}</span><strong>${escHtml(fmtNum(info.version_drift.primary_newer_compared || 0, lang))}</strong></div>
            <div><span class="faint">${escHtml(t("canton_portal_label"))}</span><a href="${escHtml(info.portal.url)}" target="_blank" rel="noopener noreferrer">${escHtml(info.portal.name)} ↗</a></div>
          </div>
        </article>`;
    })
    .join("");

  const rm = cs.romansh || {};
  const romanshCard = rm.available
    ? `<section class="panel" style="border-left:4px solid var(--cb-amber)">
         <h2 style="margin-top:0">${escHtml(t("cantons_romansh_title"))}</h2>
         <p class="muted" style="margin:0;font-size:0.9rem">${escHtml(
           t("cantons_romansh_body", {
             acts: fmtNum(rm.acts_considered || 0, lang),
             rows: fmtNum(rm.rows || 0, lang),
             diff_acts: fmtNum(rm.acts_with_differences || 0, lang),
           })
         )}</p>
       </section>`
    : "";

  root.innerHTML = `
    <div class="container">
      <section class="hero" style="margin-bottom:1.25rem">
        <p class="eyebrow">${escHtml(t("canton_section_eyebrow"))}</p>
        <h1>${escHtml(t("cantons_page_title"))}</h1>
        <p class="lead">${escHtml(t("cantons_page_sub", { snapshot: snap }))}</p>
      </section>

      <section class="section-block">
        <div class="chart-card" id="cantons-page-map"></div>
      </section>

      <section class="section-block">
        <div class="canton-cards-grid">${cardsHtml}</div>
      </section>

      <section class="section-block">${romanshCard}</section>
    </div>`;

  renderCantonMap(root.querySelector("#cantons-page-map"), mapData, cs, t, lang, { showOverviewLink: false });
}

// ---------------------------------------------------------------------------
// 2. Individual Canton Page (#/canton/<ct>)
// ---------------------------------------------------------------------------
export async function renderCantonDetailView(root, ctx, ctCode) {
  const { t, lang, loadCantonSummary, loadCantonActs } = ctx;
  const ct = String(ctCode || "").toUpperCase();
  if (!VALID_CANTONS.has(ct)) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/cantons">${escHtml(t("canton_back"))}</a></div>`;
    return;
  }

  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let cs;
  let actsData;
  try {
    [cs, actsData] = await Promise.all([loadCantonSummary(), loadCantonActs(ct.toLowerCase())]);
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p class="muted">${escHtml(err.message)}</p><a class="btn" href="#/cantons">${escHtml(t("canton_back"))}</a></div>`;
    return;
  }

  const info = cs.cantons[ct];
  const cname = cantonName(ct, lang);
  const langs = info.languages || [];
  const langsStr = langs.map((l) => l.toUpperCase()).join(" / ");
  const htmlCnt = info.acts.compared_by_class?.html || 0;
  const pdfCnt = info.acts.compared_by_class?.pdf || 0;
  const hlTotal = info.corroboration.headline.total;
  const hlRate = fmtRate(info.corroboration.headline.per_1000_compared_provisions ?? 0, lang);
  const snap = cs.sources?.snapshot_date || "";
  const primaryRepo = cs.sources?.primary?.repo || "benjamin-arfa/swiss-law";

  // Switcher pills
  const switcherPills = (cs.canton_order || ["BE", "FR", "VS", "GR"])
    .map(
      (code) =>
        `<a class="pill ${code === ct ? "active" : ""}" href="#/canton/${encodeURIComponent(code.toLowerCase())}">${escHtml(code)} · ${escHtml(cantonName(code, lang))}</a>`
    )
    .join("");

  // Corroboration reasons list
  const corrReasonsList = Object.entries(info.corroboration.reasons || {})
    .map(([k, v]) => `<li><span class="mono">${escHtml(k)}</span>: <strong>${escHtml(fmtNum(v, lang))}</strong></li>`)
    .join("");

  // Portal confirmation block
  const pc = info.portal_confirmation || { available: false };
  const pilotCt = cs.pilot_portal_agreement?.by_canton?.[ct];
  let portalConfHtml = "";
  if (pc.available) {
    const hasRate = pc.rate !== null && pc.rate !== undefined && pc.sampled > 0;
    const rateTxt = hasRate ? fmtPctVal(pc.rate, lang) : "—";
    const ciTxt =
      pc.wilson_low !== null && pc.wilson_low !== undefined && pc.wilson_high !== null && pc.wilson_high !== undefined
        ? `${fmtPctVal(pc.wilson_low, lang)}–${fmtPctVal(pc.wilson_high, lang)}`
        : "—";
    const scopeLabel =
      pc.scope === "all_html_findings"
        ? `Headline: 0 checked · All HTML kept-apart findings (${fmtNum(pc.sampled, lang)} checked):`
        : pc.scope === "headline" || pc.scope === "flat"
        ? `Checked (${fmtNum(pc.sampled, lang)}):`
        : "Headline: 0 · HTML findings: 0 checked";

    const lines = [];
    if (hasRate) {
      lines.push(
        `<div class="faint" style="font-size:0.76rem;margin-top:0.25rem">${escHtml(scopeLabel)}</div>`,
        `<div class="canton-stat-val">${escHtml(rateTxt)} <span class="muted" style="font-size:0.82rem;font-weight:500">(95% Wilson CI ${escHtml(ciTxt)})</span></div>`,
        `<div class="faint" style="font-size:0.8rem">Confirmed: ${fmtNum(pc.confirmed || 0, lang)} / ${fmtNum(pc.sampled || 0, lang)} · Not confirmed: ${fmtNum(pc.not_confirmed || 0, lang)} · Not found: ${fmtNum(pc.not_found || 0, lang)}</div>`
      );
    } else {
      lines.push(`<div class="canton-stat-val muted" style="font-size:0.9rem">${escHtml(scopeLabel)}</div>`);
    }
    if (pc.pdf_findings_not_checkable > 0) {
      lines.push(
        `<div class="faint" style="font-size:0.78rem;margin-top:0.2rem">PDF-derived findings not checkable against HTML portal: ${fmtNum(pc.pdf_findings_not_checkable, lang)}</div>`
      );
    }
    if (pc.recall_sample && pc.recall_sample.acts > 0) {
      const rs = pc.recall_sample;
      const rsCi =
        rs.share_wilson_low_pct !== null && rs.share_wilson_high_pct !== null
          ? ` (95% CI ${fmtPctVal(rs.share_wilson_low_pct, lang)}–${fmtPctVal(rs.share_wilson_high_pct, lang)})`
          : "";
      lines.push(
        `<div class="faint" style="font-size:0.78rem;margin-top:0.2rem">Official portal recall sample: ${fmtNum(rs.acts_with_official_differences, lang)} / ${fmtNum(rs.acts, lang)} acts with official differences${escHtml(rsCi)}</div>`
      );
    }
    portalConfHtml = lines.join("");
  } else {
    portalConfHtml = `
      <div class="canton-stat-val muted">${escHtml(t("canton_not_measured_yet"))}</div>
      ${
        pilotCt
          ? `<div class="faint" style="font-size:0.78rem;margin-top:0.25rem">${escHtml(
              t("canton_portal_pilot_note", {
                n: pilotCt.acts,
                exact: pilotCt.exact_lang_matches,
                langs: pilotCt.langs_checked,
              })
            )}</div>`
          : ""
      }`;
  }

  // Council precision block (per-canton classes when available)
  const precItems = info.precision || [];
  let precHtml = "";
  if (precItems.length) {
    const pRows = precItems
      .map((p) => {
        const clsName = p.class || p.name || "—";
        const judged = p.judged ?? p.n ?? "—";
        const precVal =
          p.precision_pct !== undefined && p.precision_pct !== null
            ? fmtPctVal(p.precision_pct, lang)
            : p.precision !== undefined && p.precision !== null
            ? fmtPctVal(p.precision, lang)
            : "—";
        const intv =
          p.wilson_low_pct !== undefined && p.wilson_low_pct !== null && p.wilson_high_pct !== undefined && p.wilson_high_pct !== null
            ? `${fmtPctVal(p.wilson_low_pct, lang)}–${fmtPctVal(p.wilson_high_pct, lang)}`
            : Array.isArray(p.interval)
            ? `${fmtPctVal(p.interval[0], lang)}–${fmtPctVal(p.interval[1], lang)}`
            : "—";
        return `<tr>
          <td class="mono">${escHtml(clsName)}</td>
          <td class="num">${escHtml(String(judged))}</td>
          <td class="num"><strong>${escHtml(precVal)}</strong></td>
          <td class="num mono">${escHtml(String(intv))}</td>
          <td>${escHtml(p.published_as || p.status || "—")}</td>
        </tr>`;
      })
      .join("");
    precHtml = `
      <div class="table-wrap" style="margin-top:0.35rem">
        <table class="data-table">
          <thead><tr><th>Class</th><th class="num">Judged</th><th class="num">Precision</th><th class="num">95% CI</th><th>Published as</th></tr></thead>
          <tbody>${pRows}</tbody>
        </table>
      </div>
      <p class="faint" style="font-size:0.78rem;margin:0.4rem 0 0">${escHtml(t("canton_precision_note"))}</p>`;
  } else if (cs.precision?.available) {
    precHtml = `
      <div class="canton-stat-val muted" style="font-size:0.9rem">0 findings to judge (${escHtml(ct)})</div>
      <p class="faint" style="font-size:0.78rem;margin:0.25rem 0 0">${escHtml(t("canton_precision_note"))}</p>`;
  } else {
    precHtml = `
      <div class="canton-stat-val muted">${escHtml(t("canton_not_measured_yet"))}</div>
      <p class="faint" style="font-size:0.78rem;margin:0.25rem 0 0">${escHtml(t("canton_precision_note"))}</p>`;
  }

  // Version drift block
  const vd = info.version_drift || {};
  const relC = vd.relation_compared || {};

  // Not-compared table (by reason)
  const ncReasonRows = (info.not_compared_by_reason || [])
    .map(
      (r) => `<tr>
        <td><span class="badge badge-muted">${escHtml(r.cls)}</span></td>
        <td class="mono">${escHtml(r.reason_key)}</td>
        <td class="num"><strong>${escHtml(fmtNum(r.count, lang))}</strong></td>
      </tr>`
    )
    .join("");

  // Kept-apart breakdown table
  const ka = info.kept_apart;
  const ctxDetail = Object.entries(ka.contexts_by_group || {})
    .map(([k, v]) => `${k}: ${fmtNum(v, lang)}`)
    .join(", ");
  const ncCandDetail = Object.entries(ka.not_comparable_reasons || {})
    .map(([k, v]) => `${k}: ${fmtNum(v, lang)}`)
    .join(", ");
  const allCorrDetail = Object.entries(ka.all_corroboration_reasons || {})
    .map(([k, v]) => `${k}: ${fmtNum(v, lang)}`)
    .join(" · ");

  const kaSummaryRows = [
    [t("canton_ka_act_pdf"), ka.act_pdf, ""],
    [t("canton_ka_contexts"), ka.contexts, ctxDetail],
    [t("canton_ka_dup_conflict"), ka.dup_conflict, ""],
    [t("canton_ka_range_pos"), ka.range_or_positional, ""],
    [t("canton_ka_contradicted"), ka.contradicted, ""],
    [t("canton_ka_not_comparable"), ka.not_comparable, ncCandDetail],
  ]
    .map(
      ([label, count, detail]) => `<tr>
        <td>${escHtml(label)}${detail ? `<div class="faint mono" style="font-size:0.75rem">${escHtml(detail)}</div>` : ""}</td>
        <td class="num"><strong>${escHtml(fmtNum(count, lang))}</strong></td>
      </tr>`
    )
    .join("");

  const kaFindingsRows = (actsData.findings || [])
    .slice(0, 300)
    .map((f) => {
      const actHref = `#/cact/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(f.number)}`;
      const finHref = `#/cfinding/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(f.number)}/${encodeURIComponent(f.fid)}`;
      return `<tr>
        <td class="mono"><a href="${actHref}">${escHtml(ct)} ${escHtml(f.number)}</a></td>
        <td><span class="badge ${f.cls === "repealed_live" ? "badge-repealed" : "badge-missing"}">${escHtml(f.cls)}</span></td>
        <td class="mono">${f.src.toUpperCase()} → ${f.dst.toUpperCase()}</td>
        <td class="mono">${escHtml(f.eid)}</td>
        <td class="mono">${escHtml(f.group)}</td>
        <td>${statusBadgeHtml(f, t)}</td>
        <td>${portalStatusBadgeHtml(f.portal_status, t)}</td>
        <td><a class="btn btn-sm" href="${finHref}">${escHtml(t("cact_open_finding"))}</a></td>
      </tr>`;
    })
    .join("");

  // GR Romansh callout
  const rm = cs.romansh || {};
  const grCallout =
    ct === "GR"
      ? `<div class="callout callout-info" style="margin-bottom:1rem">
           <strong>${escHtml(t("canton_map_gr_note"))}.</strong>
           ${
             rm.available
               ? ` ${escHtml(
                   t("cantons_romansh_body", {
                     acts: fmtNum(rm.acts_considered || 0, lang),
                     rows: fmtNum(rm.rows || 0, lang),
                     diff_acts: fmtNum(rm.acts_with_differences || 0, lang),
                   })
                 )}`
               : ""
           }
         </div>`
      : "";

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="#/cantons">${escHtml(t("canton_back"))}</a>
        <span>/</span>
        <span>${escHtml(cname)} (${escHtml(ct)})</span>
      </nav>

      <div class="pill-row" style="margin-top:0">${switcherPills}</div>

      <section class="panel">
        <div class="panel-header">
          <div>
            <p class="eyebrow">${escHtml(t("canton_section_eyebrow"))} · <span class="mono">${escHtml(langsStr)}</span></p>
            <h1>${escHtml(cname)} (${escHtml(ct)})</h1>
          </div>
          <div style="display:flex;gap:0.45rem;flex-wrap:wrap">
            <a class="btn btn-sm" href="${escHtml(info.portal.url)}" target="_blank" rel="noopener noreferrer">${escHtml(t("canton_portal_label"))}: ${escHtml(info.portal.name)} ↗</a>
          </div>
        </div>

        ${grCallout}

        <div class="callout callout-info" style="margin-bottom:1rem">
          ${escHtml(
            t("canton_two_layers_banner", {
              primary_repo: primaryRepo,
              snapshot: snap,
              portal_name: info.portal.name,
              portal_host: info.portal.host,
            })
          )}
        </div>

        <div class="kpi-grid">
          <div class="kpi-tile">
            <div class="kpi-label">${escHtml(t("canton_kpi_compared"))}</div>
            <div class="kpi-val">${escHtml(fmtNum(info.acts.compared, lang))}</div>
            <div class="kpi-sub">${escHtml(
              t("canton_kpi_compared_sub", {
                html: fmtNum(htmlCnt, lang),
                pdf: fmtNum(pdfCnt, lang),
                total: fmtNum(info.acts.total, lang),
              })
            )}</div>
          </div>
          <div class="kpi-tile">
            <div class="kpi-label">${escHtml(t("canton_kpi_provs"))}</div>
            <div class="kpi-val">${escHtml(fmtNum(info.provisions.compared, lang))}</div>
            <div class="kpi-sub">${escHtml(t("canton_kpi_provs_sub"))}</div>
          </div>
          <div class="kpi-tile kpi-accent">
            <div class="kpi-label">${escHtml(t("canton_kpi_headline"))}</div>
            <div class="kpi-val">${escHtml(fmtNum(hlTotal, lang))}</div>
            <div class="kpi-sub">${escHtml(t("canton_kpi_headline_sub", { rate: hlRate }))}</div>
          </div>
          <div class="kpi-tile kpi-muted">
            <div class="kpi-label">${escHtml(t("canton_kpi_kept_apart"))}</div>
            <div class="kpi-val">${escHtml(fmtNum(ka.total, lang))}</div>
            <div class="kpi-sub">${escHtml(t("canton_kpi_kept_apart_sub"))}</div>
          </div>
        </div>
      </section>

      <section class="panel">
        <h2>${escHtml(t("canton_verify_title"))}</h2>
        <div class="canton-verify-grid">
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("canton_corr_title"))}</div>
            <ul class="canton-kv-list">
              <li><span>${escHtml(t("canton_corr_candidates"))}</span><strong>${escHtml(fmtNum(info.corroboration.candidates, lang))}</strong></li>
              <li><span>${escHtml(t("canton_corr_corroborated"))}</span><strong>${escHtml(fmtNum(info.corroboration.status.corroborated || 0, lang))}</strong></li>
              <li><span>${escHtml(t("canton_corr_contradicted"))}</span><strong>${escHtml(fmtNum(info.corroboration.status.contradicted || 0, lang))}</strong></li>
              <li><span>${escHtml(t("canton_corr_not_comparable"))}</span><strong>${escHtml(fmtNum(info.corroboration.status.not_comparable || 0, lang))}</strong></li>
            </ul>
            ${corrReasonsList ? `<ul class="canton-reason-list">${corrReasonsList}</ul>` : ""}
          </div>

          <div class="meta-box">
            <div class="meta-k">${escHtml(t("canton_portal_conf_title"))}</div>
            ${portalConfHtml}
          </div>

          <div class="meta-box">
            <div class="meta-k">${escHtml(t("canton_drift_title"))}</div>
            <ul class="canton-kv-list">
              <li><span>${escHtml(t("canton_drift_primary_newer"))}</span><strong>${escHtml(fmtNum(vd.primary_newer_compared || 0, lang))}</strong></li>
              <li><span>${escHtml(t("canton_drift_equal"))}</span><span>${escHtml(fmtNum(relC.equal || 0, lang))}</span></li>
              <li><span>${escHtml(t("canton_drift_second_newer"))}</span><span>${escHtml(fmtNum(vd.second_newer_compared || 0, lang))}</span></li>
              <li><span>${escHtml(t("canton_drift_unknown"))}</span><span>${escHtml(fmtNum(relC.unknown || 0, lang))}</span></li>
              <li><span>${escHtml(t("canton_drift_primary_only"))}</span><span>${escHtml(fmtNum(vd.primary_only_compared || 0, lang))}</span></li>
            </ul>
          </div>

          <div class="meta-box">
            <div class="meta-k">${escHtml(t("canton_precision_title"))}</div>
            ${precHtml}
          </div>
        </div>
      </section>

      <details class="panel-details">
        <summary>${escHtml(t("canton_ka_summary", { n: fmtNum(ka.total, lang) }))}</summary>
        <p class="muted" style="font-size:0.86rem;margin-top:0">${escHtml(t("canton_ka_intro"))}</p>
        <div class="table-wrap" style="margin-bottom:0.85rem">
          <table class="data-table">
            <thead><tr><th>${escHtml(t("cfinding_group_label"))}</th><th class="num">Rows</th></tr></thead>
            <tbody>${kaSummaryRows}</tbody>
          </table>
        </div>
        ${allCorrDetail ? `<p class="faint mono" style="font-size:0.76rem;margin-bottom:0.85rem">All findings corroboration breakdown: ${escHtml(allCorrDetail)}</p>` : ""}
        ${
          actsData.findings.length
            ? `<div class="toolbar">
                 <h3 style="margin:0;font-size:0.95rem">${escHtml(t("canton_ka_all_rows_title", { n: fmtNum(actsData.findings.length, lang) }))}</h3>
                 <button type="button" class="btn btn-sm" id="canton-findings-csv">${escHtml(t("download_csv"))}</button>
               </div>
               <div class="table-wrap">
                 <table class="data-table">
                   <thead>
                     <tr>
                       <th>${escHtml(t("canton_acts_col_num"))}</th>
                       <th>${escHtml(t("col_class"))}</th>
                       <th>${escHtml(t("col_pair"))}</th>
                       <th>${escHtml(t("col_eid"))}</th>
                       <th>${escHtml(t("cfinding_group_label"))}</th>
                       <th>${escHtml(t("cfinding_corr_label"))}</th>
                       <th>${escHtml(t("cfinding_portal_status_label"))}</th>
                       <th>${escHtml(t("col_action"))}</th>
                     </tr>
                   </thead>
                   <tbody>${kaFindingsRows}</tbody>
                 </table>
               </div>`
            : `<p class="muted" style="margin:0">${escHtml(t("canton_ka_empty"))}</p>`
        }
      </details>

      <details class="panel-details">
        <summary>${escHtml(t("canton_nc_summary", { n: fmtNum(info.acts.not_compared, lang) }))}</summary>
        <div class="toolbar">
          <span class="faint" style="font-size:0.82rem">${escHtml(fmtNum(info.acts.not_compared, lang))} acts</span>
          <button type="button" class="btn btn-sm" id="canton-nc-csv">${escHtml(t("download_csv"))}</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${escHtml(t("canton_nc_col_class"))}</th>
                <th>${escHtml(t("canton_nc_col_reason"))}</th>
                <th class="num">${escHtml(t("canton_nc_col_count"))}</th>
              </tr>
            </thead>
            <tbody>${ncReasonRows}</tbody>
          </table>
        </div>
      </details>

      <section class="panel">
        <div class="panel-header">
          <h2 style="margin:0">${escHtml(t("canton_acts_title", { n: fmtNum(actsData.acts.length, lang) }))}</h2>
          <div style="display:flex;gap:0.45rem;flex-wrap:wrap">
            <input type="search" id="canton-acts-q" placeholder="${escHtml(t("canton_acts_filter_placeholder"))}" aria-label="${escHtml(t("canton_acts_filter_placeholder"))}" style="min-width:190px">
            <select id="canton-acts-cls" aria-label="Filter acts">
              <option value="all">${escHtml(t("canton_acts_filter_all"))}</option>
              <option value="html">${escHtml(t("canton_acts_filter_html"))}</option>
              ${pdfCnt > 0 ? `<option value="pdf">${escHtml(t("canton_acts_filter_pdf"))}</option>` : ""}
              <option value="findings">${escHtml(t("canton_acts_filter_findings"))}</option>
            </select>
            <button type="button" class="btn btn-sm" id="canton-acts-csv">${escHtml(t("download_csv"))}</button>
          </div>
        </div>
        <div id="canton-acts-mount"></div>
      </section>
    </div>`;

  // Wire CSV buttons for kept-apart & not-compared
  const fCsvBtn = root.querySelector("#canton-findings-csv");
  if (fCsvBtn) {
    fCsvBtn.addEventListener("click", () => {
      const hdr = ["actid", "number", "class", "src", "dst", "eid", "kind", "ctx", "group", "is_headline", "second_status", "second_reason", "portal_status", "url_src", "url_dst"];
      const rows = actsData.findings.map((f) => [f.actid, f.number, f.cls, f.src, f.dst, f.eid, f.kind, f.ctx, f.group, f.is_headline, f.second_status, f.second_reason, f.portal_status || "not_checked", f.url_src, f.url_dst]);
      triggerCsvDownload(`lean-swiss-law-canton-${ct.toLowerCase()}-findings.csv`, hdr, rows);
    });
  }
  const ncCsvBtn = root.querySelector("#canton-nc-csv");
  if (ncCsvBtn) {
    ncCsvBtn.addEventListener("click", () => {
      const hdr = ["actid", "number", "class", "reason", "langs_present", "versions"];
      const rows = actsData.not_compared.map((r) => [r.actid, r.number, r.cls, r.reason, r.langs_present, r.versions]);
      triggerCsvDownload(`lean-swiss-law-canton-${ct.toLowerCase()}-not-compared.csv`, hdr, rows);
    });
  }

  // Interactive compared acts table with filtering & pagination
  const qInput = root.querySelector("#canton-acts-q");
  const clsSelect = root.querySelector("#canton-acts-cls");
  const actsMount = root.querySelector("#canton-acts-mount");
  const actsCsvBtn = root.querySelector("#canton-acts-csv");
  const pageSize = 50;
  let page = 1;
  let currentFiltered = actsData.acts;

  function renderActsTable() {
    const q = foldText(qInput.value);
    const mode = clsSelect.value;
    currentFiltered = actsData.acts.filter((a) => {
      if (mode === "html" && a.cls !== "html") return false;
      if (mode === "pdf" && a.cls !== "pdf") return false;
      if (mode === "findings" && a.findings_total <= 0) return false;
      if (q) {
        const hay = foldText(`${ct} ${a.number} ${langs.map((l) => a.titles[l] || "").join(" ")}`);
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const total = currentFiltered.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    if (page > totalPages) page = totalPages;
    const slice = currentFiltered.slice((page - 1) * pageSize, page * pageSize);

    const langHeaders = langs.map((l) => `<th>${escHtml(t("col_title"))} (${l.toUpperCase()})</th>`).join("");
    const rowsHtml = slice
      .map((a) => {
        const actHref = `#/cact/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(a.number)}`;
        const titleCells = langs
          .map(
            (l) =>
              `<td lang="${l}"><a href="${actHref}" style="color:var(--ink);text-decoration:none">${escHtml(a.titles[l] || "—")}</a></td>`
          )
          .join("");
        const portalLinks = langs
          .map((l) =>
            a.urls[l]
              ? `<a href="${escHtml(a.urls[l])}" target="_blank" rel="noopener noreferrer" class="mono">${l.toUpperCase()} ↗</a>`
              : ""
          )
          .filter(Boolean)
          .join(" · ");
        return `<tr>
          <td class="mono" style="white-space:nowrap"><a href="${actHref}">${escHtml(a.number)}</a></td>
          <td><span class="badge ${a.cls === "pdf" ? "badge-heuristic" : "badge-kernel"}">${escHtml(a.cls)}</span>${a.dup_conflict ? ` <span class="badge badge-muted">dup</span>` : ""}</td>
          ${titleCells}
          <td class="num">${escHtml(fmtNum(a.nodes_max, lang))}</td>
          <td class="num">${a.findings_total ? `<strong>${escHtml(fmtNum(a.findings_total, lang))}</strong>` : "0"}</td>
          <td class="mono" style="white-space:nowrap">${escHtml(a.version || "—")}</td>
          <td style="white-space:nowrap">${portalLinks || "—"}</td>
        </tr>`;
      })
      .join("");

    actsMount.innerHTML = `
      <p class="faint" style="font-size:0.82rem;margin-top:0">${escHtml(t("showing_rows", { shown: fmtNum(slice.length, lang), total: fmtNum(total, lang) }))}</p>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>${escHtml(t("canton_acts_col_num"))}</th>
              <th>${escHtml(t("canton_acts_col_class"))}</th>
              ${langHeaders}
              <th class="num">${escHtml(t("canton_acts_col_nodes"))}</th>
              <th class="num">${escHtml(t("canton_acts_col_findings"))}</th>
              <th>${escHtml(t("canton_acts_col_version"))}</th>
              <th>${escHtml(t("canton_acts_col_portal"))}</th>
            </tr>
          </thead>
          <tbody>${rowsHtml || `<tr><td colspan="${5 + langs.length}" class="muted">${escHtml(t("search_empty"))}</td></tr>`}</tbody>
        </table>
      </div>
      <div class="pagination">
        <span class="muted">Page ${page} / ${totalPages} (${fmtNum(total, lang)})</span>
        <div style="display:flex;gap:0.4rem">
          <button type="button" class="btn btn-sm" id="cacts-prev" ${page <= 1 ? "disabled" : ""}>${escHtml(t("prev"))}</button>
          <button type="button" class="btn btn-sm" id="cacts-next" ${page >= totalPages ? "disabled" : ""}>${escHtml(t("next"))}</button>
        </div>
      </div>`;

    actsMount.querySelector("#cacts-prev").addEventListener("click", () => {
      if (page > 1) {
        page--;
        renderActsTable();
      }
    });
    actsMount.querySelector("#cacts-next").addEventListener("click", () => {
      if (page < totalPages) {
        page++;
        renderActsTable();
      }
    });
  }

  qInput.addEventListener("input", () => {
    page = 1;
    renderActsTable();
  });
  clsSelect.addEventListener("change", () => {
    page = 1;
    renderActsTable();
  });
  actsCsvBtn.addEventListener("click", () => {
    const hdr = ["actid", "canton", "number", "class", "version", ...langs.map((l) => `title_${l}`), ...langs.map((l) => `url_${l}`), "nodes_max", "findings_total", "headline_total"];
    const rows = currentFiltered.map((a) => [a.actid, ct, a.number, a.cls, a.version, ...langs.map((l) => a.titles[l] || ""), ...langs.map((l) => a.urls[l] || ""), a.nodes_max, a.findings_total, a.headline_total]);
    triggerCsvDownload(`lean-swiss-law-canton-${ct.toLowerCase()}-acts.csv`, hdr, rows);
  });

  renderActsTable();
}

// ---------------------------------------------------------------------------
// 3. Cantonal Act Detail View (#/cact/<ct>/<number>)
// ---------------------------------------------------------------------------
export async function renderCantonActView(root, ctx, ctCode, number) {
  const { t, lang, loadCantonSummary, loadCantonActs, loadCantonActFindings } = ctx;
  const ct = String(ctCode || "").toUpperCase();
  if (!VALID_CANTONS.has(ct)) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/cantons">${escHtml(t("canton_back"))}</a></div>`;
    return;
  }

  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let cs;
  let actsData;
  try {
    [cs, actsData] = await Promise.all([loadCantonSummary(), loadCantonActs(ct.toLowerCase())]);
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p class="muted">${escHtml(err.message)}</p><a class="btn" href="#/cantons">${escHtml(t("canton_back"))}</a></div>`;
    return;
  }

  const targetSlug = slugifyNumber(number);
  const act = actsData.acts.find((a) => a.number === number || a.slug === targetSlug);
  if (!act) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/canton/${encodeURIComponent(ct.toLowerCase())}">${escHtml(t("cact_back_canton", { canton: cantonName(ct, lang) }))}</a></div>`;
    return;
  }

  let findingsList = [];
  if (act.findings_total > 0) {
    try {
      const fData = await loadCantonActFindings(ct.toLowerCase(), act.slug);
      findingsList = fData.findings || [];
    } catch {
      findingsList = [];
    }
  }

  const langs = actsData.languages || cs.cantons[ct].languages;
  const portal = actsData.portal || cs.cantons[ct].portal;
  const cname = cantonName(ct, lang);
  const prefLang = langs.includes(lang) ? lang : langs[0];
  const mainTitle = act.titles[prefLang] || act.titles[langs[0]] || `${ct} ${act.number}`;
  const snap = cs.sources?.snapshot_date || "";
  const primaryRepo = cs.sources?.primary?.repo || "benjamin-arfa/swiss-law";

  const titlesBlock = langs
    .map((l) => `<div><strong>${l.toUpperCase()}:</strong> <span lang="${l}">${escHtml(act.titles[l] || "—")}</span></div>`)
    .join("");

  const portalLinksBlock = langs
    .map((l) =>
      act.urls[l]
        ? `<a href="${escHtml(act.urls[l])}" target="_blank" rel="noopener noreferrer">${escHtml(portal.name)} (${l.toUpperCase()}) ↗</a>`
        : ""
    )
    .filter(Boolean)
    .join("");

  const nodesStr = langs.map((l) => `${l.toUpperCase()}: ${fmtNum(act.nodes[l] || 0, lang)}`).join(" · ");

  const hlFindings = findingsList.filter((f) => isHeadlineFinding(f));
  const kaFindings = findingsList.filter((f) => !isHeadlineFinding(f));

  function renderFindingsTable(list) {
    const rows = list
      .map((f) => {
        const pairsStr = f.pairs.map((p) => `${p[0].toUpperCase()} → ${p[1].toUpperCase()}`).join(", ");
        const finHref = `#/cfinding/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(act.number)}/${encodeURIComponent(f.fid)}`;
        return `<tr>
          <td><span class="badge ${f.cls === "repealed_live" ? "badge-repealed" : "badge-missing"}">${escHtml(f.cls)}</span></td>
          <td class="mono">${escHtml(pairsStr)}</td>
          <td class="mono">${escHtml(f.eid)}</td>
          <td class="mono">${escHtml(f.group)}</td>
          <td>${statusBadgeHtml(f, t)}</td>
          <td>${portalStatusBadgeHtml(f.portal_status, t)}</td>
          <td><a class="btn btn-sm" href="${finHref}">${escHtml(t("cact_open_finding"))}</a></td>
        </tr>`;
      })
      .join("");
    return `
      <div class="table-wrap" style="margin-bottom:0.85rem">
        <table class="data-table">
          <thead>
            <tr>
              <th>${escHtml(t("col_class"))}</th>
              <th>${escHtml(t("col_pair"))}</th>
              <th>${escHtml(t("col_eid"))}</th>
              <th>${escHtml(t("cfinding_group_label"))}</th>
              <th>${escHtml(t("cfinding_corr_label"))}</th>
              <th>${escHtml(t("cfinding_portal_status_label"))}</th>
              <th>${escHtml(t("col_action"))}</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }

  function renderFindingCards(list) {
    return list
      .map((f) => {
        const isHl = isHeadlineFinding(f);
        const pairsStr = f.pairs.map((p) => `${p[0].toUpperCase()} → ${p[1].toUpperCase()}`).join(", ");
        const finHref = `#/cfinding/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(act.number)}/${encodeURIComponent(f.fid)}`;
        const clsBadge =
          f.cls === "repealed_live"
            ? `<span class="badge badge-repealed">${escHtml(t("cls_repealed_live"))}</span>`
            : `<span class="badge badge-missing">${escHtml(t("cls_missing"))}</span>`;
        return `
          <article class="panel" style="margin-top:0.85rem">
            <div class="panel-header">
              <div class="cfinding-badges">
                ${clsBadge}
                <span class="badge ${isHl ? "badge-kernel" : "badge-muted"}">${escHtml(isHl ? t("cfinding_status_headline") : t("cfinding_status_kept_apart"))}</span>
                <span class="badge badge-muted">${escHtml(f.group)}</span>
                ${statusBadgeHtml(f, t)}
                ${portalStatusBadgeHtml(f.portal_status, t)}
                <strong class="mono" style="margin-left:0.25rem">${escHtml(f.eid)}</strong>
                ${f.des ? `<span class="muted">(${escHtml(f.des)})</span>` : ""}
              </div>
              <div style="display:flex;gap:0.45rem;align-items:center;flex-wrap:wrap">
                <span class="faint mono" style="font-size:0.78rem">${escHtml(pairsStr)}</span>
                <a class="btn btn-sm btn-primary no-print" href="${finHref}">${escHtml(t("cact_open_finding"))}</a>
              </div>
            </div>
            ${renderBiColumnComparison(f, langs, portal, t, lang)}
          </article>`;
      })
      .join("");
  }

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="#/cantons">${escHtml(t("canton_back"))}</a>
        <span>/</span>
        <a href="#/canton/${encodeURIComponent(ct.toLowerCase())}">${escHtml(cname)} (${escHtml(ct)})</a>
        <span>/</span>
        <span class="mono">${escHtml(ct)} ${escHtml(act.number)}</span>
      </nav>

      <div class="panel">
        <div class="panel-header">
          <div>
            <p class="eyebrow">${escHtml(ct)} ${escHtml(act.number)} · <span class="mono">${escHtml(langs.map((l) => l.toUpperCase()).join(" / "))}</span></p>
            <h1>${escHtml(mainTitle)}</h1>
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap" class="no-print">
            <button type="button" class="btn btn-sm" id="cact-print-btn">${escHtml(t("act_print"))}</button>
          </div>
        </div>

        <div style="margin-bottom:0.85rem;font-size:0.88rem">${titlesBlock}</div>

        ${act.dup_conflict ? `<div class="callout callout-warn">${escHtml(t("cact_dup_banner"))}</div>` : ""}
        ${act.cls === "pdf" ? `<div class="callout callout-warn">${escHtml(t("cact_pdf_banner"))}</div>` : ""}
        <div class="callout callout-info">${escHtml(t("cact_two_layers_note", { primary_repo: primaryRepo, snapshot: snap, portal_name: portal.name }))}</div>

        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cact_class_label"))}</div>
            <div class="meta-v mono">${escHtml(act.cls)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cact_version_label"))}</div>
            <div class="meta-v mono">${escHtml(act.version || "—")}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("act_nodes_label"))}</div>
            <div class="meta-v mono">${escHtml(nodesStr)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cact_provs_label"))}</div>
            <div class="meta-v mono">${escHtml(fmtNum(act.common_body_designation, lang))}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cact_portal_links"))}</div>
            <div class="meta-v" style="display:flex;gap:0.65rem;flex-wrap:wrap;font-size:0.84rem">${portalLinksBlock || "—"}</div>
          </div>
          <div class="meta-box" style="grid-column:1 / -1">
            <div class="meta-k">${escHtml(t("act_lean_label"))} &amp; ${escHtml(t("act_theorems_label"))}</div>
            <div style="font-size:0.83rem;margin-top:0.2rem">
              Data: <code>${escHtml(act.module)}</code> · Theorem: <code>${escHtml(act.theorem)}</code>
            </div>
          </div>
        </div>
      </div>

      ${
        findingsList.length === 0
          ? `<section class="section-block"><div class="panel"><p class="muted" style="margin:0">${escHtml(t("cact_no_findings"))}</p></div></section>`
          : `${
              hlFindings.length
                ? `<section class="section-block">
                     <h2>${escHtml(t("cact_hl_section"))} <span class="badge badge-kernel">${fmtNum(hlFindings.length, lang)}</span></h2>
                     ${renderFindingsTable(hlFindings)}
                     ${renderFindingCards(hlFindings)}
                   </section>`
                : ""
            }
            ${
              kaFindings.length
                ? `<section class="section-block">
                     <h2>${escHtml(t("cact_ka_section"))} <span class="badge badge-muted">${fmtNum(kaFindings.length, lang)}</span></h2>
                     ${renderFindingsTable(kaFindings)}
                     ${renderFindingCards(kaFindings)}
                   </section>`
                : ""
            }`
      }
    </div>`;

  root.querySelector("#cact-print-btn").addEventListener("click", () => window.print());
}

// ---------------------------------------------------------------------------
// 4. Cantonal Finding Detail View (#/cfinding/<ct>/<number>/<fid>)
// ---------------------------------------------------------------------------
export async function renderCantonFindingView(root, ctx, ctCode, number, fid) {
  const { t, lang, loadCantonSummary, loadCantonActFindings } = ctx;
  const ct = String(ctCode || "").toUpperCase();
  const slug = slugifyNumber(number);
  if (!VALID_CANTONS.has(ct) || !slug || !fid) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/cantons">${escHtml(t("canton_back"))}</a></div>`;
    return;
  }

  root.innerHTML = `<div class="container"><p class="muted">${escHtml(t("loading"))}</p></div>`;

  let cs;
  let fData;
  try {
    [cs, fData] = await Promise.all([loadCantonSummary(), loadCantonActFindings(ct.toLowerCase(), slug)]);
  } catch {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/canton/${encodeURIComponent(ct.toLowerCase())}">${escHtml(t("cact_back_canton", { canton: cantonName(ct, lang) }))}</a></div>`;
    return;
  }

  const finding = (fData.findings || []).find((f) => f.fid === fid);
  if (!finding) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("not_found_title"))}</h1><p>${escHtml(t("not_found_body"))}</p><a class="btn" href="#/cact/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(number)}">${escHtml(t("open_act"))}</a></div>`;
    return;
  }

  const isHl = isHeadlineFinding(finding);
  const act = fData.act;
  const langs = fData.languages || cs.cantons[ct].languages;
  const portal = fData.portal || cs.cantons[ct].portal;
  const cname = cantonName(ct, lang);
  const prefLang = langs.includes(lang) ? lang : langs[0];
  const actTitle = act.titles[prefLang] || act.titles[langs[0]] || `${ct} ${act.number}`;
  const pairsText = finding.pairs.map((p) => `${p[0].toUpperCase()} → ${p[1].toUpperCase()}`).join(", ");
  const clsBadge =
    finding.cls === "repealed_live"
      ? `<span class="badge badge-repealed">${escHtml(t("cls_repealed_live"))}</span>`
      : `<span class="badge badge-missing">${escHtml(t("cls_missing"))}</span>`;
  const snap = cs.sources?.snapshot_date || "";
  const primaryRepo = cs.sources?.primary?.repo || "benjamin-arfa/swiss-law";
  const actHref = `#/cact/${encodeURIComponent(ct.toLowerCase())}/${encodeURIComponent(act.number)}`;

  root.innerHTML = `
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="#/cantons">${escHtml(t("canton_back"))}</a>
        <span>/</span>
        <a href="#/canton/${encodeURIComponent(ct.toLowerCase())}">${escHtml(cname)} (${escHtml(ct)})</a>
        <span>/</span>
        <a href="${actHref}">${escHtml(ct)} ${escHtml(act.number)}</a>
        <span>/</span>
        <span class="mono">${escHtml(finding.eid)}</span>
      </nav>

      <div class="panel">
        <div class="panel-header">
          <div>
            <div class="cfinding-badges" style="margin-bottom:0.35rem">
              ${clsBadge}
              <span class="badge ${isHl ? "badge-kernel" : "badge-muted"}">${escHtml(isHl ? t("cfinding_status_headline") : t("cfinding_status_kept_apart"))}</span>
              ${statusBadgeHtml(finding, t)}
              ${portalStatusBadgeHtml(finding.portal_status, t)}
            </div>
            <h1 class="mono" style="font-size:1.35rem">${escHtml(ct)} ${escHtml(act.number)} · ${escHtml(finding.eid)}</h1>
            <p class="muted" style="margin:0.2rem 0 0"><a href="${actHref}">${escHtml(actTitle)}</a></p>
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap" class="no-print">
            <button type="button" class="btn btn-sm" id="cfinding-copy-btn">${escHtml(t("finding_copy_permalink"))}</button>
            <a class="btn btn-sm" href="${actHref}">${escHtml(t("open_act"))}</a>
          </div>
        </div>

        <div class="callout callout-info">${escHtml(t("cact_two_layers_note", { primary_repo: primaryRepo, snapshot: snap, portal_name: portal.name }))}</div>

        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("finding_pairs_label"))}</div>
            <div class="meta-v mono">${escHtml(pairsText)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cfinding_group_label"))}</div>
            <div class="meta-v mono">${escHtml(finding.group)} <span class="badge ${isHl ? "badge-kernel" : "badge-muted"}" style="margin-left:0.25rem">${escHtml(isHl ? t("cfinding_status_headline") : t("cfinding_status_kept_apart"))}</span></div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cfinding_corr_label"))}</div>
            <div class="meta-v mono">${escHtml(finding.second_status)}${finding.second_reason ? ` (${escHtml(finding.second_reason)})` : ""}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("cfinding_portal_status_label"))}</div>
            <div class="meta-v">${portalStatusBadgeHtml(finding.portal_status, t)}</div>
          </div>
          <div class="meta-box">
            <div class="meta-k">${escHtml(t("col_kind"))} / ${escHtml(t("col_ctx"))}</div>
            <div class="meta-v mono">${escHtml(finding.kind)} · ${escHtml(finding.ctx)} (${escHtml(finding.id_kind)})</div>
          </div>
          <div class="meta-box" style="grid-column:1 / -1">
            <div class="meta-k">${escHtml(t("finding_theorem_label"))}</div>
            <div class="meta-v mono"><code>${escHtml(act.theorem)}</code> (data: <code>${escHtml(act.module)}</code>)</div>
          </div>
        </div>
      </div>

      <section class="section-block">
        <h2>${escHtml(t("cfinding_side_by_side"))}</h2>
        ${renderBiColumnComparison(finding, langs, portal, t, lang)}
      </section>
    </div>`;

  root.querySelector("#cfinding-copy-btn").addEventListener("click", (e) => {
    copyText(window.location.href, e.currentTarget, t("copied"));
  });
}

// ---------------------------------------------------------------------------
// 5. Method Page: Cantonal Layer Section
// ---------------------------------------------------------------------------
export function renderMethodCantonSection(mount, cs, t, lang) {
  const src = cs.sources || {};
  const pri = src.primary || {};
  const sec = src.second_reader || {};
  const rm = cs.romansh || {};
  const order = cs.canton_order || ["BE", "FR", "VS", "GR"];

  const rowsHtml = order
    .map((ct) => {
      const info = cs.cantons[ct];
      if (!info) return "";
      const langsStr = (info.languages || []).map((l) => l.toUpperCase()).join("/");
      const rate = fmtRate(info.corroboration?.headline?.per_1000_compared_provisions ?? 0, lang);
      return `<tr>
        <td><a href="#/canton/${encodeURIComponent(ct.toLowerCase())}"><strong>${escHtml(ct)}</strong> · ${escHtml(cantonName(ct, lang))}</a></td>
        <td class="mono">${escHtml(langsStr)}</td>
        <td class="num">${escHtml(fmtNum(info.acts.compared, lang))}</td>
        <td class="num">${escHtml(fmtNum(info.provisions.compared, lang))}</td>
        <td class="num">${escHtml(fmtNum(info.corroboration.candidates, lang))}</td>
        <td class="num"><strong>${escHtml(fmtNum(info.corroboration.headline.total, lang))}</strong></td>
        <td class="num">${escHtml(fmtNum(info.corroboration.status.contradicted || 0, lang))}</td>
        <td class="num">${escHtml(fmtNum(info.corroboration.status.not_comparable || 0, lang))}</td>
        <td class="num mono">${escHtml(rate)}</td>
        <td class="num">${escHtml(fmtNum(info.kept_apart.total, lang))}</td>
        <td class="num">${escHtml(fmtNum(info.version_drift.primary_newer_compared || 0, lang))}</td>
      </tr>`;
    })
    .join("");

  mount.innerHTML = `
    <section class="panel" id="method-cantonal-layer">
      <p class="eyebrow">${escHtml(t("canton_section_eyebrow"))}</p>
      <h2>${escHtml(t("method_canton_title"))}</h2>
      <p class="muted" style="margin-top:0">${escHtml(t("method_canton_intro"))}</p>

      <div class="callout callout-info" style="margin-bottom:1rem">
        <strong>${escHtml(t("method_canton_layers_title"))}:</strong>
        ${escHtml(t("method_canton_layers_body", { snapshot: src.snapshot_date || "" }))}
      </div>

      <h3>${escHtml(t("method_canton_sources_title"))}</h3>
      <div class="meta-grid" style="margin-bottom:1rem">
        <div class="meta-box">
          <div class="meta-k">Primary rendering (Lean data &amp; kernel theorems)</div>
          <div class="meta-v"><a href="${escHtml(pri.url || "https://github.com/benjamin-arfa/swiss-law")}" target="_blank" rel="noopener noreferrer">${escHtml(pri.repo || "benjamin-arfa/swiss-law")} ↗</a></div>
          <div class="faint" style="font-size:0.78rem;margin-top:0.2rem">
            Licence: <strong>${escHtml(pri.licence || "MIT")}</strong> · Commit: <code>${escHtml(pri.commit_short || pri.commit || "")}</code> (${escHtml(pri.commit_date || "")}) · Cloned: <span class="mono">${escHtml(pri.snapshot_date || "")}</span>
          </div>
        </div>
        <div class="meta-box">
          <div class="meta-k">Second reader (corroboration only, Python)</div>
          <div class="meta-v"><a href="${escHtml(sec.url || "https://github.com/jonashertner/swisslaw-git")}" target="_blank" rel="noopener noreferrer">${escHtml(sec.repo || "jonashertner/swisslaw-git")} ↗</a></div>
          <div class="faint" style="font-size:0.78rem;margin-top:0.2rem">
            Licence: <strong>${escHtml(sec.licence || "CC0")}</strong> (${escHtml(sec.copyright_note || "Art. 5 URG")}) · Commit: <code>${escHtml(sec.commit_short || sec.commit || "")}</code> (last version ${escHtml(sec.version_date || "")}) · Cloned: <span class="mono">${escHtml(sec.snapshot_date || "")}</span>
          </div>
        </div>
        <div class="meta-box">
          <div class="meta-k">Lean 4 cantonal theorems</div>
          <div class="meta-v mono">${escHtml(fmtNum(cs.lean?.cross_theorems || 0, lang))}</div>
          <div class="faint" style="font-size:0.78rem;margin-top:0.2rem">Core Lean 4 <code>decide +kernel</code> (separate from federal theorems)</div>
        </div>
      </div>

      <h3>${escHtml(t("method_canton_corr_title"))}</h3>
      <p class="muted" style="font-size:0.88rem">${escHtml(t("method_canton_corr_body"))}</p>
      <div class="table-wrap" style="margin-bottom:1rem">
        <table class="data-table">
          <thead>
            <tr>
              <th>${escHtml(t("canton_map_col_canton"))}</th>
              <th>${escHtml(t("canton_map_col_langs"))}</th>
              <th class="num">${escHtml(t("canton_map_col_acts"))}</th>
              <th class="num">${escHtml(t("canton_map_col_provs"))}</th>
              <th class="num">Candidates</th>
              <th class="num">Corroborated</th>
              <th class="num">Disagree</th>
              <th class="num">Not comp.</th>
              <th class="num">/ 1,000</th>
              <th class="num">Kept apart</th>
              <th class="num">Primary newer</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>

      <div class="explain-grid" style="margin-top:0.5rem">
        <div class="meta-box">
          <div class="meta-k">${escHtml(t("method_canton_romansh_title"))}</div>
          <p class="muted" style="font-size:0.84rem;margin:0.3rem 0 0">${escHtml(
            t("method_canton_romansh_body", {
              acts: fmtNum(rm.acts_considered || 0, lang),
              rows: fmtNum(rm.rows || 0, lang),
            })
          )}</p>
        </div>
        <div class="meta-box">
          <div class="meta-k">${escHtml(t("method_canton_kept_apart_title"))}</div>
          <p class="muted" style="font-size:0.84rem;margin:0.3rem 0 0">${escHtml(t("method_canton_kept_apart_body"))}</p>
        </div>
      </div>
    </section>`;
}
