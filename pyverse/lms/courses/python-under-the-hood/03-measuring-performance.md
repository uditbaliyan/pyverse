---
title: Measuring Performance
minutes: 22
---

The first rule of optimization is *measure first*. Programmers are poor at guessing where the time goes. This lesson covers the two tools that tell you: `timeit` for comparing small pieces of code, and `cProfile` for finding the slow part of a real program.

## timeit

`timeit` runs a snippet many times with the clock handling done carefully. It returns total seconds for `number` runs.

```python run
import timeit

loop = """
result = []
for n in range(1000):
    result.append(n * 2)
"""
comprehension = "result = [n * 2 for n in range(1000)]"

print("loop:", round(timeit.timeit(loop, number=2000), 3))
print("comp:", round(timeit.timeit(comprehension, number=2000), 3))
# the comprehension is usually faster
```

Timings are noisy: other programs steal the CPU. `timeit.repeat` runs the whole test several times, and the **minimum** is the best estimate, because noise only ever makes a run slower.

```python run
import timeit

times = timeit.repeat("sorted(range(1000, 0, -1))", repeat=5, number=500)
print(f"best of 5: {min(times):.4f}s per 500 runs")
```

::: tip In a terminal
`python -m timeit "sorted(range(1000, 0, -1))"` picks a sensible number of runs for you.
:::

## A stopwatch for one-off code

For a single slow task, `time.perf_counter()` is the right clock. It is high-resolution and unaffected by changes to the system time.

```python run
import time

start = time.perf_counter()
total = sum(i * i for i in range(1_000_000))
elapsed = time.perf_counter() - start

print(total)
print(f"took {elapsed:.3f}s")
```

## Profiling with cProfile

`timeit` answers "which of these two is faster?". A **profiler** answers "where is my program spending its time?". It records every function call and how long each took.

```python
import cProfile
import io
import pstats


def slow_sum(n):
    return sum(i * i for i in range(n))


def fast_sum(n):
    return (n - 1) * n * (2 * n - 1) // 6  # closed-form formula


def main():
    slow_sum(200_000)
    fast_sum(200_000)


profiler = cProfile.Profile()
profiler.runcall(main)

stream = io.StringIO()
pstats.Stats(profiler, stream=stream).sort_stats("cumulative").print_stats(5)
print(stream.getvalue())
```

Read the output by `cumulative` time (the function plus everything it calls) to find the expensive branch of the call tree, then by `tottime` (the function alone) to find the line of work itself. From a terminal: `python -m cProfile -s cumulative myscript.py`.

## Optimizing in the right order

1. **Make it correct**, with tests.
2. **Measure** with a profiler to find the real hotspot.
3. **Improve the algorithm or data structure** first (a set instead of a list scan beats any micro-trick).
4. Only then reach for micro-optimizations, and re-measure each one.

::: warning Don't trust a single measurement
A result that is 3% faster on one run is usually noise. Repeat, take the minimum, and only act on differences you can reproduce.
:::

## Practice

Write `bench(func, *args, repeat=5, number=100)` that calls `func(*args)` in `repeat` rounds of `number` calls, and returns the **best** time for a single call (the smallest round divided by `number`).

```python exercise
import timeit


def bench(func, *args, repeat=5, number=100):
    """Best-of-`repeat` seconds for one call of func(*args)."""
    # TODO: timeit.repeat with a lambda; take min(...) / number
    pass


# tests
calls = []


def work(x):
    calls.append(x)
    return x * 2


per_call = bench(work, 21, repeat=3, number=10)
assert len(calls) == 30
assert isinstance(per_call, float)
assert per_call >= 0
```

```python solution
import timeit


def bench(func, *args, repeat=5, number=100):
    rounds = timeit.repeat(lambda: func(*args), repeat=repeat, number=number)
    return min(rounds) / number
```
