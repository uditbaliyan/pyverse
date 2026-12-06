# Phase 7: content as files and controlled vocabularies

## Layout
- `content/items/problems/<slug>.toml`, `content/items/puzzles/<slug>.toml`, `content/items/quizzes/<slug>.toml`. One file per item. A quiz file holds its questions as `[[questions]]` (ordered children, each with its own frozen uid).
- `content/vocab/{patterns,techniques,companies}.toml`: `[[term]] name = "…"`, optional `variant_of`.
- Schema: `pyverse/catalog/contentfiles/schema.py` (frozen dataclasses, no pydantic). `uid`, `slug` and `subject` are explicit in every file. A field equal to its default is omitted. Unknown fields, wrong types and values outside a closed choice fail.
- `topic` / `drill_topic` are page keys (`practice/stack`, `drills/parsons/loops`): the page's URL path below the site root, the same key `apply_subject_mapping` uses, so they are unique.
- The committed files were exported from a database built from `content/site.json`, not from production. **Re-export from the real database with `--all` and diff before adopting** (see below).

## Commands
| Command | Purpose |
|---|---|
| `export_content_files [--dest] [--all] [--vocab]` | DB -> files. Mechanical, nothing edited. `--all` includes admin-created rows (the one-off bootstrap). Identical files are left alone; extra files are never deleted. |
| `check_content_files [--root]` | Validate without a database: unknown field, missing/duplicate uid, unknown subject (against `subject-mapping.toml`), unknown vocabulary term, bad uid/slug, MCQ without a correct choice. |
| `load_content_files [--root] [--dry-run] [--adopt]` | Files -> DB, upsert by uid, one transaction. |
| `vocab_report [--out]` | Writes `vocab-report.md`. Merges nothing. |

## Ownership (`source`)
New column `source` (`repo` | `admin`) on CodingProblem, ParsonsProblem, Quiz, Question. Default `admin`, so every existing row is protected. Files and the seeds (`seed_problems`, `seed_drills`) mark what they write `repo`.
- The loader never overwrites an `admin` row; it lists them. `--adopt` hands over admin rows that have a file (one-off, explicit).
- Retirement only touches `repo` rows. `seed_drills` now retires only `repo` puzzles and questions, which removes Phase 1's limitation (a reseed retiring admin-created items).
- A kind with no files retires nothing (an empty tree is never a mass retirement).
- A row is saved only when its exported form differs from the file, so a second load changes nothing (no `updated_at` churn).
- Slugs are never renamed by the loader (it errors); uids are not recomputed.

## Rolling out on the real database
1. Migrate (adds `source`, default `admin`).
2. `export_content_files --all --vocab --dest /tmp/real`; diff against `content/`. Differences are items edited in the admin since `site.json` was dumped.
3. Review `content/vocab/*.toml` and `vocab-report.md`; decide merges.
4. Commit the files, then `load_content_files --adopt --dry-run`, then without `--dry-run`. From then on `load_content_files` (no flag) keeps files and DB in step and never touches admin items.

## Not done here (needs the owner)
- **Tag merges.** `enumerate` / `Enumerate` is still two terms; the less-used one carries `variant_of`. After the owner decides: replace the spelling in the item files, delete the variant term, run `check_content_files`, then remove the read-side case grouping in `catalog/problems.py::_vocab` (keep the slug-collision error) and run `rebuild_content_index`.
- **Build paths.** `load_content_files` is not in the Makefile or `ci.yml` prepare sequence (needs approval). `test_committed_content_is_valid` already makes CI fail on an invalid tree.
- `source` and `library` vocabularies: no model field carries them yet.
