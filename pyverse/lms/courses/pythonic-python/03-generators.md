---
title: Generators and Lazy Evaluation
minutes: 20
---

A **generator** is a function that can pause. Instead of computing everything and returning a big list, it hands back one value, waits, and carries on from the same spot when asked for the next.

## yield

Any function containing `yield` becomes a generator function. Calling it does not run the body; it returns a generator object.

```python run
def countdown(n):
    while n > 0:
        yield n
        n -= 1


gen = countdown(3)
print(next(gen))  # 3
print(next(gen))  # 2
print(list(gen))  # [1]
```

Between `next()` calls the function's local variables stay alive. That saved state is what makes generators useful.

## Infinite sequences

Because nothing is computed up front, a generator can describe a sequence that never ends. You take only what you need with `itertools.islice`.

```python run
from itertools import islice


def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


print(list(islice(fib(), 10)))  # [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]
```

## Pipelines

Small generators chain together. Each stage pulls one item at a time from the one before it, so memory use stays flat even for huge inputs.

```python run
def numbers():
    for n in range(1, 11):
        yield n


def squared(items):
    for n in items:
        yield n * n


def only_even(items):
    for n in items:
        if n % 2 == 0:
            yield n


print(list(only_even(squared(numbers()))))  # [4, 16, 36, 64, 100]
```

## yield from

`yield from` hands over to another iterable and produces its items in turn.

```python run
def chain_two(first, second):
    yield from first
    yield from second


print(list(chain_two([1, 2], "ab")))  # [1, 2, 'a', 'b']
```

## itertools in one minute

The standard library ships fast building blocks for iterators:

```python run
from itertools import chain, count, islice, zip_longest

print(list(islice(count(10, 5), 4)))  # [10, 15, 20, 25]
print(list(chain([1, 2], [3], [4, 5])))  # [1, 2, 3, 4, 5]
print(list(zip_longest("ab", [1, 2, 3], fillvalue="-")))
# [('a', 1), ('b', 2), ('-', 3)]
```

::: info When to reach for a generator
Use one when the data is large or unbounded, when you only need the first few results, or when you want to process items as a stream. If you need `len()`, indexing or several passes, build a list.
:::

## Practice

Write a generator `running_total(nums)` that yields the cumulative sum after each number.

```python exercise
def running_total(nums):
    """Yield 1, 3, 6, 10 for [1, 2, 3, 4]."""
    # TODO: keep a total, add each number, yield it
    pass


# tests
assert list(running_total([1, 2, 3, 4])) == [1, 3, 6, 10]
assert list(running_total([])) == []
```

```python solution
def running_total(nums):
    total = 0
    for n in nums:
        total += n
        yield total
```

Now a harder one: `chunks(items, size)` yields consecutive lists of at most `size` items.

```python exercise
def chunks(items, size):
    """Yield consecutive lists of up to `size` items."""
    # TODO: step through items with range(0, len(items), size)
    pass


# tests
assert list(chunks([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]
assert list(chunks([], 3)) == []
```

```python solution
def chunks(items, size):
    for start in range(0, len(items), size):
        yield items[start : start + size]
```
