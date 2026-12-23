"""Links to every Advent of Code puzzle. Puzzle text and inputs are never copied."""

from django.shortcuts import render

FIRST_YEAR = 2015
LAST_YEAR = 2026  # add the new year each December
SHORT_FROM = 2025  # 12 days a year from here, 25 before


def years():
    return [
        (year, range(1, 13 if year >= SHORT_FROM else 26))
        for year in range(LAST_YEAR, FIRST_YEAR - 1, -1)
    ]


def page(request):
    return render(request, "playground/advent.html", {"years": years()})
