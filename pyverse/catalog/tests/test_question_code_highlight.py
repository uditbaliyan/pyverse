"""Quiz code snippets are highlighted on the server, in every place they show."""

from types import SimpleNamespace

from django.template.loader import render_to_string

from pyverse.quiz.models import Question

CODE = "def f(x):\n    return '<b>' + str(x)\n"


def question(code=CODE):
    return Question(
        uid="mcq:demo-00000001", text="What does f(1) return?", code_snippet=code,
    )


def test_code_html_is_highlighted_and_escaped():
    html = str(question().code_html)
    assert '<span class="tok-k">def</span>' in html
    assert "<b>" not in html  # the snippet's own markup is escaped, never injected
    assert "&lt;b&gt;" in html


def test_no_snippet_means_no_html():
    assert question(code="").code_html == ""


def test_json_payload_carries_plain_and_highlighted_code():
    payload = question().to_json_dict()
    assert payload["code_snippet"] == CODE
    assert 'class="tok-' in payload["code_html"]


def test_practice_page_renders_highlighted_code():
    row = SimpleNamespace(
        q=question(), options=[], anchor="q1", number=1, correct_letter="A",
    )
    html = render_to_string("catalog/_question.html", {"row": row})
    assert 'class="pv-parsons__out code-block"' in html
    assert '<span class="tok-k">def</span>' in html
