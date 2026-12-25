---
title: Rolling Downhill: Gradient Descent
minutes: 20
---

To find the lowest point, step against the slope and repeat.

```python run
x = 10.0
for step in range(21):
    gradient = 2 * (x - 3)      # slope of (x - 3) squared
    x -= 0.2 * gradient
    if step % 4 == 0:
        print(step, x)
```

Try a step size of 1.1 and watch it fly away.

## Your turn

```python exercise
def descend(gradient, x, rate=0.1, steps=200):
    # TODO
    pass


# tests
assert abs(descend(lambda x: 2 * x + 4, 10) + 2) < 1e-6
```

```python solution
def descend(gradient, x, rate=0.1, steps=200):
    for _ in range(steps):
        x -= rate * gradient(x)
    return x
```
