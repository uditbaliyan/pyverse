---
title: Games You Can Always Win
minutes: 20
---

21 sticks. Take 1, 2 or 3 in turn. Whoever takes the last stick wins. This game has no luck at all, so it can be **solved**.

```python run
from functools import cache

@cache
def wins(sticks):
    return any(not wins(sticks - take) for take in (1, 2, 3) if take <= sticks)

print([n for n in range(1, 22) if not wins(n)])
```

The losing positions are the multiples of 4. Always leave your opponent one of them.

## Your turn

```python exercise
def best_take(sticks):
    """Sticks to take (1-3). Take 1 if the position is lost."""
    # TODO
    pass


# tests
assert best_take(21) == 1
assert best_take(7) == 3
assert best_take(8) == 1
```

```python solution
def best_take(sticks):
    return sticks % 4 or 1
```
