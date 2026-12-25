---
title: Huge Powers, Quickly
minutes: 15
---

To compute `a ** e % n` you need not multiply `e` times. Square repeatedly and use the binary digits of `e`.

```python run
e = 1_000_000_007
print(bin(e))
print(len(bin(e)) - 2, "squarings instead of", e, "multiplications")
print(pow(7, e, 13))
```

## Your turn

```python exercise
def power_mod(a, e, n):
    # TODO: do not use pow
    pass


# tests
assert power_mod(2, 10, 1000) == 24
assert power_mod(3, 200, 50) == pow(3, 200, 50)
```

```python solution
def power_mod(a, e, n):
    result = 1
    a %= n
    while e:
        if e % 2:
            result = result * a % n
        a = a * a % n
        e //= 2
    return result
```
