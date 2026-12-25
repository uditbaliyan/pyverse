---
title: Probability by Simulation
minutes: 15
---

Probability is the share of successful outcomes in the long run. When the sum is hard, run the experiment many times.

```python run
import random

for trials in (10, 1_000, 100_000):
    hits = sum(random.randint(1, 6) + random.randint(1, 6) == 7 for _ in range(trials))
    print(trials, hits / trials, "exact", 1 / 6)
```

More trials bring the estimate closer: the **law of large numbers**.

## Your turn

Count exactly, over all outcomes.

```python exercise
def dice_probability(total):
    """Chance that two dice add to total."""
    # TODO
    pass


# tests
assert dice_probability(7) == 6 / 36
assert dice_probability(13) == 0
```

```python solution
def dice_probability(total):
    return sum(a + b == total for a in range(1, 7) for b in range(1, 7)) / 36
```
