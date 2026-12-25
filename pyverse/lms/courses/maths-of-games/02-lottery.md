---
title: Can You Beat the Lottery?
minutes: 20
---

Pick 6 numbers out of 49. To win the jackpot, all six must match.

```python run
from math import comb

total = comb(49, 6)
print("possible tickets:", total)
print("years at one ticket a week:", total // 52)
for k in range(7):
    ways = comb(6, k) * comb(43, 6 - k)
    print(k, "matches: 1 in", round(total / ways))
```

Now play 100,000 tickets.

```python run
import random

draw = set(random.sample(range(1, 50), 6))
results = [len(draw & set(random.sample(range(1, 50), 6))) for _ in range(100_000)]
for k in range(7):
    print(k, results.count(k))
```

Every ticket has the same chance, so "lucky" numbers change nothing. Avoiding popular numbers only means sharing a prize with fewer people.

## Your turn

```python exercise
def jackpot_odds(numbers, picks):
    """How many different tickets exist?"""
    # TODO
    pass


# tests
assert jackpot_odds(49, 6) == 13983816
assert jackpot_odds(5, 2) == 10
```

```python solution
from math import comb

def jackpot_odds(numbers, picks):
    return comb(numbers, picks)
```
