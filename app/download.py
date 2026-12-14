"""Download the NIST SP 800-53 Rev 5 catalog (OSCAL JSON) into data/.

Run: python3 -m app.download [--force]
"""

import argparse
import sys
import urllib.request
from pathlib import Path

URL = (
    "https://raw.githubusercontent.com/usnistgov/oscal-content/main/"
    "nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json"
)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CATALOG_PATH = DATA_DIR / "NIST_SP-800-53_rev5_catalog.json"


def download(force: bool = False) -> Path:
    if CATALOG_PATH.exists() and not force:
        print(f"Already downloaded: {CATALOG_PATH} (use --force to download again)")
        return CATALOG_PATH

    DATA_DIR.mkdir(exist_ok=True)
    print(f"Downloading {URL}")
    # Write to a temporary file first, then rename: an interrupted download
    # never leaves a half-written file that a later run would skip as "done".
    tmp_path = CATALOG_PATH.with_suffix(".json.part")
    with urllib.request.urlopen(URL, timeout=60) as response:
        tmp_path.write_bytes(response.read())
    tmp_path.replace(CATALOG_PATH)

    size_mb = CATALOG_PATH.stat().st_size / 1_000_000
    print(f"Saved {CATALOG_PATH} ({size_mb:.1f} MB)")
    return CATALOG_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="download even if the file exists")
    args = parser.parse_args()
    download(force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
