# Quiet Precision 2.0 | Workflow concepts

Provisional design expansion for PR #92. Seven concepts in light and dark, 14 rendered views. The standalone HTML can switch themes and jump among concepts. Save, files, accounting, QR, network and sync actions are visual placeholders. Synthetic values and the illustrated receipt are sample content.

![Light workflow concepts](images/workflows-light.jpg)

![Dark workflow concepts](images/workflows-dark.jpg)

[Download workflow prototype](quiet-precision-workflows.html) · [Initial five concepts](../README.md) · [Render results](render-results.json)

| Concept | Owner decision to review | Acceptance to carry into formal design |
| --- | --- | --- |
| Accountant workspace | Give balances, review queue and report entry points separate positions. | Accounting access remains professional. The daily expense route can stay simple. |
| Trial balance | Show arithmetic balance and review status together. | Source amounts, date filters and exports retain their existing rules. UX-03 user impact remains provisional. |
| Supplier bill | Group original, paid and remaining amounts, with the voucher near the title. | Preserve invoice/settlement provenance and keep unavailable amounts distinct from zero. |
| Receipt viewer | Put the document first, with voucher and ownership beside it. | Download is the original byte stream. Controlled attachment testing waits for OpenCode's P01 gate. |
| Pairing | Place QR first and PIN fallback beneath it. | QR cancellation and PIN match/approval remain explicit. |
| Offline queue | Put the last confirmed Windows snapshot above locally saved entries. | Queue totals stay separate, with clear sync age and retry copy. |
| Sync conflict | Show confirmed value and local proposal together. | Windows remains authoritative, and discards use existing confirmation semantics. |

## Candidate tokens and checks

| Token | Light | Dark |
| --- | --- | --- |
| Surface | `#ffffff` | `#192535` |
| Text | `#16283a` | `#edf5fe` |
| Muted text | `#52667b` | `#b2c2d3` |
| Action background | `#086a61` | `#79ddcd` |
| Focus ring | `#3261b9` | `#a8c6ff` |

Sample contrast ratios on the candidate tokens, light/dark: body text on surface 15.01/14.07, muted text on surface 5.92/8.51, primary text on action background 6.47/9.27, focus ring on surface 5.92/8.98. These calculations cover the listed token pairings. Final components and native accessibility require evidence.

Windows previews render at 1440 × 900 and Android browser previews at 392 × 850. Chromium verified 14/14 view/theme renders, viewport fit and absence of page exceptions. Formal P03 checks, owner approval and implementation remain open.
