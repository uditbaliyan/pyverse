# Verify commands

Run from the repo root. All verified on the baseline commit.

```
uv sync --locked
make vendor                      # needed once, or test_vendor.py fails
uv run pytest                    # DATABASE_URL=sqlite:////tmp/x.sqlite3 DJANGO_SETTINGS_MODULE=config.settings.test
uv run python manage.py makemigrations --check --dry-run   # expect only wagtailcore 0098

# migrate forward/backward on a throwaway DB
DATABASE_URL=sqlite:////tmp/x.sqlite3 DJANGO_SETTINGS_MODULE=config.settings.distill \
  uv run python manage.py migrate

make build-site                  # vendor + tailwind + build.sqlite3 + distill + relativize + check_export

# regenerate the baseline lists from the database the build just made
DJANGO_SETTINGS_MODULE=config.settings.distill DATABASE_URL=sqlite:///$PWD/build.sqlite3 \
PYVERSE_CANONICAL_BASE_URL=https://pyverse.com \
  uv run python utility/restructure_baseline.py --out /tmp/new
diff docs/restructure/baseline/urls.txt /tmp/new/urls.txt    # URL diff
```

Lint only files you changed: `uv run ruff check <files>` and `uv run ruff format --check <files>`.
