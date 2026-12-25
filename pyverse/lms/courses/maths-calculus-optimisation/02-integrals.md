---
title: Areas and Integrals
minutes: 20
---

The area under a curve can be cut into thin strips. More strips, better answer.

```python run
def area(n):
    width = 1 / n
    return sum((1 - ((i + 0.5) * width) ** 2) ** 0.5 * width for i in range(n))

for n in (4, 100, 10_000):
    print(n, 4 * area(n))
```

That is a quarter circle, so four of them give π.

## Your turn

```python exercise
def integrate(f, a, b, n=10_000):
    # TODO: midpoint strips
    pass


# tests
assert abs(integrate(lambda x: x * x, 0, 3) - 9) < 1e-4
```

```python solution
def integrate(f, a, b, n=10_000):
    width = (b - a) / n
    return sum(f(a + (i + 0.5) * width) for i in range(n)) * width
```
