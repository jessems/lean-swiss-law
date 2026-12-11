#!/usr/bin/env python3
"""Tests for tools/corroborate_cantons.py (docs/CANTONS_SPEC.md 4.2) and tools/romansh_report.py.

Run from the worktree root (standard library only, isolated interpreter):

    python3 -I tests/test_corroborate_cantons.py
    python3 -I -m unittest discover -s tests -p test_corroborate_cantons.py

Synthetic inputs only (plans, parsed JSON of the second reader, findings), built in memory or in a temporary directory:
every status and every reason of the module docstring, the version rules, the drift counts, the end-to-end CSV and JSON
outputs (columns, sort order, byte-identical reruns) and the Romansh report.
"""
import contextlib
import csv
import gzip
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cc = load("corroborate_cantons")
rr = load("romansh_report")

HOME_PREFIX = "/" + "Users" + "/"          # no output may carry an absolute user path
FINDING_COLUMNS = ["actid", "canton", "number", "src", "dst", "class", "eid", "kind", "des", "ctx", "id_kind", "act_class",
                   "version", "url_src", "url_dst", "group"]


# ---------------------------------------------------------------- builders

def primary_act(actid, versions, cls="html"):
    """versions: {lang: version_date or None}"""
    ct, num = actid.split("/", 1)
    return {"actid": actid, "canton": ct.upper(), "number": num, "slug": num, "class": cls,
            "langs": {l: {"version_date": v} for l, v in versions.items()}}


def second_act(actid, versions, cls="html"):
    ct, num = actid.split("/", 1)
    return {"actid": actid, "canton": ct.upper(), "number": num, "slug": num, "class": cls,
            "langs": {l: {"version": v} for l, v in versions.items()}}


def node(eid, live=True, rule="", ctx="body", id_kind="designation", kind="paragraph", des="1"):
    return {"eid": eid, "live": live, "rule": rule if not live else "", "ctx": ctx, "id_kind": id_kind, "kind": kind,
            "des": des, "parent": "", "order": 0, "text": "", "heading": "", "fn": [], "line": 1}


def finding(actid, src, dst, cls, eid, group="candidate", version="2026-01-01", act_class="html", ctx="body"):
    ct, num = actid.split("/", 1)
    return {"actid": actid, "canton": ct.upper(), "number": num, "src": src, "dst": dst, "class": cls, "eid": eid,
            "kind": "paragraph", "des": "1", "ctx": ctx, "id_kind": "designation", "act_class": act_class,
            "version": version, "url_src": "u1", "url_dst": "u2", "group": group}


class FakeReader:
    """{(actid, lang): {"version": v, "keys": {eid: live|None}}}; absent = no parsed file."""

    def __init__(self, docs):
        self.docs = docs

    def load(self, act, lang):
        return self.docs.get((act["actid"], lang))


def doc(version, **keys):
    return {"version": version, "keys": {k.replace("__", "/"): v for k, v in keys.items()}}


# ---------------------------------------------------------------- units

class LiveFlagTest(unittest.TestCase):
    def test_flags(self):
        self.assertIs(cc.live_flag({"live": True, "rule": ""}), True)
        self.assertIs(cc.live_flag({"live": False, "rule": "ellipsis"}), False)
        self.assertIs(cc.live_flag({"live": False, "rule": "repeal_word"}), False)
        self.assertIs(cc.live_flag({"live": False, "rule": "container_dead"}), False)
        self.assertIs(cc.live_flag({"live": False}), False)                      # an older file without `rule`
        self.assertIsNone(cc.live_flag({"live": False, "rule": "blank"}))        # weak rules: not determinable
        self.assertIsNone(cc.live_flag({"live": False, "rule": "blank_note"}))
        self.assertIsNone(cc.live_flag({"rule": ""}))
        self.assertIsNone(cc.live_flag({"live": None}))


class VersionTest(unittest.TestCase):
    def test_relation(self):
        r = cc.version_relation
        self.assertEqual(r("2026-01-01", "2026-01-01"), "equal")
        self.assertEqual(r("2026-12-07", "2026-10-27"), "primary_newer")
        self.assertEqual(r("2026-10-27", "2026-12-07"), "second_newer")
        self.assertEqual(r(None, "2026-01-01"), "unknown")
        self.assertEqual(r("2026-01-01", None), "unknown")
        self.assertEqual(r(None, None), "unknown")             # null never equals null
        self.assertEqual(r("", "2026-01-01"), "unknown")
        self.assertEqual(r("2026", "2027"), "unknown")         # not ISO dates and different
        self.assertEqual(r("2026", "2026"), "equal")

    def test_act_relation(self):
        a = cc.act_relation
        self.assertEqual(a(["equal", "equal"]), "equal")
        self.assertEqual(a(["equal", "primary_newer"]), "primary_newer")
        self.assertEqual(a(["second_newer", "second_newer"]), "second_newer")
        self.assertEqual(a(["primary_newer", "second_newer"]), "mixed")
        self.assertEqual(a(["equal", "unknown"]), "unknown")
        self.assertEqual(a([]), "unknown")

    def test_gate(self):
        g = cc.version_gate
        both = ("de", "fr")
        self.assertIsNone(g({"de": "2026-01-01", "fr": "2026-01-01"}, {"de": "2026-01-01", "fr": "2026-01-01"}, both))
        self.assertEqual(g({"de": "2026-01-01", "fr": "2026-01-01"}, {"de": "2025-01-01", "fr": "2025-01-01"}, both),
                         "arfa_newer")
        self.assertEqual(g({"de": "2026-01-01", "fr": "2026-01-01"}, {"de": "2026-01-01", "fr": "2025-01-01"}, both),
                         "arfa_newer")            # equal in one language, primary newer in the other
        self.assertEqual(g({"de": "2020-01-01", "fr": "2020-01-01"}, {"de": "2021-01-01", "fr": "2021-01-01"}, both),
                         "arfa_older")
        self.assertEqual(g({"de": "2022-01-01", "fr": "2020-01-01"}, {"de": "2021-01-01", "fr": "2021-01-01"}, both),
                         "version_differs")       # mixed direction
        self.assertEqual(g({"de": None, "fr": None}, {"de": "2021-01-01", "fr": "2021-01-01"}, both), "version_differs")
        self.assertEqual(g({"de": "2021-01-01", "fr": "2021-01-01"}, {"de": None, "fr": None}, both), "version_differs")


class JudgeKeysTest(unittest.TestCase):
    j = staticmethod(cc.judge_keys)

    def test_missing(self):
        self.assertEqual(self.j("missing", "a", {"a": True}, {}), ("corroborated", "ok"))
        self.assertEqual(self.j("missing", "a", {"a": False}, {"b": True}), ("corroborated", "ok"))
        self.assertEqual(self.j("missing", "a", {"a": True}, {"a": True}), ("contradicted", "ok"))
        self.assertEqual(self.j("missing", "a", {}, {"a": False}), ("contradicted", "ok"))     # dst has the key
        self.assertEqual(self.j("missing", "a", {}, {}), ("not_comparable", "key_absent_both"))
        self.assertEqual(self.j("missing", "a", {"b": True}, {"c": True}), ("not_comparable", "key_absent_both"))

    def test_repealed_live(self):
        self.assertEqual(self.j("repealed_live", "a", {"a": False}, {"a": True}), ("corroborated", "ok"))
        self.assertEqual(self.j("repealed_live", "a", {"a": True}, {"a": True}), ("contradicted", "ok"))
        self.assertEqual(self.j("repealed_live", "a", {"a": False}, {"a": False}), ("contradicted", "ok"))
        self.assertEqual(self.j("repealed_live", "a", {"a": True}, {"a": False}), ("contradicted", "ok"))
        self.assertEqual(self.j("repealed_live", "a", {}, {}), ("not_comparable", "key_absent_both"))
        self.assertEqual(self.j("repealed_live", "a", {"a": False}, {}), ("not_comparable", "key_absent_one"))
        self.assertEqual(self.j("repealed_live", "a", {}, {"a": True}), ("not_comparable", "key_absent_one"))
        self.assertEqual(self.j("repealed_live", "a", {"a": None}, {"a": True}), ("not_comparable", "live_unknown"))
        self.assertEqual(self.j("repealed_live", "a", {"a": False}, {"a": None}), ("not_comparable", "live_unknown"))
        self.assertEqual(self.j("repealed_live", "a", {"a": None}, {"a": None}), ("not_comparable", "live_unknown"))
        # the spec asks for both determinable to contradict: one unknown side never contradicts
        self.assertEqual(self.j("repealed_live", "a", {"a": True}, {"a": None}), ("not_comparable", "live_unknown"))

    def test_unknown_class(self):
        with self.assertRaises(ValueError):
            self.j("ctx_differs", "a", {}, {})


# ---------------------------------------------------------------- corroborate() on synthetic plans

class CorroborateTest(unittest.TestCase):
    V = "2026-01-01"

    def setUp(self):
        v = self.V
        self.pacts = cc.plan_index([
            primary_act("be/1", {"de": v, "fr": v}),
            primary_act("be/2", {"de": v, "fr": v}),                       # not in the second reader
            primary_act("be/3", {"de": v, "fr": v}),                       # second reader has only de
            primary_act("be/4", {"de": v, "fr": v}),                       # primary newer
            primary_act("be/5", {"de": "2020-01-01", "fr": "2020-01-01"}),  # primary older
            primary_act("be/6", {"de": None, "fr": None}, cls="pdf"),       # primary version null
            primary_act("be/7", {"de": "2022-01-01", "fr": "2020-01-01"}),  # mixed direction
            primary_act("be/8", {"de": v, "fr": v}),                       # plan lists fr, parsed file absent
            primary_act("gr/1", {"de": v, "it": v}),
            primary_act("gr/2", {"de": v, "it": v}),                       # second reader: class missing_language, de only
        ])
        self.sacts = cc.plan_index([
            second_act("be/1", {"de": v, "fr": v}),
            second_act("be/3", {"de": v}, cls="missing_language"),
            second_act("be/4", {"de": "2025-01-01", "fr": "2025-01-01"}),
            second_act("be/5", {"de": "2021-01-01", "fr": "2021-01-01"}),
            second_act("be/6", {"de": "2021-01-01", "fr": "2021-01-01"}, cls="pdf"),
            second_act("be/7", {"de": "2021-01-01", "fr": "2021-01-01"}),
            second_act("be/8", {"de": v, "fr": v}),
            second_act("gr/1", {"de": v, "it": v, "rm": v}),
            second_act("gr/2", {"de": v}, cls="missing_language"),
        ])
        same = lambda act, vers: {  # noqa: E731
            (act, l): doc(vers, art_1=True, art_1__para_1=True, art_2=True) for l in ("de", "fr", "it", "rm")}
        docs = {}
        docs.update(same("be/1", v))
        docs.update({("be/3", "de"): doc(v, art_1=True)})
        docs.update(same("be/4", "2025-01-01"))
        docs.update(same("be/5", "2021-01-01"))
        docs.update(same("be/6", "2021-01-01"))
        docs.update(same("be/7", "2021-01-01"))
        docs.update({("be/8", "de"): doc(v, art_1=True)})                 # no ("be/8", "fr")
        docs.update(same("gr/1", v))
        docs.update({("gr/2", "de"): doc(v, art_1=True)})
        self.docs = docs

    def run_rows(self, rows, docs=None):
        res, stale = cc.corroborate(rows, self.pacts, self.sacts, FakeReader(docs if docs is not None else self.docs))
        return [(r["actid"], r["src"], r["dst"], r["class"], r["eid"], s, why) for r, s, why in res], stale

    def one(self, row, docs=None):
        out, _ = self.run_rows([row], docs)
        return out[0][5:]

    def test_not_comparable_reasons(self):
        self.assertEqual(self.one(finding("be/2", "de", "fr", "missing", "art_1")), ("not_comparable", "act_missing"))
        self.assertEqual(self.one(finding("be/3", "de", "fr", "missing", "art_1")), ("not_comparable", "lang_missing"))
        self.assertEqual(self.one(finding("be/8", "de", "fr", "missing", "art_1")), ("not_comparable", "lang_missing"))
        self.assertEqual(self.one(finding("gr/2", "de", "it", "missing", "art_1")), ("not_comparable", "lang_missing"))
        self.assertEqual(self.one(finding("be/4", "de", "fr", "missing", "art_1")), ("not_comparable", "arfa_newer"))
        self.assertEqual(self.one(finding("be/5", "de", "fr", "missing", "art_1")), ("not_comparable", "arfa_older"))
        self.assertEqual(self.one(finding("be/6", "de", "fr", "missing", "art_1", act_class="pdf", version="")),
                         ("not_comparable", "version_differs"))
        self.assertEqual(self.one(finding("be/7", "de", "fr", "missing", "art_1")), ("not_comparable", "version_differs"))

    def test_key_reasons_and_statuses(self):
        # be/1: art_1, art_1/para_1, art_2 in both languages
        d = dict(self.docs)
        d[("be/1", "de")] = doc(self.V, art_1=True, art_1__para_1=False, art_2=True, art_3=None, art_4=False)
        d[("be/1", "fr")] = doc(self.V, art_1=True, art_1__para_1=True, art_2=False, art_3=True, art_4=False, art_5=True)
        rows = [
            finding("be/1", "de", "fr", "missing", "art_3"),                  # de has art_3, fr has it -> contradicted
            finding("be/1", "de", "fr", "missing", "art_9"),                  # neither -> key_absent_both
            finding("be/1", "de", "fr", "repealed_live", "art_1/para_1"),     # (False, True) -> corroborated
            finding("be/1", "de", "fr", "repealed_live", "art_2"),            # (True, False) -> contradicted
            finding("be/1", "de", "fr", "repealed_live", "art_3"),            # None in de -> live_unknown
            finding("be/1", "de", "fr", "repealed_live", "art_4"),            # (False, False) -> contradicted
            finding("be/1", "de", "fr", "repealed_live", "art_5"),            # only fr -> key_absent_one
            finding("be/1", "de", "fr", "repealed_live", "art_9"),            # neither -> key_absent_both
            finding("be/1", "de", "fr", "missing", "art_5"),                  # fr has it -> contradicted
        ]
        out, stale = self.run_rows(rows, d)
        got = {(r[3], r[4]): r[5:] for r in out}
        self.assertEqual(got[("missing", "art_3")], ("contradicted", "ok"))
        self.assertEqual(got[("missing", "art_9")], ("not_comparable", "key_absent_both"))
        self.assertEqual(got[("repealed_live", "art_1/para_1")], ("corroborated", "ok"))
        self.assertEqual(got[("repealed_live", "art_2")], ("contradicted", "ok"))
        self.assertEqual(got[("repealed_live", "art_3")], ("not_comparable", "live_unknown"))
        self.assertEqual(got[("repealed_live", "art_4")], ("contradicted", "ok"))
        self.assertEqual(got[("repealed_live", "art_5")], ("not_comparable", "key_absent_one"))
        self.assertEqual(got[("repealed_live", "art_9")], ("not_comparable", "key_absent_both"))
        self.assertEqual(got[("missing", "art_5")], ("contradicted", "ok"))
        self.assertEqual(stale, [])

    def test_missing_corroborated(self):
        d = dict(self.docs)
        d[("be/1", "de")] = doc(self.V, art_1=True, art_7=True)
        d[("be/1", "fr")] = doc(self.V, art_1=True)
        self.assertEqual(self.one(finding("be/1", "de", "fr", "missing", "art_7"), d), ("corroborated", "ok"))
        # the reverse pair of the same finding eid is judged on its own src/dst
        self.assertEqual(self.one(finding("be/1", "fr", "de", "missing", "art_7"), d), ("contradicted", "ok"))

    def test_gr_uses_its_pair_and_ignores_rm(self):
        d = dict(self.docs)
        d[("gr/1", "de")] = doc(self.V, art_1=True, art_8=True)
        d[("gr/1", "it")] = doc(self.V, art_1=True)
        d[("gr/1", "rm")] = doc(self.V, art_1=True, art_8=True)               # rm never decides a de-it finding
        self.assertEqual(self.one(finding("gr/1", "de", "it", "missing", "art_8"), d), ("corroborated", "ok"))

    def test_sorted_output_and_stale_versions(self):
        rows = [finding("be/1", "fr", "de", "missing", "art_2"),
                finding("be/1", "de", "fr", "repealed_live", "art_1"),
                finding("be/1", "de", "fr", "missing", "art_2"),
                finding("be/1", "de", "fr", "missing", "art_1"),
                finding("be/2", "de", "fr", "missing", "art_1", version="2019-01-01")]   # stale version column
        out, stale = self.run_rows(rows)
        self.assertEqual([(r[0], r[1], r[2], r[3], r[4]) for r in out], [
            ("be/1", "de", "fr", "missing", "art_1"), ("be/1", "de", "fr", "missing", "art_2"),
            ("be/1", "de", "fr", "repealed_live", "art_1"), ("be/1", "fr", "de", "missing", "art_2"),
            ("be/2", "de", "fr", "missing", "art_1")])
        self.assertEqual([r["actid"] for r in stale], ["be/2"])

    def test_unknown_class_raises(self):
        with self.assertRaises(ValueError):
            self.run_rows([finding("be/1", "de", "fr", "ctx_differs", "art_1")])

    def test_summary(self):
        d = dict(self.docs)
        d[("be/1", "de")] = doc(self.V, art_1=True, art_7=True)
        d[("be/1", "fr")] = doc(self.V, art_1=True)
        rows = [finding("be/1", "de", "fr", "missing", "art_7"),                       # corroborated, candidate
                finding("be/1", "de", "fr", "missing", "art_1", group="dup_conflict"),  # contradicted, other group
                finding("be/2", "de", "fr", "missing", "art_1")]                       # act_missing, candidate
        res, _ = cc.corroborate(rows, self.pacts, self.sacts, FakeReader(d))
        s = cc.summarize(res)
        self.assertEqual(s["candidate"]["BE"], {"total": 2, "corroborated": 1, "contradicted": 0, "not_comparable": 1,
                                                "reasons": {"act_missing": 1}})
        self.assertEqual(s["all"]["BE"], {"total": 3, "corroborated": 1, "contradicted": 1, "not_comparable": 1,
                                          "reasons": {"act_missing": 1}})
        buf = io.StringIO()
        cc.print_summary(s, res, out=buf)
        self.assertIn("== contradicted candidate findings", buf.getvalue())
        self.assertNotIn("be/1 de>fr missing art_1", buf.getvalue())                   # dup_conflict is not a candidate


# ---------------------------------------------------------------- version drift

class DriftTest(unittest.TestCase):
    def test_drift(self):
        v = "2026-12-07"
        pacts = cc.plan_index([
            primary_act("be/1", {"de": v, "fr": v}),
            primary_act("be/2", {"de": "2020-01-01", "fr": "2020-01-01"}),
            primary_act("be/3", {"de": v, "fr": "2020-01-01"}),                # mixed against second below
            primary_act("be/4", {"de": v, "fr": v}),                          # only in the primary (compared class)
            primary_act("be/5", {"de": v, "fr": v}, cls="not_in_force"),      # only in the primary, not in force
            primary_act("be/6", {"de": v, "fr": v}, cls="not_in_force"),      # second lists it as html
            primary_act("gr/1", {"de": None, "it": None}, cls="pdf"),
            primary_act("gr/2", {"de": v, "it": v}),
        ])
        sacts = cc.plan_index([
            second_act("be/1", {"de": "2026-10-27", "fr": "2026-10-27"}),     # primary newer
            second_act("be/2", {"de": "2021-01-01", "fr": "2021-01-01"}),     # second newer
            second_act("be/3", {"de": "2025-01-01", "fr": "2021-01-01"}),     # de: primary newer, fr: second newer -> mixed
            second_act("be/6", {"de": v, "fr": v}),
            second_act("be/9", {"de": v, "fr": v}),                          # only in the second reader
            second_act("gr/1", {"de": "2020-01-01", "it": "2020-01-01", "rm": "2020-01-01"}, cls="pdf"),
            second_act("gr/2", {"de": v, "it": v, "rm": v}, cls="missing_language"),
        ])
        rows = cc.drift_rows(pacts, sacts)
        self.assertEqual([r["actid"] for r in rows], ["be/1", "be/2", "be/3", "be/6", "gr/1", "gr/2"])
        rel = {r["actid"]: r["relation"] for r in rows}
        self.assertEqual(rel, {"be/1": "primary_newer", "be/2": "second_newer", "be/3": "mixed", "be/6": "equal",
                               "gr/1": "unknown", "gr/2": "equal"})
        gr1 = [r for r in rows if r["actid"] == "gr/1"][0]
        self.assertEqual((gr1["common_langs"], gr1["primary_version_de"], gr1["second_version_rm"], gr1["primary_version_fr"]),
                         ("de,it", "", "2020-01-01", ""))
        s = cc.drift_summary(pacts, sacts, rows)
        be = s["cantons"]["BE"]
        self.assertEqual((be["acts_in_both"], be["compared_in_both"]), (4, 3))
        self.assertEqual(be["relation_all"], {"equal": 1, "primary_newer": 1, "second_newer": 1, "mixed": 1, "unknown": 0})
        self.assertEqual(be["relation_compared"], {"equal": 0, "primary_newer": 1, "second_newer": 1, "mixed": 1, "unknown": 0})
        self.assertEqual((be["primary_newer_than_second_compared"], be["second_newer_than_primary_compared"]), (1, 1))
        self.assertEqual(be["relation_compared_by_class_primary_second"],
                         {"html|html": {"equal": 0, "primary_newer": 1, "second_newer": 1, "mixed": 1, "unknown": 0}})
        self.assertEqual((be["primary_only_compared"], be["second_only_compared"]), (1, 1))     # be/4 ; be/9
        self.assertEqual(be["second_compared_primary_other_class"], {"not_in_force": 1})
        self.assertEqual(be["class_crosstab_primary_second"], {"html|html": 3, "not_in_force|html": 1})
        gr = s["cantons"]["GR"]
        self.assertEqual(gr["primary_compared_second_other_class"], {"missing_language": 1})
        self.assertEqual(gr["relation_compared"]["unknown"], 1)
        self.assertEqual(s["total"]["acts_in_both"], 6)
        self.assertEqual(s["total"]["relation_all"]["primary_newer"], 1)


# ---------------------------------------------------------------- end to end

def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=0), encoding="utf-8")


def write_parsed(root, actid, lang, version, nodes, anomalies=None, url="https://example.invalid/x"):
    ct, num = actid.split("/", 1)
    write_json(root / ".cache" / "cantons" / "parsed" / ct / num / (lang + ".json"),
               {"actid": actid, "canton": ct.upper(), "number": num, "lang": lang, "version": version, "url": url,
                "nodes": nodes, "anomalies": anomalies or []})


class EndToEndTest(unittest.TestCase):
    def build(self, root):
        v = "2026-01-01"
        write_json(root / "data" / "cantons" / "primary_plan.json", {"source": {}, "acts": [
            primary_act("be/1", {"de": v, "fr": v}), primary_act("be/2", {"de": v, "fr": v}),
            primary_act("be/4", {"de": v, "fr": v}), primary_act("fr/9", {"de": None, "fr": None}, cls="pdf")]})
        write_json(root / "data" / "cantons" / "second_plan.json", {"source": {}, "acts": [
            second_act("be/1", {"de": v, "fr": v}), second_act("be/4", {"de": "2025-01-01", "fr": "2025-01-01"}),
            second_act("fr/9", {"de": "2020-01-01", "fr": "2020-01-01"}, cls="pdf"),
            second_act("gr/3", {"de": v, "it": v, "rm": v})]})
        write_parsed(root, "be/1", "de", v, [node("art_1"), node("art_2"), node("art_3", live=False, rule="ellipsis"),
                                             node("art_4", live=False, rule="blank")])
        write_parsed(root, "be/1", "fr", v, [node("art_1"), node("art_3"), node("art_4")])
        for lang in ("de", "fr"):
            write_parsed(root, "be/4", lang, "2025-01-01", [node("art_1")])
            write_parsed(root, "fr/9", lang, "2020-01-01", [node("art_1")])
        rows = [
            finding("fr/9", "de", "fr", "missing", "art_1", group="act_pdf", act_class="pdf", version=""),
            finding("be/4", "de", "fr", "missing", "art_1"),
            finding("be/1", "de", "fr", "repealed_live", "art_4", group="ctx_transitional_final", ctx="transitional_final"),
            finding("be/1", "de", "fr", "repealed_live", "art_3"),
            finding("be/1", "de", "fr", "missing", "art_2"),
            finding("be/2", "de", "fr", "missing", "art_1"),
        ]
        out = root / "results" / "cantons" / "findings.csv.gz"
        out.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(out, "wt", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FINDING_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    def read_csv(self, path):
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root)
            self.assertEqual(cc.main(["--root", tmp, "--quiet"]), 0)
            res = root / "results" / "cantons"
            rows = self.read_csv(res / "corroboration.csv")
            with open(res / "corroboration.csv", encoding="utf-8") as f:
                self.assertEqual(f.readline().rstrip("\n").split(","), FINDING_COLUMNS + ["second_status", "second_reason"])
            got = [(r["actid"], r["src"], r["dst"], r["class"], r["eid"], r["second_status"], r["second_reason"],
                    r["group"]) for r in rows]
            self.assertEqual(got, [
                ("be/1", "de", "fr", "missing", "art_2", "corroborated", "ok", "candidate"),
                ("be/1", "de", "fr", "repealed_live", "art_3", "corroborated", "ok", "candidate"),
                ("be/1", "de", "fr", "repealed_live", "art_4", "not_comparable", "live_unknown", "ctx_transitional_final"),
                ("be/2", "de", "fr", "missing", "art_1", "not_comparable", "act_missing", "candidate"),
                ("be/4", "de", "fr", "missing", "art_1", "not_comparable", "arfa_newer", "candidate"),
                ("fr/9", "de", "fr", "missing", "art_1", "not_comparable", "version_differs", "act_pdf")])
            # the findings columns are copied unchanged
            self.assertEqual(rows[0]["url_src"], "u1")
            drift = self.read_csv(res / "version_drift.csv")
            self.assertEqual([(r["actid"], r["relation"]) for r in drift],
                             [("be/1", "equal"), ("be/4", "primary_newer"), ("fr/9", "unknown")])
            summary = json.loads((res / "version_drift_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["cantons"]["BE"]["primary_newer_than_second_compared"], 1)
            self.assertEqual(summary["cantons"]["BE"]["primary_only_compared"], 1)       # be/2
            self.assertEqual(summary["cantons"]["GR"]["second_only_compared"], 1)        # gr/3 only in the second plan
            # no absolute user paths in any output
            for name in ("corroboration.csv", "version_drift.csv", "version_drift_summary.json"):
                self.assertNotIn(HOME_PREFIX, (res / name).read_text(encoding="utf-8"))

    def test_byte_identical_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root)
            names = ("corroboration.csv", "version_drift.csv", "version_drift_summary.json")
            cc.main(["--root", tmp, "--quiet"])
            first = [(root / "results" / "cantons" / n).read_bytes() for n in names]
            cc.main(["--root", tmp, "--quiet"])
            second = [(root / "results" / "cantons" / n).read_bytes() for n in names]
            self.assertEqual(first, second)

    def test_findings_option_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root)
            alt = root / "alt.csv.gz"
            (root / "results" / "cantons" / "findings.csv.gz").rename(alt)
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cc.main(["--root", tmp, "--quiet"]), 2)     # no findings file: exit 2, drift still written
            self.assertIn("no findings file", err.getvalue())
            self.assertTrue((root / "results" / "cantons" / "version_drift.csv").exists())
            self.assertFalse((root / "results" / "cantons" / "corroboration.csv").exists())
            self.assertEqual(cc.main(["--root", tmp, "--quiet", "--findings", str(alt)]), 0)
            self.assertTrue((root / "results" / "cantons" / "corroboration.csv").exists())

    def test_plain_csv_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root)
            plain = root / "plain.csv"
            with gzip.open(root / "results" / "cantons" / "findings.csv.gz", "rt", encoding="utf-8", newline="") as f:
                plain.write_text(f.read(), encoding="utf-8", newline="")
            self.assertEqual(cc.main(["--root", tmp, "--quiet", "--findings", str(plain)]), 0)


# ---------------------------------------------------------------- Romansh report

class RomanshTest(unittest.TestCase):
    V = "2013-01-01"

    def make(self, root):
        v = self.V
        plan = {"source": {}, "acts": [
            second_act("gr/1", {"de": v, "rm": v, "it": v}),                      # html with differences
            second_act("gr/2", {"de": v, "rm": v, "it": v}),                      # html, duplicate conflict
            second_act("gr/3", {"de": v, "rm": v, "it": v}, cls="pdf"),           # pdf: out of scope
            second_act("gr/4", {"de": v, "it": v}, cls="missing_language"),       # not html
            second_act("be/5", {"de": v, "fr": v}),                               # not GR
            second_act("gr/6", {"de": v, "rm": v, "it": v}),                      # html, identical
        ]}
        write_json(root / "plan.json", plan)
        base = [node("art_1"), node("art_2"), node("art_2/para_1", des="1"), node("art_3", ctx="transitional_final"),
                node("art_5", live=False, rule="ellipsis")]
        # gr/1: rm lacks art_2/para_1 (missing de>rm and it>rm); it has a stub (blank) where rm is live (it>rm);
        # de has a stub (ellipsis) where it and rm are live (de>rm, de>it); rm has a stub (container_dead) where de is live.
        de = [dict(n) for n in base] + [node("art_6"), node("art_8", live=False, rule="ellipsis")]
        it = [dict(n) for n in base] + [node("art_6"), node("art_7", live=False, rule="blank"), node("art_8")]
        rm = [n for n in (dict(n) for n in base) if n["eid"] != "art_2/para_1"] + [
            node("art_6", live=False, rule="container_dead"), node("art_7"), node("art_8"),
            node("art_9", id_kind="range")]
        for lang, nodes in (("de", de), ("it", it), ("rm", rm)):
            write_parsed(root, "gr/1", lang, v, nodes)
        # a de-it only difference must never show
        de_extra = de + [node("art_only_de_it")]
        it_extra = it + [node("art_only_de_it", live=False, rule="ellipsis")]
        write_parsed(root, "gr/1", "de", v, de_extra)
        write_parsed(root, "gr/1", "it", v, it_extra)
        write_parsed(root, "gr/1", "rm", v, rm + [node("art_only_de_it", live=False, rule="ellipsis")])
        # gr/2: same shape, but a duplicate eid conflict in rm
        dup = [{"type": "duplicate_eid", "eid": "art_1", "detail": "kind=article repeats kind=article; first kept; agrees=false"}]
        write_parsed(root, "gr/2", "de", v, [node("art_1"), node("art_2")])
        write_parsed(root, "gr/2", "it", v, [node("art_1"), node("art_2")])
        write_parsed(root, "gr/2", "rm", v, [node("art_1")], anomalies=dup)
        # gr/6: identical in all languages
        for lang in ("de", "it", "rm"):
            write_parsed(root, "gr/6", lang, v, [node("art_1"), node("art_2", live=False, rule="ellipsis")])
        return root / "plan.json", root / ".cache" / "cantons" / "parsed"

    def test_rows_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan, directory = self.make(root)
            rows, stats = rr.build(json.loads(plan.read_text(encoding="utf-8")), str(directory))
            self.assertEqual(stats["gr_html_acts_in_second_plan"], 3)       # gr/1, gr/2, gr/6
            self.assertEqual(stats["acts_considered"], 3)
            self.assertEqual(stats["acts_with_differences"], 2)
            self.assertTrue(all(r["label"] == rr.LABEL for r in rows))
            self.assertTrue(all(r["pair"] in ("de-rm", "rm-de", "rm-it", "it-rm") for r in rows))
            self.assertNotIn("art_only_de_it", {r["eid"] for r in rows if r["actid"] == "gr/1" and r["class"] == "missing"})
            key = {(r["actid"], r["pair"], r["class"], r["eid"]): r for r in rows}
            # missing: key in src, absent in dst
            self.assertIn(("gr/1", "de-rm", "missing", "art_2/para_1"), key)
            self.assertIn(("gr/1", "it-rm", "missing", "art_2/para_1"), key)
            self.assertNotIn(("gr/1", "rm-de", "missing", "art_2/para_1"), key)
            self.assertNotIn(("gr/1", "rm-it", "missing", "art_2/para_1"), key)
            # repealed_live: stub in src, live in dst
            r = key[("gr/1", "it-rm", "repealed_live", "art_7")]
            self.assertEqual((r["live_src"], r["live_dst"], r["rule_src"], r["rule_dst"], r["weak"], r["group"]),
                             ("false", "true", "blank", "", "true", "candidate"))
            r = key[("gr/1", "de-rm", "repealed_live", "art_8")]
            self.assertEqual((r["rule_src"], r["weak"]), ("ellipsis", "false"))
            r = key[("gr/1", "rm-it", "repealed_live", "art_6")]
            self.assertEqual((r["rule_src"], r["weak"]), ("container_dead", "false"))
            self.assertNotIn(("gr/1", "de-rm", "repealed_live", "art_5"), key)                # stub in all three: no difference
            # group: range keys and ctx
            r = key[("gr/1", "rm-de", "missing", "art_9")]
            self.assertEqual((r["id_kind_src"], r["group"]), ("range", "range_or_positional"))
            # duplicate conflict in one language of the act: every row of the act is dup_conflict
            r = key[("gr/2", "de-rm", "missing", "art_2")]
            self.assertEqual(r["group"], "dup_conflict")
            # act in all three languages without differences contributes nothing
            self.assertFalse([k for k in key if k[0] == "gr/6"])
            # sorted
            self.assertEqual(rows, sorted(rows, key=lambda x: (x["actid"], x["src"], x["dst"], x["class"], x["eid"])))
            s = rr.summarize(rows, stats)
            self.assertEqual(s["label"], rr.LABEL)
            self.assertEqual(s["rows"], len(rows))
            self.assertEqual(sum(s["by_class"].values()), len(rows))
            self.assertEqual(s["by_class_pair"]["missing"]["de-rm"], len([k for k in key if k[1:3] == ("de-rm", "missing")]))
            self.assertEqual(s["weak"]["rows_with_weak_rule"], len([r for r in rows if r["weak"] == "true"]))
            self.assertEqual(s["weak"]["by_class_pair"]["repealed_live"]["it-rm"], 1)
            self.assertEqual(s["repealed_live_by_rule_src"].get("blank"), 1)

    def test_main_writes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make(root)
            (root / "data" / "cantons").mkdir(parents=True)
            (root / "plan.json").rename(root / "data" / "cantons" / "second_plan.json")
            self.assertEqual(rr.main(["--root", tmp, "--quiet"]), 0)
            res = root / "results" / "cantons"
            with open(res / "romansh_single_rendering.csv", encoding="utf-8", newline="") as f:
                got = list(csv.DictReader(f))
            self.assertEqual(list(got[0].keys()), rr.COLUMNS)
            self.assertTrue(all(r["label"] == "single rendering (swisslaw-git), unverified candidates" for r in got))
            summary = json.loads((res / "romansh_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["rows"], len(got))
            first = (res / "romansh_single_rendering.csv").read_bytes()
            self.assertEqual(rr.main(["--root", tmp, "--quiet"]), 0)
            self.assertEqual(first, (res / "romansh_single_rendering.csv").read_bytes())
            # gzip variant is reproducible and decodes to the same text
            self.assertEqual(rr.main(["--root", tmp, "--quiet", "--gz"]), 0)
            gz = (res / "romansh_single_rendering.csv.gz").read_bytes()
            self.assertEqual(gzip.decompress(gz), first)
            self.assertEqual(rr.main(["--root", tmp, "--quiet", "--gz"]), 0)
            self.assertEqual(gz, (res / "romansh_single_rendering.csv.gz").read_bytes())
            for p in res.iterdir():
                data = p.read_bytes()
                if p.suffix == ".gz":
                    data = gzip.decompress(data)
                self.assertNotIn(HOME_PREFIX.encode(), data)


if __name__ == "__main__":
    unittest.main()
