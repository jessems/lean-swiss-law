import { escHtml as h, buildHash } from "./state.js";
import { fmtNum, cantonName } from "./i18n.js";
import { atlasText } from "./atlasText.js";
import { geography, geoSource, layers, metric, legend, valueLabel } from "./atlasGeo.js";
import { mountActs } from "./atlasActs.js";

function percentage(n, d, lang) {
  return fmtNum(+((100 * n) / d).toFixed(1), lang) + "%";
}

// Live catalog links for collections without a usable official status file.
// These are for inspection only and never serve as a snapshot denominator.
const catalogs = {
  ZH: "https://www.zh.ch/de/politik-staat/gesetze-beschluesse/gesetzessammlung.html",
  JU: "https://rsju.jura.ch/fr/Accueil/Accueil.html",
  SZ: "https://www.sz.ch/kanton/gesetze.html/8756-8757-10021",
  NE: "https://rsn.ne.ch/DATA/program/books/rsne/toc.htm",
};

function panel(selected, index, lang, s, t, embedded) {
  const ch = index.federal,
    c = index.cantons[selected];
  const num = (n) => fmtNum(n, lang);
  const name = c ? cantonName(selected, lang) : s("federal");
  const catalog = catalogs[selected]
    ? `<a href="${catalogs[selected]}" target="_blank" rel="noopener noreferrer">${s("official")} ↗</a>`
    : "";
  const coverage = embedded
    ? `<button class="at-text" data-jump="cv-tests">${t("nav_coverage")} ↓</button>`
    : `<a href="${h(buildHash("explore", { scope: selected || "CH" }))}">${t("nav_coverage")} →</a>`;
  const intro = `<div class="at-identity">
    <div class="rubric">${c ? selected + " · " + s("cantonal") : "CH · " + ch.snapshot}</div>
    ${c ? `<button data-select="" class="at-text">← ${s("federal")}</button>` : ""}</div>
    <h2>${h(name)}</h2>`;
  if (c && c.parsed == null)
    return (
      intro +
      `
    <div class="at-unavailable"><i class="at-tone-na"></i> ${s("noParse")}</div>
    <p>${s(c.scope)}</p><p>${s("absent")}</p>
    <div class="at-actions">${catalog}${coverage}<button class="at-text" data-jump="compare">${s("index")} ↓</button></div>`
    );
  const stats = (key, n, filter = key, label = s(key)) => {
    const tag = filter && n ? "button" : "div";
    return `<${tag} class="at-stat" ${tag === "button" ? `data-list="${filter}"` : ""}>
      <span>${label}</span><b>${num(n)}</b><span aria-hidden="true">${tag === "button" ? "↗" : ""}</span></${tag}>`;
  };
  const track = (
    n,
    d,
  ) => `<div class="at-progress" aria-hidden="true"><i style="width:${(100 * n) / d}%"></i></div>
    <div class="at-pct"><strong>${percentage(n, d, lang)}</strong> ${s("pct")}</div>`;
  const detail = c ? c.dates : ch.dates;
  const dateNote = Object.entries(detail)
    .map(
      ([nr, date]) => `
    <button class="at-date" data-list="dates"><span><b class="at-pin"></b>${s("badDate")} · ${c ? selected : ["fr", "it"].includes(lang) ? "RS" : "SR"} ${h(nr)}</span>
      <strong lang="de">“${h(c ? date[0] : date)}”</strong><span aria-hidden="true">↗</span></button>`,
    )
    .join("");
  const action = `<button class="press-btn" data-list="all">${s("browse")} <span>→</span></button>`;
  if (!c)
    return (
      intro +
      `
    <p>${s("nationalScope")}</p>
    <div class="at-total">${num(ch.parsed)} <span>${s("parsed")}</span></div>
    ${track(ch.parsed, ch.listed)}
    <div class="at-stat-set">
      ${stats("listed", ch.listed, "all")}
      ${stats("xml", ch.xml, null)}
      ${stats("skipped", ch.listed - ch.parsed)}
      ${stats("published", ch.published)}
      <a href="#/findings?view=reviewed" class="at-stat"><span>${s("provisions")}</span><b>${num(ch.review)}</b><span>↗</span></a>
    </div>${dateNote}
    <div class="at-actions">${action}${coverage}<a href="#/findings?view=classes">${t("nav_federal")} ↗</a></div>`
    );
  const indexed = c.scope === "index";
  return (
    intro +
    `
    <div class="at-total">${num(c.parsed)} <span>${s("parsed")} · ${c.languages.join(" / ").toUpperCase()}</span></div>
    ${indexed ? track(c.matched, c.listed) : `<p>${s(c.scope)}</p>`}
    <div class="at-stat-set">
      ${
        indexed
          ? stats("listed", c.listed) +
            stats("matched", c.matched) +
            stats("noParse", c.listed - c.matched) +
            (c.parsed > c.matched ? stats("extra", c.parsed - c.matched) : "")
          : ""
      }
      ${c.scope === "unverified" ? stats("rawGaps", c.gaps, "rawGaps") : stats("portalGaps", c.official, "gaps")}
      ${c.scope !== "unverified" && c.official < c.gaps ? stats("rawGaps", c.gaps) : ""}
      ${c.scope === "unverified" ? "" : stats("refs", c.refs)}
      ${c.compared ? stats("compared", c.compared) : ""}
      ${Object.keys(c.confirmed).length ? stats("confirmed", Object.keys(c.confirmed).length) : ""}
      ${stats("targets", c.targets)}
    </div>${dateNote}
    <div class="at-actions">${action}${coverage}${catalog}${c.compared ? `<a href="#/canton/${selected}">${s("comparison")} ↗</a>` : ""}</div>`
  );
}

// opts.embedded renders the map, canton panel and comparison inside Explore, which owns the
// page heading, the subject structure and the URL (opts.url.set merges keys into one hash).
export function renderAtlas(root, ctx, params, { index, geo, lakes }, opts = {}) {
  const embedded = !!opts.embedded;
  const { lang, t } = ctx,
    s = atlasText(lang),
    data = index.cantons;
  const codes = Object.keys(data);
  let selected = codes.includes(params.canton) ? params.canton : "";
  let layer = layers.includes(params.layer) ? params.layer : "parsed";
  let sort = [...layers, "dates", "targets", "canton"].includes(params.sort) ? params.sort : "parsed";
  const name = (code) => cantonName(code, lang);
  const byName = (a, b) => name(a).localeCompare(name(b), lang);
  const num = (n) => fmtNum(n, lang);
  const [title, accent] = s("title").split("|");
  const total = codes.reduce((n, id) => n + (data[id].parsed || 0), 0);
  const nChecked = codes.filter((id) => data[id].parsed != null).length;
  const options = codes
    .slice()
    .sort(byName)
    .map((code) => `<option value="${code}">${code} · ${h(name(code))}</option>`)
    .join("");
  root.innerHTML = `<div class="${embedded ? "atlas at-embedded" : "container atlas"}">
    ${embedded ? "" : `<header class="at-heading"><div><h1>${title} <em>${accent}</em></h1>
      <p>${s("subtitle")}</p></div>
      <div class="at-jumps"><a href="#/explore">${h(t("nav_coverage"))} →</a><button data-jump="subjects">${s("subject")} ↓</button>
      <button data-jump="compare">${s("index")} ↓</button>
      <button data-copy><svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><path d="M8 5H5a5 5 0 0 0 0 10h3m4 0h3a5 5 0 0 0 0-10h-3M5 10h10" fill="none" stroke="currentColor" stroke-width="1.7"/></svg> ${s("copy")}</button>
      <input hidden readonly aria-label="${s("copy")}"></div></header>`}
    <section class="at-hero" id="at-map">
      <div class="at-plot">
        <div class="at-kicker"><h2>${s("cantonal")}</h2>
          <span>${num(total)} ${s("parsed")} · ${nChecked} / ${codes.length} ${s("cantons")}</span></div>
        <div class="at-filters" role="group" aria-label="${s("layers")}">${layers.map((l) => `<button data-layer="${l}">${s(l)}</button>`).join("")}</div>
        <div class="at-board"><div id="at-drawing"></div><div class="at-tip" hidden></div></div>
        <div class="at-legend"></div><p id="at-explain"></p>
      </div>
      <aside class="at-side">
        <select aria-label="${s("pick")}" id="at-select"><option value="">CH · ${s("federal")}</option>${options}</select>
        <div id="at-inspect" aria-live="polite"></div>
      </aside>
    </section>
    <div class="at-map-note"><span>* NE · ${s("unverified")}</span>
      <span>${geoSource(geo)} · <button class="at-text" data-jump="compare">${t("show_as_table")} ↓</button></span></div>
    <section class="at-section" id="at-subjects"${embedded ? " hidden" : ""}></section>
    <section class="at-section" id="at-compare">
      <div class="at-title"><h2>${s("index")}</h2>
        <div class="at-options"><label>${s("sort")} <select id="at-sort">
          ${["canton", ...layers, "dates", "targets"].map((key) => `<option value="${key}">${s(key)}</option>`).join("")}
        </select></label><a download href="./data/atlas/cantons.csv">CSV ↓</a></div>
      </div>
      <p>${s("limits")}</p>
      <div id="at-table"></div>
    </section>
    ${embedded ? "" : `<section class="at-notes"><h2>${s("notes")}</h2>
      <div><h3>${s("federal")} · ${index.federal.snapshot}</h3><p>${s("sources")}</p>
      <a href="#/method">${t("nav_method")} →</a></div>
      <div><h3>${s("cantonal")} · ${index.sourceDate}</h3>
      <p>${s("comparedHelp")} ${s("caution")}</p>
      <a href="https://github.com/jessems/lean-swiss-law/blob/main/CANTONS.md" target="_blank" rel="noopener noreferrer">${s("source")} ↗</a>
      · ${geoSource(geo)}</div>
    </section>`}
    <dialog class="at-dialog" aria-labelledby="at-dialog-title"></dialog>
    </div>`;
  const el = (key) => root.querySelector("#at-" + key);
  const container = root.querySelector(".atlas"),
    chart = el("drawing"),
    tip = container.querySelector(".at-tip");
  const plot = container.querySelector(".at-plot");
  const select = el("select");
  const listState = {};
  const setURL = (state = {}) => {
    const copyField = container.querySelector(".at-jumps input");
    if (copyField) copyField.hidden = true;
    Object.assign(listState, state);
    if (opts.url) {
      opts.url.set({ layer: layer === "parsed" ? "" : layer, canton: selected, sort: sort === "parsed" ? "" : sort, ...listState });
      return;
    }
    try {
      history.replaceState(
        null,
        "",
        buildHash("/map", {
          layer: layer === "parsed" ? "" : layer,
          canton: selected,
          lang: params.lang === lang ? lang : "",
          sort: sort === "parsed" ? "" : sort,
          ...listState,
        }),
      );
    } catch {
      /* Local file previews can disable the History API. */
    }
  };
  function drawMap() {
    plot.dataset.scale = layer;
    tip.hidden = true;
    chart.innerHTML = geography({ index, geo, lakes, lang, s, layer, selected });
    plot
      .querySelectorAll("[data-layer]")
      .forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.layer === layer)));
    plot.querySelector(".at-legend").innerHTML = legend(layer, lang, s);
    el("explain").textContent = s(layer + "Help");
  }
  function inspect() {
    select.value = selected;
    el("inspect").innerHTML = panel(selected, index, lang, s, t, embedded);
    container
      .querySelectorAll("[data-row]")
      .forEach((row) => row.classList.toggle("at-chosen", row.dataset.row === selected));
  }
  function drawTable() {
    const order = (id) =>
      sort === "dates" ? (data[id].dates ? Object.keys(data[id].dates).length : null) : metric(data[id], sort);
    const ordered = codes
      .slice()
      .sort((a, b) => (sort === "canton" ? byName(a, b) : (order(b) ?? -1) - (order(a) ?? -1) || byName(a, b)));
    const columns = ["listed", "parsed", "coverage", "gaps", "dates", "refs", "compared", "targets"];
    const max = Math.max(...codes.map((k) => data[k].parsed || 0));
    const cell = (c, key) => {
      let value = key === "dates" ? c.dates && Object.keys(c.dates).length : metric(c, key);
      if (key === "compared" && !c.compared) value = null;
      const text =
        value == null ? "–" : key === "coverage" ? percentage(c.matched, c.listed, lang) : num(value);
      const bar =
        key === "parsed" && value != null
          ? `<i class="at-volume" aria-hidden="true" style="--width:${(100 * value) / max}%"></i>`
          : "";
      const fill =
        key === "coverage" && value != null
          ? `<i class="at-coverage" aria-hidden="true" style="--width:${value}%"></i>`
          : "";
      return `<td class="at-col-${key}${key === "dates" && value ? " has-date" : ""}" ${value == null ? `aria-label="${s("unknown")}"` : ""}>${bar}${text}${fill}</td>`;
    };
    el("table").innerHTML = `<div class="at-scroll" tabindex="0" role="region" aria-label="${s("index")}">
      <table><thead><tr><th scope="col">${s("canton")}</th>${columns.map((k) => `<th scope="col">${k === "gaps" ? s("portalGaps") : s(k)}</th>`).join("")}</tr></thead>
      <tbody>${ordered
        .map(
          (code) => `<tr data-row="${code}" class="${selected === code ? "at-chosen" : ""}">
        <th scope="row"><button data-select="${code}"><b>${code}</b>${h(name(code))}${code === "NE" ? "*" : ""}</button></th>
        ${columns.map((k) => cell(data[code], k)).join("")}</tr>`,
        )
        .join("")}</tbody></table></div>`;
  }
  const jump = (key) => {
    const section = el(key) || document.getElementById(key);
    section.tabIndex = -1;
    section.focus({ preventScroll: true });
    section.scrollIntoView({ block: "start" });
  };
  function choose(code, origin) {
    if (code && !codes.includes(code)) return;
    selected = code;
    setURL();
    drawMap();
    inspect();
    acts.refresh(selected);
    opts.onSelect?.(selected);
    if (origin === "table") {
      if (matchMedia("(max-width:850px)").matches) {
        select.focus({ preventScroll: true });
        select.scrollIntoView({ block: "center" });
      } else jump("map");
    } else if (origin === "keyboard")
      chart.querySelector("[aria-pressed=true]")?.focus({ preventScroll: true });
    else if (origin === "pointer" && matchMedia("(max-width:850px)").matches) {
      select.scrollIntoView({ block: "nearest" });
      el("inspect").scrollIntoView({ block: "nearest" });
    } else if (origin === "reset") select.focus({ preventScroll: true });
  }
  function point(target) {
    const code = target.closest("[data-ct]")?.dataset.ct;
    if (!code) {
      tip.hidden = true;
      return;
    }
    const c = data[code];
    tip.textContent = name(code) + " · " + s(layer) + " " + valueLabel(c, layer, s, lang);
    tip.hidden = false;
    const pos = chart.querySelector('[id="atlas-shape-' + code + '"]').getBoundingClientRect(),
      base = chart.getBoundingClientRect();
    tip.style.left =
      Math.max(
        0,
        Math.min(base.width - tip.offsetWidth, pos.left - base.left + (pos.width - tip.offsetWidth) / 2),
      ) + "px";
    tip.style.top =
      (pos.top - base.top > tip.offsetHeight + 6
        ? pos.top - base.top - tip.offsetHeight - 5
        : pos.bottom - base.top + 4) + "px";
  }
  chart.addEventListener("pointerover", (e) => {
    if (e.pointerType === "mouse") point(e.target);
  });
  chart.addEventListener("focusin", (e) => point(e.target));
  for (const event of ["pointerleave", "focusout"])
    chart.addEventListener(event, () => {
      tip.hidden = true;
    });
  chart.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      choose(e.target.dataset.ct, "keyboard");
    }
  });
  select.onchange = () => choose(select.value);
  el("sort").value = sort;
  el("sort").onchange = (e) => {
    sort = e.target.value;
    setURL();
    drawTable();
  };
  container.addEventListener("click", async (e) => {
    const a = e.target.closest("[data-ct], [data-select], [data-layer], [data-jump], [data-copy], [data-list]");
    if (!a) return;
    const d = a.dataset;
    if (d.ct) {
      choose(d.ct, "pointer");
      if (a.classList.contains("at-callout")) acts.open(d.ct, "dates");
    } else if ("select" in d) choose(d.select, d.select ? "table" : "reset");
    else if (d.layer) {
      layer = d.layer;
      drawMap();
      setURL();
    } else if (d.jump) jump(d.jump);
    else if (d.list) acts.open(d.list === "targets" ? "CH" : selected || "CH", d.list);
    else if ("copy" in d) {
      const fallback = container.querySelector(".at-jumps input");
      const url = new URL("./map/", location.href);
      url.search = location.hash.split("?")[1] || "";
      if (!url.searchParams.has("lang")) url.search += (url.search ? "&" : "?") + "lang=" + lang;
      try {
        await navigator.clipboard.writeText(url.href);
        const previous = a.innerHTML;
        a.disabled = true;
        a.textContent = t("copied") + " ✓";
        setTimeout(() => {
          a.innerHTML = previous;
          a.disabled = false;
        }, 1700);
      } catch {
        fallback.value = url.href;
        fallback.hidden = false;
        fallback.select();
      }
    }
  });
  drawMap();
  inspect();
  drawTable();
  const acts = mountActs({ container, ctx, index, s, setURL, params });
  acts.refresh(selected, true);
}
