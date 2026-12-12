---
title: Classes, Instances and Attributes
minutes: 20
---

A **class** is a blueprint; an **instance** is one object built from it. Each instance carries its own data (attributes) and shares the class's behaviour (methods).

## A first class

```python run
class Dog:
    species = "Canis familiaris"  # class attribute, shared by all dogs

    def __init__(self, name, age):  # runs when you call Dog(...)
        self.name = name  # instance attributes, one set per dog
        self.age = age

    def speak(self):
        return f"{self.name} says woof"


rex = Dog("Rex", 3)
print(rex.speak())  # Rex says woof
print(rex.species, Dog.species)  # Canis familiaris Canis familiaris
print(vars(rex))  # {'name': 'Rex', 'age': 3}
```

`self` is simply the instance the method was called on. `rex.speak()` is the same as `Dog.speak(rex)`.

## Attribute lookup

When you read `rex.species`, Python looks on the instance first, then on the class, then on parent classes. Assigning always writes to the instance, so setting `rex.species = "wolf"` shadows the class value for Rex only.

```python run
class Dog:
    species = "Canis familiaris"

    def __init__(self, name):
        self.name = name


a, b = Dog("A"), Dog("B")
a.species = "wolf"  # writes to the instance only
print(a.species, b.species, Dog.species)  # wolf Canis familiaris Canis familiaris
```

::: warning Mutable class attributes are shared
Put a list or dict at class level and *every* instance uses the same one. Create per-instance containers inside `__init__`.
:::

```python run
class Bad:
    items = []  # one list for everyone


class Good:
    def __init__(self):
        self.items = []  # a new list per instance


x, y = Bad(), Bad()
x.items.append(1)
print(y.items)  # [1]  surprise!

p, q = Good(), Good()
p.items.append(1)
print(q.items)  # []
```

## Class methods and static methods

A `@classmethod` receives the class (`cls`) and is the standard way to write an **alternative constructor**. A `@staticmethod` receives nothing special and is just a function that lives in the class's namespace.

```python run
class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius

    @classmethod
    def from_fahrenheit(cls, fahrenheit):
        return cls((fahrenheit - 32) * 5 / 9)

    @staticmethod
    def is_valid(celsius):
        return celsius >= -273.15


print(Temperature.from_fahrenheit(212).celsius)  # 100.0
print(Temperature.is_valid(-300))  # False
```

Using `cls(...)` instead of `Temperature(...)` means a subclass calling `from_fahrenheit` gets an instance of the subclass.

## Practice

Write a `BankAccount` with an `owner`, a `balance` that starts at 0, a `deposit(amount)` and a `withdraw(amount)`. Both reject non-positive amounts, and `withdraw` rejects amounts larger than the balance. Raise `ValueError`.

```python exercise
class BankAccount:
    # TODO: __init__(self, owner), deposit, withdraw
    pass


# tests
acct = BankAccount("Ada")
assert acct.balance == 0
acct.deposit(100)
acct.withdraw(30)
assert acct.balance == 70
for bad in (
    lambda: acct.deposit(0),
    lambda: acct.withdraw(500),
    lambda: acct.withdraw(-5),
):
    try:
        bad()
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
assert acct.balance == 70
assert BankAccount("Bo").balance == 0
```

```python solution
class BankAccount:
    def __init__(self, owner):
        self.owner = owner
        self.balance = 0

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.balance += amount

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        if amount > self.balance:
            raise ValueError("insufficient funds")
        self.balance -= amount
```
