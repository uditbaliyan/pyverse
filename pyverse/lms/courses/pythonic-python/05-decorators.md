---
title: Decorators
minutes: 22
---

A **decorator** is a function that takes a function and returns a replacement. The `@name` line above a `def` is shorthand for one assignment.

```python skip
@shout
def greet(): ...


# is exactly the same as
def greet(): ...


greet = shout(greet)
```

## Your first decorator

The replacement usually wraps the original: it does something before or after, then calls it.

```python run
import functools


def shout(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        return result.upper()

    return wrapper


@shout
def greet(name):
    return f"hello, {name}"


print(greet("ada"))  # HELLO, ADA
print(greet.__name__)  # greet
```

`*args, **kwargs` lets the wrapper accept whatever the original does. `functools.wraps` copies the original's name and docstring onto the wrapper; without it every decorated function would call itself `wrapper`, which makes tracebacks and documentation confusing.

## A timing decorator

A realistic one, using `try`/`finally` so the time is reported even if the function raises:

```python run
import functools
import time


def timed(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            print(f"{func.__name__} took {elapsed:.6f}s")

    return wrapper


@timed
def total(n):
    return sum(range(n))


print(total(1_000_000))
```

## Decorators that take arguments

To write `@repeat(3)` you need one more layer: a function that takes the argument and *returns* the real decorator.

```python run
import functools


def repeat(times):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for _ in range(times):
                result = func(*args, **kwargs)
            return result

        return wrapper

    return decorator


@repeat(3)
def hello():
    print("hello")


hello()  # prints three times
```

Read it from the outside in: `repeat(3)` runs first and returns `decorator`, which is then applied to `hello`.

## Decorators you already use

Python's standard library is full of them: `@property`, `@staticmethod`, `@classmethod`, `@functools.cache` and `@dataclass` are all decorators.

```python run
from functools import cache


@cache
def slow_square(n):
    print("computing", n)
    return n * n


print(slow_square(4))  # computing 4, then 16
print(slow_square(4))  # 16 (from the cache, no print)
```

::: warning Order matters
Decorators apply from the bottom up. With `@a` above `@b` above `def f`, the result is `a(b(f))`.
:::

## Practice

Write `count_calls`, a decorator that records how many times the function has been called in a `calls` attribute on the wrapper.

```python exercise
import functools


def count_calls(func):
    """Decorate func so that func.calls counts invocations."""
    # TODO: wrap func, bump wrapper.calls on each call, start it at 0
    pass


# tests
@count_calls
def hi():
    return "hi"


assert hi.calls == 0
hi()
hi()
assert hi.calls == 2
assert hi() == "hi"
assert hi.__name__ == "hi"
```

```python solution
import functools


def count_calls(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        wrapper.calls += 1
        return func(*args, **kwargs)

    wrapper.calls = 0
    return wrapper
```
