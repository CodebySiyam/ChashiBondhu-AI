"""Validate data/reference/ files and show curation progress.

Exit code 0 = valid, 1 = errors found. Run after every manual edit.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chashibondhu.reference.validate import read_reference, validate_all  # noqa: E402

REF_DIR = ROOT / "data" / "reference"
log = logging.getLogger("validate_reference")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    results = validate_all(REF_DIR)
    n_errors = 0
    for name, errors in results.items():
        path = REF_DIR / name
        if path.exists():
            df = read_reference(path)
            if "status" in df.columns:
                counts = df["status"].value_counts().to_dict()
                log.info("%-22s %s", name, counts)
        for err in errors:
            log.error(err)
        n_errors += len(errors)
    if n_errors:
        log.error("%d error(s) found", n_errors)
        return 1
    log.info("All reference files valid. Only 'verified' rows reach the engine.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
