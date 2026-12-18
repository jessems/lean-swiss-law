// node --experimental-default-type=module --test tests/coverage.test.mjs
import { readFileSync } from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import { buildHash, parseHash } from "../site/assets/state.js";
import { coverageText } from "../site/assets/coverageText.js";
import {
  MISSING,
  OUTSIDE,
  NO_INPUT,
  unpack,
  testCounts,
  inventory,
  initialFilters,
  selectRecords,
  exportRows,
} from "../site/assets/coverageModel.js";

const get = (name) => JSON.parse(readFileSync(new URL("../site/data/" + name + ".json", import.meta.url)));
const data = get("coverage");
const atlas = get("atlas/index");
const model = unpack(data, "en");
const { all, groups, groupsByScope: scope, tests } = model;
const select = (params) => selectRecords(model, initialFilters(model, params));
const testStats = (rows, key) => testCounts(rows, tests.indexOf(key));

test("every jurisdiction and number identifies one titled and sourced record", () => {
  assert.equal(Object.keys(groups).length, 27);
  assert.equal(model.lookup.size, all.length);
  assert.equal(data.federal, atlas.federal.snapshot);
  assert.equal(data.cantonal, atlas.sourceDate);
  for (const r of all) {
    assert.ok(r.number && r.title, r.key);
    assert.ok(r.url.startsWith("https://"), r.key);
    assert.equal(r.checks.length, tests.length);
    assert.ok(r.checks.every((n) => Number.isInteger(n) && n >= NO_INPUT));
    assert.equal(r.ran > 0, ["read", "xml", "pdfText"].includes(r.text), r.key);
  }
});

test("inventory totals distinguish tested records, matching files, missing files and title-only material", () => {
  const totals = inventory(all);
  assert.equal(totals.total, totals.read + totals.none);
  assert.equal(totals.read, totals.complete + totals.partial);
  assert.equal(totals.none, totals.file + totals.absent + totals.catalogue);
  for (const kind of ["none", "complete", "partial", "file", "absent", "catalogue"])
    assert.equal(select({ show: kind }).length, totals[kind]);
  assert.equal(select({ show: "checked" }).length, totals.read);
  assert.equal(select({ scope: "registers", show: "none" }).length, totals.none - totals.catalogue);
  assert.equal(scope.registers.length, atlas.federal.listed + scope.indexed.length);
  assert.equal(all.length, scope.registers.length + scope.other.length + scope.extra.length);
  assert.ok(scope.extra.every((r) => r.status !== "in_force" && r.ran > 0));
});

test("catalogue records do not inflate portal denominators or imply an audit", () => {
  for (const [code, source] of Object.entries(atlas.cantons)) {
    const g = groups[code];
    const counts = inventory(g.acts);
    assert.equal(g.scope, source.scope);
    assert.equal(counts.parsed, source.parsed || 0);
    assert.equal(testStats(g.acts, "structure").ran, source.compared || 0);
    assert.equal(testStats(g.acts, "dates").flags, Object.keys(source.dates || {}).length);
    if (source.scope === "index") {
      assert.equal(g.listed.length, source.listed);
      assert.equal(inventory(g.listed).parsed, source.matched);
      assert.equal(counts.catalogue, 0);
    } else assert.equal(g.listed.length, 0);
    if (source.scope === "pdf" || source.scope === "blocked") {
      // only catalogue entries and plain text extracted from PDFs: no numbering, no comparison
      const text = g.acts.filter((r) => r.text === "pdfText");
      assert.equal(counts.catalogue + text.length, g.acts.length);
      assert.equal(counts.parsed + counts.comparisonOnly, 0);
      assert.equal(counts.read, text.length);
    }
  }
  assert.ok(scope.catalogue.length > 0);
  assert.ok(
    scope.catalogue.every(
      (r) =>
        r.progress === "none" &&
        // the official site shows a few no longer in force (missing_official.csv): repealed, outside the tests
        (r.status === "unknown" || (r.status === "abrogated" && r.reason === "officialNotInForce")) &&
        !r.languages &&
        !r.indexed &&
        !r.flagged,
    ),
  );
});

test("a language comparison can run independently of numbering and date parsing", () => {
  const c = inventory(scope.indexed);
  // the rest of the read acts are plain text (a PDF, or an official page the rendering lacks): dates and references only
  const textOnly = scope.indexed.filter(
    (r) => ["read", "pdfText"].includes(r.text) && r.checks[tests.indexOf("numbering")] < 0 && r.checks[tests.indexOf("structure")] < 0,
  );
  assert.ok(textOnly.every((r) => r.extra.pdfText && r.checks[tests.indexOf("dates")] >= 0), "plain text, dates read");
  assert.equal(c.read, c.parsed + c.comparisonOnly + textOnly.length);
  const r = model.lookup.get("FR/743.0.1"); // FR 28.81 joined the numbering check (PDF layout supplement)
  assert.equal(r.progress, "partial");
  assert.ok(r.checks[tests.indexOf("structure")] >= 0);
  assert.equal(r.checks[tests.indexOf("numbering")], MISSING);
  assert.ok(r.languages.includes("fr"));
  assert.ok(r.languages.includes("de"));
});

test("federal XML availability, alignment, parsing and absence of footnote links are independent", () => {
  const f = atlas.federal;
  assert.equal(inventory(scope.CH).total, f.listed);
  assert.equal(inventory(scope.CH).read, f.xml);
  for (const type of ["dates", "figures", "references"]) assert.equal(testStats(scope.CH, type).ran, f.xml);
  for (const type of ["structure", "numbering"]) assert.equal(testStats(scope.CH, type).ran, f.parsed);
  assert.equal(testStats(scope.CH, "links").signals, 0);
  assert.equal(testStats(scope.CH, "links").ran + testStats(scope.CH, "links").noInput, f.parsed);
  assert.equal(model.lookup.get("CH/432.303.2").text, "noXML");
  assert.equal(model.lookup.get("CH/112.1").progress, "partial");
  assert.equal(model.lookup.get("CH/131.215").checks[tests.indexOf("links")], NO_INPUT);
  assert.equal(model.lookup.get("CH/101").checks[tests.indexOf("local")], OUTSIDE);
  assert.equal(model.lookup.get("CH/101").extra.older, "2024-03-03");
  assert.equal(
    testStats(scope.CH, "wording").signals,
    get("federal-review").reduce((n, r) => n + r.versions.filter((v) => v.role === "snapshot").length, 0),
  );
  assert.equal(data.review, f.review);
});

test("every test cell opens exactly its act set, with signals distinct from flagged texts", () => {
  for (const [key, rows] of Object.entries(scope))
    for (const [i, kind] of tests.entries()) {
      const counts = testCounts(rows, i);
      assert.equal(counts.ran + counts.missing + counts.na + counts.noInput, rows.length);
      for (const show of ["ran", "missing", "na", "noInput", "flags"]) {
        const list = select({ scope: key, test: kind, show });
        assert.equal(list.length, counts[show], [key, kind, show].join("/"));
        if (show === "flags")
          assert.equal(
            list.reduce((n, r) => n + r.checks[i], 0),
            counts.signals,
          );
      }
    }
  const errors = select({ test: "dates", show: "flags" });
  assert.deepEqual(errors.map((r) => r.key).sort(), ["BS/561.121", "CH/817.023.41", "GL/IV G/5/10"]);
  for (const r of errors) assert.ok(r.extra.date);
  assert.equal(testStats(all, "dates").signals, 3);
});

test("search and URL round trips preserve the exact act number and the language", () => {
  const params = { scope: "GL", q: "IV G/5/10", act: "GL/IV G/5/10", test: "dates", show: "flags", lang: "fr" };
  const parsed = parseHash(buildHash("coverage", params));
  assert.equal(parsed.route, "coverage");
  assert.deepEqual(parsed.params, params);
  assert.equal(select(parsed.params)[0].key, params.act);
  assert.equal(select({ scope: "CH", q: "RS 921.01" })[0].key, "CH/921.01");
  assert.ok(select({ scope: "CH", q: "Bundesverfassung" }).some((r) => r.number === "101"));
  assert.ok(select({ scope: "NE", q: "neuchatel" }).length > 0);
  assert.deepEqual(
    initialFilters(model, { scope: "__proto__", test: "toString", show: "unknown", page: "-4" }),
    initialFilters(model, {}),
  );
});

test("CSV preserves different negative states, zeroes and quoted fields", () => {
  const r = { ...model.lookup.get("CH/131.215"), title: '=unsafe, "example"' };
  const csv = exportRows([r, model.lookup.get("CH/432.303.2")], tests, "fr");
  assert.equal(csv.trimEnd().split("\r\n").length, 3);
  for (const str of ['"\'=unsafe, ""example"""', "no_input", "not_run", "outside_scope", ",0,", "/fr"])
    assert.ok(csv.includes(str), str);
});

test("all supported languages explain every check, its scope and the skip reasons", () => {
  for (const lang of ["en", "de", "fr", "it"]) {
    const s = coverageText(lang);
    assert.equal(s("shortNames").length, tests.length);
    const reasons = new Set(all.map((r) => r.reason).filter(Boolean));
    for (const key of [
      ...tests,
      ...tests.map((t) => t + "Help"),
      ...reasons,
      "missing",
      "na",
      "noInput",
      "catalogueHelp",
      "checked",
      "complete",
      "partial",
      "none",
    ]) {
      assert.ok(s(key) && s(key) !== key, lang + " " + key);
    }
  }
});

test("source matches remain separate from the broader signals and date errors", () => {
  const officialGaps = select({ show: "officialGap" });
  const matches = select({ show: "officialMatch" });
  assert.equal(
    officialGaps.length,
    Object.values(atlas.cantons).reduce((n, c) => n + (c.official || 0), 0),
  );
  assert.ok(officialGaps.every((r) => r.checks[tests.indexOf("numbering")] > 0));
  assert.deepEqual(
    matches.map((r) => r.key),
    ["BE/945.1-1"],
  );
  assert.ok(matches[0].checks[tests.indexOf("structure")] > 0);
  assert.ok(exportRows(matches, tests, "en").includes("repealed_live_8e0798830e"));
});
