---
title: Recursion and Backtracking
minutes: 24
---

**Recursion** solves a problem by solving smaller copies of it. Every recursive function needs a **base case** (the answer you know directly) and a **recursive case** (a call on something smaller). Miss the base case and it never stops.

## The shape of recursion

```python run
def total(nums):
    if not nums:  # base case
        return 0
    return nums[0] + total(nums[1:])  # smaller problem


print(total([1, 2, 3, 4]))  # 10
```

Each call waits on the one below it, which is why the call stack matters. Python caps recursion depth (about 1000 by default) and does not optimise tail calls, so very deep problems want a loop or an explicit stack.

```python run
import sys

print(sys.getrecursionlimit())  # usually 1000
```

## Backtracking: choose, explore, undo

Backtracking builds an answer one decision at a time. At each step you **choose** an option, **explore** what follows, then **undo** the choice so the next option starts clean. It is a depth-first walk of a tree of decisions.

```mermaid
graph TD
  A["[ ]"] --> B["[1]"]
  A --> C["[2]"]
  B --> D["[1, 2]"]
```

Above: the decision tree for subsets of `[1, 2]`. Each node is a partial answer; every node is itself a valid subset.

```python run
def subsets(nums):
    result = []

    def explore(start, path):
        result.append(path[:])  # record a copy of the current path
        for i in range(start, len(nums)):
            path.append(nums[i])  # choose
            explore(i + 1, path)  # explore
            path.pop()  # undo

    explore(0, [])
    return result


print(subsets([1, 2, 3]))
# [[], [1], [1, 2], [1, 2, 3], [1, 3], [2], [2, 3], [3]]
```

::: warning Copy the path
`result.append(path)` would store the *same* list again and again, and by the end every entry would be empty. `path[:]` (or `list(path)`) stores a snapshot.
:::

## Permutations

For permutations, every unused item is a candidate at each position.

```python run
def permutations(items):
    result = []

    def explore(path, remaining):
        if not remaining:
            result.append(path[:])
            return
        for i in range(len(remaining)):
            path.append(remaining[i])
            explore(path, remaining[:i] + remaining[i + 1 :])
            path.pop()

    explore([], list(items))
    return result


print(permutations([1, 2, 3]))
# [[1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1]]
```

## Pruning

The power of backtracking is stopping early. If a partial answer can no longer lead to a valid result, abandon that branch immediately instead of exploring its whole subtree. Good pruning is the difference between instant and never finishing.

## Practice

Write `generate_parentheses(n)` returning every well-formed string of `n` pairs. Prune: you may add `(` while you have some left, and `)` only when it would not close more than has been opened.

```python exercise
def generate_parentheses(n):
    """All balanced strings with n pairs of parentheses."""
    # TODO: explore(path, opened, closed); add "(" if opened < n,
    #       add ")" if closed < opened; record when len(path) == 2 * n
    pass


# tests
assert generate_parentheses(1) == ["()"]
assert sorted(generate_parentheses(2)) == ["(())", "()()"]
assert sorted(generate_parentheses(3)) == [
    "((()))",
    "(()())",
    "(())()",
    "()(())",
    "()()()",
]
assert len(generate_parentheses(5)) == 42
```

```python solution
def generate_parentheses(n):
    result = []

    def explore(path, opened, closed):
        if len(path) == 2 * n:
            result.append("".join(path))
            return
        if opened < n:
            path.append("(")
            explore(path, opened + 1, closed)
            path.pop()
        if closed < opened:
            path.append(")")
            explore(path, opened, closed + 1)
            path.pop()

    explore([], 0, 0)
    return result
```
