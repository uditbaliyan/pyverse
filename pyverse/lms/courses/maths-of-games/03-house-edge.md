---
title: Why the Casino Wins
minutes: 20
---

A European roulette wheel has 37 pockets: 18 red, 18 black and one green zero. A bet on red pays even money, but wins only 18 times in 37.

```python run
import random

print("expected per rupee:", 18 / 37 - 19 / 37)

def visit(money=100, rounds=500):
    for _ in range(rounds):
        if money == 0:
            break
        money += 1 if random.randrange(37) < 18 else -1
    return money

players = [visit() for _ in range(2000)]
print("walked out ahead:", sum(m > 100 for m in players) / len(players))
print("average left:", sum(players) / len(players))
```

Some players win, which keeps people coming. The casino takes thousands of bets, so its average is very close to the edge.

## Your turn

```python exercise
def house_edge(win_chance, payout):
    """Casino's share of each rupee. payout 1 means even money."""
    # TODO
    pass


# tests
assert abs(house_edge(18 / 37, 1) - 1 / 37) < 1e-9
assert abs(house_edge(1 / 37, 35) - 1 / 37) < 1e-9
```

```python solution
def house_edge(win_chance, payout):
    return (1 - win_chance) - win_chance * payout
```
