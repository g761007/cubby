# cubby: one entry point for adding, checking and deploying unlisted pages.
# Run `make` to list the targets.

SHELL := /bin/bash
.DEFAULT_GOAL := help

# Local settings: copy .env.example to .env.local. Its values override exported
# variables, and the make command line overrides both.
-include .env.local

# Cloudflare Pages project. Set CUBBY_PAGES_PROJECT, or pass PROJECT=<name>.
PROJECT := $(CUBBY_PAGES_PROJECT)
# Base URL printed by `make list` and read by `make pull`. Set CUBBY_BASE_URL, or pass BASE_URL=...
BASE_URL := $(or $(CUBBY_BASE_URL),$(if $(PROJECT),https://$(PROJECT).pages.dev))
PORT ?= 8000
WRANGLER := npx --yes wrangler@4

.PHONY: help new fix list hide unhide preview check deploy pull backup restore remove deployments delete-deployment login create-project

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  make %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo "  PROJECT=$(PROJECT)  BASE_URL=$(BASE_URL)"

new: ## Add a page: SRC=page.html, or SRC=folder containing index.html
	@test -n "$(SRC)" || { echo "usage: make new SRC=path/to/page.html" >&2; exit 2; }
	@scripts/new-page.sh "$(SRC)"

fix: ## Re-add the doctype and meta tags after replacing a page's files: ID=<page id>, or every page
	@[[ -z "$(ID)" || "$(ID)" =~ ^[0-9a-f]{32}$$ ]] || { echo "usage: make fix [ID=<32-character page id>]" >&2; exit 2; }
	@test -z "$(ID)" || test -d "public/p/$(ID)" || { echo "error: public/p/$(ID) does not exist" >&2; exit 1; }
	@test -n "$(ID)" || test -d public/p || { echo "error: public/p does not exist" >&2; exit 1; }
	@find "public/p/$(ID)" -name '*.html' -exec python3 scripts/add-meta.py {} +

list: ## List pages with date added, status (visible or hidden), title and URL
	@hidden_ok=true; \
	if [[ ( -e .hidden || -L .hidden ) && ! ( -f .hidden && -r .hidden ) ]]; then hidden_ok=false; fi; \
	for dir in public/p/*/; do \
	  [ -d "$$dir" ] || continue; \
	  id=$$(basename "$$dir"); \
	  title=$$(sed -n 's:.*<title>\(.*\)</title>.*:\1:p' "$$dir/index.html" | head -n 1); \
	  added=$$(date -r "$$dir" +%F); \
	  status=visible; grep -Eqs "^[[:space:]]*$$id[[:space:]]*$$" .hidden && status=hidden; \
	  $$hidden_ok || status=unknown; \
	  printf '%-11s %-8s %s\n            %s\n' "$$added" "$$status" "$${title:-(no title)}" "$(BASE_URL)/p/$$id/"; \
	done; \
	$$hidden_ok || { echo "error: .hidden exists but cannot be read, so each page's status is unknown" >&2; exit 1; }

hide: ## Leave pages out of the next deploy: ID=<page id>, or pick from a menu
	@[[ -z "$(ID)" || "$(ID)" =~ ^[0-9a-f]{32}$$ ]] || { echo "usage: make hide [ID=<32-character page id>]" >&2; exit 2; }
	@CUBBY_MAKE="$(MAKE)" python3 scripts/hide.py hide $(if $(ID),"$(ID)")

unhide: ## Re-open hidden pages on the next deploy: ID=<page id>, or pick from a menu
	@[[ -z "$(ID)" || "$(ID)" =~ ^[0-9a-f]{32}$$ ]] || { echo "usage: make unhide [ID=<32-character page id>]" >&2; exit 2; }
	@CUBBY_MAKE="$(MAKE)" python3 scripts/hide.py unhide $(if $(ID),"$(ID)")

preview: ## Serve public/ on localhost (PORT=8000; no _headers or Pages routing)
	@echo "Serving public/ at http://localhost:$(PORT) (Ctrl-C to stop)"
	@python3 -m http.server $(PORT) --bind 127.0.0.1 --directory public

check: ## Check public/ against the noindex and privacy rules
	@CUBBY_BACKUP_DIR="$(CUBBY_BACKUP_DIR)" python3 scripts/check.py

deploy: check ## Run check, then deploy public/ to Cloudflare Pages
	@CUBBY_PAGES_PROJECT="$(PROJECT)" CUBBY_BACKUP_DIR="$(CUBBY_BACKUP_DIR)" scripts/deploy.sh

pull: ## Download pages from the site: ID=<page id> or IDS=<file>; FORCE=1 overwrites
	@test -n "$(ID)$(IDS)" || { echo "usage: make pull ID=<page id> | IDS=<file of page ids or URLs> [FORCE=1]" >&2; exit 2; }
	@test -n "$(BASE_URL)" || { echo "error: set CUBBY_PAGES_PROJECT or CUBBY_BASE_URL in .env.local, or pass BASE_URL=<url>" >&2; exit 2; }
	@python3 scripts/pull.py $(if $(filter 1,$(FORCE)),--force) $(if $(IDS),--ids-file "$(IDS)") "$(BASE_URL)" $(if $(ID),"$(ID)")

backup: ## Mirror every page and .hidden into the git repo at CUBBY_BACKUP_DIR; push only if it is private
	@CUBBY_BACKUP_DIR="$(CUBBY_BACKUP_DIR)" python3 scripts/backup.py backup $(if $(filter 1,$(FORCE)),--force)

restore: ## Copy pages from the backup at CUBBY_BACKUP_DIR into public/p/; FORCE=1 overwrites
	@CUBBY_BACKUP_DIR="$(CUBBY_BACKUP_DIR)" python3 scripts/backup.py restore $(if $(filter 1,$(FORCE)),--force)

remove: ## Move a page folder to .trash/: ID=<page id>
	@[[ "$(ID)" =~ ^[0-9a-f]{32}$$ ]] || { echo "usage: make remove ID=<32-character page id>" >&2; exit 2; }
	@test -d "public/p/$(ID)" || { echo "error: public/p/$(ID) does not exist" >&2; exit 1; }
	@test ! -e ".trash/$(ID)" || { echo "error: .trash/$(ID) already exists; move or delete it first" >&2; exit 1; }
	@mkdir -p .trash && mv "public/p/$(ID)" ".trash/$(ID)"
	@echo "Moved public/p/$(ID) to .trash/$(ID). Next: make deploy, then delete older deployments (make deployments)."
	@echo "To restore it: mv .trash/$(ID) public/p/"
	@! grep -Eqs "^[[:space:]]*$(ID)[[:space:]]*$$" .hidden || echo "It stays in .hidden, so a restored copy is still hidden. To publish it again after restoring: make unhide ID=$(ID)"

deployments: ## List deployments on Cloudflare (older ones still serve removed pages)
	@test -n "$(PROJECT)" || { echo "error: set CUBBY_PAGES_PROJECT in .env.local, or pass PROJECT=<name>" >&2; exit 2; }
	@$(WRANGLER) pages deployment list --project-name "$(PROJECT)"

delete-deployment: ## Delete one deployment: DEPLOYMENT=<deployment id>
	@test -n "$(PROJECT)" || { echo "error: set CUBBY_PAGES_PROJECT in .env.local, or pass PROJECT=<name>" >&2; exit 2; }
	@test -n "$(DEPLOYMENT)" || { echo "usage: make delete-deployment DEPLOYMENT=<deployment id>" >&2; exit 2; }
	@$(WRANGLER) pages deployment delete "$(DEPLOYMENT)" --project-name "$(PROJECT)"

login: ## Sign Wrangler in to Cloudflare (once per machine)
	@$(WRANGLER) login

create-project: ## Create the Pages project on Cloudflare (once), with main as production branch
	@test -n "$(PROJECT)" || { echo "error: set CUBBY_PAGES_PROJECT in .env.local, or pass PROJECT=<name>" >&2; exit 2; }
	@$(WRANGLER) pages project create "$(PROJECT)" --production-branch main
