#!/usr/bin/env python3
"""Fill tools/README.template.md with numbers from results/counts.json and write README.md.

  python3 -I tools/render_readme.py [--counts PATH] [--template PATH] [--out PATH] [--snapshot-file PATH]

The only source of numbers on the page. A placeholder whose key is missing from counts.json fails
the run; so does a leftover placeholder after rendering, and a precision row marked `faults` whose
precision is under the threshold in docs/SPEC.md section 4.

Placeholders:
  {{a.b.c}}          a scalar at that path (integers get thousands separators; bools are lower case)
  {{> precision_table}}  the `precision` list of counts.json: class, n, real, artefact, legit,
                     cannot, pct, status. status `faults` or `unverified`.
  {{> findings}}     the `examples` list: act, class, where, detail, status (`verified` or
                     `unverified`).
counts.json also carries `snapshot`, which must equal the SNAPSHOT file.
"""
import argparse, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRECISION_THRESHOLD = 90.0   # docs/SPEC.md section 4: published as faults only at or above this
PARTIAL = re.compile(r"\{\{>\s*(\w+)\s*\}\}")
PLACEHOLDER = re.compile(r"\{\{([\w.]+)\}\}")
CLASS_LABEL = {"missing": "missing (eId absent in another language)", "repealed_live": "empty stub in one language, text in another",
               "tierb_figures": "Tier B: figures differ across languages", "tierb_refs_de": "Tier B: German plain-text reference to a missing or repealed provision (body)"}
STATUS_LABEL = {"faults": "faults", "unverified": "unverified candidates"}
EXAMPLE_LABEL = {"verified": "checked against the three XML files by the orchestrating model, not by a lawyer", "unverified": "unverified candidate"}


def fail(msg):
    sys.exit("render_readme: " + msg)


def get(c, path):
    v = c
    for part in path.split("."):
        if not isinstance(v, dict) or part not in v:
            fail(f"counts.json has no `{path}`")
        v = v[part]
    return v


def scalar(v, path):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, str):
        return v
    fail(f"`{path}` is a {type(v).__name__}, not a scalar; use a partial")


def pct(v):
    return f"{v:.1f} %" if isinstance(v, (int, float)) else str(v)


def precision_table(c):
    rows = get(c, "precision")
    if not rows:
        return "No precision has been measured yet."
    out = ["| Class | In class | Judged | Genuine | Parser artefact | Legitimate | Cannot tell | Precision | 95 % interval | Published as |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        for k in ("class", "n", "real", "artefact", "legit", "cannot", "pct", "status"):
            if k not in r:
                fail(f"precision entry {r.get('class', r)} has no `{k}`")
        if r["status"] not in STATUS_LABEL:
            fail(f"precision status `{r['status']}` is not one of {sorted(STATUS_LABEL)}")
        if r["status"] == "faults" and not (isinstance(r["pct"], (int, float)) and r["pct"] >= PRECISION_THRESHOLD):
            fail(f"class {r['class']} is marked faults at precision {r['pct']}, below {PRECISION_THRESHOLD}")
        ci = r.get("ci95")
        out.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            CLASS_LABEL.get(r["class"], r["class"]) + (" (round %d)" % r["round"] if r.get("round") else ""), scalar(r.get("population_now", r.get("population", "")), "precision.population"),
            scalar(r["n"], "precision.n"), scalar(r["real"], "precision.real"),
            scalar(r["artefact"], "precision.artefact"), scalar(r["legit"], "precision.legit"),
            scalar(r["cannot"], "precision.cannot"), pct(r["pct"]),
            ("%s–%s %%" % (ci[0], ci[1])) if ci else "", STATUS_LABEL[r["status"]]))
    return "\n".join(out)


def findings(c):
    rows = get(c, "examples")
    if not rows:
        return "No examples have been published yet."
    out = []
    for r in rows:
        for k in ("act", "class", "where", "detail", "status"):
            if k not in r:
                fail(f"example {r.get('where', r)} has no `{k}`")
        if r["status"] not in EXAMPLE_LABEL:
            fail(f"example status `{r['status']}` is not one of {sorted(EXAMPLE_LABEL)}")
        out.append(f"- **{r['act']}**, `{r['where']}` ({CLASS_LABEL.get(r['class'], r['class'])}): "
                   f"{r['detail']} *({EXAMPLE_LABEL[r['status']]})*")
    return "\n".join(out)


FEDCONS_LABEL = {
    "article_gap": "article numbers skip", "article_start": "article sequence does not start at 1",
    "article_order": "article order breaks", "article_suffix_gap": "inserted-article suffixes skip (28a, 28c)",
    "article_suffix_start": "inserted-article suffixes start late (28b without 28a)",
    "article_suffix_order": "inserted-article suffixes out of order", "paragraph_gap": "paragraph numbers skip",
    "paragraph_start": "paragraphs do not start at 1", "paragraph_order": "paragraph order breaks",
    "paragraph_suffix_gap": "paragraph suffixes skip", "paragraph_suffix_start": "paragraph suffixes start late",
    "paragraph_suffix_order": "paragraph suffixes out of order", "label_gap": "list letters or numbers skip",
    "label_start": "a list does not start at a / 1", "label_order": "list order breaks",
    "label_suffix_gap": "list suffixes skip", "label_suffix_start": "list suffixes start late",
    "label_suffix_order": "list suffixes out of order", "dup_article": "article designation twice",
    "dup_paragraph": "paragraph number twice in one article", "dup_label": "list label twice in one list",
    "dup_eid": "same eId on two elements (same context)",
    "dup_eid_restart": "same eId where numbering restarts (body and final provisions, annexes)",
    "dup_eid_generated": "generated eId repeated (lbl_tab, *_uN)"}
FEDCONS_APART = {"dup_eid_restart", "dup_eid_generated"}


def fedcons_table(c):
    f = c.get("fedcons")
    if not f:
        fail("results/fedcons/counts.json is missing")
    prec = f.get("precision", {})
    out = ["| Class | Body (de / fr / it) | Not in all three languages | of which already a `missing` difference "
           "| Other contexts (kept apart) | Judged | Real / artefact / legit / cannot / split | Precision | 95 % interval "
           "| Published as |", "|---|---:|---:|---:|---:|---:|---|---:|---:|---|"]
    for k in [x for x in FEDCONS_LABEL if x in f["classes"]]:
        v = f["classes"][k]
        if not v["total"]:
            continue
        p = prec.get(k)
        apart = k in FEDCONS_APART
        if p and p["published_as"] == "findings" and not (p["precision"] or 0) >= PRECISION_THRESHOLD:
            fail(f"fedcons class {k} is findings at {p['precision']}")
        bl = v["body_by_lang"]
        votes = p["votes"] if p else {}
        out.append("| {} (`{}`) | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            FEDCONS_LABEL.get(k, k), k,
            "–" if apart else "{} ({} / {} / {})".format(*(scalar(x, k) for x in (v["body"], bl["de"], bl["fr"], bl["it"]))),
            "–" if apart else scalar(v["cross"]["one"] + v["cross"]["two"], k),
            "–" if apart else scalar(v["cross"]["one_with_missing"], k),
            scalar(v["total"] if apart else v["total"] - v["body"], k),
            scalar(p["judged"], k) if p else "–",
            " / ".join(scalar(votes.get(x, 0), k) for x in ("real", "artefact", "legit", "cannot", "split")) if p else "–",
            pct(p["precision"]) if p else "–",
            f"{p['wilson_low']}–{p['wilson_high']} %" if p else "–",
            "kept apart" if apart else "no body finding (other contexts only)" if not v["body"] else
            ("findings" if p and p["published_as"] == "findings"
                                        else "unverified candidates" + ("" if p else " (not judged)"))))
    return "\n".join(out)


def fedcons_examples(c):
    rows = c.get("fedcons", {}).get("examples") or []
    if not rows:
        return "No examples have been published yet."
    return "\n".join(f"- **{r['act']}**, {r['where']} (`{r['class']}`, {r['lang']}): {r['detail']} "
                     f"*({EXAMPLE_LABEL[r['status']]})*" for r in rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--counts", default=os.path.join(ROOT, "results", "counts.json"))
    ap.add_argument("--template", default=os.path.join(ROOT, "tools", "README.template.md"))
    ap.add_argument("--out", default=os.path.join(ROOT, "README.md"))
    ap.add_argument("--snapshot-file", default=os.path.join(ROOT, "SNAPSHOT"))
    args = ap.parse_args()

    c = json.load(open(args.counts, encoding="utf-8"))
    snap = open(args.snapshot_file, encoding="utf-8").read().strip()
    if c.get("snapshot") != snap:
        fail(f"counts.json snapshot {c.get('snapshot')!r} differs from {args.snapshot_file} ({snap!r})")

    fc = os.path.join(os.path.dirname(args.counts), "fedcons", "counts.json")
    if os.path.exists(fc):              # federal numbering layer: {{fedcons.*}} and {{> fedcons_table}}
        c["fedcons"] = json.load(open(fc, encoding="utf-8"))
        if c["fedcons"].get("snapshot") != snap:
            fail("results/fedcons/counts.json snapshot differs from SNAPSHOT")

    partials = {"precision_table": lambda: precision_table(c), "findings": lambda: findings(c),
                "fedcons_table": lambda: fedcons_table(c), "fedcons_examples": lambda: fedcons_examples(c)}

    def fill_partial(m):
        name = m.group(1)
        if name not in partials:
            fail(f"unknown partial `{name}`")
        return partials[name]()

    text = PARTIAL.sub(fill_partial, open(args.template, encoding="utf-8").read())
    text = PLACEHOLDER.sub(lambda m: scalar(get(c, m.group(1)), m.group(1)), text)
    if "{{" in text:
        fail("a placeholder was left unfilled: " + text[text.index("{{"):text.index("{{") + 40])
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("<!-- Generated from tools/README.template.md by tools/render_readme.py. Edit the template. -->\n")
        f.write(text)
    print(f"{os.path.relpath(args.out, ROOT)} written from {os.path.relpath(args.counts, ROOT)}")


if __name__ == "__main__":
    main()
