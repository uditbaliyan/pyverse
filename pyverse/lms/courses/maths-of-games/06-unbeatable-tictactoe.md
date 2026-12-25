---
title: Capstone: Unbeatable Tic-Tac-Toe
minutes: 35
---

**Minimax** looks at every possible future. You pick the move that is best for you, assuming your opponent does the same.

A board is a string of 9 characters. A score is from the point of view of the player about to move: 1 win, 0 draw, -1 loss.

```python run
from functools import cache

LINES = ["012", "345", "678", "036", "147", "258", "048", "246"]

def winner(board):
    for a, b, c in (map(int, line) for line in LINES):
        if board[a] != " " and board[a] == board[b] == board[c]:
            return board[a]

def move(board, i, player):
    return board[:i] + player + board[i + 1:]

@cache
def score(board, player):
    if winner(board):
        return -1          # the other side just won
    if " " not in board:
        return 0
    other = "O" if player == "X" else "X"
    return max(-score(move(board, i, player), other) for i, c in enumerate(board) if c == " ")

def best_move(board, player):
    other = "O" if player == "X" else "X"
    free = [i for i, c in enumerate(board) if c == " "]
    return max(free, key=lambda i: -score(move(board, i, player), other))

def show(board):
    for r in (0, 3, 6):
        print(" | ".join(board[r:r + 3]))
    print()

print("perfect play scores", score(" " * 9, "X"))
board, player = " " * 9, "X"
while " " in board and not winner(board):
    board = move(board, best_move(board, player), player)
    player = "O" if player == "X" else "X"
    show(board)
```

Two perfect players always draw, so the best anyone can do against this program is a draw.

## Play it

Add your square (0 to 8) to `my_moves` and run again. You are X.

```python run
from functools import cache

WINS = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def won(b):
    return any(b[x] != " " and b[x] == b[y] == b[z] for x, y, z in WINS)

@cache
def score(b, p):
    if won(b):
        return -1
    if " " not in b:
        return 0
    q = "O" if p == "X" else "X"
    return max(-score(b[:i] + p + b[i + 1:], q) for i in range(9) if b[i] == " ")

my_moves = [4]
board = " " * 9
for m in my_moves:
    if board[m] != " " or won(board):
        print("square", m, "is not allowed")
        break
    board = board[:m] + "X" + board[m + 1:]
    free = [i for i in range(9) if board[i] == " "]
    if free and not won(board):
        reply = max(free, key=lambda i: -score(board[:i] + "O" + board[i + 1:], "X"))
        board = board[:reply] + "O" + board[reply + 1:]
for r in (0, 3, 6):
    print(" | ".join(board[r:r + 3]))
```

## Your turn

Use the same idea on the sticks game.

```python exercise
from functools import cache

@cache
def nim_score(sticks):
    """1 if the player to move wins, else -1. Take 1 to 3."""
    # TODO: with 0 sticks, the other player took the last one
    pass


# tests
assert nim_score(0) == -1
assert nim_score(5) == 1
assert nim_score(12) == -1
```

```python solution
from functools import cache

@cache
def nim_score(sticks):
    if sticks == 0:
        return -1
    return max(-nim_score(sticks - t) for t in (1, 2, 3) if t <= sticks)
```
