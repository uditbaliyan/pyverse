---
title: Catching Fake Numbers
minutes: 15
---

Take the first digit of many numbers that grow over wide ranges. You might expect 1 to 9 to appear equally often. Look at powers of 2.

```python run
from collections import Counter
from math import log10

counts = Counter(str(2 ** n)[0] for n in range(1, 1001))
for d in "123456789":
    seen = counts[d] / 10
    law = log10(1 + 1 / int(d)) * 100
    print(d, f"seen {seen:5.1f}%  law {law:5.1f}%", "#" * int(seen))
```

About 30% start with 1. This is **Benford's law**. Auditors use it as a clue that figures may have been invented, because people tend to spread first digits too evenly. It is a clue, not proof.

## Your turn

```python exercise
def first_digit(n):
    """First non-zero digit of a whole number (sign ignored)."""
    # TODO
    pass


# tests
assert first_digit(4096) == 4
assert first_digit(-72) == 7
```

```python solution
def first_digit(n):
    return int(str(abs(n))[0])
```
