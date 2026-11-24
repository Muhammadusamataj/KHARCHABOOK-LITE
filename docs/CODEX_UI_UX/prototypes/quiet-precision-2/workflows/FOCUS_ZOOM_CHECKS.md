# Workflow prototype | 200% CSS zoom and keyboard focus

Fourteen provisional workflows in both themes ran in Chromium with document CSS zoom set to 2. Viewports were 1440 × 850 for desktop concepts and 780 × 850 for phone concepts. CSS zoom offers layout and focus evidence. Browser menu zoom, operating-system text scaling and native Android remain untested.

| Check | Result |
| --- | --- |
| Baseline narrow-scale keyboard/layout check | 28/28 PASS. Search and PIN inputs used Chromium's default outline in four observations. |
| Prototype focus token | Added `input:focus-visible` to the existing 3 px focus rule. |
| Final Tab sequence, reverse Tab and horizontal position | 28/28 PASS across 122 tab stops. Every tested stop had a sampled label and used the solid 3 px ring. No page overflow was observed. |

The harness sampled basic label markup and focus styling. Screen reader output, focus-ring contrast and complete browser/native zoom acceptance remain open. Existing 56-case contrast/reflow evidence is pinned to its prior HTML Git blob. Formal P03 acceptance and P04 remain gated.

[Baseline and final per-case data](focus-zoom-results.json) · [Replay harness](focus-zoom-check.cjs) · [Prototype](quiet-precision-workflows.html)

![Search and PIN keyboard focus at 200% CSS zoom](images/focus-zoom-preview.jpg)
