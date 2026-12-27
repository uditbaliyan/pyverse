---
title: Catching Fake Numbers
minutes: 20
---

## The puzzle

Take the powers of 2: 2, 4, 8, 16, 32 and so on, up to the thousandth one. Look only at the first digit of each. Which share of them start with 1?

There are nine possible first digits, 1 to 9. A natural guess is one ninth each, about 11 percent. Write your guess down.

## The plain idea

About 30 percent start with 1, and fewer than 5 percent start with 9.

Think of a savings account that doubles regularly. To get from 100 to 200 it must double in full. To get from 900 to 1,000 it needs only a small step. So the balance spends a long time starting with 1 and rushes past 9.

The analogy stops here: not all data grows. Phone numbers, adult heights and lottery draws do not follow this pattern at all.

## By hand

Write the first ten powers of 2: 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024.

Their first digits are 2, 4, 8, 1, 3, 6, 1, 2, 5, 1.

- Digit 1 appears 3 times out of 10.
- Digit 2 appears 2 times.
- Digits 3, 4, 5, 6 and 8 appear once each.
- Digits 7 and 9 do not appear.

Ten numbers are too few to prove anything. Still, the lean towards small digits already shows.

## The rule, and why it is true

For first digit `d`, the predicted share is `log10(1 + 1/d)`. This is **Benford's law**.

First, `log10(x)` asks what power of 10 gives `x`. So `log10(100)` is 2. The log of any number splits into a whole part and a part after the point. The whole part fixes how many digits the number has. Only the part after the point fixes which digit comes first.

A number starts with 1 when that leftover part lies between `log10(1)` and `log10(2)`, which is from 0 to about 0.301. It starts with 9 when the part lies between `log10(9)` and 1, a strip only 0.046 wide.

Each new power of 2 adds the same amount, `log10(2)`, to the log. So the leftover part keeps stepping along the line from 0 to 1 and wrapping round. Because `log10(2)` is not a fraction, the steps never fall into a repeating loop. Over a long run they spread evenly. An even spread lands in each strip in proportion to its width, and the widths are the Benford shares.

Here is what the idea of "spread over sizes" means in practice. Multiply every number in a Benford data set by the same amount, for example to change rupees into another currency. On the log scale every leftover part moves along by the same distance and wraps round. An even spread stays even after such a shift. So the law does not care which unit you measure in. A pattern that depended on the unit could not be a general property of the data.

## Build it in code

First, count the first ten powers. The next cell uses a `Counter`, which tallies how often each item appears.

```python run
from collections import Counter

firsts = [str(2 ** n)[0] for n in range(1, 11)]
print("first digits:", " ".join(firsts))

counts = Counter(firsts)
for d in "123456789":
    print("digit", d, "count:", counts[d])
```

`str` turns a number into text and `[0]` takes its first character. A missing digit has count 0.

Now use a thousand powers and compare with the formula. The next cell also draws a bar for each digit.

```python run
from collections import Counter
from math import log10

counts = Counter(str(2 ** n)[0] for n in range(1, 1001))
for d in "123456789":
    seen = counts[d] / 10
    law = log10(1 + 1 / int(d)) * 100
    print(d, f"seen {seen:5.1f}%  law {law:5.1f}%", "#" * int(seen))
```

Dividing a count out of 1,000 by 10 gives a percentage. The two columns agree closely. The text after `f` is a format string, and `5.1f` means one digit after the point.

## Break it

Do all large sets of numbers behave this way? Try numbers picked evenly between 100 and 999. Predict the share that start with 1.

```python run
import random
from collections import Counter

random.seed(6)
numbers = [random.randint(100, 999) for _ in range(9000)]
counts = Counter(str(n)[0] for n in numbers)

for d in "123456789":
    print("digit", d, "share:", round(counts[d] / 9000 * 100, 1), "%")
```

Each digit gets close to 11 percent. These numbers all have the same length and none is favoured, so each first digit owns an equal block of 100 numbers. Benford's law needs data spread over several sizes, such as tens, thousands and millions.

## Experiment

1. Change 2 to 3 in the powers. Will the shares change much?
2. Change 2 to 10. Predict all nine counts before you run it.
3. Multiply every power of 2 by 7, as if changing currency. Does digit 1 stay near 30 percent?

## Where it is used

Audit software such as Caseware IDEA includes a Benford test. An auditor feeds it payments or ledger entries, and it compares their first digits with the expected shares. Invented figures often fail to follow the pattern. A mismatch is only a reason to look closer. Price lists, spending limits and other ordinary causes can also bend the digits.

## Exercise 1: the first digit

Return the first digit of a whole number, ignoring the sign.

```python exercise
def first_digit(n):
    """First non-zero digit of a whole number (sign ignored)."""
    # Hint: remove the sign before you turn the number into text.
    pass


# tests
assert first_digit(4096) == 4
assert first_digit(-72) == 7
assert first_digit(5) == 5
assert first_digit(0) == 0
```

```python solution
def first_digit(n):
    return int(str(abs(n))[0])
```

`abs` drops the minus sign. Zero has no non-zero digit, and here it returns 0.

## Exercise 2: digit shares

Return the share of numbers starting with each digit from 1 to 9. Skip zeros.

```python exercise
def shares(numbers):
    # Hint: build a list of first digits, then count each one.
    pass


# tests
assert shares([1, 12, 200, 0])[1] == 2 / 3
assert shares([9])[9] == 1
assert shares([9])[1] == 0
```

```python solution
def shares(numbers):
    firsts = [str(abs(n))[0] for n in numbers if n]
    return {d: firsts.count(str(d)) / len(firsts) for d in range(1, 10)}
```

The condition `if n` leaves out zero. The tests assume at least one non-zero number.

## Exercise 3: distance from Benford

Return the largest gap between the real shares and the Benford shares.

```python exercise
from math import log10


def worst_gap(numbers):
    # Hint: compare each of the nine digits, then take the biggest absolute difference.
    pass


# tests
assert worst_gap([2**n for n in range(1, 1001)]) < 0.01
assert worst_gap(list(range(100, 1000))) > 0.15
assert round(worst_gap([1]), 3) == 0.699
```

```python solution
from math import log10


def worst_gap(numbers):
    firsts = [str(abs(n))[0] for n in numbers if n]
    return max(
        abs(firsts.count(str(d)) / len(firsts) - log10(1 + 1 / d))
        for d in range(1, 10)
    )
```

A small gap fits the law. A large gap shows a different pattern, not the reason for it.

## Recap

- In data that spans many sizes, small first digits are more common.
- The leftover part of the log decides the first digit.
- A mismatch is a clue to investigate, never proof of fraud.

## Check yourself

**Why is 1 more common than 9?** On a log scale the strip for 1 is about 0.301 wide, and the strip for 9 only 0.046.

**Why do evenly picked three-digit numbers ignore the law?** Every first digit covers exactly 100 of them.

**Why is a mismatch not proof?** Honest data can have limits or habits that change its digits.
