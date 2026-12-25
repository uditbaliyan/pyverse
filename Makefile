.PHONY: setup vendor jupyterlite jupyterlite-rebuild tailwind test build-site check-site fresh-db

setup:
	uv sync --locked
	uv run python utility/vendor_assets.py

vendor:
	uv run python utility/vendor_assets.py

# JupyterLab in the browser for /practice/sheets/ (output gitignored; needs network
# once, ~2 min). Only builds when the output is missing; `make jupyterlite-rebuild`
# forces it. Not part of `make test`; `make build-site` needs it (the page frames it).
jupyterlite:
	uv run python utility/build_jupyterlite.py --if-missing

jupyterlite-rebuild:
	uv run python utility/build_jupyterlite.py

# django-tailwind uses a standalone binary (no Node). The output is gitignored,
# and the export fails (by design) if any page links a stylesheet that is absent.
tailwind:
	uv run python manage.py tailwind build

test: vendor
	uv run pytest

# The order matters, and every step needs the one before it:
#   load_content            page tree + the committed problem/quiz rows (content/site.json)
#   seed_courses            Learn courses in pyverse/lms/courses that site.json lacks
#   seed_drills             the /drills/ pages that puzzles and quizzes attach to
#   apply_subject_mapping   subjects, which load_content_files validates against
#   load_content_files      content/items/*.toml -> DB (new problems, puzzles, quizzes)
#   rebuild_content_index, apply_navigation
CONTENT_STEPS = uv run python manage.py load_content && uv run python manage.py seed_courses && uv run python manage.py seed_drills && uv run python manage.py apply_subject_mapping && uv run python manage.py load_content_files && uv run python manage.py rebuild_content_index && uv run python manage.py apply_navigation

# Rebuild your local development database from scratch (no vendoring or
# tailwind needed). The old file is kept as db.sqlite3.bak-<timestamp>. It has
# no users afterwards: run `uv run python manage.py createsuperuser`.
DEVDB ?= db.sqlite3
fresh-db:
	@if [ -f $(DEVDB) ]; then b=$(DEVDB).bak-$$(date +%Y%m%d-%H%M%S); mv $(DEVDB) $$b && echo "old database kept as $$b"; fi
	DATABASE_URL=sqlite:///$(CURDIR)/$(DEVDB) sh -c 'uv run python manage.py migrate && $(CONTENT_STEPS)'
	@echo "fresh database ready: $(DEVDB). Next: uv run python manage.py createsuperuser"

# Static export.
#
# Default: a scratch DB (build.sqlite3) that is deleted and rebuilt from
# content/site.json on every run, so no state survives between builds. The
# Drills section is seeded on top, exactly as CI does.
#
# make build-site DB=db.sqlite3 exports *your own* database as-is: it is
# migrated but never wiped or seeded, because load_content replaces the page tree.
DB ?= build.sqlite3
ifeq ($(DB),build.sqlite3)
PREPARE_DB = rm -f $(DB) && uv run python manage.py migrate && $(CONTENT_STEPS)
else
PREPARE_DB = uv run python manage.py migrate && uv run python manage.py apply_subject_mapping && uv run python manage.py rebuild_content_index
endif

build-site: vendor tailwind jupyterlite
	DJANGO_SETTINGS_MODULE=config.settings.distill \
	DATABASE_URL=sqlite:///$(CURDIR)/$(DB) \
	PYVERSE_CANONICAL_BASE_URL=$${PYVERSE_CANONICAL_BASE_URL:-https://pyverse.com} \
	sh -c '$(PREPARE_DB) && uv run python manage.py distill-local _site --collectstatic --force'
	uv run python -m pyverse.relativize _site
	python3 utility/check_export.py _site --min-pages 38
	python3 utility/check_redirects.py _site --baseline docs/restructure/baseline/urls.txt
