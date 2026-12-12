---
title: Abstract Base Classes and Protocols
minutes: 20
---

Sometimes a class exists only to say "every subclass must provide these methods". Python gives you two ways to express such a contract: **abstract base classes** (nominal: you must inherit) and **protocols** (structural: you just need the right methods).

## Duck typing first

Python normally trusts behaviour over type: "if it walks like a duck and quacks like a duck, it is a duck." A function that calls `thing.close()` works with anything that has a `close()`. Abstract classes and protocols make that expectation explicit and checkable.

## Abstract base classes

Mark required methods with `@abstractmethod`. A class with unimplemented abstract methods cannot be instantiated, so a forgotten method fails immediately instead of deep inside your program.

```python run
from abc import ABC, abstractmethod


class Shape(ABC):
    @abstractmethod
    def area(self): ...

    def describe(self):  # shared, concrete behaviour
        return f"{type(self).__name__} with area {self.area():.2f}"


class Square(Shape):
    def __init__(self, side):
        self.side = side

    def area(self):
        return self.side**2


class Broken(Shape):
    pass  # forgot area()


print(Square(3).describe())  # Square with area 9.00

try:
    Broken()
except TypeError:
    print("Broken cannot be created")
```

An ABC is the right tool when you want to share code *and* enforce an interface, as `describe` does here.

## Protocols

A `typing.Protocol` describes the shape an object needs. Any class with matching methods satisfies it, with no inheritance. Type checkers use it statically, and `@runtime_checkable` allows `isinstance` checks.

```python run
from typing import Protocol, runtime_checkable


@runtime_checkable
class Closeable(Protocol):
    def close(self) -> None: ...


class Resource:
    def close(self):
        print("closed")


def shutdown(thing: Closeable):
    thing.close()


shutdown(Resource())  # closed
print(isinstance(Resource(), Closeable))  # True
print(isinstance(42, Closeable))  # False
```

`Resource` never mentions `Closeable`; it matches by structure. That is ideal for describing what *someone else's* classes need to provide.

::: info Which to choose
- Use an **ABC** when you own the hierarchy, want to share concrete methods, or want an error at instantiation.
- Use a **Protocol** when you want to accept any compatible object, especially from libraries you do not control.
- Use **neither** for a single implementation. Do not add abstraction before you have two real cases.
:::

## Practice

Define an abstract `Discount` with an abstract method `apply(price)`, then a concrete `PercentDiscount(percent)` that returns the reduced price.

```python exercise
from abc import ABC, abstractmethod

# TODO: class Discount(ABC) with abstract apply(self, price)
# TODO: class PercentDiscount(Discount) taking a percent

# tests
try:
    Discount()
except TypeError:
    pass
else:
    raise AssertionError("Discount should be abstract")

assert PercentDiscount(10).apply(200) == 180
assert PercentDiscount(0).apply(50) == 50
assert isinstance(PercentDiscount(5), Discount)
```

```python solution
from abc import ABC, abstractmethod


class Discount(ABC):
    @abstractmethod
    def apply(self, price): ...


class PercentDiscount(Discount):
    def __init__(self, percent):
        self.percent = percent

    def apply(self, price):
        return price * (100 - self.percent) / 100
```
