# Phase 6: navigation rename and redirects

## Redirect table
- Source of truth: `pyverse/catalog/redirects.toml` (189 rules), written by `manage.py generate_redirects` from `baseline/urls.txt` and `baseline/redirect-stubs.txt`. `--check` fails when the file is stale.
- Rules: `/practice/problem/<slug>/` -> `/problems/<slug>/` (185); the 4 historical nested paths -> `/problems/<slug>/` directly (no chains). Every other baseline URL stays a live page.
- Django answers 301 for each rule (`catalog/urls.py`, ahead of the Wagtail catch-all). The export writes one HTML stub per rule plus `_redirects` (`freeze.redirect_rules`: table + Wagtail rows, Wagtail targets flattened through the table, table wins).
- `/practice/syntax/nice-app/` has no matching problem: still served by its Wagtail row. **confirm**.
- `utility/check_redirects.py _site --baseline docs/restructure/baseline/urls.txt` verifies the export: every baseline URL is a page or a stub, stubs and `_redirects` match the table, targets exist, no chains. A retired problem that is still a target fails it (update the table).
- `CodingProblem.get_absolute_url()` now returns `/problems/<slug>/`; the old `topics` route is unchanged but shadowed by the redirects.

## Navigation
- `docs/restructure/navigation.toml` + `manage.py apply_navigation [--dry-run]` (idempotent; replaces only nav rows). Run after `load_content`.
- Items: Courses, Question Bank, Problems, Playground, Blog. **confirm**: Roadmaps (no page exists), and About/Labs/Sheets leave the bar.
- `/problems/<slug>/` has its own breadcrumb (Home > Problems > Title) and JSON-LD; title format unchanged.

## Needs owner approval (separate patch `needs-approval/`)
Makefile and `ci.yml`: run `apply_navigation` in the prepare sequence, `check_redirects.py` after `check_export.py`, and fix the `DB=` branch of `PREPARE_DB`.
