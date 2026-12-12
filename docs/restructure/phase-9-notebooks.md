# Notebook challenges

`/notebooks/` and `/notebooks/<chapter>/<slug>/`, from `content/notebooks/`.

## Contract

A challenge is one JSON file: `chapter`, `slug`, `order`, `name`, `title` (the
problem statement), `constraints_html`, `cases_html`, `algorithm_html`, `prelude`
(helper module, read-only cell), `starter`, `test` (upstream unit test, verbatim),
`solution`, `source`. `pyverse/notebooks/data.py` validates it; a bad file fails
the build, like the playground libraries.

The page runs `[__name__ shim, prelude, your code, test]` through
`PyverseRuntime.notebook()`. The shim makes `if __name__ == "__main__": main()` in
the upstream tests fire. A test run passes when no cell raised.

## Importing

    uv run python manage.py import_icc_notebooks ~/src/interactive-coding-challenges \
        --chapter linked_lists --chapter stacks_queues

Re-importing overwrites the files. Upstream is Apache-2.0: keep the footer
attribution on each page and the `source` block in each file.

## Export

`/notebooks/` and every challenge are in `SITEMAPS["notebooks"]` and in
`freeze.seed_paths()`. Pages need `vendor/pyodide` and `vendor/codemirror`
(`utility/vendor_assets.py`) like the other runtime pages.

## Gaps

Importer skips challenges that import non-stdlib packages (`new_int` needs
`bitstring`) and repairs upstream skeletons that do not compile. The solution ships inside the page (static site): the gate
is a courtesy. Progress is `localStorage`, separate from the Practice store.
