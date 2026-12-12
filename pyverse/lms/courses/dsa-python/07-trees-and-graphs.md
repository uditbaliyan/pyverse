---
title: Trees and Graphs: DFS and BFS
minutes: 28
---

A **tree** is a graph with no cycles and one root. A **graph** is a set of nodes joined by edges. Almost every interesting structure, from a file system to a road map to a social network, is one of the two, and two traversals handle nearly all of them.

## A binary tree

Each node holds a value and up to two children. We will use this tree in the examples below:

```mermaid
graph TD
  A((1)) --> B((2))
  A --> C((3))
  B --> D((4))
  B --> E((5))
```

## Depth-first search (DFS)

Go as deep as possible before backing up. Recursion makes it nearly free to write, because the call stack remembers where you were. Run it, and change the tree to see the results move.

```python run
class TreeNode:
    def __init__(self, val, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right


root = TreeNode(1, TreeNode(2, TreeNode(4), TreeNode(5)), TreeNode(3))


def inorder(node):
    if node is None:
        return []
    return inorder(node.left) + [node.val] + inorder(node.right)


def height(node):
    if node is None:
        return 0
    return 1 + max(height(node.left), height(node.right))


print(inorder(root))  # [4, 2, 5, 1, 3]
print(height(root))  # 3
```

## Breadth-first search (BFS)

Visit everything one step away, then everything two steps away, and so on. A **queue** gives you that order. Processing one whole level per loop gives level-order traversal. (The class and tree are repeated so this example runs on its own.)

```python run
from collections import deque


class TreeNode:
    def __init__(self, val, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right


root = TreeNode(1, TreeNode(2, TreeNode(4), TreeNode(5)), TreeNode(3))


def level_order(root):
    if root is None:
        return []
    levels, queue = [], deque([root])
    while queue:
        level = []
        for _ in range(len(queue)):  # exactly the nodes on this level
            node = queue.popleft()
            level.append(node.val)
            if node.left:
                queue.append(node.left)
            if node.right:
                queue.append(node.right)
        levels.append(level)
    return levels


print(level_order(root))  # [[1], [2, 3], [4, 5]]
```

## Graphs as dictionaries

An **adjacency list** maps each node to its neighbours. Unlike a tree, a graph can reach the same node by several routes (and may contain cycles), so you must track **visited** nodes or you will loop forever.

```mermaid
graph LR
  A --> B
  A --> C
  B --> D
  C --> D
  C --> E
  D --> F
  E --> F
```

BFS finds the path with the fewest edges, because it explores in order of distance:

```python run
from collections import deque

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": ["F"],
    "E": ["F"],
    "F": [],
}


def bfs_path(graph, start, goal):
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        node = path[-1]
        if node == goal:
            return path
        for nxt in graph[node]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(path + [nxt])
    return None


print(bfs_path(graph, "A", "F"))  # ['A', 'B', 'D', 'F']
print(bfs_path(graph, "F", "A"))  # None (no way back)
```

::: info DFS or BFS?
Use **BFS** for shortest paths in unweighted graphs and level-by-level work. Use **DFS** for exploring everything, detecting cycles, counting connected pieces and backtracking. Both visit each node and edge once: O(V + E).
:::

## Grids are graphs

A grid is a graph where each cell is joined to its four neighbours, so grid problems use the same traversals.

## Practice

Write `num_islands(grid)`: count groups of connected `"1"` cells (up, down, left, right) in a grid of `"1"` land and `"0"` water. Use DFS and a `seen` set.

```python exercise
def num_islands(grid):
    """Number of connected groups of "1" cells."""
    # TODO: for each unseen "1", count one island and DFS to mark all its land
    pass


# tests
assert num_islands([["1", "1", "0"], ["0", "1", "0"], ["0", "0", "1"]]) == 2
assert num_islands([["0", "0"], ["0", "0"]]) == 0
assert num_islands([["1", "0", "1"], ["0", "1", "0"], ["1", "0", "1"]]) == 5
assert num_islands([]) == 0
```

```python solution
def num_islands(grid):
    if not grid:
        return 0
    rows, cols = len(grid), len(grid[0])
    seen = set()

    def dfs(r, c):
        if not (0 <= r < rows and 0 <= c < cols):
            return
        if grid[r][c] != "1" or (r, c) in seen:
            return
        seen.add((r, c))
        dfs(r + 1, c)
        dfs(r - 1, c)
        dfs(r, c + 1)
        dfs(r, c - 1)

    islands = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == "1" and (r, c) not in seen:
                islands += 1
                dfs(r, c)
    return islands
```
