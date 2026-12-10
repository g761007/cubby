#!/usr/bin/env python3
"""Check public/ against cubby's noindex and privacy rules. Exits 1 on any error."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
public = root / "public"
pages_dir = public / "p"
errors, warnings = [], []


def rel(path):
    return path.relative_to(root).as_posix()


def redact(text):
    return re.sub(r"[0-9a-f]{32}", "<id>", text, flags=re.I)


def tokens(value):
    return {t.strip() for t in (value or "").lower().split(",") if t.strip()}


# _headers: the catch-all rule must send the three privacy headers.
headers_file = public / "_headers"
rules, current = {}, None
if headers_file.is_file():
    for line in headers_file.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            current = rules.setdefault(line.strip(), {})
        elif current is not None and ":" in line:
            name, value = line.split(":", 1)
            current[name.strip().lower()] = value.strip().lower()
else:
    errors.append("public/_headers is missing")
catch_all = rules.get("/*", {})
if not {"noindex", "nofollow", "noarchive"} <= tokens(catch_all.get("x-robots-tag")):
    errors.append("public/_headers: the /* rule must send X-Robots-Tag: noindex, nofollow, noarchive")
if catch_all.get("referrer-policy") != "no-referrer":
    errors.append("public/_headers: the /* rule must send Referrer-Policy: no-referrer")
if catch_all.get("x-content-type-options") != "nosniff":
    errors.append("public/_headers: the /* rule must send X-Content-Type-Options: nosniff")

# robots.txt must let crawlers in (to read noindex) and must not list URLs.
robots_txt = public / "robots.txt"
if robots_txt.is_file():
    text = robots_txt.read_text(encoding="utf-8")
    if re.search(r"(?im)^\s*disallow:\s*/\s*$", text):
        errors.append("public/robots.txt: 'Disallow: /' stops crawlers from seeing noindex")
    if re.search(r"(?im)^\s*sitemap:", text):
        errors.append("public/robots.txt: remove the Sitemap line")
else:
    warnings.append("public/robots.txt is missing")

if not (public / "404.html").is_file():
    errors.append("public/404.html is missing, so Pages would serve the root page for unknown paths")

for path in public.rglob("*"):
    if path.name == ".DS_Store" or path.name.startswith("._"):
        warnings.append(f"{rel(path)}: deploy.sh skips it, but a dashboard upload would publish it")

# Git metadata in public/ would be published by a dashboard upload. Symlinks are
# refused because Wrangler follows them and can upload files from outside public/.
GIT_NAMES = {".git", ".gitmodules", ".gitignore", ".gitattributes", ".github"}
if public.is_symlink():
    errors.append("public is a symlink; Wrangler would upload whatever it points to")
for current, dirs, files in os.walk(public):
    for name in sorted(dirs + files):
        path = Path(current) / name
        if path.is_symlink():
            errors.append(f"{rel(path)}: symlinks are not allowed in public/; Wrangler follows them"
                          " and can upload files from outside public/. Replace the link with a real copy"
                          " (e.g. cp -RL), or move the files in.")
        elif name.lower() in GIT_NAMES:
            errors.append(f"{rel(path)}: git metadata does not belong in public/; a dashboard upload would publish it")
    dirs[:] = [d for d in dirs if d.lower() not in GIT_NAMES and not (Path(current) / d).is_symlink()]

# Page folders: 32-char lowercase hex ids, each with an index.html.
ids = []
if pages_dir.is_dir():
    for entry in sorted(pages_dir.iterdir()):
        if not entry.is_dir():
            if entry.name != ".DS_Store":
                errors.append(f"{rel(entry)}: only page folders belong in public/p/")
            continue
        if not re.fullmatch(r"[0-9a-f]{32}", entry.name):
            errors.append(f"{rel(entry)}: folder name must be a 32-character lowercase hex id")
        if not (entry / "index.html").is_file():
            errors.append(f"{rel(entry)}: missing index.html")
        ids.append(entry.name)

# .hidden (outside public/) lists pages that deploy.sh leaves out of the upload.
# It holds page ids, so it must stay ignored by git.
hidden_file = root / ".hidden"
try:
    ignored = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", ".hidden"], capture_output=True).returncode
except OSError:  # git is not installed
    ignored = None
if ignored == 1:
    errors.append(".hidden is not ignored by git; restore the .hidden lines in .gitignore")
elif ignored != 0:
    warnings.append("could not ask git whether .hidden is ignored")
hidden = set()
if os.path.lexists(hidden_file):
    try:
        lines = hidden_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        lines = []
        errors.append(".hidden exists but cannot be read")
    for line in lines:
        value = line.strip()
        if not value:
            continue
        if re.fullmatch(r"[0-9a-f]{32}", value):
            hidden.add(value)
        else:
            errors.append(".hidden: a line is not a 32-character lowercase page id")
    present = len(hidden & set(ids))
    if present:
        warnings.append(
            f"{present} hidden page(s) are still in public/p/: deploy.sh leaves them out, "
            "but a dashboard upload of public/ would publish them"
        )

# Repository checks: page ids must never reach a tracked file, the ignore rules
# that keep pages out of git must hold, and the backup must live elsewhere.
def git(*args):
    """Return git's exit code and output, or None when git is not installed."""
    try:
        proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    except OSError:
        return None
    return proc.returncode, proc.stdout


trash_dir = root / ".trash"
trashed = {e.name for e in trash_dir.iterdir() if e.is_dir()} if trash_dir.is_dir() else set()
page_ids = sorted({i for i in set(ids) | trashed if re.fullmatch(r"[0-9a-f]{32}", i)} | hidden)
if page_ids:
    with tempfile.NamedTemporaryFile("w", prefix="cubby-ids.", encoding="utf-8") as id_list:
        id_list.write("".join(i + "\n" for i in page_ids))
        id_list.flush()
        tracked_hits = git("grep", "-l", "-F", "-f", id_list.name)
        # --untracked adds files git doesn't track yet but would commit (ignored files stay out).
        all_hits = git("grep", "-l", "--untracked", "-F", "-f", id_list.name)
    if any(r is None or r[0] not in (0, 1) for r in (tracked_hits, all_hits)):
        warnings.append("could not ask git whether files in the repository mention a page id")
    else:
        tracked_names = tracked_hits[1].splitlines()
        untracked_names = [n for n in all_hits[1].splitlines() if n not in tracked_names]
        if tracked_names:
            errors.append(f"{len(tracked_names)} tracked file(s) contain a page id: " + ", ".join(tracked_names)
                          + ". cubby is a public repository, so if such a file was ever pushed, treat the id as"
                          " leaked: run make remove ID=<id> and add the page again with make new, which gives it"
                          " a new id. Editing the file alone does not undo the leak.")
        if untracked_names:
            errors.append(f"{len(untracked_names)} untracked file(s) that git doesn't ignore contain a page id,"
                          " so a git add would commit it: " + ", ".join(untracked_names)
                          + ". Remove the id, or move the file out of the repository.")
for path in ("public/p/", ".trash/"):
    result = git("check-ignore", "-q", "--no-index", path + "cubby-check")
    tracked = git("ls-files", "--", path)
    if result is None or tracked is None or result[0] not in (0, 1):
        warnings.append(f"could not ask git whether {path} is ignored")
    elif result[0] == 1:
        errors.append(f"{path} is not ignored by git; restore its line in .gitignore")
    elif tracked[1].strip():
        errors.append(f"git tracks files in {path}; remove them with git rm -r --cached {path}")
if (root / ".gitmodules").exists():
    errors.append(".gitmodules exists; cubby does not use submodules, and one could point at a page backup")
backup_value = os.environ.get("CUBBY_BACKUP_DIR", "").strip()
if backup_value:
    backup_path = Path(os.path.expanduser(backup_value))
    backup_path = Path(os.path.realpath(backup_path if backup_path.is_absolute() else root / backup_path))
    real_root = Path(os.path.realpath(root))
    if backup_path == real_root or real_root in backup_path.parents or backup_path in real_root.parents:
        errors.append("CUBBY_BACKUP_DIR is inside the cubby folder or contains it; move the backup checkout"
                      " to a separate folder")


def meta_content(html, name):
    for tag in re.findall(r"<meta\b[^>]*>", html, re.I):
        if re.search(r"\bname\s*=\s*[\"']?%s[\"'\s>/]" % name, tag, re.I):
            content = re.search(r"\bcontent\s*=\s*[\"']([^\"']*)", tag, re.I)
            return content.group(1).lower() if content else ""
    return None


for page in sorted(public.rglob("*.html")):
    where = rel(page)
    try:
        raw = page.read_bytes()
    except OSError as err:
        errors.append(f"{redact(where)}: cannot be read ({err.strerror})")
        continue
    html = raw.decode("utf-8", errors="replace")
    if not re.match(r"\s*<!doctype html", html, re.I):
        errors.append(f"{where}: missing <!DOCTYPE html>")
    if not re.search(rb"<meta\b[^>]*charset", raw[:1024], re.I):
        errors.append(f"{where}: no charset meta in the first 1024 bytes")
    if "noindex" not in tokens(meta_content(html, "robots")):
        errors.append(f"{where}: robots meta must include noindex")
    if "noindex" not in tokens(meta_content(html, "googlebot")):
        errors.append(f"{where}: googlebot meta must include noindex")
    if meta_content(html, "referrer") != "no-referrer":
        errors.append(f"{where}: referrer meta must be no-referrer")

# Served files outside public/p/ must not point at pages.
for path in public.rglob("*"):
    if not path.is_file() or pages_dir in path.parents or path.name in ("_headers", "_redirects"):
        continue
    text = path.read_text(encoding="utf-8", errors="ignore")
    if "/p/" in text or any(page_id in text for page_id in ids):
        errors.append(f"{rel(path)}: a file outside public/p/ mentions a page path")

for message in warnings:
    print(f"warning: {message}")
for message in errors:
    print(f"error: {message}")
if errors:
    sys.exit(1)
print(f"ok: {len(ids)} page(s), public/ follows the rules")
