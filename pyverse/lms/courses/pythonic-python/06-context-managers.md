---
title: Context Managers and the with Statement
minutes: 18
---

Some things must be undone: a file closed, a lock released, a temporary change reverted. The `with` statement guarantees the cleanup runs, even if the code inside raises.

```python skip
with open("notes.txt") as f:
    text = f.read()
# f is closed here, whatever happened above
```

## How it works

An object used in `with` provides two methods. `__enter__` runs on the way in and its return value is bound by `as`. `__exit__` runs on the way out, always, and receives the exception (if there was one). If `__exit__` returns a true value the exception is swallowed.

```python run
class Suppressor:
    def __init__(self, *errors):
        self.errors = errors

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return exc_type is not None and issubclass(exc_type, self.errors)


with Suppressor(KeyError):
    {}["missing"]

print("still running")
```

## The easy way: @contextmanager

Writing a class is a lot of ceremony. `contextlib.contextmanager` turns a generator with a single `yield` into a context manager. Code before the `yield` is the setup, code after is the cleanup.

```python run
from contextlib import contextmanager


@contextmanager
def announce(name):
    print(f"enter {name}")
    try:
        yield name.upper()
    finally:
        print(f"exit {name}")


with announce("db") as label:
    print("working with", label)
# enter db
# working with DB
# exit db
```

The `try`/`finally` is what keeps the cleanup running when the body raises.

## Ready-made helpers

```python run
import io
from contextlib import redirect_stdout, suppress

with suppress(ZeroDivisionError):
    1 / 0

buffer = io.StringIO()
with redirect_stdout(buffer):
    print("captured")

print(repr(buffer.getvalue()))  # 'captured\n'
```

::: tip Real-world uses
Open files, take a lock (`with lock:`), open a database transaction, change the working directory, time a block of code, or patch something temporarily in a test.
:::

## Practice

Write `temp_attr(obj, name, value)`, a context manager that sets an attribute and restores the old value afterwards, even when the block fails.

```python exercise
from contextlib import contextmanager


@contextmanager
def temp_attr(obj, name, value):
    """Temporarily set obj.name = value."""
    # TODO: remember the old value, set the new one, yield, restore in finally
    yield


# tests
class Config:
    debug = False


with temp_attr(Config, "debug", True):
    assert Config.debug is True
assert Config.debug is False

try:
    with temp_attr(Config, "debug", True):
        raise RuntimeError("boom")
except RuntimeError:
    pass
assert Config.debug is False
```

```python solution
from contextlib import contextmanager


@contextmanager
def temp_attr(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)
```
