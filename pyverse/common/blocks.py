"""Blocks shared by more than one content app.

Only genuinely cross-app blocks live here — `coding`, `quiz` and `labs` all want
the same editorial-approach shape. A block only one app renders stays in that
app (`lms/models.py`), because it carries that app's templates with it.
"""

from wagtail import blocks


class EditorialApproachBlock(blocks.StructBlock):
    """One editorially-approved solution approach (moved from `coding.models`)."""

    name = blocks.CharBlock(help_text='e.g. "Hash map, one pass".')
    description = blocks.RichTextBlock(required=False)
    time_complexity = blocks.CharBlock(required=False, label="Time complexity")
    space_complexity = blocks.CharBlock(required=False, label="Space complexity")
    is_optimal = blocks.BooleanBlock(
        required=False,
        default=False,
        help_text="Marks this approach as the intended optimal one.",
    )
    code = blocks.TextBlock(
        required=False,
        label="Code",
        help_text=(
            "Python for THIS approach, shown highlighted on the editorial page. "
            "Leave empty to show only the description."
        ),
    )
    pythonic_code = blocks.TextBlock(
        required=False,
        label="Pythonic version",
        help_text=(
            "Optional. The same approach written idiomatically, shown beside the "
            "plain code above. Leave empty when the code above is already idiomatic."
        ),
    )
    pythonic = blocks.RichTextBlock(
        required=False,
        label="Pythonic notes",
        help_text=(
            "Which Python idioms THIS approach's code uses and why they are the "
            "idiomatic choice (e.g. enumerate over range(len(...))). Shown in a "
            "callout under the code."
        ),
    )

    class Meta:
        icon = "code"
        label = "Editorial approach"
