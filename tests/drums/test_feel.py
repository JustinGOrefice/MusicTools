import hashlib
from fractions import Fraction
from itertools import pairwise, product
from random import Random

import pytest

from musictools.drums import (
    ACCENT,
    GHOST,
    NORMAL,
    PRESETS,
    STYLE_FEELS,
    DrumPattern,
    Feel,
    Hit,
    Instrument,
    Preset,
    Style,
    apply_feel,
    dynamics,
    extend,
    fill,
    get_preset,
    nudge,
    parse_pattern,
    play_preset,
    presets_for,
    repeat,
    rolls,
    swing,
    to_clip,
)
from musictools.drums.feel import _drop_kick, _open_hat, _snare_run
from musictools.midi import midi_bytes

F = Fraction
KICK, SNARE, CLAP, RIM = Instrument.KICK, Instrument.SNARE, Instrument.CLAP, Instrument.RIM
HAT, OPEN_HAT = Instrument.CLOSED_HAT, Instrument.OPEN_HAT

GHOST_SNARE = get_preset("boom-bap-ghost-snare").pattern  # 16th hats, ghost snares
TRAP = get_preset("trap-sparse-kick").pattern  # 8th hats


def every_hit(pattern: DrumPattern) -> list[Hit]:
    return [hit for _, hits in pattern.tracks for hit in hits]


def in_bar(pattern: DrumPattern, bar: int) -> dict[Instrument, list[Hit]]:
    """The hits in one bar, by instrument, leaving out instruments silent in that bar."""
    start, end = bar * 4, bar * 4 + 4
    by_drum = {i: [h for h in hits if start <= h.position < end] for i, hits in pattern.tracks}
    return {i: hits for i, hits in by_drum.items() if hits}


# Swing


def test_swing_at_50_leaves_the_pattern_unchanged() -> None:
    for preset in PRESETS:
        assert swing(preset.pattern, 50) == preset.pattern


def test_swing_at_66_moves_offbeat_16ths_to_the_triplet() -> None:
    swung = swing(GHOST_SNARE, 66)
    hats = [h.position for h in swung.hits(HAT)]

    assert hats[:4] == [0, F(1, 3), F(1, 2), F(5, 6)]
    assert [h.velocity for h in swung.hits(HAT)] == [h.velocity for h in GHOST_SNARE.hits(HAT)]
    assert swung.hits(KICK)[0].position == 0


# Dynamics


def test_dynamics_sets_each_level() -> None:
    pattern = DrumPattern(1, {SNARE: [Hit(0, GHOST), Hit(1, NORMAL), Hit(2, ACCENT), Hit(3, 90)]})
    levelled = dynamics(pattern, Random(0), levels=(30, 80, 110))

    assert [h.velocity for h in levelled.hits(SNARE)] == [30, 80, 110, 80]
    assert dynamics(pattern, Random(0)).hits(SNARE)[:3] == pattern.hits(SNARE)[:3]


def test_dynamics_varies_within_the_spread() -> None:
    varied = dynamics(repeat(GHOST_SNARE, 4), Random(1), spread=8)
    hats = [h.velocity for h in varied.hits(HAT)]

    assert {v for v in hats if v > 75} <= set(range(92, 109))
    assert {v for v in hats if v <= 75} <= set(range(42, 59))
    assert len(set(hats)) > 4


def test_dynamics_refuses_bad_levels() -> None:
    with pytest.raises(ValueError, match="levels must be velocities from 1 to 127"):
        dynamics(TRAP, Random(0), levels=(0, 100, 127))


# Timing


def test_nudge_leaves_the_backbeat_anchors_alone() -> None:
    pattern = repeat(get_preset("trap-open-hat").pattern, 4)
    nudged = nudge(pattern, Random(4), F(1, 24))

    for drum in (KICK, SNARE, CLAP):
        before = pattern.hits(drum)
        after = nudged.hits(drum)
        assert [a for a, b in zip(after, before, strict=True) if b.position.denominator == 1] == [
            b for b in before if b.position.denominator == 1
        ]
    assert nudged.hits(HAT) != pattern.hits(HAT)


def test_nudge_stays_within_the_spread_and_keeps_order() -> None:
    pattern = rolls(repeat(GHOST_SNARE, 2), Random(0), 1.0)
    nudged = nudge(pattern, Random(5), F(1, 24))

    for (_, before), (_, after) in zip(pattern.tracks, nudged.tracks, strict=True):
        assert len(before) == len(after)
        for b, a in zip(before, after, strict=True):
            assert abs(a.position - b.position) <= F(1, 24)
        assert all(x.position < y.position for x, y in pairwise(after))
    assert all(0 <= h.position < pattern.length for h in every_hit(nudged))


@pytest.mark.parametrize("seed", range(40))
def test_nudged_hits_never_reach_an_anchor_on_the_beat(seed: int) -> None:
    pattern = DrumPattern(1, {SNARE: [Hit(F(3, 4)), Hit(1), Hit(F(5, 4))]})
    nudged = nudge(pattern, Random(seed), F(1, 2))
    before, anchor, after = nudged.hits(SNARE)

    assert anchor == Hit(1)
    assert 0 <= before.position <= F(3, 4) + F(1, 12)
    assert F(5, 4) - F(1, 12) <= after.position <= F(5, 4) + F(1, 2)


def test_nudge_without_spread_changes_nothing() -> None:
    assert nudge(GHOST_SNARE, Random(0), F(0)) == GHOST_SNARE


# Rolls


def test_rolls_at_density_0_change_nothing() -> None:
    assert rolls(TRAP, Random(0), 0) == TRAP


def test_rolls_fill_the_gap_to_the_next_hat_with_rising_velocity() -> None:
    rolled = rolls(TRAP, Random(9), 1.0)
    hats = rolled.hits(HAT)
    originals = {h.position for h in TRAP.hits(HAT)}

    assert len(hats) > len(TRAP.hits(HAT))
    assert {h.position for h in hats} >= originals
    rolls_by_start: dict[Fraction, list[Hit]] = {}
    for hat in hats:
        start = max(p for p in originals if p <= hat.position)
        rolls_by_start.setdefault(start, []).append(hat)
    for start, roll in rolls_by_start.items():
        steps = {b.position - a.position for a, b in pairwise(roll)}
        assert len(steps) == 1
        assert steps <= {F(1, 8), F(1, 6), F(1, 12)}
        assert roll[-1].position < start + F(1, 2)
        assert roll[0] in TRAP.hits(HAT)
        assert [h.velocity for h in roll[1:]] == sorted(h.velocity for h in roll[1:])


@pytest.mark.parametrize("seed", range(20))
def test_rolls_stop_short_of_an_open_hat(seed: int) -> None:
    pattern = DrumPattern(1, {HAT: [Hit(0), Hit(F(1, 2))], OPEN_HAT: [Hit(F(1, 4))]})
    rolled = rolls(pattern, Random(seed), 1.0)

    assert [h.position for h in rolled.hits(HAT) if h.position < F(1, 2)] in (
        [0, F(1, 8)],
        [0, F(1, 12), F(1, 6)],
    )
    assert rolled.hits(OPEN_HAT) == pattern.hits(OPEN_HAT)


def test_no_closed_hat_cuts_off_an_open_hat_in_a_trap_fill() -> None:
    # The fill opens the last hat of bar 4, leaving room a roll used to run into.
    trap = get_preset("trap-sixteenth-hats").pattern
    played = apply_feel(trap, STYLE_FEELS[Style.TRAP], 27, 4)
    closed = [h.position for h in played.hits(HAT)]

    assert played.hits(OPEN_HAT)
    for open_hat in played.hits(OPEN_HAT):
        assert not [p for p in closed if open_hat.position < p < open_hat.position + F(1, 4)]


def test_rolls_leave_other_drums_alone() -> None:
    rolled = rolls(TRAP, Random(9), 1.0)

    for drum in (KICK, CLAP):
        assert rolled.hits(drum) == TRAP.hits(drum)


def test_rolls_on_a_pattern_without_hats_change_nothing() -> None:
    pattern = parse_pattern("kick x...|....|....|....")
    assert rolls(pattern, Random(0), 1.0) == pattern


def test_a_hat_with_no_room_for_a_roll_is_kept() -> None:
    dense = DrumPattern(1, {HAT: [Hit(F(k, 8)) for k in range(32)]})
    assert rolls(dense, Random(0), 1.0) == dense


def test_rolls_refuse_a_bad_density() -> None:
    with pytest.raises(ValueError, match="density must be from 0 to 1"):
        rolls(TRAP, Random(0), 1.5)


# Fills


def test_snare_run_adds_the_last_three_16ths() -> None:
    tracks: dict[Instrument, list[Hit]] = {SNARE: [Hit(1), Hit(3)]}
    _snare_run(tracks, F(4))

    run = [Hit(F(29, 4), GHOST), Hit(F(15, 2)), Hit(F(31, 4), ACCENT)]
    assert tracks[SNARE] == [Hit(1), Hit(3), *run]


def test_snare_run_uses_the_rim_when_there_is_no_snare_or_clap() -> None:
    tracks: dict[Instrument, list[Hit]] = {RIM: [Hit(1), Hit(F(15, 4))]}
    _snare_run(tracks, F(0))

    assert [h.position for h in tracks[RIM]] == [1, F(15, 4), F(13, 4), F(7, 2)]


def test_drop_kick_clears_the_second_half_of_the_bar() -> None:
    tracks: dict[Instrument, list[Hit]] = {KICK: [Hit(0), Hit(F(5, 2)), Hit(4), Hit(F(13, 2))]}
    _drop_kick(tracks, F(4))

    assert tracks[KICK] == [Hit(0), Hit(F(5, 2)), Hit(4)]


def test_open_hat_opens_the_last_hat_of_the_bar() -> None:
    tracks: dict[Instrument, list[Hit]] = {HAT: [Hit(F(k, 2)) for k in range(16)]}
    _open_hat(tracks, F(0))

    assert tracks[OPEN_HAT] == [Hit(F(7, 2))]
    assert Hit(F(7, 2)) not in tracks[HAT]
    assert len(tracks[HAT]) == 15
    empty: dict[Instrument, list[Hit]] = {KICK: [Hit(0)]}
    _open_hat(empty, F(0))
    assert empty == {KICK: [Hit(0)]}


@pytest.mark.parametrize("seed", range(10))
def test_fill_changes_only_its_bar(seed: int) -> None:
    pattern = repeat(TRAP, 4)
    filled = fill(pattern, 3, Random(seed))

    for bar in range(3):
        assert in_bar(filled, bar) == in_bar(pattern, bar)
    assert in_bar(filled, 3) != in_bar(pattern, 3)


def test_fill_refuses_a_bar_outside_the_pattern() -> None:
    with pytest.raises(ValueError, match="bar must be from 0 to 3"):
        fill(repeat(TRAP, 4), 4, Random(0))


@pytest.mark.parametrize("seed", range(10))
def test_extend_fills_the_end_of_each_phrase(seed: int) -> None:
    one_bar = get_preset("boom-bap-open-hat").pattern
    extended = extend(one_bar, 8, Random(seed))
    looped = repeat(one_bar, 8)

    for bar in (0, 1, 2, 4, 5, 6):
        assert in_bar(extended, bar) == in_bar(looped, bar)
    for bar in (3, 7):
        assert in_bar(extended, bar) != in_bar(looped, bar)


def test_extend_without_fills_or_growth_just_loops() -> None:
    assert extend(TRAP, 4, Random(0), fills=False) == repeat(TRAP, 4)
    assert extend(TRAP, 2, Random(0)) == TRAP
    four_bars = repeat(TRAP, 4)
    assert extend(four_bars, 4, Random(0)) == four_bars


# The whole feel


def test_a_neutral_feel_changes_nothing() -> None:
    for preset in PRESETS:
        assert apply_feel(preset.pattern, Feel(), seed=1) == preset.pattern


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.name)
def test_same_seed_same_pattern_and_different_seeds_differ(preset: Preset) -> None:
    feel = STYLE_FEELS[preset.style]
    first = apply_feel(preset.pattern, feel, 11, 8)

    assert apply_feel(preset.pattern, feel, 11, 8) == first
    # Electro's feel draws nothing but its fills, so two seeds can agree, but not all.
    assert any(apply_feel(preset.pattern, feel, seed, 8) != first for seed in range(12, 20))


@pytest.mark.parametrize("preset", presets_for(Style.ELECTRO), ids=lambda p: p.name)
def test_electro_plays_a_preset_as_written_like_an_808(preset: Preset) -> None:
    # No swing, no nudges and no velocities but the two written: only fills change it.
    for seed in range(10):
        assert apply_feel(preset.pattern, STYLE_FEELS[Style.ELECTRO], seed) == preset.pattern


@pytest.mark.parametrize("preset", presets_for(Style.ELECTRO), ids=lambda p: p.name)
def test_electro_fills_stay_at_the_808s_two_levels(preset: Preset) -> None:
    velocities = {
        hit.velocity
        for seed in range(30)
        for bars in (4, 8)
        for _, hits in play_preset(preset, seed, bars).tracks
        for hit in hits
    }

    assert velocities == {NORMAL, ACCENT}


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.name)
@pytest.mark.parametrize("style", list(Style))
def test_feels_keep_hits_inside_the_pattern_and_velocities_valid(
    preset: Preset, style: Style
) -> None:
    for seed in range(5):
        for bars in (1, 2, 4, 8):
            played = apply_feel(preset.pattern, STYLE_FEELS[style], seed, bars)
            assert played.bars == bars
            assert all(0 <= h.position < played.length for h in every_hit(played))
            assert all(1 <= h.velocity <= 127 for h in every_hit(played))


def test_each_style_has_a_sensible_default_feel() -> None:
    boom_bap, trap = STYLE_FEELS[Style.BOOM_BAP], STYLE_FEELS[Style.TRAP]
    drill, lofi = STYLE_FEELS[Style.DRILL], STYLE_FEELS[Style.LOFI]

    assert set(STYLE_FEELS) == set(Style)
    assert boom_bap.swing > 50
    assert boom_bap.rolls == 0
    assert trap.swing == drill.swing == 50
    assert trap.rolls > 0
    assert drill.rolls > 0
    assert trap.timing_spread == drill.timing_spread == 0
    assert lofi.swing >= boom_bap.swing
    assert lofi.timing_spread > boom_bap.timing_spread
    assert all(s < b for s, b in zip(lofi.levels, boom_bap.levels, strict=True))


def test_the_styles_from_15_have_the_feels_their_grooves_need() -> None:
    boom_bap, trap, drill = (STYLE_FEELS[s] for s in (Style.BOOM_BAP, Style.TRAP, Style.DRILL))
    west_coast, crunk = STYLE_FEELS[Style.WEST_COAST], STYLE_FEELS[Style.CRUNK]
    memphis, bounce = STYLE_FEELS[Style.MEMPHIS], STYLE_FEELS[Style.BOUNCE]
    electro, jersey_club = STYLE_FEELS[Style.ELECTRO], STYLE_FEELS[Style.JERSEY_CLUB]

    assert 50 < west_coast.swing < boom_bap.swing  # laid back by its tempo more than swing
    assert west_coast.timing_spread > 0
    assert west_coast.rolls == bounce.rolls == 0  # bounce writes its rolls into the pattern
    assert crunk.swing == jersey_club.swing == 50
    assert crunk.timing_spread == memphis.timing_spread == jersey_club.timing_spread == 0
    assert 50 < memphis.swing < boom_bap.swing
    assert 0 < memphis.rolls < drill.rolls
    assert 0 < crunk.rolls < trap.rolls
    assert 50 < bounce.swing < boom_bap.swing
    # the 808 itself: straight, on the grid, at two levels, normal and accent
    assert electro == Feel(levels=(NORMAL, NORMAL, ACCENT))
    assert not jersey_club.fills


@pytest.mark.parametrize("preset", presets_for(Style.JERSEY_CLUB), ids=lambda p: p.name)
def test_jersey_club_keeps_its_five_kicks_in_every_bar_however_long(preset: Preset) -> None:
    five = {Fraction(0), Fraction(1), Fraction(2), Fraction(11, 4), Fraction(7, 2)}
    for seed in range(10):
        played = play_preset(preset, seed, 8)
        # kicks louder than a ghost, which step notation prints as o up to velocity 75
        kicks = [hit.position for hit in played.hits(Instrument.KICK) if hit.velocity > 75]
        for bar in range(8):
            assert {kick - 4 * bar for kick in kicks if 4 * bar <= kick < 4 * bar + 4} == five


@pytest.mark.parametrize("preset", PRESETS, ids=lambda preset: preset.name)
def test_play_preset_plays_it_with_its_styles_feel(preset: Preset) -> None:
    feel = STYLE_FEELS[preset.style]

    assert play_preset(preset, 3) == apply_feel(preset.pattern, feel, 3)
    assert play_preset(preset, 3, 8) == apply_feel(preset.pattern, feel, 3, 8)


def test_play_preset_takes_swing_and_rolls_in_place_of_the_styles() -> None:
    preset = get_preset("boom-bap-classic")
    feel = Feel(swing=66, levels=STYLE_FEELS[Style.BOOM_BAP].levels, velocity_spread=8,
                timing_spread=Fraction(1, 96), rolls=0.5)  # fmt: skip

    assert play_preset(preset, 4, 4, swing=66, rolls=0.5) == apply_feel(preset.pattern, feel, 4, 4)
    assert play_preset(preset, 4, 4, swing=66, rolls=0.5) != play_preset(preset, 4, 4)


PINNED = {
    Style.BOOM_BAP: "615771148081049834659c1e93fd92fa95e8797f46a19ac8a442ce7dbe58f49b",
    Style.TRAP: "96f453c18195dce1f4140ecac91bdd4ed41c76b0fd59d1c2e2060dd27293b6e9",
    Style.DRILL: "af024d54b17fb007484193ceb44dc706b24ee284f1f3ac23418b42b858810dea",
    Style.LOFI: "5d7a42b109faf7088d21b19ec699f74ab327bf2713ae72381d2b06140df4a800",
    Style.WEST_COAST: "64d2de5535f4cc15ca1f5505c3027cbf4ec373e528279c9b8a1b5642438d05ea",
    Style.CRUNK: "dd5389d97593f015b82cbcd4e4f7b33663d3962202bdb99ae25c283a30f5e08c",
    Style.MEMPHIS: "c4121962e2bc84bab18bb915fe308fed7c6708fa88f6076cd4fea032113f95a3",
    Style.BOUNCE: "b57942b8c4dc103ed9716f6aec8796df254dcbce36d84b1cb8ffd2e86f68a077",
    Style.ELECTRO: "329cf15788a41d114b0708b8fb04ed0389d69524b741c81a9198213163e2394e",
    Style.JERSEY_CLUB: "0804fbf2e481b929c9f5b428f899ad8b7ecfe5f6377d4aeb572eee3838719100",
}


@pytest.mark.parametrize("style", list(Style))
def test_a_styles_known_patterns_come_out_the_same_in_every_run(style: Style) -> None:
    # pinned from main at 5afb239, so that a change to a preset, a style's feel or the code
    # they share that moves, adds or drops a hit, or plays one louder or softer, fails.
    # Listen to such a change before updating the style's digest.
    digest = hashlib.sha256()
    for preset, bars, seed in product(presets_for(style), (4, 8), range(10)):
        digest.update(midi_bytes(to_clip(play_preset(preset, seed, bars))))

    assert digest.hexdigest() == PINNED[style]
