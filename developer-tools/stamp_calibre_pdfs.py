"""Date-stamp production PDFs in the local Calibre library.

Preview changes by default. Pass --apply to run any needed margin fixer and
rename the PDFs. The publisher's iCloud library is deliberately not targeted.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

LIBRARY_ROOT = Path(r"C:\Users\Bob\Calibre Library\D. Robert MacDonald")
VOLUME_FOLDERS = (
    "Chronicles (123)",
    "Daniel_Ezra_Nehemiah (126)",
    "Deuteronomy (111)",
    "Exodus (121)",
    "Ezekiel (128)",
    "Genesis (124)",
    "Isaiah (119)",
    "Jeremiah (125)",
    "Job (112)",
    "Joshua_Judges (132)",
    "Kings (130)",
    "Leviticus (134)",
    "Numbers (133)",
    "Proverbs (127)",
    "Samuel (131)",
    "The Five Scrolls (116)",
    "The Psalms (117)",
    "The Twelve (122)",
)
DATE_SUFFIX = re.compile(r"-1\d{6}$")
KDP_SUFFIX = re.compile(r"_KDP(?:-1\d{6})?$", re.IGNORECASE)


def is_stamped(path: Path) -> bool:
    return bool(DATE_SUFFIX.search(path.stem))


def stamp_pdf(path: Path, modified_from: Path | None = None) -> Path:
    if is_stamped(path):
        return path
    date_source = modified_from if modified_from and modified_from.exists() else path
    stamp = datetime.fromtimestamp(date_source.stat().st_mtime).strftime("1%y%m%d")
    target = path.with_name(f"{path.stem}-{stamp}{path.suffix}")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="run margin fixers and rename files")
    parser.add_argument("--root", type=Path, default=LIBRARY_ROOT, help="local Calibre author directory")
    args = parser.parse_args()

    if not args.root.is_dir():
        parser.error(f"Calibre author directory not found: {args.root}")

    changes = 0
    for folder_name in VOLUME_FOLDERS:
        folder = args.root / folder_name
        if not folder.is_dir():
            print(f"SKIP (volume folder not found): {folder_name}")
            continue

        fixer = folder / "fix-margins.py"
        kdp_outputs = sorted(
            p for p in folder.glob("*_KDP*.pdf") if KDP_SUFFIX.search(p.stem)
        )
        plain_pdfs = sorted(
            p for p in folder.glob("*.pdf")
            if p.name.endswith(" - D. Robert MacDonald.pdf")
        )

        # A fixed-margin volume contributes one deliverable: its _KDP PDF.
        # Leave the original Calibre PDF unstamped to avoid a duplicate dated
        # deliverable for the same volume.
        if fixer.is_file() and plain_pdfs and not kdp_outputs:
            if args.apply:
                print(f"RUN: {folder_name}\\fix-margins.py")
                subprocess.run([sys.executable, fixer.name], cwd=folder, check=True)
                kdp_outputs = sorted(
                    p for p in folder.glob("*_KDP*.pdf") if KDP_SUFFIX.search(p.stem)
                )
            else:
                print(f"WOULD RUN: {folder_name}\\fix-margins.py")

        if fixer.is_file():
            candidates = kdp_outputs
            # In preview mode, describe the expected fixed output even though
            # it has not been created yet.
            if not args.apply and plain_pdfs and not kdp_outputs:
                print(f"THEN STAMP: generated _KDP PDF only; leave original unstamped")
                continue
        else:
            candidates = plain_pdfs
        for source in candidates:
            if is_stamped(source):
                continue
            # A fixed PDF gets the source Calibre PDF's date.
            date_source = next((p for p in plain_pdfs if p.exists()), None) if KDP_SUFFIX.search(source.stem) else None
            target = stamp_pdf(source, date_source)
            if target == source:
                continue
            if target.exists():
                print(f"SKIP (target exists): {source.name} -> {target.name}")
                continue
            print(f"{'RENAME' if args.apply else 'PREVIEW'}: {source.name} -> {target.name}")
            if args.apply:
                source.rename(target)
            changes += 1

    print(f"{'Changed' if args.apply else 'Would change'} {changes} PDF name(s).")
    if not args.apply:
        print("No files were changed. Add --apply to run the listed actions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
