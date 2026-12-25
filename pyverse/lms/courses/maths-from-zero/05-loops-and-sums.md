---
title: Loops and Sums
minutes: 15
---

The symbol Σ means "add all of these". In Python it is a loop, or `sum`.

```python run
total = 0
for n in range(1, 101):
    total += n
print(total, sum(range(1, 101)), 100 * 101 // 2)
```

A young Gauss is said to have seen the shortcut: pair 1 with 100, 2 with 99, and so on. That gives 50 pairs of 101.

## Your turn

```python exercise
def sum_of_squares(n):
    # TODO: 1*1 + 2*2 + ... + n*n
    pass


# tests
assert sum_of_squares(3) == 14
assert sum_of_squares(0) == 0
```

```python solution
def sum_of_squares(n):
    return sum(k * k for k in range(1, n + 1))
```
