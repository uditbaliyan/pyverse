# Phase 8: Practice, one door and one kind per screen

Status: implemented on branch `practice-ia` (patches 1-6). Decisions and
contradictions found while implementing are listed here so nothing is silently
worked around.

## IA

| URL | What |
|---|---|
| `/practice/` | Two doors (Problems, Quiz), <=5 topic chips each, client-side Continue strip |
| `/problems/` , `/quiz/` | Topic grid by area: name + count, "Find a topic" filter, empty subjects never listed |
| `/problems/<a>/<s>/[page/N/]` | 12 problems a page; rows link to the existing `/problems/<slug>/` |
| `/quiz/<a>/<s>/[page/N/]` | 4 questions a page, played in place, graded by `drill-quiz.js` |

Data: `catalog.ContentItem` + `Subject` only (`catalog/practice.py`). Kind map:
`problem` -> Problems; `mcq/tf/output/trace/quiz` -> Quiz. A topic is a depth-2
subject; deeper items roll up. Items filed directly on an area have no topic
page and are reported by `practice.check_slugs()` (which also fails the export
on a problem slug equal to an area slug, or a reserved segment: `page`,
`difficulty`, `pattern`, `list`, `subject`, `index.json`).

## Navigation

`navigation.toml` and `content/site.json` now agree: Courses, Practice
(`/practice/`), Playground, Blog (guarded by a test). Existing databases:
run `manage.py apply_navigation` (idempotent). Chosen over a data migration
because nav rows are CMS data that `load_content` restores on every build.
Practice is the active section on `/practice/`, `/problems/**`, `/quiz/**`;
all three share tone 2.

## Redirects

`catalog/legacy_urls.py` derives the retired `/question-bank/**` and
`/problems/subject/**` space from `content/items` (no database) and
`generate_redirects` writes it into `redirects.toml` (189 -> 259 rules).
`legacy-practice-urls.txt` is the 54 URLs the old export shipped; a test checks
each. Regenerate after content changes (`generate_redirects --check` is a test).

| Old | New |
|---|---|
| `/question-bank/` | `/practice/` |
| `/question-bank/<a>/<s>/problems/` | `/problems/<a>/<s>/` |
| `/question-bank/<a>/<s>/` | `/quiz/<a>/<s>/` if it has quiz items, else `/problems/<a>/<s>/`, else `/drills/` (puzzles only) |
| `/question-bank/<a>/**`, area level | `/practice/` |
| `/problems/subject/<a>/<s>/` | `/problems/<a>/<s>/` (area: `/problems/`) |
| paged old URLs | page 1 of the new home |

## Contradictions with the spec, reported

1. The mock `pyverse-practice-real.html` was not attached; styled from repo tokens.
2. `components/breadcrumb.html` needs a Wagtail `Page`; used `catalog/_crumbs.html`.
3. `/practice/` is a Wagtail `PracticeHubPage` that `problem_detail` requires to
   exist. Kept; only its URL is taken over. Its 23 topic/sheet pages are now
   unlinked from Practice.
4. Nav was defined in site.json, navigation.toml and the DB; "Practice" was not
   a nav item.
5. `output`/`trace`/`quiz` kinds have no producer; `Question` is mcq/tf only.
6. `control-flow` and `comprehensions` hold only puzzles: not in Practice.
7. `ContentItem.url_path` of a question still holds `/question-bank/...#anchor`.
8. The spec's patches 2 and 3 were merged (the grids link to `/practice/`).
9. Whole-repo `ruff check` has 215 pre-existing errors; files touched here are clean.
10. `apply_subject_mapping` warns `practice/warm-up: no such page` (pre-existing).
11. Bug fixed: `/problems/index.json` raised `KeyError` for an empty difficulty.

## Deprecated, to delete in a follow-up

`catalog/directory.py`, `catalog/views.py` (move `_breadcrumbs` first),
`templates/catalog/{hub,subject,problems_directory}.html`,
`static/js/{question-bank-hub,problems-directory}.js`, `QuestionBankSitemap`,
two skipped tests in `test_question_bank.py`.
