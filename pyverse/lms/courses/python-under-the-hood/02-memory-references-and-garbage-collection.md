---
title: Memory, References and Garbage Collection
minutes: 22
---

You never free memory in Python. The interpreter does it, using two cooperating mechanisms: **reference counting** for the common case and a **cycle collector** for the rest. Understanding both explains when objects disappear and why some linger.

## Reference counting

Every object keeps a count of the references to it (names, list slots, dict values, arguments in flight). When the count reaches zero the object is destroyed immediately, in the same instant, with no pause.

```python run
import sys

x = []
print(sys.getrefcount(x))  # 2: the name x, plus the argument to getrefcount

y = x
print(sys.getrefcount(x))  # 3: now y points at it too

del y  # removes the NAME; the object lives on
print(sys.getrefcount(x))  # 2
```

`sys.getrefcount` always reports one more than you expect, because passing `x` to the function creates a temporary reference.

`del name` deletes a *name*, never an object. The object is freed only when its last reference goes.

## Cycles

Reference counting has a blind spot. If two objects refer to each other, neither count can reach zero even when nothing else can reach them.

```python run
import gc
import weakref


class Node:
    def __init__(self):
        self.other = None


gc.disable()  # keep the demo deterministic
a, b = Node(), Node()
a.other, b.other = b, a  # a cycle
probe = weakref.ref(a)  # a reference that does NOT keep a alive

del a, b
print(probe() is not None)  # True: the cycle is keeping both alive

gc.collect()  # run the cycle collector
print(probe() is None)  # True: now they are gone
gc.enable()
```

The **cycle collector** in the `gc` module finds groups of objects that only reference each other and frees them. It runs automatically as you allocate, so you rarely call it yourself.

## Weak references

A `weakref` lets you refer to an object without keeping it alive. It is the right tool for caches and registries that must not prevent cleanup.

```python run
import weakref


class Thing:
    pass


thing = Thing()
ref = weakref.ref(thing)
print(ref() is thing)  # True

del thing
print(ref())  # None: the object is gone
```

`weakref.WeakValueDictionary` and `weakref.WeakSet` apply the same idea to collections.

::: warning Be careful with __del__
`__del__` runs when an object is destroyed, but exactly when is hard to predict (for example when it sits in a cycle, or at interpreter shutdown). Use a context manager or `try`/`finally` for cleanup that must happen, not `__del__`.
:::

## How big is it?

`sys.getsizeof` reports an object's own size, **not** the objects it points to.

```python run
import sys

small = ["a" * 10]
big = ["a" * 10_000]
print(sys.getsizeof(small) == sys.getsizeof(big))  # True: both hold one pointer
```

To measure real memory use, look at `tracemalloc` (allocations by line) or a tool that walks the whole object graph.

## Practice

Write a `WeakRegistry` that remembers objects *without* keeping them alive. It needs `register(obj)` and `count()`, which returns how many registered objects are still alive.

```python exercise
import gc
import weakref


class WeakRegistry:
    # TODO: store registered objects in a weakref.WeakSet
    pass


# tests
class Thing:
    pass


registry = WeakRegistry()
a, b = Thing(), Thing()
registry.register(a)
registry.register(b)
assert registry.count() == 2
del a
gc.collect()
assert registry.count() == 1
del b
gc.collect()
assert registry.count() == 0
```

```python solution
import gc
import weakref


class WeakRegistry:
    def __init__(self):
        self._items = weakref.WeakSet()

    def register(self, obj):
        self._items.add(obj)

    def count(self):
        return len(self._items)
```
