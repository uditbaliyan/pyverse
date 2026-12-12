---
title: Functions in Depth
minutes: 20
---

Functions are ordinary values in Python. You can pass them around, return them, store them in lists and build new ones on the fly. This lesson covers the tools that make that practical.

## Flexible arguments

`*args` collects extra positional arguments into a tuple. `**kwargs` collects extra keyword arguments into a dict.

```python run
def report(title, *values, sep=", ", **options):
    print(title, sep.join(map(str, values)), options)


report("Totals", 1, 2, 3, sep=" + ", color="red")
# Totals 1 + 2 + 3 {'color': 'red'}
```

Anything after `*` (or `*args`) is **keyword-only**, and anything before a `/` is **positional-only**. Both make a function's contract explicit:

```python run
def clamp(value, /, low=0, high=100):
    return max(low, min(high, value))


def connect(host, *, timeout=5):
    return f"{host} (timeout={timeout}s)"


print(clamp(150))  # 100
print(connect("db", timeout=2))
```

Calling `connect("db", 2)` raises `TypeError`, which stops a caller from passing a bare `2` that nobody can read.

## Unpacking into a call

The same stars work in the other direction:

```python run
def area(width, height):
    return width * height


size = (3, 4)
options = {"width": 5, "height": 6}
print(area(*size))  # 12
print(area(**options))  # 30
```

## Closures

A function defined inside another can use the outer function's variables, even after the outer function has returned. That captured environment is a **closure**.

```python run
def make_counter():
    count = 0

    def tick():
        nonlocal count
        count += 1
        return count

    return tick


a = make_counter()
b = make_counter()
print(a(), a(), a(), b())  # 1 2 3 1
```

Each call to `make_counter` creates a fresh `count`, so `a` and `b` are independent. Without `nonlocal`, `count += 1` would try to create a new local variable and fail.

## Functions as values

```python run
people = [("Ada", 36), ("Grace", 45), ("Linus", 28)]
print(sorted(people, key=lambda p: p[1]))
# [('Linus', 28), ('Ada', 36), ('Grace', 45)]

from functools import partial


def power(base, exp):
    return base**exp


square = partial(power, exp=2)
print(square(7))  # 49
```

`lambda` is fine for tiny throwaway functions like sort keys. Anything longer deserves a `def` and a name.

::: tip operator module
`operator.itemgetter(1)` and `operator.attrgetter("name")` are faster, clearer replacements for `lambda p: p[1]` and `lambda p: p.name`.
:::

## Practice

Write `compose(f, g)` that returns a new function computing `f(g(x))`.

```python exercise
def compose(f, g):
    """Return a function h where h(x) == f(g(x))."""
    # TODO: define and return an inner function
    pass


# tests
add_one = lambda x: x + 1
double = lambda x: x * 2
assert compose(add_one, double)(5) == 11
assert compose(double, add_one)(5) == 12
assert compose(str, len)("hello") == "5"
```

```python solution
def compose(f, g):
    def h(x):
        return f(g(x))

    return h
```
