---
title: Primes and the Sieve
minutes: 20
---

A prime has exactly two divisors: 1 and itself. The **Sieve of Eratosthenes** finds them by crossing out multiples.

```python run
limit = 100
is_prime = [False, False] + [True] * (limit - 1)
for p in range(2, int(limit ** 0.5) + 1):
    if is_prime[p]:
        for multiple in range(p * p, limit + 1, p):
            is_prime[multiple] = False
print([n for n, prime in enumerate(is_prime) if prime])
```

## Your turn

Break a number into its prime factors.

```python exercise
def factorise(n):
    # TODO: divide out 2, then 3, and so on
    pass


# tests
assert factorise(360) == [2, 2, 2, 3, 3, 5]
assert factorise(97) == [97]
```

```python solution
def factorise(n):
    factors, p = [], 2
    while p * p <= n:
        while n % p == 0:
            factors.append(p)
            n //= p
        p += 1
    if n > 1:
        factors.append(n)
    return factors
```
