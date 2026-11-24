# UX-09 — Actual isolated Chromium accessibility reproduction

**Run:** 2026-11-24, Chromium 144.0.7559.96, Linux x86_64, headless Playwright + CDP Accessibility.getPartialAXTree.

**Source:** pinned application revision `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. Twelve fixed-ID source markup excerpts from accounting.js (inventory and payroll) plus two synthetic expansions of dynamic bank and Excel mapping templates. Synthetic option values and dates substituted. No actual accounting operation, full application JS/CSS, backend, Windows installation, Edge, Android native UI, or assistive technology was exercised.

| Variant | Cases | Exact accessible name + DOM label association | Clicking label focuses target |
|---|---:|---:|---:|
| Pinned excerpts | 14 | 0/14 PASS | 0/14 PASS |
| Isolated explicit for/id association control | 14 | 14/14 PASS | 14/14 PASS |

Of 14 baseline examples, 12 computed names were empty and 2 contained placeholders ("e.g. Cement", "bags") rather than intended visible labels. All 14 baseline label clicks failed to focus their respective control. The isolated corrected comparison passed both checks for all 14.

**Files:** [runner](test_labels.py) (replay version of executed harness, output path made relative); [per-case observed results](results.csv) transcribed from the actual console JSON. Original JSON SHA-256 from executed run: `b8720c0bd4c958844acd8c80484ac0bb02d5a698899d824040d928cf22260719`. This checksum identifies the original local JSON, not the CSV transcription.

Run with Python Playwright and Chromium available at /usr/bin/chromium:
```sh
python test_labels.py
```

**Disposition:** UX-09 is browser-reproduced in isolated pinned-source markup (not yet reproduced in installed full application). The associated-label comparison demonstrates a possible semantic correction; no production code is changed or authorized. A full-app accessibility-tree regression plus screen-reader test remains outstanding. No formal master or Codex nano-task acceptance is automatically implied. Native Android, Edge and novice benchmark remain unrun. 
