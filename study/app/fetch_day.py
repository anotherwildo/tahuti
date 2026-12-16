"""Copy the Thelemic Day web app into the image (runs during `docker build`).

Reads the app's service worker to learn its file list, then downloads each
file into static/day/. If the site can't be reached, the build carries on
and the Today page says Thelemic Day wasn't included.
"""
import os
import re
import sys
import urllib.request
from pathlib import Path

URL = os.environ.get("THELEMIC_DAY_URL", "").rstrip("/") + "/"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "static/day")


def get(name: str) -> bytes:
    req = urllib.request.Request(URL + name, headers={"User-Agent": "tahuti-study-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main() -> int:
    if URL == "/":
        print("THELEMIC_DAY_URL not set; skipping Thelemic Day")
        return 0
    try:
        sw = get("sw.js").decode()
    except Exception as e:
        print(f"Thelemic Day not reachable ({e}); skipping")
        return 0
    names = re.findall(r"['\"]\.?/?([\w.\-/]+\.(?:html|js|css|png|svg|webmanifest|json))['\"]", sw)
    names = ["index.html", "sw.js"] + [n for n in names if n not in ("index.html", "sw.js")]
    OUT.mkdir(parents=True, exist_ok=True)
    got = 0
    for n in dict.fromkeys(names):
        try:
            data = sw.encode() if n == "sw.js" else get("" if n == "index.html" else n)
        except Exception as e:
            print(f"  could not fetch {n}: {e}")
            continue
        p = OUT / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        got += 1
    print(f"Thelemic Day: {got} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
