import textwrap
from fractions import Fraction

import pytest

from musictools.drums import (
    ACCENT,
    GHOST,
    NORMAL,
    DrumPattern,
    Hit,
    Instrument,
    format_pattern,
    parse_pattern,
)

F = Fraction
ONE_BAR = "x...|....|....|...."
KICK, SNARE, HAT = Instrument.KICK, Instrument.SNARE, Instrument.CLOSED_HAT


def rows(text: str) -> str:
    return textwrap.dedent(text).strip("\n")


BOOM_BAP = rows("""
    kick   x...|....|..x.|....
    snare  ....|x...|....|x...
    hat    x.x.|x.x.|x.x.|X.x.
""")

TWO_BARS = rows("""
    kick      x...|....|..x.|....||x...|..x.|..x.|....
    snare     ....|x...|....|x...||....|x..o|....|x...
    open-hat  ....|....|....|....||....|....|....|..x.
""")

TRIPLETS = rows("""
    kick   x..|...|x..|...
    snare  ...|x..|...|x..
    hat    xxx|xxx|xxx|xXx
""")

THIRTY_SECONDS = rows("""
    hat  x...x...|x...x...|x...x...|xxxxxxxx
""")


def test_parse_reads_positions_and_velocities() -> None:
    pattern = parse_pattern(BOOM_BAP)

    assert pattern.bars == 1
    assert pattern.instruments == (KICK, SNARE, HAT)
    assert pattern.hits(KICK) == (Hit(0), Hit(F(5, 2)))
    assert pattern.hits(SNARE) == (Hit(1), Hit(3))
    assert [h.position for h in pattern.hits(HAT)] == [F(k, 2) for k in range(8)]
    assert pattern.hits(HAT)[6].velocity == ACCENT


def test_parse_reads_ghosts_and_bars() -> None:
    pattern = parse_pattern(TWO_BARS)

    assert pattern.bars == 2
    assert pattern.hits(SNARE)[3] == Hit(F(23, 4), GHOST)
    assert pattern.hits(Instrument.OPEN_HAT) == (Hit(F(15, 2)),)


@pytest.mark.parametrize(
    ("text", "grid"), [(BOOM_BAP, 16), (TWO_BARS, 16), (TRIPLETS, 12), (THIRTY_SECONDS, 32)]
)
def test_notation_prints_back_unchanged(text: str, grid: int) -> None:
    assert format_pattern(parse_pattern(text, grid), grid) == text


@pytest.mark.parametrize(
    ("text", "grid"), [(BOOM_BAP, 16), (TWO_BARS, 16), (TRIPLETS, 12), (THIRTY_SECONDS, 32)]
)
def test_the_formatter_finds_the_grid_itself(text: str, grid: int) -> None:
    assert format_pattern(parse_pattern(text, grid)) == text


def test_triplets_land_on_thirds_of_a_beat() -> None:
    pattern = parse_pattern(TRIPLETS, 12)

    assert [h.position for h in pattern.hits(HAT)][:4] == [0, F(1, 3), F(2, 3), 1]
    assert pattern.hits(SNARE) == (Hit(1), Hit(3))


def test_separators_spaces_comments_and_blank_lines_are_ignored() -> None:
    text = """
        # the example from the issue, with a bar line after beat 2
        kick   x.......|..x.....

        snare  ....x...|....x...
        hat	x.x. x.x. x.x. x.x.
    """
    pattern = parse_pattern(text)

    assert pattern.hits(KICK) == (Hit(0), Hit(F(5, 2)))
    assert pattern.hits(SNARE) == (Hit(1), Hit(3))
    assert len(pattern.hits(HAT)) == 8
    assert format_pattern(pattern).splitlines()[0] == "kick   x...|....|..x.|...."


def test_instrument_names_are_read_in_any_case() -> None:
    assert parse_pattern("KICK x...|....|....|....").instruments == (KICK,)


def test_rows_of_rests_are_kept() -> None:
    text = rows("""
        kick   x...|....|....|....
        crash  ....|....|....|....
    """)
    pattern = parse_pattern(text)

    assert pattern.hits(Instrument.CRASH) == ()
    assert format_pattern(pattern) == text


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("kick x...|y...|....|....", r"row 'kick': unknown step 'y' at step 5; use x \(hit\)"),
        ("kick x...\nsnare x..", r"row 'snare' has 3 steps, but row 'kick' has 4"),
        (f"kick {ONE_BAR}\ncowbell {ONE_BAR}", r"row 'cowbell': unknown instrument"),
        (f"kick {ONE_BAR}\nKick {ONE_BAR}", r"row 'Kick': kick has a row already"),
        ("kick x...|....|....", r"row 'kick' has 12 steps, which is not a whole number of 16-step"),
        ("kick", r"row 'kick' has no steps"),
        ("snare |||", r"row 'snare' has no steps"),
        ("", "no rows"),
        ("# just a comment\n\n", "no rows"),
    ],
)
def test_malformed_notation_names_the_row(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_pattern(text)


@pytest.mark.parametrize(
    ("grid", "error", "message"),
    [
        (0, ValueError, "positive multiple of 4"),
        (10, ValueError, "positive multiple of 4"),
        (16.0, TypeError, "must be an int"),
        (True, TypeError, "must be an int"),
    ],
)
def test_grids_must_be_positive_multiples_of_four(
    grid: int, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        parse_pattern(BOOM_BAP, grid)
    with pytest.raises(error, match=message):
        format_pattern(parse_pattern(BOOM_BAP), grid)


def test_velocities_print_as_the_nearest_symbol() -> None:
    velocities = [127, 115, 114, 100, 76, 75, 50, 1]
    pattern = DrumPattern(2, {HAT: [Hit(k, v) for k, v in enumerate(velocities)]})

    assert format_pattern(pattern, 4) == "hat  X|X|x|x||x|o|o|o"


def test_mixed_straight_and_triplet_hits_use_a_48_step_grid() -> None:
    pattern = DrumPattern(1, {HAT: [Hit(0), Hit(F(1, 4)), Hit(F(1, 3))]})
    row = format_pattern(pattern).removeprefix("hat  ")

    assert len(row.replace("|", "")) == 48
    assert row.startswith("x..xx.......|")


def test_hits_off_every_grid_are_refused_by_name() -> None:
    swung = DrumPattern(1, {KICK: [Hit(0)], HAT: [Hit(0), Hit(F(31, 60)), Hit(F(1, 7))]})

    message = r"off a 48-step grid .*: hat at beat 1/7, hat at beat 31/60$"
    with pytest.raises(ValueError, match=message):
        format_pattern(swung)


def test_hits_off_a_chosen_grid_are_refused() -> None:
    message = "off a 16-step grid can't be written as steps: hat at beat 1/3"
    with pytest.raises(ValueError, match=message):
        format_pattern(parse_pattern(TRIPLETS, 12), 16)


def test_long_lists_of_off_grid_hits_are_shortened() -> None:
    hits = [Hit(F(k, 7)) for k in range(1, 8)]  # 7/7 is beat 1, on the grid

    with pytest.raises(ValueError, match=r"hat at beat 5/7 and 1 more$"):
        format_pattern(DrumPattern(2, {HAT: hits}))


def test_an_empty_pattern_formats_as_nothing() -> None:
    assert format_pattern(DrumPattern(1, {})) == ""
    assert NORMAL == 100
