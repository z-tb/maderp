"""Find helpers: plain string functions behind the Find and Replace dialog."""

TEXT = "Foo bar foo\nBAZ foo.é É"


def test_find_all_ignores_case_by_default(maderp):
    assert maderp.find_all(TEXT, "foo") == [(0, 3), (8, 11), (16, 19)]


def test_find_all_match_case(maderp):
    assert maderp.find_all(TEXT, "foo", True) == [(8, 11), (16, 19)]


def test_find_all_unicode_case(maderp):
    assert maderp.find_all(TEXT, "é") == [(20, 21), (22, 23)]


def test_empty_query_matches_nothing(maderp):
    assert maderp.find_all(TEXT, "") == []
    assert maderp.find_next(TEXT, "", 0) is None
    assert maderp.find_prev(TEXT, "", 0) is None


def test_regex_characters_are_literal(maderp):
    text = "a.b a+b (x) [y] a*b"
    assert maderp.find_all(text, ".") == [(1, 2)]
    assert maderp.find_all(text, "a+b") == [(4, 7)]
    assert maderp.find_all(text, "(x)") == [(8, 11)]
    assert maderp.find_all(text, "[y]") == [(12, 15)]
    assert maderp.find_all(text, "\\") == []


def test_find_next(maderp):
    assert maderp.find_next(TEXT, "foo", 3) == (8, 11, False)
    assert maderp.find_next(TEXT, "foo", 8) == (8, 11, False)  # a match starting at pos counts


def test_find_next_wraps(maderp):
    assert maderp.find_next(TEXT, "foo", 20) == (0, 3, True)
    assert maderp.find_next(TEXT, "foo", 20, wrap=False) is None


def test_find_prev(maderp):
    assert maderp.find_prev(TEXT, "foo", 8) == (0, 3, False)


def test_find_prev_ends_at_or_before_pos(maderp):
    assert maderp.find_prev(TEXT, "foo", 19) == (16, 19, False)
    assert maderp.find_prev(TEXT, "foo", 18) == (8, 11, False)


def test_find_prev_wraps(maderp):
    assert maderp.find_prev(TEXT, "foo", 0) == (16, 19, True)
    assert maderp.find_prev(TEXT, "foo", 0, wrap=False) is None


def test_no_match_anywhere(maderp):
    assert maderp.find_next(TEXT, "zzz", 0) is None
    assert maderp.find_prev(TEXT, "zzz", 10) is None


def test_replace_back_to_front_keeps_offsets_valid(maderp):
    # This is how Replace All edits the buffer: last match first.
    text = "aXbXc"
    for start, end in reversed(maderp.find_all(text, "X")):
        text = text[:start] + "XX" + text[end:]
    assert text == "aXXbXXc"


def test_whole_word_skips_substrings(maderp):
    text = "the other The thé cat concat (cat)"
    assert maderp.find_all(text, "the", whole=True) == [(0, 3), (10, 13)]
    assert maderp.find_all(text, "the", match_case=True, whole=True) == [(0, 3)]
    assert maderp.find_all(text, "cat", whole=True) == [(18, 21), (30, 33)]
    assert maderp.find_all(text, "thé", whole=True) == [(14, 17)]
