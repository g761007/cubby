#!/usr/bin/env python3
"""Hide pages from the next deploy, or re-open them.

Usage:
  scripts/hide.py hide [ID]     # without ID, pick visible pages from a menu
  scripts/hide.py unhide [ID]   # without ID, pick hidden pages from a menu

Hidden page ids are kept in .hidden at the repository root, one per line.
Git ignores the file and it sits outside public/, so it is never deployed.
Page folders stay in public/p/; scripts/deploy.sh leaves hidden ones out.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pages_dir = root / "public" / "p"
hidden_file = root / ".hidden"
PAGE_ID = re.compile(r"[0-9a-f]{32}")
TITLE = re.compile(r"<title>(.*?)</title>", re.I | re.S)


def read_lines():
    """Return the lines of .hidden; stop on a file that deploy.sh would refuse."""
    if not os.path.lexists(hidden_file):
        return []
    try:
        lines = hidden_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        sys.exit("error: .hidden exists but cannot be read; nothing changed")
    if any(line.strip() and not PAGE_ID.fullmatch(line.strip()) for line in lines):
        sys.exit("error: .hidden has a line that is not a 32-character lowercase page id; fix it first")
    return lines


def hidden_ids(lines):
    return {line.strip() for line in lines if line.strip()}


def write_lines(lines):
    # Write a private temp file next to .hidden, then swap it in.
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".hidden.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("".join(line + "\n" for line in lines))
            # Reach the disk before the swap: an empty .hidden would mean every page is visible.
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, hidden_file)
    except BaseException:
        os.unlink(tmp)
        raise


def page_info(page_id):
    folder = pages_dir / page_id
    title = ""
    index = folder / "index.html"
    if index.is_file():
        match = TITLE.search(index.read_text(encoding="utf-8", errors="replace"))
        title = " ".join(match.group(1).split()) if match else ""
    added = time.strftime("%Y-%m-%d", time.localtime(folder.stat().st_mtime))
    return added, title or "(no title)"


def pick(action, candidates, hidden):
    """Show a numbered menu and return the chosen ids, or [] to cancel."""
    rows = sorted((page_info(i) + (i,) for i in candidates), key=lambda r: (r[0], r[1]))
    for n, (added, title, page_id) in enumerate(rows, 1):
        status = "hidden" if page_id in hidden else "visible"
        print(f"{n:3}) {added}  {status:<8} {page_id[:6]}  {title}")
    try:
        answer = input(f"Pages to {action} (numbers separated by spaces or commas; empty cancels): ")
    except EOFError:
        answer = ""
    tokens = [t for t in re.split(r"[\s,]+", answer.strip()) if t]
    if not tokens:
        return []
    chosen = []
    for token in tokens:
        if not re.fullmatch(r"[0-9]+", token) or not 1 <= int(token) <= len(rows):
            sys.exit(f"error: '{token}' is not a number from 1 to {len(rows)}; nothing changed")
        page_id = rows[int(token) - 1][2]
        if page_id not in chosen:
            chosen.append(page_id)
    return chosen


def offer_deploy():
    if not sys.stdin.isatty():
        print("Next: make deploy")
        return
    try:
        answer = input("Deploy now? [y/N] ")
    except EOFError:
        answer = ""
    if answer.strip().lower() in ("y", "yes"):
        make = os.environ.get("CUBBY_MAKE") or "make"
        sys.exit(subprocess.call([make, "deploy"], cwd=root))
    print("Not deployed. Next: make deploy")


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in ("hide", "unhide"):
        sys.exit("usage: scripts/hide.py hide|unhide [ID]")
    action = sys.argv[1]
    lines = read_lines()
    hidden = hidden_ids(lines)

    if len(sys.argv) == 3:
        page_id = sys.argv[2]
        if not PAGE_ID.fullmatch(page_id):
            sys.exit(f"usage: make {action} [ID=<32-character page id>]")
        # A stale id (its page moved to .trash/ or deleted) can still be re-opened, to clear it.
        if not (pages_dir / page_id).is_dir() and not (action == "unhide" and page_id in hidden):
            sys.exit(f"error: public/p/{page_id} does not exist")
        if action == "hide" and page_id in hidden:
            print("That page is already hidden. Nothing changed.")
            return
        if action == "unhide" and page_id not in hidden:
            print("That page is not hidden. Nothing changed.")
            return
        chosen = [page_id]
    else:
        pages = sorted(p.name for p in pages_dir.glob("*") if p.is_dir() and PAGE_ID.fullmatch(p.name)) \
            if pages_dir.is_dir() else []
        candidates = [p for p in pages if (p in hidden) == (action == "unhide")]
        if not candidates:
            print("No hidden pages to re-open." if action == "unhide" else "No visible pages to hide.")
            return
        chosen = pick(action, candidates, hidden)
        if not chosen:
            print("Cancelled. Nothing changed.")
            return

    if action == "hide":
        lines += chosen
    else:
        lines = [line for line in lines if line.strip() not in chosen]
    write_lines(lines)
    verb = "Hid" if action == "hide" else "Re-opened"
    print(f"{verb} {len(chosen)} page(s). This takes effect on the next deploy.")
    if action == "unhide" and not all((pages_dir / i).is_dir() for i in chosen):
        print("Its folder is not in public/p/, so there is nothing to publish now."
              " If you restore it from .trash/, it goes online on the next deploy.")
    if action == "hide":
        print("Hiding is not revocation: older deployments keep serving these pages until you delete them"
              " (make deployments, then make delete-deployment).")
    offer_deploy()


if __name__ == "__main__":
    main()
