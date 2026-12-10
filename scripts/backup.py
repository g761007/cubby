#!/usr/bin/env python3
"""Mirror pages into a private git repository, or copy them back.

Usage:
  CUBBY_BACKUP_DIR=<dir> scripts/backup.py backup [--force]
  CUBBY_BACKUP_DIR=<dir> scripts/backup.py restore [--force]

CUBBY_BACKUP_DIR is the top of a git checkout outside cubby. `backup` mirrors
public/p/ into <dir>/p/ (hidden pages included), copies .hidden, writes a
manifest (pages.tsv) with each page's date added, commits, and pushes only when
GitHub says the repository is private. `restore` copies pages back into
public/p/, sets their date added from the manifest, and adds the backup's
hidden ids for those pages to the local .hidden.

Folder names are the secret URLs, so this script prints counts, never ids.
"""
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pages_dir = root / "public" / "p"
trash_dir = root / ".trash"
hidden_file = root / ".hidden"
PAGE_ID = re.compile(r"[0-9a-f]{32}")
ANY_ID = re.compile(r"[0-9a-f]{32}", re.I)
TITLE = re.compile(r"<title>(.*?)</title>", re.I | re.S)
# Names that git treats specially. A page holding one would be backed up wrongly
# (an embedded repository, or files the backup repo silently ignores).
GIT_NAMES = {".git", ".gitmodules", ".gitignore", ".gitattributes", ".github"}
EXCLUDES = ["--exclude", ".DS_Store", "--exclude", "._*"]
GITHUB_URL = re.compile(
    r"^(?:(?:https?|ssh|git)://(?:[^@/]+@)?github\.com(?::\d+)?/|(?:[^@/:]+@)?github\.com:)"
    r"([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$",
    re.I,
)


def fail(message, code=1):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(code)


def redact(text):
    return ANY_ID.sub("<id>", text)


def run(args, check=True):
    """Run a command, print its output with page ids redacted, and return it."""
    try:
        proc = subprocess.run(args, capture_output=True, text=True)
    except OSError as err:
        fail(f"{args[0]}: {err.strerror}")
    for stream in (proc.stdout, proc.stderr):
        if stream.strip() and (proc.returncode != 0 or stream is proc.stderr):
            print(redact(stream.rstrip()), file=sys.stderr)
    if check and proc.returncode != 0:
        fail(f"'{' '.join(redact(a) for a in args[:4])} ...' failed (exit {proc.returncode})")
    return proc


def git(repo, *args):
    """Return git's stdout, or None when git fails."""
    try:
        proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    except OSError:
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def inside(path, parent):
    return os.path.commonpath([str(path), str(parent)]) == str(parent)


def normalize_url(url):
    """Reduce a remote URL to host/path (or a real local path) for comparison."""
    url = url.strip()
    match = re.match(r"^[a-z][a-z0-9+.-]*://(?:[^@/]+@)?([^/:]+)(?::\d+)?(/.*)?$", url, re.I)
    if match:
        if url.lower().startswith("file://"):
            return os.path.realpath(match.group(2) or "/")
        host, path = match.group(1), match.group(2) or ""
    else:
        match = re.match(r"^(?:[^@/:]+@)?([^/:]+):(.*)$", url)
        if not match or os.path.exists(url):
            return os.path.realpath(url)
        host, path = match.group(1), "/" + match.group(2).lstrip("/")
    path = path.rstrip("/")
    if path.endswith(".git"):
        path = path[:-4]
    return f"{host}{path}".lower()


def remote_urls(repo):
    urls = set()
    for remote in (git(repo, "remote") or "").split():
        for flag in ([], ["--push"]):
            urls.update((git(repo, "remote", "get-url", "--all", *flag, remote) or "").splitlines())
    return {u for u in urls if u.strip()}


def backup_dir():
    """Return the backup checkout, or stop when it isn't a safe place to write."""
    value = os.environ.get("CUBBY_BACKUP_DIR", "").strip()
    if not value:
        fail("set CUBBY_BACKUP_DIR in .env.local to a git checkout outside cubby", 2)
    if shutil.which("git") is None:
        fail("git is required")
    path = Path(os.path.expanduser(value))
    if not path.is_absolute():
        path = root / path
    if not path.is_dir():
        fail("CUBBY_BACKUP_DIR is not a folder")
    path = Path(os.path.realpath(path))
    real_root = Path(os.path.realpath(root))
    if inside(path, real_root) or inside(real_root, path):
        fail("CUBBY_BACKUP_DIR must be outside the cubby folder, and must not contain it")
    top = git(path, "rev-parse", "--show-toplevel")
    if top is None or os.path.realpath(top) != str(path):
        fail("CUBBY_BACKUP_DIR must be the top folder of a git checkout (run git init there, or clone your backup repo)")
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir") \
        or git(path, "rev-parse", "--git-common-dir")
    own = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir") \
        or git(root, "rev-parse", "--git-common-dir")
    if common and own and os.path.realpath(path / common) == os.path.realpath(root / own):
        fail("CUBBY_BACKUP_DIR is a checkout of the cubby repository itself; use a separate repository")
    own_urls = {normalize_url(u) for u in remote_urls(root)}
    if own_urls & {normalize_url(u) for u in remote_urls(path)}:
        fail("CUBBY_BACKUP_DIR has a remote that is also a remote of cubby; cubby is public, so use a separate private repository")
    for name in ("p", "pages.tsv", ".hidden"):
        if (path / name).is_symlink():
            fail(f"CUBBY_BACKUP_DIR/{name} is a symlink; nothing changed")
    return path


def refuse_unsafe(folder, what):
    """Stop on symlinks and git metadata, which a plain copy would mishandle."""
    if not folder.exists() and not folder.is_symlink():
        return
    if folder.is_symlink():
        fail(f"{what} is a symlink; nothing changed")
    links = gitnames = 0
    for current, dirs, files in os.walk(folder):
        for name in dirs + files:
            if os.path.islink(os.path.join(current, name)):
                links += 1
            elif name.lower() in GIT_NAMES:
                gitnames += 1
        dirs[:] = [d for d in dirs if d.lower() not in GIT_NAMES and not os.path.islink(os.path.join(current, d))]
    if links:
        fail(f"{what} holds {links} symlink(s); replace them with real files or folders. Nothing changed.")
    if gitnames:
        fail(f"{what} holds {gitnames} .git* file(s) or folder(s) (.git, .gitmodules, .gitignore, "
             ".gitattributes, .github); remove them. Nothing changed.")


def page_folders(folder):
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_dir() and PAGE_ID.fullmatch(p.name))


def title_of(page):
    index = page / "index.html"
    if not index.is_file():
        return ""
    match = TITLE.search(index.read_text(encoding="utf-8", errors="replace"))
    return " ".join(match.group(1).split()) if match else ""


def push_gate(repo):
    """Return None when origin is a private GitHub repo, else why not to push."""
    if "origin" not in (git(repo, "remote") or "").split():
        return "the backup repository has no remote named origin"
    urls = (git(repo, "remote", "get-url", "--push", "--all", "origin") or "").splitlines()
    if not urls:
        return "could not read the push URL of origin"
    for url in urls:
        match = GITHUB_URL.match(url.strip())
        if not match:
            return "origin is not a GitHub repository, so cubby cannot confirm it is private"
        # A full URL names the host, so GH_HOST can't send gh to a different one than git pushes to.
        repo_name = f"https://github.com/{match.group(1)}/{match.group(2)}"
        try:
            proc = subprocess.run(["gh", "repo", "view", repo_name, "--json", "visibility", "--jq", ".visibility"],
                                  capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return "the GitHub CLI (gh) is missing or did not answer, so cubby cannot confirm the repository is private"
        visibility = proc.stdout.strip().upper()
        if proc.returncode != 0 or not visibility:
            return "gh could not read the repository's visibility (signed out, no access, or no such repository)"
        if visibility != "PRIVATE":
            return f"GitHub says the repository is {visibility}, not PRIVATE"
    return None


def backup(force):
    path = backup_dir()
    if shutil.which("rsync") is None:
        fail("rsync is required")
    refuse_unsafe(pages_dir, "public/p/")
    local = page_folders(pages_dir)
    in_backup = page_folders(path / "p")
    if not local and in_backup:
        fail(f"public/p/ has no pages but the backup has {len(in_backup)}; a backup now would delete them all. "
             "Run make restore first. Nothing changed.")
    # Pages that are neither here nor in .trash/ were not removed with make remove,
    # e.g. on a fresh clone that only has a new page. Don't mirror that loss.
    local_names = {p.name for p in local}
    unexplained = [p for p in in_backup if p.name not in local_names and not (trash_dir / p.name).is_dir()]
    if not force and (len(unexplained) > 3 or 2 * len(unexplained) > len(in_backup)):
        fail(f"a backup now would delete {len(unexplained)} of the backup's {len(in_backup)} page(s), which are "
             "neither in public/p/ nor in .trash/. Run make restore first, or run make backup FORCE=1 "
             "if you really deleted them. Nothing changed.")
    if os.path.lexists(hidden_file):
        try:
            hidden = hidden_file.read_bytes()
        except OSError:
            fail(".hidden exists but cannot be read; nothing changed")
    else:
        hidden = None

    (path / "p").mkdir(exist_ok=True)
    if pages_dir.is_dir():
        run(["rsync", "-a", "--delete", "--delete-excluded", *EXCLUDES, f"{pages_dir}/", f"{path}/p/"])
    else:
        shutil.rmtree(path / "p")
        (path / "p").mkdir()
    # One-way mirror: no local .hidden means no hidden pages, so the backup drops its copy too.
    if hidden is None:
        if (path / ".hidden").exists():
            (path / ".hidden").unlink()
    else:
        (path / ".hidden").write_bytes(hidden)

    rows = ["id\tadded\ttitle"]
    for page in local:
        added = datetime.datetime.fromtimestamp(page.stat().st_mtime).astimezone().isoformat(timespec="seconds")
        rows.append(f"{page.name}\t{added}\t{title_of(page)}")
    (path / "pages.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    run(["git", "-C", str(path), "add", "-A"])
    # --force: a global gitignore must not silently leave page files out of the backup.
    run(["git", "-C", str(path), "add", "-A", "--force", "--", "p", "pages.tsv"])
    if hidden is not None:
        run(["git", "-C", str(path), "add", "--force", "--", ".hidden"])
    hidden_count = len({line.strip() for line in (hidden or b"").decode("utf-8", "replace").splitlines() if line.strip()})
    staged = subprocess.run(["git", "-C", str(path), "diff", "--cached", "--quiet"]).returncode
    if staged == 0:
        print(f"No changes since the last backup: {len(local)} page(s), {hidden_count} hidden.")
    else:
        message = f"backup {datetime.date.today().isoformat()}: {len(local)} pages"
        run(["git", "-C", str(path), "commit", "-q", "-m", message])
        print(f"Committed '{message}' ({hidden_count} hidden).")

    reason = push_gate(path)
    if reason:
        print(f"warning: not pushed: {reason}. The commit stays in the local backup checkout.", file=sys.stderr)
        print("To push, make origin a private GitHub repository and sign in with `gh auth login`,"
              " then run make backup again.", file=sys.stderr)
        sys.exit(1)
    run(["git", "-C", str(path), "push", "-q", "origin", "HEAD"])
    print("Pushed to the private GitHub repository.")


def read_manifest(path):
    """Return {id: mtime} from pages.tsv; rows that don't parse are ignored."""
    dates = {}
    manifest = path / "pages.tsv"
    if not manifest.is_file():
        return dates
    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 2 or not PAGE_ID.fullmatch(parts[0]):
            continue
        try:
            dates[parts[0]] = datetime.datetime.fromisoformat(parts[1]).timestamp()
        except ValueError:
            continue
    return dates


def read_hidden(file, what):
    """Return the lines of a .hidden file ([] when missing); stop on one deploy.sh would refuse."""
    if not os.path.lexists(file):
        return []
    try:
        lines = file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        fail(f"{what} exists but cannot be read; nothing changed")
    if any(line.strip() and not PAGE_ID.fullmatch(line.strip()) for line in lines):
        fail(f"{what} has a line that is not a 32-character lowercase page id; nothing changed")
    return lines


def write_hidden(lines):
    """Replace .hidden the way hide.py does: a private temp file, synced, then swapped in."""
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".hidden.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("".join(line + "\n" for line in lines))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, hidden_file)
    except BaseException:
        os.unlink(tmp)
        raise


def restore(force):
    path = backup_dir()
    if shutil.which("rsync") is None:
        fail("rsync is required")
    source = path / "p"
    refuse_unsafe(source, "the backup's p/ folder")
    pages = page_folders(source)
    if not pages:
        fail("the backup has no pages in p/; nothing changed")
    dates = read_manifest(path)
    refuse_unsafe(pages_dir, "public/p/")
    backup_hidden = {line.strip() for line in read_hidden(path / ".hidden", "the backup's .hidden") if line.strip()}
    had_local = os.path.lexists(hidden_file)
    local_lines = read_hidden(hidden_file, ".hidden")
    to_copy = [p for p in pages if force or not os.path.lexists(pages_dir / p.name)]

    # Mark pages hidden before copying them, so a failed copy never leaves a hidden page visible.
    # Local ids are never removed. With no local .hidden, every backup id is taken, as before.
    wanted = backup_hidden if not had_local else backup_hidden & {p.name for p in to_copy}
    local_ids = {line.strip() for line in local_lines if line.strip()}
    added = sorted(wanted - local_ids)
    if added:
        write_hidden(local_lines + added)

    pages_dir.mkdir(parents=True, exist_ok=True)
    counts = dict.fromkeys(("restored", "updated", "skipped"), 0)
    undated = 0
    for page in pages:
        dest = pages_dir / page.name
        if page not in to_copy:
            counts["skipped"] += 1
            continue
        existed = dest.exists()
        # Like make pull FORCE=1: overwrite files from the backup, keep local-only files.
        run(["rsync", "-a", *EXCLUDES, f"{page}/", f"{dest}/"])
        if page.name in dates:
            os.utime(dest, (dates[page.name], dates[page.name]))  # `make list` shows it as the date added
        else:
            undated += 1
        counts["updated" if existed else "restored"] += 1
    print(", ".join(f"{count} {result}" for result, count in counts.items())
          + (" (FORCE=1 overwrites existing pages)" if counts["skipped"] else ""))
    if undated:
        print(f"warning: {undated} page(s) have no date in pages.tsv; they keep the backup folder's date", file=sys.stderr)
    print(f"Added {len(added)} hidden id(s) from the backup to .hidden." if added
          else "No hidden ids to add to .hidden.")


def main():
    # Line-buffer both streams so warnings and progress stay in order when piped.
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    if len(sys.argv) in (2, 3) and sys.argv[1] in ("backup", "restore") and sys.argv[2:] in ([], ["--force"]):
        force = len(sys.argv) == 3
        try:
            backup(force) if sys.argv[1] == "backup" else restore(force)
        except KeyboardInterrupt:
            fail("interrupted", 130)
        except Exception as err:  # paths in the message name pages, so print it redacted, without a traceback
            fail(f"stopped by an unexpected {type(err).__name__}: {redact(str(err))}")
    else:
        sys.exit("usage: scripts/backup.py backup | restore [--force]")


if __name__ == "__main__":
    main()
