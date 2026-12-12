---
title: Composition over Inheritance
minutes: 20
---

Inheritance models **is-a**. Composition models **has-a**: an object holds other objects and hands work to them. Deep inheritance trees tangle code together, so a good default is *prefer composition, and inherit only when the is-a relationship is truly clear.*

## Has-a

```python run
class Engine:
    def __init__(self, horsepower):
        self.horsepower = horsepower

    def start(self):
        return f"{self.horsepower}hp engine started"


class Car:
    def __init__(self, engine):
        self.engine = engine  # a Car HAS an Engine

    def start(self):
        return f"car: {self.engine.start()}"


print(Car(Engine(150)).start())  # car: 150hp engine started
```

Swap in a different `Engine` (electric, hybrid) without touching `Car`. With inheritance you would have to build a new subclass for every combination.

## Inject dependencies

Instead of an object creating the things it needs, pass them in. The class becomes flexible and, importantly, easy to test with a fake.

```python run
class Notifier:
    def __init__(self, send):
        self.send = send  # any callable that takes a string

    def alert(self, message):
        self.send(f"ALERT: {message}")


sent = []
Notifier(sent.append).alert("disk full")  # a list's append is the "sender"
print(sent)  # ['ALERT: disk full']

Notifier(print).alert("disk full")  # ALERT: disk full
```

## The strategy pattern with plain functions

Python functions are objects, so many "design patterns" shrink to passing a function.

```python run
def percent_off(percent):
    return lambda price: price * (1 - percent / 100)


def flat_off(amount):
    return lambda price: max(0, price - amount)


class Checkout:
    def __init__(self, discount):
        self.discount = discount

    def total(self, price):
        return round(self.discount(price), 2)


print(Checkout(percent_off(10)).total(80))  # 72.0
print(Checkout(flat_off(5)).total(3))  # 0
```

## Mixins: small, focused inheritance

When you do inherit to share behaviour, keep the shared class tiny and single-purpose. A **mixin** adds one capability and is not meant to stand alone.

```python run
import json


class JsonMixin:
    def to_json(self):
        return json.dumps(vars(self), sort_keys=True)


class User(JsonMixin):
    def __init__(self, name, age):
        self.name, self.age = name, age


print(User("Ada", 36).to_json())  # {"age": 36, "name": "Ada"}
```

::: tip A quick test
Ask: "Could the child be used *anywhere* the parent is expected?" If not, or if you are inheriting just to borrow a few methods, use composition.
:::

## Practice

Python's `list` has dozens of methods you may not want exposed. Build a `Stack` by **wrapping** a list (composition) rather than subclassing it. Provide `push`, `pop`, `peek`, `__len__` and make `pop` and `peek` raise `IndexError` when empty.

```python exercise
class Stack:
    # TODO: hold a private list; implement push, pop, peek, __len__
    pass


# tests
s = Stack()
assert len(s) == 0
s.push(1)
s.push(2)
assert s.peek() == 2
assert s.pop() == 2
assert s.pop() == 1
assert len(s) == 0
for action in (s.pop, s.peek):
    try:
        action()
    except IndexError:
        pass
    else:
        raise AssertionError("expected IndexError")
assert not hasattr(s, "append")
```

```python solution
class Stack:
    def __init__(self):
        self._items = []

    def push(self, item):
        self._items.append(item)

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self):
        if not self._items:
            raise IndexError("peek at empty stack")
        return self._items[-1]

    def __len__(self):
        return len(self._items)
```
