---
title: Hash Maps and Sets in Practice
minutes: 22
---

A dictionary finds a value by key in O(1) on average. That single property turns a surprising number of O(n²) problems into O(n) ones, so reach for a dict or set first when you catch yourself searching.

## Counting

Counting how often things occur is the classic use. `collections.Counter` does it in one line.

```python run
from collections import Counter

text = "mississippi"
counts = Counter(text)
print(counts["s"])  # 4
print(counts.most_common(2))  # [('i', 4), ('s', 4)]
```

By hand, the pattern is `counts[key] = counts.get(key, 0) + 1`.

## Grouping with defaultdict

`defaultdict(list)` creates the empty list the first time a key is used, which removes the "is it there yet?" check.

```python run
from collections import defaultdict


def group_anagrams(words):
    groups = defaultdict(list)
    for word in words:
        key = "".join(sorted(word))  # anagrams share a sorted spelling
        groups[key].append(word)
    return list(groups.values())


print(group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]))
# [['eat', 'tea', 'ate'], ['tan', 'nat'], ['bat']]
```

## Remember what you have seen: Two Sum

Given numbers and a target, find the two positions whose values add up to it. Checking every pair is O(n²). Instead, for each number ask: "have I already seen the number that completes it?"

```python run
def two_sum(nums, target):
    seen = {}  # value -> index
    for i, n in enumerate(nums):
        need = target - n
        if need in seen:
            return [seen[need], i]
        seen[n] = i
    return []


print(two_sum([2, 7, 11, 15], 9))  # [0, 1]
print(two_sum([3, 2, 4], 6))  # [1, 2]
```

One pass, O(n) time, O(n) space: the trade from the last lesson.

## Sets

A set is a dict with only keys. Use it for membership and for set algebra.

```python run
a = {1, 2, 3, 4}
b = {3, 4, 5}
print(a & b)  # {3, 4}        intersection
print(a | b)  # {1, 2, 3, 4, 5}  union
print(a - b)  # {1, 2}        difference
```

## What can be a key

Keys must be **hashable**: immutable and comparable. Strings, numbers and tuples work. Lists, sets and dicts do not.

```python run
visited = set()
visited.add((2, 3))  # a tuple works as a coordinate
print((2, 3) in visited)  # True

try:
    visited.add([2, 3])
except TypeError as error:
    print(type(error).__name__)  # TypeError (lists are unhashable)
```

::: tip The pattern
If a problem says "find", "count", "group", "have we seen this before" or "does a pair exist", ask whether a dict or set can replace an inner loop.
:::

## Practice

Write `first_unique_char(s)` returning the index of the first character that appears exactly once, or `-1`.

```python exercise
from collections import Counter


def first_unique_char(s):
    """Index of the first non-repeating character, or -1."""
    # TODO: count characters first, then scan again
    pass


# tests
assert first_unique_char("leetcode") == 0
assert first_unique_char("loveleetcode") == 2
assert first_unique_char("aabb") == -1
assert first_unique_char("") == -1
```

```python solution
from collections import Counter


def first_unique_char(s):
    counts = Counter(s)
    for i, ch in enumerate(s):
        if counts[ch] == 1:
            return i
    return -1
```
