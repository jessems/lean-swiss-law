// Dashboard bootstrap, shard cache, keyboard-first search, i18n/theme persistence, and hash router.

import { DICT, createTranslator } from "./i18n.js";
import {
  authorityAbbr,
  authorityName,
  buildHash,
  escHtml,
  parseHash,
  searchActs,
  searchAllActs,
  searchAuthorities,
} from "./state.js";
import {
  renderActView,
  renderAuthoritiesView,
  renderAuthorityView,
  renderBrowseView,
  renderDownloadsView,
  renderFindingView,
  renderFindingsView,
  renderHomeView,
  renderMethodView,
} from "./views.js";

const STORAGE_LANG = "lsl_ui_lang";
const STORAGE_THEME = "lsl_ui_theme";

const cache = new Map();

// Replaced by the commit id when the site is deployed (.github/workflows/pages.yml), so a new
// deploy never mixes with files a browser still holds from the previous one.
const ASSET_VERSION = "dev";

async function fetchJson(relPath) {
  if (cache.has(relPath)) return cache.get(relPath);
  const url = ASSET_VERSION === "dev" ? relPath : `${relPath}${relPath.includes("?") ? "&" : "?"}v=${ASSET_VERSION}`;
  const p = fetch(url).then((res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${relPath}`);
    return res.json();
  });
  cache.set(relPath, p);
  try {
    return await p;
  } catch (err) {
    cache.delete(relPath);
    throw err;
  }
}

let cantonsModPromise = null;

function loadCantonsModule() {
  if (!cantonsModPromise) {
    cantonsModPromise = import("./cantons.js");
  }
  return cantonsModPromise;
}

function getUrlLang() {
  const parsed = parseHash(window.location.hash);
  const fromHash = (parsed.params.lang || "").toLowerCase();
  if (fromHash && DICT[fromHash]) return fromHash;
  try {
    const fromQuery = (new URLSearchParams(window.location.search).get("lang") || "").toLowerCase();
    if (fromQuery && DICT[fromQuery]) return fromQuery;
  } catch {}
  return "";
}

function getInitialLang() {
  const fromUrl = getUrlLang();
  if (fromUrl) return fromUrl;
  try {
    const saved = localStorage.getItem(STORAGE_LANG);
    if (saved && DICT[saved]) return saved;
  } catch {}
  return "en";
}

function getInitialTheme() {
  try {
    const saved = localStorage.getItem(STORAGE_THEME);
    if (saved === "light" || saved === "dark") return saved;
  } catch {}
  if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
    return "dark";
  }
  return "light";
}

let uiLang = getInitialLang();
let uiTheme = getInitialTheme();
let summary = null;
let examples = null;
let config = { repo_url: "", contact_url: "", contact_label: "" };
let renderSeq = 0;

function applyTheme(theme) {
  uiTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", uiTheme);
  const icon = document.getElementById("theme-icon");
  if (icon) icon.textContent = uiTheme === "dark" ? "☀" : "☾";
  try {
    localStorage.setItem(STORAGE_THEME, uiTheme);
  } catch {}
  window.dispatchEvent(new CustomEvent("lsl-theme-change", { detail: uiTheme }));
}

function applyLangChrome() {
  const t = createTranslator(uiLang);
  document.documentElement.lang = uiLang;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder));
  });
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.setAttribute("aria-pressed", String(btn.dataset.lang === uiLang));
  });

  if (summary) {
    const snapEl = document.getElementById("header-snapshot");
    if (snapEl) {
      snapEl.textContent = `${t("snapshot_label")}: ${summary.snapshot} · ${summary.git.commit}`;
    }
    const buildEl = document.getElementById("footer-build-info");
    if (buildEl) {
      buildEl.textContent = `${t("snapshot_label")} ${summary.snapshot} · ${t("build_label")} ${summary.git.commit} (${summary.git.commit_date})`;
    }
  }

  const linksEl = document.getElementById("footer-config-links");
  if (linksEl) {
    const links = [];
    if (config.repo_url) {
      links.push(`<a href="${escHtml(config.repo_url)}" target="_blank" rel="noopener noreferrer">${escHtml(t("source_repo"))} ↗</a>`);
    }
    if (config.contact_url) {
      const lbl = config.contact_label || t("report_problem");
      links.push(`<a href="${escHtml(config.contact_url)}" target="_blank" rel="noopener noreferrer">${escHtml(lbl)} ↗</a>`);
    }
    linksEl.innerHTML = links.join("");
  }
}

function navigate(hash) {
  if (window.location.hash === hash) {
    routeNow();
  } else {
    window.location.hash = hash;
  }
}

// ---------------------------------------------------------------------------
// Keyboard-first instant search combobox (offices in all languages + federal and cantonal acts)
// ---------------------------------------------------------------------------
function setupSearch() {
  const input = document.getElementById("global-search");
  const dropdown = document.getElementById("search-results");
  if (!input || !dropdown) return;

  let searchRows = null;
  let authRows = null;
  let cantonRows = null;
  let loadingPromise = null;
  let currentMatches = [];
  let activeIndex = -1;

  async function ensureIndex() {
    if (searchRows && authRows && cantonRows) return { searchRows, authRows, cantonRows };
    if (!loadingPromise) {
      loadingPromise = Promise.all([
        fetchJson("./data/search_index.json"),
        fetchJson("./data/authorities/index.json").catch(() => ({ institutions: [] })),
        fetchJson("./data/cantons/search_index.json").catch(() => ({ rows: [] })),
      ]).then(([actData, authData, cantData]) => {
        searchRows = actData.rows || [];
        authRows = authData.institutions || [];
        cantonRows = cantData.rows || [];
        return { searchRows, authRows, cantonRows };
      });
    }
    return loadingPromise;
  }

  function closeDropdown() {
    dropdown.hidden = true;
    input.setAttribute("aria-expanded", "false");
    activeIndex = -1;
  }

  function renderResults(authMatches, actMatches) {
    const t = createTranslator(uiLang);
    const items = [];
    for (const inst of authMatches) {
      items.push({ kind: "authority", hash: `#/authority/${encodeURIComponent(inst.id)}`, item: inst });
    }
    for (const m of actMatches) {
      const hash = m.kind === "canton"
        ? `#/cact/${encodeURIComponent(m.row[1].toLowerCase())}/${encodeURIComponent(m.row[2])}`
        : `#/act/${encodeURIComponent(m.row[0])}`;
      items.push({ kind: m.kind === "canton" ? "canton" : "act", hash, item: m.row });
    }
    currentMatches = items;
    activeIndex = items.length ? 0 : -1;

    if (!input.value.trim()) {
      closeDropdown();
      return;
    }

    if (!items.length) {
      dropdown.innerHTML = `<div class="search-empty">${escHtml(t("search_empty"))}</div>`;
      dropdown.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }

    const parts = [];
    let idx = 0;

    if (authMatches.length) {
      parts.push(`<div class="search-group-head">${escHtml(t("search_group_authorities"))}</div>`);
      for (const inst of authMatches) {
        const i = idx++;
        const name = authorityName(inst, uiLang);
        const abbr = authorityAbbr(inst, uiLang);
        const allAbbrs = [...new Set(Object.values(inst.alt_labels || {}).filter(Boolean))];
        const abbrHint = allAbbrs.length ? allAbbrs.slice(0, 3).join(" / ") : abbr;
        const meta = inst.hl_unique > 0
          ? `${inst.hl_unique} prov. · ${inst.acts_checked} acts`
          : `${inst.acts_checked} acts`;
        parts.push(`<a class="search-item" role="option" id="sr-opt-${i}" aria-selected="${i === activeIndex}" href="#/authority/${encodeURIComponent(inst.id)}" data-idx="${i}">
          <div class="search-item-top">
            <span><span class="badge badge-muted">${escHtml(t("search_office_tag"))}</span>${abbrHint ? ` <span class="search-abbr">${escHtml(abbrHint)}</span>` : ""}</span>
            <span class="search-meta">${escHtml(meta)}</span>
          </div>
          <div class="search-title">${escHtml(name)}</div>
        </a>`);
      }
    }

    if (actMatches.length) {
      if (authMatches.length) {
        parts.push(`<div class="search-group-head">${escHtml(t("search_group_acts"))}</div>`);
      }
      const titleIdx = uiLang === "fr" ? 7 : uiLang === "it" ? 8 : 6;
      for (const m of actMatches) {
        const i = idx++;
        if (m.kind === "canton") {
          const r = m.row; // [actid, canton, number, slug, cls, t_de, t_fr, t_it, nodes_max, hl, f_total]
          const title = (uiLang === "fr" && r[6]) || (uiLang === "it" && r[7]) || r[5] || r[6] || r[7] || `${r[1]} ${r[2]}`;
          const meta = r[9] > 0 ? `${r[9]} headline` : r[10] > 0 ? `${r[10]} kept apart` : `${r[8]} nodes`;
          parts.push(`<a class="search-item" role="option" id="sr-opt-${i}" aria-selected="${i === activeIndex}" href="${items[i].hash}" data-idx="${i}">
          <div class="search-item-top">
            <span><span class="badge badge-kernel search-layer-tag">${escHtml(r[1])}</span><span class="search-sr">${escHtml(r[2])}</span>${r[4] === "pdf" ? ` <span class="badge badge-heuristic search-layer-tag">pdf</span>` : ""}</span>
            <span class="search-meta">${escHtml(meta)}</span>
          </div>
          <div class="search-title">${escHtml(title)}</div>
        </a>`);
          continue;
        }
        const r = m.row;
        const abbrs = [r[3], r[4], r[5]].filter(Boolean);
        const uniqAbbrs = [...new Set(abbrs)].join(" / ");
        const hl = r[10] + r[11];
        parts.push(`<a class="search-item" role="option" id="sr-opt-${i}" aria-selected="${i === activeIndex}" href="#/act/${encodeURIComponent(r[0])}" data-idx="${i}">
          <div class="search-item-top">
            <span><span class="search-sr">SR ${escHtml(r[1])}</span>${uniqAbbrs ? ` · <span class="search-abbr">${escHtml(uniqAbbrs)}</span>` : ""}</span>
            <span class="search-meta">${hl > 0 ? `${hl} headline` : `${r[9]} nodes`}</span>
          </div>
          <div class="search-title">${escHtml(r[titleIdx] || r[6])}</div>
        </a>`);
      }
    }

    dropdown.innerHTML = parts.join("");
    dropdown.hidden = false;
    input.setAttribute("aria-expanded", "true");

    dropdown.querySelectorAll(".search-item").forEach((el) => {
      el.addEventListener("mousedown", (e) => {
        e.preventDefault();
        const i = Number(el.dataset.idx);
        const m = currentMatches[i];
        if (m) {
          closeDropdown();
          input.blur();
          navigate(m.hash);
        }
      });
    });
  }

  function updateActiveHighlight() {
    dropdown.querySelectorAll(".search-item").forEach((el, i) => {
      const sel = i === activeIndex;
      el.setAttribute("aria-selected", String(sel));
      if (sel) el.scrollIntoView({ block: "nearest" });
    });
  }

  function runSearch(q) {
    const authMatches = searchAuthorities(authRows, q, 6);
    const actMatches = searchAllActs(searchRows, cantonRows, q, 12);
    renderResults(authMatches, actMatches);
  }

  input.addEventListener("focus", () => {
    ensureIndex().then(() => {
      if (input.value.trim()) runSearch(input.value);
    });
  });

  input.addEventListener("input", async () => {
    const q = input.value.trim();
    if (!q) {
      closeDropdown();
      return;
    }
    await ensureIndex();
    runSearch(q);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDropdown();
      input.blur();
      return;
    }
    if (dropdown.hidden || !currentMatches.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIndex = (activeIndex + 1) % currentMatches.length;
      updateActiveHighlight();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIndex = (activeIndex - 1 + currentMatches.length) % currentMatches.length;
      updateActiveHighlight();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const target = currentMatches[Math.max(0, activeIndex)];
      if (target) {
        closeDropdown();
        input.blur();
        navigate(target.hash);
      }
    }
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".search-wrap")) closeDropdown();
  });

  // Global "/" shortcut to focus search
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = (document.activeElement && document.activeElement.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    e.preventDefault();
    input.focus();
    input.select();
  });
}

// ---------------------------------------------------------------------------
// Router
// ---------------------------------------------------------------------------
async function routeNow() {
  const seq = ++renderSeq;
  const main = document.getElementById("main-content");
  if (!main || !summary) return;

  const parsed = parseHash(window.location.hash);

  // Respect explicit ?lang=de|fr|it|en in URL (e.g. emailed authority links)
  const urlLang = (parsed.params.lang || "").toLowerCase();
  if (urlLang && DICT[urlLang] && urlLang !== uiLang) {
    uiLang = urlLang;
    applyLangChrome();
  }

  const t = createTranslator(uiLang);

  document.body.classList.toggle("law-coverage", parsed.route === "coverage");
  document.body.classList.toggle("law-map", parsed.route === "map");
  document.body.classList.toggle("front", parsed.route === "home");
  document.getElementById("site-menu").open = false;
  document.title = parsed.route === "home" ? t("nav_leads")+" · Lean Swiss Law" : "Lean Swiss Law · "+t("nav_explore");
  // Update active nav link
  const navRoute =
    parsed.route === "authority"
      ? "authorities"
      : parsed.route === "canton" || parsed.route === "cact" || parsed.route === "cfinding"
      ? "cantons"
      : parsed.route;
  document.querySelectorAll("#main-nav a").forEach((a) => {
    const active = a.dataset.route === navRoute;
    if (active) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });

  const ctx = {
    summary,
    examples,
    config,
    lang: uiLang,
    t,
    navigate,
    loadAtlas: (part = "index") => fetchJson(`./data/atlas/${encodeURIComponent(part)}.json`),
    loadActIndex: () => fetchJson("./data/search_index.json"),
    loadCorpusMap: () => fetchJson("./data/corpus_map.json"),
    loadLanguageMap: () => fetchJson("./data/language_map.json"),
    loadChapter: (ch) => fetchJson(`./data/chapters/sr_${encodeURIComponent(ch)}.json`),
    loadHeadlineFindings: () => fetchJson("./data/findings_headline.json"),
    loadKeptApartChapter: (ch) => fetchJson(`./data/kept_apart/sr_${encodeURIComponent(ch)}.json`),
    loadAct: (actid) => fetchJson(`./data/acts/${encodeURIComponent(actid)}.json`),
    loadAuthoritiesIndex: () => fetchJson("./data/authorities/index.json"),
    loadAuthority: (id) => fetchJson(`./data/authorities/${encodeURIComponent(id)}.json`),
    loadReports: () => fetchJson("./data/reports.json").catch(() => ({})),
    loadFedcons: () => fetchJson("./data/fedcons.json"),
    loadFederalOverview: () => fetchJson("./data/federal/overview.json"),
    loadFederalList: (id) => fetchJson(`./data/federal/${encodeURIComponent(id)}.json`),
    loadCantonMap: () => fetchJson("./data/canton_map.json"),
    loadCantonSummary: () => fetchJson("./data/cantons/summary.json"),
    loadCantonAuthorities: () => fetchJson("./data/cantons/authorities.json"),
    loadCantonActs: (ct) => fetchJson(`./data/cantons/acts_${encodeURIComponent(ct)}.json`),
    loadCantonActFindings: (ct, slug) =>
      fetchJson(`./data/cantons/findings/${encodeURIComponent(ct)}/${encodeURIComponent(slug)}.json`),
  };

  // Hide any lingering corpus map tooltip on route change
  const tip = document.getElementById("corpus-map-tooltip");
  if (tip) tip.hidden = true;

  if (parsed.route === "home") {
    const mod = await import("./front.js");
    if (seq !== renderSeq) return;
    mod.renderFront(main, ctx);
  } else if (parsed.route === "coverage") {
    document.title = t("nav_coverage") + " · Lean Swiss Law";
    main.innerHTML = `<div class="container loading-state" role="status">${escHtml(t("loading"))}</div>`;
    try {
      const [mod, data, structure] = await Promise.all([
        import("./coverage.js"),
        fetchJson("./data/coverage.json"),
        fetchJson("./data/structure.json").catch(() => null),
      ]);
      if (seq !== renderSeq) return;
      mod.renderCoverage(main, ctx, parsed.params, data, structure);
    } catch (err) {
      if (seq !== renderSeq) return;
      console.error(err);
      const message = {
        en: "Could not load coverage data.", de: "Die Prüfdaten konnten nicht geladen werden.",
        fr: "Impossible de charger les données de couverture.", it: "Impossibile caricare i dati di copertura.",
      }[uiLang];
      main.innerHTML = `<div class="container"><p role="alert">${message}</p>
        <button class="btn">${escHtml(t("nav_coverage"))} ↻</button> · <a href="#/map">${escHtml(t("nav_map"))}</a></div>`;
      main.querySelector("button").onclick = routeNow;
    }
  } else if (parsed.route === "map") {
    document.title = t("nav_map")+" · Lean Swiss Law";
    main.innerHTML = `<div class="container loading-state">${escHtml(t("canton_map_loading"))}</div>`;
    try {
      const [mod, index, geo, lakes] = await Promise.all([
        import("./atlas.js"), ctx.loadAtlas(), ctx.loadCantonMap(), ctx.loadLanguageMap()
      ]);
      if (seq !== renderSeq) return;
      mod.renderAtlas(main, ctx, parsed.params, { index, geo, lakes });
    } catch (err) {
      if (seq !== renderSeq) return;
      console.error(err);
      main.innerHTML = `<div class="container"><p>${escHtml(t("canton_map_error"))}</p>
        <button class="btn">${escHtml(t("nav_map"))} ↻</button> · <a href="#/federal">${escHtml(t("nav_federal"))}</a>
        · <a href="#/cantons">${escHtml(t("nav_cantons"))}</a></div>`;
      main.querySelector("button").onclick = routeNow;
    }
  } else if (parsed.route === "explore") {
    await renderHomeView(main, ctx);
  } else if (parsed.route === "federal") {
    const mod = await import("./federal.js");
    await mod.renderFederalView(main, ctx, parsed.params);
  } else if (parsed.route === "browse") {
    await renderBrowseView(main, ctx, parsed.params);
  } else if (parsed.route === "cantons") {
    const mod = await loadCantonsModule();
    await mod.renderCantonsView(main, ctx);
  } else if (parsed.route === "canton") {
    const mod = await loadCantonsModule();
    await mod.renderCantonDetailView(main, ctx, parsed.id);
  } else if (parsed.route === "cact") {
    const mod = await loadCantonsModule();
    await mod.renderCantonActView(main, ctx, parsed.canton, parsed.number);
  } else if (parsed.route === "cfinding") {
    const mod = await loadCantonsModule();
    await mod.renderCantonFindingView(main, ctx, parsed.canton, parsed.number, parsed.id);
  } else if (parsed.route === "authorities") {
    await renderAuthoritiesView(main, ctx, parsed.params);
  } else if (parsed.route === "authority") {
    if (String(parsed.id || "").toLowerCase().startsWith("canton-")) {
      const mod = await loadCantonsModule();
      await mod.renderCantonAuthorityView(main, ctx, parsed.id, parsed.params);
    } else {
      await renderAuthorityView(main, ctx, parsed.id, parsed.params);
    }
  } else if (parsed.route === "review") {
    const [mod, rows] = await Promise.all([import("./review.js"), fetchJson("./data/federal-review.json")]);
    if (seq !== renderSeq) return;
    mod.renderReview(main, ctx, parsed.params, rows);
  } else if (parsed.route === "findings") {
    await renderFindingsView(main, ctx, parsed.params);
  } else if (parsed.route === "act") {
    await renderActView(main, ctx, parsed.id);
  } else if (parsed.route === "finding") {
    await renderFindingView(main, ctx, parsed.id);
  } else if (parsed.route === "numbering") {
    const mod = await import("./numbering.js");
    await mod.renderNumberingView(main, ctx, parsed.params);
  } else if (parsed.route === "method") {
    renderMethodView(main, ctx);
  } else if (parsed.route === "downloads") {
    renderDownloadsView(main, ctx);
  } else {
    await renderHomeView(main, ctx);
  }

  if (seq === renderSeq) {
    window.scrollTo(0, 0);
  }
}

async function init() {
  applyTheme(uiTheme);

  // Wire theme toggle
  const themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      applyTheme(uiTheme === "dark" ? "light" : "dark");
    });
  }

  // Wire language switcher
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = btn.dataset.lang;
      if (DICT[next] && next !== uiLang) {
        uiLang = next;
        try {
          localStorage.setItem(STORAGE_LANG, uiLang);
        } catch {}
        // If current hash explicitly carries ?lang=..., update it so it doesn't revert
        const parsed = parseHash(window.location.hash);
        if (parsed.params.lang) {
          const pathPart = (window.location.hash || "#/").replace(/^#/, "").split("?")[0] || "/";
          const nextHash = buildHash(pathPart, { ...parsed.params, lang: uiLang });
          try {
            history.replaceState(null, "", nextHash);
          } catch {}
        }
        applyLangChrome();
        routeNow();
      }
    });
  });

  const menu = document.getElementById("site-menu");
  document.addEventListener("click", e => {
    if (!menu.contains(e.target) || e.target.closest("a")) menu.open = false;
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && menu.open) {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
  setupSearch();
  applyLangChrome();

  try {
    const [sumData, exData, cfgData] = await Promise.all([
      fetchJson("./data/summary.json"),
      fetchJson("./data/examples.json"),
      fetchJson("./config.json").catch(() => ({ repo_url: "", contact_url: "", contact_label: "" })),
    ]);
    summary = sumData;
    examples = exData;
    config = cfgData || config;
    applyLangChrome();
    window.addEventListener("hashchange", routeNow);
    await routeNow();
  } catch (err) {
    const main = document.getElementById("main-content");
    if (main) {
      main.innerHTML = `<div class="container panel"><h1>Error loading dashboard data</h1><p class="muted">${escHtml(err.message)}</p></div>`;
    }
  }
}

init();
