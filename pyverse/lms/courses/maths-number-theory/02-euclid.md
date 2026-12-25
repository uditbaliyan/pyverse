---
title: Euclid's Algorithm
minutes: 15
---

The greatest common divisor of two numbers also divides their remainder. Replace the pair until the remainder is zero.

```python run
def gcd(a, b):
    while b:
        print(a, b)
        a, b = b, a % b
    return a

print("gcd =", gcd(1071, 462))
```

## Your turn

```python exercise
def lcm(a, b):
    """Lowest common multiple of two positive integers."""
    # TODO: use math.gcd
    pass


# tests
assert lcm(4, 6) == 12
assert lcm(7, 5) == 35
```

```python solution
from math import gcd

def lcm(a, b):
    return a * b // gcd(a, b)
```
