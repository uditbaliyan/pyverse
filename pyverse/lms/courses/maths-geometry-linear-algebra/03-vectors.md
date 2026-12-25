---
title: Vectors
minutes: 20
---

A vector is a list of numbers meaning a step or a set of features. The **dot product** measures how much two vectors point the same way.

```python run
from math import hypot

def dot(a, b):
    return sum(x * y for x, y in zip(a, b))

def similarity(a, b):
    return dot(a, b) / (hypot(*a) * hypot(*b))

# taste scores: action, romance, comedy
you = [5, 1, 3]
print(similarity(you, [4, 0, 4]))
print(similarity(you, [0, 5, 1]))
```

This cosine similarity is used in search and recommendation systems.

## Your turn

```python exercise
def is_perpendicular(a, b):
    # TODO
    pass


# tests
assert is_perpendicular([1, 0], [0, 7])
assert not is_perpendicular([1, 1], [1, 0])
```

```python solution
def is_perpendicular(a, b):
    return sum(x * y for x, y in zip(a, b)) == 0
```
