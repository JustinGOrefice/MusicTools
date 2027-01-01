import re
from decimal import Decimal
from fractions import Fraction

import pytest

from musictools.checks import check_int, check_share, check_within


def test_an_int_is_handed_back() -> None:
    assert check_int(-3, "seed") == -3
    assert check_within(1, "velocity", 1, 127) == 1
    assert check_within(127, "velocity", 1, 127) == 127
    assert check_within(10_000, "bars", 1) == 10_000


@pytest.mark.parametrize("value", [True, 1.0, "1", None, Fraction(1)])
def test_anything_but_an_int_is_refused(value: object) -> None:
    message = f"^{re.escape(f'bars must be an int, not {value!r}')}$"
    with pytest.raises(TypeError, match=message):
        check_int(value, "bars")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=message):
        check_within(value, "bars", 1)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [0, 128])
def test_an_int_outside_its_range_is_refused(value: int) -> None:
    with pytest.raises(ValueError, match=rf"^velocity must be from 1 to 127, not {value}$"):
        check_within(value, "velocity", 1, 127)


def test_a_range_can_have_no_top() -> None:
    with pytest.raises(ValueError, match=r"^bars must be at least 1, not 0$"):
        check_within(0, "bars", 1)


@pytest.mark.parametrize("value", [0, 0.25, Fraction(1, 3), 1])
def test_a_share_runs_from_0_to_1(value: float) -> None:
    check_share(value, "hold")


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf")])
def test_a_share_outside_0_to_1_is_refused(value: float) -> None:
    with pytest.raises(ValueError, match=rf"^hold must be from 0 to 1, not {value}$"):
        check_share(value, "hold")


def test_a_share_can_rule_out_0() -> None:
    with pytest.raises(ValueError, match=r"^density must be more than 0 and at most 1, not 0$"):
        check_share(0, "density", zero=False)


@pytest.mark.parametrize("value", [True, "0.5", None, Decimal("0.5")])
def test_a_share_that_is_not_a_number_is_refused(value: object) -> None:
    with pytest.raises(TypeError, match=r"^hold must be a number from 0 to 1, not "):
        check_share(value, "hold")  # type: ignore[arg-type]
