from collections import Counter
from fractions import Fraction
from statistics import mean

import pytest

from musictools.drums import (
    ACCENT,
    GENERAL_MIDI,
    GHOST,
    PRESETS,
    DrumPattern,
    Instrument,
    Preset,
    Style,
    format_pattern,
    get_preset,
    pick_preset,
    presets_for,
    to_clip,
)

F = Fraction
KICK, SNARE, CLAP, HAT = Instrument.KICK, Instrument.SNARE, Instrument.CLAP, Instrument.CLOSED_HAT
OPEN_HAT, COWBELL = Instrument.OPEN_HAT, Instrument.COWBELL
BACKBEAT = {SNARE, CLAP}


def by_style(style: Style) -> list[Preset]:
    return [preset for preset in PRESETS if preset.style is style]


def positions(pattern: DrumPattern, *instruments: Instrument) -> set[Fraction]:
    return {hit.position for i in instruments for hit in pattern.hits(i)}


def beats_in_bar(pattern: DrumPattern, bar: int, *instruments: Instrument) -> set[Fraction]:
    """Positions within one bar, counted in beats from its start (0 is beat 1)."""
    start = bar * 4
    return {p - start for p in positions(pattern, *instruments) if start <= p < start + 4}


def without_ghosts(pattern: DrumPattern) -> DrumPattern:
    return DrumPattern(
        pattern.bars, {i: [h for h in hits if h.velocity > GHOST] for i, hits in pattern.tracks}
    )


def ends_in_a_snare_roll(preset: Preset, length: int) -> bool:
    """Whether the last `length` 16ths of the preset are snare hits, ending on an accent,
    to roll into the loop coming round."""
    snares = {hit.position: hit.velocity for hit in preset.pattern.hits(SNARE)}
    roll = [preset.pattern.length - F(k, 4) for k in range(length, 0, -1)]
    return all(step in snares for step in roll) and snares[roll[-1]] == ACCENT


# The registry as a whole


def test_at_least_three_presets_per_style_and_twelve_in_all() -> None:
    counts = Counter(preset.style for preset in PRESETS)

    assert set(counts) == set(Style)
    assert min(counts.values()) >= 3
    assert len(PRESETS) >= 12


def test_names_are_unique_and_start_with_their_style() -> None:
    names = [preset.name for preset in PRESETS]

    assert len(names) == len(set(names))
    for preset in PRESETS:
        assert preset.name.startswith(f"{preset.style}-")


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.name)
def test_every_preset_is_playable(preset: Preset) -> None:
    pattern = preset.pattern

    assert pattern.bars in {1, 2, 4}
    assert GENERAL_MIDI.missing(pattern.instruments) == []
    assert to_clip(pattern).length == pattern.length
    assert any(pattern.hits(KICK))
    assert positions(pattern, *BACKBEAT, Instrument.RIM)


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.name)
def test_every_preset_is_written_as_the_formatter_prints_it(preset: Preset) -> None:
    # So `drums show` prints a preset exactly as it reads in the source.
    assert format_pattern(preset.pattern, preset.steps_per_bar) == preset.notation


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.name)
def test_every_preset_has_a_one_line_description_and_tempo(preset: Preset) -> None:
    assert 0 < len(preset.description) <= 80
    assert "\n" not in preset.description
    low, high = preset.tempo
    assert low <= preset.default_tempo <= high


@pytest.mark.parametrize(
    ("style", "tempo", "half_time"),
    [
        (Style.BOOM_BAP, (85, 95), False),
        (Style.TRAP, (130, 160), True),
        (Style.DRILL, (140, 150), True),
        (Style.LOFI, (70, 90), False),
        (Style.WEST_COAST, (90, 100), False),
        (Style.CRUNK, (72, 105), False),
        (Style.MEMPHIS, (120, 160), True),
        (Style.BOUNCE, (95, 110), False),
        (Style.ELECTRO, (100, 130), False),
        (Style.JERSEY_CLUB, (130, 150), False),
    ],
)
def test_tempo_and_feel_per_style(style: Style, tempo: tuple[int, int], half_time: bool) -> None:
    for preset in by_style(style):
        assert preset.tempo == tempo
        assert preset.half_time is half_time


# What makes each style sound like itself, as #4 describes it


@pytest.mark.parametrize("preset", by_style(Style.BOOM_BAP), ids=lambda p: p.name)
def test_boom_bap_has_kick_on_1_and_backbeat_on_2_and_4(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        assert 0 in beats_in_bar(pattern, bar, KICK)
        assert {1, 3} <= beats_in_bar(pattern, bar, *BACKBEAT)
    assert len(positions(pattern, KICK)) > pattern.bars  # a second, syncopated kick


def test_a_boom_bap_preset_uses_an_open_hat() -> None:
    assert any(p.pattern.hits(Instrument.OPEN_HAT) for p in by_style(Style.BOOM_BAP))


@pytest.mark.parametrize("preset", by_style(Style.TRAP), ids=lambda p: p.name)
def test_trap_backbeat_is_on_3_only(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        assert beats_in_bar(pattern, bar, *BACKBEAT) == {2}
    assert len(pattern.hits(HAT)) >= 8 * pattern.bars - 1  # straight 8ths or 16ths


@pytest.mark.parametrize("preset", by_style(Style.DRILL), ids=lambda p: p.name)
def test_drill_keeps_the_snare_on_3_with_offbeat_kicks_and_gaps(preset: Preset) -> None:
    # US drill, as in Chicago and New York: no sliding snare, unlike UK drill.
    pattern = preset.pattern
    backbeat = (SNARE, CLAP, Instrument.RIM)
    loud = DrumPattern(
        pattern.bars, {i: [h for h in pattern.hits(i) if h.velocity > GHOST] for i in backbeat}
    )
    hats = sorted(positions(pattern, HAT, Instrument.OPEN_HAT))
    following = [*hats[1:], hats[0] + pattern.length]  # the loop comes round again
    gaps = [after - before for before, after in zip(hats, following, strict=True)]

    for bar in range(pattern.bars):
        assert beats_in_bar(loud, bar, *backbeat) == {2}
    assert any(p.denominator == 4 for p in positions(pattern, KICK))  # on an e or an a
    assert max(gaps) >= F(3, 4)  # the hats stop for at least three 16ths


def test_a_drill_preset_has_a_ghost_snare_on_the_and_of_4() -> None:
    snares = [h for preset in by_style(Style.DRILL) for h in preset.pattern.hits(SNARE)]
    ghosts = {h.position % 4 for h in snares if h.velocity <= GHOST}

    assert F(7, 2) in ghosts


def test_lofi_is_sparser_and_softer_than_boom_bap() -> None:
    def per_bar(preset: Preset) -> float:
        hits = sum(len(hits) for _, hits in preset.pattern.tracks)
        return hits / preset.pattern.bars

    def loudness(preset: Preset) -> float:
        return mean(h.velocity for _, hits in preset.pattern.tracks for h in hits)

    boom_bap, lofi = by_style(Style.BOOM_BAP), by_style(Style.LOFI)
    assert max(per_bar(p) for p in lofi) <= min(per_bar(p) for p in boom_bap)
    assert max(loudness(p) for p in lofi) < min(loudness(p) for p in boom_bap)


# What makes each of the styles #15 added sound like itself


@pytest.mark.parametrize("preset", by_style(Style.WEST_COAST), ids=lambda p: p.name)
def test_west_coast_claps_on_2_and_4_over_a_sparse_syncopated_kick(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        kicks = beats_in_bar(pattern, bar, KICK)
        assert 0 in kicks
        assert 2 <= len(kicks) <= 5  # sparse: the bass carries the rhythm
        assert {1, 3} <= beats_in_bar(pattern, bar, CLAP)
        assert 2 not in beats_in_bar(pattern, bar, *BACKBEAT)  # in full time, unlike trap
    assert any(position.denominator > 1 for position in positions(pattern, KICK))


def test_west_coast_shines_with_open_hats_tambourine_and_shaker() -> None:
    presets = by_style(Style.WEST_COAST)

    assert any(positions(p.pattern, CLAP) <= positions(p.pattern, OPEN_HAT) for p in presets)
    assert any(p.pattern.hits(Instrument.TAMBOURINE) for p in presets)
    assert any(p.pattern.hits(Instrument.SHAKER) for p in presets)


@pytest.mark.parametrize("preset", by_style(Style.CRUNK), ids=lambda p: p.name)
def test_crunk_claps_on_2_and_4_over_two_or_three_kicks_and_busy_hats(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        kicks = beats_in_bar(pattern, bar, KICK)
        assert beats_in_bar(pattern, bar, CLAP) == {1, 3}
        assert 0 in kicks
        assert 2 <= len(kicks) <= 3
        assert len(beats_in_bar(pattern, bar, HAT)) >= 8


def test_crunk_has_steady_16th_hats_and_a_snare_roll_into_the_loop() -> None:
    presets = by_style(Style.CRUNK)

    assert any(len(p.pattern.hits(HAT)) == 16 * p.pattern.bars for p in presets)
    assert any(ends_in_a_snare_roll(p, 8) for p in presets)


@pytest.mark.parametrize("preset", by_style(Style.MEMPHIS), ids=lambda p: p.name)
def test_memphis_is_half_time_with_a_sparse_kick_and_a_syncopated_cowbell(preset: Preset) -> None:
    pattern = preset.pattern
    loud = without_ghosts(pattern)
    for bar in range(pattern.bars):
        backbeat = beats_in_bar(loud, bar, SNARE, CLAP, Instrument.RIM)
        assert 2 in backbeat
        assert not {1, 3} & backbeat  # half time: only ghosts on 2 and 4
        assert len(beats_in_bar(pattern, bar, KICK)) <= 3
    assert any(position.denominator == 4 for position in positions(pattern, COWBELL))


def test_memphis_has_running_16th_hats_and_a_snare_roll() -> None:
    presets = by_style(Style.MEMPHIS)

    assert any(len(p.pattern.hits(HAT)) == 16 * p.pattern.bars for p in presets)
    assert any(ends_in_a_snare_roll(p, 6) for p in presets)


@pytest.mark.parametrize("preset", by_style(Style.BOUNCE), ids=lambda p: p.name)
def test_bounce_drives_a_busy_kick_under_a_backbeat_on_2_and_4(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        kicks = beats_in_bar(pattern, bar, KICK)
        assert {1, 3} <= beats_in_bar(pattern, bar, SNARE, CLAP)
        assert 2 not in beats_in_bar(pattern, bar, SNARE)  # never the half-time snare on 3
        assert 0 in kicks
        assert len(kicks) >= 4
        assert any(kick.denominator > 1 for kick in kicks)


def test_bounce_has_eighth_note_claps_a_cowbell_loop_and_a_snare_roll() -> None:
    presets = by_style(Style.BOUNCE)
    eighths = {F(k, 2) for k in range(8)}

    assert any(
        all(beats_in_bar(p.pattern, bar, CLAP) == eighths for bar in range(p.pattern.bars))
        for p in presets
    )
    assert any(p.pattern.hits(COWBELL) for p in presets)
    assert any(ends_in_a_snare_roll(p, 4) for p in presets)


@pytest.mark.parametrize("preset", by_style(Style.ELECTRO), ids=lambda p: p.name)
def test_electro_syncopates_its_kick_around_a_backbeat_on_2_and_4(preset: Preset) -> None:
    pattern = preset.pattern
    for bar in range(pattern.bars):
        kicks = beats_in_bar(pattern, bar, KICK)
        assert 0 in kicks
        assert any(kick.denominator > 1 for kick in kicks)
        assert beats_in_bar(pattern, bar, SNARE, CLAP) == {1, 3}
    # an 808 has two levels, normal and accent, and no ghost notes
    assert all(hit.velocity > GHOST for _, hits in pattern.tracks for hit in hits)


def test_electro_has_an_808_cowbell_and_a_tom_run() -> None:
    presets = by_style(Style.ELECTRO)

    assert any(p.pattern.hits(COWBELL) for p in presets)
    assert any(p.pattern.hits(Instrument.LOW_TOM) for p in presets)


FIVE_KICKS = {F(0), F(1), F(2), F(11, 4), F(7, 2)}
"""Jersey club's kicks: beats 1, 2 and 3, the a of 3 and the and of 4."""


@pytest.mark.parametrize("preset", by_style(Style.JERSEY_CLUB), ids=lambda p: p.name)
def test_jersey_club_has_its_five_kicks_in_every_bar(preset: Preset) -> None:
    loud = without_ghosts(preset.pattern)
    for bar in range(loud.bars):
        assert beats_in_bar(loud, bar, KICK) == FIVE_KICKS


# Looking presets up


def test_get_preset_by_name() -> None:
    assert get_preset("trap-sparse-kick").style is Style.TRAP
    assert get_preset(" Drill-Open-Hat ").name == "drill-open-hat"
    message = r"unknown preset 'trap'; choose one of: boom-bap-classic, "
    with pytest.raises(ValueError, match=message):
        get_preset("trap")


def test_presets_for_a_style() -> None:
    assert presets_for() == PRESETS
    assert presets_for(Style.DRILL) == tuple(by_style(Style.DRILL))
    assert presets_for("Boom Bap") == tuple(by_style(Style.BOOM_BAP))
    assert presets_for("lo-fi") == tuple(by_style(Style.LOFI))


@pytest.mark.parametrize("style", list(Style))
def test_a_seed_picks_each_of_a_styles_presets_in_turn(style: Style) -> None:
    choices = presets_for(style)
    picked = [pick_preset(style, seed) for seed in range(2 * len(choices))]

    assert picked == [*choices, *choices]
    assert pick_preset(style, 10_000 * len(choices) + 1) == choices[1]


@pytest.mark.parametrize(
    ("style", "seed", "message"),
    [("trap", 1, "style must be a Style"), (Style.TRAP, "1", "seed must be an int"),
     (Style.TRAP, True, "seed must be an int")],
)  # fmt: skip
def test_pick_preset_refuses_bad_arguments(style: object, seed: object, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        pick_preset(style, seed)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize("name", ["boom bap", "BOOM-BAP", "boombap", "boom_bap"])
def test_style_names_are_forgiving(name: str) -> None:
    assert Style.named(name) is Style.BOOM_BAP


def test_unknown_styles_list_the_choices() -> None:
    message = (
        r"unknown style 'jazz'; choose one of: boom-bap, trap, drill, lofi, west-coast, "
        r"crunk, memphis, bounce, electro, jersey-club$"
    )
    with pytest.raises(ValueError, match=message):
        Style.named("jazz")


# Checks a new preset has to pass


@pytest.mark.parametrize(
    ("name", "tempo", "notation", "message"),
    [
        ("Trap Thing", (130, 160), "kick x...|....|....|....", "lowercase words joined by -"),
        ("trap-x", (160, 130), "kick x...|....|....|....", r"tempo range \(160, 130\) must run"),
        ("trap-x", (0, 130), "kick x...|....|....|....", "must run low to high"),
        ("trap-x", (130, 160), "kick x..", "trap-x: row 'kick' has 3 steps"),
    ],
)
def test_bad_presets_are_refused(
    name: str, tempo: tuple[int, int], notation: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        Preset(name, Style.TRAP, "test", tempo, True, notation)
