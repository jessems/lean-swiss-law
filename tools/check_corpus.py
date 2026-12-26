#!/usr/bin/env python3
"""Guard: the swiss-law-corpus submodule is present and the tools use it (no network).

    python3 -I tools/check_corpus.py

Checks that vendor/swiss-law-corpus imports, that tools/lexfind.py, tools/fedlex_meta.py and
tools/fetch.py send their requests through its client (swisslaw.net), that the client keeps this
project's rules (the generic User-Agent, sz.ch on the deny list, only Fedlex and LexFind allowed), and
that the corpus's own offline tests pass.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus import VENDOR, swisslaw  # noqa: E402

import fedlex_meta  # noqa: E402
import fetch  # noqa: E402
import lexfind  # noqa: E402

net = swisslaw.net
errors = []
if net.UA != "lean-swiss-law research client (max 1 req/s)":
    errors.append(f"unexpected User-Agent {net.UA!r}")
for url in ("https://www.sz.ch/", "https://example.org/"):
    try:
        net._check_host(url)
        errors.append(f"client would contact {url}")
    except net.Blocked:
        pass
if lexfind.net is not net or lexfind.dmy is not swisslaw.lexfind.dmy:
    errors.append("tools/lexfind.py does not use swisslaw.net / swisslaw.lexfind")
if fedlex_meta.swisslaw is not swisslaw or fetch.swisslaw is not swisslaw:
    errors.append("tools/fedlex_meta.py or tools/fetch.py does not use the corpus client")
r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=VENDOR, capture_output=True, text=True)
if r.returncode != 0:
    errors.append("swiss-law-corpus tests failed:\n" + r.stderr[-2000:])
print(f"swiss-law-corpus {swisslaw.__version__} at {VENDOR.relative_to(VENDOR.parent.parent)}")
for e in errors:
    print("ERROR", e)
sys.exit(1 if errors else 0)
