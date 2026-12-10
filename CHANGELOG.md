# Changelog

All notable changes to cubby are recorded here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.4.0] - 2026-12-10

### Added

- `make backup` mirrors every page, hidden ones included, and `.hidden` into a separate git checkout set by `CUBBY_BACKUP_DIR`, writes a `pages.tsv` manifest with each page's date added and title, and commits with a message that holds no page id. It pushes only when `gh repo view https://github.com/<owner>/<repo>` confirms the GitHub repository is private; otherwise it keeps the local commit, warns and exits with an error. It refuses a backup folder that isn't the top of a git checkout, lies inside the cubby folder, is a checkout of cubby, or shares a remote with cubby. It also refuses symlinks and `.git*` names in `public/p/`, and an empty `public/p/` when the backup has pages. Unless `FORCE=1`, it also refuses to delete pages from the backup that are neither in `public/p/` nor in `.trash/` when there are more than 3 of them or they are more than half of the backup's pages. Without `CUBBY_BACKUP_DIR`, nothing changes.
- `make restore` copies pages from the backup into `public/p/` and sets each page's date added from the manifest. It skips pages that exist locally unless `FORCE=1`. For every page it restores or overwrites, it adds the page's id to the local `.hidden` when the backup has it hidden, never removes local ids, and prints only how many it added.

### Changed

- `make check` fails on symlinks anywhere under `public/`, and on `.git`, `.gitmodules`, `.gitignore`, `.gitattributes` or `.github` under `public/` in any letter case. It also fails when a tracked file, or an untracked file git doesn't ignore, contains a page id from `public/p/`, `.trash/` or `.hidden`, when git no longer ignores `public/p/` or `.trash/` or tracks files in them, when the repository has a `.gitmodules`, and when `CUBBY_BACKUP_DIR` is inside the cubby folder or contains it. An HTML file it can't read is reported as an error with its page id redacted.
- `make deploy` leaves `.git*` names out of the upload in any letter case, and reminds you to run `make backup` when `CUBBY_BACKUP_DIR` is set.

## [1.3.0] - 2026-12-10

### Added

- `make hide ID=<id>` leaves a page out of the next deploy, and `make unhide ID=<id>` re-opens it with the same URL. Without `ID`, both show a numbered menu of pages to pick from. When run in a terminal, they ask whether to deploy now; the default is no.
- Hidden page ids are kept in `.hidden` at the repository root, which git ignores. Page folders stay in `public/p/`.
- `make deploy` leaves hidden pages out of the upload and prints how many. It stops without deploying when `.hidden` can't be read or has a line that isn't a page id, and warns with the number of hidden ids that have no page folder.

### Changed

- `make list` shows whether each page is visible or hidden, or `unknown` with an error when `.hidden` can't be read.
- `make check` fails when `.hidden` can't be read, has a line that isn't a page id, or is no longer ignored by git. It warns, with their number, when hidden pages are in `public/p/`, because a dashboard upload would publish them.
- `make remove` keeps a hidden page's id in `.hidden`, so a page restored from `.trash/` stays hidden until `make unhide`. `make unhide ID=<id>` also clears an id whose folder is gone.

## [1.2.0] - 2026-10-30

### Added

- `make fix ID=<id>` adds the doctype and any missing meta tags to a page after you overwrite its files by hand, such as replacing `index.html` with a new version. Without `ID`, it goes through every page. Files that already have the tags are left unchanged.

### Changed

- The meta tag step of `make new` moved from `scripts/new-page.sh` to `scripts/add-meta.py`, which `make fix` also uses.

## [1.1.0] - 2026-10-27

### Added

- `make pull` downloads pages from the site back into `public/p/`: `ID=<id>` for one page, or `IDS=<file>` for every page listed in a file, such as saved `make list` output. It follows the relative links in each page's HTML and CSS, so files that nothing links to aren't downloaded.
- `make pull` skips pages that already exist locally. `FORCE=1` overwrites them with the version on the site, and keeps local files that the site didn't return.

### Changed

- `make remove` moves the page folder to `.trash/<id>/` instead of deleting it. Git ignores `.trash/` and deploys never include it. Restore a page with `mv .trash/<id> public/p/`.

## [1.0.0] - 2026-10-20

### Added

- Unlisted pages on Cloudflare Pages at `/p/<id>/`, where `<id>` is 128 random bits. Every path sends `noindex` and `no-referrer` headers, every HTML page carries matching meta tags, and the root and unknown paths show a plain 404.
- `make` targets to add, list, preview, check and deploy pages, remove a page, list and delete deployments, sign in to Cloudflare, and create the Pages project.
- README in English and Traditional Chinese.

[1.4.0]: https://github.com/g761007/cubby/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/g761007/cubby/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/g761007/cubby/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/g761007/cubby/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/g761007/cubby/releases/tag/v1.0.0
