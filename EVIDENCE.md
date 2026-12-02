# Development evidence

## Verification

### Restaurant additions verification (2026-12-02)

- The sample list contains 206 restaurants and 1,800 dishes: six new
  distinct restaurants with IDs r201–r206 and 16 priced menu items.
- New names and menu text remain English; every new restaurant has a source
  comment, and no menu item or price is added without a source listing it.
- Italian cuisine is accepted by validation and receives the default `Italian`
  label; existing categories remain unchanged.
- Final `uv run --with pytest pytest -q` — 101 passed.
- `git diff --check` — passed.
- An initial test run exposed that empty-menu sample entries violate the
  existing sample-data contract and that picker tests assumed 200 entries.
  Those menu-less candidates were excluded, and picker expectations now scale
  with the dataset size; the final suite passes.
- Correction/Behavior Check: The Bitter Coffee Sweet Milk salad’s cited 35-baht price is from a 2016 review, so it may not reflect today’s price.

Price-range acceptance criteria: blank bounds mean unrestricted prices;
one-sided bounds and inclusive per-dish comparisons work with other filters.
Invalid bounds return an inline error and prevent filtered spin. Reset clears
both bounds.

Price-range verification: `uv run --with pytest pytest -q` — 100 passed.
Chromium interaction checks passed for live updates, equal/reversed-bound
errors, Spin disabled/re-enabled, selection, Reset, and field layout at 390px.
No browser JavaScript errors occurred in the completed interaction check.

### Data and Python logic

- Sample data contains 206 restaurants and 1,800 English-named dishes.
- The 15 supported categories match `app/constants.py`.
- Five focused filter tests cover empty filters, inclusive price, cuisine,
  category, combined same-dish matching and no-match behaviour.
- Web controls call the existing Python filter/pick logic;
  JavaScript contains no filter or pick implementation.
- API matching, selection, payload normalization and response construction are
  covered as pure Python use cases in `app/logic/web.py`.

### Picker and interface

- The price inputs accept optional non-negative bounds; when both are set,
  the maximum must exceed the minimum.
- Cuisine and category controls support multiple selections.
- Filtered spin, surprise and no-match paths returned expected results.
- Browser interface loaded successfully.
- Main surfaces are white and the slider is gray; pastel colours remain small
  accents.
- Spin uses pastel pink and Surprise uses pastel yellow; button contrast is at
  least 6.14:1.
- Browser scrolling and interaction passed; localhost returned HTTP 200.
- Text contrast is at least 6.39:1 and gray-slider contrast is 4.74:1.

## Commands and results

- 2026-12-02 — Versioned CSS/JavaScript URLs to bypass stale browser assets.
  Existing pytest suite: 100 passed; JavaScript syntax and diff checks passed.
  Chromium check with bounds 10–100: 195 matching restaurants, no page errors,
  no price badge, and numeric input appearance is textfield. Used installed
  Chromium 1223 explicitly because Playwright's default browser was absent.

- 2026-12-02 — Removed number-input arrows and the price summary badge.
  `uv run --with pytest pytest -q` — 100 passed.

- `uv run --with pytest pytest -q` — 69 passed.
- `git diff --check` — passed.
- `python -m app.web` — served the app at `http://localhost:5173`.
- HTTP smoke check — page, matches, filtered spin and surprise returned 200.

## Corrections

- The tkinter desktop interface and entry point were removed when the project
  scope changed to web-only. Shared display helpers now live in
  `app/presentation.py`.
- Web use cases were separated from the HTTP adapter so application behaviour
  remains testable Python rather than browser JavaScript.
- Duplicate JavaScript filter/pick logic and its test file were removed.
- Low-contrast colour pairs were adjusted and rechecked.
- Tests needed to be revisited due to a change in sample data size.
- Changed one rule in `README.md` as we now accept price of 0 (and above) as a valid one. Only negative value is invalid.

## Member contributions

- Krittithee Kanjanapinchote — pending.
- Siriphanaphon Sirikun — pending.
- Napat Oonsamatham — pending.

## AI use

- Tools: Codex, UI design guidance, pytest and GitHub Copilot.
- Use: presentation implementation, accessibility review and filter-test
  planning/implementation.

## Final status

Web frontend verification passed. User feedback is pending.
