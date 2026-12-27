---
title: Numbers That Spin
minutes: 20
---

## The puzzle

A dot moves round a circle of radius 2 at a steady speed. It starts at the far right. Where is it after one quarter of a turn? And can a single multiplication move it there?

Sketch the circle and guess before you read on.

## The plain idea

A point on a page needs two numbers: how far right, and how far up. A **complex number** holds both in one value. Python writes it as `2 + 3j`, meaning 2 right and 3 up. The part with `j` is called the **imaginary part** and the other is the **real part**. The names are old; both are ordinary directions on the page.

Think of the hand of a clock. Its length says how far out the tip is, and its angle says which way it points. Multiplying by the right complex number swings the hand round without changing its length.

The analogy stops here: clock hands turn clockwise. In maths, a positive turn goes anticlockwise.

## By hand

Start at 2, which is the point 2 right and 0 up. Multiply by `j`.

- 2 × j = 2j: now 0 right and 2 up.

The rule for `j` is that `j × j = -1`. Multiply by `j` again.

- 2j × j = 2 × (-1) = -2: now 2 left.

Twice more gives -2j, then 2. Each multiplication by `j` is one quarter turn, and four of them bring you home.

Try a point off the axis: (3 + 1j) × j = 3j + j × j = -1 + 3j. The point (3, 1) has moved to (-1, 3), a quarter turn round the centre.

## The rule, and why it is true

Multiplying by `j` turns any point by a quarter. Here is why. It turns "1 right" into "1 up", and "1 up" into "1 left". Every point is some amount right plus some amount up. Both pieces turn by a quarter, so their sum does too.

For other angles you need a point at distance 1 from the centre, at the angle you want. Multiplying by it turns by that angle. Python gives you this point as `exp(1j * angle)`, where `exp` is the exponential function for complex numbers. That it lands on the circle is **Euler's formula**: `exp(1j * a)` equals `cos(a) + j sin(a)`. We use this formula here without proving it.

Angles are measured in **radians**. A full turn is `2 * pi` radians, about 6.28. So after `t` full turns the angle is `2 * pi * t`. A circle of radius `r` turning `s` times per unit of time has its tip at `r * exp(2j * pi * s * t)`.

## Build it in code

First, repeat the quarter turns. The next cell multiplies by `1j` four times.

```python run
z = 2 + 0j

for quarter in range(1, 5):
    z *= 1j
    print("after", quarter, "quarter turns:", z)
```

`1j` is how Python writes `j` on its own. Plain `j` would be read as a variable name. A printed `-0` is zero with a minus sign, a quirk of decimal numbers in computers.

Now turn by any fraction. The next cell walks a tip round in eighths.

```python run
from cmath import exp, pi

for eighth in range(9):
    t = eighth / 8
    z = 2 * exp(2j * pi * t)
    print("t:", t, "right:", round(z.real, 2), "up:", round(z.imag, 2), "distance:", round(abs(z), 2))
```

`z.real` and `z.imag` read the two directions. `abs` gives the distance from the centre, which stays 2. At `t = 1` the tip is back at the start.

Now put a small circle on the rim of the big one. Adding complex numbers places one arm at the end of the other.

```python run
from cmath import exp, pi

grid = [[" "] * 49 for _ in range(25)]
for step in range(600):
    t = step / 600
    z = 2 * exp(2j * pi * t) + 0.7 * exp(2j * pi * 5 * t)
    grid[round(12 - z.imag * 4)][round(24 + z.real * 8)] = "*"

print("\n".join("".join(row) for row in grid))
```

The big arm turns once while the small arm turns five times, giving a looping flower shape. The row uses a minus sign because rows count downwards. Cells are taller than wide, so x is stretched twice as much.

## Break it

What if you turn with `exp(a)` and forget the `j`? Predict the distances.

```python run
from cmath import exp

for a in [0, 1, 2, 3]:
    print("without j:", round(abs(exp(a)), 2), "with j:", round(abs(exp(1j * a)), 2))
```

Without `j` the value grows quickly: it is ordinary exponential growth along the line. With `j` the distance stays 1 and only the direction changes.

## Experiment

1. Change the speed 5 to -5. Which way does the small arm turn, and how does the shape change?
2. Change 0.7 to 2. What happens at the centre?
3. Change the speed 5 to 2. How many times does the pattern repeat round the circle?

## Where it is used

Programs that draw and animate use this turning step to rotate points. Games, drawing tools and robot software often write it with sines and cosines, or with a small grid of numbers called a rotation matrix. Those give the same result as multiplying by `exp(1j * angle)`. In Python, one complex multiplication does it, which keeps small drawing programs short.

## Exercise 1: tip of one circle

Return where the tip is at time `t`, where `t` runs from 0 to 1.

```python exercise
from cmath import exp, pi


def tip(radius, speed, t):
    # Hint: speed * t is the number of full turns made so far.
    pass


# tests
assert abs(tip(2, 1, 0) - 2) < 1e-9
assert abs(tip(2, 1, 0.25) - 2j) < 1e-9
assert abs(tip(3, -1, 0.25) + 3j) < 1e-9
```

```python solution
from cmath import exp, pi


def tip(radius, speed, t):
    return radius * exp(2j * pi * speed * t)
```

A negative speed turns the other way.

## Exercise 2: turn about another point

Turn `point` anticlockwise about `centre` by a number of full turns.

```python exercise
from cmath import exp, pi


def turn(point, centre, turns):
    # Hint: move the centre to zero, turn, then move back.
    pass


# tests
assert abs(turn(3, 1, 0.25) - (1 + 2j)) < 1e-9
assert abs(turn(3, 1, 0.5) - (-1)) < 1e-9
assert abs(turn(5j, 0, 1) - 5j) < 1e-9
```

```python solution
from cmath import exp, pi


def turn(point, centre, turns):
    return centre + (point - centre) * exp(2j * pi * turns)
```

Subtracting gives the arm from the centre to the point. That arm is turned and put back.

## Exercise 3: a chain of arms

Each arm is a pair of radius and speed. Return the end of the whole chain.

```python exercise
from cmath import exp, pi


def chain(arms, t):
    # Hint: add one rotating arm for each pair.
    pass


# tests
assert abs(chain([(2, 1), (1, 1)], 0) - 3) < 1e-9
assert abs(chain([(2, 1), (1, -1)], 0.25) - 1j) < 1e-9
assert chain([], 0.3) == 0
```

```python solution
from cmath import exp, pi


def chain(arms, t):
    return sum(r * exp(2j * pi * s * t) for r, s in arms)
```

`sum` of nothing is 0, so an empty chain stays at the centre.

## Recap

- A complex number is one value for a point on a page.
- Multiplying by a point at distance 1 turns without stretching.
- Adding rotating numbers joins circles end to end.

## Check yourself

**Why is multiplying by `j` a quarter turn?** It sends right to up and up to left, so every mix of the two turns too.

**Why does the distance stay the same?** The number you multiply by is exactly 1 from the centre.

**Why does addition chain circles?** Adding moves the second arm so that it starts where the first one ends.
