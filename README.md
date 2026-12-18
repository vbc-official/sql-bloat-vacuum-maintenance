# Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound (Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound)

> **Category / Danh mục:** Database & SQL Engineering | **Repository:** `vbc-official/sql-bloat-vacuum-maintenance` | **License:** MIT

- **EN:** Diagnoses and resolves PostgreSQL dead-tuple bloat, autovacuum starvation, and transaction ID (XID) wraparound risk on high-churn tables.
- **VI:** **Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound** - Chẩn đoán và xử lý tình trạng phình dead-tuple trên PostgreSQL, thiếu tài nguyên autovacuum và rủi ro tràn Transaction ID (XID) trên các bảng ghi xóa nhiều.

---

## 1. Overview & Core Capabilities / Tổng quan & Chức năng

This bilingual SEO skill equips AI agents and practitioners with a complete, repeatable execution workflow for **Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound** (**Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound**):
1. **Input Schema Enforcement / Kiểm tra đầu vào:** Validates 4 required input fields before execution begins.
2. **Structured 5-Step Workflow / Quy trình 5 bước chuẩn:** Guides execution from discovery and standards checks through final deliverable generation.
3. **Guardrails & Quality Gate / Kiểm soát chất lượng:** Enforces domain rules, highlights common failure modes, and provides a 4-item verification checklist.

## 2. When to Use & Sample Prompts / Khi nào sử dụng & Câu lệnh mẫu

- PostgreSQL table or index sizes grow rapidly despite steady live row counts (high update/delete churn).
- Monitoring shows rising dead tuples, long-running autovacuum workers, or age(relfrozenxid) approaching wraparound limits.
- Planning bloat reclamation without taking multi-hour ACCESS EXCLUSIVE downtime from VACUUM FULL.

**Sample Prompts (EN / VI):**
- *"Use `sql-bloat-vacuum-maintenance` to execute Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound for my current project."*
- *"Áp dụng skill `sql-bloat-vacuum-maintenance` (Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound) cho dự án hiện tại và xuất checklist nghiệm thu."*
- *"Generate the required input template and verification checklist for Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound."*

## 3. Core Principles & Standards / Nguyên tắc & Tiêu chuẩn

- PostgreSQL MVCC writes new row versions on UPDATE/DELETE; without timely VACUUM, dead tuples accumulate as bloat.
- Default autovacuum thresholds (20% of table) are far too slow for 100M-row tables; tune per-table scale_factor and cost limits.
- Never ignore age(datfrozenxid) / XID wraparound warnings; PostgreSQL will refuse all writes to prevent data corruption if XID age hits 2 billion.

## 4. Required Inputs / Dữ liệu đầu vào

| Input Field | Requirement & Format |
| :--- | :--- |
| **Table Bloat & Activity Stats** | Output from pg_stat_user_tables (n_live_tup, n_dead_tup, last_autovacuum) and pgstattuple/bloat estimate. |
| **XID Age Metrics** | SELECT datname, age(datfrozenxid) FROM pg_database; and top tables by age(relfrozenxid). |
| **Blocker Diagnostics** | Long-running transactions, idle-in-transaction sessions, or inactive replication slots. |
| **Storage & Maintenance Window** | Available free disk space (pg_repack/VACUUM FULL needs ~2x table size) and IOPS headroom. |

**Sample JSON Payload (`input.json`):**
```json
{
  "Table Bloat & Activity Stats": "<Output from pg_stat_user_tables (n_live_tup, n_d>",
  "XID Age Metrics": "<SELECT datname, age(datfrozenxid) FROM pg_databa>",
  "Blocker Diagnostics": "<Long-running transactions, idle-in-transaction s>",
  "Storage & Maintenance Window": "<Available free disk space (pg_repack/VACUUM FULL>"
}
```

## 5. Step-by-Step Workflow / Quy trình thực hiện từng bước

### Step 1: Identify Blockers Preventing Dead-Tuple Cleanup
  - Check pg_stat_activity for transactions open for > minutes (xmin pinning) and pg_replication_slots for inactive slots with active = false.
  - Terminate stale idle-in-transaction sessions and drop abandoned replication slots before tuning vacuum.

### Step 2: Tune Per-Table Autovacuum Parameters
  - On large high-churn tables (> 10M rows), lower autovacuum_vacuum_scale_factor (e.g., 0.01-0.02) or set autovacuum_vacuum_threshold = 50000 with scale_factor = 0.
  - Increase autovacuum_vacuum_cost_limit (or lower cost_delay to 2ms) on NVMe systems so autovacuum keeps pace with writes.

### Step 3: Reclaim Existing Bloat Online
  - Use pg_repack (or pg_squeeze) to rebuild bloated tables and indexes online without holding long ACCESS EXCLUSIVE locks.
  - Use REINDEX INDEX CONCURRENTLY for index-only bloat without needing a full table repack.

### Step 4: Monitor and Prevent XID Wraparound
  - Alert when max(age(datfrozenxid)) exceeds 500M (well before the 2B hard stop and 200M autovacuum_freeze_max_age).
  - Run manual VACUUM FREEZE on offending tables during off-peak hours if anti-wraparound autovacuum is lagging.

### Step 5: Encourage HOT Updates
  - Avoid indexing frequently updated status/timestamp columns if unnecessary, and set fillfactor = 80-90 on update-heavy tables to enable Heap-Only Tuple (HOT) updates.
  - Verify HOT update effectiveness via pg_stat_user_tables (n_tup_hot_upd / n_tup_upd ratio).

## 6. Rules, Formulas & Guardrails / Quy tắc & Định mức kiểm soát

- Autovacuum Trigger Formula: Vacuum starts when dead_tuples > autovacuum_vacuum_threshold + (autovacuum_vacuum_scale_factor * reltuples).
- Disk Space Rule: pg_repack and VACUUM FULL require free disk space >= 1.2x the size of the target table + its indexes.
- Wraparound Threshold: Alert at XID age >= 500,000,000; emergency action at >= 1,200,000,000.

## 7. Common Pitfalls & Verification Checklist / Lỗi thường gặp & Checklist nghiệm thu

### Common Pitfalls to Avoid
- [!] Running VACUUM FULL on a live production table, locking all reads and writes for hours.
- [!] Leaving an orphaned logical/physical replication slot active = false, pinning xmin and WAL until disk fills.
- [!] Lowering autovacuum_freeze_max_age without increasing cost_limit, causing anti-wraparound workers to throttle endlessly.

### Verification Checklist
- [ ] Blocker audit (long transactions, inactive replication slots).
- [ ] Per-table ALTER TABLE ... SET (autovacuum_...) DDL for high-churn tables.
- [ ] Online bloat-reclamation plan (pg_repack / REINDEX CONCURRENTLY) with disk-space check.
- [ ] Monitoring alerts for n_dead_tup ratio and age(datfrozenxid).

## 8. Installation & Repository Layout / Hướng dẫn Cài đặt & Cấu trúc Kho

### Quick Install / Cài đặt nhanh
```bash
git clone https://github.com/vbc-official/sql-bloat-vacuum-maintenance.git
```

- **Antigravity Plugin:** Copy this repository into `%USERPROFILE%\.gemini\config\plugins\sql-bloat-vacuum-maintenance` (Windows) or `~/.gemini/config/plugins/sql-bloat-vacuum-maintenance` (macOS/Linux).
- **Standalone Skill (Antigravity / Claude Code / Codex / Cursor / Gemini CLI):** Copy `skills/sql-bloat-vacuum-maintenance/` into `.agents/skills/sql-bloat-vacuum-maintenance` or `.claude/skills/sql-bloat-vacuum-maintenance`.

### Repository Layout / Cấu trúc tệp
```text
sql-bloat-vacuum-maintenance/
├── SKILL.md                              # Bilingual EN/VI agent instruction specification
├── skills/sql-bloat-vacuum-maintenance/SKILL.md         # Plugin-compatible skill path
├── plugin.json                           # Antigravity plugin manifest
├── README.md                             # Bilingual EN/VI user & SEO guide
└── assets/icon.svg
```

## License / Giấy phép

MIT License - Copyright (c) 2026 Vietnam Enterprise Community Development Co., Ltd. (VBC).
