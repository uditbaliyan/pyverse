---
title: The Unbeatable Betting System
minutes: 20
---

Bet 1. If you lose, double. When you finally win, you are 1 ahead. It sounds perfect. This is the **martingale**.

```python run
import random

def session(bank=1000, target=1100):
    bet = 1
    while bank < target and bet <= bank:
        if random.randrange(37) < 18:
            bank += bet
            bet = 1
        else:
            bank -= bet
            bet *= 2
    return bank

results = [session() for _ in range(5000)]
print("reached target:", sum(r >= 1100 for r in results) / len(results))
print("average result:", sum(results) / len(results) - 1000)
```

Most sessions win a little. A few lose a lot in one losing streak, and the average is below zero. No betting order can turn losing bets into a winning game.

## Your turn

```python exercise
def money_needed(losses):
    """Total staked after this many losses in a row, starting at 1."""
    # TODO
    pass


# tests
assert money_needed(3) == 7
assert money_needed(10) == 1023
```

```python solution
def money_needed(losses):
    return 2 ** losses - 1
```
