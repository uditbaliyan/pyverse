---
title: Solve Anything by Halving
minutes: 20
---

Some equations, such as `x**5 - x - 1 = 0`, have no neat formula. But if a function is negative at one end and positive at the other, and has no jumps, it crosses zero between them.

```python run
def f(x):
    return x ** 5 - x - 1

low, high = 1.0, 2.0
for step in range(30):
    mid = (low + high) / 2
    if f(mid) < 0:
        low = mid
    else:
        high = mid
    if step % 5 == 0:
        print(step, mid, f(mid))
print("root is about", low)
```

## Your turn

```python exercise
def bisect_root(f, low, high):
    """f(low) < 0 < f(high). Return a root to within 1e-9."""
    # TODO
    pass


# tests
assert abs(bisect_root(lambda x: x * x - 2, 0, 2) - 2 ** 0.5) < 1e-8
```

```python solution
def bisect_root(f, low, high):
    while high - low > 1e-9:
        mid = (low + high) / 2
        if f(mid) < 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2
```
