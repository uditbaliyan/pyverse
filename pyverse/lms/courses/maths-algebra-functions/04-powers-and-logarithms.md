---
title: Powers and Logarithms
minutes: 15
---

A logarithm answers "which power?". Since `2 ** 10` is 1024, the base 2 log of 1024 is 10.

```python run
from math import log, log2

print(log2(1024), log(1000, 10))
for n in (10, 1_000, 1_000_000):
    print(n, "items need about", round(log2(n)), "halvings")
```

That is why binary search is fast.

## Your turn

```python exercise
def years_to_double(rate):
    """Whole years until money at rate percent compound interest doubles."""
    # TODO: loop until the amount reaches 2
    pass


# tests
assert years_to_double(10) == 8
assert years_to_double(100) == 1
```

```python solution
def years_to_double(rate):
    amount, years = 1.0, 0
    while amount < 2:
        amount *= 1 + rate / 100
        years += 1
    return years
```
