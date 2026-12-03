# Cemetery Grid: Plot Valuation

## Goal

Let a user change a cemetery plot's price and see how the change affects the prices of nearby plots in a 2D grid.

## Scope

- A Vue frontend displays a 5 × 5 grid, shows each plot's dollar price, and lets the user select a plot and enter a new price. The appearance follows `docs/assets/plot-valuation-grid.png`.
- A FastAPI backend reads the grid and accepts a POST containing the selected plot's `x`, `y`, and new price. It recalculates the grid using the existing cemetery valuation module, persists the update, and returns the updated grid.
- PostgreSQL stores a cemetery (the grid) and its plots (cells). A fresh grid contains 25 plots, each initially priced at $1. Stored state survives application restarts. Existing plots outside this grid remain stored but are excluded from the grid and its calculations.
- This feature is limited to the 2D grid and its valuation. Other cemetery features and the personas and wills domains are out of scope.

## Behavior and constraints

- The user can select any cell and submit a price. On success, the frontend renders the complete grid returned by the backend, including changed neighboring prices.
- The frontend obtains the current grid on load. It communicates loading and errors, and does not present an unsuccessful update as saved.
- `GET /cemetery` returns `{ "plots": [{ "x": 0, "y": 0, "price": 1 }, ...] }` in row-major order. `POST /cemetery/plots` accepts `{ "x": 0, "y": 0, "price": 10 }` and returns the same grid shape. Validation or calculation failures return 422; storage failures return 503.
- The backend validates coordinates and price at the API boundary. An invalid request does not change the grid. A failed calculation or persistence operation does not leave a partially updated grid.
- Coordinates are integer `x` and `y` values from 0 through 4. A submitted price must be a finite dollar amount of at least $1; a plot can be reduced to $1, but not below it.
- Each submitted price creates an anchor at that cell with `weight = submitted price - 1` and `decay = 1` grid unit. A later submission to the same cell replaces its previous anchor; anchors from other cells remain. All anchors contribute to every cell's price using a $1 base. Thus, when other anchors exist, the displayed calculated price at the edited cell can differ from the submitted price. Persist the information needed to reproduce these influences after restart.
- The existing pure valuation module calculates Euclidean distance and anchor contributions:

  ```text
  distance = sqrt((plot.x - anchor.x)^2 + (plot.y - anchor.y)^2)
  contribution = weight * exp(-distance / decay)
  total = base_price + sum(contribution for each anchor)
  ```

  The module requires a non-negative base price and anchor weight, and a positive decay. Its existing `(x, z)` coordinates map to the grid's `(x, y)` coordinates. Calculations retain floating-point precision; the frontend displays dollar prices rounded to two decimal places.
- Keep valuation logic independent of HTTP and persistence. Replace obsolete feature behavior surgically, preserving unrelated changes.

## Implementation steps

1. Define and test the grid and valuation behavior, including validation and the numerical examples below.
2. Store the cemetery and its plots in PostgreSQL; expose grid reads and atomic price updates through the backend API.
3. Display the grid in Vue and connect selection and price updates to the API, including loading and error states.
4. Verify the frontend, backend and PostgreSQL integration, update context documentation, and run the required checks.

## Architectural limits

- The cemetery, personas and wills backend domains must not import each other's internal database models; cross-domain communication uses service interfaces.
- The valuation module must not depend on HTTP or persistence. This feature does not add persona, will or 3D functionality.
- Tests must not make real network requests or paid LLM calls; use local fixtures or mocks for external services.

## Acceptance criteria

- [ ] A fresh cemetery displays exactly 25 cells, each priced at $1.
- [ ] A user can select a cell, enter a price, and see the returned updated grid, including changes to neighboring cells.
- [ ] The POST accepts coordinates and price and returns the complete recalculated grid; subsequent reads and application restarts retain the saved state.
- [ ] Invalid coordinates or prices and calculation or storage failures do not result in a partial update. The frontend reports an error when an operation fails.
- [ ] Multiple anchors add their contributions; submitting a new price to an already edited cell replaces that cell's previous anchor. A $1 submission removes that cell's contribution.
- [ ] The existing valuation formula and its input constraints remain covered by tests, including the example below. Relevant frontend and backend behavior is verified without real network or paid calls.
- [ ] `make check` and required context verification pass.

## Numerical examples

- From a fresh grid, submit $10 at `(0, 0)`. Its calculated price is $10, and `(1, 0)` is approximately $4.31091 (displayed as $4.31).
- Then submit $3 at `(1, 0)`. The prices at `(0, 0)` and `(1, 0)` become approximately $10.73576 and $6.31091 respectively: both anchors contribute.
- Submit $5 at `(0, 0)` again. Its old weight 9 is replaced by 4; `(0, 0)` and `(1, 0)` become approximately $5.73576 and $4.47152 respectively.
- The original pure-module example remains valid: for base price 100, a plot at `(0, 0)`, and anchors at `(0, 0)` with weight 50 and decay 1, and `(3, 4)` with weight 20 and decay 5, the total is approximately 157.35759.

## Open questions

None.
