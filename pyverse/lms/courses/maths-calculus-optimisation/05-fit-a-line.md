---
title: Capstone: Teach a Line to Learn
minutes: 30
---

Machine learning at its smallest: choose `w` and `b` so that `w * x + b` is close to the data, by descending the average squared error.

```python run
data = [(1, 52), (2, 55), (3, 61), (4, 64), (5, 70), (6, 74)]   # hours, score
w = b = 0.0
for step in range(5001):
    errors = [(w * x + b - y, x) for x, y in data]
    w -= 0.02 * 2 * sum(e * x for e, x in errors) / len(data)
    b -= 0.02 * 2 * sum(e for e, _ in errors) / len(data)
    if step % 1000 == 0:
        print(step, round(w, 3), round(b, 3))
print("predicted score for 8 hours:", w * 8 + b)
```

## Your turn

Measure how wrong a line is.

```python exercise
def mse(w, b, data):
    # TODO: mean of squared errors
    pass


# tests
assert mse(2, 0, [(1, 2), (2, 4)]) == 0
assert mse(0, 0, [(1, 1), (2, 3)]) == 5
```

```python solution
def mse(w, b, data):
    return sum((w * x + b - y) ** 2 for x, y in data) / len(data)
```
