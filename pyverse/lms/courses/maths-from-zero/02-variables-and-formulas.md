---
title: Variables and Formulas
minutes: 15
---

A **variable** is a name for a value. A **function** is a formula with a name, ready to reuse.

```python run
def celsius_to_fahrenheit(c):
    return c * 9 / 5 + 32

for c in (-40, 0, 37, 100):
    print(c, "C =", celsius_to_fahrenheit(c), "F")
```

## Your turn

Simple interest is principal times rate times years, with the rate in percent.

```python exercise
def simple_interest(principal, rate, years):
    # TODO
    pass


# tests
assert simple_interest(1000, 5, 2) == 100
assert simple_interest(500, 10, 0) == 0
```

```python solution
def simple_interest(principal, rate, years):
    return principal * rate * years / 100
```
