# Quiet Precision 3.0: execution and resume state

Owner directive (2026-11-25): a complete premium redesign of every Windows and Android screen, implemented in the real app in small signed releases, with before/after evidence. Design decisions are delegated to the agent within the safety rules (no financial, sync, receipt or security regressions; no weakened tests; no fake human or device results).

## Resume state
| Item | Where |
|---|---|
| Baseline audit (19 defects, 42 Windows screens × 3 states) | `AUDIT_2.7.13.md`; screenshots in `J:\KharchaBook_Dev\QA\QP3-Baseline-2.7.13` |
| Screen/defect tracker | `SCREEN_TRACKER.md` |
| Slice 1: **released as Windows 2.7.14 (seq 41)** | A1–A8, A13–A17. After screenshots in `J:\KharchaBook_Dev\QA\QP3-After-2.7.14-wip` |
| Capture + automated checks script | `windows/tests/qp3_capture.cjs` |

## Slices
1. **2.7.14:** audit P1/P2 fixes plus global refinements (this branch).
2. **2.7.15 (released, seq 42):**
   - one page-header component on every view,
   - unified KPI tile and filter bar (Accounts and Registers),
   - flatter Project File,
   - Needs Attention counts,
   - dialog size scale (already two sizes, 560/640 px; large sheets keep their own width).
3. **Android 1.0.12 (released, Android sequence 13):** QP3 patterns plus the update-download crash fix. Installed on the owner's phone over wireless debugging at the owner's request (data kept). From 1.0.13 in-app updates use the streaming download; confirm on the phone then.
4. **Benchmark:** FIVE_TASK_USABILITY_BENCHMARK. KharchaBook clicks/time measured by script before and after; QuickBooks/Xero need owner trial accounts (BLOCKED_OWNER); human trials need consenting users (BLOCKED_OWNER).

## Rules kept
- Tests open folds or wait for animations only where behaviour changed; assertions are never weakened.
- Every release follows `docs/RELEASE_RUNBOOK.md` (Python, sync, Edge e2e, Sandbox, signed feed, verify).
