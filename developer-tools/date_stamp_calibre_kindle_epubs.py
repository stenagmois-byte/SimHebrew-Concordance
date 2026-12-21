"""One-time date stamping for MotB Kindle EPUBs in the Calibre author folders.

Preview by default. Pass --apply to rename files in place.
"""
from __future__ import annotations

import argparse
import re
from datetime import datetime
from pathlib import Path

LIBRARY_ROOT = Path(r"C:\Users\Bob\Calibre Library\D. Robert MacDonald")
EXCLUDED_FOLDERS = {"Job-Samples", "Bible Music by Example"}
KINDLE_PATTERN = re.compile(r"^(?P<base>.+-MotB-Kindle)(?:-1\d{6})?\.epub$", re.IGNORECASE)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="perform the renames (default is preview)")
    parser.add_argument("--root", type=Path, default=LIBRARY_ROOT, help="Calibre author directory")
    parser.add_argument("--date", help="override file modified dates with YYMMDD (for example 261219)")
    args = parser.parse_args()

    if not args.root.is_dir():
        parser.error(f"Calibre author directory not found: {args.root}")
    if args.date and not re.fullmatch(r"\d{6}", args.date):
        parser.error("--date must be six digits in YYMMDD format")

    count = 0
    for volume_dir in sorted(args.root.iterdir()):
        if not volume_dir.is_dir() or volume_dir.name in EXCLUDED_FOLDERS:
            continue
        for source in sorted(volume_dir.glob("*.epub")):
            match = KINDLE_PATTERN.fullmatch(source.name)
            if not match:
                continue
            modified_date = args.date or datetime.fromtimestamp(source.stat().st_mtime).strftime("%y%m%d")
            stamp = f"1{modified_date}"
            target = source.with_name(f"{match.group('base')}-{stamp}.epub")
            if source == target:
                continue
            if target.exists():
                print(f"SKIP (target exists): {source} -> {target}")
                continue
            print(f"{'RENAME' if args.apply else 'PREVIEW'}: {source.name} -> {target.name}")
            if args.apply:
                source.rename(target)
            count += 1

    print(f"{'Renamed' if args.apply else 'Would rename'} {count} Kindle EPUB(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
