"""The Pythonic-smell linter that guards the code shown on editorial pages."""

from __future__ import annotations

import pytest

from pyverse.catalog.contentfiles.pythonic import smells_in
from pyverse.catalog.contentfiles.pythonic import unknown_names_in_notes


def rules(code: str) -> list[str]:
    return [smell.rule for smell in smells_in(code)]


SMELLS = {
    "PY001": "def f(xs):\n    for i in range(len(xs)):\n        print(xs[i])\n",
    "PY002": "def f(x):\n    return x == None\n",
    "PY003": "def f(xs):\n    return len(xs) == 0\n",
    "PY004": "def f(d):\n    for k in d.keys():\n        print(k)\n",
    "PY005": "def f(xs):\n    sum = 0\n    return sum\n",
    "PY006": "def f(a, b):\n    t = a\n    a = b\n    b = t\n    return a, b\n",
    "PY007": (
        "def f(xs):\n    d = {}\n    for x in xs:\n        if x in d:\n"
        "            d[x] += 1\n        else:\n            d[x] = 1\n"
    ),
    "PY008": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n",
    "PY009": (
        "def f(x):\n    if x:\n        return True\n    else:\n        return False\n"
    ),
    "PY010": "def f(x):\n    return type(x) == int\n",
    "PY011": "def f(x, seen=[]):\n    return seen\n",
    "PY012": "def f(myValue):\n    return myValue\n",
    "PY013": "def f(n):\n    return range(0, n)\n",
}

EXTRA_SMELLS = [
    ("PY002", "def f(x):\n    return x != True\n"),
    ("PY003", "def f(xs):\n    if len(xs):\n        return 1\n"),
    ("PY004", "def f(d, k):\n    return k in d.keys()\n"),
    ("PY005", "def f(list):\n    return list\n"),
    (
        "PY008",
        (
            "def f(xs):\n    out = []\n    for x in xs:\n        if x:\n"
            "            out.append(x)\n"
        ),
    ),
]


@pytest.mark.parametrize(
    ("rule", "code"),
    [*SMELLS.items(), *EXTRA_SMELLS],
)
def test_each_smell_is_reported(rule, code):
    assert rule in rules(code)


@pytest.mark.parametrize(
    "code",
    [
        # the index is needed to write, so enumerate would not help
        "def f(xs):\n    for i in range(len(xs)):\n        xs[i] += 1\n",
        "def f(xs):\n    for i in range(len(xs)):\n        xs[i - 1] = xs[i]\n",
        # appending to a list that is not freshly created, or with extra work
        "def f(xs, out):\n    for x in xs:\n        out.append(x)\n",
        (
            "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n"
            "        out.append(x)\n    return out\n"
        ),
        "def f(xs):\n    g = {}\n    for x in xs:\n        g[x % 2].append(x)\n",
        # idiomatic spellings
        "def f(xs):\n    return not xs\n",
        "def f(a, b):\n    a, b = b, a\n    return a, b\n",
        "def f(x):\n    return x is None\n",
        "def f(n):\n    return range(n)\n",
        "def f(xs):\n    return [x for x in xs if x]\n",
    ],
)
def test_idiomatic_code_is_left_alone(code):
    assert smells_in(code) == []


def test_unparseable_code_is_one_smell_not_a_crash():
    (smell,) = smells_in("def f(:\n")
    assert smell.rule == "PY000"


def test_smells_are_ordered_by_line():
    code = "def f(xs):\n    sum = 0\n    return xs == None\n"
    lines = [smell.line for smell in smells_in(code)]
    assert lines == sorted(lines)
    assert str(smells_in(code)[0]).startswith("line 2: PY005")


def test_notes_may_only_name_what_the_code_contains():
    code = "for i, x in enumerate(xs):\n    a, b = b, a\n"
    ok = "<p><code>enumerate</code> and <code>a, b = b, a</code></p>"
    assert unknown_names_in_notes(ok, code) == []
    bad = "<p><code>zip</code> and <code>enumerate</code></p>"
    assert unknown_names_in_notes(bad, code) == ["zip"]


def test_notes_may_refer_to_either_version_of_the_code():
    plain = "for i in range(3):\n    pass\n"
    pythonic = "for x in xs:\n    pass\n"
    notes = "<p><code>range</code> became <code>xs</code></p>"
    assert unknown_names_in_notes(notes, plain, pythonic) == []
    assert unknown_names_in_notes(notes, plain) == ["xs"]


def test_entities_in_notes_are_decoded_before_matching():
    notes = "<p><code>a &lt; b</code></p>"
    assert unknown_names_in_notes(notes, "ok = a < b\n") == []
