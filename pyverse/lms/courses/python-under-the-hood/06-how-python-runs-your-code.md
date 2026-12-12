---
title: How Python Runs Your Code
minutes: 24
---

Python is often called "interpreted", but your source is first **compiled** to a simpler instruction set called **bytecode**, and a virtual machine then executes those instructions one at a time. Seeing that layer makes performance and behaviour much less mysterious, and it is exactly how PyVerse's line-by-line tracer works.

## From source to result

1. The source text is **parsed** and **compiled** into a *code object* holding bytecode.
2. The **virtual machine** (the interpreter loop) executes the bytecode instruction by instruction.
3. Each function call creates a **frame** holding its local variables and its place in the bytecode.

The standard `compile` and `exec` functions expose the first two steps:

```python run
source = "x = 2 + 3\nprint(x * 10)"

code = compile(source, "<demo>", "exec")  # source -> code object
print(type(code).__name__)  # code
exec(code)  # 50
```

## Reading bytecode with dis

The `dis` module disassembles a function. The exact instructions change between Python versions, but the ideas do not.

```python run
import dis


def add(a, b):
    return a + b


dis.dis(add)
```

You will see instructions that load the two arguments, add them and return the result. Every operation, including attribute access and function calls, is a handful of such instructions.

Every function carries its code object:

```python run
def add(a, b):
    return a + b


code = add.__code__
print(code.co_name)  # add
print(code.co_argcount)  # 2
print(code.co_varnames)  # ('a', 'b')
```

::: tip Why this matters
Fewer, simpler instructions generally run faster, which is why `[n * 2 for n in data]` beats an equivalent `for` loop with `append`: it skips the repeated method lookup and call. `dis` lets you check such claims instead of trusting folklore.
:::

## Frames and the call stack

Each call makes a frame, and the frames form the call stack you see in a traceback. You can inspect the current one:

```python run
import sys


def inner():
    frame = sys._getframe()
    print("in", frame.f_code.co_name, "called from", frame.f_back.f_code.co_name)


def outer():
    inner()


outer()  # in inner called from outer
```

## Tracing: watching code run

`sys.settrace` registers a function the interpreter calls on every `call`, `line`, `return` and `exception` event. A debugger, a coverage tool and PyVerse's step-through tracer are all built on it.

```python run
import sys


def tracer(frame, event, arg):
    if event == "line":
        print("line", frame.f_lineno, dict(frame.f_locals))
    return tracer  # keep tracing inside this frame


def demo():
    total = 0
    for i in range(2):
        total += i
    return total


sys.settrace(tracer)
demo()
sys.settrace(None)  # always switch it off again
```

Each printed line is one step of execution, with the local variables as they were at that moment: the same data the Labs tracer draws as a timeline and memory graph.

::: warning Tracing is slow
A trace function runs on every line, so code can slow down dramatically while it is on. That is why tools like PyVerse cap the number of steps they record.
:::

## Practice

Write `lines_executed(func, *args)` that calls `func(*args)` under a tracer and returns the **sorted list of distinct line numbers** that ran, each measured relative to the `def` line (so the `def` line is 0, the first body line is 1, and so on).

```python exercise
import sys


def lines_executed(func, *args):
    """Sorted line offsets (from the def line) that ran during func(*args)."""
    # TODO: trace "line" events whose frame.f_code is func.__code__,
    #       record frame.f_lineno - func.__code__.co_firstlineno
    pass


# tests
def sign(x):
    if x > 0:
        return 1
    return 0


assert lines_executed(sign, 5) == [1, 2]
assert lines_executed(sign, -5) == [1, 3]
assert sys.gettrace() is None
```

```python solution
import sys


def lines_executed(func, *args):
    seen = set()
    code = func.__code__

    def tracer(frame, event, arg):
        if frame.f_code is not code:
            return None
        if event == "line":
            seen.add(frame.f_lineno - code.co_firstlineno)
        return tracer

    sys.settrace(tracer)
    try:
        func(*args)
    finally:
        sys.settrace(None)
    return sorted(seen)
```
