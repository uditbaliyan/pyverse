# ruff: noqa: E501
"""``/practice/visualizers/``: step-by-step algorithm animations."""

from __future__ import annotations

import re

from django.http import Http404
from django.shortcuts import render

ALGORITHMS = [
    {
        "slug": "bubble-sort",
        "title": "Bubble sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "code": "for end in range(len(a) - 1, 0, -1):\n    for i in range(end):\n        if a[i] > a[i + 1]:\n            a[i], a[i + 1] = a[i + 1], a[i]",
    },
    {
        "slug": "selection-sort",
        "title": "Selection sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "code": "for i in range(len(a)):\n    low = min(range(i, len(a)), key=a.__getitem__)\n    a[i], a[low] = a[low], a[i]",
    },
    {
        "slug": "insertion-sort",
        "title": "Insertion sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "code": "for i in range(1, len(a)):\n    j = i\n    while j and a[j - 1] > a[j]:\n        a[j - 1], a[j] = a[j], a[j - 1]\n        j -= 1",
    },
    {
        "slug": "merge-sort",
        "title": "Merge sort",
        "group": "Sorting",
        "cost": "O(n log n)",
        "code": "def merge_sort(a):\n    if len(a) < 2:\n        return a\n    mid = len(a) // 2\n    return list(heapq.merge(merge_sort(a[:mid]), merge_sort(a[mid:])))",
    },
    {
        "slug": "quick-sort",
        "title": "Quick sort",
        "group": "Sorting",
        "cost": "O(n log n) average",
        "code": "def quick_sort(a, lo, hi):\n    if lo >= hi:\n        return\n    p = lo\n    for i in range(lo, hi):\n        if a[i] < a[hi]:\n            a[i], a[p] = a[p], a[i]\n            p += 1\n    a[p], a[hi] = a[hi], a[p]\n    quick_sort(a, lo, p - 1)\n    quick_sort(a, p + 1, hi)",
    },
    {
        "slug": "linear-search",
        "title": "Linear search",
        "group": "Searching",
        "cost": "O(n)",
        "code": "for i, value in enumerate(a):\n    if value == target:\n        return i\nreturn -1",
    },
    {
        "slug": "binary-search",
        "title": "Binary search",
        "group": "Searching",
        "cost": "O(log n)",
        "code": "lo, hi = 0, len(a) - 1\nwhile lo <= hi:\n    mid = (lo + hi) // 2\n    if a[mid] == target:\n        return mid\n    if a[mid] < target:\n        lo = mid + 1\n    else:\n        hi = mid - 1\nreturn -1",
    },
    {
        "slug": "breadth-first-search",
        "title": "Breadth-first search",
        "group": "Graphs",
        "cost": "O(V + E)",
        "code": "queue, seen = deque([start]), {start}\nwhile queue:\n    cell = queue.popleft()\n    for nxt in neighbours(cell):\n        if nxt not in seen:\n            seen.add(nxt)\n            queue.append(nxt)",
    },
    {
        "slug": "depth-first-search",
        "title": "Depth-first search",
        "group": "Graphs",
        "cost": "O(V + E)",
        "code": "stack, seen = [start], set()\nwhile stack:\n    cell = stack.pop()\n    if cell not in seen:\n        seen.add(cell)\n        stack.extend(neighbours(cell))",
    },
    {
        "slug": "heap-sort",
        "title": "Heap sort",
        "group": "Sorting",
        "cost": "O(n log n)",
        "idea": "Build a max-heap, then move the largest value to the end again and again.",
    },
    {
        "slug": "shell-sort",
        "title": "Shell sort",
        "group": "Sorting",
        "cost": "depends on the gaps",
        "idea": "Insertion sort over values a gap apart, halving the gap each round.",
    },
    {
        "slug": "cocktail-sort",
        "title": "Cocktail shaker sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "idea": "Bubble sort that goes forwards, then backwards.",
    },
    {
        "slug": "comb-sort",
        "title": "Comb sort",
        "group": "Sorting",
        "cost": "O(n²) worst",
        "idea": "Bubble sort with a gap that shrinks by 1.3 each pass.",
    },
    {
        "slug": "gnome-sort",
        "title": "Gnome sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "idea": "Step forwards while in order; swap and step back when not.",
    },
    {
        "slug": "odd-even-sort",
        "title": "Odd-even sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "idea": "Compare all odd pairs, then all even pairs, until nothing moves.",
    },
    {
        "slug": "pancake-sort",
        "title": "Pancake sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "idea": "Flip the largest value to the front, then flip it into place.",
    },
    {
        "slug": "cycle-sort",
        "title": "Cycle sort",
        "group": "Sorting",
        "cost": "O(n²)",
        "idea": "Put each value straight into its final position, with very few writes.",
    },
    {
        "slug": "counting-sort",
        "title": "Counting sort",
        "group": "Sorting",
        "cost": "O(n + k)",
        "idea": "Count each value, then write the values back in order.",
    },
    {
        "slug": "radix-sort",
        "title": "Radix sort",
        "group": "Sorting",
        "cost": "O(d·n)",
        "idea": "Sort stably by the last digit, then by the next one.",
    },
    {
        "slug": "jump-search",
        "title": "Jump search",
        "group": "Searching",
        "cost": "O(√n)",
        "idea": "Jump ahead in blocks, then scan the block that can hold the target.",
    },
    {
        "slug": "interpolation-search",
        "title": "Interpolation search",
        "group": "Searching",
        "cost": "O(log log n) on even data",
        "idea": "Guess the position from the target's value.",
    },
    {
        "slug": "exponential-search",
        "title": "Exponential search",
        "group": "Searching",
        "cost": "O(log n)",
        "idea": "Double the bound until it passes the target, then binary search.",
    },
    {
        "slug": "ternary-search",
        "title": "Ternary search",
        "group": "Searching",
        "cost": "O(log n)",
        "idea": "Split the sorted range into three parts each step.",
    },
    {
        "slug": "dijkstra",
        "title": "Dijkstra's algorithm",
        "group": "Graphs",
        "cost": "O(E log V)",
        "idea": "Always expand the cell closest to the start. All steps cost 1 here.",
    },
    {
        "slug": "a-star",
        "title": "A* search",
        "group": "Graphs",
        "cost": "O(E log V)",
        "idea": "Expand the cell with the lowest distance so far plus estimated distance left.",
    },
    {
        "slug": "greedy-best-first",
        "title": "Greedy best-first search",
        "group": "Graphs",
        "cost": "O(E log V)",
        "idea": "Expand the cell that looks nearest the goal. Fast, but not always shortest.",
    },
    {
        "slug": "reverse-array",
        "title": "Reverse an array",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "Two pointers swap from both ends inwards.",
    },
    {
        "slug": "two-sum-sorted",
        "title": "Two pointers: pair sum",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "In sorted data, move the left or right pointer towards the target sum.",
    },
    {
        "slug": "sliding-window",
        "title": "Sliding window maximum sum",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "Slide a window of 4, adding one value and dropping one.",
    },
    {
        "slug": "kadane",
        "title": "Kadane's algorithm",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "Keep the best sum ending here; restart when starting fresh is better.",
    },
    {
        "slug": "dutch-flag",
        "title": "Dutch national flag",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "Partition into small, middle and large in one pass.",
    },
    {
        "slug": "majority-vote",
        "title": "Boyer-Moore majority vote",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "A candidate gains a vote on a match and loses one otherwise.",
    },
    {
        "slug": "shuffle",
        "title": "Fisher-Yates shuffle",
        "group": "Array techniques",
        "cost": "O(n)",
        "idea": "Swap each position with a random one at or before it.",
    },
]
# regroup on the list page needs each group to be in one run
GROUPS = ("Sorting", "Searching", "Graphs", "Array techniques")
ALGORITHMS.sort(key=lambda a: GROUPS.index(a["group"]))


def paths() -> list[str]:
    base = "/practice/visualizers/"
    return [base] + [f"{base}{a['slug']}/" for a in ALGORITHMS]


def complexity(cost: str) -> str:
    """``"O(n log n) average"`` -> ``"O(n log n)"``, for the filter."""
    found = re.match(r"O\([^)]*\)", cost)
    return found[0] if found else "Other"


def index(request):
    rows = [{**a, "complexity": complexity(a["cost"])} for a in ALGORITHMS]
    return render(request, "playground/visualizers.html", {"rows": rows})


def detail(request, slug):
    algorithm = next((a for a in ALGORITHMS if a["slug"] == slug), None)
    if algorithm is None:
        raise Http404
    return render(request, "playground/visualizer.html", {"algo": algorithm})
