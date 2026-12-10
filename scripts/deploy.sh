#!/usr/bin/env bash
# Deploy public/ to Cloudflare Pages with Wrangler.
#
# Usage:
#   CUBBY_PAGES_PROJECT=<project> scripts/deploy.sh
#
# Wrangler must be signed in first: run `npx wrangler login` once, or export
# CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
public="$root/public"
project="${CUBBY_PAGES_PROJECT:-}"

if [[ -z "$project" ]]; then
  echo "error: set CUBBY_PAGES_PROJECT to the Cloudflare Pages project name" >&2
  echo "  e.g. CUBBY_PAGES_PROJECT=<project> $0" >&2
  exit 2
fi
for cmd in npx git rsync; do
  command -v "$cmd" >/dev/null || { echo "error: $cmd is required" >&2; exit 1; }
done

# Refuse to publish a site that search engines may index, or that would serve
# the root page for every unknown path.
grep -Eqi '^[[:space:]]+X-Robots-Tag:.*noindex' "$public/_headers" 2>/dev/null \
  || { echo "error: public/_headers must send X-Robots-Tag: noindex" >&2; exit 1; }
[[ -f "$public/404.html" ]] || { echo "error: public/404.html is missing" >&2; exit 1; }

branch="$(git -C "$root" rev-parse --abbrev-ref HEAD)"
dirty=false
if [[ -n "$(git -C "$root" status --porcelain -- public)" ]]; then
  dirty=true
  echo "warning: public/ has uncommitted changes; deploying them anyway" >&2
fi
if [[ "$branch" != main ]]; then
  echo "note: deploying as branch '$branch'; unless it is the project's production branch, this is a preview" >&2
fi

# Pages hidden with `make hide` stay in public/p/ but are left out of the upload.
# Fail closed: an unreadable file, or a line that is not a page id, stops the
# deploy, so a damaged list never republishes hidden pages. No file means none.
hidden_file="$root/.hidden"
excludes=()
hidden_seen=" "
left_out=0
missing=0
in_trash=0
if [[ -e "$hidden_file" || -L "$hidden_file" ]]; then
  [[ -f "$hidden_file" && -r "$hidden_file" ]] || { echo "error: .hidden exists but cannot be read" >&2; exit 1; }
  while IFS= read -r line || [[ -n "$line" ]]; do
    id="${line#"${line%%[![:space:]]*}"}"   # trim leading whitespace
    id="${id%"${id##*[![:space:]]}"}"        # trim trailing whitespace
    [[ -z "$id" ]] && continue
    [[ "$id" =~ ^[0-9a-f]{32}$ ]] || { echo "error: .hidden: a line is not a 32-character lowercase page id; nothing deployed" >&2; exit 1; }
    [[ "$hidden_seen" == *" $id "* ]] && continue
    hidden_seen+="$id "
    # No trailing slash: "/p/<id>/" would match only a real directory, not a symlink.
    excludes+=(--exclude "/p/$id")
    if [[ -e "$public/p/$id" || -L "$public/p/$id" ]]; then
      left_out=$((left_out + 1))
    else
      missing=$((missing + 1))
      [[ -e "$root/.trash/$id" ]] && in_trash=$((in_trash + 1))
    fi
  done < "$hidden_file"
  if (( missing > 0 )); then
    echo "warning: $missing hidden id(s) have no folder in public/p/ ($in_trash of them are in .trash/); they stay hidden if restored" >&2
  fi
  echo "Leaving out $left_out hidden page(s)."
fi

# Upload a clean copy: Finder's .DS_Store files list file names, which are page ids.
# Git metadata never belongs on the site either (make check also refuses it), in
# any letter case: .GIT and .Gitignore are the same names on a macOS disk.
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
rsync -a --exclude '.DS_Store' --exclude '._*' \
  --exclude '.[Gg][Ii][Tt]' \
  --exclude '.[Gg][Ii][Tt][Mm][Oo][Dd][Uu][Ll][Ee][Ss]' \
  --exclude '.[Gg][Ii][Tt][Ii][Gg][Nn][Oo][Rr][Ee]' \
  --exclude '.[Gg][Ii][Tt][Aa][Tt][Tt][Rr][Ii][Bb][Uu][Tt][Ee][Ss]' \
  --exclude '.[Gg][Ii][Tt][Hh][Uu][Bb]' \
  ${excludes[@]+"${excludes[@]}"} "$public/" "$stage/"

cd "$root"
npx --yes wrangler@4 pages deploy "$stage" \
  --project-name "$project" \
  --branch "$branch" \
  --commit-hash "$(git rev-parse HEAD)" \
  --commit-message "$(git log -1 --format=%s)" \
  --commit-dirty="$dirty"

# Deploys never back up on their own; remind the owner when a backup is set up.
if [[ -n "${CUBBY_BACKUP_DIR:-}" ]]; then
  echo "Reminder: run make backup to save the pages to your backup repository."
fi
