---
title: The Birthday Paradox
minutes: 15
---

How many people must be in a room before two of them **probably** share a birthday? There are 365 days, so most people guess about 180.

```python run
def chance_shared(people):
    all_different = 1.0
    for i in range(people):
        all_different *= (365 - i) / 365
    return 1 - all_different

for n in (10, 23, 40, 70):
    print(n, "people:", round(chance_shared(n) * 100, 1), "%")
```

The trick is that you are not matching one birthday, you are matching every **pair**. 23 people make 253 pairs.

The same idea explains why hash functions collide much sooner than expected.

## Your turn

Return the smallest group whose chance of a match is at least `target`, for any number of `days`.

```python exercise
def smallest_group(target, days=365):
    # TODO: add people one at a time
    pass


# tests
assert smallest_group(0.5) == 23
assert smallest_group(0.99) == 57
```

```python solution
def smallest_group(target, days=365):
    different, people = 1.0, 0
    while 1 - different < target:
        different *= (days - people) / days
        people += 1
    return people
```
