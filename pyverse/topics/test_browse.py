from pyverse.topics.browse import (
    DSA, PYTHON_BASICS, Tile, browse_context, group_by, group_by_section, single,
)
from pyverse.topics.quiz_subjects import infer_subject


def T(title, n=1):
    return Tile(title, f"/x/{title}/", n)


def test_sections_ordered_and_unknown_goes_last():
    g = group_by_section([T("Stack"), T("Control Flow & Loops"), T("Warm-up"), T("Mystery")])
    assert [x.title for x in g] == [PYTHON_BASICS, DSA, "More"]
    assert [t.title for t in g[0].tiles] == ["Warm-up", "Control Flow & Loops"]


def test_group_by_keeps_first_seen_order():
    g = group_by([T("b"), T("a"), T("c")], key=lambda t: "x" if t.title != "c" else "y")
    assert [x.title for x in g] == ["x", "y"]


def test_context_meta_and_filter_threshold():
    ctx = browse_context(title="t", crumbs=[("Home", "/")], groups=single([T(str(i), 2) for i in range(13)]),
                         item_noun="questions")
    assert ctx["meta"] == "13 topics · 26 questions" and ctx["show_filter"]


def test_infer_subject():
    assert infer_subject("Synonyms") == "English"
    assert infer_subject("Inheritance") == "Python Programming"
    assert infer_subject("Zzz") == "General"
