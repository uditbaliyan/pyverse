---
title: Numbers and Operators
minutes: 12
---

Python is a calculator that remembers. Whole numbers are **integers** (`int`) and numbers with a decimal point are **floats**.

```python run
print(7 + 3, 7 - 3, 7 * 3)
print(7 / 2)     # true division
print(2 ** 10)   # power
print(2 + 3 * 4, (2 + 3) * 4)
```

Order matters: brackets, then powers, then multiply and divide, then add and subtract.

## Your turn

```python exercise
def rectangle_area(width, height):
    # TODO
    pass


# tests
assert rectangle_area(3, 4) == 12
assert rectangle_area(2.5, 2) == 5
```

```python solution
def rectangle_area(width, height):
    return width * height
```
