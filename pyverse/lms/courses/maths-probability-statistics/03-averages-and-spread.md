---
title: Averages and Spread
minutes: 20
---

The **mean** shares the total equally. The **median** is the middle value. The **standard deviation** shows how far values usually sit from the mean.

```python run
from statistics import mean, median, pstdev

salaries = [30, 32, 35, 36, 38, 400]
print(mean(salaries), median(salaries), pstdev(salaries))
```

One huge value drags the mean far from a typical person. The median barely moves.

## Your turn

```python exercise
def variance(values):
    """Mean squared distance from the mean."""
    # TODO: do not use statistics
    pass


# tests
assert variance([2, 4, 4, 4, 5, 5, 7, 9]) == 4
assert variance([3, 3]) == 0
```

```python solution
def variance(values):
    m = sum(values) / len(values)
    return sum((v - m) ** 2 for v in values) / len(values)
```
