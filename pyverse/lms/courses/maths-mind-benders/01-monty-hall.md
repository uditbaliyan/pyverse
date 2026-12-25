---
title: The Three Doors
minutes: 15
---

There is a car behind one of three doors and a goat behind the other two. You pick a door. The host, who knows where the car is, opens a different door to show a goat. **Should you switch?**

Say your answer out loud before running anything.

```python run
import random

def play(switch):
    car = random.randrange(3)
    pick = random.randrange(3)
    opened = random.choice([d for d in range(3) if d not in (car, pick)])
    if switch:
        pick = next(d for d in range(3) if d not in (pick, opened))
    return pick == car

n = 20_000
print("stay  :", sum(play(False) for _ in range(n)) / n)
print("switch:", sum(play(True) for _ in range(n)) / n)
```

Your first pick is right 1 time in 3. The other 2 times in 3, the car is elsewhere, and the host has just removed the only other wrong choice. So switching wins 2 times in 3.

::: tip Make it obvious
Imagine 100 doors. You pick one and the host opens 98 goats. Would you still stay?
:::

## Your turn

Return the chance of winning by switching with `doors` doors, when the host opens all but one other door.

```python exercise
def switch_odds(doors):
    # TODO: when is your first pick wrong?
    pass


# tests
assert abs(switch_odds(3) - 2 / 3) < 1e-9
assert abs(switch_odds(100) - 0.99) < 1e-9
```

```python solution
def switch_odds(doors):
    return (doors - 1) / doors
```
