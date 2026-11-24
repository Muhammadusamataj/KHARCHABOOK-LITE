# Android | Financial snapshot freshness proposal

Provisional review for the Windows-sourced financial views. The preview preserves a clear boundary between confirmed Windows amounts and items waiting on the phone.

| State | Proposed copy and behavior |
| --- | --- |
| Current | Show confirmed total, source Windows and the last successful timestamp. |
| Offline with cache | Show the last confirmed total and timestamp with an offline label. |
| No snapshot | Show Unavailable and Last synced Never. A queue count remains independent. |
| Refresh failed | Keep the cached total and the prior successful timestamp, with a failed-refresh label. |
| Older Windows | Explain snapshot unavailability and omit the unsupported refresh action in the proposal. |

**30/30 state and 6/6 retry Chromium checks passed** at 360, 392 and 412 × 850 in light and dark. The harness verified source, read-only cue, timestamp, absent totals, separate queue and no page overflow. Refresh simulates a single pending attempt, blocks repeated activation, retains snapshot values and restores focus. No requests outside the static preview were sent.

[Interactive HTML](android-snapshot-status-preview.html) · [Results](results.json) · [Replay harness](check.cjs)

![Offline cache, first run and older Windows states, light and dark](android-snapshot-states.jpg)

This proposal uses synthetic labels and totals. Windows capability detection, stale thresholds, conflict resolution and TalkBack behavior require separate validation. Native Android N04 stays blocked and P03/P04 approvals remain gated.

[Persistent live-status accessibility check](LIVE_STATUS_CHECKS.md) records the Chromium tree before and during Refresh.
