---
title: Big-O and Measuring Cost
minutes: 20
---

Two programs can give the same answer and differ by a factor of a million in speed. **Big-O notation** describes how the work grows as the input grows, which is the thing that matters when inputs get large.

## The common growth rates

Write *n* for the size of the input. From fastest to slowest:

- **O(1)**, constant: the same work however big the input. A dict lookup.
- **O(log n)**, logarithmic: the input is halved each step. Binary search.
- **O(n)**, linear: one pass over the data. Scanning a list.
- **O(n log n)**: sorting, and divide-and-conquer algorithms.
- **O(n²)**, quadratic: a loop inside a loop. Comparing every pair.
- **O(2ⁿ)**, exponential: doubling for each extra item. Naive recursion over subsets.

Big-O ignores constants and small terms, so `3n + 10` is just O(n). It describes the *shape* of the growth, not the stopwatch time.

## Count the steps

You can see growth by counting steps instead of timing them. Here is a linear search against a binary search over `n` sorted numbers, looking for the last one:

```python run
def linear_steps(items, target):
    steps = 0
    for x in items:
        steps += 1
        if x == target:
            break
    return steps


def binary_steps(items, target):
    lo, hi, steps = 0, len(items) - 1, 0
    while lo <= hi:
        steps += 1
        mid = (lo + hi) // 2
        if items[mid] == target:
            return steps
        if items[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return steps


for n in (10, 1_000, 1_000_000):
    items = range(n)
    print(n, linear_steps(items, n - 1), binary_steps(items, n - 1))
```

A thousand times more data costs the linear search a thousand times more steps, but the binary search only about ten more.

## Measure it with timeit

Big-O predicts; `timeit` confirms. Membership testing is O(n) on a list but O(1) on average for a set:

```python run
import timeit

data_list = list(range(10_000))
data_set = set(data_list)

t_list = timeit.timeit(lambda: 9_999 in data_list, number=1_000)
t_set = timeit.timeit(lambda: 9_999 in data_set, number=1_000)

print(f"list: {t_list:.4f}s   set: {t_set:.6f}s")
print("set is faster:", t_set < t_list)  # True
```

## What Python operations cost

- `list.append(x)`, `list.pop()`, `list[i]`: O(1)
- `list.insert(0, x)`, `list.pop(0)`, `x in list`: O(n)
- `dict[key]`, `key in dict`, `x in set`: O(1) on average
- `sorted(items)`, `list.sort()`: O(n log n)
- slicing `items[a:b]`: O(b − a), because it copies

::: warning Hidden loops
`x in some_list`, `list.index`, `str.count` and slicing all loop internally. A single innocent line inside a `for` loop can quietly turn O(n) into O(n²).
:::

## Space counts too

**Space complexity** is the extra memory you use. Building a set of the items costs O(n) space but can buy you O(1) lookups. Much of algorithm design is trading one for the other.

## Practice

Write `has_duplicate(nums)` that returns `True` if any value appears twice. Aim for O(n) time using a set, not O(n²) by comparing every pair.

```python exercise
def has_duplicate(nums):
    """True if any value occurs more than once."""
    # TODO: remember what you have seen in a set
    pass


# tests
assert has_duplicate([1, 2, 3, 1]) is True
assert has_duplicate([1, 2, 3, 4]) is False
assert has_duplicate([]) is False
```

```python solution
def has_duplicate(nums):
    seen = set()
    for n in nums:
        if n in seen:
            return True
        seen.add(n)
    return False
```
