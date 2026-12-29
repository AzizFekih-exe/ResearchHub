"""Download the exact upstream snapshot, verifying every file."""

import hashlib
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/js05212/citeulike-a/91b603922d7f2d3db18071d4798bf78c9c5d1680/"
Path("data").mkdir(exist_ok=True)
for line in Path("checksums.txt").read_text().splitlines():
    digest, name = line.split()
    path = Path(name)
    raw = (
        path.read_bytes()
        if path.exists()
        else urllib.request.urlopen(BASE + path.name, timeout=90).read()
    )
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(
            f"Unexpected file contents in {name}. Check the source before replacing it."
        )
    if not path.exists():
        path.write_bytes(raw)
    print("Verified", name)
