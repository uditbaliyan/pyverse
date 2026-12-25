---
title: Functions and Graphs
minutes: 20
---

A function gives exactly one output for each input. A graph shows all of those pairs at once.

```python run
def plot(f, xs, ys):
    for y in range(max(ys), min(ys) - 1, -1):
        print("".join("*" if round(f(x)) == y else ("|" if x == 0 else " ") for x in xs))

plot(lambda x: x * x / 4, range(-10, 11), range(0, 26))
```

Change the lambda to `2 * x + 5` or `25 - x * x / 4` and predict the shape first.

## Your turn

Functions can be chained: the output of one feeds the next.

```python exercise
def compose(f, g):
    """Return the function x -> f(g(x))."""
    # TODO
    pass


# tests
assert compose(lambda x: x + 1, lambda x: x * 2)(5) == 11
assert compose(str, abs)(-3) == "3"
```

```python solution
def compose(f, g):
    return lambda x: f(g(x))
```
