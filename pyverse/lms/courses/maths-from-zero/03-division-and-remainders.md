---
title: Division and Remainders
minutes: 15
---

`//` asks how many whole times a number fits. `%` asks what is left over.

```python run
minutes = 500
print(minutes // 60, "hours", minutes % 60, "minutes")
print([n for n in range(1, 21) if n % 3 == 0])
```

::: tip Even or odd
`n % 2 == 0` is true exactly when `n` is even.
:::

## Your turn

```python exercise
def split_seconds(total):
    """Return (hours, minutes, seconds)."""
    # TODO: divmod(a, b) gives (a // b, a % b)
    pass


# tests
assert split_seconds(3725) == (1, 2, 5)
assert split_seconds(59) == (0, 0, 59)
```

```python solution
def split_seconds(total):
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    return hours, minutes, seconds
```
