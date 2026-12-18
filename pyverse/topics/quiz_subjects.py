"""Quiz topics -> subject. Used for the top level of Quiz (subject -> topic -> questions).

Review the output once (`Counter(infer_subject(t.title) for t in topics)`),
then store the result in a `subject` field so it is editable in the CMS.
"""
from __future__ import annotations

RULES: list[tuple[str, tuple[str, ...]]] = [
    ("English", (
        "synonym", "antonym", "spotting error", "selecting word", "idiom",
        "phrase", "one word", "ordering of", "reading comprehension",
        "comprehension passage", "spelling", "vocabulary", "grammar",
        "preposition", "article", "tense", "voice", "speech", "sentence",
        "cloze", "substitution",
    )),
    ("Python Programming", (
        "python", "inheritance", "decorator", "generator", "iterator", "list",
        "dict", "tuple", "set", "string", "loop", "function", "class",
        "exception", "file", "module", "lambda", "comprehension", "operator",
        "variable", "data type", "oop", "recursion", "sorting", "stack",
    )),
]
DEFAULT = "General"


def infer_subject(title: str) -> str:
    t = title.lower()
    for subject, keys in RULES:
        if any(k in t for k in keys):
            return subject
    return DEFAULT
