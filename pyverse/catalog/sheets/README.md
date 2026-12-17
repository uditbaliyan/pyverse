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

## Optional fields (the sheet's own page)

```toml
channel = "NeetCode"            # YouTube channel searched for a question with no video
[[links]]                       # resources shown as buttons under the title (https only)
label = "Grind 75 on Tech Interview Handbook"
url = "https://www.techinterviewhandbook.org/grind75"
[videos]                        # a curated video per question; beats the search
"problem:two-sum" = "https://www.youtube.com/watch?v=..."
```

Each question on the sheet page has **Practice** (its `/problems/<slug>/` page) and **Video**:
the curated link if the sheet has one in `[videos]`, otherwise a YouTube search for
`<question title> <channel>` (`<title> python` without a channel). Keys in `[videos]` must be
uids of the sheet and values https YouTube URLs; `links` must be https. Anything else raises
`SheetError`. Only links that were checked belong in `links`/`[videos]`; `utility/check_export.py`
rejects exported pages that mention `neetcode.io` (its PLACEHOLDERS list).

