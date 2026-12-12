---
title: Iteration and Unpacking
minutes: 15
---

Python's `for` loop walks over *things*, not index numbers. Once you let go of `range(len(...))`, most loops get shorter and harder to get wrong.

## Loop over the items

```python
names = ["Ada", "Grace", "Linus"]

# Works, but noisy and easy to get wrong
for i in range(len(names)):
    print(i, names[i])

# Pythonic: say what you mean
for name in names:
    print(name)
```

## enumerate and zip

When you need the position, use `enumerate`. When you walk two sequences together, use `zip`.

```python run
names = ["Ada", "Grace", "Linus"]
scores = [92, 88, 75]

for rank, name in enumerate(names, start=1):
    print(rank, name)

for name, score in zip(names, scores):
    print(f"{name}: {score}")
```

`zip` stops at the shortest input. If the lengths must match, say so with `zip(a, b, strict=True)` and Python raises a `ValueError` when they do not.

## Unpacking

Unpacking assigns several names in one statement. A starred name collects the rest.

```python run
first, *middle, last = [1, 2, 3, 4, 5]
print(first, middle, last)  # 1 [2, 3, 4] 5

a, b = 1, 2
a, b = b, a  # swap without a temporary variable
print(a, b)  # 2 1

for key, value in {"x": 1, "y": 2}.items():
    print(key, value)
```

::: tip Ignoring values
Use `_` for a value you do not need: `name, _, year = record`. It is a convention, not syntax, but every Python reader understands it.
:::

## Iterables and iterators

A `for` loop calls `iter()` on the object to get an **iterator**, then calls `next()` until `StopIteration` is raised. A list is *iterable*: it can hand out as many iterators as you like. An iterator is *used up* as you go.

```python run
it = iter([10, 20, 30])
print(next(it))  # 10
print(next(it))  # 20
print(list(it))  # [30]  (the rest)
print(list(it))  # []    (already exhausted)
```

::: warning Iterators are single-use
Looping over the same iterator twice gives nothing the second time. If you need two passes, keep the data in a list or tuple.
:::

## Handy built-ins

- `sorted(items, key=..., reverse=...)` returns a new sorted list
- `reversed(seq)` walks a sequence backwards
- `any(...)` and `all(...)` answer "is at least one / are all true?"
- `min` and `max` also accept `key=`

```python run
words = ["pear", "fig", "banana"]
print(sorted(words, key=len))  # ['fig', 'pear', 'banana']
print(max(words, key=len))  # banana
print(any(len(w) > 5 for w in words))  # True
print(all(len(w) > 5 for w in words))  # False
```

## Practice

Write `pairwise_diffs(nums)` that returns the difference between each pair of neighbours. Use `zip`, not indexes.

```python exercise
def pairwise_diffs(nums):
    """Return [b - a for each consecutive pair a, b]."""
    # TODO: zip(nums, nums[1:]) gives the neighbouring pairs
    pass


# tests
assert pairwise_diffs([1, 4, 9, 16]) == [3, 5, 7]
assert pairwise_diffs([5]) == []
assert pairwise_diffs([]) == []
```

```python solution
def pairwise_diffs(nums):
    diffs = []
    for a, b in zip(nums, nums[1:]):
        diffs.append(b - a)
    return diffs
```

The next lesson turns that loop into a one-liner.
