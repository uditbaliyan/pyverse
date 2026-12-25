---
title: Bayes: Updating Beliefs
minutes: 20
---

A test catches 99% of cases and wrongly flags 5% of healthy people. Only 1 in 1000 has the condition. You test positive. How worried should you be?

```python run
people = 100_000
sick = people // 1000
true_alarms = sick * 0.99
false_alarms = (people - sick) * 0.05
print(true_alarms, false_alarms)
print(true_alarms / (true_alarms + false_alarms))
```

Under 2%. Healthy people are so numerous that their false alarms swamp the real cases.

## Your turn

```python exercise
def posterior(prior, hit_rate, false_rate):
    # TODO: P(condition given positive)
    pass


# tests
assert abs(posterior(0.001, 0.99, 0.05) - 0.01943) < 0.0001
assert posterior(0.5, 1, 0) == 1
```

```python solution
def posterior(prior, hit_rate, false_rate):
    true_pos = prior * hit_rate
    return true_pos / (true_pos + (1 - prior) * false_rate)
```
