---
title: Finale: Draw Anything with Spinning Circles
minutes: 30
---

Put a circle on the rim of another circle, then another on that one, each spinning at its own speed. With the right sizes, the last point can trace **any closed shape**. The recipe is the Fourier transform, and it fits in a few lines.

A point on a page is a complex number. Each circle is one complex number that rotates.

```python run
from cmath import exp, pi

square = []
corners = [-1 - 1j, 1 - 1j, 1 + 1j, -1 + 1j]
for a, b in zip(corners, corners[1:] + corners[:1]):
    square += [a + (b - a) * t / 16 for t in range(16)]
N = len(square)

def circle(k):
    return sum(p * exp(-2j * pi * k * n / N) for n, p in enumerate(square)) / N

circles = {k: circle(k) for k in range(-N // 2, N // 2)}

def draw(how_many):
    biggest = sorted(circles, key=lambda k: -abs(circles[k]))[:how_many]
    grid = [[" "] * 45 for _ in range(23)]
    for step in range(300):
        t = step / 300
        z = sum(circles[k] * exp(2j * pi * k * t) for k in biggest)
        grid[round(11 + z.imag * 8)][round(22 + z.real * 16)] = "*"
    print(how_many, "circles")
    print("\n".join("".join(row) for row in grid))

for count in (1, 5, 20):
    draw(count)
```

One circle gives a circle. Five give a rounded square. Twenty give sharp corners. Change `corners` to draw a triangle or your own shape, keeping it between -1.3 and 1.3.

The same transform splits sound into frequencies and compresses images.

## Your turn

Return where one circle's tip is at time `t`, where `t` runs from 0 to 1.

```python exercise
from cmath import exp, pi

def tip(radius, speed, t):
    # TODO: rotate radius by speed full turns per unit time
    pass


# tests
assert abs(tip(2, 1, 0) - 2) < 1e-9
assert abs(tip(2, 1, 0.25) - 2j) < 1e-9
```

```python solution
from cmath import exp, pi

def tip(radius, speed, t):
    return radius * exp(2j * pi * speed * t)
```
