# cubby

[English](README.md) | 繁體中文

把不公開列出的靜態頁面放在 Cloudflare Pages 上，就像 HTML 版的私密 gist。只要有完整網址，任何人都能開啟頁面；但沒有任何地方連到它，也會告知搜尋引擎不要建立索引。

> 這只是隱匿，不是存取控制。拿到網址的人都能開啟並轉傳，請不要在這裡發布機密資料。

## 運作方式

- 每個頁面位於 `/p/<id>/`。`<id>` 是由密碼學安全的亂數產生器產生的 32 個十六進位字元（128 位元）。
- `public/_headers` 會在所有路徑送出以下標頭：
  - `X-Robots-Tag: noindex, nofollow, noarchive`
  - `Referrer-Policy: no-referrer`
  - `X-Content-Type-Options: nosniff`
- 每個 HTML 頁面另外帶有 `robots`、`googlebot` 和 `referrer` meta 標籤，以防標頭遺失。
- `robots.txt` 刻意允許爬取。爬蟲必須抓取頁面，才看得到頁面上的 `noindex`。
- 根頁面和 `404.html` 都只顯示單純的「404 Not Found」，網站不會透露自己的用途。
- 網站上沒有 sitemap，也沒有頁面清單。`make list` 會在本機列出頁面。

## 指令

所有操作都透過 `make`。單獨執行 `make` 可列出所有 target。

| 指令 | 用途 |
|---|---|
| `make new SRC=page.html` | 從 HTML 檔案，或含有 `index.html` 的資料夾新增頁面 |
| `make fix ID=<id>` | 替換頁面檔案後，重新補上 doctype 和 meta 標籤；不加 `ID` 則處理所有頁面 |
| `make list` | 列出頁面的新增日期、狀態（`visible` 或 `hidden`）、標題和網址 |
| `make hide ID=<id>` | 讓頁面不包含在下次部署中；不加 `ID` 則從選單挑選頁面 |
| `make unhide ID=<id>` | 讓隱藏的頁面在下次部署時重新開放；不加 `ID` 則從選單挑選頁面 |
| `make preview` | 在本機提供 `public/`（`PORT=8000`） |
| `make check` | 依 noindex 與隱私規則檢查 `public/` |
| `make deploy` | 執行 `check`，再把 `public/` 部署到 Cloudflare Pages |
| `make pull ID=<id>` | 從網站把頁面下載回 `public/p/`；用 `IDS=<檔案>` 可下載檔案裡列出的所有頁面 |
| `make backup` | 把所有頁面和 `.hidden` 鏡像到 `CUBBY_BACKUP_DIR` 的私人 git repository，commit 後 push |
| `make restore` | 從備份把頁面複製回 `public/p/`；`FORCE=1` 會覆蓋已存在的頁面 |
| `make remove ID=<id>` | 把一個頁面資料夾移到 `.trash/` |
| `make deployments` | 列出專案在 Cloudflare 上的部署 |
| `make delete-deployment DEPLOYMENT=<id>` | 刪除一個部署 |
| `make login` | 讓 Wrangler 登入 Cloudflare，每台機器一次 |
| `make create-project` | 建立 Pages 專案（只需一次），並以 `main` 作為正式環境分支 |

## 目錄結構

```text
Makefile           入口
.env.example       設定範本，複製成 .env.local 使用
.trash/            `make remove` 移出的頁面，git 不追蹤
.hidden            `make hide` 隱藏的頁面 id，每行一個，git 不追蹤
public/            部署根目錄：這裡的所有內容都能公開存取
  _headers
  robots.txt
  index.html       中性的「404 Not Found」佔位頁
  404.html         未知路徑時回傳
  p/<id>/          每個頁面一個資料夾，git 不追蹤
scripts/
  new-page.sh      供 `make new` 使用
  add-meta.py      補上 doctype 和 meta 標籤，供 `make new` 和 `make fix` 使用
  check.py         供 `make check` 使用
  deploy.sh        供 `make deploy` 使用
  pull.py          供 `make pull` 使用
  backup.py        供 `make backup` 和 `make restore` 使用
```

絕對不要在 `public/` 裡放頁面網址清單或相關筆記。

## 系統需求

- macOS 或 Linux，需要 `bash`、`make`、Python 3.7 以上（`python3`）、`openssl` 和 `rsync`。macOS 上的 `make` 由 Xcode Command Line Tools 提供。
- Node.js 22 以上，供 Wrangler 使用
- 使用 Direct Upload 的 Cloudflare Pages 專案

## 安裝

沒有建置步驟。Clone 這個 repository、讓腳本可執行，並建立設定檔：

```bash
chmod +x scripts/*.sh scripts/*.py
```

```bash
cp .env.example .env.local
```

在 `.env.local` 設定 `CUBBY_PAGES_PROJECT`，再登入 Cloudflare：

```bash
make login
```

如果 Pages 專案還不存在，建立一次即可：

```bash
make create-project
```

`public/p/` 已列在 `.gitignore` 中，因為底下的資料夾名稱就是秘密網址。頁面永遠不會進入 cubby 的 git repository，所以請備份到別處：`make backup` 會把它們鏡像到另一個私人 repository（詳見[把頁面備份到私人 git repo](#把頁面備份到私人-git-repo)）。只要還留著頁面 id，也能用 `make pull` 從網站下載回來，詳見[從網站拉回頁面](#從網站拉回頁面)。

## 設定

Makefile 會讀取 `.env.local`，git 會忽略這個檔案。請從 `.env.example` 開始，每行寫成單純的 `KEY=value`，不要加引號或 `export`。

| 變數 | 用途 |
|---|---|
| `CUBBY_PAGES_PROJECT`，或在 make 命令列傳入 `PROJECT=` | Cloudflare Pages 專案名稱。`deploy`、`deployments`、`delete-deployment` 和 `create-project` 都需要它。 |
| `CUBBY_BASE_URL`，或 `BASE_URL=` | `make list` 印出、`make pull` 下載時使用的基本網址，預設為 `https://<project>.pages.dev`。使用自訂網域，或 Cloudflare 給專案的 pages.dev 子網域不同時，請設定此值。 |
| `CUBBY_BACKUP_DIR` | 選用。cubby 資料夾以外某個 git checkout 的最上層資料夾，供 `make backup` 和 `make restore` 使用。未設定時不會備份任何東西。詳見[把頁面備份到私人 git repo](#把頁面備份到私人-git-repo)。 |
| `CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID` | 選用。不透過 `make login` 讓 Wrangler 驗證身分，例如在 CI 中。請在 shell 中 export；Makefile 不會把 `.env.local` 的值傳給 Wrangler。絕對不要 commit 這些值。 |

`.env.local` 的值會覆蓋 shell 中 export 的變數，而 make 命令列上的 `PROJECT=` / `BASE_URL=` 又會覆蓋兩者。執行 `make` 可看到目前生效的值。

如果 pages.dev 子網域已被使用，Cloudflare 會在後面加上後綴。執行 `make create-project` 後請確認網域。

專案名稱會成為 `<name>.pages.dev`，並出現在每個分享出去的網址中，所以請取一個不會透露內容的中性名稱。

## 新增頁面

```bash
make new SRC=path/to/page.html
```

- **單一 HTML 檔案**會變成 `public/p/<id>/index.html`。
- **資料夾**必須包含 `index.html`。除了 `.DS_Store`，所有檔案都會複製到 `public/p/<id>/`。引用資源時請使用相對路徑，例如 `style.css` 或 `img/logo.png`，而不是 `/style.css`。
- **Meta 標籤**：每個複製進來的 HTML 檔案，都會補上 doctype 以及缺少的 `charset`、`robots`、`googlebot` 和 `referrer` meta 標籤。沒有 `<html>` 或 `<head>` 的 HTML 片段也能用，例如 Claude artifact 匯出的檔案，瀏覽器會自動補上這些元素。
- **警告**：如果頁面已經有不含 `noindex` 的 `robots` meta 標籤，`make new` 只會發出警告而不會改寫，而 `make check` 會一直失敗，直到你手動修正該標籤。

新增頁面後，執行 `make deploy`。之後要查頁面網址，執行 `make list`，它會以頁面資料夾的修改時間作為新增日期。

### 更新頁面

要修改已部署的頁面，直接覆蓋 `public/p/<id>/` 裡的檔案，例如 `index.html`。手動複製檔案不會經過 `make new` 補 meta 標籤的步驟，所以覆蓋後請執行：

```bash
make fix ID=<page id>
```

它會為頁面資料夾裡的每個 HTML 檔案補上 doctype 和缺少的 meta 標籤，已經齊全的檔案不會被改動。不加 `ID` 時會處理所有頁面。接著執行 `make deploy`。頁面的 id、網址和新增日期都不變。

## 本機預覽

```bash
make preview
```

預覽不會套用 `_headers` 或 Cloudflare 的路由規則，只適合用來檢查頁面外觀。

## 檢查

```bash
make check
```

`make deploy` 會先執行這項檢查，任何一項失敗就會停止。它會檢查：

- `_headers` 中的 `/*` 規則會送出上述三個標頭
- `robots.txt` 沒有 `Disallow: /`，也沒有 `Sitemap`
- `404.html` 存在
- `public/p/` 中的每個資料夾都是 32 字元的十六進位 id，且含有 `index.html`
- 每個 HTML 檔案都有 doctype、charset，以及 `noindex` / `no-referrer` meta 標籤
- `public/p/` 以外的公開檔案都沒有提到頁面路徑
- `.hidden` 如果存在，必須可以讀取、只含頁面 id，而且仍被 git 忽略
- `public/` 底下沒有 symlink，因為 Wrangler 會跟隨 symlink，可能上傳 `public/` 以外的檔案
- `public/` 底下沒有名為 `.git`、`.gitmodules`、`.gitignore`、`.gitattributes` 或 `.github` 的檔案或資料夾（不分大小寫），因為從 dashboard 上傳會把它們發布出去
- 被追蹤的檔案，以及 git 沒有忽略的未追蹤檔案，都不含頁面 id（來自 `public/p/`、`.trash/` 或 `.hidden`）；它只列出檔名，絕不印出 id。cubby 是公開的 repository：含有頁面 id 的檔案只要曾經 push 過，就要把那個 id 當成已經外洩。請執行 `make remove ID=<id>`，再用 `make new` 重新加入頁面，讓它換一個新 id。只修改那個檔案無法挽回外洩。
- git 仍然忽略 `public/p/` 和 `.trash/`，而且沒有追蹤其中任何檔案
- repository 中沒有 `.gitmodules`
- `CUBBY_BACKUP_DIR` 如果有設定，必須在 cubby 資料夾之外，而且不能包含 cubby 資料夾

沒有安裝 git 時，與 git 相關的檢查會改為警告。

它也會對 `.DS_Store` 檔案發出警告，因為從 dashboard 上傳時會把它們一起發布。`public/p/` 裡有隱藏頁面時，它也會列出隱藏頁面的數量並發出警告，因為從 dashboard 上傳同樣會把它們發布出去。

## 部署

```bash
make deploy
```

`make check` 通過後，`scripts/deploy.sh` 會：

- 上傳一份排除 `.DS_Store` 檔案、也排除 `.hidden` 所列頁面的 `public/` 副本
- 以目前的 git 分支與 commit 標記這次部署
- 當 `public/` 中被追蹤的檔案有未 commit 的變更時發出警告
- 排除 `.git`、`.gitmodules`、`.gitignore`、`.gitattributes` 和 `.github`，不分大小寫（`make check` 本來就會拒絕它們）
- 有設定 `CUBBY_BACKUP_DIR` 時，提醒你執行 `make backup`。部署本身永遠不會自動備份。

從 `main` 部署會更新正式網站，因為 `make create-project` 把 `main` 設為正式環境分支。其他分支則會建立預覽部署。如果你是在 dashboard 建立專案，請到那裡確認它的正式環境分支。

你也可以在 dashboard 上傳 `public` 資料夾：在 Workers & Pages 中開啟專案，選擇 **Create a new deployment**。Dashboard 上傳不會過濾 `.DS_Store` 檔案，也不會排除隱藏頁面，所以請先執行 `make check`。

每次都部署到同一個 Pages 專案。換新專案就是換新網域，所有已分享出去的網址都會失效。

## 部署後驗證

回應中應包含 `x-robots-tag: noindex, nofollow, noarchive` 和 `referrer-policy: no-referrer`：

```bash
curl -sI https://<project>.pages.dev/p/<id>/
```

未知路徑應回傳 404：

```bash
curl -sI https://<project>.pages.dev/p/
```

## 隱藏與重新開放頁面

要暫時讓頁面下線、但保留它的資料夾，就把它隱藏：

```bash
make hide ID=<page id>
```

要讓它重新上線：

```bash
make unhide ID=<page id>
```

不加 `ID` 時，兩個指令都會顯示編號選單，列出每個頁面的新增日期、狀態、id 的前幾個字元和標題。輸入要處理的頁面編號，以空格或逗號分隔；什麼都不輸入直接按 Enter 就會取消。`make hide` 只列出顯示中的頁面，`make unhide` 只列出隱藏的頁面。

- **要部署後才生效。** 在終端機執行時，兩個指令都會詢問 `Deploy now? [y/N]`，預設為否。否則請自行執行 `make deploy`。
- **狀態存放的位置。** 隱藏的 id 記在 repository 根目錄的 `.hidden`，每行一個。git 會忽略它，而且它在 `public/` 之外，所以永遠不會被 commit 或部署。頁面資料夾仍留在 `public/p/`，`make list` 會把每個頁面標成 `visible` 或 `hidden`。如果 `.hidden` 存在但無法讀取，`make list` 會顯示 `unknown` 並以錯誤結束。
- **部署。** `make deploy` 上傳時會排除隱藏頁面，並印出排除了幾個。`.hidden` 裡有 id 在 `public/p/` 找不到資料夾時，它會發出警告，列出這類 id 的數量，以及其中幾個在 `.trash/`。如果 `.hidden` 無法讀取，或有一行不是 32 字元的小寫頁面 id，它會停止、不部署，所以損壞的清單不會讓隱藏頁面重新發布。
- **網址不變。** 重新開放的頁面保留原本的 id，所以網址和之前一樣。
- **隱藏不等於撤銷。** 每個較舊的部署都保有自己的 `https://<hash>.<project>.pages.dev` 網址，在你刪除該部署之前，仍然會提供你已隱藏的頁面。請參考[移除頁面](#移除頁面)。隱藏也無法讓已外流的連結變得安全：拿到連結的人可能早已存下頁面。
- **從 dashboard 上傳會發布隱藏頁面**，因為它們的資料夾仍在 `public/p/`。`make check` 會對此發出警告。請用 `make deploy` 部署。

## 移除頁面

```bash
make remove ID=<page id>
```

這會把頁面資料夾移到 `.trash/<id>/`。git 會忽略這個資料夾，`make deploy` 也不會上傳它。接著執行 `make deploy`。如果 `.trash/<id>` 已經存在，`make remove` 會停止，不做任何變更。

如果頁面原本是隱藏的，它的 id 會留在 `.hidden`。因此從 `.trash/` 復原的頁面仍然是隱藏的，要執行 `make unhide` 後才會重新上線。如果頁面還在 `.trash/`、只想把它的 id 從 `.hidden` 移除，執行 `make unhide ID=<page id>` 即可；資料夾不在也能執行。

要復原頁面，把它移回去再部署一次：

```bash
mv .trash/<page id> public/p/
```

`.trash/` 不會自動清空，不再需要時請自行刪除裡面的資料夾。

每個 Pages 部署都保有自己的 `https://<hash>.<project>.pages.dev` 網址。在你移除頁面之前建立的部署，仍然可以存取到已刪除的頁面。要完全下架，請找出這些部署並刪除：

```bash
make deployments
```

```bash
make delete-deployment DEPLOYMENT=<deployment id>
```

Cloudflare 不允許刪除某個分支的最新部署。

## 從網站拉回頁面

`make pull` 會從網站把頁面下載回 `public/p/`，例如換了新電腦，或本機檔案遺失的時候：

```bash
make pull ID=<page id>
```

```bash
make pull IDS=<檔案>
```

Cloudflare Pages 無法列出或下載某次部署的檔案，所以你必須提供頁面 id。`IDS=` 會讀取檔案中所有的頁面網址，以及只有一個 id 的行，所以 `make list` 的輸出可以直接使用。新增頁面後請把它存起來，放在 `public/` 以外的私密位置，也不要 commit。

- 從每個頁面的 `index.html` 開始，順著 HTML 和 CSS 中的相對連結找出檔案：`src`、`href`、`srcset`、`poster`、`style`、`url()` 和 `@import`。只會下載該頁面自己的 `/p/<id>/` 路徑底下的檔案。
- 沒有被任何地方連結的檔案，以及只由 JavaScript 載入的檔案，都不會被下載。
- 頁面的所有檔案都下載完成後才會寫入 `public/p/`，所以拉取失敗不會留下只有一半的頁面。
- 本機已經存在的頁面會被跳過。加上 `FORCE=1` 會用網站上的版本覆蓋它們的檔案，網站沒有回傳的本機檔案會保留。
- `make list` 會以拉回的那天作為頁面的新增日期。使用 `FORCE=1` 時，已存在的頁面會保留原本的日期。
- 要從較舊的部署拉取，例如某個仍提供你已移除頁面的部署，請加上 `BASE_URL=https://<hash>.<project>.pages.dev`。

## 把頁面備份到私人 git repo

`make backup` 會把每個頁面複製一份到 cubby 資料夾以外的另一個 git repository。你平常工作的副本仍然只有 `public/p/`，備份是單向鏡像。

### 設定

1. 在 GitHub 上，於你的個人帳號下建立一個**私人** repository，例如 `cubby-backup`。不要加入協作者。在它的設定中關閉 Actions 和 Pages。
2. 檢查帳號中可以存取**所有 repository** 的 GitHub App、OAuth app 和 token。它們每一個都能讀取備份，也就能拿到所有頁面網址。
3. 把 repository clone 到 cubby 資料夾以外的地方，並在 `.env.local` 設定它的路徑：

   ```text
   CUBBY_BACKUP_DIR=/Users/you/cubby-backup
   ```

   請用一個專門做備份的 repository。`make backup` 會 commit 備份 checkout 裡的所有東西，不只是頁面。

   `origin` 必須是 `git@github.com:<owner>/<repo>` 或 `https://github.com/<owner>/<repo>` 形式的網址。像 `github-work:<owner>/<repo>` 這種 ssh 主機別名會被當成不在 GitHub 上的 remote，所以永遠不會 push。

4. 安裝 [GitHub CLI](https://cli.github.com/)，並執行 `gh auth login` 登入。`make backup` 每次 push 前都會用它確認 repository 是私人的。

沒有設定 `CUBBY_BACKUP_DIR` 時，不會備份任何東西，其他行為也都不變。

### 備份

```bash
make backup
```

只有在 `CUBBY_BACKUP_DIR` 是 cubby 資料夾以外某個 git checkout 的最上層資料夾、不是 cubby 本身的 checkout，而且沒有和 cubby 共用任何 remote 時才會執行。接著它會：

- 把 `public/p/` 鏡像到備份中的 `p/`：本機已移除的會一併刪除，並排除 `.DS_Store` 和 `._*` 檔案。所有頁面都會備份，包括隱藏的頁面。
- 把 `.hidden` 複製到備份；本機沒有 `.hidden` 時，會刪除備份中的副本
- 寫入 `pages.tsv`：一份列出每個頁面 id、新增日期（`make list` 顯示的資料夾時間）和標題的清單
- 以 `backup <日期>: <n> pages` 為訊息 commit 所有變更；沒有任何變更時不會 commit
- 只有在 `gh repo view https://github.com/<owner>/<repo>` 回報 GitHub repository 是 `PRIVATE` 時，才會 push 到 `origin`。其他所有情況，例如 public 或 internal 的 repository、不在 GitHub 上的 remote、沒有 `origin`、沒有安裝 `gh` 或尚未登入，都會把 commit 留在本機 checkout、印出警告，並以錯誤結束。

它只會印出數量，絕不印出頁面 id。每次新增、修改、隱藏或移除頁面後都請執行；`make deploy` 會提醒你。

如果 `public/p/` 裡有 symlink 或 `.git*` 檔案或資料夾，或 `public/p/` 沒有頁面但備份裡有（例如剛 clone、還沒執行 `make restore`），它會停止，不做任何變更。

如果這次備份會刪掉一些既不在 `public/p/`、也不在 `.trash/` 的頁面，而且數量超過 3 個，或超過備份頁面數的一半，它也會停止。例如在剛 clone 的環境新增一個頁面，還沒執行 `make restore` 就先備份，就會發生這種情況。請先執行 `make restore`。如果你真的刪除了那些頁面，請執行 `make backup FORCE=1`。用 `make remove` 移除的頁面在 `.trash/` 裡，所以不會觸發這項檢查。

如果某次備份不小心刪掉了頁面，repository 的歷史仍然保有它們。找到最後一個正確的 commit，把它的檔案取回備份 checkout，再從中還原：

```bash
git -C "$CUBBY_BACKUP_DIR" log --oneline
git -C "$CUBBY_BACKUP_DIR" checkout <commit> -- .
make restore
make backup
```

Symlink 會被拒絕而不是被複製：`make check` 同樣不允許 `public/` 裡有 symlink，而且備份裡的 symlink 會指向沒有被備份的檔案。

### 還原

```bash
make restore
```

它會從備份把頁面複製回 `public/p/`，例如換了新電腦的時候。本機已經存在的頁面會被跳過；加上 `FORCE=1` 會用備份的版本覆蓋它們的檔案。和 `make pull` 一樣，備份裡沒有的本機檔案會保留。每個還原的頁面都會依 `pages.tsv` 取回原本的新增日期。對於每個被還原或覆蓋的頁面，如果它在備份中是隱藏的，就會把它的 id 加進你的 `.hidden`，讓它在下次部署時仍然隱藏。它絕不會從你的 `.hidden` 移除 id，而且只印出加入的數量，不印出 id。本機沒有 `.hidden` 時，會用備份中所有的 id 建立一份。`CUBBY_BACKUP_DIR` 無效，或備份中有 symlink 或 `.git*` 檔案或資料夾時，它會拒絕執行。

### 注意事項

- **備份包含隱藏頁面**，以及記在 `.hidden` 裡的 id。能讀取這個 repository 的人就能開啟每一個頁面。
- **移除或隱藏頁面，不會把它從備份中抹除。** 下一次備份會刪除或標記它，但較早的 commit 仍然保有它。要真正抹除，必須改寫 repository 的歷史並 force push。這個版本沒有提供這樣的指令。
- **用 git-crypt 之類的工具加密 repository，也藏不住 id。** 它加密的是檔案內容，而資料夾名稱，也就是頁面 id，仍然是明文。
- **鏡像是單向的。** 你在備份 checkout 裡做的修改，會在下一次 `make backup` 時被覆蓋。請在 `public/p/` 修改頁面。

## 疑難排解

- **未知路徑顯示根頁面，而不是 404**。請保留 `public/404.html`。如果最上層沒有 `404.html`，Cloudflare Pages 會把網站當成單頁應用程式，對所有未知路徑都回傳根頁面。
- **`public/` 裡出現 `.DS_Store` 檔案**。Finder 會建立這些檔案，而它們會列出檔名，也就是頁面 id。`make deploy` 會排除它們，`make check` 也會在你從 dashboard 上傳前發出警告。
- **部署後資源載入失敗**。頁面資料夾內請使用相對路徑。因為有 `X-Content-Type-Options: nosniff`，以錯誤類型提供的樣式表或腳本會被封鎖。
- **頁面中出現第三方腳本**。啟用 Cloudflare Web Analytics 時會注入腳本，請在這個專案中保持停用。
- **`make check` 說 `public/` 底下的某個檔案是 symlink**。請把連結換成實際的副本，例如 `cp -RL <連結> <副本>`，或把檔案移進 `public/`。
- **`make check` 說某個被追蹤的檔案含有頁面 id**。cubby 是公開的 repository。如果那個檔案曾經 push 過，就要把那個 id 當成已經外洩：執行 `make remove ID=<id>`，再用 `make new` 重新加入頁面讓它換一個新 id，然後部署。只修改那個檔案無法挽回外洩。
- **限制**。Dashboard 上傳最多接受 1,000 個檔案，Wrangler 最多 20,000 個。每個檔案最大 25 MiB。

## 授權

[MIT](LICENSE)
