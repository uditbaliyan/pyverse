"""Strict per-library config (phase 5)."""

from typing import TYPE_CHECKING

import pytest

from pyverse.playground import libraries as lib

if TYPE_CHECKING:
    from pathlib import Path

GOOD = """
title = "Python"
description = "d"
packages = []
preload = ["math"]
[[examples]]
title = "One"
code = "print(1)"
"""


def write(tmp_path: Path, name: str, text: str) -> Path:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def errors_for(tmp_path, text, name="python.toml"):
    with pytest.raises(lib.LibraryError) as info:
        lib.load_libraries(write(tmp_path, name, text))
    return info.value.errors


def test_shipped_python_config_is_valid():
    python = lib.get_library("python")
    assert python is not None
    assert python.path == "/playground/python/"
    assert python.packages == ()
    assert len(python.examples) >= 3  # noqa: PLR2004


def test_valid_file_loads(tmp_path):
    (only,) = lib.load_libraries(write(tmp_path, "python.toml", GOOD))
    assert (only.slug, only.title, only.preload) == ("python", "Python", ("math",))


def test_unknown_field_fails(tmp_path):
    assert any(
        "unknown field 'colour'" in e
        for e in errors_for(tmp_path, GOOD + 'colour = "red"\n')
    )


def test_unknown_field_in_example_fails(tmp_path):
    bad = GOOD.replace('code = "print(1)"', 'code = "print(1)"\nnote = "x"')
    assert any(
        "unknown field 'note' in examples" in e for e in errors_for(tmp_path, bad)
    )


def test_missing_title_and_examples_fail_together(tmp_path):
    found = errors_for(tmp_path, 'description = "d"\n')
    assert any("title is required" in e for e in found)
    assert any("at least one example" in e for e in found)


def test_duplicate_example_title_fails(tmp_path):
    bad = GOOD + '[[examples]]\ntitle = "One"\ncode = "print(2)"\n'
    assert any("duplicate example title" in e for e in errors_for(tmp_path, bad))


def test_packages_are_gated_until_approved(tmp_path):
    bad = GOOD.replace("packages = []", 'packages = ["numpy"]')
    assert any("package 'numpy' is not enabled" in e for e in errors_for(tmp_path, bad))


def test_enabled_package_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "ENABLED_PACKAGES", frozenset({"numpy"}))
    ok = GOOD.replace("packages = []", 'packages = ["numpy"]')
    assert lib.load_libraries(write(tmp_path, "python.toml", ok))[0].packages == (
        "numpy",
    )


@pytest.mark.parametrize(
    "path",
    ["../x.csv", "/etc/x", "a b.csv", "a//b.csv", ".hidden/../x"],
)
def test_unsafe_dataset_paths_fail(tmp_path, path):
    bad = GOOD + f'[[datasets]]\npath = "{path}"\ncontent = "a"\n'
    assert any("safe relative path" in e for e in errors_for(tmp_path, bad))


def test_safe_dataset_passes(tmp_path):
    ok = GOOD + '[[datasets]]\npath = "data/x.csv"\ncontent = "a,b\\n1,2\\n"\n'
    assert (
        lib.load_libraries(write(tmp_path, "python.toml", ok))[0].datasets[0].path
        == "data/x.csv"
    )


def test_bad_preload_and_file_name_fail(tmp_path):
    assert any(
        "not a module name" in e
        for e in errors_for(tmp_path, GOOD.replace('"math"', '"os; x"'))
    )
    assert any(
        "not a usable slug" in e
        for e in errors_for(tmp_path, GOOD, name="Bad Name.toml")
    )


def test_invalid_toml_fails(tmp_path):
    assert any("invalid TOML" in e for e in errors_for(tmp_path, "title = "))


def test_all_errors_are_listed_at_once(tmp_path):
    bad = GOOD.replace("packages = []", 'packages = ["numpy"]') + "extra = 1\n"
    assert len(errors_for(tmp_path, bad)) == 2  # noqa: PLR2004
