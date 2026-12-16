// Subject mosaic and the reusable, searchable record list behind the atlas.
import { escHtml as h, foldText, compareSr } from "./state.js";
import { cantonName, fmtNum, srChapterName } from "./i18n.js";

const chapters = Array.from({ length: 9 }, (_, i) => String(i + 1));
const federalFilters = ["all", "parsed", "skipped", "published", "structural", "numbering", "review", "dates"];
const localFilters = [
  "all",
  "listed",
  "parsed",
  "matched",
  "noParse",
  "extra",
  "gaps",
  "rawGaps",
  "dates",
  "refs",
  "compared",
  "confirmed",
];
const officialGap = (g) => ["official", "read_from_official"].includes(g[3]);
const localFlags = (act) => {
  const keys = [];
  if (act.langs.length) keys.push("parsed");
  if (act.status === "in_force") keys.push("listed", act.langs.length ? "matched" : "noParse");
  if (act.status === "abrogated" && act.langs.length) keys.push("extra");
  if (act.gaps) keys.push("rawGaps");
  if (act.gaps?.some(officialGap)) keys.push("gaps");
  if (act.refs) keys.push("refs");
  if (act.date) keys.push("dates");
  if (act.compared) keys.push("compared");
  if (act.confirmed) keys.push("confirmed");
  return keys;
};
const excerpt = (lang, phrase, body) =>
  `<blockquote lang="${h(lang)}">${h(body).replace(h(phrase), `<mark>${h(phrase)}</mark>`)}</blockquote>`;
const link = (href, label, external = false) =>
  `<a href="${h(href)}"${external ? ' target="_blank" rel="noopener noreferrer"' : ""}>${h(label)} ${external ? "↗" : "→"}</a>`;
const outside = (url, label) => (url?.startsWith("https://") ? link(url, label, true) : "");

function federalRows(rows, ctx, ch) {
  const titles = { de: 6, fr: 7, it: 8, en: 6 };
  const acts = rows.map((r) => ({
    id: r[0],
    number: r[1],
    title: r[titles[ctx.lang]] || r[6],
    search: foldText(r.slice(1, 9).join(" ")),
    flags: ["parsed", ...(ch.flags[r[1]] || [])],
  }));
  for (const { sr } of ctx.summary.skipped_acts) {
    acts.push({ number: sr, search: foldText(sr), flags: ch.flags[sr] });
  }
  return acts.sort((a, b) => compareSr(a.number, b.number));
}

function squares(acts, mode) {
  const paths = { parsed: "", skipped: "", hit: "" };
  acts.forEach((r, i) => {
    const group = r.flags.includes("skipped") ? "skipped" : r.flags.includes(mode) ? "hit" : "parsed";
    paths[group] += `M${(i % 32) * 10} ${Math.floor(i / 32) * 10}h8v8h-8Z`;
  });
  return `<svg viewBox="0 0 320 ${Math.max(100, Math.ceil(acts.length / 32) * 10)}" aria-hidden="true"><rect class="at-hover" width="10" height="10" fill="none" />${Object.keys(
    paths,
  )
    .map((k) => `<path class="at-cells-${k}" d="${paths[k]}"/>`)
    .join("")}</svg>`;
}

export function mountActs({ container, ctx, index, s, setURL, params }) {
  const { lang, t } = ctx,
    ch = index.federal,
    num = (x) => fmtNum(x, lang);
  const area = container.querySelector("#at-subjects");
  const groups = new Map();
  const dialog = container.querySelector("dialog");
  const sr = ["it", "fr"].includes(lang) ? "RS" : "SR";
  let code = "",
    rows = [],
    locals = [],
    targets = {},
    examples = {},
    version = 0,
    mode = "published";
  let federal, ready;
  const label = (k) => (k === "gaps" ? s("portalGaps") : k === "targets" ? s("linked") + " " + code : s(k));
  const getFederal = () =>
    (federal ||= ctx
      .loadActIndex()
      .then((raw) => federalRows(raw.rows, ctx, ch))
      .catch((e) => {
        federal = null;
        throw e;
      }));
  const opt = (v, title, active) =>
    `<option value="${h(v)}"${v === active ? " selected" : ""}>${h(title)}</option>`;
  const scope = () => code && index.cantons[code]?.parsed != null;
  const federalKeys = () => (scope() ? [...federalFilters, "targets"] : federalFilters);
  function mosaic() {
    const modes = ["published", "structural", "numbering", "review", ...(scope() ? ["targets"] : [])];
    area.dataset.mode = mode;
    const total = rows.filter((r) => r.flags.includes(mode)).length;
    area.innerHTML = `<div class="at-title"><h2>${s("subject")}</h2>
      <div class="at-options"><select aria-label="${s("filter")}" id="at-highlight">
      ${modes.map((k) => opt(k, label(k), mode)).join("")}</select>
      <button class="at-text" data-chapter="">${s("browse")} ↗</button></div></div>
      <p>${s("counted")} ${mode === "targets" ? s("linkHelp") : mode === "review" ? s("sources") : s("caution")}</p>
      <div class="at-key">
        <button data-filter="${mode}"><i class="at-cells-hit"></i>${label(mode)} · ${num(total)}</button>
        <span><i class="at-cells-parsed"></i>${s("other")} · ${num(ch.parsed - total)}</span>
        <button data-filter="skipped"><i class="at-cells-skipped"></i>${s("skipped")} · ${num(ch.listed - ch.parsed)}</button>
      </div>
      <div class="at-mosaic">${chapters
        .map((d) => {
          const group = rows.filter((r) => r.number.startsWith(d));
          groups.set(d, group);
          const hits = group.filter((r) => r.flags.includes(mode)).length;
          const title = srChapterName(d, lang);
          return `<button data-chapter="${d}" aria-label="${sr} ${d} · ${h(title)} · ${label(mode)} ${hits} / ${group.length}">
          <span class="at-group-line"><span>${sr} ${d}</span><span><b>${hits}</b> / ${group.length} ↗</span></span>
          <span class="at-group-title">${h(title)}</span>${squares(group, mode)}
        </button>`;
        })
        .join("")}</div><div class="at-tip at-act-tip" hidden></div>`;
    area.querySelector("select").onchange = (e) => {
      mode = e.target.value;
      setURL({ highlight: mode });
      mosaic();
      area.querySelector("select").focus({ preventScroll: true });
    };
  }
  // Keep the nine chapter buttons tab-accessible. Hit-test the dense squares
  // in SVG units so they need no per-act DOM listeners or tiny tab stops.
  function hit(e) {
    const svg = e.target.closest(".at-mosaic svg");
    if (!svg || (!e.detail && e.type === "click")) return null;
    const pt = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    if (pt.x < 0 || pt.x >= 320 || pt.y < 0 || pt.y >= svg.viewBox.baseVal.height) return null;
    const x = Math.floor(pt.x / 10),
      y = Math.floor(pt.y / 10);
    const act = groups.get(svg.parentElement.dataset.chapter)[y * 32 + x];
    return act && { svg, act, x, y };
  }
  let last;
  function clearTip() {
    if (last) last.svg.classList.remove("at-hovering");
    last = null;
    const tip = area.querySelector(".at-act-tip");
    if (tip) tip.hidden = true;
  }
  area.onpointerleave = clearTip;
  area.onpointermove = (e) => {
    if (e.pointerType !== "mouse" || dialog.open) return;
    const item = hit(e);
    if (!item) {
      clearTip();
      return;
    }
    if (item.act === last?.act) return;
    clearTip();
    last = item;
    const { svg, act, x, y } = item;
    const tip = area.querySelector(".at-act-tip");
    const box = svg.querySelector(".at-hover");
    svg.classList.add("at-hovering");
    box.setAttribute("x", x * 10 - 1);
    box.setAttribute("y", y * 10 - 1);
    tip.innerHTML = `<b>${sr} ${h(act.number)} · ${act.flags.includes(mode) ? label(mode) : s(act.id ? "parsed" : "skipped")}</b>
      <br>${h(act.title || s(act.flags[1]))}`;
    tip.hidden = false;
    const base = area.getBoundingClientRect(),
      pos = box.getBoundingClientRect();
    tip.style.left =
      Math.max(0, Math.min(base.width - tip.offsetWidth, pos.left - base.left - tip.offsetWidth / 2)) + "px";
    tip.style.top = pos.top - base.top - tip.offsetHeight - 8 + "px";
  };
  area.onclick = (e) => {
    const a = e.target.closest("button");
    if (!a) return;
    const item = hit(e);
    clearTip();
    if (item) open("CH", "all", "", item.act.number, 0, true);
    else if ("chapter" in a.dataset) open("CH", "all", a.dataset.chapter);
    else if (a.dataset.filter) open("CH", a.dataset.filter);
    else if ("again" in a.dataset) refresh(code);
  };

  function record(r, where) {
    const n = encodeURIComponent(r.number),
      flags = r.flags;
    const local = where !== "CH",
      place = local ? where : sr;
    const details = [],
      links = [],
      badges = [];
    if (!local) {
      const example = examples[targets[r.number]];
      if (example) {
        badges.push(s("linked") + " " + code + " " + example.number);
        if (example.url) links.push(outside(example.url, code + " " + example.number));
      }
      if (flags.includes("skipped")) {
        badges.push(s("skipped"), s(flags[1]));
        links.push(outside(ch.skippedUrls[r.number] + "/" + (lang === "en" ? "de" : lang), "Fedlex"));
      }
      if (flags.includes("structural")) badges.push(s("structural"));
      if (flags.includes("numbering")) {
        details.push(`<details data-numbering="${h(r.number)}"><summary>${s("numbering")}</summary>
          <div>${t("loading")}</div></details>`);
      }
      if (flags.includes("dates")) {
        for (const [lang, date, text, url] of ch.evidence[r.number]) {
          details.push(excerpt(lang, date, text));
          links.push(outside(url, "Fedlex · " + lang.toUpperCase()));
        }
      }
      if (flags.includes("review")) {
        const ids = ch.reviewIds[r.number];
        ids.forEach((id, i) =>
          links.push(
            link("#/findings?view=reviewed&id=" + encodeURIComponent(id), s("review") + (ids.length > 1 ? " " + (i + 1) : "")),
          ),
        );
      }
      if (r.id) links.push(link("#/act/" + encodeURIComponent(r.id), t("open_act")));
    } else {
      if (r.date)
        details.push(`<b>${h(r.date[1])} · ${s("confirmed")}</b>`, excerpt("de", r.date[0], r.excerpt));
      if (r.langs.length) badges.push(s("parsed") + " · " + r.langs.join(" / ").toUpperCase());
      else badges.push(s("noParse") + " · " + t("nav_numbering"));
      if (r.status !== "in_force") badges.push(s(r.status === "unknown" ? "pending" : r.status));
      if (r.confirmed)
        links.push(link(`#/cfinding/${where}/${n}/${encodeURIComponent(r.confirmed)}`, s("confirmed")));
      if (r.compared) links.push(link(`#/cact/${where}/${n}`, s("comparison")));
      if (r.url) links.push(outside(r.url, where === "NE" ? s("rendering") : s("source")));
      for (const g of r.gaps || []) {
        const status = officialGap(g) ? s("confirmed") : g[3] === "rendering" ? s("rendering") : s("pending");
        details.push(`<span>${s("gaps")} · ${g[0].toUpperCase()} · ${g[1]} → ${g[2]} · ${status}</span>`);
      }
      if (r.refs) {
        details.push(
          `<details><summary>${s("refs")} (${r.refs.length})</summary>${r.refs
            .map(
              ([l, where_, k, target, excerpt]) =>
                `<p><b>${h(l.toUpperCase())} · ${h(where_)} · ${s(k === "target_repealed" ? "act_repealed" : k)} · ${k === "target_repealed" || k === "target_not_in_force" ? where : sr} ${h(target)}</b>
          <br><span lang="${h(l)}">${h(excerpt)}</span></p>`,
            )
            .join("")}</details>`,
        );
      }
    }
    return `<li><div class="at-row-top"><strong>${place} ${h(r.number)}</strong><span>${h(badges.join(" · "))}</span></div>
      ${r.title ? `<p>${h(r.title)}</p>` : ""}${details.join("")}
      <div class="at-row-links">${links.join("")}</div></li>`;
  }
  function show(where, filter, chapter, query, start, exact) {
    const national = where === "CH";
    const keys = national ? federalKeys() : localFilters;
    const all = national ? rows : locals;
    const matches = (r, key) => key === "all" || r.flags.includes(key);
    const allowed = keys.filter((k) => k === "all" || all.some((r) => matches(r, k)));
    if (!allowed.includes(filter)) filter = "all";
    if (!chapters.includes(chapter) || !national) chapter = "";
    let page = Number.isSafeInteger(start) && start >= 0 ? start : 0;
    const size = 20;
    const title = national ? s("federal") : cantonName(where, lang);
    const selectChapter = national
      ? `<select id="at-chapter" aria-label="${s("chapter")}">${opt("", s("allChapters"), chapter)}
      ${chapters.map((d) => opt(d, sr + " " + d + " · " + srChapterName(d, lang), chapter)).join("")}</select>`
      : "";
    dialog.innerHTML = `<div class="at-dialog-head"><div class="at-title"><h2 id="at-dialog-title">${h(title)}</h2>
      <button type="button" data-dismiss aria-label="${s("back")}">×</button></div>
      <div class="at-search"><input id="at-query" type="search" maxlength="120" value="${h(query)}" placeholder="${s("search")}" aria-label="${s("search")}">
      <select id="at-filter" aria-label="${s("filter")}">${allowed.map((k) => opt(k, label(k), filter)).join("")}</select>
      ${selectChapter}</div>
      <p class="at-context"></p>
      <div class="at-pager"><span role="status"></span><button id="at-prev">← ${t("prev")}</button>
      <button id="at-next">${t("next")} →</button></div></div><ul></ul>`;
    const input = dialog.querySelector("#at-query"),
      list = dialog.querySelector("ul");
    const prev = dialog.querySelector("#at-prev"),
      next = dialog.querySelector("#at-next");
    function update() {
      const q = foldText(input.value).replace(/^(sr|rs|[a-z]{2})\s+(?=\d)/, "");
      const filtered = all.filter(
        (r) =>
          matches(r, filter) &&
          (!chapter || r.number.startsWith(chapter)) &&
          (exact ? r.number === input.value : r.search.includes(q)),
      );
      page = Math.max(0, Math.min(page, Math.ceil(filtered.length / size) - 1));
      const start = page * size,
        end = Math.min(start + size, filtered.length);
      dialog.querySelector("[role=status]").textContent =
        (filtered.length ? `${num(start + 1)}–${num(end)} / ` : "") + num(filtered.length);
      dialog.querySelector(".at-context").textContent =
        filter === "targets"
          ? s("linkHelp")
          : filter === "refs"
            ? s("refsHelp")
            : filter === "compared"
              ? s("comparedHelp")
              : filter === "rawGaps" || filter === "gaps"
                ? s("gapsHelp")
                : filter === "review"
                  ? s("sources")
                  : s("caution");
      prev.disabled = page === 0;
      next.disabled = end === filtered.length;
      list.innerHTML = filtered.length
        ? filtered
            .slice(start, end)
            .map((r) => record(r, where))
            .join("")
        : `<li>${t("search_empty")}</li>`;
      list.scrollTop = 0;
      setURL({ list: where, filter, chapter, q: input.value, page: page || "", exact: exact ? "1" : "" });
    }
    input.oninput = () => {
      page = 0;
      exact = false;
      update();
    };
    dialog.querySelector("#at-filter").onchange = (e) => {
      page = 0;
      filter = e.target.value;
      update();
    };
    if (national)
      dialog.querySelector("#at-chapter").onchange = (e) => {
        page = 0;
        chapter = e.target.value;
        update();
      };
    prev.onclick = () => {
      page--;
      update();
    };
    next.onclick = () => {
      page++;
      update();
    };
    update();
  }
  dialog.addEventListener(
    "toggle",
    async (e) => {
      const box = e.target;
      if (!box.open || !box.dataset.numbering || box.dataset.loaded) return;
      const host = box.querySelector("div");
      try {
        const [d, mod] = await Promise.all([ctx.loadFedcons(), import("./numbering.js")]);
        const subset = d.findings.filter(
          (f) => f.sr === box.dataset.numbering && d.classes[f.cls]?.published_as === "findings",
        );
        host.innerHTML = subset
          .map(
            (f) => `<p>${h(mod.clsLabel(f.cls, lang))} · ${h(mod.whereText(f))}
        · ${outside(f.link, "Fedlex " + f.lang.toUpperCase())}</p>`,
          )
          .join("");
        box.dataset.loaded = "1";
      } catch {
        host.textContent = s("failed");
      }
    },
    true,
  );
  dialog.onclick = (e) => {
    if (e.target === dialog || e.target.closest("[data-dismiss]")) dialog.close();
  };
  dialog.addEventListener("close", () => {
    if (dialog.isConnected) setURL({ list: "", filter: "", chapter: "", q: "", page: "", exact: "" });
  });
  async function open(where, filter, chapter = "", query = "", start = 0, exact = false) {
    const token = version;
    if (!dialog.open) {
      dialog.innerHTML = `<div class="at-dialog-head"><h2 id="at-dialog-title">${t("loading")}</h2></div>`;
      dialog.showModal();
    }
    try {
      await ready;
      if (token !== version || !dialog.isConnected || !dialog.open) return;
      show(where, filter, chapter, query, start, exact);
      dialog.querySelector("[data-dismiss]").focus({ preventScroll: true });
    } catch {
      dialog.innerHTML = `<div class="at-dialog-head"><h2 id="at-dialog-title">${s("failed")}</h2>
        <button data-dismiss>${s("back")}</button> <button data-retry>${s("retry")}</button></div>`;
      dialog.querySelector("[data-retry]").onclick = () => {
        refresh(code);
        open(where, filter, chapter, query, start, exact);
      };
    }
  }
  function refresh(next, initial = false) {
    const token = ++version;
    code = next;
    const modeParam = initial ? params.highlight : mode;
    mode = ["published", "structural", "numbering", "review"].includes(modeParam) ? modeParam : "published";
    if (scope() && (!initial || !params.highlight || modeParam === "targets")) mode = "targets";
    if (!initial) setURL({ highlight: mode });
    area.innerHTML = `<p>${t("loading")}</p>`;
    ready = Promise.all([getFederal(), scope() ? ctx.loadAtlas(code) : null]).then(([federal, ct]) => {
      if (version !== token || !container.isConnected) return;
      targets = ct?.targets || {};
      examples = Object.create(null);
      locals = [];
      for (const act of ct?.acts || []) {
        const title = act.titles?.[lang] || act.title;
        examples[act.number] = {
          ...act,
          title,
          search: foldText([act.number, act.title, ...Object.values(act.titles || {})].join(" ")),
          flags: localFlags(act),
        };
        locals.push(examples[act.number]);
      }
      rows = federal.map((r) => (targets[r.number] ? { ...r, flags: [...r.flags, "targets"] } : r));
      mosaic();
    });
    ready.catch(() => {
      if (token === version)
        area.innerHTML = `<p>${s("failed")} <button class="at-text" data-again>${s("retry")} ↻</button></p>`;
    });
    if (initial && (params.list === "CH" || (scope() && params.list === code))) {
      open(
        params.list,
        params.filter,
        params.chapter,
        (params.q || "").slice(0, 120),
        Number(params.page),
        params.exact === "1",
      );
    }
  }
  return { refresh, open };
}
