---
title: Complex Numbers Rotate
minutes: 20
---

Define `j` so that `j * j` is -1. Then a complex number is a point, and multiplying by `1j` turns it a quarter turn.

```python run
z = 3 + 1j
for turn in range(5):
    print(turn, z)
    z *= 1j
```

## Your turn

```python exercise
def rotate(z, degrees):
    # TODO: multiply by a number of length 1
    pass


# tests
assert abs(rotate(1, 90) - 1j) < 1e-9
assert abs(rotate(2j, 180) + 2j) < 1e-9
```

```python solution
from cmath import rect
from math import radians

def rotate(z, degrees):
    return z * rect(1, radians(degrees))
```
