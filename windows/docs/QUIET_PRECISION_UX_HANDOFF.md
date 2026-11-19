# Quiet Precision UI/UX — implementation & acceptance handoff

**Scope:** Windows desktop and Android companion visual refinement. **Status:** design prototype complete; Windows CSS is staged on an isolated review branch; packaged Windows and vivo implementation/testing are **NOT** complete.

## Grounding
- Latest reviewed branch: `codex/android-source` (Windows 2.6.7 / Android 1.0.8 source; confirm latest HEAD before merge).
- Windows UI: `windows/static/index.html`, `app.css`, `app.js`, `features.js`, `construction_schedule.js`; browser-rendered HTML/CSS/JS, Inter font, teal `#0b7a75`.
- Android: offline-first companion, paired Windows authoritative ledger, KB-22 quantity/rate basis, pending edits, photos/receipts, explicitly authorized Windows-origin edits.
- Never confuse design mocks, source changes, packaged acceptance, signed release, or owner's installed versions.

## Design decisions (locked)
1. Calm, professional surfaces, purposeful Inter typography, restrained accent and shadows. No framework migration.
2. Keep Overview's spending summary, monthly chart, Quick Add, register list, recent transactions and actionable Needs Attention.
3. Register remains the central work surface: wide search, vouchers, tabular right-aligned amounts, accurate balance, grouped filters, quick entry, Excel/PDF and receipt/document access.
4. Add/Edit: essential fields first, custom rate basis, fixed/percentage discount, gross/discount/net visible and large amount confirmation. Keep multi-line vouchers, supplier/contact/purchase notes and attachments reachable.
5. Entry Preview is read-only until user chooses Edit; view original voucher, dates, supplier, receipt hashes and history without clutter.
6. Project Budget: one project target, actual, remaining and used percent; acquisition/fees vs construction counted exactly once.
7. Construction Schedule: chronological milestones, full/month-only/year-unconfirmed targets, progress %, site diary, photos and correction history. It never changes financial ledger.
8. Contractor Agreements: quote/agreement distinct from paid expense, clear linked payments, advances and remaining balance.
9. Needs Attention: grouped, actionable Add Receipt and reversible Receipt Not Required; do not treat all historical expenses as deficient.
10. Documents: Bills/Receipts and Supporting Documents have separate counts, previews and safe upload.
11. Reports: exact filtered register exports and clearly labeled plot purchase price, acquisition fees, construction and full project total.
12. Android: task-focused Home, expense/receipt entry, Entry Detail, explicit pending-vs-confirmed edit state, phone pairing, and Settings with signed update flow; keep offline persistence and conflict behavior. Do not show Windows-origin Edit until permissions and compatible sync actually permit it.

## Work already staged on this branch
- `windows/static/quiet_precision.css`: conservative CSS overrides for desktop rhythm, navigation, search, table density, form buttons, sheet footers, dark mode, focus and reduced motion.
- `windows/static/index.html`: loads the overlay after existing CSS.
- This is intentionally isolated for review. Do NOT merge as tested, build as signed, or change the installed apps without executing acceptance.

## Acceptance (reuse existing tests, do only affected checks)
1. Real packaged Windows candidate renders at 1280×720, 1366×768 and desktop 1440px; no unreachable Save/Cancel, broken dropdown, clipped sheet, horizontal scrolling or inaccessible primary actions.
2. Keyboard shortcut N, Q, /, Escape and existing navigation unchanged.
3. Exact amount/supplier/date/type searches, sort, Excel/PDF exports match the selected entries.
4. Add/edit, multi-line vouchers, KB-22 rate calculation, discounts and Rs 1 crore confirmation work without posting wrong totals.
5. Receipts, supporting docs, supplier, preview, Needs Attention, Contractors, Project Budget, Construction Schedule and Reports work with existing data models.
6. Dark theme, focus visibility, 200% zoom/reduced-motion compatibility.
7. Android only after desktop acceptance: one compatible coherent layout pass on relevant device sizes, preserve offline-pending state, pairing, photo-first capture, signature checks and authorized historical edits.
8. Confirm register/entry/voucher ID, original timestamps, financial totals, receipt/supporting-document SHA-256, backups and recovery remain unchanged by visual-only work.
9. No real financial sample data, keys, signing secrets, production DB or receipts in commits. Synthetic demo examples only.
10. Commit focused fixes; don't rebuild/re-sign released version or reuse an issued sequence. Publish/install only on owner's separate approval.

## Reference deliverables
- Editable Figma document: https://www.figma.com/design/MVEtZJFUXrbLuuFaa5fZ6T ; page `Interactive · Refined concept` has desktop and Android states.
- A richer self-contained local browser prototype (synthetic only) covers Overview, Register, Add/Edit, Entry Preview, Budget, Schedule, Contractors, Needs Attention, Reports, Documents, Settings and Android status/edit flows. Its sandbox file is delivered in the ChatGPT conversation and must NOT be connected to real data or submitted as a production update.
- Implement in existing HTML/CSS/JS, not via a second application or Vue/React rewrite.

## Review/merge rule
Draft PR is review-only. Actual Windows packaging, disposable test upgrades and Android checks need the owner's existing Windows Codex environment. Never claim completion without that evidence.
