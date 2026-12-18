#!/usr/bin/env python3
"""Python runner and input validator for sql-bloat-vacuum-maintenance."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SKILL_SPEC: Dict[str, Any] = json.loads(r"""{
  "id": "073",
  "slug": "sql-bloat-vacuum-maintenance",
  "title": "Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound",
  "description": "Diagnoses and resolves PostgreSQL dead-tuple bloat, autovacuum starvation, and transaction ID (XID) wraparound risk on high-churn tables.",
  "category": "Database & SQL Engineering",
  "language": "en",
  "nd30Compliant": false,
  "inputsRequired": [
    {
      "field": "Table Bloat & Activity Stats",
      "detail": "Output from pg_stat_user_tables (n_live_tup, n_dead_tup, last_autovacuum) and pgstattuple/bloat estimate."
    },
    {
      "field": "XID Age Metrics",
      "detail": "SELECT datname, age(datfrozenxid) FROM pg_database; and top tables by age(relfrozenxid)."
    },
    {
      "field": "Blocker Diagnostics",
      "detail": "Long-running transactions, idle-in-transaction sessions, or inactive replication slots."
    },
    {
      "field": "Storage & Maintenance Window",
      "detail": "Available free disk space (pg_repack/VACUUM FULL needs ~2x table size) and IOPS headroom."
    }
  ],
  "workflowSteps": [
    {
      "stepTitle": "Identify Blockers Preventing Dead-Tuple Cleanup",
      "actions": [
        "Check pg_stat_activity for transactions open for > minutes (xmin pinning) and pg_replication_slots for inactive slots with active = false.",
        "Terminate stale idle-in-transaction sessions and drop abandoned replication slots before tuning vacuum."
      ]
    },
    {
      "stepTitle": "Tune Per-Table Autovacuum Parameters",
      "actions": [
        "On large high-churn tables (> 10M rows), lower autovacuum_vacuum_scale_factor (e.g., 0.01-0.02) or set autovacuum_vacuum_threshold = 50000 with scale_factor = 0.",
        "Increase autovacuum_vacuum_cost_limit (or lower cost_delay to 2ms) on NVMe systems so autovacuum keeps pace with writes."
      ]
    },
    {
      "stepTitle": "Reclaim Existing Bloat Online",
      "actions": [
        "Use pg_repack (or pg_squeeze) to rebuild bloated tables and indexes online without holding long ACCESS EXCLUSIVE locks.",
        "Use REINDEX INDEX CONCURRENTLY for index-only bloat without needing a full table repack."
      ]
    },
    {
      "stepTitle": "Monitor and Prevent XID Wraparound",
      "actions": [
        "Alert when max(age(datfrozenxid)) exceeds 500M (well before the 2B hard stop and 200M autovacuum_freeze_max_age).",
        "Run manual VACUUM FREEZE on offending tables during off-peak hours if anti-wraparound autovacuum is lagging."
      ]
    },
    {
      "stepTitle": "Encourage HOT Updates",
      "actions": [
        "Avoid indexing frequently updated status/timestamp columns if unnecessary, and set fillfactor = 80-90 on update-heavy tables to enable Heap-Only Tuple (HOT) updates.",
        "Verify HOT update effectiveness via pg_stat_user_tables (n_tup_hot_upd / n_tup_upd ratio)."
      ]
    }
  ],
  "rules": [
    "Autovacuum Trigger Formula: Vacuum starts when dead_tuples > autovacuum_vacuum_threshold + (autovacuum_vacuum_scale_factor * reltuples).",
    "Disk Space Rule: pg_repack and VACUUM FULL require free disk space >= 1.2x the size of the target table + its indexes.",
    "Wraparound Threshold: Alert at XID age >= 500,000,000; emergency action at >= 1,200,000,000."
  ],
  "pitfalls": [
    "Running VACUUM FULL on a live production table, locking all reads and writes for hours.",
    "Leaving an orphaned logical/physical replication slot active = false, pinning xmin and WAL until disk fills.",
    "Lowering autovacuum_freeze_max_age without increasing cost_limit, causing anti-wraparound workers to throttle endlessly."
  ],
  "checklist": [
    "Blocker audit (long transactions, inactive replication slots).",
    "Per-table ALTER TABLE ... SET (autovacuum_...) DDL for high-churn tables.",
    "Online bloat-reclamation plan (pg_repack / REINDEX CONCURRENTLY) with disk-space check.",
    "Monitoring alerts for n_dead_tup ratio and age(datfrozenxid)."
  ]
}""")


def build_template() -> Dict[str, str]:
    """Create starter JSON keyed by every required field."""
    return {item["field"]: "" for item in SKILL_SPEC["inputsRequired"]}


def validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validate input JSON against required fields."""
    missing: List[str] = []
    present: List[str] = []
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        val = payload.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(field)
        else:
            present.append(field)
    total = len(SKILL_SPEC["inputsRequired"])
    score = round((len(present) / total) * 100, 1) if total else 100.0
    return {
        "skill": SKILL_SPEC["slug"],
        "ready": len(missing) == 0,
        "readinessPercent": score,
        "presentFields": present,
        "missingFields": missing,
    }


def render_runbook(payload: Dict[str, Any]) -> str:
    """Render structured Markdown runbook from supplied inputs."""
    lines = [
        f"# Runbook: [{SKILL_SPEC['id']}] {SKILL_SPEC['title']}",
        f"- Category: {SKILL_SPEC['category']}",
        "",
        "## Provided Inputs",
    ]
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        lines.append(f"- **{field}**: {payload.get(field, '<missing>')}")
    lines.append("")
    lines.append("## Workflow Steps")
    for idx, step in enumerate(SKILL_SPEC["workflowSteps"], start=1):
        lines.append(f"{idx}. **{step['stepTitle']}**")
        for act in step["actions"]:
            lines.append(f"   - {act}")
    lines.append("")
    lines.append("## Checklist")
    for chk in SKILL_SPEC["checklist"]:
        lines.append(f"- [ ] {chk}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Runner for {SKILL_SPEC['slug']}")
    parser.add_argument("--info", action="store_true")
    parser.add_argument("--checklist", action="store_true")
    parser.add_argument("--template", metavar="FILE")
    parser.add_argument("--validate", metavar="FILE")
    parser.add_argument("--runbook", metavar="FILE")
    args = parser.parse_args()

    if args.template:
        out_path = Path(args.template)
        out_path.write_text(json.dumps(build_template(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote starter input template to {out_path}")
        return 0
    if args.validate:
        data = json.loads(Path(args.validate).read_text(encoding="utf-8"))
        report = validate_payload(data)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ready"] else 2
    if args.runbook:
        data = json.loads(Path(args.runbook).read_text(encoding="utf-8"))
        print(render_runbook(data))
        return 0
    if args.checklist:
        for idx, chk in enumerate(SKILL_SPEC["checklist"], start=1):
            print(f"{idx}. [ ] {chk}")
        return 0

    print(json.dumps({
        "id": SKILL_SPEC["id"],
        "slug": SKILL_SPEC["slug"],
        "title": SKILL_SPEC["title"],
        "category": SKILL_SPEC["category"],
        "requiredInputCount": len(SKILL_SPEC["inputsRequired"]),
        "workflowStepCount": len(SKILL_SPEC["workflowSteps"]),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
