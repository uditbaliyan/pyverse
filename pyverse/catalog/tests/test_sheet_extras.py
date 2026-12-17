"""Sheet files: the optional channel, links and per-question videos."""

import pytest

from pyverse.catalog import sheets as sheets_mod

UIDS = {"problem:a", "problem:b"}
BASE = 'title = "T"\nuids = ["problem:a", "problem:b"]\n'


def load(tmp_path, text):
    (tmp_path / "t.toml").write_text(text, encoding="utf-8")
    return sheets_mod.load_sheets(UIDS, tmp_path)[0]


def errors(tmp_path, text):
    (tmp_path / "t.toml").write_text(text, encoding="utf-8")
    with pytest.raises(sheets_mod.SheetError) as exc:
        sheets_mod.load_sheets(UIDS, tmp_path)
    return exc.value.errors


def test_extras_are_optional(tmp_path):
    sheet = load(tmp_path, BASE)
    assert (sheet.channel, sheet.links, sheet.videos) == ("", (), ())


def test_extras_are_loaded(tmp_path):
    sheet = load(
        tmp_path,
        'channel = "NeetCode"\n'
        + BASE
        + '[[links]]\nlabel = "L"\nurl = "https://x.org/"\n'
        '[videos]\n"problem:a" = "https://youtu.be/xyz"\n',
    )
    assert sheet.channel == "NeetCode"
    assert sheet.links == (("L", "https://x.org/"),)
    assert sheet.videos == (("problem:a", "https://youtu.be/xyz"),)


def test_video_is_the_curated_one_or_a_search_for_the_question(tmp_path):
    sheet = load(
        tmp_path,
        'channel = "take U forward"\n'
        + BASE
        + '[videos]\n"problem:a" = "https://www.youtube.com/watch?v=1"\n',
    )
    assert sheet.video_for("problem:a", "Two Sum") == (
        "https://www.youtube.com/watch?v=1",
        False,
    )
    url, is_search = sheet.video_for("problem:b", "Two Sum")
    assert is_search
    assert url == "https://www.youtube.com/results?search_query=Two+Sum+take+U+forward"


def test_a_sheet_without_a_channel_searches_for_a_python_video(tmp_path):
    url, _ = load(tmp_path, BASE).video_for("problem:a", "FizzBuzz")
    assert url.endswith("search_query=FizzBuzz+python")


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ('[[links]]\nlabel = "L"\nurl = "http://x.org/"\n', "https url"),
        ('[[links]]\nlabel = "L"\nurl = "https://x.org/"\nextra = 1\n', "https url"),
        ('[videos]\n"problem:zzz" = "https://youtu.be/x"\n', "not in the sheet"),
        ('[videos]\n"problem:a" = "https://vimeo.com/1"\n', "YouTube"),
        ('[videos]\n"problem:a" = "http://youtu.be/1"\n', "YouTube"),
    ],
)
def test_bad_extras_are_loud(tmp_path, extra, message):
    assert any(message in e for e in errors(tmp_path, BASE + extra))


def test_channel_must_be_a_short_string(tmp_path):
    assert any("channel" in e for e in errors(tmp_path, "channel = 3\n" + BASE))
