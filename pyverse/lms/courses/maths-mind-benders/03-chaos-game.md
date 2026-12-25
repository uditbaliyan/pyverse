---
title: Order from Dice: the Chaos Game
minutes: 20
---

Mark three corners of a triangle. Start anywhere. Pick a corner at random and jump **halfway** towards it. Mark the spot. Repeat thousands of times. What picture do you expect from pure randomness?

```python run
import random

W, H = 64, 32
corners = [(W // 2, 0), (0, H - 1), (W - 1, H - 1)]
grid = [[" "] * W for _ in range(H)]
x, y = 10.0, 10.0
for step in range(6000):
    cx, cy = random.choice(corners)
    x, y = (x + cx) / 2, (y + cy) / 2
    if step > 20:
        grid[int(y)][int(x)] = "*"
print("\n".join("".join(row) for row in grid))
```

This is the Sierpinski triangle: a shape made of three half-size copies of itself. Every jump lands you inside one of those copies, so the empty middle can never be reached again.

## Your turn

Write the single jump.

```python exercise
def halfway(point, corner):
    # TODO: return the midpoint as a tuple
    pass


# tests
assert halfway((0, 0), (10, 4)) == (5, 2)
assert halfway((3, 3), (3, 7)) == (3, 5)
```

```python solution
def halfway(point, corner):
    return ((point[0] + corner[0]) / 2, (point[1] + corner[1]) / 2)
```
