"""``#code=`` round trip, Python and JavaScript sides (phase 5)."""

import json
import random
import subprocess
from pathlib import Path

import pytest

from pyverse.playground import hashcodec

HERE = Path(__file__).parent
CASES = [
    "print('hi')",
    "x = 1\n\tif x:\n        print('é ✓ 日本語 🐍')\n",
    "a = [i * i for i in range(100)]\n" * 40,  # compresses well
    "q",  # too short to compress
]


@pytest.mark.parametrize("code", CASES)
def test_python_round_trip(code):
    assert hashcodec.decode(hashcodec.encode(code)) == code


def test_fragment_is_only_the_code_and_url_safe():
    frag = hashcodec.fragment("print(1 + 1)  # a & b = c?")
    assert frag.startswith("code=")
    assert not set(frag[5:]) - set(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.",
    )


def test_empty_and_oversized_code_get_no_link():
    assert hashcodec.fragment("") == ""
    assert hashcodec.fragment("   \n") == ""
    rng = random.Random(1)  # noqa: S311
    noise = "".join(rng.choice("abcdef0123456789") for _ in range(20000))
    assert hashcodec.fragment(noise) == ""


def test_unknown_tag_raises():
    with pytest.raises(ValueError, match="unknown tag"):
        hashcodec.decode("q.AAAA")


def test_javascript_and_python_read_each_other(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(
        json.dumps([{"code": c, "py": hashcodec.encode(c)} for c in CASES]),
        encoding="utf-8",
    )
    result = subprocess.run(  # noqa: S603
        ["node", str(HERE / "hash.test.js"), str(spec)],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    encoded = json.loads(result.stdout.strip().splitlines()[-1])
    assert [hashcodec.decode(v) for v in encoded] == CASES
