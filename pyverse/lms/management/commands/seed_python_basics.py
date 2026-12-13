"""
Seed "Programming Fundamentals with Python" into the PyVerse Wagtail LMS and
print a coverage report of which LMS features were used.

Install : pyverse/lms/management/commands/seed_python_basics.py
          (needs __init__.py in management/ and management/commands/)
Run     : python manage.py seed_python_basics [--dry-run] [--update] [--draft]
                                              [--no-objects] [--export DIR]

Builds  : [Index] > [Track] > Course > [Module x8] > Lesson x24, each lesson with
          objectives, takeaways, common mistakes, tags/difficulty, 3 quiz
          questions, 4 flashcards and (most lessons) a coding challenge with
          starter code, hints, tests and a solution.
Adapts  : page/snippet models are found by class name, fields by alias, and each
          extra (quiz, flashcards, challenge) is attached by whatever link exists
          (FK from the object, M2M, StreamField chooser block, inline child).
          Anything that cannot be stored is rendered inline in the lesson body,
          so no content is lost. Every extra runs in its own savepoint.
Safe    : idempotent (skips existing slugs unless --update), atomic,
          --dry-run runs everything then rolls back.
"""

import html
import json
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from django.apps import apps
from django.core.exceptions import FieldDoesNotExist
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import models
from django.db import transaction
from django.utils.text import slugify
from wagtail.blocks import ListBlock
from wagtail.blocks import RichTextBlock
from wagtail.blocks import StructBlock
from wagtail.fields import StreamField
from wagtail.models import Page
from wagtail.models import Site
from wagtail.rich_text import RichText

# ───────────────────────── CONFIG ─────────────────────────
# Page models: class name (any app) or "app_label.ClassName". index/track/module optional.
MODELS = {
    "index": "LMSIndexPage",
    "track": "TrackPage",
    "module": "ModulePage",
    "course": "CoursePage",
    "lesson": "LessonPage",
}
# Non-page models for extras: candidate class names, searched in OBJ_APPS.
OBJECTS = {
    "question": ("Question", "QuizQuestion", "MCQ", "MCQQuestion"),
    "flashcard": ("Flashcard", "FlashCard", "Card"),
    "challenge": (
        "Challenge",
        "CodingChallenge",
        "Problem",
        "CodingProblem",
        "Exercise",
    ),
}
OBJ_APPS = ("quiz", "coding", "lms", "topics")

# Page field aliases: first existing concrete field wins.
FIELDS = {
    "summary": ("summary", "intro", "description", "excerpt", "subtitle", "tagline"),
    "body": ("body", "content", "lesson_body", "text"),
    "minutes": (
        "estimated_minutes",
        "duration_minutes",
        "minutes",
        "duration",
        "reading_time",
    ),
    "level": ("level", "difficulty"),
    "kind": ("course_type", "kind", "type"),
    "objectives": ("objectives", "learning_objectives", "outcomes", "goals"),
    "takeaways": ("takeaways", "key_takeaways", "summary_points"),
    "mistakes": ("common_mistakes", "mistakes", "pitfalls"),
    "tags": ("tags", "topics"),
    "module": ("module", "section", "chapter", "unit"),
}
# Aliases on the extra objects.
OBJ = {
    "question": dict(
        prompt=("prompt", "question", "text", "title", "statement", "body"),
        options=("options", "choices", "answers"),
        answer=(
            "correct",
            "answer",
            "correct_answer",
            "correct_index",
            "correct_option",
            "correct_choice",
        ),
        explanation=("explanation", "rationale", "feedback"),
        difficulty=("difficulty", "level"),
        tags=("tags", "topics"),
    ),
    "flashcard": dict(
        front=("front", "question", "prompt", "term", "text"),
        back=("back", "answer", "definition", "explanation"),
        tags=("tags", "topics"),
    ),
    "challenge": dict(
        title=("title", "name"),
        slug=("slug",),
        statement=("statement", "description", "prompt", "body", "text"),
        starter=("starter_code", "starter", "initial_code", "template"),
        solution=("solution", "solution_code", "reference_solution"),
        tests=("tests", "test_cases", "testcases", "test_code"),
        hints=("hints",),
        function=("function_name", "entrypoint", "fn_name"),
        difficulty=("difficulty", "level"),
        tags=("tags", "topics"),
    ),
}
RICH_BLOCKS = (
    "rich_text",
    "richtext",
    "paragraph",
    "text",
    "html",
    "content",
    "markdown",
)
CODE_BLOCKS = ("code", "code_block", "python", "snippet")
CODE_KEYS, LANG_KEYS = ("code", "source", "text", "content"), ("language", "lang")
OPT_TEXT = ("text", "label", "option", "content", "title", "answer", "value", "body")
# kwargs for required fields this script doesn't know: {"question": {"topic": 1}, "lesson": {...}}
EXTRA = {}

TRACK = ("Python", "python", "Learn Python from first print() to real projects.")
COURSE = dict(
    title="Programming Fundamentals with Python",
    slug="programming-fundamentals-python",
    summary=(
        "Zero to confident beginner in 24 lessons: setup, variables, control flow, data structures, "
        "functions, recursion, errors, testing, files, JSON/CSV, classes and a capstone. "
        "Every lesson has quizzes, flashcards and a coding challenge."
    ),
    tags=["python", "programming", "fundamentals", "beginner"],
    obj=[
        "Write, run and debug small Python programs",
        "Model data with strings, lists, tuples, sets and dicts",
        "Control flow with conditions, loops and recursion",
        "Organise code with functions, modules and classes",
        "Handle errors, test your code and work with files, JSON and CSV",
    ],
)
COURSE_MD = r"""
A hands-on introduction to programming using Python 3. No prior experience needed: every lesson is a short idea, runnable code, a quiz, flashcards and a coding challenge.

## What you will learn

- Read and write Python programs line by line
- Store and transform data with strings, lists, tuples, sets and dicts
- Control flow with `if`, `while`, `for` and recursion
- Organise code with functions, modules and classes
- Handle errors, test your code, and work with files, JSON and CSV

## How to use this course

Type every example yourself, change one thing, and predict the result before running it. Then do the quiz, the flashcards and the challenge without looking back.
"""

# ───────────────────────── CONTENT ─────────────────────────
# Each lesson is a tuple: title, minutes, summary, markdown body.
LESSONS = [
    (
        "Hello, World: How Programs Run",
        15,
        "Write and run your first Python program and learn what print, strings and comments are.",
        r"""
A program is a list of instructions a computer follows from top to bottom. Python reads your file line by line and runs each statement in order.

```python
print("Hello, world!")
print("Python runs me line by line.")
```

`print()` is a **function** that shows text on screen. Text inside quotes is a **string**. Anything after `#` is a comment and is ignored by Python.

```python
# this line does nothing
print(2 + 3)  # 5
```

When something is wrong Python stops and shows a **traceback**. Read the last line first: it names the error and the line number.

## Practice

Print your name, then your favourite number on the next line. Then break the program on purpose (delete a closing quote) and read the error message.
""",
    ),
    (
        "Variables and Data Types",
        20,
        "Name values with variables and meet int, float, str and bool, plus type conversion.",
        r"""
A **variable** is a name that refers to a value. `=` assigns; it does not mean "equals".

```python
age = 21
price = 19.99
name = "Asha"
is_student = True
print(type(age), type(price), type(name), type(is_student))
```

The four core types are `int`, `float`, `str` and `bool`. Use `snake_case` names, no spaces, and never start with a digit. Convert between types with `int()`, `float()` and `str()`.

```python
count = "5"
total = int(count) + 1
print(total)  # 6
```

## Practice

Store your birth year in a variable, compute your age, and print `I am N years old`.
""",
    ),
    (
        "Numbers and Operators",
        20,
        "Arithmetic, floor division, modulo, powers, augmented assignment and float surprises.",
        r"""
Python has `+ - * / // % **`. `/` always gives a float, `//` is floor division, `%` is the remainder.

```python
print(7 / 2)    # 3.5
print(7 // 2)   # 3
print(7 % 2)    # 1
print(2 ** 10)  # 1024
x = 10
x += 5
print(x)        # 15
```

Operator order follows maths: `**`, then `* / // %`, then `+ -`. Use parentheses to be explicit. Floats are binary approximations:

```python
print(0.1 + 0.2)           # 0.30000000000000004
print(round(0.1 + 0.2, 2)) # 0.3
print(divmod(17, 5))       # (3, 2)
```

## Practice

Convert 3725 seconds into hours, minutes and seconds using only `//` and `%`.
""",
    ),
    (
        "Strings",
        25,
        "Index, slice and transform text with string methods; strings are immutable.",
        r"""
A string is a sequence of characters. Index from 0, or from the end with negatives; slice with `[start:stop:step]`.

```python
s = "Python"
print(s[0], s[-1])   # P n
print(s[1:4])        # yth
print(s[::-1])       # nohtyP
print(s.upper(), len(s))
```

Common methods return **new** strings, because strings cannot be changed in place.

```python
print("  hi  ".strip())
print("a,b,c".split(","))
print("-".join(["x", "y"]))
print("banana".replace("a", "o"))
print("py" in "python")  # True
```

## Practice

Turn `"  Hello, World  "` into `"dlrow olleh"` using strip, lower, replace and a slice.
""",
    ),
    (
        "Input and Formatted Output",
        20,
        "Read user input and build output with f-strings and format specifiers.",
        r"""
`input()` shows a prompt and always returns a **string**. Convert it before doing maths.

```python
name = input("Name? ")
age = int(input("Age? "))
print(f"{name} will be {age + 1} next year")
```

An **f-string** evaluates expressions inside `{}`. Add a format spec after a colon.

```python
pi = 3.14159
print(f"{pi:.2f}")       # 3.14
print(f"{1234567:,}")    # 1,234,567
print(f"{7:03d}")        # 007
print(f"{'left':<8}|")   # left    |
```

## Practice

Ask for a bill amount and a tip percentage, then print the tip and total to 2 decimals.
""",
    ),
    (
        "Booleans and Comparisons",
        20,
        "Compare values, combine conditions with and/or/not, and learn truthiness.",
        r"""
Comparisons produce `True` or `False`: `== != < <= > >=`. Combine with `and`, `or`, `not`. Python allows chained comparisons.

```python
x = 7
print(x > 3 and x < 10)  # True
print(3 < x < 10)        # True
print(not x == 7)        # False
```

`==` compares; `=` assigns. Every value has a **truthiness**: zero, empty containers, `""` and `None` are falsy, everything else is truthy.

```python
print(bool(0), bool(""), bool([]), bool("0"))  # False False False True
```

## Practice

Write one expression that is `True` for leap years (divisible by 4, except centuries unless divisible by 400). Test 1900, 2000 and 2024.
""",
    ),
    (
        "Conditionals: if, elif, else",
        20,
        "Branch your program with if/elif/else and conditional expressions.",
        r"""
Indentation is part of Python's syntax: the indented block runs only when the condition holds. Conditions are checked top to bottom and the first match wins.

```python
score = 72
if score >= 90:
    grade = "A"
elif score >= 75:
    grade = "B"
elif score >= 60:
    grade = "C"
else:
    grade = "F"
print(grade)  # C
```

For a simple choice between two values use a conditional expression.

```python
n = 8
label = "even" if n % 2 == 0 else "odd"
print(label)
```

## Practice

Read a number. Print `FizzBuzz` if divisible by 3 and 5, `Fizz` if by 3, `Buzz` if by 5, otherwise the number.
""",
    ),
    (
        "while Loops",
        20,
        "Repeat work while a condition holds, with break and continue.",
        r"""
A `while` loop repeats as long as its condition is true. Make sure something inside changes the condition, or it never ends.

```python
n = 5
while n > 0:
    print(n)
    n -= 1
print("liftoff")
```

`break` leaves the loop; `continue` skips to the next iteration. `while True` plus `break` is the standard way to keep asking until input is valid.

```python
while True:
    text = input("Type q to quit: ")
    if text == "q":
        break
    print("you typed", text)
```

## Practice

Sum the digits of a positive integer using `while`, `%` and `//` (1234 gives 10).
""",
    ),
    (
        "for Loops and range()",
        25,
        "Iterate over sequences, use range and enumerate, and nest loops.",
        r"""
`for` walks over any iterable. `range(start, stop, step)` generates numbers and excludes `stop`.

```python
for i in range(3):
    print(i)             # 0 1 2
for ch in "abc":
    print(ch)
for i in range(2, 10, 3):
    print(i)             # 2 5 8
for i, ch in enumerate("hey", start=1):
    print(i, ch)
```

Loops can nest; the inner loop runs fully for every step of the outer one.

```python
for row in range(1, 4):
    for col in range(1, 4):
        print(row * col, end=" ")
    print()
```

## Practice

Print the multiplication table of a number, then a right triangle of stars with a given height.
""",
    ),
    (
        "Lists",
        30,
        "Store ordered, mutable collections; slice, mutate, sort and build lists with comprehensions.",
        r"""
Lists are ordered and **mutable**.

```python
nums = [3, 1, 2]
nums.append(5)
nums.insert(0, 9)
nums.remove(1)
print(nums)                    # [9, 3, 2, 5]
print(sorted(nums), nums[1:3], len(nums))
```

A **list comprehension** builds a list in one expression.

```python
squares = [n * n for n in range(5)]
evens = [n for n in range(10) if n % 2 == 0]
print(squares, evens)
```

Assignment never copies a list; two names can point at the same one.

```python
a = [1, 2]
b = a
b.append(3)
print(a)         # [1, 2, 3]
c = a.copy()
```

## Practice

Find the largest and the second largest value in a list without using `max()` or `sorted()`.
""",
    ),
    (
        "Tuples and Sets",
        20,
        "Use immutable tuples, unpacking, and sets for uniqueness and fast membership.",
        r"""
A **tuple** is an immutable sequence, good for fixed groups of values. **Unpacking** splits one into names.

```python
point = (3, 4)
x, y = point
a, b = 1, 2
a, b = b, a        # swap
print(x, y, a, b)
```

A **set** holds unique, unordered items and supports maths-style operations and fast `in` checks.

```python
seen = {1, 2, 2, 3}
print(seen)                              # {1, 2, 3}
print({1, 2} | {2, 3}, {1, 2} & {2, 3}, {1, 2} - {2, 3})
print(2 in seen)
```

## Practice

Remove duplicates from a list while keeping the original order.
""",
    ),
    (
        "Dictionaries",
        30,
        "Map keys to values, iterate with items(), and count things.",
        r"""
A **dict** maps keys to values. Lookups are fast; keys must be immutable.

```python
user = {"name": "Asha", "age": 21}
user["city"] = "Delhi"
print(user.get("email", "n/a"))
for key, value in user.items():
    print(key, value)
```

Counting is the classic dict pattern.

```python
counts = {}
for ch in "banana":
    counts[ch] = counts.get(ch, 0) + 1
print(counts)   # {'b': 1, 'a': 3, 'n': 2}
```

`user["email"]` raises `KeyError` for a missing key; `.get()` returns a default instead.

## Practice

Count word frequencies in a sentence and print the most common word.
""",
    ),
    (
        "Functions",
        30,
        "Define reusable code with parameters, defaults, return values and docstrings.",
        r"""
A function packages code under a name. `return` sends a value back; without it a function returns `None`.

```python
def greet(name, punctuation="!"):
    return f"Hello, {name}{punctuation}"

print(greet("Asha"))
print(greet("Asha", punctuation="?"))
```

Return several values as a tuple and unpack them.

```python
def stats(nums):
    return min(nums), max(nums), sum(nums) / len(nums)

lo, hi, avg = stats([4, 8, 6])
print(lo, hi, avg)
```

Keep functions small, name them as verbs, and do one thing each.

## Practice

Write `is_prime(n)`, then `primes_up_to(n)` that reuses it.
""",
    ),
    (
        "Scope and Common Function Pitfalls",
        20,
        "Understand local vs global names and the mutable default argument trap.",
        r"""
Names assigned inside a function are **local**; they do not change globals of the same name.

```python
total = 0

def add(n):
    total = n       # new local variable

add(5)
print(total)        # 0
```

Default values are created **once**, when the function is defined. A mutable default is shared across calls.

```python
def bad(item, bucket=[]):
    bucket.append(item)
    return bucket

print(bad(1), bad(2))   # [1, 2] [1, 2]

def good(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket
```

## Practice

Predict the output of `print(good(1), good(2))` and of `print(bad(3))` after the lines above, then run to check.
""",
    ),
    (
        "Errors and Exceptions",
        25,
        "Handle failures with try/except/else/finally and raise your own errors.",
        r"""
Exceptions signal that something went wrong. Catch **specific** exceptions you can handle.

```python
try:
    n = int(input("Number: "))
    print(10 / n)
except ValueError:
    print("not a number")
except ZeroDivisionError:
    print("cannot divide by zero")
else:
    print("ok")
finally:
    print("done")
```

`else` runs only when nothing was raised; `finally` always runs. Raise your own when input breaks a rule.

```python
def set_age(age):
    if age < 0:
        raise ValueError("age must be >= 0")
    return age
```

Avoid a bare `except:`; it hides bugs.

## Practice

Write `ask_int(prompt)` that keeps asking until the user enters a valid integer.
""",
    ),
    (
        "Working with Files",
        25,
        "Read and write text files with open() and pathlib.",
        r"""
Always open files with `with`, which closes them for you. Modes: `r` read, `w` write (overwrites), `a` append.

```python
with open("notes.txt", "w", encoding="utf-8") as f:
    f.write("line 1\nline 2\n")

with open("notes.txt", encoding="utf-8") as f:
    for line in f:
        print(line.rstrip())
```

`pathlib` gives a tidier API for simple cases.

```python
from pathlib import Path

p = Path("notes.txt")
print(p.read_text(encoding="utf-8").splitlines())
print(p.exists(), p.suffix)
```

In the PyVerse browser labs the file system is virtual and resets on reload.

## Practice

Write a function that returns the number of lines and words in a text file.
""",
    ),
    (
        "Modules and the Standard Library",
        20,
        "Import code, use math, random and datetime, and write your own module.",
        r"""
A **module** is a `.py` file. `import` makes its names available.

```python
import math
import random
from datetime import date

print(math.sqrt(16), math.pi)
print(random.choice(["a", "b"]), random.randint(1, 6))
print(date.today().year)
```

Your own file works the same way. Guard script-only code so importing does not run it.

```python
def main():
    print("running as a script")

if __name__ == "__main__":
    main()
```

Third-party packages install with `pip` inside a virtual environment: `python -m venv .venv`.

## Practice

Create `dice.py` with `roll(sides=6)` and import it from a second file to roll three dice.
""",
    ),
    (
        "Capstone: Number Guessing Game",
        40,
        "Combine loops, conditionals, input, functions, errors and files in one project.",
        r"""
Time to combine everything. This is the minimal version; read it, run it, then improve it.

```python
import random

secret = random.randint(1, 100)
tries = 0
while True:
    guess = int(input("Guess 1-100: "))
    tries += 1
    if guess < secret:
        print("higher")
    elif guess > secret:
        print("lower")
    else:
        print(f"Got it in {tries} tries")
        break
```

## Practice

Extend it step by step:

- Validate input with `try/except` so letters do not crash the game
- Limit the player to 7 attempts
- Wrap the game in `play()` and add a replay loop
- Save the best score to a file and show it at start
""",
    ),
]


# ── six new lessons (same tuple shape: title, minutes, summary, markdown) ──
NEW_LESSONS = [
    (
        "Setting Up Python and the REPL",
        15,
        "Check your install, use the interactive REPL, run scripts, and meet virtual environments.",
        r"""
Python runs in two ways: the **REPL**, an interactive prompt that evaluates one line at a time, and **scripts**, files you run from the terminal.

```python
# In the terminal:
#   python3 --version      shows the installed version
#   python3                opens the REPL (leave with exit() or Ctrl-D)
#   python3 hello.py       runs a script file
print(2 + 2)
```

Use the REPL to experiment and scripts for anything you want to keep. Each project should get its own **virtual environment** so its packages stay isolated: `python3 -m venv .venv`, then activate it.

Built-in helpers explain anything in place:

```python
print(type(3.0))
print(dir("abc")[:3])
help(len)
```

In PyVerse labs everything runs in your browser, so there is nothing to install.

## Practice

Start the REPL (or open a lab), compute `365 * 24`, then read the docs for `str.upper` with `help(str.upper)`.
""",
    ),
    (
        "Sorting and Searching Basics",
        25,
        "Sort with sorted() and key functions, then implement linear and binary search.",
        r"""
`sorted()` returns a **new** sorted list; `list.sort()` sorts **in place** and returns `None`. A `key` function decides what to compare, and sorting is stable.

```python
nums = [5, 2, 9, 1]
print(sorted(nums))                       # [1, 2, 5, 9]
nums.sort(reverse=True)
print(nums)                               # [9, 5, 2, 1]
words = ["pear", "fig", "banana"]
print(sorted(words, key=len))             # ['fig', 'pear', 'banana']
people = [("Asha", 30), ("Ravi", 25)]
print(sorted(people, key=lambda p: p[1]))
```

A `lambda` is a tiny anonymous function. **Linear search** checks items one by one; **binary search** halves a *sorted* range each step.

```python
def linear_search(items, target):
    for i, item in enumerate(items):
        if item == target:
            return i
    return -1

def binary_search(items, target):
    lo, hi = 0, len(items) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if items[mid] == target:
            return mid
        if items[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

data = [1, 3, 5, 7, 9]
print(linear_search(data, 7), binary_search(data, 7))  # 3 3
```

## Practice

Sort a list of words by length, then alphabetically for ties (hint: the key can return a tuple).
""",
    ),
    (
        "Recursion",
        25,
        "Solve problems by having a function call itself, with base cases, the call stack and memoisation.",
        r"""
A **recursive** function solves a problem by calling itself on a smaller version. It needs a **base case** that stops the calls.

```python
def factorial(n):
    if n <= 1:                    # base case
        return 1
    return n * factorial(n - 1)   # recursive case

print(factorial(5))  # 120
```

Each call waits on the **call stack** for the next one; Python allows roughly 1000 nested calls before raising `RecursionError`.

```python
def countdown(n):
    if n == 0:
        print("liftoff")
        return
    print(n)
    countdown(n - 1)

countdown(3)
```

Naive recursion can repeat work. `lru_cache` remembers results (memoisation).

```python
from functools import lru_cache

@lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)

print(fib(40))  # 102334155
```

To handle nested data, check types with `isinstance`:

```python
print(isinstance([1], list), isinstance(3, list))  # True False
```

## Practice

Write `sum_digits(n)` recursively, then `power(base, exp)` for non-negative `exp`.
""",
    ),
    (
        "Debugging and Testing",
        25,
        "Reproduce and isolate bugs, use assert and print debugging, and write small tests.",
        r"""
Debugging is a loop: **reproduce** the bug, **isolate** where it happens, form a **hypothesis**, change one thing, and re-test. Print values, read the traceback bottom-up, and use `breakpoint()` to pause in the debugger.

`assert` states what must be true and raises `AssertionError` otherwise, which makes it a tiny test.

```python
def average(nums):
    return sum(nums) / len(nums)

assert average([2, 4, 6]) == 4
assert average([5]) == 5
print("tests passed")
```

Test **edge cases**: empty, one item, negatives, large inputs. Here the empty list would crash, so decide the behaviour and encode it.

```python
def average(nums):
    if not nums:
        return None
    return sum(nums) / len(nums)

def test_average():
    assert average([1, 2, 3]) == 2
    assert average([]) is None

test_average()
print("ok")
```

When you fix a bug, add a test that would have caught it so it never returns.

## Practice

Write three tests for `max_of(nums)` including an empty list and a list with negative numbers, then implement it.
""",
    ),
    (
        "Working with JSON and CSV",
        25,
        "Convert Python data to and from JSON, and read and write CSV tables.",
        r"""
**JSON** is the standard text format for structured data. `dumps`/`loads` work with strings; `dump`/`load` work with files.

```python
import json

data = {"name": "Asha", "scores": [90, 85], "active": True}
text = json.dumps(data, indent=2)
print(text)
back = json.loads(text)
print(back["scores"][0])  # 90
```

**CSV** stores tables as text. `DictReader` gives each row as a dict. Every value is a **string**, so convert numbers yourself.

```python
import csv
import io

raw = "name,qty,price\npen,3,1.5\nbook,1,12\n"
for row in csv.DictReader(io.StringIO(raw)):
    print(row["name"], int(row["qty"]) * float(row["price"]))

out = io.StringIO()
writer = csv.writer(out)
writer.writerow(["a", "b"])
writer.writerow([1, 2])
print(out.getvalue())
```

With real files open them with `newline=""` for CSV and `encoding="utf-8"` for JSON.

## Practice

Load a JSON list of users and print the names of those older than 18, then write the same users to a CSV file.
""",
    ),
    (
        "Classes and Objects",
        30,
        "Model things with classes, instances, methods, __init__, __repr__ and dataclasses.",
        r"""
A **class** is a blueprint; an **object** (instance) is something built from it. `__init__` sets up a new instance, and `self` is the instance a method works on.

```python
class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.balance += amount

    def __repr__(self):
        return f"Account({self.owner!r}, {self.balance})"

acct = Account("Asha", 100)
acct.deposit(50)
print(acct)  # Account('Asha', 150)
```

Data in an object are **attributes**; functions on it are **methods**. For plain data holders, `@dataclass` writes `__init__`, `__repr__` and `__eq__` for you.

```python
from dataclasses import dataclass

@dataclass
class Point:
    x: int
    y: int

print(Point(1, 2))                 # Point(x=1, y=2)
print(Point(1, 2) == Point(1, 2))  # True
```

## Practice

Create a `Rectangle(width, height)` with `area()` and `perimeter()` methods, then a `__repr__`.
""",
    ),
]

# ── course structure: module title -> lesson titles in order ──
MODULES = [
    (
        "Getting Started",
        [
            "Setting Up Python and the REPL",
            "Hello, World: How Programs Run",
            "Variables and Data Types",
            "Numbers and Operators",
        ],
    ),
    ("Text and Input", ["Strings", "Input and Formatted Output"]),
    (
        "Decisions and Loops",
        [
            "Booleans and Comparisons",
            "Conditionals: if, elif, else",
            "while Loops",
            "for Loops and range()",
        ],
    ),
    (
        "Data Structures",
        ["Lists", "Sorting and Searching Basics", "Tuples and Sets", "Dictionaries"],
    ),
    ("Functions", ["Functions", "Scope and Common Function Pitfalls", "Recursion"]),
    ("Writing Robust Code", ["Errors and Exceptions", "Debugging and Testing"]),
    (
        "Files and Modules",
        [
            "Working with Files",
            "Working with JSON and CSV",
            "Modules and the Standard Library",
        ],
    ),
    ("Objects and Capstone", ["Classes and Objects", "Capstone: Number Guessing Game"]),
]
BY_TITLE = {lesson[0]: lesson for lesson in LESSONS + NEW_LESSONS}

# ── per-lesson extras ──
EXTRAS = {}


def C(title, fn, statement, starter, solution, tests, hints, pat="", diff="easy"):
    """Coding challenge. tests: (args_tuple, expected) or a raw statement string."""
    return dict(
        title=title,
        fn=fn,
        statement=statement,
        starter=starter,
        solution=solution,
        tests=tests,
        hints=hints,
        pat=pat,
        diff=diff,
    )


def X(title, diff, tags, obj, take, mist, quiz, cards, ch=None):
    EXTRAS[title] = dict(
        diff=diff,
        tags=tags,
        obj=obj,
        take=take,
        mist=mist,
        quiz=quiz,
        cards=cards,
        ch=ch,
    )


def tests_src(ch):
    out = []
    for t in ch["tests"]:
        if isinstance(t, str):
            out.append(t)
        else:
            args, exp = t
            out.append(f"assert {ch['fn']}({', '.join(map(repr, args))}) == {exp!r}")
    return out


X(
    "Setting Up Python and the REPL",
    "easy",
    ["setup", "tooling"],
    [
        "Run Python in the REPL and as a script",
        "Check your installed version",
        "Explain why virtual environments exist",
    ],
    [
        "The REPL is for experiments, scripts are for keeping code",
        "Use one virtual environment per project",
        "`help()` and `dir()` explain anything in place",
    ],
    [
        "Running `python` when only `python3` exists",
        "Installing packages globally instead of in a venv",
    ],
    [
        (
            "Which mode is best for trying one expression quickly?",
            ["A script file", "The REPL", "A virtual environment", "A module"],
            1,
            "The REPL evaluates each line immediately.",
        ),
        (
            "What does `python3 hello.py` do?",
            [
                "Opens the REPL",
                "Installs hello",
                "Runs the file as a script",
                "Checks syntax only",
            ],
            2,
            "It executes the file from top to bottom.",
        ),
        (
            "Why create a virtual environment?",
            [
                "To make Python faster",
                "To isolate a project's packages",
                "To compile code",
                "To enable f-strings",
            ],
            1,
            "Each project gets its own dependencies.",
        ),
    ],
    [
        ("REPL", "Read-Eval-Print Loop: an interactive Python prompt."),
        ("Script", "A .py file executed from top to bottom."),
        ("venv", "An isolated environment holding a project's packages."),
        ("help(obj)", "Prints built-in documentation for an object."),
    ],
)

X(
    "Hello, World: How Programs Run",
    "easy",
    ["basics", "print"],
    ["Run a first program", "Use print() and comments", "Read a traceback"],
    [
        "Python runs statements top to bottom",
        "Strings go in quotes",
        "Read tracebacks from the bottom line up",
    ],
    [
        "Missing a closing quote or parenthesis",
        "Using curly quotes copied from a document",
    ],
    [
        (
            "What does `print(2 + 3)` output?",
            ["2 + 3", "5", "23", "Error"],
            1,
            "Python evaluates 2 + 3 first.",
        ),
        (
            "What starts a comment?",
            ["//", "--", "#", "/*"],
            2,
            "`#` comments out the rest of the line.",
        ),
        (
            "Which line of a traceback names the error?",
            ["The first", "The middle", "The last", "None of them"],
            2,
            "The final line gives the exception type and message.",
        ),
    ],
    [
        ("print()", "Built-in function that shows values on screen."),
        ("String", 'Text in quotes, such as "hi".'),
        ("Comment", "Text after # that Python ignores."),
        ("Traceback", "The report Python prints when a program crashes."),
    ],
)

X(
    "Variables and Data Types",
    "easy",
    ["variables", "types"],
    [
        "Create variables with assignment",
        "Identify int, float, str and bool",
        "Convert between types",
    ],
    [
        "`=` assigns; it is not equality",
        "Variables are names for values",
        "Convert explicitly with int(), float(), str()",
    ],
    [
        "Adding a string and an int without converting",
        "Names with spaces or a leading digit",
    ],
    [
        (
            "What is `type(3.0)`?",
            ["int", "float", "str", "decimal"],
            1,
            "A literal with a decimal point is a float.",
        ),
        (
            'What does `int("5") + 1` give?',
            ['"51"', "6", "Error", "5"],
            1,
            "int() converts the string, so the sum is numeric.",
        ),
        (
            "Which is a valid variable name?",
            ["2nd_place", "my score", "total_2", "for"],
            2,
            "Names can contain digits but not start with one, and `for` is reserved.",
        ),
    ],
    [
        ("int", "Whole number type, e.g. 42."),
        ("float", "Decimal number type, e.g. 3.14."),
        ("bool", "True or False."),
        ("Assignment", "Binding a name to a value with =."),
    ],
    C(
        "Years Old",
        "years_old",
        "Return a person's age given their birth year and the current year.",
        "def years_old(birth_year, this_year):\n    pass\n",
        "def years_old(birth_year, this_year):\n    return this_year - birth_year\n",
        [((2000, 2026), 26), ((2026, 2026), 0)],
        ["Subtract one year from the other"],
        "arithmetic",
    ),
)

X(
    "Numbers and Operators",
    "easy",
    ["numbers", "operators"],
    [
        "Use all arithmetic operators",
        "Apply // and % together",
        "Explain float rounding",
    ],
    [
        "`/` is true division, `//` floors",
        "`%` gives the remainder",
        "Floats are approximations; round for display",
    ],
    ["Expecting `7 / 2` to equal 3", "Comparing floats with == directly"],
    [
        (
            "What is `17 // 5`?",
            ["3", "3.4", "2", "4"],
            0,
            "Floor division drops the fraction.",
        ),
        ("What is `17 % 5`?", ["3", "2", "0", "12"], 1, "17 = 3 * 5 + 2."),
        ("What is `2 ** 3`?", ["6", "5", "8", "9"], 2, "`**` is exponentiation."),
    ],
    [
        ("//", "Floor division."),
        ("%", "Modulo: remainder after division."),
        ("**", "Exponent operator."),
        ("divmod(a, b)", "Returns (a // b, a % b)."),
    ],
    C(
        "Seconds to H:M:S",
        "hms",
        "Convert a number of seconds into an (hours, minutes, seconds) tuple.",
        "def hms(seconds):\n    pass\n",
        "def hms(seconds):\n    h, rest = divmod(seconds, 3600)\n    m, s = divmod(rest, 60)\n    return h, m, s\n",
        [((3725,), (1, 2, 5)), ((59,), (0, 0, 59)), ((0,), (0, 0, 0))],
        ["divmod returns quotient and remainder"],
        "math",
    ),
)

X(
    "Strings",
    "easy",
    ["strings", "slicing"],
    ["Index and slice strings", "Use common string methods", "Explain immutability"],
    [
        "Indexes start at 0; negatives count from the end",
        "Slicing is `[start:stop:step]`",
        "Strings never change in place",
    ],
    ["Off-by-one with the slice stop", "Expecting `s.upper()` to modify s"],
    [
        (
            'What is `"python"[1:4]`?',
            ["pyt", "yth", "ytho", "tho"],
            1,
            "Index 1 up to but not including 4.",
        ),
        (
            'What does `"a-b".split("-")` return?',
            ['"ab"', '["a", "b"]', '("a", "b")', '["a-b"]'],
            1,
            "split returns a list of pieces.",
        ),
        (
            "Which reverses a string s?",
            ["s.reverse()", "s[::-1]", "reversed(s)", "s[-1]"],
            1,
            "A step of -1 walks backwards; reversed() gives an iterator, not a string.",
        ),
    ],
    [
        ("Slice", "A sub-sequence selected with [start:stop:step]."),
        ("Immutable", "Cannot be changed after creation."),
        ("str.strip()", "Removes leading and trailing whitespace."),
        ("str.join(items)", "Glues strings together with a separator."),
    ],
    C(
        "Clean and Reverse",
        "clean_reverse",
        "Strip the text, lowercase it, remove commas, then reverse it.",
        "def clean_reverse(s):\n    pass\n",
        'def clean_reverse(s):\n    return s.strip().lower().replace(",", "")[::-1]\n',
        [(("  Hello, World  ",), "dlrow olleh"), (("Ab,c",), "cba"), (("",), "")],
        ["Chain strip, lower and replace", "Reverse with a slice step of -1"],
        "string slicing",
    ),
)

X(
    "Input and Formatted Output",
    "easy",
    ["input", "f-strings"],
    [
        "Read input and convert it",
        "Build strings with f-strings",
        "Format numbers (decimals, commas, padding)",
    ],
    [
        "`input()` always returns a string",
        "f-strings evaluate expressions in `{}`",
        "Format specs follow a colon: `{x:.2f}`",
    ],
    [
        "Forgetting to convert input before arithmetic",
        "Mixing quote styles inside an f-string",
    ],
    [
        (
            "What type does `input()` return?",
            ["int", "str", "float", "It depends on what you type"],
            1,
            "Always a string.",
        ),
        (
            'What does `f"{3.14159:.2f}"` produce?',
            ["3.1", "3.14", "3.142", "3.14159"],
            1,
            ".2f means two decimals.",
        ),
        (
            'What does `f"{1234567:,}"` produce?',
            ["1,234,567", "1.234.567", "1234567", "1 234 567"],
            0,
            "The comma specifier adds thousands separators.",
        ),
    ],
    [
        ("f-string", "String prefixed with f that evaluates {expressions}."),
        (".2f", "Format spec: fixed-point with 2 decimals."),
        ("input(prompt)", "Reads a line from the user as a string."),
        ("{x:>8}", "Right-align x in a field 8 wide."),
    ],
    C(
        "Bill with Tip",
        "format_total",
        "Return the total (amount plus tip percent) as a string with 2 decimals.",
        "def format_total(amount, tip_pct):\n    pass\n",
        'def format_total(amount, tip_pct):\n    return f"{amount * (1 + tip_pct / 100):.2f}"\n',
        [((100, 15), "115.00"), ((20, 10), "22.00"), ((0, 50), "0.00")],
        ["Compute the total first, then format it with :.2f"],
        "formatting",
    ),
)

X(
    "Booleans and Comparisons",
    "easy",
    ["booleans", "logic"],
    [
        "Write comparison expressions",
        "Combine conditions with and, or, not",
        "Predict truthiness",
    ],
    [
        "`==` compares, `=` assigns",
        "Empty containers and 0 are falsy",
        "Chain comparisons like `0 < x < 10`",
    ],
    ["Writing `=` where `==` is needed", 'Assuming the string "0" is falsy'],
    [
        (
            "What is `bool([])`?",
            ["True", "False", "Error", "None"],
            1,
            "Empty containers are falsy.",
        ),
        (
            "What is `not (3 > 2)`?",
            ["True", "False", "3", "Error"],
            1,
            "3 > 2 is True; not flips it.",
        ),
        (
            "`True or False and False` evaluates to?",
            ["False", "True", "Error", "None"],
            1,
            "`and` binds tighter than `or`: True or (False and False) is True.",
        ),
    ],
    [
        ("Truthy/falsy", "How a value behaves when used as a condition."),
        ("and", "True only if both sides are true."),
        ("or", "True if either side is true."),
        ("Short-circuit", "Evaluation stops as soon as the result is known."),
    ],
    C(
        "Leap Year",
        "is_leap",
        "Return True if the year is a leap year (divisible by 4, except centuries unless divisible by 400).",
        "def is_leap(year):\n    pass\n",
        "def is_leap(year):\n    return (year % 4 == 0 and year % 100 != 0) or year % 400 == 0\n",
        [((1900,), False), ((2000,), True), ((2024,), True), ((2023,), False)],
        ["Combine three conditions with and/or"],
        "boolean logic",
    ),
)

X(
    "Conditionals: if, elif, else",
    "easy",
    ["conditionals", "control-flow"],
    [
        "Branch with if/elif/else",
        "Order conditions correctly",
        "Use a conditional expression",
    ],
    [
        "The first matching branch wins",
        "Indentation defines the block",
        "`x if cond else y` picks a value",
    ],
    ["Putting a broad condition before a narrow one", "Mixing tabs and spaces"],
    [
        (
            "With score = 80, which branch runs: `if >= 90`, `elif >= 75`, `else`?",
            ["if", "elif", "else", "None"],
            1,
            "80 fails the first test and passes the second.",
        ),
        (
            'What does `"even" if 4 % 2 == 0 else "odd"` give?',
            ['"odd"', '"even"', "True", "Error"],
            1,
            "4 % 2 == 0 is True.",
        ),
        (
            "What defines a block in Python?",
            ["Braces", "Indentation", "Semicolons", "end"],
            1,
            "Indentation is part of the syntax.",
        ),
    ],
    [
        ("elif", "Else-if: checked only if previous conditions were false."),
        ("Indentation", "Leading whitespace that groups statements into a block."),
        ("Conditional expression", "`a if cond else b`."),
        ("Guard clause", "An early return for an invalid or special case."),
    ],
    C(
        "FizzBuzz",
        "fizzbuzz",
        'Return "FizzBuzz" for multiples of 15, "Fizz" for 3, "Buzz" for 5, otherwise the number as a string.',
        "def fizzbuzz(n):\n    pass\n",
        'def fizzbuzz(n):\n    if n % 15 == 0:\n        return "FizzBuzz"\n    if n % 3 == 0:\n        return "Fizz"\n    if n % 5 == 0:\n        return "Buzz"\n    return str(n)\n',
        [((15,), "FizzBuzz"), ((9,), "Fizz"), ((10,), "Buzz"), ((7,), "7")],
        ["Check the combined case first"],
        "conditionals",
    ),
)

X(
    "while Loops",
    "easy",
    ["loops", "while"],
    [
        "Write loops with while",
        "Control loops with break and continue",
        "Avoid infinite loops",
    ],
    [
        "Something in the loop must change the condition",
        "`break` exits, `continue` skips ahead",
        "`while True` plus `break` suits input validation",
    ],
    ["Forgetting to update the loop variable", "Off-by-one in the condition"],
    [
        (
            "How many times does `n = 3; while n > 0: n -= 1` run the body?",
            ["2", "3", "4", "Infinitely"],
            1,
            "n goes 3, 2, 1 then stops at 0.",
        ),
        (
            "What does `continue` do?",
            [
                "Exits the loop",
                "Skips to the next iteration",
                "Restarts the program",
                "Ends the function",
            ],
            1,
            "It jumps back to the condition check.",
        ),
        (
            "Which statement exits a loop immediately?",
            ["stop", "exit", "break", "return only"],
            2,
            "`break` leaves the nearest loop.",
        ),
    ],
    [
        ("while", "Repeats a block while its condition is true."),
        ("break", "Leaves the loop immediately."),
        ("continue", "Skips the rest of this iteration."),
        ("Infinite loop", "A loop whose condition never becomes false."),
    ],
    C(
        "Digit Sum",
        "digit_sum",
        "Return the sum of the digits of a non-negative integer using a while loop.",
        "def digit_sum(n):\n    pass\n",
        "def digit_sum(n):\n    total = 0\n    while n > 0:\n        total += n % 10\n        n //= 10\n    return total\n",
        [((1234,), 10), ((0,), 0), ((9,), 9), ((1000,), 1)],
        ["n % 10 is the last digit", "n // 10 removes it"],
        "math",
    ),
)

X(
    "for Loops and range()",
    "easy",
    ["loops", "for", "range"],
    [
        "Iterate with for",
        "Generate sequences with range()",
        "Number items with enumerate and nest loops",
    ],
    [
        "`range(stop)` excludes stop",
        "Use `enumerate` instead of manual counters",
        "Inner loops run fully for each outer step",
    ],
    ["Expecting range(5) to include 5", "Modifying a list while looping over it"],
    [
        (
            "What does `list(range(2, 8, 3))` give?",
            ["[2, 5]", "[2, 5, 8]", "[2, 8]", "[3, 6]"],
            0,
            "Starts at 2, step 3: 2, 5, then 8 is excluded.",
        ),
        (
            'What does `enumerate("ab")` yield?',
            ["(0, 'a'), (1, 'b')", "'a', 'b'", "(1, 'a'), (2, 'b')", "0, 1"],
            0,
            "Pairs of (index, item), starting at 0 by default.",
        ),
        (
            "How many lines does `for i in range(3): for j in range(2): print(i, j)` print?",
            ["3", "2", "5", "6"],
            3,
            "3 x 2 = 6 iterations.",
        ),
    ],
    [
        ("range(a, b, s)", "Integers from a up to but not including b, stepping by s."),
        ("enumerate", "Yields (index, item) pairs."),
        ("Iterable", "Anything you can loop over."),
        ("Nested loop", "A loop inside another loop."),
    ],
    C(
        "Star Triangle",
        "triangle",
        'Return a list of h rows: "*", "**", "***" and so on.',
        "def triangle(h):\n    pass\n",
        'def triangle(h):\n    rows = []\n    for i in range(1, h + 1):\n        rows.append("*" * i)\n    return rows\n',
        [((3,), ["*", "**", "***"]), ((1,), ["*"]), ((0,), [])],
        ["Row i has i stars", "range(1, h + 1) gives 1..h"],
        "nested loops",
    ),
)

X(
    "Lists",
    "easy",
    ["lists", "mutability"],
    [
        "Create and mutate lists",
        "Slice and sort lists",
        "Write list comprehensions and avoid aliasing bugs",
    ],
    [
        "Lists are ordered and mutable",
        "Assignment copies the reference, not the list",
        "Comprehensions build lists in one expression",
    ],
    ["Thinking `b = a` copies a list", "Removing items while iterating"],
    [
        (
            "After `a = [1]; b = a; b.append(2)`, what is a?",
            ["[1]", "[1, 2]", "[2]", "Error"],
            1,
            "a and b are the same list.",
        ),
        (
            "What does `[1, 2, 3, 4][1:3]` return?",
            ["[1, 2]", "[2, 3]", "[2, 3, 4]", "[1, 2, 3]"],
            1,
            "Indexes 1 and 2.",
        ),
        (
            "What does `[n * n for n in range(3)]` give?",
            ["[0, 1, 4]", "[1, 4, 9]", "[0, 1, 2]", "[1, 2]"],
            0,
            "Squares of 0, 1, 2.",
        ),
    ],
    [
        ("Mutable", "Can be changed in place."),
        ("list.append(x)", "Adds x to the end."),
        ("List comprehension", "`[expr for x in items if cond]`."),
        ("Alias", "Two names referring to the same object."),
    ],
    C(
        "Second Largest",
        "second_largest",
        "Return the second largest distinct value, or None if there are fewer than two distinct values. Do not use max() or sorted().",
        "def second_largest(nums):\n    pass\n",
        "def second_largest(nums):\n    first = second = None\n    for n in nums:\n        if first is None or n > first:\n            first, second = n, first\n        elif n != first and (second is None or n > second):\n            second = n\n    return second\n",
        [(([3, 1, 2],), 2), (([5, 5, 5],), None), (([1],), None), (([9, 9, 8],), 8)],
        [
            "Track the largest and second largest in one pass",
            "Ignore values equal to the largest",
        ],
        "single pass",
    ),
)

X(
    "Sorting and Searching Basics",
    "easy",
    ["sorting", "searching", "binary-search"],
    [
        "Sort with sorted() and .sort()",
        "Use key functions",
        "Implement linear and binary search",
    ],
    [
        "sorted() returns a new list; .sort() mutates",
        "key= decides what to compare",
        "Binary search needs sorted input and runs in O(log n)",
    ],
    [
        "Using the return value of .sort() (it returns None)",
        "Binary search on unsorted data",
    ],
    [
        (
            "What does `[3, 1, 2].sort()` return?",
            ["[1, 2, 3]", "None", "[3, 1, 2]", "Error"],
            1,
            ".sort() sorts in place and returns None.",
        ),
        (
            'What does `sorted(["bb", "a"], key=len)` give?',
            ['["bb", "a"]', '["a", "bb"]', '["a"]', "Error"],
            1,
            "Shorter strings first.",
        ),
        (
            "Binary search requires the list to be...",
            ["Unique", "Sorted", "Short", "Numeric only"],
            1,
            "It discards half the range each step, which only works on ordered data.",
        ),
    ],
    [
        ("key=", "Function applied to each item to decide sort order."),
        ("Stable sort", "Equal items keep their original order."),
        ("Binary search", "Repeatedly halves a sorted range; O(log n)."),
        ("Linear search", "Checks items one by one; O(n)."),
    ],
    C(
        "Lower Bound",
        "first_ge",
        "In a sorted list, return the index of the first item >= target, or len(items) if there is none.",
        "def first_ge(items, target):\n    pass\n",
        "def first_ge(items, target):\n    lo, hi = 0, len(items)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if items[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo\n",
        [
            (([1, 3, 5, 7], 4), 2),
            (([1, 3, 5, 7], 1), 0),
            (([1, 3], 9), 2),
            (([], 1), 0),
        ],
        [
            "Keep a half-open range [lo, hi)",
            "If items[mid] < target, discard the left half",
        ],
        "binary search",
        "medium",
    ),
)

X(
    "Tuples and Sets",
    "easy",
    ["tuples", "sets", "hashing"],
    ["Use tuples and unpacking", "Use sets for uniqueness", "Apply set operations"],
    [
        "Tuples are immutable sequences",
        "Sets drop duplicates and test membership fast",
        "`|`, `&`, `-` are union, intersection, difference",
    ],
    ["Writing `{}` expecting an empty set (it is a dict)", "Relying on set order"],
    [
        (
            "What is `{}`?",
            ["An empty set", "An empty dict", "An empty list", "Error"],
            1,
            "Use set() for an empty set.",
        ),
        (
            "What does `{1, 2} & {2, 3}` give?",
            ["{1, 2, 3}", "{2}", "{1}", "{3}"],
            1,
            "Intersection keeps common items.",
        ),
        (
            "Which can be a dict key?",
            ["[1, 2]", "{1, 2}", "(1, 2)", "{'a': 1}"],
            2,
            "Keys must be hashable; tuples of immutables are.",
        ),
    ],
    [
        ("Tuple", "Immutable ordered sequence."),
        ("Unpacking", "`a, b = pair` assigns each item to a name."),
        ("Set", "Unordered collection of unique items."),
        ("Hashable", "Has a fixed hash, so it can be a set item or dict key."),
    ],
    C(
        "Dedupe in Order",
        "dedupe",
        "Remove duplicates from a list while keeping the first occurrence order.",
        "def dedupe(items):\n    pass\n",
        "def dedupe(items):\n    seen = set()\n    out = []\n    for x in items:\n        if x not in seen:\n            seen.add(x)\n            out.append(x)\n    return out\n",
        [(([1, 2, 1, 3, 2],), [1, 2, 3]), ((["a", "a"],), ["a"]), (([],), [])],
        ["Use a set to remember what you have seen"],
        "hash set",
    ),
)

X(
    "Dictionaries",
    "easy",
    ["dicts", "hash-map", "counting"],
    [
        "Create and update dicts",
        "Iterate keys, values and items",
        "Use dicts for counting and lookup",
    ],
    [
        "Keys are unique and must be hashable",
        "`.get()` avoids KeyError",
        "The counting pattern: `d[k] = d.get(k, 0) + 1`",
    ],
    ["Indexing a missing key", "Mutating a dict while looping over it"],
    [
        (
            'What does `{"a": 1}.get("b", 0)` return?',
            ["None", "0", "KeyError", "1"],
            1,
            "The default is returned for a missing key.",
        ),
        (
            "Which loop gives key and value together?",
            [
                "for k in d",
                "for k, v in d.items()",
                "for v in d.values()",
                "for k in d.keys()",
            ],
            1,
            ".items() yields pairs.",
        ),
        (
            'What happens with `d["missing"]`?',
            ["Returns None", "Returns 0", "Raises KeyError", "Creates the key"],
            2,
            "Missing keys raise KeyError on indexing.",
        ),
    ],
    [
        ("dict", "Mapping from unique keys to values."),
        (".items()", "View of (key, value) pairs."),
        (".get(k, default)", "Lookup that never raises KeyError."),
        ("KeyError", "Raised when indexing a missing key."),
    ],
    C(
        "Most Common Word",
        "most_common_word",
        "Return the most frequent word (lowercased, split on whitespace). Break ties alphabetically.",
        "def most_common_word(text):\n    pass\n",
        "def most_common_word(text):\n    counts = {}\n    for w in text.lower().split():\n        counts[w] = counts.get(w, 0) + 1\n    return min(counts, key=lambda w: (-counts[w], w))\n",
        [(("a b a",), "a"), (("The cat the dog",), "the"), (("b a",), "a")],
        ["Count with a dict", "min() with a key tuple handles ties"],
        "hash map",
    ),
)

X(
    "Functions",
    "easy",
    ["functions", "return"],
    [
        "Define and call functions",
        "Use default and keyword arguments",
        "Return multiple values",
    ],
    [
        "`return` sends a value back; no return means None",
        "Defaults make arguments optional",
        "Small single-purpose functions are easier to test",
    ],
    ["Printing instead of returning", "Forgetting parentheses when calling"],
    [
        (
            "What does a function without `return` give back?",
            ["0", '""', "None", "Error"],
            2,
            "It returns None implicitly.",
        ),
        (
            "How do you call `greet` with a name?",
            ["greet", "greet()", 'greet("Asha")', "call greet"],
            2,
            "Parentheses with arguments call it.",
        ),
        (
            "What does `return a, b` return?",
            ["A list", "A tuple", "A dict", "Two separate values"],
            1,
            "Comma-separated values form a tuple.",
        ),
    ],
    [
        ("def", "Keyword that defines a function."),
        ("Parameter", "A name in the function definition."),
        ("Argument", "The value passed when calling."),
        ("Return value", "What the function gives back to the caller."),
    ],
    C(
        "Is Prime",
        "is_prime",
        "Return True if n is a prime number.",
        "def is_prime(n):\n    pass\n",
        "def is_prime(n):\n    if n < 2:\n        return False\n    for d in range(2, int(n ** 0.5) + 1):\n        if n % d == 0:\n            return False\n    return True\n",
        [
            ((2,), True),
            ((1,), False),
            ((0,), False),
            ((15,), False),
            ((17,), True),
            ((97,), True),
        ],
        ["Numbers below 2 are not prime", "Only test divisors up to the square root"],
        "math",
    ),
)

X(
    "Scope and Common Function Pitfalls",
    "easy",
    ["functions", "scope", "pitfalls"],
    [
        "Distinguish local and global names",
        "Spot the mutable default argument bug",
        "Use None as a safe default",
    ],
    [
        "Assignment inside a function creates a local name",
        "Defaults are evaluated once at definition",
        "Use `None` and create the mutable inside",
    ],
    [
        "Using `global` to dodge passing arguments",
        "Sharing a list default across calls",
    ],
    [
        (
            "After `x = 1; def f(): x = 2; f()`, what is x?",
            ["1", "2", "None", "Error"],
            0,
            "f assigns a local x.",
        ),
        (
            "When is a default argument evaluated?",
            ["Every call", "Once, at definition", "Never", "Only at import end"],
            1,
            "That is why mutable defaults are shared.",
        ),
        (
            "Safest default for a list parameter?",
            ["[]", "None", "list", '""'],
            1,
            "Use None and create a fresh list inside.",
        ),
    ],
    [
        ("Local scope", "Names created inside a function."),
        ("Global scope", "Names at module level."),
        ("global", "Declares assignment to a module-level name."),
        ("Mutable default", "A shared default object that persists across calls."),
    ],
    C(
        "Safe Append",
        "append_item",
        "Append item to bucket and return it; create a new list when bucket is not given.",
        "def append_item(item, bucket=[]):\n    bucket.append(item)\n    return bucket\n",
        "def append_item(item, bucket=None):\n    if bucket is None:\n        bucket = []\n    bucket.append(item)\n    return bucket\n",
        [((1,), [1]), ((2,), [2]), ((3, [1, 2]), [1, 2, 3])],
        ["The starter has the mutable default bug: fix it"],
        "mutable default",
    ),
)

X(
    "Recursion",
    "medium",
    ["recursion", "call-stack"],
    [
        "Identify base and recursive cases",
        "Trace the call stack",
        "Memoise with lru_cache",
    ],
    [
        "Every recursion needs a base case",
        "Each call must move toward the base case",
        "Python limits recursion depth (about 1000)",
    ],
    [
        "A missing base case causes RecursionError",
        "Recomputing the same subproblem (naive Fibonacci)",
    ],
    [
        (
            "What happens without a base case?",
            ["Returns None", "RecursionError", "Loops silently forever", "Returns 0"],
            1,
            "Python raises RecursionError when the stack is exhausted.",
        ),
        ("What is `factorial(4)`?", ["10", "24", "16", "12"], 1, "4 x 3 x 2 x 1."),
        (
            "What does lru_cache do?",
            [
                "Speeds up loops",
                "Caches function results",
                "Limits recursion",
                "Compiles code",
            ],
            1,
            "Repeated calls with the same arguments reuse stored results.",
        ),
    ],
    [
        ("Base case", "Input where recursion stops."),
        ("Recursive case", "Call itself on a smaller problem."),
        ("Call stack", "Records active function calls."),
        ("Memoisation", "Caching results of repeated calls."),
    ],
    C(
        "Flatten",
        "flatten",
        "Flatten an arbitrarily nested list into a single flat list.",
        "def flatten(nested):\n    pass\n",
        "def flatten(nested):\n    out = []\n    for item in nested:\n        if isinstance(item, list):\n            out.extend(flatten(item))\n        else:\n            out.append(item)\n    return out\n",
        [(([1, [2, [3, 4]], 5],), [1, 2, 3, 4, 5]), (([],), []), (([[], [1]],), [1])],
        ["If an item is a list, recurse into it", "Otherwise append it"],
        "recursion",
        "medium",
    ),
)

X(
    "Errors and Exceptions",
    "easy",
    ["exceptions", "error-handling"],
    ["Catch specific exceptions", "Use else and finally", "Raise your own exceptions"],
    [
        "Catch the narrowest exception you can handle",
        "`finally` always runs",
        "Raise with a clear message",
    ],
    ["A bare `except:` hiding bugs", "Catching an exception and ignoring it"],
    [
        (
            'What does `int("x")` raise?',
            ["TypeError", "ValueError", "KeyError", "NameError"],
            1,
            "The type is right but the value is invalid.",
        ),
        (
            "When does `else` in try/except run?",
            [
                "Always",
                "When an exception occurred",
                "When no exception occurred",
                "Never",
            ],
            2,
            "It runs only if the try block succeeded.",
        ),
        (
            "What does `1 / 0` raise?",
            ["ValueError", "ZeroDivisionError", "OverflowError", "ArithmeticOnly"],
            1,
            "Python has a dedicated ZeroDivisionError.",
        ),
    ],
    [
        ("try/except", "Run code and handle errors it raises."),
        ("raise", "Signal an error yourself."),
        ("finally", "Block that always runs, error or not."),
        ("Exception", "An error object raised when something goes wrong."),
    ],
    C(
        "Safe Int",
        "safe_int",
        "Convert text to int; return default if it is not a valid integer.",
        "def safe_int(text, default=0):\n    pass\n",
        "def safe_int(text, default=0):\n    try:\n        return int(text)\n    except ValueError:\n        return default\n",
        [(("42",), 42), (("x",), 0), (("x", -1), -1), (("",), 0), ((" 7 ",), 7)],
        ["Wrap int() in try/except ValueError"],
        "exception handling",
    ),
)

X(
    "Debugging and Testing",
    "easy",
    ["debugging", "testing", "assert"],
    [
        "Reproduce and isolate bugs",
        "Use print debugging and assert",
        "Write small tests",
    ],
    [
        "Reproduce first, then isolate, then fix",
        "`assert` documents expectations",
        "Test edge cases: empty, one item, large",
    ],
    ["Changing code without reproducing the bug", "Only testing the happy path"],
    [
        (
            "What does a failing assert raise?",
            ["ValueError", "AssertionError", "TestError", "Nothing"],
            1,
            "AssertionError.",
        ),
        (
            "Best first step when you find a bug?",
            [
                "Rewrite everything",
                "Reproduce it reliably",
                "Add more features",
                "Ignore it",
            ],
            1,
            "A reproducible case lets you test fixes.",
        ),
        (
            "Which input is an edge case for `average(nums)`?",
            ["[1, 2, 3]", "[]", "[10, 20]", "[5, 5]"],
            1,
            "An empty list can cause division by zero.",
        ),
    ],
    [
        ("assert", "Raises AssertionError if a condition is false."),
        ("Edge case", "An unusual input at the boundary of valid ones."),
        ("Print debugging", "Printing values to see what code is doing."),
        ("Regression test", "A test added to stop a fixed bug returning."),
    ],
    C(
        "Average of Positives",
        "average_positive",
        "Return the average of the positive numbers, or None if there are none.",
        "def average_positive(nums):\n    return sum(nums) / len(nums)\n",
        "def average_positive(nums):\n    pos = [n for n in nums if n > 0]\n    if not pos:\n        return None\n    return sum(pos) / len(pos)\n",
        [(([1, -2, 3],), 2.0), (([-1, -2],), None), (([],), None), (([4],), 4.0)],
        [
            "The starter crashes or is wrong on edge cases",
            "Filter first, then check for empty",
        ],
        "edge cases",
    ),
)

X(
    "Working with Files",
    "easy",
    ["files", "io", "pathlib"],
    [
        "Read and write text files",
        "Use with to manage resources",
        "Use pathlib for simple tasks",
    ],
    [
        "`with` closes files automatically",
        "Mode `w` overwrites, `a` appends",
        'Specify `encoding="utf-8"`',
    ],
    ["Opening with `w` and erasing data", "Forgetting newlines when writing"],
    [
        (
            "Which mode appends to a file?",
            ["r", "w", "a", "x"],
            2,
            "`a` adds to the end.",
        ),
        (
            "Why use `with open(...)`?",
            [
                "It is faster",
                "It closes the file automatically",
                "It locks the file",
                "It reads binary",
            ],
            1,
            "The file is closed when the block ends.",
        ),
        (
            "What does mode `w` do to an existing file?",
            ["Appends", "Reads", "Overwrites it", "Raises an error"],
            2,
            "It truncates the file first.",
        ),
    ],
    [
        ("with", "Context manager that cleans up automatically."),
        ("Mode r/w/a", "Read, write (overwrite), append."),
        ("pathlib.Path", "Object-oriented file path API."),
        ("encoding", "How text is converted to bytes; use utf-8."),
    ],
    C(
        "Count Lines and Words",
        "count_lines_words",
        "Given file text, return a (lines, words) tuple.",
        "def count_lines_words(text):\n    pass\n",
        "def count_lines_words(text):\n    return len(text.splitlines()), len(text.split())\n",
        [(("a b\nc\n",), (2, 3)), (("",), (0, 0)), (("one",), (1, 1))],
        ["splitlines() and split() do the work"],
        "string processing",
    ),
)

X(
    "Working with JSON and CSV",
    "easy",
    ["json", "csv", "data"],
    [
        "Convert between Python objects and JSON",
        "Read and write CSV",
        "Remember CSV values are strings",
    ],
    [
        "json.dumps/loads use strings, dump/load use files",
        "csv.DictReader gives a dict per row",
        "Convert CSV fields to numbers yourself",
    ],
    ['Forgetting `newline=""` with CSV files', "Doing maths on CSV strings"],
    [
        (
            "Which converts a dict to a JSON string?",
            ["json.loads", "json.dumps", "json.load", "json.parse"],
            1,
            "dumps = dump to string.",
        ),
        (
            "What type is a value read from CSV?",
            ["int", "float", "str", "It depends on the data"],
            2,
            "The csv module always gives strings.",
        ),
        (
            "What does `json.loads('[1, 2]')` return?",
            ["A string", "A list", "A tuple", "A set"],
            1,
            "JSON arrays become lists.",
        ),
    ],
    [
        ("JSON", "Text format for structured data."),
        ("json.dumps", "Python object to JSON string."),
        ("csv.DictReader", "Reads each row as a dict keyed by header."),
        ("StringIO", "In-memory text file."),
    ],
    C(
        "CSV Order Total",
        "csv_total",
        "Given CSV text with columns name,qty,price, return the sum of qty*price rounded to 2 decimals.",
        "def csv_total(text):\n    pass\n",
        'import csv\nimport io\n\n\ndef csv_total(text):\n    total = 0.0\n    for row in csv.DictReader(io.StringIO(text)):\n        total += int(row["qty"]) * float(row["price"])\n    return round(total, 2)\n',
        [
            (("name,qty,price\npen,3,1.5\nbook,1,12\n",), 16.5),
            (("name,qty,price\n",), 0.0),
        ],
        ["csv.DictReader(io.StringIO(text))", "Convert qty to int and price to float"],
        "parsing",
    ),
)

X(
    "Modules and the Standard Library",
    "easy",
    ["modules", "stdlib", "imports"],
    [
        "Import modules and names",
        "Use math, random and datetime",
        "Write importable modules with a main guard",
    ],
    [
        "`import x` vs `from x import y`",
        "Use the standard library before installing packages",
        '`if __name__ == "__main__"` guards script code',
    ],
    [
        "Naming your file the same as a module (random.py)",
        "Star imports hiding where names come from",
    ],
    [
        (
            "What does `from math import sqrt` do?",
            [
                "Imports all of math",
                "Imports only sqrt",
                "Installs math",
                "Renames math",
            ],
            1,
            "Only the name sqrt is brought in.",
        ),
        (
            'When is `__name__ == "__main__"` true?',
            ["On import", "When the file runs as a script", "Always", "Never"],
            1,
            "Imported modules have __name__ set to their module name.",
        ),
        (
            "Which module gives random integers?",
            ["math", "random", "datetime", "json"],
            1,
            "random.randint(a, b).",
        ),
    ],
    [
        ("module", "A .py file whose names can be imported."),
        ("package", "A folder of modules."),
        ("pip", "Installs third-party packages."),
        (
            "Virtual environment",
            "Isolated per-project environment; create it with python -m venv.",
        ),
    ],
    C(
        "Days Between",
        "days_between",
        'Return the number of days from date d1 to d2 (both "YYYY-MM-DD"), negative if d2 is earlier.',
        "def days_between(d1, d2):\n    pass\n",
        "from datetime import date\n\n\ndef days_between(d1, d2):\n    return (date.fromisoformat(d2) - date.fromisoformat(d1)).days\n",
        [
            (("2026-01-01", "2026-03-01"), 59),
            (("2026-03-01", "2026-01-01"), -59),
            (("2026-05-05", "2026-05-05"), 0),
        ],
        [
            "date.fromisoformat parses YYYY-MM-DD",
            "Subtracting dates gives a timedelta with .days",
        ],
        "datetime",
    ),
)

X(
    "Classes and Objects",
    "medium",
    ["classes", "oop", "dataclasses"],
    [
        "Define classes with __init__ and methods",
        "Explain self, attributes and instances",
        "Use dataclasses for simple data",
    ],
    [
        "A class is a blueprint, an object is an instance",
        "`self` is the instance a method works on",
        "Use `@dataclass` for plain data holders",
    ],
    [
        "Forgetting `self` in a method definition",
        "Mutating class attributes shared by all instances",
    ],
    [
        (
            "What is `self`?",
            ["The class", "The current instance", "A keyword for loops", "A module"],
            1,
            "It refers to the object the method is called on.",
        ),
        (
            "Which method runs when an object is created?",
            ["__new_only__", "__init__", "__start__", "__call__"],
            1,
            "__init__ initialises the new instance.",
        ),
        (
            "What does @dataclass generate?",
            ["A GUI", "__init__, __repr__ and __eq__", "A database table", "Threads"],
            1,
            "It writes common boilerplate for you.",
        ),
    ],
    [
        ("Class", "Blueprint defining attributes and methods."),
        ("Instance", "An object created from a class."),
        ("__init__", "Initialiser that sets up a new instance."),
        ("Method", "A function defined inside a class."),
    ],
    C(
        "Stack",
        "Stack",
        "Implement a Stack class with push(item), pop(), peek() and is_empty().",
        "class Stack:\n    pass\n",
        "class Stack:\n    def __init__(self):\n        self._items = []\n\n    def push(self, item):\n        self._items.append(item)\n\n    def pop(self):\n        return self._items.pop()\n\n    def peek(self):\n        return self._items[-1]\n\n    def is_empty(self):\n        return not self._items\n",
        [
            "s = Stack()",
            "assert s.is_empty()",
            "s.push(1)",
            "s.push(2)",
            "assert s.peek() == 2",
            "assert s.pop() == 2",
            "assert s.pop() == 1",
            "assert s.is_empty()",
        ],
        ["Store items in a list attribute", "pop() removes from the end of the list"],
        "data structure",
        "medium",
    ),
)

X(
    "Capstone: Number Guessing Game",
    "medium",
    ["project", "capstone"],
    [
        "Combine loops, conditionals, functions and errors",
        "Break a program into functions",
        "Persist data to a file",
    ],
    [
        "Plan, then build in small tested steps",
        "Separate game logic from input/output",
        "Validate all user input",
    ],
    ["Putting everything in one giant loop", "Skipping input validation"],
    [
        (
            "Why separate logic like `score_guess` from `input()`?",
            [
                "It is shorter",
                "It makes the logic testable",
                "Python requires it",
                "It runs faster",
            ],
            1,
            "Pure functions are easy to test.",
        ),
        (
            "Which structure keeps asking until the guess is right?",
            ["for over range", "while loop with break", "if/elif", "try/finally"],
            1,
            "You do not know the attempt count in advance.",
        ),
        (
            "What should happen if the user types letters?",
            ["Crash", "Handle ValueError and ask again", "Treat it as 0", "Exit"],
            1,
            "Validate with try/except.",
        ),
    ],
    [
        ("Pure function", "Output depends only on arguments; no side effects."),
        ("Validation", "Checking input before using it."),
        ("Refactor", "Restructure code without changing behaviour."),
        ("Decomposition", "Splitting a problem into smaller functions."),
    ],
    C(
        "Score a Guess",
        "score_guess",
        'Return "higher" if the guess is below the secret, "lower" if above, otherwise "correct".',
        "def score_guess(secret, guess):\n    pass\n",
        'def score_guess(secret, guess):\n    if guess < secret:\n        return "higher"\n    if guess > secret:\n        return "lower"\n    return "correct"\n',
        [((50, 30), "higher"), ((50, 70), "lower"), ((50, 50), "correct")],
        ["Compare guess with secret in three branches"],
        "conditionals",
        "medium",
    ),
)


# ───────────────────────── MARKDOWN → SEGMENTS ─────────────────────────
_CODE, _B = re.compile(r"`([^`]+)`"), re.compile(r"\*\*([^*]+)\*\*")


def _inline(s):
    return _B.sub(
        r"<b>\1</b>",
        _CODE.sub(r"<code>\1</code>", html.escape(s, quote=False)),
    )


def parse(md):
    """markdown subset -> [("html", str) | ("code", str)], adjacent html merged."""
    segs = []
    for i, part in enumerate(
        re.split(r"```python\n(.*?)```", md.strip("\n"), flags=re.S),
    ):
        if i % 2:
            segs.append(("code", part.rstrip("\n")))
            continue
        for raw in re.split(r"\n\s*\n", part.strip()):
            blk = raw.strip()
            if not blk:
                continue
            if blk.startswith("## "):
                h = f"<h2>{_inline(blk[3:])}</h2>"
            elif blk.startswith("- "):
                h = (
                    "<ul>"
                    + "".join(f"<li>{_inline(ln[2:])}</li>" for ln in blk.splitlines())
                    + "</ul>"
                )
            else:
                h = f"<p>{_inline(' '.join(blk.split()))}</p>"
            if segs and segs[-1][0] == "html":
                segs[-1] = ("html", segs[-1][1] + h)
            else:
                segs.append(("html", h))
    return segs


def _pre(code):
    return f'<pre><code class="language-python">{html.escape(code)}</code></pre>'


# ── inline renderings (fallback when the LMS has nowhere to store a feature) ──
def _bullets(items):
    return "\n".join(f"- {i}" for i in items)


def quiz_md(qs):
    out = ["## Check your understanding"]
    for n, (q, opts, idx, why) in enumerate(qs, 1):
        out.append(f"**{n}. {q}**")
        out.append(_bullets(f"{chr(65 + i)}. {o}" for i, o in enumerate(opts)))
        out.append(f"**Answer:** {chr(65 + idx)}. {why}")
    return "\n\n".join(out)


def cards_md(cards):
    return "## Flashcards\n\n" + _bullets(f"**{f}** — {b}" for f, b in cards)


def challenge_md(ch):
    meta = f"**Difficulty:** {ch['diff']}" + (
        f" · **Pattern:** {ch['pat']}" if ch["pat"] else ""
    )
    return "\n\n".join(
        [
            f"## Challenge: {ch['title']}",
            meta,
            ch["statement"],
            "```python\n" + ch["starter"].rstrip("\n") + "\n```",
            "## Hints\n\n" + _bullets(ch["hints"]),
            "## Tests\n\n```python\n" + "\n".join(tests_src(ch)) + "\n```",
            "## Solution\n\n```python\n" + ch["solution"].rstrip("\n") + "\n```",
        ],
    )


def sections_md(md, x, inline):
    """Lesson markdown + whichever extras must be rendered inline."""
    head, sep, tail = md.strip("\n").partition("\n## Practice")
    out = []
    if "obj" in inline and x["obj"]:
        out.append("## You will learn\n\n" + _bullets(x["obj"]))
    out.append(head)
    if "mist" in inline and x["mist"]:
        out.append("## Common mistakes\n\n" + _bullets(x["mist"]))
    if "take" in inline and x["take"]:
        out.append("## Key takeaways\n\n" + _bullets(x["take"]))
    if sep:
        out.append("## Practice" + tail)
    if "challenge" in inline and x["ch"]:
        out.append(challenge_md(x["ch"]))
    if "question" in inline and x["quiz"]:
        out.append(quiz_md(x["quiz"]))
    if "flashcard" in inline and x["cards"]:
        out.append(cards_md(x["cards"]))
    return "\n\n".join(out)


# ───────────────────────── MODEL / FIELD HELPERS ─────────────────────────
MAP, MISS = defaultdict(set), defaultdict(int)  # coverage bookkeeping


def _field(model, names, rel=False):
    """First existing field among names (concrete, non-relation unless rel=True)."""
    for n in names:
        try:
            f = model._meta.get_field(n)
        except FieldDoesNotExist:
            continue
        if f.is_relation and not rel:
            continue
        if not f.concrete and not rel:
            continue
        return f
    return None


def _trunc(f, v):
    ml = getattr(f, "max_length", None)
    return v[:ml] if ml and isinstance(v, str) else v


def _set(obj, key, value, table=None):
    """Assign value to the first matching field; returns field name or None."""
    f = _field(type(obj), (table or FIELDS)[key])
    tag = (type(obj).__name__, key)
    if f is None or isinstance(f, StreamField):
        MISS[tag] += 1
        return None
    vals = value if isinstance(value, tuple) else (value,)
    if getattr(f, "choices", None):
        hit = next(
            (
                k
                for w in vals
                for k, lab in f.flatchoices
                if str(w).lower() in (str(k).lower(), str(lab).lower())
            ),
            None,
        )
        if hit is None:
            MISS[tag] += 1
            return None
        v = hit
    else:
        v = vals[0]
        if isinstance(v, (list, dict)):
            if not isinstance(f, models.JSONField):
                v = (
                    json.dumps(v)
                    if isinstance(v, dict)
                    else (", " if key == "tags" else "\n").join(map(str, v))
                )
        elif isinstance(f, models.DurationField):
            v = timedelta(minutes=v)
        elif isinstance(f, models.IntegerField):
            v = int(v)
        elif isinstance(v, str):
            v = _trunc(f, v)
    setattr(obj, f.name, v)
    MAP[tag].add(f.name)
    return f.name


def _tags(obj, tags, names=None):
    """Taggable-manager tags (needs a saved object). True if applied."""
    f = _field(type(obj), names or FIELDS["tags"], rel=True)
    if f is not None and "Taggable" in type(f).__name__:
        getattr(obj, f.name).add(*tags)
        MAP[(type(obj).__name__, "tags")].add(f.name)
        return True
    return False


def _link_fk(obj, *targets):
    """Point any FK of obj at a matching target (lesson/course). True if linked."""
    hit = False
    for f in obj._meta.fields:
        if f.is_relation and f.many_to_one and f.related_model is not Page:
            for t in targets:
                if isinstance(t, f.related_model):
                    setattr(obj, f.name, t)
                    hit = True
                    break
    return hit


def _code_value(block, code):
    if isinstance(block, StructBlock):
        d = {n: code for n in block.child_blocks if n in CODE_KEYS}
        d.update({n: "python" for n in block.child_blocks if n in LANG_KEYS})
        return block.to_python(d)
    return code


def _set_body(page, segs, required=True, extra=()):
    f = _field(type(page), FIELDS["body"])
    if f is None:
        if not required:
            return False
        have = [
            x.name
            for x in type(page)._meta.get_fields()
            if getattr(x, "concrete", False) and not x.is_relation
        ]
        raise CommandError(
            f"{type(page).__name__}: no body field among {FIELDS['body']}; "
            f"add the right name to FIELDS['body']. Fields on model: {have}",
        )
    if not isinstance(f, StreamField):
        setattr(page, f.name, "".join(v if k == "html" else _pre(v) for k, v in segs))
        return True
    blocks = f.stream_block.child_blocks
    rb = next((b for b in RICH_BLOCKS if b in blocks), None)
    if rb is None:
        raise CommandError(
            f"{type(page).__name__}.{f.name}: no rich-text block in {list(blocks)}; edit RICH_BLOCKS",
        )
    cb = next((b for b in CODE_BLOCKS if b in blocks), None)
    out = []
    for kind, val in segs:
        if kind == "code" and cb:
            out.append((cb, _code_value(blocks[cb], val)))
            continue
        h = val if kind == "html" else _pre(val)
        out.append((rb, RichText(h) if isinstance(blocks[rb], RichTextBlock) else h))
    setattr(page, f.name, out + list(extra))
    return True


def _answer_value(f, opts, idx):
    """Value for a question's answer field, given its type."""
    if getattr(f, "choices", None):
        keys = [k for k, _ in f.flatchoices]
        for cand in (chr(97 + idx), chr(65 + idx), str(idx), str(idx + 1), opts[idx]):
            for k in keys:
                if str(k).lower() == str(cand).lower():
                    return k
        return None
    if isinstance(f, models.IntegerField):
        return idx
    if isinstance(f, models.CharField) and (f.max_length or 99) <= 2:
        return chr(65 + idx)
    return opts[idx]


def _option_model(Q):
    """Child model holding a question's options: (Model, fk_name, text_field, bool_field)."""
    for r in Q._meta.related_objects:
        if not r.one_to_many:
            continue
        RM = r.related_model
        text = _field(RM, OPT_TEXT)
        flag = next(
            (f for f in RM._meta.fields if isinstance(f, models.BooleanField)),
            None,
        )
        if text is not None and flag is not None:
            return RM, r.field.name, text.name, flag.name
    return None


# ───────────────────────── COMMAND ─────────────────────────
class Command(BaseCommand):
    help = "Create 'Programming Fundamentals with Python' and print an LMS coverage report."

    def add_arguments(self, p):
        p.add_argument(
            "--dry-run",
            action="store_true",
            help="run everything, then roll back",
        )
        p.add_argument(
            "--update",
            action="store_true",
            help="overwrite pages whose slug already exists",
        )
        p.add_argument("--draft", action="store_true", help="leave pages unpublished")
        p.add_argument(
            "--no-objects",
            action="store_true",
            help="render quizzes/cards/challenges inline only",
        )
        p.add_argument(
            "--export",
            metavar="DIR",
            help="also write lessons as markdown files to DIR",
        )

    # ── model discovery ──
    @staticmethod
    def _page_models():
        return [m for m in apps.get_models() if issubclass(m, Page) and m is not Page]

    def _resolve(self, name):
        if "." in name:
            try:
                return apps.get_model(name)
            except LookupError:
                return None
        return next(
            (m for m in self._page_models() if m.__name__.lower() == name.lower()),
            None,
        )

    @staticmethod
    def _resolve_obj(cands):
        for cand in cands:
            for m in apps.get_models():
                if (
                    m.__name__.lower() == cand.lower()
                    and m._meta.app_label in OBJ_APPS
                    and not issubclass(m, Page)
                ):
                    return m
        return None

    def _plan(self, feat):
        """How can objects of `feat` be attached to a lesson? -> (kind, detail, note)."""
        M = self.O.get(feat)
        if M is None:
            return None, None, "no model found"
        L, C_ = self.m["lesson"], self.m["course"]
        for f in M._meta.fields:
            if f.is_relation and f.many_to_one and f.related_model is not Page:
                try:
                    if issubclass(L, f.related_model) or issubclass(
                        C_,
                        f.related_model,
                    ):
                        return "fk", f.name, f"FK {M.__name__}.{f.name}"
                except TypeError:
                    pass
        for f in L._meta.many_to_many:
            if f.related_model is M:
                return "m2m", f.name, f"M2M {L.__name__}.{f.name}"
        for sf in L._meta.get_fields():
            if not isinstance(sf, StreamField):
                continue
            for n, b in sf.stream_block.child_blocks.items():
                try:
                    if getattr(b, "target_model", None) is M:
                        return (
                            "stream",
                            (sf.name, n, "single"),
                            f"StreamField {sf.name}.{n}",
                        )
                    if (
                        isinstance(b, ListBlock)
                        and getattr(b.child_block, "target_model", None) is M
                    ):
                        return (
                            "stream",
                            (sf.name, n, "list"),
                            f"StreamField {sf.name}.{n} (list)",
                        )
                except Exception:
                    continue
        for r in L._meta.related_objects:
            if r.one_to_many:
                for f in r.related_model._meta.fields:
                    if f.is_relation and f.many_to_one and f.related_model is M:
                        return (
                            "inline",
                            (r.field.name, f.name, r.related_model),
                            f"inline {r.related_model.__name__}",
                        )
        return None, None, f"{M.__name__} found but no link from {L.__name__}"

    # ── entry point ──
    def handle(self, *a, dry_run, update, draft, export, no_objects, **kw):
        MAP.clear()
        MISS.clear()
        self.update, self.publish = update, not draft
        self.stats = dict(created=0, updated=0, skipped=0)
        self.m = {k: self._resolve(v) for k, v in MODELS.items()}
        missing = [k for k in ("course", "lesson") if self.m[k] is None]
        if missing:
            avail = "\n".join(
                f"  {m._meta.label}  (parents: {[p.__name__ for p in m.allowed_parent_page_models()]})"
                for m in self._page_models()
            )
            raise CommandError(
                f"no page model for {missing}. Set MODELS to one of:\n{avail}",
            )
        self.O = (
            {} if no_objects else {k: self._resolve_obj(v) for k, v in OBJECTS.items()}
        )
        self.plans = {k: self._plan(k) for k in OBJECTS}
        self.rep = {k: dict(objs=0, reused=0, fallback=0, err=set()) for k in OBJECTS}
        bf = _field(self.m["lesson"], FIELDS["body"])
        self.body_field = bf.name if bf else None
        try:
            with transaction.atomic():
                self.seed()
                if dry_run:
                    transaction.set_rollback(True)
        except ValidationError as e:
            raise CommandError(
                f"validation failed: {getattr(e, 'message_dict', e)} -> set it via EXTRA",
            ) from e
        if export:
            self.export(Path(export))
        self.report(dry_run)

    # ── tree ──
    def seed(self):
        site = Site.objects.filter(is_default_site=True).first()
        parent = site.root_page if site else Page.get_first_root_node()
        if self.m["index"]:
            index = self.m["index"].objects.first()
            if index is None:
                index = self._upsert(
                    parent,
                    "index",
                    "Learn",
                    "learn",
                    {},
                    None,
                    "Learn Python and more on PyVerse.",
                )
            parent = index
        if self.m["track"]:
            parent = self._upsert(
                parent,
                "track",
                TRACK[0],
                TRACK[1],
                {},
                None,
                TRACK[2],
            )
        total = sum(BY_TITLE[t][1] for _, ts in MODULES for t in ts)
        self.course = self._upsert(
            parent,
            "course",
            COURSE["title"],
            COURSE["slug"],
            {
                "summary": COURSE["summary"],
                "level": ("beginner", "intro", "easy"),
                "kind": ("course",),
                "minutes": total,
                "tags": COURSE["tags"],
                "objectives": COURSE["obj"],
            },
            parse(COURSE_MD),
            COURSE["summary"],
        )
        for mtitle, titles in MODULES:
            mparent = self.course
            if self.m["module"]:
                mparent = self._upsert(
                    self.course,
                    "module",
                    mtitle,
                    slugify(mtitle),
                    {"summary": ", ".join(titles)},
                    None,
                    f"{mtitle}: " + ", ".join(titles),
                )
            for t in titles:
                self._lesson(mparent, mtitle, BY_TITLE[t])

    def _upsert(
        self,
        parent,
        key,
        title,
        slug,
        fields,
        segs,
        desc,
        seo=None,
        finish=True,
    ):
        Model = self.m[key]
        existing = parent.get_children().filter(slug=slug).first()
        if existing and not self.update:
            self.stats["skipped"] += 1
            self.stdout.write(f"  skip    {key:6} {slug}")
            return existing.specific
        page = (
            existing.specific
            if existing
            else Model(title=title, slug=slug, **EXTRA.get(key, {}))
        )
        page.title = title
        page.search_description = desc[:255]
        if seo:
            page.seo_title = seo[:255]
        for k, v in fields.items():
            _set(page, k, v)
        if segs:
            _set_body(page, segs, required=(key == "lesson"))
        if existing:
            page.save()
            self.stats["updated"] += 1
        else:
            page.live = self.publish
            parent.add_child(instance=page)
            self.stats["created"] += 1
        if "tags" in fields and _tags(page, fields["tags"]):
            page.save()
        self.stdout.write(f"  {'update' if existing else 'create'}  {key:6} {slug}")
        if finish:
            self._finish(page)
        return page

    def _finish(self, page):
        rev = page.save_revision()
        if self.publish:
            rev.publish()

    # ── one lesson with all its extras ──
    def _lesson(self, parent, mod_title, L):
        title, mins, summ, md = L
        if (
            not self.update
            and parent.get_children().filter(slug=slugify(title)).exists()
        ):
            self.stats["skipped"] += 1
            self.stdout.write(f"  skip    lesson {slugify(title)}")
            return
        x = EXTRAS[title]
        LM = self.m["lesson"]
        inline = {
            k
            for k, fk in (
                ("obj", "objectives"),
                ("take", "takeaways"),
                ("mist", "mistakes"),
            )
            if _field(LM, FIELDS[fk]) is None
        }
        feats = {
            "question": x["quiz"],
            "flashcard": x["cards"],
            "challenge": [x["ch"]] if x["ch"] else [],
        }
        todo = {f: s for f, s in feats.items() if s and self.plans[f][0]}
        inline |= {f for f, s in feats.items() if s and f not in todo}
        fields = {
            "summary": summ,
            "minutes": mins,
            "level": (x["diff"], "beginner", "easy"),
            "objectives": x["obj"],
            "takeaways": x["take"],
            "mistakes": x["mist"],
            "tags": x["tags"],
            "module": mod_title,
        }
        page = self._upsert(
            parent,
            "lesson",
            title,
            slugify(title),
            fields,
            parse(sections_md(md, x, inline)),
            summ,
            seo=f"{title} | {COURSE['title']}",
            finish=False,
        )
        extra, failed = [], set()
        for feat, specs in todo.items():
            kind, det, _ = self.plans[feat]
            try:
                with transaction.atomic():
                    objs = [self._make(feat, s, page, x) for s in specs]
                    extra += self._attach(page, kind, det, objs)
            except Exception as e:
                failed.add(feat)
                self.rep[feat]["fallback"] += 1
                self.rep[feat]["err"].add(f"{type(e).__name__}: {e}"[:200])
        if failed or extra:
            _set_body(page, parse(sections_md(md, x, inline | failed)), True, extra)
        if todo:
            page.save()
        self._finish(page)

    # ── extras ──
    def _make(self, feat, spec, page, x):
        M, T, tags = self.O[feat], OBJ[feat], x["tags"]
        if feat == "question":
            prompt, opts, idx, why = spec
            ident = ("prompt", prompt)
        elif feat == "flashcard":
            front, back = spec
            ident = ("front", front)
        else:
            ident = ("title", spec["title"])
        idf = _field(M, T[ident[0]])
        if idf is not None:
            found = M._default_manager.filter(
                **{idf.name: _trunc(idf, ident[1])},
            ).first()
            if found is not None:
                self.rep[feat]["reused"] += 1
                return found
        obj = M(**EXTRA.get(feat, {}))
        child = None
        if feat == "question":
            child = self._fill_question(obj, T, prompt, opts, idx, why, x["diff"], tags)
        elif feat == "flashcard":
            for k, v in (("front", front), ("back", back), ("tags", tags)):
                _set(obj, k, v, T)
        else:
            pat = [spec["pat"]] if spec["pat"] else []
            for k, v in (
                ("title", spec["title"]),
                ("slug", slugify(spec["title"])),
                ("statement", spec["statement"]),
                ("starter", spec["starter"]),
                ("solution", spec["solution"]),
                ("tests", tests_src(spec)),
                ("hints", spec["hints"]),
                ("function", spec["fn"]),
                ("difficulty", (spec["diff"], "easy", "beginner")),
                ("tags", tags + pat),
            ):
                _set(obj, k, v, T)
        _link_fk(obj, page, self.course)
        obj.save()
        if child:
            RM, fkn, tn, bn = child
            for i, o in enumerate(opts):
                kw = {fkn: obj, tn: o, bn: i == idx}
                if any(f.name == "sort_order" for f in RM._meta.fields):
                    kw["sort_order"] = i
                RM(**kw).save()
        if _tags(
            obj,
            tags + ([spec["pat"]] if feat == "challenge" and spec["pat"] else []),
            T["tags"],
        ):
            obj.save()
        self.rep[feat]["objs"] += 1
        return obj

    @staticmethod
    def _fill_question(obj, T, prompt, opts, idx, why, diff, tags):
        M = type(obj)
        _set(obj, "prompt", prompt, T)
        _set(obj, "explanation", why, T)
        _set(obj, "difficulty", (diff, "easy", "beginner"), T)
        _set(obj, "tags", tags, T)
        of, af = _field(M, T["options"]), _field(M, T["answer"])
        if of is not None and not isinstance(of, StreamField):
            if af is not None:
                _set(obj, "options", list(opts), T)
                av = _answer_value(af, opts, idx)
                if av is not None:
                    setattr(obj, af.name, av)
                    MAP[(M.__name__, "answer")].add(af.name)
            elif isinstance(of, models.JSONField):
                setattr(
                    obj,
                    of.name,
                    [{"text": o, "is_correct": i == idx} for i, o in enumerate(opts)],
                )
                MAP[(M.__name__, "options")].add(of.name)
            else:
                _set(obj, "options", list(opts), T)
            return None
        child = _option_model(M)
        if child is None:
            raise CommandError(
                f"{M.__name__}: no options field and no option child model",
            )
        return child

    def _attach(self, page, kind, det, objs):
        """Link objs to the lesson. Returns extra StreamField items for the body."""
        if kind == "fk":
            return []
        if kind == "m2m":
            getattr(page, det).add(*objs)
            return []
        if kind == "inline":
            fkp, fko, RM = det
            for i, o in enumerate(objs):
                if not RM._default_manager.filter(**{fkp: page, fko: o}).exists():
                    kw = {fkp: page, fko: o}
                    if any(f.name == "sort_order" for f in RM._meta.fields):
                        kw["sort_order"] = i
                    RM(**kw).save()
            return []
        field, bname, mode = det
        items = [(bname, objs)] if mode == "list" else [(bname, o) for o in objs]
        if field == self.body_field:
            return items
        setattr(page, field, items)
        return []

    # ── output ──
    def report(self, dry_run):
        w = self.stdout.write
        w("\nCOVERAGE REPORT" + (" (dry-run, rolled back)" if dry_run else ""))
        w(
            f"  pages: {self.stats}  (lesson objectives/takeaways/mistakes without a field are rendered inline in the body)",
        )
        for model in sorted({k[0] for k in list(MAP) + list(MISS)}):
            if model not in {
                m.__name__ for m in list(self.m.values()) + list(self.O.values()) if m
            }:
                continue
            got = ", ".join(
                f"{k}->{'/'.join(sorted(v))}"
                for (mn, k), v in sorted(MAP.items())
                if mn == model
            )
            miss = ", ".join(
                sorted(
                    {k for (mn, k), n in MISS.items() if mn == model}
                    - {k for (mn, k) in MAP if mn == model},
                ),
            )
            w(f"  {model:14} stored: {got or '-'}")
            if miss:
                w(f"  {'':14} not stored as fields: {miss}")
        for k in ("index", "track", "module"):
            if self.m[k] is None:
                w(f"  {k}: no model, level skipped")
        for feat in OBJECTS:
            M, (_, _, note) = self.O.get(feat), self.plans[feat]
            r = self.rep[feat]
            label = M._meta.label if M else "-"
            w(
                f"  {feat:10} model={label}  link={note}  created={r['objs']} reused={r['reused']} inline-fallback-lessons={r['fallback']}",
            )
            for e in sorted(r["err"]):
                w(f"             error: {e}")
        w(self.style.SUCCESS("done"))

    def export(self, out):
        out.mkdir(parents=True, exist_ok=True)
        everything = {"obj", "take", "mist", "question", "flashcard", "challenge"}
        n = 0
        for mtitle, titles in MODULES:
            for t in titles:
                n += 1
                _, mins, summ, md = BY_TITLE[t]
                x = EXTRAS[t]
                fm = (
                    f'---\ntitle: "{t}"\nmodule: "{mtitle}"\nminutes: {mins}\ndifficulty: {x["diff"]}\n'
                    f'tags: {json.dumps(x["tags"])}\nsummary: "{summ}"\n---\n'
                )
                (out / f"{n:02d}-{slugify(t)}.md").write_text(
                    fm + sections_md(md, x, everything) + "\n",
                    encoding="utf-8",
                )
        (out / "00-course.md").write_text(
            f'---\ntitle: "{COURSE["title"]}"\nsummary: "{COURSE["summary"]}"\n---\n'
            + COURSE_MD.strip("\n")
            + "\n",
            encoding="utf-8",
        )
        self.stdout.write(f"exported {n + 1} files -> {out}")
