---
title: The Birthday Paradox
minutes: 20
---

## The puzzle

You walk into a room of strangers. How many people must be there before it is more likely than not that two of them share a birthday?

There are 365 days in a year. Guess a number before you read on. Many people say about 180, half of 365.

## The plain idea

The answer is 23. It sounds too small because you imagine someone matching **your** birthday. The puzzle asks for any two people to match each other.

Think of handshakes. When one more person joins a room, they can shake hands with everyone already there. So the number of handshakes grows much faster than the number of people. Each handshake is one chance for two birthdays to match.

The analogy stops here: handshakes are separate events, but birthday comparisons are linked. If Asha matches Ben and Ben matches Chen, then Asha must match Chen. So you cannot just add up the chances of all the pairs.

We will assume that all 365 days are equally likely and ignore 29 February. Real births are not spread perfectly evenly, but this simple model is a good start.

## By hand

Shrink the year to 10 days and put 4 people in the room. It is easier to count the opposite event: nobody shares.

- The first person can have any day: 10 out of 10.
- The second must avoid 1 used day: 9 out of 10.
- The third must avoid 2 used days: 8 out of 10.
- The fourth must avoid 3 used days: 7 out of 10.

All four steps must succeed, so multiply them: 1 × 0.9 × 0.8 × 0.7 = 0.504. That is the chance of no shared day. The chance of at least one shared day is 1 − 0.504 = 0.496.

With only 4 people and 10 days, the chance is already almost one half.

## The rule, and why it is true

For `d` days and `n` people, start with 1. For each person, multiply by the share of days that are still free. The first factor is `d / d`, the next is `(d - 1) / d`, and so on. Then subtract the result from 1.

Why multiply? Picture all the ways the first two people can get birthdays. Only a fraction of those ways have different days. Among just those, only a further fraction let the third person differ too. You are taking a fraction of a fraction.

Why subtract from 1? Either at least one pair matches or no pair does. Nothing else can happen, so the two chances add to 1. The "no match" event is called the **complement** of the "match" event. It is useful when one side is much easier to count than the other.

The handshake count explains the speed. The number of pairs among `n` people is `n × (n - 1) / 2`. For 23 people that is 253 pairs.

## Build it in code

The next cell repeats your hand calculation for any number of days. It prints the running chance of no match after each person.

```python run
days = 10
no_match = 1.0

for person in range(4):
    free = days - person
    no_match *= free / days
    print("person", person + 1, "free days:", free, "no match:", round(no_match, 3))

print("chance of a match:", round(1 - no_match, 3))
```

`person` starts at 0, so it equals the number of days already taken. The `*=` line multiplies the running result by the new share. The last line gives 0.496, the same as by hand.

Now put the rule in a function and use a real year. The next cell prints a few room sizes beside their number of pairs.

```python run
def match_chance(n, days=365):
    no_match = 1.0
    for person in range(n):
        no_match *= (days - person) / days
    return 1 - no_match

for n in [5, 22, 23, 50, 70]:
    print("people:", n, "pairs:", n * (n - 1) // 2, "chance:", round(match_chance(n), 3))
```

The chance passes one half between 22 and 23 people. At 70 it prints 0.999. It is still not certain. Certainty needs 366 people, since only then must two share a day.

A formula can hide a mistake, so check it a different way. The next cell fills 20,000 rooms with random birthdays.

```python run
import random

random.seed(3)

def has_match(n):
    birthdays = [random.randrange(365) for _ in range(n)]
    return len(set(birthdays)) < n

rooms = 20_000
hits = sum(has_match(23) for _ in range(rooms))
print("share of rooms with a match:", round(hits / rooms, 3))
```

A **set** keeps each value once. If the set is shorter than the list, some day appeared twice. The share should be near 0.507, which agrees with the formula.

## Break it

A tempting shortcut: each pair matches with chance 1 in 365, so add that up over all pairs. Predict what happens with 30 people.

```python run
for n in [10, 23, 30]:
    pairs = n * (n - 1) // 2
    print("people:", n, "added-up 'chance':", round(pairs / 365, 3))
```

For 30 people the result is above 1. No chance can exceed 1. Adding counts a room with three matching pairs three times. The sum is really the **average number** of matching pairs, which can be larger than 1. For very small rooms it is close to the true chance, because two matches at once are rare.

## Experiment

1. Change `days` to 687, the rounded length of a Mars year in Earth days. Will you need more or fewer than twice as many people as on Earth? Predict, then search for the first size above one half.
2. Double the room from 23 to 46. Do you expect the chance to double?
3. Simulate matching your own birthday: count rooms where anyone has day 0. How many people are needed to pass one half?

## Where it is used

Software often makes random identifiers and hopes no two are equal. A version 4 UUID, available in Python as `uuid.uuid4()`, has 122 random bits. Its designers need the birthday calculation with `d` equal to 2 to the power 122. Matches become likely only when the number of IDs nears the square root of that, around a billion billion. This is why programs can create them without asking a central server.

## Exercise 1: count the pairs

Return the number of different pairs among `n` people.

```python exercise
def pair_count(n):
    # Hint: each of n people pairs with n - 1 others, and that counts every pair twice.
    pass


# tests
assert pair_count(23) == 253
assert pair_count(2) == 1
assert pair_count(1) == 0
assert pair_count(0) == 0
```

```python solution
def pair_count(n):
    return n * (n - 1) // 2
```

Halving removes the double count. `//` keeps the answer a whole number.

## Exercise 2: find the tipping point

Return the smallest group whose chance of a match is at least `target`, for any number of `days`.

```python exercise
def smallest_group(target, days=365):
    # Hint: keep the running no-match value and add one person at a time.
    pass


# tests
assert smallest_group(0.5) == 23
assert smallest_group(0.99) == 57
assert smallest_group(0.5, 10) == 5
assert smallest_group(1, 1) == 2
```

```python solution
def smallest_group(target, days=365):
    different, people = 1.0, 0
    while 1 - different < target:
        different *= (days - people) / days
        people += 1
    return people
```

The loop stops at the first size that reaches the target. Reusing the running value avoids starting again for each size.

## Exercise 3: find the first repeat

Given a list of IDs, return the position of the first one that was seen before. Return `None` if all differ.

```python exercise
def first_repeat(ids):
    # Hint: remember seen values in a set while you loop with enumerate.
    pass


# tests
assert first_repeat([5, 8, 5, 8]) == 2
assert first_repeat(["a", "b", "b"]) == 2
assert first_repeat([1, 2, 3]) is None
assert first_repeat([]) is None
```

```python solution
def first_repeat(ids):
    seen = set()
    for position, value in enumerate(ids):
        if value in seen:
            return position
        seen.add(value)
    return None
```

A set answers "have I seen this?" quickly, so one pass through the list is enough.

## Recap

- "Any two match" is very different from "someone matches me".
- Count the complement when it is easier, then subtract from 1.
- Pairs grow much faster than people.

## Check yourself

**Why is 23 enough?** Those people form 253 pairs, so there are many chances for a match.

**Why multiply the free-day shares?** Every person must avoid all earlier days, one after another. Each step keeps only a fraction of what was left.

**Why can you not add pair chances?** One room can hold several matching pairs, so adding counts that room more than once.
