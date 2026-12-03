from math import copysign, hypot, isclose, isfinite

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.cemetery.valuation import Anchor, value_plot


def test_values_plot_with_ordered_anchor_breakdown() -> None:
    result = value_plot(
        (0, 0), 100, [Anchor((0, 0), 50, 1), Anchor((3, 4), 20, 5)]
    )

    assert result.base_price == 100
    assert result.total == pytest.approx(157.3575888234)
    assert [item.distance for item in result.contributions] == [0, 5]
    assert [item.contribution for item in result.contributions] == pytest.approx(
        [50, 7.3575888234]
    )


def test_empty_and_zero_weight_anchors() -> None:
    assert value_plot((0, 0), 0, []).total == 0
    assert value_plot((0, 0), 10, []).contributions == []
    result = value_plot((0, 0), 10, [Anchor((3, 4), 0, 1)])
    assert result.total == 10
    assert result.contributions[0].contribution == 0


@pytest.mark.parametrize(
    ("plot", "base_price", "anchors"),
    [
        ((0, 0), -1, []),
        ((0, 0), float("inf"), []),
        ((float("nan"), 0), 1, []),
        ((0, float("-inf")), 1, []),
        ((0, 0), 1, [Anchor((float("nan"), 0), 1, 1)]),
        ((0, 0), 1, [Anchor((0, float("inf")), 1, 1)]),
        ((0, 0), 1, [Anchor((0, 0), -1, 1)]),
        ((0, 0), 1, [Anchor((0, 0), float("nan"), 1)]),
        ((0, 0), 1, [Anchor((0, 0), 1, 0)]),
        ((0, 0), 1, [Anchor((0, 0), 1, -1)]),
        ((0, 0), 1, [Anchor((0, 0), 1, float("inf"))]),
        ((1e308, 0), 1, [Anchor((-1e308, 0), 1, 1)]),
        ((0, 0), 1e308, [Anchor((0, 0), 1e308, 1)]),
    ],
)
def test_rejects_invalid_inputs_and_nonfinite_results(
    plot: tuple[float, float], base_price: float, anchors: list[Anchor]
) -> None:
    with pytest.raises(ValueError):
        value_plot(plot, base_price, anchors)


_coords = st.floats(-1e3, 1e3, allow_nan=False, allow_infinity=False)
_plots = st.tuples(_coords, _coords)
_nonneg_floats = st.floats(0, 1e6, allow_nan=False, allow_infinity=False)
_pos_decays = st.floats(1e-2, 1e6, allow_nan=False, allow_infinity=False)
_anchors = st.builds(Anchor, position=_plots, weight=_nonneg_floats, decay=_pos_decays)
_invalid_floats = st.one_of(
    st.just(float("nan")),
    st.just(float("inf")),
    st.just(float("-inf")),
)


@settings(max_examples=200)
@given(plot=_plots, base_price=_nonneg_floats, anchors=st.lists(_anchors, max_size=20))
def test_property_bounds_and_structure(
    plot: tuple[float, float], base_price: float, anchors: list[Anchor]
) -> None:
    result = value_plot(plot, base_price, anchors)

    assert result.base_price == base_price
    assert len(result.contributions) == len(anchors)
    for anchor, item in zip(anchors, result.contributions, strict=True):
        assert isfinite(item.distance) and item.distance >= 0
        assert isfinite(item.contribution) and 0 <= item.contribution <= anchor.weight

    max_total = base_price + sum(anchor.weight for anchor in anchors)
    assert isfinite(result.total)
    assert result.total >= base_price
    assert result.total <= max_total or isclose(
        result.total, max_total, rel_tol=1e-12, abs_tol=0.0
    )


@settings(max_examples=200)
@given(
    plot=_plots,
    shift=_plots,
    base_price=_nonneg_floats,
    anchors=st.lists(_anchors, max_size=20),
)
def test_property_translation_invariance(
    plot: tuple[float, float],
    shift: tuple[float, float],
    base_price: float,
    anchors: list[Anchor],
) -> None:
    dx, dy = shift
    shifted_plot = (plot[0] + dx, plot[1] + dy)
    shifted_anchors = [
        Anchor((a.position[0] + dx, a.position[1] + dy), a.weight, a.decay)
        for a in anchors
    ]

    original = value_plot(plot, base_price, anchors)
    shifted = value_plot(shifted_plot, base_price, shifted_anchors)

    assert shifted.total == pytest.approx(original.total, rel=1e-6, abs=1e-9)
    assert [c.distance for c in shifted.contributions] == pytest.approx(
        [c.distance for c in original.contributions], rel=1e-6, abs=1e-9
    )


@settings(max_examples=200)
@given(plot=_plots, base_price=_nonneg_floats, anchors=st.lists(_anchors, max_size=20))
def test_property_rotation_and_reflection_invariance(
    plot: tuple[float, float], base_price: float, anchors: list[Anchor]
) -> None:
    original = value_plot(plot, base_price, anchors)

    rotated = value_plot(
        (-plot[1], plot[0]),
        base_price,
        [Anchor((-a.position[1], a.position[0]), a.weight, a.decay) for a in anchors],
    )
    reflected = value_plot(
        (plot[1], plot[0]),
        base_price,
        [Anchor((a.position[1], a.position[0]), a.weight, a.decay) for a in anchors],
    )

    assert rotated.total == pytest.approx(original.total)
    assert reflected.total == pytest.approx(original.total)


@settings(max_examples=200)
@given(
    plot=_plots,
    base_price=_nonneg_floats,
    pos=_plots,
    w1=_nonneg_floats,
    w2=_nonneg_floats,
    decay=_pos_decays,
    rest=st.lists(_anchors, max_size=10),
)
def test_property_monotonic_in_weight(
    plot: tuple[float, float],
    base_price: float,
    pos: tuple[float, float],
    w1: float,
    w2: float,
    decay: float,
    rest: list[Anchor],
) -> None:
    low_w, high_w = sorted((w1, w2))
    low = value_plot(plot, base_price, [Anchor(pos, low_w, decay), *rest])
    high = value_plot(plot, base_price, [Anchor(pos, high_w, decay), *rest])

    assert high.contributions[0].contribution >= low.contributions[0].contribution
    assert high.total >= low.total


@settings(max_examples=200)
@given(
    plot=_plots,
    base_price=_nonneg_floats,
    pos=_plots,
    weight=_nonneg_floats,
    d1=_pos_decays,
    d2=_pos_decays,
    rest=st.lists(_anchors, max_size=10),
)
def test_property_monotonic_in_decay(
    plot: tuple[float, float],
    base_price: float,
    pos: tuple[float, float],
    weight: float,
    d1: float,
    d2: float,
    rest: list[Anchor],
) -> None:
    low_d, high_d = sorted((d1, d2))
    low = value_plot(plot, base_price, [Anchor(pos, weight, low_d), *rest])
    high = value_plot(plot, base_price, [Anchor(pos, weight, high_d), *rest])

    assert high.contributions[0].contribution >= low.contributions[0].contribution
    assert high.total >= low.total


@settings(max_examples=200)
@given(p1=_plots, p2=_plots, base_price=_nonneg_floats, anchor=_anchors)
def test_property_monotonic_in_distance(
    p1: tuple[float, float],
    p2: tuple[float, float],
    base_price: float,
    anchor: Anchor,
) -> None:
    d1 = hypot(p1[0] - anchor.position[0], p1[1] - anchor.position[1])
    d2 = hypot(p2[0] - anchor.position[0], p2[1] - anchor.position[1])
    near_plot, far_plot = (p1, p2) if d1 <= d2 else (p2, p1)

    near = value_plot(near_plot, base_price, [anchor])
    far = value_plot(far_plot, base_price, [anchor])

    assert far.total <= near.total


@settings(max_examples=200)
@given(
    bad_plot=st.one_of(
        st.tuples(_invalid_floats, _coords),
        st.tuples(_coords, _invalid_floats),
    ),
    base_price=_nonneg_floats,
    anchors=st.lists(_anchors, max_size=5),
)
def test_property_rejects_nonfinite_plot(
    bad_plot: tuple[float, float], base_price: float, anchors: list[Anchor]
) -> None:
    with pytest.raises(ValueError):
        value_plot(bad_plot, base_price, anchors)


@settings(max_examples=200)
@given(
    plot=_plots,
    bad_base_price=st.one_of(
        _invalid_floats,
        st.floats(max_value=0, exclude_max=True, allow_nan=False),
    ),
    anchors=st.lists(_anchors, max_size=5),
)
def test_property_rejects_invalid_base_price(
    plot: tuple[float, float], bad_base_price: float, anchors: list[Anchor]
) -> None:
    with pytest.raises(ValueError):
        value_plot(plot, bad_base_price, anchors)


@settings(max_examples=200)
@given(
    plot=_plots,
    base_price=_nonneg_floats,
    bad_anchor=st.one_of(
        st.builds(
            Anchor,
            position=st.tuples(_invalid_floats, _coords),
            weight=_nonneg_floats,
            decay=_pos_decays,
        ),
        st.builds(
            Anchor,
            position=st.tuples(_coords, _invalid_floats),
            weight=_nonneg_floats,
            decay=_pos_decays,
        ),
        st.builds(
            Anchor,
            position=_plots,
            weight=st.one_of(
                _invalid_floats,
                st.floats(max_value=0, exclude_max=True, allow_nan=False),
            ),
            decay=_pos_decays,
        ),
        st.builds(
            Anchor,
            position=_plots,
            weight=_nonneg_floats,
            decay=st.one_of(
                _invalid_floats,
                st.floats(max_value=0, allow_nan=False),
            ),
        ),
    ),
)
def test_property_rejects_invalid_anchor(
    plot: tuple[float, float], base_price: float, bad_anchor: Anchor
) -> None:
    with pytest.raises(ValueError):
        value_plot(plot, base_price, [bad_anchor])
@settings(max_examples=200)
@given(
    plot=_plots,
    base_price=_nonneg_floats,
    pos=_plots,
    weight=_nonneg_floats,
    decay=st.floats(min_value=0, exclude_min=True, max_value=1e-6, allow_nan=False, allow_infinity=False),
)
def test_property_subnormal_and_tiny_decay_underflows_safely(
    plot: tuple[float, float],
    base_price: float,
    pos: tuple[float, float],
    weight: float,
    decay: float,
) -> None:
    result = value_plot(plot, base_price, [Anchor(pos, weight, decay)])

    assert isfinite(result.total)
    assert base_price <= result.total <= base_price + weight
    assert 0 <= result.contributions[0].contribution <= weight


def test_normalizes_negative_zero_to_positive_zero() -> None:
    result = value_plot((-0.0, -0.0), -0.0, [Anchor((-0.0, -0.0), -0.0, 1.0)])

    assert result.base_price == 0.0 and copysign(1.0, result.base_price) == 1.0
    assert result.total == 0.0 and copysign(1.0, result.total) == 1.0
    assert copysign(1.0, result.contributions[0].distance) == 1.0
    assert copysign(1.0, result.contributions[0].contribution) == 1.0
