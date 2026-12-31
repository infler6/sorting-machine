"""Generate the canonical and compatibility website pages from one source.

Run ``python tools/build_site.py`` after editing ``site/source.html``.
CI can use ``python tools/build_site.py --check`` without changing files.
"""
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site" / "source.html"
OUTPUTS = (ROOT / "index.html", ROOT / "indexupdatedsrmachine3.html")


def main() -> int:
    source = SOURCE.read_bytes()
    check = "--check" in sys.argv[1:]
    stale = [path for path in OUTPUTS if not path.exists() or path.read_bytes() != source]
    if check:
        if stale:
            print("Website pages differ from site/source.html: "
                  + ", ".join(path.name for path in stale), file=sys.stderr)
            return 1
        print("Both website pages match site/source.html")
        return 0
    for path in OUTPUTS:
        path.write_bytes(source)
    print("Generated index.html and indexupdatedsrmachine3.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
