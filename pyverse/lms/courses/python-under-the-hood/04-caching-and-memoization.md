---
title: Caching and Memoization
minutes: 20
---

The fastest computation is the one you skip. **Memoization** stores a function's results keyed by its arguments, so repeating a call returns the stored answer instead of recomputing. It trades memory for time, and it is safe for **pure** functions: ones whose result depends only on their arguments.

## functools.lru_cache

```python run
from functools import lru_cache


@lru_cache(maxsize=128)
def slow_square(n):
    print("computing", n)
    return n * n


slow_square(4)  # computing 4
slow_square(4)  # (silent: served from the cache)
slow_square(5)  # computing 5

print(slow_square.cache_info())
# CacheInfo(hits=1, misses=2, maxsize=128, currsize=2)
```

`maxsize` bounds memory by discarding the **least recently used** entry when full. `functools.cache` is the unbounded version, and `cache_clear()` empties either.

## Writing your own

The idea is a dictionary in a closure. Building it once shows there is no magic.

```python run
import functools


def memoize(func):
    cache = {}

    @functools.wraps(func)
    def wrapper(*args):
        if args not in cache:
            cache[args] = func(*args)
        return cache[args]

    wrapper.cache = cache
    return wrapper


@memoize
def collatz_length(n):
    if n == 1:
        return 1
    return 1 + collatz_length(n // 2 if n % 2 == 0 else 3 * n + 1)


print(collatz_length(27))  # 112
print(len(collatz_length.cache))  # 112 (every step was stored)
```

## What can be cached

The arguments become a dictionary key, so they must be **hashable**.

```python run
from functools import cache


@cache
def total(items):
    return sum(items)


print(total((1, 2, 3)))  # 6

try:
    total([1, 2, 3])
except TypeError as error:
    print(type(error).__name__)  # TypeError (lists are unhashable)
```

Pass a tuple instead of a list when you want to cache on a sequence.

## When caching goes wrong

::: warning Common pitfalls
- **Impure functions.** Caching a function that reads the clock, a file or a database returns stale answers forever.
- **Mutable results.** The cache hands back the *same object* each time. If the caller mutates it, every later caller sees the change.
- **Unbounded growth.** `@cache` on a function with endlessly varied arguments is a slow memory leak. Prefer `lru_cache(maxsize=...)`.
- **Methods.** Decorating a method caches on `self` too, which keeps instances alive. For a per-instance value use `functools.cached_property`.
:::

```python run
from functools import cache


@cache
def make_list():
    return []


make_list().append("oops")
print(make_list())  # ['oops']  (the shared result was changed)
```

## Practice

Extend `memoize` so it also works when the function is called with **keyword** arguments, treating `add(1, b=2)` the same every time. Build the key from the positional arguments plus the sorted keyword items.

```python exercise
import functools


def memoize(func):
    """Cache results by positional and keyword arguments."""
    # TODO: key = (args, tuple(sorted(kwargs.items())))
    return func


# tests
calls = []


@memoize
def add(a, b=0):
    calls.append((a, b))
    return a + b


assert add(1, b=2) == 3
assert add(1, b=2) == 3
assert len(calls) == 1
assert add(1) == 1
assert add(2, b=2) == 4
assert len(calls) == 3
assert add.__name__ == "add"
```

```python solution
import functools


def memoize(func):
    cache = {}

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        key = (args, tuple(sorted(kwargs.items())))
        if key not in cache:
            cache[key] = func(*args, **kwargs)
        return cache[key]

    return wrapper
```
