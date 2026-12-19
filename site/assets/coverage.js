import { escHtml as h, buildHash } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";
import { coverageText } from "./coverageText.js";
import {
  MISSING,
  OUTSIDE,
  NO_INPUT,
  recordFilters,
  testFilters,
  unpack,
  pageSize,
  initialFilters,
  inventory,
  testCounts,
  selectRecords,
  exportRows,
} from "./coverageModel.js";
import { structureSection, wireStructure } from "./coverageStructure.js";

// One sourced case per check, shown in the tooltip and the expanded help.
const exampleAct = {
  dates: "CH/817.023.41",
  structure: "CH/220",
  numbering: "CH/131.211",
  references: "CH/116",
  local: "BE/152.11",
  links: "CH/101",
  figures: "CH/101",
  wording: "CH/921.01",
  negation: "CH/101",
};
const exampleTip = (test, s) =>
  `<span class="cv-exwrap"><button type="button" class="cv-ex" aria-expanded="false" aria-controls="cv-tip-${test}" data-tip="${test}">${s("example")}</button><span class="cv-tip" id="cv-tip-${test}" role="note"><b>${s("example")}</b> ${s(test + "Ex")}${exampleAct[test] ? ` <button type="button" data-example="${test}">${s("showExample")} ↓</button>` : ""}</span></span>`;

const mapForAct = (r) =>
  buildHash("explore", {
    canton: r.code === "CH" ? "" : r.code,
    list: r.code,
    filter: "all",
    q: r.number,
    exact: "1",
  });
const lookupMap = (code) => buildHash("explore", { canton: code !== "CH" ? code : "", focus: "map" });
const ext = (url, label) => `<a href="${h(url)}" target="_blank" rel="noopener noreferrer">${h(label)} ↗</a>`;
const link = (url, label) => `<a href="${h(url)}">${h(label)} →</a>`;
const option = (value, label, active) =>
  `<option value="${h(value)}"${active === value ? " selected" : ""}>${h(label)}</option>`;
const percent = (n, d, lang) =>
  fmtNum(n === d ? 100 : Math.min(99.9, Math.round((1000 * n) / d) / 10), lang) + "%";
const chart = (parts, total) =>
  `<span class="cv-bar" aria-hidden="true">${parts.map(([cls, n]) => (n ? `<span class="${cls}" style="flex:${n}"></span>` : "")).join("")}${total ? "" : '<span class="cv-off"></span>'}</span>`;

function inventoryPanel({ code, heading, subtitle, rows, num, s, note = "" }) {
  const v = inventory(rows);
  const parts = ["complete", "partial", "none"];
  const subset = (filter, text) =>
    `<button type="button" data-list="${code}" data-show="${filter}">${text}</button>`;
  const footer =
    code === "CH"
      ? `${num(v.read)} ${s("markup")} · ${num(v.parsed)} ${s("parse")}`
      : `${num(v.parsed)} ${s("parseCt")}${v.comparisonOnly ? ` · ${num(v.comparisonOnly)} ${s("compOnly")}` : ""}${note ? `<br>${note}` : ""}`;
  return `<article class="cv-inventory">
    <h2>${heading}</h2><p>${subtitle}</p>
    <div class="cv-total">${subset("all", `<strong>${num(v.total)}</strong> ${s("listedShort")} ↘`)}</div>
    ${chart(
      parts.map((k) => [k, v[k]]),
      v.total,
    )}
    <div class="cv-breakdown">${parts.map((k) => subset(k, `<span><i class="cv-dot ${k}"></i>${s(k)}</span><b>${num(v[k])}</b>`)).join("")}</div>
    <div class="cv-foot">${footer}</div>
  </article>`;
}

function overview(data, model, s, num, t, lang) {
  const { groups, groupsByScope: scope } = model;
  const errors = scope.all.filter((r) => r.checks[0] > 0);
  const codes = Object.keys(groups).filter((c) => c !== "CH");
  const indexed = codes.filter((c) => groups[c].scope === "index").length;
  const incomplete = codes.filter((c) => groups[c].scope !== "index");
  const missing = incomplete.filter((c) => groups[c].acts.every((r) => !r.ran));
  const withoutIndex = scope.other.filter((r) => r.ran).length;
  const count = inventory(scope.all);
  const tiles = codes
    .map((c) => {
      const group = groups[c],
        stats = inventory(group.listed);
      const name = cantonName(c, lang);
      const pct = stats.total ? percent(stats.read, stats.total, lang) : "";
      const done = group.acts.filter((r) => r.ran).length;
      const title =
        name +
        " · " +
        (stats.total
          ? num(stats.read) + " / " + num(stats.total) + " · " + pct
          : num(done || group.acts.length) + " · " + (done ? s("cantonsNote") : s("catalogue")));
      return `<button type="button" data-jurisdiction="${c}" aria-pressed="false" class="cv-tile ${group.scope}" title="${h(title)}" aria-label="${h(title)}">
      <b>${c}</b><span>${pct || (group.acts.length ? num(done || group.acts.length) : "—")}</span>
      ${
        stats.total
          ? chart(
              [
                ["complete", stats.read],
                ["none", stats.none],
              ],
              stats.total,
            )
          : ""
      }
    </button>`;
    })
    .join("");
  return `<header class="cv-header">
    <div><div class="cv-label">${s("snapshot")} · ${s("snapshotBoth").replace("{f}", data.federal).replace("{c}", data.cantonal)}</div>
    <h1>${s("title").split("|")[0]} <em>${s("title").split("|")[1]}</em></h1>
  <div class="cv-shortcuts">
    <button data-list="all" data-show="all"><b>${num(count.total)}</b> ${s("total")} ↓</button>
    <button data-list="all" data-show="checked"><b>${num(count.read)}</b> ${s("checked")} ↓</button>
    <button data-list="all" data-show="none"><b>${num(count.none)}</b> ${s("none")} ↓</button>
  </div>
    </div>
    <div class="cv-actions"><button data-jump="cv-structure">${s("structureJump")} ↓</button><button data-jump="cv-atlas">${t("nav_map")} ↓</button><button data-jump="cv-tests">${s("goTests")} ↓</button>
    <button class="press-btn" data-jump="cv-records">${s("go")} ↓</button></div>
  </header>
  <section class="cv-top">
    ${inventoryPanel({ code: "CH", heading: s("federal"), subtitle: s("nationalScope"), rows: scope.CH, num, s })}
    ${inventoryPanel({
      code: "indexed",
      heading: s("lists"),
      subtitle: s("indexScope").replace("{n}", indexed),
      rows: scope.indexed,
      num,
      s,
      note: s("reconcile")
        .replace("{without}", `<button type="button" data-list="other" data-show="all">${num(scope.other.length)}</button>`)
        .replace("{codes}", incomplete.join(", "))
        .replace("{extra}", `<button type="button" data-list="extra" data-show="all">${num(scope.extra.length)}</button>`)
        .replace("{all}", num(scope.cantons.length)),
    })}
    <article class="cv-errors">
      <div class="cv-error-head"><strong>${num(errors.length)}</strong><h2>${s("verified")}</h2></div>
      <p>${s("dateNote")}</p>
      <div class="cv-cases">${errors.map((r) => `<a href="${h(mapForAct(r))}"><span>${h(r.code)} · ${h(r.number)}</span><b>${h(r.extra.date)} →</b></a>`).join("")}</div>
      <div class="cv-foot"><a href="#/findings?view=reviewed">${num(data.review)} · ${s("reviewRegister")} →</a><br>${s("reviewedNote")}</div>
    </article>
  </section>
  <section class="cv-geography">
    <div class="cv-line"><h2>${s("tileTitle")}</h2><p>${s("tileHelp")}</p></div>
    <div class="cv-tiles">${tiles}</div>
    <!--tiles-end--><div class="cv-key">
      <button data-jurisdiction="indexed"><i class="cv-dot complete"></i>${indexed} · ${s("registers")}</button>
      <button data-list="other" data-show="checked"><i class="cv-dot partial"></i>${num(withoutIndex)} ${s("cantonsNote")}</button>
      <span><i class="cv-dot none"></i>${missing.join(", ")} · ${s("catalogue")}</span>
    </div>
  </section>
  <div class="cv-remainder"><span>${s("breakdown")} · ${num(count.none)}</span>
    <button data-list="all" data-show="file"><b>${num(count.file)}</b> ${s("file")} ↓</button>
    <button data-list="all" data-show="absent"><b>${num(count.absent)}</b> ${s("absent")} ↓</button>
    <button data-list="all" data-show="catalogue"><b>${num(count.catalogue)}</b> ${s("catalogue")} ↓</button>
  </div>`;
}

function testsView(rows, model, s, num, t, scope) {
  const group = model.groups[scope];
  if (!rows.length)
    return `<div class="cv-empty"><h3>${s("noTexts")}</h3>
    <p>${s(group.scope)} ${s("unknownSize")}.</p>${link(lookupMap(scope), t("nav_map"))}</div>`;
  const portalCounts = [
    ["officialGap", rows.filter((r) => r.extra.officialGap).length],
    ["officialMatch", rows.filter((r) => r.extra.confirmed).length],
  ].filter(([, count]) => count);
  const evidence = portalCounts.length
    ? `<div class="cv-portals">
    <strong>${s("portalEvidence")}</strong>
    ${portalCounts.map(([key, count]) => `<button data-list="${scope}" data-show="${key}">${num(count)} · ${s(key)} ↓</button>`).join("")}
    <span>${s("portalLimit")}</span></div>`
    : "";
  const columns = ["ran", "missing", "na", "flags", "signals"];
  const tests = model.tests
    .map((test, i) => {
      const counts = testCounts(rows, i);
      const eligible = counts.ran + counts.missing;
      const metric = (field, n, label = field) => {
        const view = field === "signals" ? "flags" : field;
        const val = ["flags", "signals"].includes(field) && counts.ran === 0 ? "—" : num(n);
        return n
          ? `<button data-test="${test}" data-show="${view}" aria-label="${h(s(test) + " · " + s(label) + " · " + val)}">${val}</button>`
          : `<span>${val}</span>`;
      };
      const rowLabel = `<details><summary>${s(test)}${test === "negation" ? ` <small>${s("unreviewed")}</small>` : ""}</summary><p>${s(test + "Help")}</p><p class="cv-ex-inline"><b>${s("example")}:</b> ${s(test + "Ex")}</p>
      ${counts.noInput ? `<div>${metric("noInput", counts.noInput)} · ${s("noInput")}</div>` : ""}</details>`;
      return `<tr class="${eligible ? "" : "cv-inactive"} ${test === "dates" ? "cv-calendar" : ""}">
      <th scope="row">${rowLabel}${exampleTip(test, s)}</th><td class="cv-proportion">${chart(
        [
          ["complete", counts.ran],
          ["none", counts.missing],
        ],
        eligible,
      )}</td>
      ${columns.map((k) => `<td class="cv-metric cv-${k}" data-label="${s(k)}">${metric(k, counts[k])}${k === "na" && counts.noInput ? `<span class="cv-noinput" title="${s("noInput")}">∅ ${metric("noInput", counts.noInput)}</span>` : ""}</td>`).join("")}
    </tr>`;
    })
    .join("");
  const note =
    group && scope !== "CH"
      ? group.scope === "index"
        ? `${num(group.listed.length)} · ${s("live")} &nbsp; · &nbsp; ${num(group.acts.length - group.listed.length)} · ${s("extra")}`
        : `${s(group.scope)} · ${num(group.acts.filter((r) => r.text === "catalogue").length)} ${s("catalogue")}`
      : "";
  return `<div class="cv-matrix-info"><p>${s("choose")}</p><p>${note} ${group ? link(lookupMap(scope), t("nav_map")) : ""}</p></div>
    <table class="cv-matrix"><thead><tr><th scope="col">${s("test")}</th><th scope="col">${s("coverage")}</th>
    ${columns.map((k) => `<th scope="col">${s(k)}</th>`).join("")}</tr></thead><tbody>${tests}</tbody></table>
    ${evidence}<p class="cv-table-hint">${s("tableHint")} ${s("meaning")}</p>`;
}

function statusClass(n) {
  return n === NO_INPUT
    ? "noInput"
    : n === OUTSIDE
      ? "na"
      : n === MISSING
        ? "missing"
        : n === 0
          ? "clean"
          : "signals";
}
function statusText(n, s, num) {
  return n > 0 ? num(n) + " · " + s("signals") : s(statusClass(n));
}
function marker(n, num) {
  return n > 0 ? num(n) : n === 0 ? "✓" : n === MISSING ? "○" : n === NO_INPUT ? "∅" : "–";
}
function textStatus(r, s) {
  return s(
    { xml: "xml", read: "sourceRead", pdfText: "pdfText", catalogue: "catalogue", file: "file", absent: "absent", noXML: "noXML" }[
      r.text
    ],
  );
}

function details(r, model, s, num, lang, t) {
  const federal = r.code === "CH",
    extra = r.extra;
  const reasons = [];
  if (r.reason) reasons.push(s(r.reason));
  if (extra.conflict) reasons.push(s("mismatch"));
  if (federal) {
    if (r.text === "xml" && r.checks[model.tests.indexOf("wording")] === MISSING) reasons.push(s("unaligned"));
  } else {
    if (r.text === "catalogue") reasons.push(s(["pdf", "blocked"].includes(r.scope) ? r.scope : "catalogueHelp"));
    else if (r.text === "absent") reasons.push(s("missingCopy"));
    else if (r.text === "pdfText") reasons.push(s("pdfTextHelp"));
    else if (extra.emptyText) reasons.push(s("emptyTextHelp"));
    else if (r.checks[2] === MISSING) reasons.push(s("noParseRun"));
    if (!r.reason && r.checks[1] === MISSING) reasons.push(s("noComparisonRun"));
    if (r.scope !== "index") reasons.push(s("noLocal"));
  }
  const sourceLang = lang === "en" ? "de" : lang;
  const links = [];
  if (r.url)
    links.push(
      ext(
        r.url + (federal ? "/" + sourceLang : ""),
        federal ? "Fedlex" : r.url.startsWith("https://github.com/") ? s("rendering") : s("source"),
      ),
    );
  if (extra.related) links.push(ext(extra.related + "/" + sourceLang, "Fedlex · 2015"));
  if (extra.id) links.push(link("#/act/" + encodeURIComponent(extra.id), t("open_act")));
  if (extra.review) links.push(link(buildHash("findings", { view: "reviewed", sr: r.number }), t("nav_review")));
  if (!federal && r.checks[1] >= 0)
    links.push(link("#/cact/" + r.code + "/" + encodeURIComponent(r.number), s("comparison")));
  if (extra.confirmed)
    links.push(
      link(
        "#/cfinding/" + r.code + "/" + encodeURIComponent(r.number) + "/" + encodeURIComponent(extra.confirmed),
        s("confirmed"),
      ),
    );
  if (
    extra.date ||
    extra.officialGap ||
    (!federal && (r.checks[3] > 0 || r.checks[4] > 0)) ||
    (federal && r.checks[2] > 0)
  )
    links.push(link(mapForAct(r), s("linkMore")));
  const status = r.status === "in_force" ? s("live") : r.status === "unknown" ? s("pending") : s(r.status);
  const about = [
    textStatus(r, s),
    { primary: "benjamin-arfa/swiss-law", second_reader: "swisslaw-git", ticino: "Ticino" }[extra.origin],
    extra.format === "pdf" ? "PDF" : "",
    r.languages.toUpperCase().replaceAll(" ", " / "),
    status,
    extra.older ? s("archived") + " " + extra.older : "",
  ]
    .filter(Boolean)
    .join(" · ");
  return `<div class="cv-detail">
    <div><h3>${h(r.title || r.number)}</h3>
      <p>${h(about)}</p>
      ${extra.related ? `<p>${s("editionNote")}</p>` : ""}
      ${extra.date ? `<strong class="cv-bad">${s("badDate")} · ${h(extra.where || "")} ${h(extra.date)}</strong>` : ""}
      ${extra.officialGap ? `<p>${s("gaps")} · ${s("confirmed")}</p>` : ""}
      ${reasons.length ? `<h4>${s("reason")}</h4><ul>${reasons.map((reason) => `<li>${h(reason)}</li>`).join("")}</ul>` : ""}
      <div class="cv-actions">${links.join("")}</div>
    </div>
    <dl>${model.tests.map((key, i) => `<div><dt>${s(key)}</dt><dd class="${statusClass(r.checks[i])}">${statusText(r.checks[i], s, num)}</dd></div>`).join("")}</dl>
  </div>`;
}

function recordList(rows, model, filters, s, num, lang, t) {
  const active = model.tests.indexOf(filters.test);
  const heads = model.tests
    .map(
      (key, i) => `<abbr class="${active === i ? "cv-sel" : ""}" title="${s(key)}">${s("shortNames")[i]}</abbr>`,
    )
    .join("");
  const start = (filters.page - 1) * pageSize;
  return `<div class="cv-act-head" aria-hidden="true"><span>${s("actsLabel")}</span><span>${s("ran")}</span><div class="cv-cells">${heads}</div><span></span></div>
    ${
      rows
        .slice(start, start + pageSize)
        .map((r, i) => {
          const open = r.key === filters.act;
          const marks = r.checks
            .map((n, k) => {
              const label = model.tests[k];
              return `<span title="${h(s(label) + " · " + statusText(n, s, num))}" class="${statusClass(n)} ${active === k ? "cv-sel" : ""} ${k === 0 && n > 0 ? "cv-bad" : ""}"><i>${s("shortNames")[k]}</i>${marker(n, num)}</span>`;
            })
            .join("");
          const meta = r.languages ? r.languages.toUpperCase().replaceAll(" ", " · ") : textStatus(r, s);
          return `<article class="cv-act">
        <button class="cv-act-line" data-act="${h(r.key)}" aria-expanded="${open}" aria-controls="cv-extra-${i}">
          <span class="cv-id"><b>${h(r.code)} · ${h(r.number)}</b><span>${h(r.title || s("noTitle"))}</span></span>
          <span class="cv-state"><span><i class="cv-dot ${r.progress}"></i>${num(r.ran)} / ${num(r.ran + r.pending)} <span class="sr-only">${s("ran")}</span></span><small>${h(meta)}</small></span>
          <span class="cv-cells" aria-hidden="true">${marks}</span>
          <span class="sr-only">${s("showDetails")}</span><span class="cv-open" aria-hidden="true">${open ? "−" : "+"}</span>
        </button><div id="cv-extra-${i}"${open ? "" : " hidden"}>${open ? details(r, model, s, num, lang, t) : ""}</div>
      </article>`;
        })
        .join("") || `<p class="cv-empty">${s("noResults")}</p>`
    }`;
}

// The structure section sits between the headline figures and the canton tiles.
function splitOverview(html) {
  const at = html.indexOf('<section class="cv-geography">');
  return at < 0 ? [html, ""] : [html.slice(0, at), html.slice(at)];
}

function jump(node) {
  node.focus({ preventScroll: true });
  node.scrollIntoView({ block: "start" });
}

export function renderCoverage(root, { lang, t }, params, data, structure = null, opts = {}) {
  const s = coverageText(lang);
  const num = (n) => fmtNum(n, lang);
  const model = unpack(data, lang);
  const filters = initialFilters(model, params);
  const shape = structureSection(model, structure, lang);
  let node = params.node || "";
  const scopeLabel = (key) =>
    ({
      CH: s("federal"),
      all: s("all"),
      cantons: s("cantonal"),
      registers: s("allRegisters").replace("{n}", num(Object.values(model.groups).filter((g) => g.scope === "index").length - 1)),
      catalogue: s("catalogue"),
      indexed: s("registers"),
      other: s("others"),
      extra: s("residual"),
    })[key] || key + " · " + cantonName(key, lang);
  const scopes = Object.keys(model.groupsByScope);
  const scopeOptions = scopes
    .map((key) =>
      option(
        key,
        scopeLabel(key) +
          " (" +
          (model.groupsByScope[key].length ? num(model.groupsByScope[key].length) : "—") +
          ")",
        filters.scope,
      ),
    )
    .join("");
  const testOptions = ["", ...model.tests].map((key) => option(key, s(key || "allTests"), filters.test)).join("");
  const totalRows = model.groupsByScope.all;
  const resultsLegend = ["clean", "signals", "missing", "na", "noInput"]
    .map((key, i) => `<span><b class="${key}">${["✓", "#", "○", "–", "∅"][i]}</b> ${s(key)}</span>`)
    .join("");
  const [head, rest] = splitOverview(overview(data, model, s, num, t, lang));
  // In Explore the cantonal map replaces the canton tiles; their legend stays below the map.
  const tail = opts.embedAtlas
    ? rest.replace(/<section class="cv-geography">[\s\S]*?<!--tiles-end-->/, '<section class="cv-geography cv-geo-key">')
    : rest;
  root.innerHTML = `<div class="container coverage">
    ${head}
    ${shape.html}
    ${opts.embedAtlas ? '<section id="cv-atlas" class="cv-atlas" tabindex="-1"></section>' : ""}
    ${tail}
    <section id="cv-tests" tabindex="-1">
      <div class="cv-line cv-section-head"><h2>${s("tests")}</h2><label>${s("scope")} <select data-group>${scopeOptions}</select></label></div>
      <div id="cv-matrix"></div>
    </section>
    <section id="cv-records" tabindex="-1">
      <div class="cv-line cv-section-head"><h2>${s("actsLabel")}</h2>
        <div class="cv-actions"><button data-copy>${t("copy_link")}</button><input id="cv-url" hidden readonly aria-label="${t("copy_link")}">
          <button data-export>${t("download_csv")} ↓</button></div>
      </div>
      <div class="cv-tools">
        <label>${s("search")}<input type="search" id="cv-q" placeholder="921.01, ZGB, …" maxlength="256" value="${h(filters.q)}"></label>
        <label>${s("scope")}<select data-group>${scopeOptions}</select></label>
        <label>${s("test")}<select id="cv-test">${testOptions}</select></label>
        <label>${s("results")}<select id="cv-show"></select></label>
      </div>
      <div class="cv-list-info"><span id="cv-results" role="status"></span>
        <button data-reset>${t("flt_reset")} ↺</button></div>
      <div class="cv-legend">${resultsLegend}</div>
      <div id="cv-list"></div>
      <div class="cv-pages">
        <button data-page="first" aria-label="${s("first")}">⇤</button>
        <button data-page="prev">← ${t("prev")}</button>
        <span></span><button data-page="next">${t("next")} →</button>
        <button data-page="last" aria-label="${s("last")}">⇥</button>
      </div>
    </section>
    <section class="cv-notes"><h2>${s("notice")}</h2><p>${s("basis")}</p><p>${s("excluded")}</p>
      <p>${s("fileHelp")}</p><p>${s("catalogueHelp")} ${s("metadata")} · ${data.catalogueDate}</p>
      <div class="cv-actions">
        ${ext("https://github.com/jonashertner/swisslaw-git/tree/0a064cfad1954d929c88bc08009d1b77ce0ae0d7", "swisslaw-git · CC0")}
        ${ext("https://github.com/benjamin-arfa/swiss-law/tree/c5f9137565b8520591492145a1c83c5fd6f1982b", "benjamin-arfa/swiss-law · MIT")}
        ${ext("https://m3.ti.ch/CAN/RLeggi/public/index.php/raccolta-leggi/elenco-atti/", "Ticino")}
      </div>
      <div class="cv-actions">${link("#/method", t("nav_method"))} ${link("#/method?view=downloads", t("nav_downloads"))}
        <a href="./data/coverage.json" download>JSON ↓</a></div>
    </section>
  </div>`;
  const box = root.querySelector(".coverage");
  const $ = (selector) => box.querySelector(selector);
  const $$ = (selector) => box.querySelectorAll(selector);
  let filtered = totalRows,
    pages = 1;
  const testPage = $("#cv-tests"),
    recordPage = $("#cv-records");
  const query = $("#cv-q"),
    tests = $("#cv-test"),
    show = $("#cv-show");
  function syncURL() {
    const { scope, test, show, q, page, act } = filters;
    if (opts.url) {
      opts.url.set({
        scope: scope === "all" ? "" : scope,
        test,
        show: show === "all" ? "" : show,
        search: q,
        page: page === 1 ? "" : page,
        act,
        node,
      });
      $("#cv-url").hidden = true;
      $("[data-copy]").textContent = t("copy_link");
      return;
    }
    const hash = buildHash("coverage", {
      scope: scope === "all" ? "" : scope,
      test,
      show: show === "all" ? "" : show,
      q,
      page: page === 1 ? "" : page,
      act,
      node,
      lang: params.lang ? lang : "",
    });
    if (hash !== location.hash) {
      try {
        history.replaceState(null, "", hash);
      } catch {
        /* File viewer with no history API */
      }
    }
    $("#cv-url").hidden = true;
    $("[data-copy]").textContent = t("copy_link");
  }
  function renderMatrix() {
    $$("[data-group]").forEach((el) => (el.value = filters.scope));
    $$("[data-jurisdiction]").forEach((el) =>
      el.setAttribute("aria-pressed", el.dataset.jurisdiction === filters.scope),
    );
    $("#cv-matrix").innerHTML = testsView(model.groupsByScope[filters.scope], model, s, num, t, filters.scope);
  }
  function renderList() {
    filtered = selectRecords(model, filters);
    const length = filtered.length;
    pages = Math.max(1, Math.ceil(length / pageSize));
    if (filters.act) {
      const i = filtered.findIndex((r) => r.key === filters.act);
      if (i < 0) filters.act = "";
      else filters.page = 1 + Math.floor(i / pageSize);
    }
    filters.page = Math.min(pages, filters.page);
    const start = (filters.page - 1) * pageSize;
    query.value = filters.q;
    tests.value = filters.test;
    show.innerHTML = (filters.test ? testFilters : recordFilters)
      .map((key) => option(key, s(key), filters.show))
      .join("");
    $("#cv-results").textContent =
      (length ? num(start + 1) + "–" + num(Math.min(start + pageSize, length)) + " / " : "") +
      num(length) +
      " " +
      s("acts");
    $("[data-export]").disabled = !length;
    $(".cv-pages").hidden = pages === 1;
    $(".cv-pages span").textContent = num(filters.page) + " / " + num(pages);
    $$("[data-page]").forEach(
      (el) =>
        (el.disabled = ["first", "prev"].includes(el.dataset.page) ? filters.page === 1 : filters.page === pages),
    );
    $("#cv-list").innerHTML = recordList(filtered, model, filters, s, num, lang, t);
    syncURL();
  }
  function change(next, rebuild = false) {
    Object.assign(filters, { page: 1, act: "" }, next);
    if (rebuild) renderMatrix();
    renderList();
  }
  $$("[data-group]").forEach((el) => {
    el.onchange = () =>
      change({ scope: el.value, ...(el.closest("#cv-tests") ? { test: "", show: "all", q: "" } : {}) }, true);
  });
  query.oninput = () => change({ q: query.value });
  tests.onchange = () =>
    change({ test: tests.value, show: filters.show === "flags" ? "flags" : tests.value ? "ran" : "all" });
  show.onchange = () => change({ show: show.value });
  box.addEventListener("click", async (e) => {
    const button = e.target.closest("button");
    if (!button || button.closest(".atlas")) return;
    const d = button.dataset;
    if (d.tip) {
      const open = button.getAttribute("aria-expanded") !== "true";
      $$("[data-tip]").forEach((el) => el.setAttribute("aria-expanded", "false"));
      button.setAttribute("aria-expanded", String(open));
    } else if (d.example) {
      const key = exampleAct[d.example],
        r = model.lookup.get(key);
      if (!r) return;
      change({ scope: r.code, test: d.example, show: "all", q: r.number, act: key }, true);
      const line = $(`[data-act="${CSS.escape(key)}"]`);
      if (line) jump(line);
    } else if (d.jump) jump($("#" + d.jump));
    else if (d.list) {
      change({ scope: d.list, test: "", show: d.show, q: "" }, true);
      jump(recordPage);
    } else if (d.jurisdiction) {
      const scope = filters.scope === d.jurisdiction ? "all" : d.jurisdiction;
      change({ scope, test: "", show: "all", q: "" }, true);
      jump(testPage);
    } else if (d.test) {
      change({ test: d.test, show: d.show, q: "" });
      jump(recordPage);
    } else if ("reset" in d) change(initialFilters(model, {}), true);
    else if (d.page) {
      change({ page: { first: 1, prev: filters.page - 1, next: filters.page + 1, last: pages }[d.page] });
      jump(recordPage);
    } else if (d.act) {
      filters.act = filters.act === d.act ? "" : d.act;
      for (const line of $$("[data-act]")) {
        const panel = $("#" + line.getAttribute("aria-controls")),
          open = line.dataset.act === filters.act;
        line.setAttribute("aria-expanded", open);
        line.querySelector(".cv-open").textContent = open ? "−" : "+";
        panel.hidden = !open;
        panel.innerHTML = open ? details(model.lookup.get(filters.act), model, s, num, lang, t) : "";
      }
      syncURL();
      if (filters.act && button.getBoundingClientRect().top < 110) button.scrollIntoView({ block: "start" });
    } else if ("export" in d) {
      const url = URL.createObjectURL(
        new Blob(["\uFEFF", exportRows(filtered, model.tests, lang)], { type: "text/csv;charset=utf-8" }),
      );
      const a = document.createElement("a");
      a.href = url;
      a.download =
        ["swiss-law-coverage", filters.scope, filters.test, filters.show]
          .filter((v) => v && v !== "all")
          .join("-") + ".csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } else if ("copy" in d) {
      const url = new URL("./coverage/", location.href);
      url.search = location.hash.split("?")[1] || "";
      url.searchParams.set("lang", lang);
      try {
        await navigator.clipboard.writeText(url.href);
        button.textContent = t("copied") + " ✓";
      } catch {
        const fallback = $("#cv-url");
        fallback.value = url.href;
        fallback.hidden = false;
        fallback.select();
      }
    }
  });
  wireStructure(box, shape.tree, lang, shape.t, {
    focus: node || "root",
    onFocus: (id) => {
      node = id;
      syncURL();
    },
    onAct: (key) => {
      const r = model.lookup.get(key);
      if (!r) return;
      change({ scope: r.code, test: "", show: "all", q: "", act: key }, true);
      const line = $(`[data-act="${CSS.escape(key)}"]`);
      if (line) jump(line);
    },
  });
  renderMatrix();
  renderList();
  if (node && !filters.act && !filters.q && !filters.test && filters.show === "all" && filters.page === 1 && filters.scope === "all")
    requestAnimationFrame(() => box.isConnected && $("#st-map").scrollIntoView({ block: "start" }));
  else if (
    filters.act ||
    filters.q ||
    filters.test ||
    filters.show !== "all" ||
    filters.page > 1 ||
    filters.scope !== "all"
  )
    requestAnimationFrame(() => {
      if (!box.isConnected) return;
      jump(
        $('[data-act][aria-expanded="true"]') ||
          (filters.q || filters.test || filters.show !== "all" || filters.page > 1 ? recordPage : testPage),
      );
    });
  return {
    // A canton chosen on the map scopes the checks table and the act list.
    focusScope(code) {
      const scope = code && model.groupsByScope[code] ? code : "all";
      if (scope === filters.scope) return;
      change({ scope, test: "", show: "all", q: "" }, true);
    },
  };
}
