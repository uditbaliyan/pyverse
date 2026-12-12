---
title: Dunder Methods: Make Objects Feel Built-in
minutes: 24
---

Methods with double underscores on both sides (**dunder** methods, for "double underscore") are hooks Python calls for you. Define the right ones and your objects work with `print`, `==`, `+`, `len`, `in`, `for`, `sorted` and more.

## Representation: __repr__ and __str__

`__repr__` is for developers: unambiguous, ideally looking like the code that makes the object. `__str__` is for users and falls back to `__repr__` if missing. **Always write `__repr__`.**

## Operators and equality

```python run
class Vector:
    def __init__(self, x, y):
        self.x, self.y = x, y

    def __repr__(self):
        return f"Vector({self.x}, {self.y})"

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y)

    def __mul__(self, k):
        return Vector(self.x * k, self.y * k)

    def __abs__(self):
        return (self.x**2 + self.y**2) ** 0.5

    def __eq__(self, other):
        if not isinstance(other, Vector):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

    def __hash__(self):
        return hash((self.x, self.y))


v = Vector(3, 4)
print(v + Vector(1, 1))  # Vector(4, 5)
print(v * 2)  # Vector(6, 8)
print(abs(v))  # 5.0
print(v == Vector(3, 4))  # True
print({v, Vector(3, 4)})  # {Vector(3, 4)}
```

Returning `NotImplemented` (not raising) tells Python to try the other operand or fall back to a sensible default.

::: warning Equal objects need equal hashes
If you define `__eq__` you must keep `__hash__` consistent with it (or set it to `None` for mutable types). Otherwise objects behave strangely in sets and as dict keys. A dataclass handles this for you.
:::

## Behaving like a container

Define `__len__` and `__getitem__` and you get iteration, `in`, slicing and `reversed` almost for free.

```python run
class Deck:
    def __init__(self):
        self.cards = [f"{rank}{suit}" for rank in "AKQ" for suit in "SH"]

    def __len__(self):
        return len(self.cards)

    def __getitem__(self, index):
        return self.cards[index]


deck = Deck()
print(len(deck), deck[0], deck[-1])  # 6 AS QH
print("KH" in deck)  # True
print(list(deck)[:3])  # ['AS', 'AH', 'KS']
print(deck[1:3])  # ['AH', 'KS']
```

## Ordering

To make objects sortable, define `__lt__`. `functools.total_ordering` fills in the rest from `__eq__` and one comparison.

```python run
from functools import total_ordering


@total_ordering
class Version:
    def __init__(self, major, minor):
        self.major, self.minor = major, minor

    def __repr__(self):
        return f"Version({self.major}, {self.minor})"

    def __eq__(self, other):
        return (self.major, self.minor) == (other.major, other.minor)

    def __lt__(self, other):
        return (self.major, self.minor) < (other.major, other.minor)


print(sorted([Version(1, 10), Version(1, 2), Version(0, 9)]))
# [Version(0, 9), Version(1, 2), Version(1, 10)]
print(Version(2, 0) >= Version(1, 9))  # True
```

## Truthiness

`__bool__` (or `__len__`) decides what `if obj:` does. A collection that defines `__len__` is falsy when empty, exactly like a list.

## Practice

Write a `Money` class holding whole cents. It needs a `__repr__` like `Money(250)`, `+` between two `Money` values, `==`, `<` (so `sorted` works), and it should be falsy when it holds zero.

```python exercise
from functools import total_ordering


@total_ordering
class Money:
    # TODO: __init__(self, cents), __repr__, __add__, __eq__, __lt__, __bool__
    pass


# tests
assert repr(Money(250)) == "Money(250)"
assert Money(150) + Money(50) == Money(200)
assert Money(1) < Money(2)
assert Money(5) >= Money(5)
assert sorted([Money(30), Money(10), Money(20)]) == [Money(10), Money(20), Money(30)]
assert not Money(0)
assert Money(1)
```

```python solution
from functools import total_ordering


@total_ordering
class Money:
    def __init__(self, cents):
        self.cents = cents

    def __repr__(self):
        return f"Money({self.cents})"

    def __add__(self, other):
        return Money(self.cents + other.cents)

    def __eq__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        return self.cents == other.cents

    def __lt__(self, other):
        return self.cents < other.cents

    def __bool__(self):
        return self.cents != 0
```
