---
title: Dynamic Programming Basics
minutes: 26
---

**Dynamic programming (DP)** is recursion that remembers its answers. It applies when a problem breaks into **overlapping subproblems**: the same smaller question gets asked again and again. Solve each one once, store it, and reuse it.

## The problem with naive recursion

The Fibonacci numbers show it clearly. `fib(n)` calls `fib(n-1)` and `fib(n-2)`, and those both call `fib(n-3)`, and so on.

```python run
calls = 0


def fib_naive(n):
    global calls
    calls += 1
    return n if n < 2 else fib_naive(n - 1) + fib_naive(n - 2)


print(fib_naive(20), calls)  # 6765 21891
```

Twenty-one thousand calls to compute one number below seven thousand. For `n = 50` it would take hours. The work grows like O(2ⁿ).

## Top-down: memoization

Keep the recursion but cache each result. `functools.cache` does it with one line.

```python run
from functools import cache


@cache
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print(fib(80))  # 23416728348467685
```

Each value of `n` is now computed once, so the cost is O(n).

## Bottom-up: tabulation

Instead of recursing down from `n`, build up from the base cases and fill a table in order. It avoids recursion limits and often lets you keep only the last few values.

```python run
def fib_table(n):
    if n < 2:
        return n
    prev, cur = 0, 1
    for _ in range(2, n + 1):
        prev, cur = cur, prev + cur
    return cur


print(fib_table(80))  # 23416728348467685
```

## A recipe for any DP problem

1. **State**: what small set of numbers identifies a subproblem? (here: `n`)
2. **Recurrence**: how does a state depend on smaller states? (`fib(n) = fib(n-1) + fib(n-2)`)
3. **Base cases**: which states have an answer you know? (`fib(0) = 0`, `fib(1) = 1`)
4. **Order**: compute smaller states before the ones that need them
5. **Answer**: which state holds the final result?

## Example: fewest coins

Given coin values and an amount, find the fewest coins that make it. State: `dp[a]` is the fewest coins for amount `a`. Recurrence: try each coin `c` and take `dp[a - c] + 1`.

```python run
def coin_change(coins, amount):
    INF = float("inf")
    dp = [0] + [INF] * amount  # dp[0] = 0 coins needed for 0
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] != INF else -1


print(coin_change([1, 2, 5], 11))  # 3  (5 + 5 + 1)
print(coin_change([2], 3))  # -1 (impossible)
```

::: tip Greedy is not DP
Taking the biggest coin each time fails for coins `[1, 3, 4]` and amount `6`: greedy picks 4 + 1 + 1 (three coins) but 3 + 3 (two coins) is better. DP checks every option, so it is correct.
:::

## Practice

Write `house_robber(nums)`: the most money you can take from a row of houses if you cannot rob two neighbouring houses. At each house you either skip it (keep the best so far) or rob it (its value plus the best from two houses back).

```python exercise
def house_robber(nums):
    """Maximum sum of non-adjacent numbers."""
    # TODO: keep two running values: best up to the previous house,
    #       and best up to the one before that
    pass


# tests
assert house_robber([1, 2, 3, 1]) == 4
assert house_robber([2, 7, 9, 3, 1]) == 12
assert house_robber([5]) == 5
assert house_robber([]) == 0
```

```python solution
def house_robber(nums):
    skip, take = 0, 0
    for n in nums:
        skip, take = take, max(take, skip + n)
    return take
```
