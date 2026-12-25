---
title: Sequences and Series
minutes: 15
---

An **arithmetic** sequence adds the same amount each step. A **geometric** one multiplies by the same amount. A **series** is the running total.

```python run
total, term = 0, 1
for step in range(1, 11):
    term /= 2
    total += term
    print(step, term, total)
```

Halves never push the total past 1. The series **converges**.

## Your turn

```python exercise
def geometric(first, ratio, count):
    """Return the first count terms as a list."""
    # TODO
    pass


# tests
assert geometric(3, 2, 4) == [3, 6, 12, 24]
assert geometric(5, 1, 0) == []
```

```python solution
def geometric(first, ratio, count):
    return [first * ratio ** i for i in range(count)]
```
