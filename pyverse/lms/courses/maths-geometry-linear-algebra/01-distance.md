---
title: Pythagoras and Distance
minutes: 12
---

In a right triangle, the squares of the two short sides add to the square of the long side. That gives the distance between two points.

```python run
from math import dist, hypot

print(hypot(3, 4))
print(dist((1, 2), (4, 6)))
```

## Your turn

```python exercise
def nearest(point, others):
    # TODO: which of others is closest to point?
    pass


# tests
assert nearest((0, 0), [(5, 5), (1, 2), (-3, 0)]) == (1, 2)
```

```python solution
from math import dist

def nearest(point, others):
    return min(others, key=lambda p: dist(point, p))
```
