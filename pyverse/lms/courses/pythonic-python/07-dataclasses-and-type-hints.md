---
title: Dataclasses and Type Hints
minutes: 20
---

Many classes exist only to hold data, and writing `__init__`, `__repr__` and `__eq__` by hand for each is tedious. The `@dataclass` decorator writes them for you from a list of annotated fields.

## A dataclass

```python run
from dataclasses import dataclass


@dataclass
class Point:
    x: float
    y: float = 0.0


p = Point(3, 4)
print(p)  # Point(x=3, y=4)
print(p == Point(3, 4))  # True
print(Point(1))  # Point(x=1, y=0.0)
```

You get a constructor, a readable `repr` and value-based equality for free.

## Options worth knowing

- `frozen=True` makes instances immutable (and hashable)
- `order=True` adds `<`, `>` and friends, comparing fields in order
- `slots=True` stores fields compactly and blocks accidental new attributes
- `field(default_factory=list)` gives every instance its *own* list

```python run
from dataclasses import dataclass, field


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int = 0


print(Version(1, 2) < Version(1, 10))  # True


@dataclass
class Playlist:
    name: str
    songs: list[str] = field(default_factory=list)


a = Playlist("road trip")
b = Playlist("focus")
a.songs.append("Song A")
print(b.songs)  # [] because each instance has its own list
```

::: warning Never use a mutable default
`songs: list[str] = []` is rejected by dataclasses for the same reason `def f(x=[])` is a bug: the one list would be shared by every instance. Use `default_factory`.
:::

## Validation with __post_init__

`__post_init__` runs right after the generated `__init__`.

```python run
from dataclasses import dataclass


@dataclass
class Temperature:
    celsius: float

    def __post_init__(self):
        if self.celsius < -273.15:
            raise ValueError("below absolute zero")

    @property
    def fahrenheit(self):
        return self.celsius * 9 / 5 + 32


print(Temperature(100).fahrenheit)  # 212.0
```

## Type hints

Annotations describe what a function expects and returns. Python **does not enforce them**; they are for humans, editors and tools such as `mypy`.

```python run
def greet(name: str, times: int = 1) -> str:
    return ", ".join([f"hi {name}"] * times)


print(greet("Ada", 2))  # hi Ada, hi Ada
print(greet(123))  # hi 123 (runs fine; only a type checker would complain)
print(greet.__annotations__)
```

Modern spellings: `list[int]`, `dict[str, float]`, `tuple[int, ...]`, and `int | None` for "an int or nothing".

```python run
def first_word(text: str) -> str | None:
    words = text.split()
    return words[0] if words else None


print(first_word("hello world"))  # hello
print(first_word("   "))  # None
```

## Practice

Create a frozen dataclass `Point` with `x` and `y`, and a method `distance_to(other)` returning the straight-line distance.

```python exercise
from dataclasses import dataclass


# TODO: make Point a frozen dataclass with float fields x and y
class Point:
    pass


# tests
a = Point(0, 0)
b = Point(3, 4)
assert a.distance_to(b) == 5.0
assert Point(1, 2) == Point(1, 2)
try:
    a.x = 9
except Exception as error:
    assert type(error).__name__ == "FrozenInstanceError"
else:
    raise AssertionError("Point should be frozen")
```

```python solution
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def distance_to(self, other):
        return math.hypot(self.x - other.x, self.y - other.y)
```
