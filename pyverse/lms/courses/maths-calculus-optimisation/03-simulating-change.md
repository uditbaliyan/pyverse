---
title: Simulating Change
minutes: 20
---

If you know how fast something changes now, take a small step, recompute and repeat. This is **Euler's method**. A hot drink cools faster when it is far from room temperature.

```python run
temp, room = 90.0, 22.0
for minute in range(0, 31):
    if minute % 5 == 0:
        print(f"{minute:2} min {temp:5.1f}", "#" * int(temp / 3))
    temp += -0.1 * (temp - room)
```

## Your turn

```python exercise
def grow(start, rate, steps):
    """Each step adds rate times the current amount."""
    # TODO
    pass


# tests
assert grow(100, 0.5, 2) == 225
assert grow(7, 0.1, 0) == 7
```

```python solution
def grow(start, rate, steps):
    for _ in range(steps):
        start += rate * start
    return start
```
