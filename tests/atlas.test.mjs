// Run with node --experimental-default-type=module --test tests/atlas.test.mjs
import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { buildHash, parseHash } from "../site/assets/state.js";
import { atlasText } from "../site/assets/atlasText.js";
import { layers, metric, geography, legend } from "../site/assets/atlasGeo.js";
import { renderAtlas } from "../site/assets/atlas.js";

const get = (name) =>
  JSON.parse(readFileSync(new URL("../site/data/" + name + ".json", import.meta.url), "utf8"));
const index = get("atlas/index");
const { federal: ch, cantons } = index;
const ids = Object.keys(cantons);
const geo = get("canton_map");
const lakes = get("language_map");

test("atlas links preserve case, slash-bearing law numbers and selection", () => {
  const params = { list: "GL", q: "IV G/5/10", canton: "GL", layer: "coverage", lang: "fr" };
  assert.deepEqual(parseHash(buildHash("/map", params)), { route: "map", id: "", params });
  assert.equal(typeof renderAtlas, "function");
});

test("every layer has an accessible selection for every canton in each language", () => {
  for (const lang of ["en", "de", "fr", "it"]) {
    const s = atlasText(lang);
    for (const layer of layers) {
      for (const key of [layer, layer + "Help"]) assert.notEqual(s(key), key);
      const svg = geography({ geo, lakes, index, lang, s, layer, selected: "FR" });
      assert.equal(svg.match(/role="button"/g).length, 26);
      assert.equal(svg.match(/aria-pressed="true"/g).length, 1);
      for (const id of ids) assert.ok(svg.includes('id="atlas-shape-' + id + '"'));
      assert.doesNotMatch(svg + legend(layer, lang, s), /NaN|undefined/);
    }
  }
});

test("coverage denominators require independent indexes and count only matched live acts", () => {
  for (const code of ids) {
    const c = cantons[code];
    if (c.scope !== "index") {
      assert.equal(metric(c, "coverage"), null);
      assert.equal(c.listed == null, true);
    }
    if (c.parsed == null) {
      for (const layer of layers) assert.equal(metric(c, layer), null);
      continue;
    }
    const { acts, targets } = get("atlas/" + code);
    const count = (fn) => acts.filter(fn).length;
    const parsed = (r) => r.langs.length > 0;
    assert.equal(acts.length, new Set(acts.map((r) => r.number)).size);
    assert.equal(c.parsed, count(parsed));
    assert.equal(
      c.versions,
      acts.reduce((n, r) => n + r.langs.length, 0),
    );
    if (c.scope === "index") {
      assert.equal(
        c.listed,
        count((r) => r.status === "in_force"),
      );
      assert.equal(
        c.matched,
        count((r) => r.status === "in_force" && parsed(r)),
      );
      assert.equal(metric(c, "coverage"), (100 * c.matched) / c.listed);
    }
    assert.equal(
      c.official,
      c.scope === "unverified"
        ? null
        : count((r) => r.gaps?.some((g) => ["read_from_official", "official"].includes(g[3]))),
    );
    assert.equal(
      c.gaps,
      count((r) => r.gaps),
    );
    assert.equal(
      c.compared || 0,
      count((r) => r.compared),
    );
    assert.equal(
      c.refs ?? 0,
      count((r) => r.refs),
    );
    assert.equal(c.targets, Object.keys(targets).length);
    const ns = new Set(acts.filter(parsed).map((r) => r.number));
    for (const n of Object.values(targets)) assert.ok(ns.has(n));
    for (const r of acts.filter((a) => a.date)) assert.ok(r.excerpt.includes(r.date[0]));
  }
  // Neuchâtel is read from its official portal (gaps are official); its portal publishes no status index,
  // so its status and denominator come from LexFind. Schwyz is read from LexFind's copies of its PDFs:
  // its gaps are not official.
  assert.equal(cantons.NE.scope, "index");
  assert.equal(metric(cantons.NE, "gaps"), cantons.NE.official);
  assert.equal(cantons.SZ.source, "lexfind-pdf");
  assert.equal(cantons.SZ.official, 0);
  assert.ok(metric(cantons.SZ, "coverage") > 50);
  // 19 LexWork indexes, Ticino's official index with its archived copies, the official pages of
  // Zurich and Jura, and LexFind for Neuchâtel and Schwyz
  assert.equal(ids.filter((k) => cantons[k].scope === "index").length, 24);
});

test("federal flags only describe the matching class and skipped acts never count as parsed", () => {
  const sr = new Set(get("search_index").rows.map((r) => r[1]));
  const flagged = (k) => new Set(Object.keys(ch.flags).filter((n) => ch.flags[n].includes(k)));
  const numbering = get("fedcons");
  assert.deepEqual(
    flagged("numbering"),
    new Set(
      numbering.findings.filter((r) => numbering.classes[r.cls].published_as === "findings").map((r) => r.sr),
    ),
  );
  assert.equal(sr.size, ch.parsed);
  assert.equal(flagged("published").size, ch.published);
  assert.equal(flagged("skipped").size + sr.size, ch.listed);
  for (const n of flagged("skipped")) {
    assert.equal(sr.has(n), false);
    assert.match(ch.skippedUrls[n], /^https:\/\/www\.fedlex\.admin\.ch\//);
  }
  for (const n of flagged("published")) assert.ok(sr.has(n));
  const reviewRows = get("federal-review").filter((r) => r.assessment === "discrepancy");
  const leads = new Set(reviewRows.flatMap((r) => r.versions.map((v) => v.id)));
  for (const n of flagged("review")) {
    assert.ok(sr.has(n));
    for (const id of ch.reviewIds[n]) assert.ok(leads.has(id));
  }
  assert.equal(ch.review, new Set(reviewRows.map((r) => [r.sr, r.eid].join(":"))).size);
});
