#!/usr/bin/env python3
"""Fixture test for tools/generate_cantons.py (Python only; the kernel is exercised by tools/build_cantons.sh).

  python3 -I tests/test_generate_cantons.py

Runs the generator twice on the synthetic acts of tests/fixtures/cantons/ into temporary roots, requires
byte-identical output, and checks the findings, groups, not_compared reasons and the quarantine switch."""
import collections, csv, filecmp, gzip, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = os.path.join(ROOT, "tests", "fixtures", "cantons")


def run(out, *extra):
    cmd = [sys.executable, "-I", os.path.join(ROOT, "tools", "generate_cantons.py"), "--all", "--root", out,
           "--plan", os.path.join(FX, "primary_plan.json"), "--parsed", os.path.join(FX, "primary")] + list(extra)
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def rows(path, gz=False):
    with (gzip.open if gz else open)(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def same_tree(a, b):
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.diff_files:
        return False
    return all(same_tree(os.path.join(a, d), os.path.join(b, d)) for d in cmp.common_dirs)


def main():
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        run(t1)
        run(t2)
        assert same_tree(os.path.join(t1, "ChLaw"), os.path.join(t2, "ChLaw")), "ChLaw/ differs between two runs"
        assert same_tree(os.path.join(t1, "results"), os.path.join(t2, "results")), "results/ differs between two runs"
        res = os.path.join(t1, "results", "cantons")
        f = rows(os.path.join(res, "findings.csv.gz"), gz=True)
        g = collections.Counter((r["canton"], r["group"]) for r in f)
        assert g == collections.Counter({("BE", "dup_conflict"): 1, ("BE", "ctx_transitional_final"): 1,
                                         ("BE", "range_or_positional"): 6, ("BE", "candidate"): 4,
                                         ("GR", "ctx_preamble"): 1, ("GR", "ctx_annex"): 1, ("GR", "candidate"): 3,
                                         ("VS", "act_pdf"): 1}), g
        assert f == sorted(f, key=lambda r: (r["actid"], r["src"], r["dst"], r["class"], r["eid"]))
        assert {(r["actid"], r["src"], r["dst"], r["class"], r["eid"]) for r in f if r["actid"] == "be/1.1"} == {
            ("be/1.1", "de", "fr", "missing", "art_2"), ("be/1.1", "de", "fr", "missing", "art_t1-1"),
            ("be/1.1", "fr", "de", "missing", "art_4"), ("be/1.1", "fr", "de", "repealed_live", "art_3"),
            ("be/1.1", "fr", "de", "repealed_live", "art_1/para_2")}
        nc = {r["actid"]: r for r in rows(os.path.join(res, "not_compared.csv"))}
        assert set(nc) == {"be/7.1", "be/8.1", "fr/9.1", "vs/10.1"}, set(nc)
        assert nc["be/7.1"]["class"] == "version_mismatch" and "fr=2025-01-01" in nc["be/7.1"]["reason"]
        assert nc["be/8.1"]["class"] == "missing_language" and "fr" in nc["be/8.1"]["reason"]
        assert "not_parsed" in nc["fr/9.1"]["reason"] and "empty_tree_fr" in nc["vs/10.1"]["reason"]
        acts = {r["actid"]: r for r in rows(os.path.join(res, "acts.csv"))}
        assert acts["be/6.1"]["dup_conflict"] == "1" and acts["be/6.2"]["dup_conflict"] == "0"
        assert acts["gr/5.1"]["langs"] == "de+it" and acts["gr/5.1"]["status"] == "checked"
        c = open(os.path.join(t1, "ChLaw", "Cantons", "C", "A_gr_5_1.lean"), encoding="utf-8").read()
        assert 'crossL ["de", "it"] [D.A_gr_5_1.de, D.A_gr_5_1.it] = some' in c and c.count("theorem") == 1
        all_ = open(os.path.join(t1, "ChLaw", "Cantons", "All.lean"), encoding="utf-8").read()
        assert "import ChLaw.Cantons.C.A_be_1_1" in all_ and "import ChLaw.Cantons.Correct" in all_
        # quarantine: the listed act is not emitted, but stays in acts.csv
        q = os.path.join(t1, "q.json")
        json.dump({"be/1.1": {"module": "A_be_1_1", "first_error": "x"}}, open(q, "w"))
        run(t1, "--quarantine", q)
        assert not os.path.exists(os.path.join(t1, "ChLaw", "Cantons", "C", "A_be_1_1.lean"))
        assert {r["actid"]: r for r in rows(os.path.join(res, "acts.csv"))}["be/1.1"]["status"] == "quarantined"
    print("ok: tests/test_generate_cantons.py")


if __name__ == "__main__":
    main()
