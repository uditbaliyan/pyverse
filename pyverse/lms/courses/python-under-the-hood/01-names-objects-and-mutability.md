---
title: Names, Objects and Mutability
minutes: 22
---

Most baffling Python behaviour disappears once you hold one idea firmly: **a variable is a name attached to an object, not a box that contains a value.** Assignment never copies an object; it points a name at it.

## Names and objects

```python run
a = [1, 2, 3]
b = a  # a second name for the SAME list
b.append(4)

print(a)  # [1, 2, 3, 4]
print(a is b)  # True: one object, two names
print(id(a) == id(b))  # True
```

`is` asks "are these the same object?". `==` asks "do they have equal values?". Use `==` for values and reserve `is` for singletons such as `None`.

```python run
a = [1, 2, 3]
c = a.copy()  # a new list with the same contents

print(c == a)  # True  (equal values)
print(c is a)  # False (different objects)
```

## Mutable and immutable

- **Immutable**: `int`, `float`, `str`, `tuple`, `frozenset`, `bytes`. The object cannot change; operations make new ones.
- **Mutable**: `list`, `dict`, `set`, and most classes. They change in place.

```python run
s = "hi"
t = s
t += "!"  # builds a NEW string and rebinds t
print(s, t)  # hi hi!

nums = [1, 2]
more = nums
more += [3]  # += on a list mutates it in place
print(nums)  # [1, 2, 3]
```

The same-looking `+=` behaves differently because for a list it means "extend this object", and for a string it means "make a new one and rebind".

## A famous puzzle

A tuple is immutable, but it can *contain* mutable objects.

```python run
t = ([1, 2], 3)
try:
    t[0] += [3]  # list is extended in place, THEN the assignment fails
except TypeError as error:
    print("error:", error)

print(t)  # ([1, 2, 3], 3)
```

The error is real and the change happened anyway. `t[0] += [3]` first extends the list (which works), then tries to store the result back into the tuple (which does not).

## Copying: shallow versus deep

A shallow copy duplicates only the outer container. The inner objects are shared.

```python run
import copy

grid = [[0, 0], [0, 0]]
shallow = copy.copy(grid)
deep = copy.deepcopy(grid)

grid[0][0] = 9
print(shallow[0][0])  # 9  (shared inner list)
print(deep[0][0])  # 0  (fully independent)
```

::: warning The repeated-row trap
`[[0] * 2] * 2` does not make two rows. It makes **one** row referenced twice, so changing one changes both.

Build independent rows with a comprehension: `[[0] * 2 for _ in range(2)]`.
:::

```python run
bad = [[0] * 2] * 2
bad[0][0] = 1
print(bad)  # [[1, 0], [1, 0]]

good = [[0] * 2 for _ in range(2)]
good[0][0] = 1
print(good)  # [[1, 0], [0, 0]]
```

## The mutable default argument

Default values are evaluated **once**, when the function is defined, and stored on the function object. A mutable default is therefore shared by every call.

```python run
def add(item, bucket=[]):
    bucket.append(item)
    return bucket


print(add(1))  # [1]
print(add(2))  # [1, 2]  (the same list again!)
print(add.__defaults__)  # ([1, 2],)
```

The idiom to avoid it uses `None` as the "not provided" marker.

## Practice

Fix this function so each call without a `target` starts with a fresh list, while still appending to a list you pass in.

```python exercise
def append_to(item, target=[]):
    # TODO: use None as the default and create the list inside
    target.append(item)
    return target


# tests
assert append_to(1) == [1]
assert append_to(2) == [2]
mine = [9]
assert append_to(3, mine) == [9, 3]
assert mine == [9, 3]
assert append_to(4) == [4]
```

```python solution
def append_to(item, target=None):
    if target is None:
        target = []
    target.append(item)
    return target
```
