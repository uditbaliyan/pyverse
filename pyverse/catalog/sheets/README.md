# Problem sheets

One TOML file per sheet. The file name is the sheet's slug (`warmup.toml` is served at
`/problems/list/warmup/`). The order of `uids` is the order of the sheet.

```toml
title = "Warm-up"
description = "Short text shown on the sheet page."
uids = ["problem:two-sum", "problem:valid-parentheses"]
```

Every uid must be a published problem in the content index. Unknown fields, a missing
title, duplicate uids and unknown or retired uids fail the build with every problem
listed. Run `manage.py check_sheets` to validate without building.
