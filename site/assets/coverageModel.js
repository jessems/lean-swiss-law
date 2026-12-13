// The same per-act cells drive the inventory, test totals, drill-down and CSV.
// A zero denotes a completed test. A negative sentinel never means "passed".
import { foldText, toCsv } from "./state.js";

export const MISSING = -1,
  OUTSIDE = -2,
  NO_INPUT = -3;
export const pageSize = 25;
export const recordFilters = [
  "all",
  "checked",
  "complete",
  "partial",
  "none",
  "flags",
  "file",
  "absent",
  "catalogue",
  "officialGap",
  "officialMatch",
  "extra",
];
export const testFilters = ["all", "ran", "missing", "flags", "na", "noInput"];

export function unpack(data, lang) {
  const groups = {};
  const all = [];
  const lookup = new Map();
  for (const [code, { scope, rows }] of Object.entries(data.collections)) {
    const acts = rows.map(([number, titles, languages, text, status, reason, url, checks, extra = {}]) => {
      const title = titles[lang] || titles.de || titles.fr || titles.it || titles.original || "";
      const terms = code === "CH" ? ["SR " + number, "RS " + number, "CH " + number] : [code + " " + number];
      const search = foldText([...terms, ...Object.values(titles), extra.aliases].join(" "));
      const ran = checks.filter((n) => n >= 0).length;
      const pending = checks.filter((n) => n === MISSING).length;
      const progress = !ran ? "none" : pending ? "partial" : "complete";
      const indexed = status === "in_force" && scope === "index";
      const flagged = checks.some((n) => n > 0);
      const key = code + "/" + number;
      const row = {
        code,
        key,
        scope,
        number,
        title,
        search,
        languages,
        text,
        status,
        reason,
        url,
        checks,
        extra,
        ran,
        pending,
        progress,
        indexed,
        flagged,
      };
      lookup.set(key, row);
      all.push(row);
      return row;
    });
    groups[code] = { scope, acts, listed: acts.filter((r) => r.indexed) };
  }
  const cantons = all.filter((r) => r.code !== "CH");
  const groupsByScope = {
    all,
    cantons,
    registers: all.filter((r) => r.indexed),
    indexed: cantons.filter((r) => r.indexed),
    other: cantons.filter((r) => r.scope !== "index"),
    catalogue: cantons.filter((r) => r.text === "catalogue"),
    extra: cantons.filter((r) => !r.indexed && r.scope === "index"),
    ...Object.fromEntries(Object.entries(groups).map(([code, g]) => [code, g.acts])),
  };
  return { groups, all, groupsByScope, lookup, tests: data.tests };
}

export function inventory(acts) {
  const totals = {
    total: acts.length,
    complete: 0,
    partial: 0,
    none: 0,
    parsed: 0,
    comparisonOnly: 0,
    read: 0,
    file: 0,
    absent: 0,
    catalogue: 0,
  };
  for (const r of acts) {
    totals[r.progress]++;
    if (r.checks[2] >= 0) totals.parsed++;
    else if (r.code !== "CH" && r.checks[1] >= 0) totals.comparisonOnly++;
    if (r.text === "noXML" || r.text === "absent") totals.absent++;
    else if (r.text === "file") totals.file++;
    else if (r.text === "catalogue") totals.catalogue++;
    else totals.read++;
  }
  return totals;
}

export function testCounts(acts, i) {
  const counts = { ran: 0, missing: 0, na: 0, noInput: 0, flags: 0, signals: 0 };
  for (const { checks } of acts) {
    const n = checks[i];
    if (n === OUTSIDE) counts.na++;
    else if (n === NO_INPUT) counts.noInput++;
    else if (n === MISSING) counts.missing++;
    else {
      counts.ran++;
      if (n > 0) {
        counts.flags++;
        counts.signals += n;
      }
    }
  }
  return counts;
}

export function initialFilters(model, params) {
  const scope = Object.hasOwn(model.groupsByScope, params.scope) ? params.scope : "all";
  const test = model.tests.includes(params.test) ? params.test : "";
  const show = (test ? testFilters : recordFilters).includes(params.show) ? params.show : "all";
  return {
    scope,
    test,
    show,
    q: (params.q || "").slice(0, 256),
    page: Math.max(1, parseInt(params.page, 10) || 1),
    act: params.act || "",
  };
}

export function selectRecords(model, { scope, test, show, q }) {
  const i = model.tests.indexOf(test);
  const query = foldText(q);
  const rows = model.groupsByScope[scope];
  const out = rows.filter((r) => {
    if (query && !r.search.includes(query)) return false;
    if (show === "all") return true;
    if (i >= 0) {
      const n = r.checks[i];
      return show === "ran"
        ? n >= 0
        : show === "flags"
          ? n > 0
          : show === "missing"
            ? n === MISSING
            : show === "noInput"
              ? n === NO_INPUT
              : n === OUTSIDE;
    }
    if (show === "flags") return r.flagged;
    if (show === "officialGap") return !!r.extra.officialGap;
    if (show === "officialMatch") return !!r.extra.confirmed;
    if (show === "checked") return r.ran > 0;
    if (show === "catalogue") return r.text === "catalogue";
    if (show === "extra") return !r.indexed;
    if (show === "absent") return r.text === "noXML" || r.text === "absent";
    if (show === "file") return r.text === "file";
    return r.progress === show;
  });
  if (i >= 0 && show === "flags") out.sort((a, b) => b.checks[i] - a.checks[i]);
  if (query) out.sort((a, b) => Number(foldText(b.number) === query) - Number(foldText(a.number) === query));
  return out;
}

export function exportRows(records, tests, lang) {
  const cell = (n) =>
    n === OUTSIDE ? "outside_scope" : n === NO_INPUT ? "no_input" : n === MISSING ? "not_run" : n;
  function safe(s) {
    // Spreadsheet applications may interpret titles starting with these characters as formulae.
    return typeof s === "string" && /^\s*[=+@-]/.test(s) ? "'" + s : s;
  }
  return toCsv(
    [
      "jurisdiction",
      "act",
      "title",
      "languages",
      "collection",
      "status",
      "text",
      "catalogue_source",
      "comparison_skip",
      "progress",
      "tests_run",
      "tests_pending",
      ...tests,
      "impossible_date",
      "portal_article_gap",
      "portal_language_finding",
      "source",
    ],
    records.map((r) =>
      [
        r.code,
        r.number,
        r.title,
        r.languages,
        r.scope,
        r.status,
        r.text,
        r.extra.origin || "",
        r.reason,
        r.progress,
        r.ran,
        r.pending,
        ...r.checks.map(cell),
        r.extra.date || "",
        r.extra.officialGap ? "confirmed" : "",
        r.extra.confirmed || "",
        r.url + (r.code === "CH" ? "/" + (lang === "en" ? "de" : lang) : ""),
      ].map(safe),
    ),
  );
}
