---
title: Fractions, Decimals and a Surprise
minutes: 15
---

Computers store floats in binary, where 0.1 cannot be written exactly.

```python run
from fractions import Fraction
from math import isclose

print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3, isclose(0.1 + 0.2, 0.3))
print(Fraction(1, 10) + Fraction(2, 10))
print(Fraction(1, 2) + Fraction(1, 3))
```

Compare floats with `isclose`. Use `Fraction` when the answer must be exact.

## Your turn

```python exercise
from fractions import Fraction

def pizza_left(eaten):
    """eaten is a list of Fractions of one pizza."""
    # TODO
    pass


# tests
assert pizza_left([Fraction(1, 4), Fraction(1, 2)]) == Fraction(1, 4)
assert pizza_left([]) == 1
```

```python solution
from fractions import Fraction

def pizza_left(eaten):
    return 1 - sum(eaten, Fraction(0))
```
