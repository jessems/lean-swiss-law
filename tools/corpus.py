"""The swiss-law-corpus package, imported from the git submodule at vendor/swiss-law-corpus.

    from corpus import swisslaw            # in a tool under tools/ (run with python3 -I tools/x.py)

swiss-law-corpus (https://github.com/jessems/swiss-law-corpus) is the standalone repository that
scrapes Swiss federal law (Fedlex) and cantonal law (LexFind), keeps every version and builds a git
history dated to each law's amendments. This project uses it for:

* the HTTP client for Fedlex and LexFind (`swisslaw.net`: one User-Agent, at most one request per
  second per host, robots.txt obeyed, sz.ch never contacted), used by tools/lexfind.py,
  tools/fedlex_meta.py and tools/fetch.py;
* LexFind record helpers (`swisslaw.lexfind.dmy`, `versions_of`);
* the versioned texts (`swisslaw.corpus.text(jurisdiction, number, lang, on=date)`), read from the
  corpus's `laws` branch: `git -C vendor/swiss-law-corpus fetch origin laws:laws`.

Checkout: `git submodule update --init vendor/swiss-law-corpus`.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "swiss-law-corpus"
if not (VENDOR / "swisslaw" / "__init__.py").exists():
    raise SystemExit("swiss-law-corpus is missing: run `git submodule update --init vendor/swiss-law-corpus`")
os.environ.setdefault("SWISSLAW_CACHE", str(ROOT / ".cache" / "corpus"))
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

import swisslaw  # noqa: E402
import swisslaw.corpus  # noqa: E402,F401
import swisslaw.lexfind  # noqa: E402,F401
import swisslaw.net  # noqa: E402,F401
