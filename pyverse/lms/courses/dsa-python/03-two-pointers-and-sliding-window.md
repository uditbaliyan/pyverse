---
title: Two Pointers and Sliding Windows
minutes: 22
---

Many array and string problems look like they need two nested loops (O(n²)) but fall to a single pass (O(n)) once you keep **two positions** and move them with a rule.

## Two pointers from both ends

When the data is **sorted**, a pointer at each end can close in on the answer. If the sum is too small, move the left pointer up; if too big, move the right pointer down.

```python run
def pair_with_sum(sorted_nums, target):
    lo, hi = 0, len(sorted_nums) - 1
    while lo < hi:
        total = sorted_nums[lo] + sorted_nums[hi]
        if total == target:
            return (sorted_nums[lo], sorted_nums[hi])
        if total < target:
            lo += 1
        else:
            hi -= 1
    return None


print(pair_with_sum([1, 3, 4, 6, 8, 11], 10))  # (4, 6)
print(pair_with_sum([1, 3, 4], 100))  # None
```

Every step discards at least one candidate, so there are at most n steps in total.

## Sliding window: fixed size

To find the best run of `k` consecutive items, do not re-add `k` numbers for every position. Slide the window: add the item entering, subtract the item leaving.

```python run
def max_window_sum(nums, k):
    window = sum(nums[:k])
    best = window
    for i in range(k, len(nums)):
        window += nums[i] - nums[i - k]
        best = max(best, window)
    return best


print(max_window_sum([2, 1, 5, 1, 3, 2], 3))  # 9  (5 + 1 + 3)
```

## Sliding window: variable size

Here the window grows on the right and shrinks from the left whenever it breaks a rule. Example: the longest stretch of a string with no repeated character.

```python run
def longest_unique(s):
    last_seen = {}  # char -> most recent index
    start = best = 0
    for i, ch in enumerate(s):
        if ch in last_seen and last_seen[ch] >= start:
            start = last_seen[ch] + 1  # jump past the earlier copy
        last_seen[ch] = i
        best = max(best, i - start + 1)
    return best


print(longest_unique("abcabcbb"))  # 3  ("abc")
print(longest_unique("pwwkew"))  # 3  ("wke")
print(longest_unique(""))  # 0
```

Each index enters the window once and leaves at most once, so the whole thing is O(n) even though there is a loop-like jump inside.

::: info Choosing the technique
- Sorted input and a pair or triple to find: **two pointers**
- A contiguous subarray or substring with some property: **sliding window**
- Neither sorted nor contiguous: think **hash map** again
:::

## Practice

Write `is_palindrome(s)` that ignores case and any character that is not a letter or digit, using two pointers that move toward each other.

```python exercise
def is_palindrome(s):
    """True if s reads the same both ways, ignoring case and punctuation."""
    # TODO: lo and hi pointers; skip characters where not ch.isalnum()
    pass


# tests
assert is_palindrome("A man, a plan, a canal: Panama") is True
assert is_palindrome("race a car") is False
assert is_palindrome("") is True
assert is_palindrome(".,") is True
```

```python solution
def is_palindrome(s):
    lo, hi = 0, len(s) - 1
    while lo < hi:
        while lo < hi and not s[lo].isalnum():
            lo += 1
        while lo < hi and not s[hi].isalnum():
            hi -= 1
        if s[lo].lower() != s[hi].lower():
            return False
        lo += 1
        hi -= 1
    return True
```
