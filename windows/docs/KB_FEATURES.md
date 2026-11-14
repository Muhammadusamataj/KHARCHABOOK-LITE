# KB-01 through KB-10 — development notes

Windows candidate 2.6.4. This is not a release certification record; see HANDOFF.txt for test and signing status.

- KB-10: register exact-amount search uses the existing shared semantics in `static/app.js` and `store.py`. The register shows active date filters and can clear them without clearing search. `tests/test_amount_search.cjs` checks numeric and text matching; `tests/e2e_kb_features.cjs` exercises the UI against disposable data.
- KB-01/02: full expense form and contractor agreement form support a fixed whole-rupee or percentage discount. `store.clean_discount` verifies gross, discount and posted net; only net is a ledger entry. Quotes are not payments. Metadata is in `app_meta` under `expense_discount:<expense-id>`, with before/after in existing history. Editing net via an older client without updating discount is rejected. `tests/test_kb_discounts.py` and `tests/test_kb_discount_math.cjs` use isolated data.
- KB-03–08: `kb_schedule.py` stores `plot_schedule:<ledger-id>` with milestones and diary entries, validated dates including month-only and unknown-year targets, revisions, and references to existing project documents. Site photos use the existing immutable attachment store. `static/construction_schedule.js` supplies the Plot UI. `tests/test_kb_schedule.py` covers isolated data, correction history, photos and restore.
- KB-09: `kb_schedule.timeline_pdf` adds a chronology to the existing handover PDF. Photos are selected with supporting documents, preserving their original bytes. No financial rows or vouchers are created by the schedule.

Run Python tests from the Windows source root using `python -m unittest discover -s tests -v`. Run JavaScript checks with Node. The browser regression takes a disposable local server base URL and an image path; set `KB_PLAYWRIGHT` to the local Playwright package if required. Never run mutation tests against a live data root.
