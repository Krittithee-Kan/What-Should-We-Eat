# Implementation plan

## First workflow
A user adds a few restaurants, closes and reopens the app, chooses filters (price and food type), presses Choose, and sees one restaurant that matches all the filters — or a clear "no match" message.

## Steps
1. Project setup: folders, `requirements.txt`, pytest working. Check: `pytest` runs. (Krittithee)
2. Sample list in `app/sample/restaurants.py`, including noodles 50, noodles 60, rice 45. (Krittithee)
3. `filter_restaurants` + tests for the strict price rule, no match, one match and combined filters. Check: `pytest tests/test_filter.py`. (Krittithee, Third member (test))
4. `pick_restaurant` + tests using fixed random numbers and an empty list. Check: `pytest tests/test_pick.py`. (Krittithee, Third member (test))
5. `validate_restaurant` + tests for good and rejected input. Check: `pytest tests/test_validate.py`. (Third member)
6. Storage: load/save/add/update/delete with a JSON file + tests for reopen, rejected input and damaged files. Check: `pytest tests/test_storage.py`. (Third member)
7. Basic screens calling these functions, result shown as text. Check: manual walkthrough in EVIDENCE.md. (Frontend member)
8. Animation that lands on the picked restaurant; user feedback session; fixes. (Frontend member, reviewed by Krittithee)

## Plan review
- 2026-12-02 — Add six individually named, source-backed Salaya-area
  restaurants with sequential IDs r201–r206. Exclude generic campus food
  facilities and candidates without a verified menu because the sample-data
  contract requires at least one dish. Support Italian cuisine, update
  sample-data expectations and documentation, and verify with pytest.
- Price range: replace the slider with optional minimum/maximum numeric inputs.
  Validate in Python, update matches on input, require max > min when both
  are present, and disable filtered spin until validation succeeds.
- 2026-12-01 — Scope changed to web-only. Remove the tkinter desktop entry
  point and desktop UI modules, keep the Python web adapter and shared
  application logic, and move presentation helpers out of the desktop UI
  package. Verify with the full pytest suite and HTTP smoke checks.
- 2026-11-26 — Confirmed Step 7 as the current scope. The frontend will use
  Python's built-in `tkinter`, call the existing filter and pick functions, and
  leave all behaviour rules and logic modules unchanged. The first screen will
  support choosing price, cuisine and category filters, browsing the matching
  restaurants, and showing a randomly picked restaurant with its matching
  dishes.

## Progress and revisions
- 2026-12-01 — Web-only revision complete: removed the tkinter desktop entry
  point and modules, moved shared presentation helpers to
  `app/presentation.py`, and verified the web server and test suite.
- 2026-12-01 — Refactored web use cases into `app/logic/web.py`; the HTTP
  adapter now only coordinates requests and persistence, while browser
  JavaScript is limited to DOM updates, API calls and animation.
- 2026-11-26 — Picker UI complete: added the price slider, multi-select filters,
  filtered/surprise actions and dish-wheel animation without changing logic.
- 2026-11-26 — Web runtime complete: the Python adapter calls the existing
  filter/pick functions; JavaScript handles only DOM updates and animation.
- 2026-11-26 — Visual revision complete: finalized white primary surfaces, a
  gray slider, pink/yellow action buttons and native scrolling.
- 2026-11-26 — Tests revision due to a new better sample data. Changed one rule about the invalid price of 0 in `README.md` as we now accept price of 0 as a valid one.
- 2026-11-26 — 4 tests are created, checked, polished, re-checked, and confirmed: `test_filter.py`, `test_pick.py`, `test_validate.py`, and `test_storage.py`. (`test_sample_restaurants.py` and `EVIDENCE.md` have been updated for the new sample data and tests).
