from dataclasses import dataclass
from math import exp, hypot, isfinite


@dataclass(frozen=True)
class Anchor:
    position: tuple[float, float]
    weight: float
    decay: float


@dataclass(frozen=True)
class Contribution:
    distance: float
    contribution: float


@dataclass(frozen=True)
class Valuation:
    base_price: float
    total: float
    contributions: list[Contribution]


def value_plot(
    plot: tuple[float, float], base_price: float, anchors: list[Anchor]
) -> Valuation:
    if not all(isfinite(value) for value in (*plot, base_price)) or base_price < 0:
        raise ValueError("Plot coordinates and non-negative base price must be finite")
    base_price += 0.0

    contributions: list[Contribution] = []
    for anchor in anchors:
        if not all(isfinite(value) for value in (*anchor.position, anchor.weight, anchor.decay)):
            raise ValueError("Anchor values must be finite")
        if anchor.weight < 0 or anchor.decay <= 0:
            raise ValueError("Anchor weight must be non-negative and decay positive")
        distance = hypot(plot[0] - anchor.position[0], plot[1] - anchor.position[1])
        if not isfinite(distance):
            raise ValueError("Calculated distance must be finite")
        weight = anchor.weight + 0.0
        contributions.append(
            Contribution(distance, weight * exp(-distance / anchor.decay))
        )

    total = base_price + sum(c.contribution for c in contributions)
    if not isfinite(total):
        raise ValueError("Calculated total must be finite")
    return Valuation(base_price, total, contributions)
