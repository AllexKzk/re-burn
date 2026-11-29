# Core Module: Cemetery Plot Valuation

## Goal and scope

Calculate a plot's indicative price from its position and the influence of nearby anchor plots. Return the contribution of each anchor so the result can be explained. This homework delivers a deterministic backend calculation, not an API, database, or frontend.

## Contract

The cemetery module exposes a pure valuation function with these inputs:

- `plot`: an `(x, z)` pair of finite numbers in the local cemetery grid.
- `base_price`: a finite, non-negative number in a caller-selected price unit.
- `anchors`: an ordered list of anchors. Each has an `(x, z)` pair of finite numbers, a finite non-negative `weight` in the same price unit as `base_price`, and a finite positive `decay` in grid-distance units.

For each anchor, calculate the Euclidean distance in the local grid and its contribution:

```text
distance = sqrt((plot.x - anchor.x)^2 + (plot.z - anchor.z)^2)
contribution = weight * exp(-distance / decay)
total = base_price + sum(contribution for each anchor)
```

Return `base_price`, `total`, and an ordered list of contributions, each containing `distance` and `contribution`. The list corresponds one-to-one to the input anchors, in the same order. An empty anchor list returns the base price and an empty breakdown. An anchor at the plot position contributes its full weight; a zero-weight anchor contributes zero.

Calculations use floating-point numbers without currency rounding. Callers must use consistent price and distance units; currency, taxes, and final transaction pricing are outside this module. Reject invalid inputs with `ValueError`, including non-finite numbers, negative prices or weights, and zero or negative decay. Reject calculations whose distance or total is not finite with `ValueError` rather than returning infinity or NaN. Numeric comparisons in tests use an appropriate floating-point tolerance.

## Constraints

- Place the implementation in the backend cemetery domain and use Python's standard library; add no dependencies.
- Keep the calculation independent of HTTP, persistence, network access, frontend rendering, and other domain modules.
- Do not add fixed anchor data or invent business pricing policy; the caller supplies all parameters.
- Follow the repository's Python typing, lint, and test conventions. Do not modify unrelated code.

## Implementation steps

1. Add tests for the contract and expected calculation, including the boundary and invalid-input cases below.
2. Implement the typed cemetery valuation function and validate its inputs and finite results.
3. Run `make check`, inspect the diff, and update the required context artifacts for the new module.
4. Prepare the homework PR with the test results and request the mentor's review when submitting.

## Acceptance cases

- With `base_price = 100`, plot `(0, 0)`, and anchors at `(0, 0)` with weight `50`, decay `1`, and `(3, 4)` with weight `20`, decay `5`, the distances are `0` and `5`; contributions are `50` and approximately `7.35759`; total is approximately `157.35759`.
- With no anchors, the total equals the base price and the breakdown is empty. A zero-weight anchor contributes zero.
- Reject a negative base price or weight, non-positive decay, or a non-finite input. Reject a calculation if its distance or total is non-finite.
- All existing checks and the new valuation tests pass through `make check`.
