---
title: Binary Search
minutes: 20
---

If the data is sorted you never have to look at everything. Compare with the middle, throw away the half that cannot contain the answer, and repeat. Each step halves the search space, so a million items take about twenty steps: **O(log n)**.

## The loop

```python run
def binary_search(items, target):
    lo, hi = 0, len(items) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if items[mid] == target:
            return mid
        if items[mid] < target:
            lo = mid + 1  # target is in the right half
        else:
            hi = mid - 1  # target is in the left half
    return -1


print(binary_search([1, 3, 5, 7, 9, 11], 7))  # 3
print(binary_search([1, 3, 5, 7, 9, 11], 4))  # -1
```

The invariant to hold in your head: *if the target exists, it lies between `lo` and `hi` inclusive.* Every branch must keep that true while shrinking the range, or the loop never ends.

::: warning The classic bugs
Off-by-one mistakes cause almost all binary search errors: `<` versus `<=` in the loop, and `mid` versus `mid + 1` when moving a bound. Decide on inclusive bounds, and stick to them.
:::

## The bisect module

The standard library already does the hard part. `bisect_left` returns the first position where the value could be inserted while keeping the list sorted; `bisect_right` returns the position after any equal values.

```python run
import bisect

nums = [1, 3, 3, 3, 5, 8]
print(bisect.bisect_left(nums, 3))  # 1
print(bisect.bisect_right(nums, 3))  # 4
print(bisect.bisect_left(nums, 4))  # 4  (where 4 would go)

bisect.insort(nums, 4)
print(nums)  # [1, 3, 3, 3, 4, 5, 8]
```

The number of 3s is `bisect_right - bisect_left`, found in O(log n).

## Searching over answers

Binary search is not only for arrays. Whenever a yes/no question is *monotonic* (false, false, false, true, true, true), you can binary search the answer space. Here is an integer square root: the largest `r` with `r * r <= n`.

```python run
def isqrt(n):
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi + 1) // 2  # round up so lo always moves
        if mid * mid <= n:
            lo = mid  # mid is a valid answer; try bigger
        else:
            hi = mid - 1
    return lo


print(isqrt(17), isqrt(25), isqrt(0))  # 4 5 0
```

The same shape solves "smallest capacity that ships all packages in D days" and "slowest eating speed that finishes in time": define a check function, then search for the boundary where it flips.

## Practice

Write `search_insert(nums, target)`: the index of `target` in a sorted list, or the index where it would be inserted to keep the list sorted.

```python exercise
def search_insert(nums, target):
    """Index of target, or where it should be inserted."""
    # TODO: binary search; when the loop ends, lo is the insertion point
    pass


# tests
assert search_insert([1, 3, 5, 6], 5) == 2
assert search_insert([1, 3, 5, 6], 2) == 1
assert search_insert([1, 3, 5, 6], 7) == 4
assert search_insert([1, 3, 5, 6], 0) == 0
assert search_insert([], 9) == 0
```

```python solution
def search_insert(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return lo
```
