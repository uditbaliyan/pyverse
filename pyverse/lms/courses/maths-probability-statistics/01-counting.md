---
title: Counting Without Listing
minutes: 20
---

Permutations count ordered arrangements. Combinations count selections where order does not matter.

```python run
from itertools import combinations, permutations
from math import comb, perm

team = "ABCD"
print(len(list(permutations(team, 2))), perm(4, 2))
print(list(combinations(team, 2)), comb(4, 2))
```

## Your turn

```python exercise
def handshakes(people):
    """Everyone shakes hands once with everyone else."""
    # TODO
    pass


# tests
assert handshakes(2) == 1
assert handshakes(10) == 45
```

```python solution
from math import comb

def handshakes(people):
    return comb(people, 2)
```
