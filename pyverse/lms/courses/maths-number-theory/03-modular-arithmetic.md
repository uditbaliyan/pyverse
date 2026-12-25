---
title: Clock Arithmetic
minutes: 20
---

On a 12 hour clock, 10 + 5 is 3. Working "mod n" means keeping only the remainder. A Caesar cipher is clock arithmetic on 26 letters.

```python run
def shift(text, k):
    return "".join(chr((ord(c) - 65 + k) % 26 + 65) if c.isupper() else c for c in text)

secret = shift("MEET AT NOON", 3)
print(secret)
print(shift(secret, -3))
```

Division is replaced by an **inverse**: the number that multiplies back to 1.

```python run
print((3 * 9) % 26)
print(pow(3, -1, 26))
```

## Your turn

Find the inverse with the extended Euclidean algorithm, or simply by search.

```python exercise
def inverse(a, n):
    """x with a*x % n == 1, or None."""
    # TODO
    pass


# tests
assert inverse(3, 26) == 9
assert inverse(2, 26) is None
```

```python solution
def inverse(a, n):
    old_r, r, old_s, s = a, n, 1, 0
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
    return old_s % n if old_r == 1 else None
```
