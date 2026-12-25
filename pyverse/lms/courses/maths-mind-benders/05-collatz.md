---
title: The Puzzle Nobody Can Solve
minutes: 10
---

Take any whole number. If it is even, halve it. If odd, triple it and add 1. Repeat. Every number ever tried reaches 1, yet **nobody has proved** that all of them do.

```python run
def path(n):
    steps = [n]
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        steps.append(n)
    return steps

p = path(27)
print(len(p) - 1, "steps, peak", max(p))
for value in p[::4]:
    print("#" * (value * 60 // max(p)), value)
```

## Your turn

Find the starting number below `limit` with the longest path.

```python exercise
def longest_start(limit):
    # TODO: count steps for each start
    pass


# tests
assert longest_start(10) == 9
assert longest_start(100) == 97
```

```python solution
def longest_start(limit):
    def steps(n):
        count = 0
        while n != 1:
            n = n // 2 if n % 2 == 0 else 3 * n + 1
            count += 1
        return count

    return max(range(1, limit), key=steps)
```
