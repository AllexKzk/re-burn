import pytest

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
