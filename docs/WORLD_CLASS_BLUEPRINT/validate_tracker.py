#!/usr/bin/env python3
"""Read-only consistency validation for the World-Class OpenCode task ledger."""
import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = ROOT / "MASTER_TASK_TRACKER.csv"
STATE = ROOT / "PHASE_STATUS.json"
GOAL = ROOT / "OPENCODE_GOAL_3500.md"
VALID = {"TODO", "IN_PROGRESS", "VERIFIED", "FAILED", "BLOCKED_OWNER", "BLOCKED_ENV"}
REQUIRED = ("id", "phase", "micro_id", "scope", "action", "depends_on",
            "permission_gate", "status", "acceptance", "evidence_target",
            "actual_evidence_url", "implementation_sha", "updated_utc", "blocker")

def check(test, message):
    if not test:
        raise AssertionError(message)

def main():
    with TASKS.open(encoding="utf-8-sig", newline="") as handle:
        rdr = csv.DictReader(handle)
        check(tuple(rdr.fieldnames or ()) == REQUIRED, "CSV columns drifted")
        rows = list(rdr)
    state = json.loads(STATE.read_text(encoding="utf-8"))
    ids = [row["id"] for row in rows]
    unique = set(ids)
    check(len(ids) == len(unique), "Duplicate nano task IDs")
    check(len(ids) == state["total_nano"], "CSV/JSON nano count mismatch")
    check(ids and ids[0] == "P00-M01-N01", "First task mismatch")
    stats = Counter()
    micro = set()
    for row in rows:
        tid = row["id"]
        check(re.fullmatch(r"P[0-9]{2}-M[0-9]{2}-N[0-9]{2}", tid), "Malformed ID: "+tid)
        check(row["micro_id"] == tid[:-4], "Micro ID mismatch: "+tid)
        check(row["phase"] == tid[:3], "Phase ID mismatch: "+tid)
        check(row["depends_on"] in unique or not row["depends_on"], "Unknown dependency: "+tid)
        check(row["status"] in VALID, "Invalid state: "+tid)
        check(all(row[x].strip() for x in ("action", "scope", "acceptance", "permission_gate", "evidence_target")), "Missing requirement: "+tid)
        check(row["evidence_target"].endswith("/"+tid+".md"), "Evidence path mismatch: "+tid)
        if row["status"] == "VERIFIED":
            check(row["implementation_sha"] and re.fullmatch(r"[0-9a-fA-F]{40}", row["implementation_sha"]), "VERIFIED missing commit SHA: "+tid)
            check(row["actual_evidence_url"] and row["updated_utc"], "VERIFIED missing evidence link/time: "+tid)
        if row["status"].startswith("BLOCKED"):
            check(row["blocker"].strip(), "Blocked task needs blocker text: "+tid)
        stats[row["phase"]] += 1
        micro.add(row["micro_id"])
    check(len(micro) == state["total_micro"], "Micro totals mismatch")
    check(sum(p["nano_total"] for p in state["phases"]) == len(ids), "Phase totals inconsistent")
    for phase in state["phases"]:
        pid = phase["phase"]
        check(stats[pid] == phase["nano_total"], "Phase CSV/JSON mismatch: "+pid)
        check((ROOT / (pid+"_DETAIL.md")).is_file(), "Missing phase guide: "+pid)
        count_verified = sum(row["status"] == "VERIFIED" for row in rows if row["phase"] == pid)
        check(phase["verified"] == count_verified, "Verified count mismatch: "+pid)
    check(sum(row["status"] == "VERIFIED" for row in rows) == state["verified_nano"], "Global verified count mismatch")
    if state["next_task"]:
        check(state["next_task"] in unique, "Invalid next task")
    goal_text = GOAL.read_text(encoding="utf-8").split("\n\nGoal text character count")[0]
    check(len(goal_text) <= 3500, "Permanent mission >3500 characters")
    check(goal_text.strip(), "Empty mission")
    print("PASS: %d nano tasks; %d micro milestones; %d phases; mission %d/3500 chars" %
          (len(ids), len(micro), len(state["phases"]), len(goal_text)))

if __name__ == "__main__":
    main()
