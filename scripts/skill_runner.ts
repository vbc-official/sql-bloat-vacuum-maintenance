import fs from "node:fs";
import path from "node:path";

export interface SkillInputSpec {
  field: string;
  detail: string;
}

export interface WorkflowStepSpec {
  stepTitle: string;
  actions: string[];
}

export interface SkillSpecification {
  id: string;
  slug: string;
  title: string;
  description: string;
  category: string;
  language: string;
  inputsRequired: SkillInputSpec[];
  workflowSteps: WorkflowStepSpec[];
  rules: string[];
  pitfalls: string[];
  checklist: string[];
}

export interface ValidationSummary {
  slug: string;
  ready: boolean;
  readinessPercent: number;
  presentFields: string[];
  missingFields: string[];
}

export const SKILL_SPEC: SkillSpecification = {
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
};

export function createInputTemplate(): Record<string, string> {
  const template: Record<string, string> = {};
  for (const item of SKILL_SPEC.inputsRequired) {
    template[item.field] = "";
  }
  return template;
}

export function validateSkillInput(payload: Record<string, unknown>): ValidationSummary {
  const presentFields: string[] = [];
  const missingFields: string[] = [];
  for (const item of SKILL_SPEC.inputsRequired) {
    const raw = payload[item.field];
    const hasValue = raw !== undefined && raw !== null && String(raw).trim().length > 0;
    if (hasValue) presentFields.push(item.field);
    else missingFields.push(item.field);
  }
  const total = SKILL_SPEC.inputsRequired.length;
  const readinessPercent = total > 0 ? Math.round((presentFields.length / total) * 1000) / 10 : 100;
  return { slug: SKILL_SPEC.slug, ready: missingFields.length === 0, readinessPercent, presentFields, missingFields };
}

function runCli(): void {
  const args = process.argv.slice(2);
  if (args.includes("--checklist")) {
    console.log(SKILL_SPEC.checklist.map((item, idx) => `${idx + 1}. [ ] ${item}`).join("\n"));
    return;
  }
  const tplIdx = args.indexOf("--template");
  if (tplIdx !== -1 && args[tplIdx + 1]) {
    const outPath = path.resolve(args[tplIdx + 1]);
    fs.writeFileSync(outPath, JSON.stringify(createInputTemplate(), null, 2) + "\n", "utf8");
    console.log("Wrote template:", outPath);
    return;
  }
  const valIdx = args.indexOf("--validate");
  if (valIdx !== -1 && args[valIdx + 1]) {
    const parsed = JSON.parse(fs.readFileSync(path.resolve(args[valIdx + 1]), "utf8")) as Record<string, unknown>;
    const result = validateSkillInput(parsed);
    console.log(JSON.stringify(result, null, 2));
    if (!result.ready) process.exitCode = 2;
    return;
  }
  console.log(JSON.stringify({
    id: SKILL_SPEC.id,
    slug: SKILL_SPEC.slug,
    title: SKILL_SPEC.title,
    category: SKILL_SPEC.category,
    inputs: SKILL_SPEC.inputsRequired.map((x) => x.field),
  }, null, 2));
}

if (process.argv[1] && process.argv[1].endsWith("skill_runner.ts")) {
  runCli();
}
