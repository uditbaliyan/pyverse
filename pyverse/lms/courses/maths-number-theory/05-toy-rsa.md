---
title: Capstone: Toy RSA
minutes: 25
---

Multiplying two large primes is easy. Recovering them from the product is very hard. RSA rests on that gap.

```python run
p, q = 61, 53
n = p * q
phi = (p - 1) * (q - 1)
e = 17                  # public
d = pow(e, -1, phi)     # private

message = [ord(c) for c in "HELLO"]
locked = [pow(m, e, n) for m in message]
print(locked)
print("".join(chr(pow(c, d, n)) for c in locked))
```

::: warning A teaching toy
Real RSA uses enormous primes and padding. Never write your own cryptography for real data; use a reviewed library.
:::

## Your turn

Break the toy: recover the private key from the public one.

```python exercise
def crack(e, n):
    # TODO: factor n, then rebuild d
    pass


# tests
assert crack(17, 3233) == 2753
```

```python solution
def crack(e, n):
    p = next(k for k in range(2, n) if n % k == 0)
    return pow(e, -1, (p - 1) * (n // p - 1))
```
