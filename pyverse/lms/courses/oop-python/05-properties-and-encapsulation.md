---
title: Properties and Encapsulation
minutes: 20
---

**Encapsulation** means an object looks after its own data and keeps it valid. In Python you start with plain attributes and only add control when you need it, using **properties**.

## Why properties

Suppose `circle.radius` is a plain attribute and later you need to reject negative values. In many languages you would have to change every caller to use `get_radius()`/`set_radius()`. In Python a property keeps the same `circle.radius` syntax while running code behind it.

```python run
class Circle:
    def __init__(self, radius):
        self.radius = radius  # goes through the setter below

    @property
    def radius(self):
        return self._radius

    @radius.setter
    def radius(self, value):
        if value < 0:
            raise ValueError("radius must be >= 0")
        self._radius = value

    @property
    def area(self):  # read-only, computed on demand
        return 3.14159 * self._radius**2


c = Circle(2)
print(c.area)  # 12.56636
c.radius = 3
print(c.radius)  # 3

try:
    c.radius = -1
except ValueError as error:
    print(error)  # radius must be >= 0

try:
    c.area = 10
except AttributeError:
    print("area is read-only")
```

Because `__init__` assigns through `self.radius`, even the constructor is validated.

## Naming conventions

Python has no hard `private` keyword. It relies on convention:

- `name`: public
- `_name`: "internal, please don't touch" (a promise between programmers)
- `__name`: triggers **name mangling** to `_ClassName__name`, which avoids accidental clashes in subclasses. It is *not* security.

```python run
class Secret:
    def __init__(self):
        self.__hidden = 42


s = Secret()
print(hasattr(s, "__hidden"))  # False
print(s._Secret__hidden)  # 42 (still reachable)
```

::: tip Don't over-protect
Start with plain public attributes. Add a property when there is a rule to enforce, a value to compute or a storage detail to hide. Writing getters and setters for everything "just in case" is the Java habit Python avoids.
:::

## Computed and cached values

A property can derive a value from others. For something expensive that never changes, `functools.cached_property` computes it once per instance.

```python run
from functools import cached_property


class Report:
    def __init__(self, numbers):
        self.numbers = numbers

    @cached_property
    def total(self):
        print("summing...")
        return sum(self.numbers)


r = Report([1, 2, 3])
print(r.total)  # summing...  then 6
print(r.total)  # 6 (cached, no print)
```

## Slots

`__slots__` fixes the attribute names an instance may have. It saves memory for objects you create in the millions and catches typos like `p.nmae = "x"`.

```python run
class Point:
    __slots__ = ("x", "y")

    def __init__(self, x, y):
        self.x, self.y = x, y


p = Point(1, 2)
try:
    p.z = 3
except AttributeError:
    print("no z allowed")
```

## Practice

Write a `Temperature` class that stores Celsius. It needs a validated `celsius` property (nothing below -273.15) and a `fahrenheit` property with both a getter and a setter that updates the Celsius value.

```python exercise
class Temperature:
    # TODO: __init__(self, celsius); celsius property with validation;
    #       fahrenheit property with getter and setter
    pass


# tests
t = Temperature(100)
assert t.fahrenheit == 212
t.fahrenheit = 32
assert t.celsius == 0
t.celsius = 37
assert round(t.fahrenheit, 1) == 98.6
try:
    Temperature(-300)
except ValueError:
    pass
else:
    raise AssertionError("expected ValueError")
```

```python solution
class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius

    @property
    def celsius(self):
        return self._celsius

    @celsius.setter
    def celsius(self, value):
        if value < -273.15:
            raise ValueError("below absolute zero")
        self._celsius = value

    @property
    def fahrenheit(self):
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value):
        self.celsius = (value - 32) * 5 / 9
```
