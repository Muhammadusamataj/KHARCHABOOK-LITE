# Provisional workflow accessibility and reflow checks

**56/56 Chromium cases passed** on the exact published workflow HTML, Git blob `6a588c7c1fc0389da3d92895f12cd54eaed1614c`. This measures the review prototype. It does not certify production accessibility or advance formal P03 acceptance.

| Matrix | Result |
| --- | --- |
| 14 workflows × light/dark, 1440 px Windows and 392 px Android previews | 28 PASS |
| Same 14 workflows × light/dark at 320 CSS px | 28 PASS |
| Sampled text on computed solid backgrounds | 984 observations, lowest 5.27:1 light and 7.24:1 dark, all at or above the project’s 4.5:1 threshold |
| Page reflow | No document-level horizontal overflow across the sampled layouts |

The first Tab reached the labeled workflow selector with a visible 3 px outline. The second Tab reached the theme switch. Enter switched theme with the same heading and workflow. Arrow navigation then switched workflow while retaining the theme. Reduced motion was requested in all cases.

The contrast sample includes visible headings, labels, status text, buttons and table cells with solid backgrounds. Screen readers, native Android, keyboard operation of every placeholder control, focus-ring contrast and zoom scaling remain untested. This is preparatory evidence for P03-M16-N03.

[Case results](accessibility-results.json) · [Harness](accessibility-check.cjs) · [Workflow gallery](README.md)
