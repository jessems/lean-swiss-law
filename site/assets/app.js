// Dashboard bootstrap, shard cache, keyboard-first search, i18n/theme persistence, and hash router.

import { DICT, createTranslator } from "./i18n.js";
import { escHtml, parseHash, searchAllActs } from "./state.js";
import {
  renderActView,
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
let cantonsModPromise = null;

function loadCantonsModule() {
  if (!cantonsModPromise) {
    cantonsModPromise = import("./cantons.js");
  }
  return cantonsModPromise;
}

async function fetchJson(relPath) {
  if (cache.has(relPath)) return cache.get(relPath);
  const p = fetch(relPath).then((res) => {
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

function getInitialLang() {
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
// Keyboard-first instant search combobox (federal + cantonal acts, lazy-loaded)
// ---------------------------------------------------------------------------
function setupSearch() {
  const input = document.getElementById("global-search");
  const dropdown = document.getElementById("search-results");
  if (!input || !dropdown) return;

  let fedRows = null;
  let cantonRows = null;
  let loadingPromise = null;
  let currentMatches = [];
  let activeIndex = -1;

  async function ensureIndex() {
    if (fedRows !== null) return { fedRows, cantonRows };
    if (!loadingPromise) {
      loadingPromise = Promise.all([
        fetchJson("./data/search_index.json").then((d) => d.rows || []),
        fetchJson("./data/cantons/search_index.json")
          .then((d) => d.rows || [])
          .catch(() => []),
      ]).then(([fed, cant]) => {
        fedRows = fed;
        cantonRows = cant;
        return { fedRows, cantonRows };
      });
    }
    return loadingPromise;
  }

  function closeDropdown() {
    dropdown.hidden = true;
    input.setAttribute("aria-expanded", "false");
    activeIndex = -1;
  }

  function matchHref(m) {
    if (m.kind === "canton") {
      return `#/cact/${encodeURIComponent(m.row[1].toLowerCase())}/${encodeURIComponent(m.row[2])}`;
    }
    return `#/act/${encodeURIComponent(m.row[0])}`;
  }

  function renderResults(matches) {
    const t = createTranslator(uiLang);
    currentMatches = matches;
    activeIndex = matches.length ? 0 : -1;

    if (!input.value.trim()) {
      closeDropdown();
      return;
    }

    if (!matches.length) {
      dropdown.innerHTML = `<div class="search-empty">${escHtml(t("search_empty"))}</div>`;
      dropdown.hidden = false;
      input.setAttribute("aria-expanded", "true");
      return;
    }

    dropdown.innerHTML = matches
      .map((m, i) => {
        const href = matchHref(m);
        if (m.kind === "canton") {
          const r = m.row; // [actid, canton, number, slug, cls, t_de, t_fr, t_it, nodes_max, hl, f_total]
          const title =
            (uiLang === "fr" && r[6]) ||
            (uiLang === "it" && r[7]) ||
            r[5] ||
            r[6] ||
            r[7] ||
            `${r[1]} ${r[2]}`;
          const meta =
            r[9] > 0
              ? `${r[9]} headline`
              : r[10] > 0
              ? `${r[10]} kept apart`
              : `${r[8]} nodes`;
          return `<a class="search-item" role="option" id="sr-opt-${i}" aria-selected="${i === activeIndex}" href="${href}" data-idx="${i}">
            <div class="search-item-top">
              <span><span class="badge badge-kernel search-layer-tag">${escHtml(r[1])}</span><span class="search-sr">${escHtml(r[2])}</span>${r[4] === "pdf" ? ` <span class="badge badge-heuristic search-layer-tag">pdf</span>` : ""}</span>
              <span class="search-meta">${escHtml(meta)}</span>
            </div>
            <div class="search-title">${escHtml(title)}</div>
          </a>`;
        }
        const r = m.row;
        const titleIdx = uiLang === "fr" ? 7 : uiLang === "it" ? 8 : 6;
        const abbrs = [r[3], r[4], r[5]].filter(Boolean);
        const uniqAbbrs = [...new Set(abbrs)].join(" / ");
        const hl = r[10] + r[11];
        return `<a class="search-item" role="option" id="sr-opt-${i}" aria-selected="${i === activeIndex}" href="${href}" data-idx="${i}">
          <div class="search-item-top">
            <span><span class="badge badge-muted search-layer-tag">SR</span> <span class="search-sr">SR ${escHtml(r[1])}</span>${uniqAbbrs ? ` · <span class="search-abbr">${escHtml(uniqAbbrs)}</span>` : ""}</span>
            <span class="search-meta">${hl > 0 ? `${hl} headline` : `${r[9]} nodes`}</span>
          </div>
          <div class="search-title">${escHtml(r[titleIdx] || r[6])}</div>
        </a>`;
      })
      .join("");

    dropdown.hidden = false;
    input.setAttribute("aria-expanded", "true");

    dropdown.querySelectorAll(".search-item").forEach((el) => {
      el.addEventListener("mousedown", (e) => {
        e.preventDefault();
        const idx = Number(el.dataset.idx);
        const m = currentMatches[idx];
        if (m) {
          closeDropdown();
          input.blur();
          navigate(matchHref(m));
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

  input.addEventListener("focus", () => {
    ensureIndex().then(({ fedRows: f, cantonRows: c }) => {
      if (input.value.trim()) renderResults(searchAllActs(f, c, input.value, 15));
    });
  });

  input.addEventListener("input", async () => {
    const q = input.value.trim();
    if (!q) {
      closeDropdown();
      return;
    }
    const { fedRows: f, cantonRows: c } = await ensureIndex();
    renderResults(searchAllActs(f, c, q, 15));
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
        navigate(matchHref(target));
      }
    }
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".search-wrap")) closeDropdown();
  });

  // Global "/" shortcut to focus search
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = ((document.activeElement && document.activeElement.tagName) || "").toLowerCase();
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
  const t = createTranslator(uiLang);

  // Update active nav link
  const navRoute =
    parsed.route === "canton" || parsed.route === "cact" || parsed.route === "cfinding"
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
    loadCorpusMap: () => fetchJson("./data/corpus_map.json"),
    loadLanguageMap: () => fetchJson("./data/language_map.json"),
    loadCantonMap: () => fetchJson("./data/canton_map.json"),
    loadCantonSummary: () => fetchJson("./data/cantons/summary.json"),
    loadCantonActs: (ct) => fetchJson(`./data/cantons/acts_${encodeURIComponent(ct)}.json`),
    loadCantonActFindings: (ct, slug) =>
      fetchJson(`./data/cantons/findings/${encodeURIComponent(ct)}/${encodeURIComponent(slug)}.json`),
    loadChapter: (ch) => fetchJson(`./data/chapters/sr_${encodeURIComponent(ch)}.json`),
    loadHeadlineFindings: () => fetchJson("./data/findings_headline.json"),
    loadKeptApartChapter: (ch) => fetchJson(`./data/kept_apart/sr_${encodeURIComponent(ch)}.json`),
    loadAct: (actid) => fetchJson(`./data/acts/${encodeURIComponent(actid)}.json`),
  };

  // Hide any lingering corpus map tooltip on route change
  const tip = document.getElementById("corpus-map-tooltip");
  if (tip) tip.hidden = true;

  if (parsed.route === "home") {
    await renderHomeView(main, ctx);
  } else if (parsed.route === "browse") {
    await renderBrowseView(main, ctx, parsed.params);
  } else if (parsed.route === "findings") {
    await renderFindingsView(main, ctx, parsed.params);
  } else if (parsed.route === "act") {
    await renderActView(main, ctx, parsed.id);
  } else if (parsed.route === "finding") {
    await renderFindingView(main, ctx, parsed.id);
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
        applyLangChrome();
        routeNow();
      }
    });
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
