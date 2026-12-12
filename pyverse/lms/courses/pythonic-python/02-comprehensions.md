---
title: Comprehensions and Generator Expressions
minutes: 18
---

A **comprehension** builds a list, set or dictionary from another iterable in one readable expression.

## List comprehensions

The shape is `[expression for item in iterable if condition]`. Read it left to right: "give me *expression* for each *item*, if *condition*".

```python run
squares = [n * n for n in range(6)]
evens = [n for n in range(10) if n % 2 == 0]
pairs = [(x, y) for x in range(3) for y in range(2)]

print(squares)  # [0, 1, 4, 9, 16, 25]
print(evens)  # [0, 2, 4, 6, 8]
print(pairs)  # [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)]
```

A comprehension replaces this pattern:

```python
result = []
for n in range(10):
    if n % 2 == 0:
        result.append(n)
```

To *choose between two values* rather than filter, put a conditional expression **before** the `for`:

```python run
labels = ["even" if n % 2 == 0 else "odd" for n in range(4)]
print(labels)  # ['even', 'odd', 'even', 'odd']
```

## Set and dict comprehensions

```python run
words = ["apple", "bob", "cat", "apple"]

lengths = {w: len(w) for w in words}
unique = {w for w in words}
by_length = {len(w): w for w in words}

print(lengths)  # {'apple': 5, 'bob': 3, 'cat': 3}
print(sorted(unique))  # ['apple', 'bob', 'cat']
print(by_length)  # {5: 'apple', 3: 'cat'}  (later keys win)
```

## Flattening nested data

Loops in a comprehension read in the same order as nested `for` statements.

```python run
grid = [[1, 2, 3], [4, 5, 6]]
flat = [x for row in grid for x in row]
print(flat)  # [1, 2, 3, 4, 5, 6]
```

## Generator expressions

Swap the square brackets for parentheses and nothing is built up front. Values are produced one at a time as something asks for them.

```python run
import sys

as_list = [n for n in range(100_000)]
as_gen = (n for n in range(100_000))

print(sys.getsizeof(as_list) > sys.getsizeof(as_gen))  # True
print(sum(as_gen))  # 4999950000
```

When a generator expression is the only argument you can drop the extra parentheses: `sum(n * n for n in range(10))`.

::: warning Keep it readable
If a comprehension needs more than one `if`, more than two `for` clauses, or a comment to explain it, write a normal loop. Do not use a comprehension only for its side effects, such as `[print(x) for x in items]`.
:::

## Practice

Two short ones. First, return only the even numbers from a list of lists:

```python exercise
def flatten_even(grid):
    """Flatten a list of lists, keeping only even numbers."""
    # TODO: one comprehension with two for clauses and an if
    pass


# tests
assert flatten_even([[1, 2], [3, 4, 6], []]) == [2, 4, 6]
assert flatten_even([]) == []
```

```python solution
def flatten_even(grid):
    return [x for row in grid for x in row if x % 2 == 0]
```

Second, build a dictionary that swaps keys and values:

```python exercise
def invert(mapping):
    """Return a dict with each value mapped back to its key."""
    # TODO: a dict comprehension over mapping.items()
    pass


# tests
assert invert({"a": 1, "b": 2}) == {1: "a", 2: "b"}
assert invert({}) == {}
```

```python solution
def invert(mapping):
    return {value: key for key, value in mapping.items()}
```
