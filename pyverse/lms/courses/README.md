# Course packs

Whole courses written as Markdown, turned into Learn pages by one command.

```bash
uv run python manage.py seed_courses --list          # what is available
uv run python manage.py seed_courses --dry-run       # try it, change nothing
uv run python manage.py seed_courses                 # create what is missing
uv run python manage.py seed_courses --course dsa-python --update
```

- Existing pages are **skipped** unless you pass `--update`, so edits made in the
  CMS are never overwritten by accident.
- `--draft` creates unpublished pages for review; `--update` also keeps lessons
  in file order if you insert or rename one.
- The Learn index and the topic (matched by slug) are reused when they exist.

## Layout

```
courses/<course-slug>/
    course.toml
    01-first-lesson.md        # the number sets the reading order
    02-second-lesson.md
```

`course.toml`:

```toml
title = "My Course"
summary = "One paragraph shown on the course card."
difficulty = "intermediate"        # beginner | intermediate | advanced | all_levels
language = "Python"
hours = 4                          # estimated hours
order = 50                         # position inside the topic (lower first)
featured = false
topic = "python"                   # or { slug = "...", title = "...", icon = "code", color = "#3776AB" }
learn = ["What you will be able to do", "Another outcome"]
prerequisites = ["Optional list"]
```

## Writing a lesson

```markdown
---
title: Comprehensions
minutes: 18
---

Prose. `## Headings`, lists, **bold**, *italic*, `code` and [links](https://example.com).

```python
print("a highlighted example")      # shown, not runnable
```

```python run
print("the learner can run this")  # a notebook in the browser
```

::: tip A callout
Styles: info, tip, warning, danger, note. Title is optional.
:::

```python exercise
def double(x):
    # TODO
    pass


# tests
assert double(2) == 4
```

```python solution
def double(x):
    return x * 2
```
```

Rules worth knowing:

| Fence | Becomes | Notes |
|---|---|---|
| ` ```python ` | code example | add `file=name.py` for a filename; `skip` = never executed by tests |
| ` ```python run ` | notebook | adjacent `run` blocks are cells of **one** notebook |
| ` ```python exercise ` | notebook with starter code | must contain a `# tests` line, and be followed by a `solution` |
| ` ```mermaid ` | diagram | |

**Every notebook starts from a clean namespace in the browser**, so a `run` block
cannot use a name defined in an earlier one. Repeat the few lines it needs, or put
the pieces in adjacent `run` blocks so they share a notebook. The tests enforce this.

Code that cannot run in a browser (threads, processes, network) should be a plain
` ```python ` block, not `run`.

## Tests

```bash
uv run pytest pyverse/lms/tests/test_course_packs.py
```

It executes every example and notebook (each in a clean namespace), and checks every
exercise as *solution + tests*, so a lesson cannot ship with code that does not run
or an exercise nobody can solve. It also seeds every course into a test database
and renders every page.
