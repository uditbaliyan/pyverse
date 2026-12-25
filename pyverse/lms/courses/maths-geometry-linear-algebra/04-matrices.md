---
title: Matrices Move Shapes
minutes: 25
---

A matrix is a grid of numbers that transforms points. Each output coordinate is a dot product of one row with the point.

```python run
def apply(m, p):
    return tuple(sum(a * b for a, b in zip(row, p)) for row in m)

square = [(0, 0), (1, 0), (1, 1), (0, 1)]
for name, m in {"scale": [[2, 0], [0, 3]], "shear": [[1, 1], [0, 1]], "turn": [[0, -1], [1, 0]]}.items():
    print(name, [apply(m, p) for p in square])
```

## Your turn

Multiplying matrices combines two transforms into one.

```python exercise
def matmul(a, b):
    # TODO: rows of a with columns of b
    pass


# tests
assert matmul([[1, 2], [3, 4]], [[5, 6], [7, 8]]) == [[19, 22], [43, 50]]
```

```python solution
def matmul(a, b):
    return [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]
```
