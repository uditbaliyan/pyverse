---
title: The Three Doors
minutes: 20
---

## The puzzle

You are on a game show. There are three closed doors. Behind one is a car. Behind each of the other two is a goat. You pick door 1.

The host knows where the car is. He opens one of the other doors and shows you a goat. Then he asks: "Do you want to switch to the last closed door?"

Guess before you read on. Should you stay, switch, or does it not matter? Write your guess down, with a chance of winning next to it.

## The plain idea

Most people say it does not matter. Two doors are left, so each seems to have half a chance. That would be right if you had no idea how those two doors came to be left. But you do know.

Think of a lost key. It is in one of three coat pockets. You put your hand over one pocket. A friend who knows where the key is must now turn out one of the other two, and must pick an empty one. Your covered pocket has not changed. The pocket your friend avoided has survived a check.

The analogy stops at one point. A real friend might hint, hesitate or cheat. In the puzzle the host follows fixed rules and gives no other clue.

The rules matter, so here they are. The host always opens a door. He never opens your door. He never opens the door with the car. When he has two goats to choose from, he picks one at random.

## By hand

You pick door 1. The car is equally likely to be behind door 1, 2 or 3. **Equally likely** means that no case has a better chance than another. So imagine playing three times, once with the car in each place.

- Car behind door 1: the host opens door 2 or door 3. Staying wins. Switching loses.
- Car behind door 2: the host cannot open your door or the car, so he must open door 3. Switching to door 2 wins.
- Car behind door 3: the host must open door 2. Switching to door 3 wins.

Count the wins. Staying wins in one case out of three. Switching wins in two cases out of three.

## The rule, and why it is true

Your first pick is right one time in three. Switching wins exactly when your first pick was wrong. That is true because only two doors remain closed: yours and one other. If yours hides a goat, the other must hide the car.

So the chance of winning by switching equals the chance that you were wrong at the start, which is two in three.

The host's knowledge is what makes this work. When your pick is wrong, he has only one door he is allowed to open. His choice points away from the car. This idea is called **conditional probability**: the chance of something once you take into account what you have learned, including how you learned it.

Still unsure? Stretch the game to 100 doors. You pick one. The host, who knows where the car is, opens 98 doors with goats. One other door stays closed. Your door was right 1 time in 100. The door he skipped holds the car the other 99 times.

## Build it in code

First, list the three cases. The next cell loops over each car position and records which choice wins. It uses no randomness.

```python run
pick = 1
stay_wins = 0
switch_wins = 0

for car in [1, 2, 3]:
    can_open = [door for door in [1, 2, 3] if door != pick and door != car]
    print("car:", car, "host may open:", can_open)
    if car == pick:
        stay_wins += 1
    else:
        switch_wins += 1

print("stay wins:", stay_wins, "of 3")
print("switch wins:", switch_wins, "of 3")
```

The line that builds `can_open` is the host's rule in code. A door is allowed only if it is not your pick and not the car. When the car is behind door 2 or 3, the list has one item, so the host has no choice.

Now play many games at random. The next cell writes one game as a function and repeats it 10,000 times for each choice. The **seed** fixes the random numbers, so you get the same result each run.

```python run
import random

random.seed(1)

def play(switch):
    doors = [1, 2, 3]
    car = random.choice(doors)
    pick = random.choice(doors)
    opened = random.choice([d for d in doors if d != pick and d != car])
    if switch:
        pick = next(d for d in doors if d != pick and d != opened)
    return pick == car

games = 10_000
for switch in [False, True]:
    wins = sum(play(switch) for _ in range(games))
    print("switch" if switch else "stay", "win rate:", round(wins / games, 3))
```

`opened` follows the three rules. `next` takes the first door that is neither your old pick nor the opened one. `sum` counts `True` as 1. The two rates should sit close to 0.333 and 0.667. They are not exact, because 10,000 games is a sample.

## Break it

What if the host does not know where the car is? He opens one of the two other doors at random. Sometimes he reveals the car. Throw those games away and keep only the games where you happen to see a goat. Guess the switch win rate.

```python run
import random

random.seed(2)
kept = 0
switch_wins = 0

for _ in range(30_000):
    car = random.randrange(3)
    pick = random.randrange(3)
    opened = random.choice([d for d in range(3) if d != pick])
    if opened == car:
        continue
    kept += 1
    other = 3 - pick - opened
    switch_wins += other == car

print("games kept:", kept)
print("switch win rate:", round(switch_wins / kept, 3))
```

The rate is now close to 0.5. You see the same picture, a goat behind an open door, yet the answer differs. A blind host opens a goat more often when your pick was right, because then both of his doors hide goats. Seeing a goat is now a little evidence that you picked the car. That exactly cancels the advantage of switching.

The line `3 - pick - opened` works because the door numbers 0, 1 and 2 add up to 3.

## Experiment

Change the knowing-host simulation and predict each result first.

1. Always pick door 1 instead of a random door. Will the two rates change?
2. Run 100 games instead of 10,000. How far from 0.667 do you expect to land? Try several seeds.
3. Let the host always open the lowest-numbered door he may. Does the overall switch rate change?

## Where it is used

Programs that solve the word game Wordle use the same idea. After a guess, the game colours the letters. A solver keeps only the words that would have produced exactly those colours. It does not ask only whether a word is still possible. It asks how the clue was produced under the game's rules, which is what you did with the host.

## Exercise 1: the winning door

Write `switch_pick`, which returns the door you end up with after switching. Doors are 1, 2 and 3.

```python exercise
def switch_pick(pick, opened):
    # Hint: only one door is neither pick nor opened.
    pass


# tests
assert switch_pick(1, 2) == 3
assert switch_pick(1, 3) == 2
assert switch_pick(3, 1) == 2
```

```python solution
def switch_pick(pick, opened):
    return 6 - pick - opened
```

The three door numbers add to 6. Take away the two you know and the third remains.

## Exercise 2: more doors

With `n` doors, the host opens every door except yours and one other, and never reveals the car. Return the exact chance that switching wins.

```python exercise
from fractions import Fraction


def switch_chance(n):
    # Hint: switching wins whenever your first pick was wrong.
    pass


# tests
assert switch_chance(3) == Fraction(2, 3)
assert switch_chance(100) == Fraction(99, 100)
assert switch_chance(4) == Fraction(3, 4)
```

```python solution
from fractions import Fraction


def switch_chance(n):
    return Fraction(n - 1, n)
```

Your first pick is wrong in `n - 1` cases out of `n`, and in each of them the one other closed door has the car. A `Fraction` keeps the answer exact.

## Exercise 3: one door only

Now there are `n` doors, but the host opens just one goat door. You switch to a random door among those still closed. Return the exact win chance.

```python exercise
from fractions import Fraction


def one_open_chance(n):
    # Hint: first find the chance you were wrong, then share it among the doors you could switch to.
    pass


# tests
assert one_open_chance(3) == Fraction(2, 3)
assert one_open_chance(4) == Fraction(3, 8)
assert one_open_chance(10) == Fraction(9, 80)
```

```python solution
from fractions import Fraction


def one_open_chance(n):
    return Fraction(n - 1, n) * Fraction(1, n - 2)
```

You were wrong with chance `(n - 1) / n`. After one door opens, `n - 2` doors are open to you as a new pick. When you were wrong, exactly one of them has the car.

## Recap

- List equally likely cases before you trust a feeling.
- Switching wins exactly when your first pick was wrong.
- How you learned a fact can change what it tells you.

## Check yourself

**Why does your first pick stay at one in three?** The host can always open a goat door, whatever you picked. So the opening tells you nothing new about your own door.

**Why does the other door get two in three?** It wins in every game where your first pick was wrong, and that happens two times in three.

**Why does a blind host change the answer?** He sometimes reveals the car. Keeping only goat reveals favours the games where you had already picked the car.
