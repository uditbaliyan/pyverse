---
title: Inheritance and super()
minutes: 22
---

**Inheritance** lets a class reuse and specialise another. The child class (subclass) gets everything the parent (base class) has, and can add to it or override it.

## A hierarchy

```python run
class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return "..."

    def describe(self):
        return f"{self.name} says {self.speak()}"


class Dog(Animal):
    def speak(self):  # override
        return "Woof"


class Puppy(Dog):
    def __init__(self, name, age_months):
        super().__init__(name)  # let the parent set up name
        self.age_months = age_months

    def speak(self):
        return super().speak() + "!"  # extend, don't replace


print(Dog("Rex").describe())  # Rex says Woof
print(Puppy("Bit", 3).describe())  # Bit says Woof!
print(isinstance(Puppy("Bit", 3), Animal))  # True
print(issubclass(Puppy, Dog))  # True
```

`describe` is written once in `Animal` and calls `self.speak()`, so each subclass changes the result by overriding `speak`. That is **polymorphism**: same call, behaviour chosen by the object's actual class.

## super()

`super()` gives you the next class in line, so you can call the parent's version of a method. In `__init__` it is how you make sure the parent's setup still runs. Forgetting it is a classic bug: `self.name` would never be set.

## The method resolution order

When a method is called, Python searches the classes in the **MRO**, a fixed order you can inspect:

```python run
class Animal:
    pass


class Dog(Animal):
    pass


class Puppy(Dog):
    pass


print([cls.__name__ for cls in Puppy.__mro__])
# ['Puppy', 'Dog', 'Animal', 'object']
```

With multiple inheritance the MRO keeps every class before its parents and visits each class once. If each method calls `super()`, they run in MRO order, even in a diamond:

```python run
class A:
    def hello(self):
        return ["A"]


class B(A):
    def hello(self):
        return ["B"] + super().hello()


class C(A):
    def hello(self):
        return ["C"] + super().hello()


class D(B, C):
    def hello(self):
        return ["D"] + super().hello()


print(D().hello())  # ['D', 'B', 'C', 'A']
print([k.__name__ for k in D.__mro__])  # ['D', 'B', 'C', 'A', 'object']
```

Notice that `B`'s `super()` call went to `C`, not straight to `A`. `super()` means "next in the MRO of the *instance*", not "my parent".

::: info Is-a, not has-a
Inherit only when the subclass really **is a** kind of the parent and can stand in for it anywhere. A `Dog` is an `Animal`. A `Car` is not an `Engine`: it *has* one. The next lesson covers that case.
:::

## Practice

Given an `Employee`, write `Manager` that earns the same salary plus a bonus. Use `super()` and override `pay()`.

```python exercise
class Employee:
    def __init__(self, name, salary):
        self.name = name
        self.salary = salary

    def pay(self):
        return self.salary


# TODO: class Manager(Employee) with an extra `bonus` argument
#       and a pay() that adds the bonus to the base pay

# tests
m = Manager("Grace", 5000, 800)
assert m.name == "Grace"
assert m.pay() == 5800
assert Employee("Bo", 3000).pay() == 3000
assert isinstance(m, Employee)
```

```python solution
class Employee:
    def __init__(self, name, salary):
        self.name = name
        self.salary = salary

    def pay(self):
        return self.salary


class Manager(Employee):
    def __init__(self, name, salary, bonus):
        super().__init__(name, salary)
        self.bonus = bonus

    def pay(self):
        return super().pay() + self.bonus
```
