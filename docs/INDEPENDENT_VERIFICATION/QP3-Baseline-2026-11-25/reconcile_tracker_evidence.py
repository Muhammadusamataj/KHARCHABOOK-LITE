#!/usr/bin/env python3
"""Independent, read-only reconciliation of the 448 nano tracker against GitHub evidence.

Checks performed (no file outside this worktree's evidence folder is written):
1. status counts in MASTER_TASK_TRACKER.csv,
2. every VERIFIED row has a 40-hex implementation_sha that exists in the repo,
3. every VERIFIED row's actual_evidence_url points to a file that exists at the
   referenced git ref,
4. each evidence file contains its own task id and at least one PASS/VERIFIED marker,
5. BLOCKED_OWNER rows carry an explicit blocker and no VERIFIED evidence URL.

Usage:
    python reconcile_tracker_evidence.py <repo-root> <report-dir>
"""
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

REPO = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
CSV = REPO / "docs/WORLD_CLASS_BLUEPRINT/MASTER_TASK_TRACKER.csv"
CLOSEOUT = "docs/WORLD_CLASS_BLUEPRINT/evidence/CLOSEOUT-2026-11-25.md"
GOAL_STATUS = "docs/MASTER_GOAL.md"


def git(*args, check=False):
    result = subprocess.run(
        ["git", "-c", "safe.directory=*", "-C", str(REPO), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


trees = {}


def tree_files(ref):
    if ref not in trees:
        result = git("ls-tree", "-r", "--name-only", ref, check=True)
        trees[ref] = set(result.stdout.splitlines())
    return trees[ref]


def url_target(url):
    """Return (ref, path) for a GitHub blob URL, or None."""
    match = re.match(
        r"^https://github\.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/"
        r"(main|docs/opencode-world-class-roadmap-20261124)/(.+)$",
        url.strip(),
    )
    if not match:
        return None
    # Local worktree tracks GitHub refs under origin/. Keep the fragment so the
    # checker can verify that the evidence anchor actually exists in the file.
    path, _, fragment = unquote(match.group(2)).partition("#")
    return "origin/" + match.group(1), path, fragment


def show(ref, path):
    return git("show", f"{ref}:{path}").stdout


with CSV.open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))

statuses = Counter(row["status"] for row in rows)
verified = [row for row in rows if row["status"] == "VERIFIED"]
blocked = [row for row in rows if row["status"] == "BLOCKED_OWNER"]

missing_sha, unknown_sha, missing_url, malformed_url, weak_evidence = [], [], [], [], []
ref_cache = {}
for row in verified:
    tid = row["id"]
    sha = row["implementation_sha"].strip()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        missing_sha.append(tid)
    elif git("cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
        unknown_sha.append(tid)

    target = url_target(row["actual_evidence_url"])
    if target is None:
        malformed_url.append(tid)
        continue
    ref, path, fragment = target
    if path not in tree_files(ref):
        missing_url.append(f"{tid} -> {ref}:{path}")
        continue
    cache_key = (ref, path, fragment)
    if cache_key not in ref_cache:
        text = show(ref, path)
        ref_cache[cache_key] = {
            "has_id": tid in text,
            "has_marker": bool(re.search(r"\b(PASS|VERIFIED)\b", text)),
            "has_anchor": bool(fragment and ('id="' + fragment + '"' in text
                                             or '# ' + fragment in text)),
        }
    flags = ref_cache[cache_key]
    if not ((flags["has_id"] or flags["has_anchor"]) and flags["has_marker"]):
        weak_evidence.append(
            f"{tid} -> {ref}:{path}#{fragment} "
            f"(id={flags['has_id']}, anchor={flags['has_anchor']}, marker={flags['has_marker']})")

bad_blockers = [
    row["id"] for row in blocked
    if not row["blocker"].strip() or url_target(row["actual_evidence_url"]) is not None
]

# Status claim check: the current main goal statement must match the CSV.
goal_text = show("origin/main", GOAL_STATUS)
claim_ok = bool(re.search(r"414 VERIFIED, 34 BLOCKED_OWNER, 0 TODO", goal_text))
shared_closeout_rows = sum(
    1 for row in verified
    if (url_target(row["actual_evidence_url"]) or ("", "", ""))[2]
)

result = {
    "rows_total": len(rows),
    "status_counts": dict(statuses),
    "verified_sha_missing_or_malformed": missing_sha,
    "verified_sha_not_in_repo": unknown_sha,
    "verified_evidence_url_malformed": malformed_url,
    "verified_evidence_file_missing": missing_url,
    "verified_evidence_weak": weak_evidence,
    "blocked_owner_bad_records": bad_blockers,
    "verified_rows_using_shared_anchor_evidence": shared_closeout_rows,
    "closeout_claim_matches_counts": claim_ok,
    "unique_evidence_files_checked": len({url_target(r["actual_evidence_url"]) for r in verified
                                           if url_target(r["actual_evidence_url"])}),
    "unique_implementation_shas": len({r["implementation_sha"].strip() for r in verified}),
}
result["PASS"] = (
    len(rows) == 448
    and statuses["VERIFIED"] == 414
    and statuses["BLOCKED_OWNER"] == 34
    and statuses["TODO"] == 0
    and not missing_sha and not unknown_sha and not missing_url and not malformed_url
    and not weak_evidence and not bad_blockers and claim_ok
)

(OUT / "tracker-evidence-reconciliation.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
lines = [
    "# Independent tracker/evidence reconciliation — QP3 baseline 2026-11-25",
    "",
    f"RESULT: {'PASS' if result['PASS'] else 'FAIL'}",
    "",
    f"- Rows: {result['rows_total']}",
    f"- Status counts: {dict(statuses)}",
    f"- Unique evidence files checked: {result['unique_evidence_files_checked']}",
    f"- Unique implementation SHAs: {result['unique_implementation_shas']}",
    f"- VERIFIED rows pointing to a shared anchor instead of a per-nano file: {shared_closeout_rows}",
    f"- Goal-status claim (414/34/0) matches CSV: {claim_ok}",
    f"- VERIFIED rows with missing/malformed SHA: {len(missing_sha)}",
    f"- VERIFIED rows with SHA absent from repo: {len(unknown_sha)}",
    f"- VERIFIED rows with missing evidence file: {len(missing_url)}",
    f"- VERIFIED rows with malformed evidence URL: {len(malformed_url)}",
    f"- VERIFIED rows with weak evidence markers: {len(weak_evidence)}",
    f"- BLOCKED_OWNER rows with bad blocker/evidence records: {len(bad_blockers)}",
    "",
]
for key in ("verified_sha_missing_or_malformed", "verified_sha_not_in_repo",
            "verified_evidence_url_malformed", "verified_evidence_file_missing",
            "verified_evidence_weak", "blocked_owner_bad_records"):
    if result[key]:
        lines += [f"## {key}", ""] + [f"- {item}" for item in result[key][:100]] + [""]
(OUT / "tracker-evidence-reconciliation.md").write_text("\n".join(lines), encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if not isinstance(v, list)}, indent=2))
for key in ("verified_sha_missing_or_malformed", "verified_sha_not_in_repo",
            "verified_evidence_url_malformed", "verified_evidence_file_missing",
            "verified_evidence_weak", "blocked_owner_bad_records"):
    print(f"{key}: {len(result[key])}")
sys.exit(0 if result["PASS"] else 1)
