---
title: Where the Bell Curve Comes From
minutes: 20
---

Add up many small random effects and the totals form a bell shape. This is the **central limit theorem**.

```python run
import random
from collections import Counter

heads = Counter(sum(random.random() < 0.5 for _ in range(20)) for _ in range(3000))
for k in range(3, 18):
    print(f"{k:2}", "#" * (heads[k] // 10))
```

## Your turn

```python exercise
def z_score(value, mean, sd):
    """How many standard deviations above the mean."""
    # TODO
    pass


# tests
assert z_score(130, 100, 15) == 2
assert z_score(85, 100, 15) == -1
```

```python solution
def z_score(value, mean, sd):
    return (value - mean) / sd
```
