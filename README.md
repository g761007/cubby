# cubby

English | [繁體中文](README.zh_TW.md)

Unlisted static pages on Cloudflare Pages, like a private gist for HTML. Anyone with the full URL can open a page. Nothing links to it, and search engines are told not to index it.

> This is obscurity, not access control. Anyone who has a URL can open it and forward it. Don't publish secrets here.

## How it works

- Each page lives at `/p/<id>/`. The `<id>` is 32 hex characters (128 bits) from a cryptographically secure random generator.
- `public/_headers` sends these headers on every path:
  - `X-Robots-Tag: noindex, nofollow, noarchive`
  - `Referrer-Policy: no-referrer`
  - `X-Content-Type-Options: nosniff`
- Every HTML page also carries `robots`, `googlebot` and `referrer` meta tags, in case the headers are missing.
- `robots.txt` allows crawling on purpose. A crawler has to fetch a page to see its `noindex`.
- The root page and `404.html` both show a plain "404 Not Found", so the site reveals nothing about its purpose.
- There is no sitemap and no list of pages on the site. `make list` shows them locally.

## Commands

Everything goes through `make`. Run `make` on its own to list the targets.

| Command | What it does |
|---|---|
| `make new SRC=page.html` | Add a page from an HTML file, or from a folder with `index.html` |
| `make fix ID=<id>` | Re-add the doctype and meta tags after you replace a page's files; without `ID`, every page |
| `make list` | List pages with the date added, status (`visible` or `hidden`), title and URL |
| `make hide ID=<id>` | Leave a page out of the next deploy; without `ID`, pick pages from a menu |
| `make unhide ID=<id>` | Re-open a hidden page on the next deploy; without `ID`, pick pages from a menu |
| `make preview` | Serve `public/` on localhost (`PORT=8000`) |
| `make check` | Check `public/` against the noindex and privacy rules |
| `make deploy` | Run `check`, then deploy `public/` to Cloudflare Pages |
| `make pull ID=<id>` | Download a page from the site into `public/p/`, or every page listed in a file with `IDS=<file>` |
| `make backup` | Mirror every page and `.hidden` into a private git repository at `CUBBY_BACKUP_DIR`, commit, and push |
| `make restore` | Copy pages from the backup into `public/p/`; `FORCE=1` overwrites existing pages |
| `make remove ID=<id>` | Move a page folder to `.trash/` |
| `make deployments` | List the project's deployments on Cloudflare |
| `make delete-deployment DEPLOYMENT=<id>` | Delete one deployment |
| `make login` | Sign Wrangler in to Cloudflare, once per machine |
| `make create-project` | Create the Pages project, once, with `main` as the production branch |

## Layout

```text
Makefile           the entry point
.env.example       settings template; copy it to .env.local
.trash/            pages moved out by `make remove`, ignored by git
.hidden            ids of pages hidden by `make hide`, one per line, ignored by git
public/            deploy root: everything in here is publicly reachable
  _headers
  robots.txt
  index.html       neutral "404 Not Found" placeholder
  404.html         returned for unknown paths
  p/<id>/          one folder per page, ignored by git
scripts/
  new-page.sh      used by `make new`
  add-meta.py      adds the doctype and meta tags, used by `make new` and `make fix`
  check.py         used by `make check`
  deploy.sh        used by `make deploy`
  pull.py          used by `make pull`
  backup.py        used by `make backup` and `make restore`
```

Never keep a list of page URLs, or notes about them, inside `public/`.

## Requirements

- macOS or Linux with `bash`, `make`, Python 3.7 or later (`python3`), `openssl` and `rsync`. On macOS, the Xcode Command Line Tools provide `make`.
- Node.js 22 or later, for Wrangler
- A Cloudflare Pages project that uses Direct Upload

## Installation

There is no build step. Clone the repository, make the scripts executable, and create your settings file:

```bash
chmod +x scripts/*.sh scripts/*.py
```

```bash
cp .env.example .env.local
```

Set `CUBBY_PAGES_PROJECT` in `.env.local`, then sign in to Cloudflare:

```bash
make login
```

If the Pages project doesn't exist yet, create it once:

```bash
make create-project
```

`public/p/` is in `.gitignore`, because the folder names under it are the secret URLs. Pages never go into cubby's git repository, so back them up elsewhere: `make backup` mirrors them into a separate private repository (see [Back up pages to a private git repo](#back-up-pages-to-a-private-git-repo)). As long as you still have their ids, `make pull` can also download them from the site again. See [Pull pages back](#pull-pages-back).

## Configuration

The Makefile reads `.env.local`, which git ignores. Start from `.env.example`. Write plain `KEY=value` lines, without quotes or `export`.

| Variable | Purpose |
|---|---|
| `CUBBY_PAGES_PROJECT`, or `PROJECT=` on the make command line | Cloudflare Pages project name. Required by `deploy`, `deployments`, `delete-deployment` and `create-project`. |
| `CUBBY_BASE_URL`, or `BASE_URL=` | Base URL that `make list` prints and `make pull` downloads from. Defaults to `https://<project>.pages.dev`. Set it if you use a custom domain, or if Cloudflare gave the project a different pages.dev subdomain. |
| `CUBBY_BACKUP_DIR` | Optional. Top folder of a git checkout outside the cubby folder, used by `make backup` and `make restore`. Unset, nothing is backed up. See [Back up pages to a private git repo](#back-up-pages-to-a-private-git-repo). |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | Optional. Authenticate Wrangler without `make login`, for example in CI. Export them in the shell; the Makefile doesn't pass `.env.local` values on to Wrangler. Never commit them. |

Values in `.env.local` override variables exported in the shell, and `PROJECT=` / `BASE_URL=` on the make command line override both. `make` shows the values in effect.

If the pages.dev subdomain is already taken, Cloudflare adds a suffix to it. Check the domain after `make create-project`.

The project name becomes `<name>.pages.dev` and appears in every shared URL, so pick a neutral name that doesn't describe the content.

## Add a page

```bash
make new SRC=path/to/page.html
```

- **A single HTML file** becomes `public/p/<id>/index.html`.
- **A folder** must contain `index.html`. All its files are copied into `public/p/<id>/`, except `.DS_Store`. Reference assets with relative paths, such as `style.css` or `img/logo.png`, not `/style.css`.
- **Meta tags:** a doctype and any missing `charset`, `robots`, `googlebot` and `referrer` meta tags are added to every HTML file that is copied. HTML fragments without `<html>` or `<head>` also work, such as a Claude artifact export. The browser builds those elements implicitly.
- **Warning:** if a page already has a `robots` meta tag without `noindex`, `make new` warns instead of rewriting it, and `make check` fails until you fix the tag by hand.

After adding a page, run `make deploy`. To find a page's URL later, run `make list`. It shows the page folder's modification time as the date added.

### Update a page

To change a page that is already deployed, overwrite its files in `public/p/<id>/`, such as `index.html`. Copying files in by hand skips the meta tag step of `make new`, so run:

```bash
make fix ID=<page id>
```

It adds the doctype and any missing meta tags to every HTML file in the page folder, and leaves files that already have them unchanged. Without `ID`, it goes through every page. Then run `make deploy`. The page keeps its id, URL and date added.

## Preview locally

```bash
make preview
```

The preview does not apply `_headers` or Cloudflare's routing rules. Use it only to check how pages look.

## Check

```bash
make check
```

`make deploy` runs this first and stops if anything fails. It checks that:

- the `/*` rule in `_headers` sends the three headers listed above
- `robots.txt` has no `Disallow: /` and no `Sitemap`
- `404.html` exists
- every folder in `public/p/` is a 32-character hex id with an `index.html`
- every HTML file has a doctype, a charset, and `noindex` / `no-referrer` meta tags
- no served file outside `public/p/` mentions a page path
- `.hidden`, if it exists, can be read and holds only page ids, and git still ignores it
- nothing under `public/` is a symlink, because Wrangler follows symlinks and can upload files from outside `public/`
- nothing under `public/` is named `.git`, `.gitmodules`, `.gitignore`, `.gitattributes` or `.github`, in any letter case, because a dashboard upload would publish it
- no tracked file, and no untracked file that git doesn't ignore, contains a page id from `public/p/`, `.trash/` or `.hidden` (it names the files, never the ids). cubby is a public repository: if a file with a page id was ever pushed, treat that id as leaked. Run `make remove ID=<id>` and add the page again with `make new`, which gives it a new id. Editing the file alone doesn't undo the leak.
- git still ignores `public/p/` and `.trash/`, and tracks no files in them
- there is no `.gitmodules` in the repository
- `CUBBY_BACKUP_DIR`, if set, is outside the cubby folder and doesn't contain it

If git isn't installed, the git checks become warnings.

It warns about `.DS_Store` files, which a dashboard upload would publish. It also warns, with their number, when hidden pages are in `public/p/`, because a dashboard upload would publish them too.

## Deploy

```bash
make deploy
```

After `make check` passes, `scripts/deploy.sh`:

- uploads a copy of `public/` without `.DS_Store` files and without the pages listed in `.hidden`
- tags the deployment with the current git branch and commit
- warns when the tracked files in `public/` have uncommitted changes
- leaves out `.git`, `.gitmodules`, `.gitignore`, `.gitattributes` and `.github`, in any letter case, although `make check` already refuses them
- reminds you to run `make backup` when `CUBBY_BACKUP_DIR` is set. A deploy never backs up on its own.

Deploying from `main` updates the live site, because `make create-project` sets `main` as the production branch. Any other branch creates a preview deployment. If you created the project in the dashboard instead, check its production branch there.

You can also upload the `public` folder in the dashboard: open the project in Workers & Pages and select **Create a new deployment**. Dashboard uploads don't filter out `.DS_Store` files or hidden pages, so run `make check` first.

Deploy to the same Pages project each time. A new project means a new domain, and every URL already shared stops working.

## Verify after deploying

The response should include `x-robots-tag: noindex, nofollow, noarchive` and `referrer-policy: no-referrer`:

```bash
curl -sI https://<project>.pages.dev/p/<id>/
```

Unknown paths should return 404:

```bash
curl -sI https://<project>.pages.dev/p/
```

## Hide and re-open pages

To take a page offline for now and keep its folder, hide it:

```bash
make hide ID=<page id>
```

To put it back online:

```bash
make unhide ID=<page id>
```

Without `ID`, both commands show a numbered menu with each page's date added, status, the first characters of its id, and title. Type the numbers of the pages you want, separated by spaces or commas. Press Enter without typing anything to cancel. `make hide` offers the visible pages, and `make unhide` the hidden ones.

- **Takes effect only after a deploy.** When you run them in a terminal, both commands ask `Deploy now? [y/N]`. The default is no. Otherwise, run `make deploy` yourself.
- **Where the state lives.** Hidden ids are kept in `.hidden` at the repository root, one per line. Git ignores it, and it sits outside `public/`, so it is never committed or deployed. Page folders stay in `public/p/`, and `make list` shows each page as `visible` or `hidden`. If `.hidden` exists but can't be read, `make list` shows `unknown` and exits with an error.
- **Deploy.** `make deploy` leaves hidden pages out of the upload and prints how many it left out. It warns, with their number, about ids in `.hidden` that have no folder in `public/p/`, and says how many of those are in `.trash/`. If `.hidden` can't be read, or has a line that isn't a 32-character lowercase page id, it stops without deploying, so a damaged list never republishes hidden pages.
- **Same URL.** Re-opening a page keeps its id, so its URL doesn't change.
- **Hiding is not revocation.** Each older deployment keeps its own `https://<hash>.<project>.pages.dev` URL and still serves a page you hid, until you delete that deployment. See [Remove a page](#remove-a-page). Hiding doesn't make a leaked link safe: anyone who had it may already have saved the page.
- **Dashboard uploads publish hidden pages**, because their folders are still in `public/p/`. `make check` warns about this. Deploy with `make deploy`.

## Remove a page

```bash
make remove ID=<page id>
```

This moves the page folder to `.trash/<id>/`, which git ignores and `make deploy` doesn't upload. Then run `make deploy`. If `.trash/<id>` already exists, `make remove` stops without changing anything.

If the page was hidden, its id stays in `.hidden`. A page you restore from `.trash/` is therefore still hidden, and goes back online only after `make unhide`. To drop the id from `.hidden` while the page is still in `.trash/`, run `make unhide ID=<page id>`; it works even though the folder is gone.

To bring the page back, move it back and deploy again:

```bash
mv .trash/<page id> public/p/
```

Nothing empties `.trash/` for you. Delete its folders yourself once you no longer need them.

Each Pages deployment keeps its own `https://<hash>.<project>.pages.dev` URL. A deleted page is still reachable through deployments made before you removed it. To take it down completely, find those deployments and delete them:

```bash
make deployments
```

```bash
make delete-deployment DEPLOYMENT=<deployment id>
```

Cloudflare doesn't let you delete the latest deployment of a branch.

## Pull pages back

`make pull` downloads pages from the site into `public/p/`, for example on a new machine or after you lose local files:

```bash
make pull ID=<page id>
```

```bash
make pull IDS=<file>
```

Cloudflare Pages has no way to list or download the files of a deployment, so you need the page ids. `IDS=` reads every page URL in the file, and every line that holds only an id, so the output of `make list` works as is. Save it after you add pages, and keep it somewhere private, outside `public/` and out of git.

- Files are found by starting at each page's `index.html` and following the relative links in its HTML and CSS: `src`, `href`, `srcset`, `poster`, `style`, `url()` and `@import`. Only files under the page's own `/p/<id>/` path are downloaded.
- Files that nothing links to, and files that only JavaScript loads, aren't downloaded.
- A page is written to `public/p/` only after all its files have downloaded, so a failed pull leaves nothing half done.
- Pages that already exist locally are skipped. Add `FORCE=1` to overwrite their files with the version on the site. Local files that the site didn't return are kept.
- `make list` shows the day you pulled a page as its date added. With `FORCE=1`, an existing page keeps its date.
- To pull from an older deployment, such as one that still serves a page you removed, add `BASE_URL=https://<hash>.<project>.pages.dev`.

## Back up pages to a private git repo

`make backup` keeps a copy of every page in a separate git repository, outside the cubby folder. `public/p/` stays the only copy you work in. The backup is a one-way mirror.

### Set up

1. On GitHub, create a **private** repository under your personal account, for example `cubby-backup`. Don't add collaborators. In its settings, turn off Actions and Pages.
2. Review the GitHub Apps, OAuth apps and tokens that have access to **all repositories** of your account. Each of them can read the backup, and with it every page URL.
3. Clone the repository outside the cubby folder, and set its path in `.env.local`:

   ```text
   CUBBY_BACKUP_DIR=/Users/you/cubby-backup
   ```

   Use a repository only for this. `make backup` commits everything in the backup checkout, not just the pages.

   `origin` must be a `git@github.com:<owner>/<repo>` or `https://github.com/<owner>/<repo>` URL. An ssh host alias such as `github-work:<owner>/<repo>` counts as a remote that isn't on GitHub, so the backup is never pushed.

4. Install the [GitHub CLI](https://cli.github.com/) and sign in with `gh auth login`. `make backup` uses it to confirm the repository is private before each push.

With `CUBBY_BACKUP_DIR` unset, nothing is backed up and nothing else changes.

### Back up

```bash
make backup
```

It refuses to run unless `CUBBY_BACKUP_DIR` is the top folder of a git checkout outside the cubby folder, isn't a checkout of cubby itself, and has no remote in common with cubby. Then it:

- mirrors `public/p/` into `p/` in the backup, deleting what you removed locally and leaving out `.DS_Store` and `._*` files. Every page is included, hidden ones too.
- copies `.hidden` into the backup, or deletes the backup's copy when you have no `.hidden`
- writes `pages.tsv`, a manifest with each page's id, date added (the folder time that `make list` shows) and title
- commits everything as `backup <date>: <n> pages`, or makes no commit when nothing changed
- pushes to `origin` only after `gh repo view https://github.com/<owner>/<repo>` says the GitHub repository is `PRIVATE`. In every other case, such as a public or internal repository, a remote that isn't on GitHub, no `origin`, or `gh` missing or signed out, it keeps the commit in the local checkout, prints a warning, and exits with an error.

It prints counts, never page ids. Run it after you add, change, hide or remove pages; `make deploy` reminds you.

It stops without changing anything when `public/p/` holds a symlink or a `.git*` file or folder, or when `public/p/` has no pages but the backup has some, which happens on a fresh clone before `make restore`.

It also stops when the backup would lose pages that are neither in `public/p/` nor in `.trash/`, if there are more than 3 of them or they are more than half of the backup's pages. That happens, for example, when you add a page on a fresh clone and back up before `make restore`. Run `make restore` first. If you really deleted those pages, run `make backup FORCE=1`. Pages you removed with `make remove` are in `.trash/`, so they never trigger this.

If a backup did delete pages by mistake, the repository's history still holds them. Find the last good commit, bring its files back into the backup checkout, and restore from it:

```bash
git -C "$CUBBY_BACKUP_DIR" log --oneline
git -C "$CUBBY_BACKUP_DIR" checkout <commit> -- .
make restore
make backup
```

Symlinks are refused rather than copied: `make check` refuses them in `public/` too, and a symlink in the backup would point at a file that isn't backed up.

### Restore

```bash
make restore
```

It copies pages from the backup into `public/p/`, for example on a new machine. Pages that already exist locally are skipped; add `FORCE=1` to overwrite their files with the backup's version. As with `make pull`, local files that the backup doesn't have are kept. Each restored page gets its date added back from `pages.tsv`. For every page it restores or overwrites, it adds the page's id to your `.hidden` when the backup has it hidden, so the page stays hidden on the next deploy. It never removes ids from your `.hidden`, and prints how many it added, never the ids. When you have no `.hidden`, it creates one with every id from the backup's copy. It refuses to run when `CUBBY_BACKUP_DIR` isn't valid, or when the backup holds a symlink or a `.git*` file or folder.

### What to know

- **The backup holds hidden pages**, and their ids in `.hidden`. Anyone who can read the repository can open every page.
- **Removing or hiding a page doesn't erase it from the backup.** The next backup deletes or marks it, but earlier commits still hold it. Erasing it for real means rewriting the repository's history and force-pushing. This version has no command for that.
- **Encrypting the repository with a tool such as git-crypt wouldn't hide the ids.** It encrypts file contents, but folder names, which are the page ids, stay plain text.
- **The mirror is one-way.** Edits you make inside the backup checkout are overwritten by the next `make backup`. Change pages in `public/p/`.

## Troubleshooting

- **Unknown paths show the root page instead of a 404.** Keep `public/404.html`. Without a top-level `404.html`, Cloudflare Pages treats the site as a single-page app and serves the root page for every unknown path.
- **A `.DS_Store` file ends up in `public/`.** Finder creates these, and they list file names, which are page ids. `make deploy` leaves them out, and `make check` warns about them before a dashboard upload.
- **An asset fails to load after deploy.** Use relative paths inside a page folder. With `X-Content-Type-Options: nosniff`, a stylesheet or script served with the wrong type is blocked.
- **A third-party script appears in your pages.** Cloudflare Web Analytics injects one when it is enabled. Keep it disabled for this project.
- **`make check` says a file under `public/` is a symlink.** Replace the link with a real copy, for example `cp -RL <link> <copy>`, or move the files into `public/`.
- **`make check` says a tracked file contains a page id.** cubby is a public repository. If that file was ever pushed, treat the id as leaked: run `make remove ID=<id>`, add the page again with `make new` to give it a new id, and deploy. Editing the file alone doesn't undo the leak.
- **Limits.** Dashboard uploads accept up to 1,000 files, and Wrangler accepts up to 20,000. Each file can be at most 25 MiB.

## License

[MIT](LICENSE)
