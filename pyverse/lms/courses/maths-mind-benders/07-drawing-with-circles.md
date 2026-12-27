---
title: Finale: Draw Anything with Spinning Circles
minutes: 25
---

## The puzzle

You have arms that spin, joined end to end. Each arm has its own length, start angle and whole-number speed. Can the last tip trace a **square**? A square has straight sides and sharp corners, and every arm moves in a circle.

Guess: is it impossible, or how many arms would you need?

## The plain idea

You can get as close as you like. With 20 arms the square is easy to recognise, and more arms sharpen it.

Think of a chord on a piano. Your ear hears one sound, yet it is made of separate notes. If you know which notes, and how loud each one is, you can play the chord again. Here the drawing is the sound and each circle is a note.

The analogy stops here: a chord uses a few notes. A sharp corner needs many circles, each smaller than the last.

This lesson builds on turning with complex numbers: `exp(2j * pi * k * t)` is a point at distance 1 that makes `k` turns as `t` goes from 0 to 1.

## By hand

Trace a shape with only four sample points, visited in order: 3, 1j, -1, -1j. We want one arm for each speed. An arm is a complex number: its length is the arm's length and its direction is the start angle.

The speed 0 arm never moves, so it is the average of the points.

- Average = (3 + 1j - 1 - 1j) / 4 = 2 / 4 = 0.5.

For speed 1, first **undo** the turning. A speed 1 arm moves a quarter turn between samples. So turn the four points back by 0, 1, 2 and 3 quarters, then average.

- 3 stays 3.
- 1j turned back one quarter is 1.
- -1 turned back two quarters is 1.
- -1j turned back three quarters is 1.
- Average = (3 + 1 + 1 + 1) / 4 = 1.5.

So a speed 1 arm of length 1.5 is part of this shape.

## The rule, and why it is true

To find the arm with speed `k`: turn every sample back at speed `k`, then average. This is the **discrete Fourier transform**. Discrete means it works on a list of samples, not on a smooth line.

Why does it work? Suppose the drawing really is a sum of arms. Turning back at speed `k` makes the arm with speed `k` stand still. Every other arm still spins a whole number of turns. The average of points spread evenly round a circle is the centre, zero. So all the spinning arms cancel, and only the still one survives.

With `N` samples, `N` different speeds are enough to pass through every sample exactly. We use speeds from `-N/2` to `N/2 - 1`, so both turning directions are included.

Notice what the arm for speed 1 tells you. It is the part of the drawing that goes round exactly once, anticlockwise. Its length says how much of the shape that simple circle explains. A long arm matters a lot. A tiny arm only adjusts fine detail, and that is why you can drop the small ones and still recognise the shape.

## Build it in code

First, check your two arms. The next cell turns back and averages.

```python run
from cmath import exp, pi

points = [3, 1j, -1, -1j]
N = len(points)

for k in [0, 1]:
    back = [p * exp(-2j * pi * k * n / N) for n, p in enumerate(points)]
    arm = sum(back) / N
    print("speed", k, "arm:", round(arm.real, 3), "+", round(arm.imag, 3), "j")
```

`enumerate` gives each sample its position `n`. `n / N` is how far round the drawing it is. The minus sign turns backwards.

Next, find all the arms and rebuild the points from them.

```python run
from cmath import exp, pi

points = [3, 1j, -1, -1j]
N = len(points)
arms = {k: sum(p * exp(-2j * pi * k * n / N) for n, p in enumerate(points)) / N
        for k in range(-N // 2, N // 2)}

for n, original in enumerate(points):
    z = sum(c * exp(2j * pi * k * n / N) for k, c in arms.items())
    print("sample", n, "wanted", original, "got", round(z.real, 3), "+", round(z.imag, 3), "j")
```

The rebuild line uses a plus sign: it turns forwards again. Each result matches its sample, apart from tiny rounding errors.

Now draw the square. The next cell samples 64 points along its sides and keeps only the longest arms.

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
        grid[round(11 - z.imag * 8)][round(22 + z.real * 16)] = "*"
    misses = []
    for n, p in enumerate(square):
        z = sum(circles[k] * exp(2j * pi * k * n / N) for k in biggest)
        misses.append(abs(z - p))
    print(how_many, "circles, worst miss:", round(max(misses), 3))
    print("\n".join("".join(row) for row in grid))

for count in (1, 5, 20):
    draw(count)
```

`zip` pairs each corner with the next one. `sorted` puts the longest arms first. The **worst miss** is the largest distance between a sample of the square and the tip at that moment.

One circle gives a circle. Five already look square in this coarse text picture, but the number shows they still miss. With 20 the worst miss is 0. This square is the same after a quarter turn, so only 16 of the 64 arms have any length, and the 20 longest include all of them. Trust the measurement when the picture is too rough to show a difference.

## Break it

Take too few samples and ask for a fast speed. Predict what speed 5 looks like with only 4 samples.

```python run
from cmath import exp, pi

N = 4
for n in range(N):
    slow = exp(2j * pi * 1 * n / N)
    fast = exp(2j * pi * 5 * n / N)
    print("sample", n, "same point:", abs(slow - fast) < 1e-9)
```

All four match. Between two samples, speed 5 makes one extra full turn that nobody sees. Speeds 1 and 5 cannot be told apart. This is **aliasing**, the reason film can show a fast wheel turning slowly.

## Experiment

1. Change `corners` to three points for a triangle, between -1.3 and 1.3. Will 5 arms be enough to recognise it?
2. Draw with 10 arms. Predict the worst miss before you run it.
3. Use the first arms by speed, -2 to 2, instead of the longest. Compare with 5 circles.

## Where it is used

Audacity, a free audio editor, has a Plot Spectrum tool. It applies a fast form of this transform to recorded sound and shows how strong each frequency is. A **frequency** is a speed of turning. JPEG images use a close relative, the cosine transform, on small blocks of pixels.

## Exercise 1: the centre

Return the speed 0 arm of a list of points.

```python exercise
def centre(points):
    # Hint: speed 0 means no turning, so only the average is left.
    pass


# tests
assert centre([3, 1j, -1, -1j]) == 0.5
assert centre([2 + 2j]) == 2 + 2j
assert centre([1, -1]) == 0
```

```python solution
def centre(points):
    return sum(points) / len(points)
```

It is the middle of the samples.

## Exercise 2: any one arm

Return the arm with speed `k`.

```python exercise
from cmath import exp, pi


def arm(points, k):
    # Hint: turn sample n back by k * n / N turns, then average.
    pass


# tests
assert abs(arm([3, 1j, -1, -1j], 1) - 1.5) < 1e-9
assert abs(arm([1, 1j, -1, -1j], 1) - 1) < 1e-9
assert abs(arm([1, 1j, -1, -1j], 0)) < 1e-9
```

```python solution
from cmath import exp, pi


def arm(points, k):
    N = len(points)
    return sum(p * exp(-2j * pi * k * n / N) for n, p in enumerate(points)) / N
```

The second test is a pure circle, so one arm describes it.

## Exercise 3: rebuild a point

Given a dictionary of speed to arm, return the tip at time `t`.

```python exercise
from cmath import exp, pi


def rebuild(arms, t):
    # Hint: turn each arm forwards and add them.
    pass


# tests
assert abs(rebuild({0: 0.5, 1: 1.5}, 0) - 2) < 1e-9
assert abs(rebuild({1: 1}, 0.25) - 1j) < 1e-9
assert abs(rebuild({1: 1, -1: 1}, 0.25)) < 1e-9
```

```python solution
from cmath import exp, pi


def rebuild(arms, t):
    return sum(c * exp(2j * pi * k * t) for k, c in arms.items())
```

This reverses the transform.

## Recap

- Turn back at one speed and average to find that arm.
- The other arms cancel to zero.
- Samples that are too far apart hide fast turning.

## Check yourself

**Why do the other arms vanish?** After turning back they still make whole turns, and evenly spread points on a circle average to the centre.

**Why are both speed signs needed?** Some parts of a shape are built from arms turning clockwise.

**Why do corners need many arms?** A sharp change of direction needs fast, small circles.
