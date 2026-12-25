---
title: Slopes and Derivatives
minutes: 20
---

A curve's slope changes from point to point. Zoom in until it looks straight, then measure rise over run. That is the **derivative**.

```python run
def f(x):
    return x * x

for h in (1, 0.1, 0.001, 0.00001):
    print(h, (f(3 + h) - f(3)) / h)
```

The values settle on 6, which is `2 * x` at 3.

## Your turn

```python exercise
def slope(f, x, h=1e-5):
    # TODO: look h to each side of x
    pass


# tests
assert abs(slope(lambda x: x ** 3, 2) - 12) < 1e-4
assert abs(slope(lambda x: 5 * x, 9) - 5) < 1e-4
```

```python solution
def slope(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)
```
