---
title: Order from Dice: the Chaos Game
minutes: 20
---

## The puzzle

Mark three corners of a triangle. Put a dot anywhere. Now pick one of the corners at random, move your dot **halfway** towards it, and leave a mark. Do this thousands of times.

What picture will the marks make? A filled triangle? A shapeless cloud? Sketch your guess before you read on.

## The plain idea

The marks form a triangle full of triangular holes, and the holes contain smaller holes. The shape is called the **Sierpinski triangle**.

Think of a photocopier set to half size. Make three small copies of a whole picture and place one in each corner of the frame. Then copy that result the same way, again and again. Whatever you started with, the details of it shrink away. Only the arrangement of copies survives.

The analogy stops at one point. The copier makes all three copies at once. The game moves one dot, choosing one copy at a time, and builds the picture mark by mark.

## By hand

Use the corners (0, 0), (8, 0) and (0, 8). Start at the point (2, 2). Suppose the random picks are the second, third and first corners.

A point halfway between two points has the average of their x values and the average of their y values. This is the **midpoint**.

- Towards (8, 0): x is (2 + 8) / 2 = 5, y is (2 + 0) / 2 = 1. New point (5, 1).
- Towards (0, 8): x is (5 + 0) / 2 = 2.5, y is (1 + 8) / 2 = 4.5. New point (2.5, 4.5).
- Towards (0, 0): x is 1.25, y is 2.25. New point (1.25, 2.25).

## The rule, and why it is true

Each move squeezes the whole triangle into half size around one corner. So there are three possible squeezes, one for each corner.

Look at where a squeeze can send points of the big triangle. It sends them into the small half-size triangle at that corner. The three small triangles only touch each other at single points. The upside-down triangle in the middle belongs to none of them. So a dot inside the big triangle can never jump into the middle.

Now repeat the argument. The next move squeezes those three small triangles, with their hole, into each corner. So every small triangle gets a hole too. After many moves the dot can only be in places that survive every round of hole cutting.

A shape built from smaller copies of itself is called **self-similar**, and shapes of this kind are known as **fractals**. The random choices decide the order in which places are visited. The rules of the squeezes decide which places exist.

## Build it in code

First, follow the three hand moves. The next cell prints each new point.

```python run
corners = [(0, 0), (8, 0), (0, 8)]
x, y = 2, 2

for pick in [1, 2, 0]:
    cx, cy = corners[pick]
    x, y = (x + cx) / 2, (y + cy) / 2
    print("towards", corners[pick], "-> now at", (x, y))
```

`pick` is a position in the list of corners, counted from 0. The line with two names on the left updates both coordinates together.

Now let chance choose the corners and draw the marks as text. The next cell plays 6,000 moves.

```python run
import random

random.seed(5)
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

`grid` is a list of rows of characters. `int` cuts a coordinate down to a whole cell. Rows count downwards, so row 0 is the top.

The first 20 moves are not drawn. The start point (10, 10) lies outside the triangle. Every move halves the distance to the triangle, so after 20 moves that distance is far too small to see.

## Break it

Does any rule with three corners give holes? Change one thing: jump two thirds of the way to the corner. Predict the picture.

```python run
import random

random.seed(5)
W, H = 64, 32
corners = [(W // 2, 0), (0, H - 1), (W - 1, H - 1)]

for part in [2 / 3, 1 / 3]:
    grid = [[" "] * W for _ in range(H)]
    x, y = 32.0, 20.0
    for step in range(3000):
        cx, cy = random.choice(corners)
        x, y = x + (cx - x) * part, y + (cy - y) * part
        if step > 20:
            grid[int(y)][int(x)] = "*"
    print("part of the way:", round(part, 2))
    print("\n".join("".join(row) for row in grid))
```

With two thirds, the copies are only one third as big, so they stand apart with wide gaps. With one third, the copies are two thirds as big. They overlap and cover the holes, so the marks spread right across the triangle. Halfway is the size at which the three copies just touch.

## Experiment

1. Use four corners of a square and jump halfway. Predict: a fractal, or a filled square?
2. Never draw the first 0 moves instead of 20. Where do the stray marks appear?
3. Pick the first corner twice as often, with `random.choices` and `weights=[2, 1, 1]`. Does the shape change, or only how thickly parts are marked?

## Where it is used

Biologists draw DNA with this game, under the name **chaos game representation**. They use four corners, one for each DNA letter: A, C, G and T. For each letter in a sequence, the dot moves halfway to that letter's corner. The letters are not random, so patterns in the picture show which short words are common or missing.

## Exercise 1: one jump

Return the midpoint between a point and a corner, as a tuple.

```python exercise
def halfway(point, corner):
    # Hint: average the x values, then the y values.
    pass


# tests
assert halfway((0, 0), (10, 4)) == (5, 2)
assert halfway((3, 3), (3, 7)) == (3, 5)
assert halfway((1, 1), (1, 1)) == (1, 1)
```

```python solution
def halfway(point, corner):
    return ((point[0] + corner[0]) / 2, (point[1] + corner[1]) / 2)
```

Each coordinate is handled on its own. Index 0 is x and index 1 is y.

## Exercise 2: follow a path

Given a start point and a list of corners to visit, return every point reached, in order.

```python exercise
def walk(start, picks):
    # Hint: keep the current point and append each new one to a list.
    pass


# tests
assert walk((2, 2), [(8, 0), (0, 8)]) == [(5, 1), (2.5, 4.5)]
assert walk((1, 1), []) == []
assert walk((0, 0), [(4, 4), (4, 4)]) == [(2, 2), (3, 3)]
```

```python solution
def walk(start, picks):
    x, y = start
    path = []
    for cx, cy in picks:
        x, y = (x + cx) / 2, (y + cy) / 2
        path.append((x, y))
    return path
```

The current point carries over from one jump to the next.

## Exercise 3: count what survives

In the exact shape, each round turns one triangle into three triangles of half the side. Return the number of triangles and the share of the original area left after `rounds`.

```python exercise
from fractions import Fraction


def survivors(rounds):
    # Hint: halving the side leaves one quarter of the area.
    pass


# tests
assert survivors(0) == (1, 1)
assert survivors(1) == (3, Fraction(3, 4))
assert survivors(3) == (27, Fraction(27, 64))
```

```python solution
from fractions import Fraction


def survivors(rounds):
    return 3**rounds, Fraction(3, 4) ** rounds
```

Three copies with a quarter of the area each keep three quarters. The area shrinks towards zero while the number of pieces grows without limit.

## Recap

- Each move is a half-size squeeze towards a corner.
- The middle hole cannot be reached from inside, and each squeeze copies the hole smaller.
- Random choices set the order of the marks, not the shape.

## Check yourself

**Why is there a hole in the middle?** Every move lands inside one of the three corner triangles, and the middle belongs to none of them.

**Why are there holes inside holes?** A move copies the whole pattern, hole included, into a corner at half size.

**Why does the start point hardly matter?** Each move halves the effect of where you began, so it soon becomes too small to see.
