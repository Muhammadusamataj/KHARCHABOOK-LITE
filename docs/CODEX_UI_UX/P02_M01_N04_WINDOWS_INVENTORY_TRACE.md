# P02-M01-N04 | Windows inventory trace

Mapped all 24 Windows screen IDs from PR #90 to an entry point, selector, source line, test reference and evidence level at `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`. The audit mapping is a coverage index. Existing test filenames provide repeatable entry points and carry no run status here. TRACE-SCR IDs are follow-up cases with no dedicated execution recorded. Historical attachment viewer evidence is retained as scoped evidence from N02.

- [Windows screen inventory](P02_WINDOWS_INVENTORY.csv)
- [64 Plot and General test-to-screenshot rows](P02_WINDOWS_REGISTER_TRACE.csv)
- [N02 runtime controls and UX-04](P02_M01_N02_WINDOWS_RUNTIME.md)
- [N03 register screenshot matrix](P02_M01_N03_WINDOWS_SCREENSHOT_MATRIX.md)

The 24-row CSV keeps renderer evidence distinct from entry-point-only or source-only coverage. Shared Bill behavior, unpaid attachment writes, export output, backup/restore, native updater and OS offline coverage remain open in their relevant audit lanes. Issue #91 records OpenCode's P01-M10-N02 critical attachment transaction stop. No affected writes were run for this mapping.

Next source task is P02-M02-N01 Android route enumeration. The native device gate remains open for system Back, camera, TalkBack and real-device sync.
