---
title: What Is a Game Worth?
minutes: 15
---

Roll a die and get that many rupees. It costs 4 to play. Would you?

The **expected value** is the average result over many plays: each outcome times its chance, all added up.

```python run
import random

value = sum(range(1, 7)) / 6
print("average prize:", value, "profit per play:", value - 4)

for n in (10, 1_000, 100_000):
    print(n, "plays:", sum(random.randint(1, 6) - 4 for _ in range(n)) / n)
```

You can win a few rounds. Play long enough and you lose about 0.5 a round.

## Your turn

```python exercise
def expected_value(outcomes):
    """outcomes is a list of (prize, probability) pairs."""
    # TODO
    pass


# tests
assert expected_value([(10, 0.5), (0, 0.5)]) == 5
assert expected_value([(100, 0.25), (0, 0.75)]) == 25
```

```python solution
def expected_value(outcomes):
    return sum(prize * p for prize, p in outcomes)
```
