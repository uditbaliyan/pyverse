---
title: Solving Equations
minutes: 15
---

An equation asks which input makes both sides equal. For `a*x + b = 0` you undo each step: subtract `b`, then divide by `a`. Squares give up to two answers.

```python run
from math import sqrt

def quadratic(a, b, c):
    d = b * b - 4 * a * c
    if d < 0:
        return []
    return sorted({(-b - sqrt(d)) / (2 * a), (-b + sqrt(d)) / (2 * a)})

print(quadratic(1, -5, 6))
print(quadratic(1, 2, 1))
print(quadratic(1, 0, 1))
```

## Your turn

```python exercise
def solve_linear(a, b):
    """Solve a*x + b = 0. Return None when a is 0."""
    # TODO
    pass


# tests
assert solve_linear(2, -8) == 4
assert solve_linear(0, 3) is None
```

```python solution
def solve_linear(a, b):
    return None if a == 0 else -b / a
```
