---
title: The Puzzle Nobody Can Solve
minutes: 20
---

## The puzzle

Take any whole number above zero. If it is even, halve it. If it is odd, triple it and add 1. Repeat.

Start with 27. Will the numbers settle down, or grow for ever? If they settle, how many steps will it take? Guess both.

## The plain idea

27 falls to 1 after 111 steps. On the way it climbs as high as 9,232.

Think of a hailstone in a storm cloud. Wind throws it up, gravity pulls it down, and this can happen many times before it lands. These number paths are often called **hailstone sequences**.

The analogy stops here: every real hailstone must come down. For these numbers, nobody has proved that.

## By hand

Start with 6.

- 6 is even, so halve it: 3.
- 3 is odd, so triple and add 1: 10.
- 10 is even: 5.
- 5 is odd: 16.
- 16 is even: 8, then 4, then 2, then 1.

The path is 6, 3, 10, 5, 16, 8, 4, 2, 1. It has 8 **steps**, one for each arrow between neighbours, and its **peak**, the largest number, is 16. We stop at 1, because from 1 the rule only goes round 4, 2, 1 again.

## The rule, and what is known

The claim that every start reaches 1 is the **Collatz conjecture**. A **conjecture** is a statement that people believe may be true but have not proved.

There is a reason to expect a fall. An odd number gives an even one, so a halving follows. Together those two moves multiply by about 1.5. An even number is simply halved. If odd and even turned up equally often after that, the shrinking would win.

This is a reason to believe, not a proof. It treats the path like coin tosses, but each number is fixed by the one before. Some start might climb for ever, or enter a different loop.

Computers have checked every start up to 2 to the power 71, as reported by David Barina in 2025. All of them reach 1. That is a huge number of cases and still not all of them. A **proof** must cover every number, including those no computer will reach.

You can prove some starts. A power of 2, such as 64, is halved again and again until it is 1. So it must arrive.

Notice the difference between the two kinds of statement. "27 reaches 1" is about one number, and running the rule settles it. "Every number reaches 1" is about endlessly many numbers, so running can never settle it if it is true. It could settle it if it is false: a single start that loops somewhere else would be enough. A case that breaks a claim is called a **counterexample**.

## Build it in code

First, write the rule as one function and apply it to 6. The next cell prints each move.

```python run
def step(n):
    return n // 2 if n % 2 == 0 else 3 * n + 1

n = 6
while n != 1:
    print(n, "->", step(n))
    n = step(n)
```

`n % 2` is the remainder after dividing by 2, so 0 means even. `//` keeps the result a whole number. The loop stops when `n` becomes 1.

Now collect a whole path and draw it. The next cell follows 27 and shows every fourth value as a bar.

```python run
def path(n):
    steps = [n]
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        steps.append(n)
    return steps

p = path(27)
print("steps:", len(p) - 1, "peak:", max(p))
for value in p[::4]:
    print("#" * (value * 60 // max(p)), value)
```

The list holds the start too, so the number of steps is one less than its length. `p[::4]` takes every fourth item. Each bar is scaled so the peak would be 60 wide.

Do neighbours behave alike? The next cell compares a few starts that sit side by side.

```python run
def count_steps(n):
    count = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        count += 1
    return count

for start in [26, 27, 28]:
    print("start:", start, "steps:", count_steps(start))
```

26 and 28 finish quickly, while 27 takes far longer. A tiny change in the start can give a very different path.

## Break it

Change one sign: triple and **subtract** 1. Does every start still reach 1? Predict for 5.

```python run
def path(n):
    seen = []
    while n != 1 and n not in seen:
        seen.append(n)
        n = n // 2 if n % 2 == 0 else 3 * n - 1
    return seen + [n]

for start in [3, 5, 17]:
    print("start", start, ":", path(start))
```

3 reaches 1, but 5 and 17 come back to a number already seen. They are trapped in loops. The extra check `n not in seen` is what stops the program. Without it, the cell would run for ever. So a small change to the rule destroys the pattern, and any proof for the real rule must depend on its exact details.

## Experiment

1. Try starts 97, 871 and 6171. Guess which has the longest path.
2. Start at 2 to the power 40. How many steps, and why can you know without running it?
3. Use `5 * n + 1` for odd numbers and stop after 100 moves. Do the values tend to fall or rise?

## Where it is used

The conjecture itself has no known practical use. It has served as a test for computing methods. Barina's verification program splits the range of starts into blocks and hands them to many workers on supercomputers, using both ordinary processors and graphics cards. The same pattern of splitting work is used in large searches of other kinds.

## Exercise 1: one step

Return the next number in a path.

```python exercise
def next_number(n):
    # Hint: test the remainder after dividing by 2.
    pass


# tests
assert next_number(10) == 5
assert next_number(5) == 16
assert next_number(1) == 4
```

```python solution
def next_number(n):
    return n // 2 if n % 2 == 0 else 3 * n + 1
```

The one-line `if` chooses between the two rules.

## Exercise 2: the longest path

Find the starting number below `limit` with the most steps.

```python exercise
def longest_start(limit):
    # Hint: write a step counter, then use max with a key.
    pass


# tests
assert longest_start(2) == 1
assert longest_start(10) == 9
assert longest_start(100) == 97
```

```python solution
def longest_start(limit):
    def steps(n):
        count = 0
        while n != 1:
            n = n // 2 if n % 2 == 0 else 3 * n + 1
            count += 1
        return count

    return max(range(1, limit), key=steps)
```

`key=steps` tells `max` to compare the starts by their step counts, and still return the start.

## Exercise 3: remember old answers

Return the steps for `n`, saving every answer in the dictionary `cache`.

```python exercise
def cached_steps(n, cache):
    # Hint: walk until you meet a known number, then fill in the values backwards.
    pass


# tests
cache = {1: 0}
assert cached_steps(6, cache) == 8
assert cache[3] == 7
assert cached_steps(27, cache) == 111
```

```python solution
def cached_steps(n, cache):
    trail = []
    while n not in cache:
        trail.append(n)
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    total = cache[n]
    for value in reversed(trail):
        total += 1
        cache[value] = total
    return total
```

Saving results for reuse is called **memoisation**. Paths often join, so later starts finish early.

## Recap

- A very simple rule can produce long and irregular paths.
- Checking many cases is evidence, not proof.
- Changing the rule slightly can create loops.

## Check yourself

**Why is testing not enough?** There are endlessly many starts, and any untested one could behave differently.

**Why must a power of 2 reach 1?** Each step halves it and leaves another power of 2.

**Why does the odd rule always give an even number?** Three times an odd number is odd, and adding 1 makes it even.
