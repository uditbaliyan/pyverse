---
title: Threads, Processes and asyncio
minutes: 26
---

A program often has to wait: for a network reply, a disk, a user. **Concurrency** is how you make progress on other work while waiting. Python offers three models, and picking the right one depends on *what you are waiting for*.

::: note Where to run this lesson
Browsers cannot start threads or processes, so the examples here are for reading and for running on your own machine. They are all short and safe to try.
:::

## I/O-bound versus CPU-bound

- **I/O-bound**: the program mostly waits (network, files, databases). More waiting can overlap.
- **CPU-bound**: the program mostly computes (parsing, number crunching). Only more processor cores help.

## The GIL

CPython has a **Global Interpreter Lock**: at any moment only one thread runs Python bytecode. Threads still take turns quickly, and a thread that is waiting on I/O releases the lock, so threads are great for I/O-bound work. But two threads cannot do Python computation at the same instant, so threads do **not** speed up CPU-bound code.

Python 3.13 added an experimental *free-threaded* build that runs without the GIL, but the standard build still has it, and most code you write today should assume it.

## Threads: overlap waiting

`ThreadPoolExecutor` is the easy way. Here five tasks each "wait" 0.2 seconds:

```python
import time
from concurrent.futures import ThreadPoolExecutor


def fetch(n):
    time.sleep(0.2)  # stand-in for a network call
    return n * 10


start = time.perf_counter()
with ThreadPoolExecutor(max_workers=5) as pool:
    results = list(pool.map(fetch, range(5)))
elapsed = time.perf_counter() - start

print(results)  # [0, 10, 20, 30, 40]
print(elapsed < 0.8)  # True: about 0.2s, not 1.0s
```

Threads share memory, which is convenient and dangerous. `counter += 1` is *several* steps (read, add, write), and two threads can interleave them and lose updates. Protect shared data with a lock:

```python
import threading

counter = 0
lock = threading.Lock()


def work():
    global counter
    for _ in range(10_000):
        with lock:
            counter += 1


threads = [threading.Thread(target=work) for _ in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()

print(counter)  # 40000
```

## Processes: real parallelism

Each process has its own interpreter and its own GIL, so CPU-bound work really does run on several cores. The price is that data must be copied between processes (pickled), and starting a process is slower than a thread.

```python skip file=cpu_bound.py
from concurrent.futures import ProcessPoolExecutor


def heavy(n):
    return sum(i * i for i in range(n))


if __name__ == "__main__":  # required: workers re-import this file
    with ProcessPoolExecutor() as pool:
        print(list(pool.map(heavy, [10_000_000] * 4)))
```

## asyncio: one thread, many tasks

`asyncio` runs many tasks on a **single thread** by letting each one say "I'm waiting, run someone else" with `await`. It scales to thousands of connections cheaply because tasks are not threads, but every call in the chain must be written to cooperate (`async def`, `await`).

```python
import asyncio
import time


async def fetch(n):
    await asyncio.sleep(0.2)  # yields control while "waiting"
    return n * 10


async def main():
    return await asyncio.gather(*(fetch(n) for n in range(5)))


start = time.perf_counter()
print(asyncio.run(main()))  # [0, 10, 20, 30, 40]
print(time.perf_counter() - start < 0.8)  # True
```

One accidental blocking call inside a coroutine, like `time.sleep(1)`, freezes **every** task, because there is only one thread.

## Which one?

- Waiting on network or disk, a handful of tasks: **threads** (`ThreadPoolExecutor`)
- Waiting on network, thousands of connections: **asyncio**
- Heavy computation across cores: **processes** (`ProcessPoolExecutor`), or a native library like NumPy that releases the GIL
- Not sure, nothing slow yet: **none**. Concurrency adds bugs, so only add it for a measured problem.

## Try it yourself

On your own machine, take `fetch` above and change `0.2` to `1`. Time the sequential version (`[fetch(n) for n in range(5)]`), the thread version and the asyncio version. Then replace `time.sleep` with a CPU loop such as `sum(range(5_000_000))` and see why threads stop helping.
