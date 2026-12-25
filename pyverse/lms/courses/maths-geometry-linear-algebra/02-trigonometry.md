---
title: Angles and Trigonometry
minutes: 20
---

Walk around a circle of radius 1. Your across position is the **cosine** of the angle and your height is the **sine**. Python measures angles in radians.

```python run
from math import cos, sin, radians

for deg in range(0, 361, 30):
    a = radians(deg)
    print(f"{deg:3} {cos(a):6.2f} {sin(a):6.2f}", " " * int(20 + 20 * sin(a)) + "o")
```

## Your turn

```python exercise
def on_circle(radius, degrees):
    """Return (x, y) rounded to 3 places."""
    # TODO
    pass


# tests
assert on_circle(2, 0) == (2, 0)
assert on_circle(2, 90) == (0, 2)
```

```python solution
from math import cos, sin, radians

def on_circle(radius, degrees):
    a = radians(degrees)
    return (round(radius * cos(a), 3), round(radius * sin(a), 3))
```
