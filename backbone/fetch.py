"""Download the raw files into raw/ and write raw/SOURCES.json with a SHA-256 for each.

    python -m backbone.fetch             # the core build's files
    python -m backbone.fetch --workers   # also the 2024 ACS person file (about 600 MB) for backbone.workers

Files already in raw/ are kept; delete one to fetch it again. Network use is
limited to the URLs in backbone/sources.py. The Census BTOS and Economic Census
files are public. Nothing here sends any data about you.
"""
import argparse
import datetime
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from backbone.sources import SOURCES, WORKER_SOURCES

RAW = Path(__file__).resolve().parent.parent / "raw"
ALLOWED_HOSTS = {"www.onetcenter.org", "www.census.gov", "www2.census.gov"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https":
        raise ValueError(f"refusing non-https URL scheme {parts.scheme!r}")
    host = parts.hostname
    if host not in ALLOWED_HOSTS:
        raise ValueError(f"refusing to fetch from {host!r}")
    req = urllib.request.Request(url, headers={"User-Agent": "ai-for-x-backbone"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    # URL is https only and the host is on ALLOWED_HOSTS (checked above); file:// cannot reach here.
    # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    tmp.replace(dest)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", action="store_true", help="also fetch the ACS files for backbone.workers")
    args = ap.parse_args()
    RAW.mkdir(exist_ok=True)
    manifest_path = RAW / "SOURCES.json"
    old = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    out = {}
    # Worker files are listed once they are present, so a plain fetch never drops them from the manifest.
    optional = [s for s in WORKER_SOURCES if args.workers or (RAW / s["file"]).exists()]
    for s in SOURCES + optional:
        dest = RAW / s["file"]
        if dest.exists():
            print(f"have  {s['file']}")
            retrieved = old.get(s["name"], {}).get("retrieved") or "unknown (file was already present)"
        else:
            print(f"fetch {s['url']}")
            download(s["url"], dest)
            retrieved = datetime.date.today().isoformat()
        out[s["name"]] = {**s, "retrieved": retrieved, "sha256": sha256(dest),
                          "bytes": dest.stat().st_size}
    manifest_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(f"wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
