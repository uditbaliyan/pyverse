---
title: Stacks and Queues
minutes: 20
---

A **stack** is last-in, first-out (a pile of plates). A **queue** is first-in, first-out (a line at a shop). Both restrict how you add and remove, and that restriction is exactly what makes them useful.

## In Python

A plain list is a fine stack: `append` and `pop` work on the end in O(1). For a queue use `collections.deque`, because `list.pop(0)` shifts every element and costs O(n).

```python run
from collections import deque

stack = []
stack.append("a")
stack.append("b")
print(stack.pop())  # b  (last in, first out)

queue = deque(["a", "b", "c"])
queue.append("d")
print(queue.popleft())  # a  (first in, first out)
print(list(queue))  # ['b', 'c', 'd']
```

## Stack problem: matching brackets

Every closing bracket must match the most recent unclosed opening one, which is exactly what a stack remembers.

```python run
def is_valid(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
        else:
            stack.append(ch)
    return not stack  # anything left over is unclosed


print(is_valid("([]{})"))  # True
print(is_valid("(]"))  # False
print(is_valid("(("))  # False
```

## The monotonic stack

Keep a stack whose values only go one direction. When a new value breaks the order, pop and resolve the items it beats. This answers "next greater element" style questions in O(n), because each item is pushed once and popped once.

```python run
def next_greater(nums):
    result = [-1] * len(nums)
    stack = []  # indexes still waiting for a bigger value
    for i, n in enumerate(nums):
        while stack and nums[stack[-1]] < n:
            result[stack.pop()] = n
        stack.append(i)
    return result


print(next_greater([2, 1, 2, 4, 3]))  # [4, 2, 4, -1, -1]
```

::: tip Spotting a stack
Look for nested structure (brackets, tags, function calls), "undo" behaviour, or the phrase "next greater/smaller". Recursion is a stack in disguise: the call stack.
:::

## Queues and BFS

A queue processes things in the order they arrived, which is what breadth-first search needs. You will use `deque` heavily in the graph lesson.

## Practice

Write `daily_temperatures(temps)`: for each day, how many days until a warmer one (or `0` if none). It is `next_greater` with distances instead of values.

```python exercise
def daily_temperatures(temps):
    """Days to wait for a warmer temperature, or 0."""
    # TODO: a stack of indexes; when a warmer day arrives, pop and fill in i - j
    pass


# tests
assert daily_temperatures([73, 74, 75, 71, 69, 72, 76, 73]) == [1, 1, 4, 2, 1, 1, 0, 0]
assert daily_temperatures([30, 40, 50, 60]) == [1, 1, 1, 0]
assert daily_temperatures([60, 50, 40]) == [0, 0, 0]
```

```python solution
def daily_temperatures(temps):
    answer = [0] * len(temps)
    stack = []
    for i, t in enumerate(temps):
        while stack and temps[stack[-1]] < t:
            j = stack.pop()
            answer[j] = i - j
        stack.append(i)
    return answer
```
