# Snapshot preview | Persistent live-status semantics

**Prototype result: baseline 0/6, revision 6/6 Chromium accessibility-tree checks.** At 360, 392 and 412 px in both themes, the empty Refresh status was ignored by Chromium before the CSS revision. The baseline exposed it only after inserting text, which left no live region registered at the start of the interaction.

The preview now keeps the empty status in the accessibility tree with zero top margin. Chromium exposed the same DOM node with role `status`, live `polite` and atomic `true` before Refresh, while checking and after the simulated response. The accessibility-tree text matched both messages. Focus returned to Refresh, and the preview made zero mutation or external calls.

The current preview also passed the 30-state/6-retry browser regression run. The scope is the prototype with a stale synthetic Windows snapshot. TalkBack speech, Android WebView live announcements, Windows sync and production integration remain untested.

[Before/after and regression data](live-status-results.json) · [Accessibility harness](live-status-check.cjs) · [Interactive preview](android-snapshot-status-preview.html)
