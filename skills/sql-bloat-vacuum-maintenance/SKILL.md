---
name: sql-bloat-vacuum-maintenance
description: >-
  Use when: PostgreSQL table or index sizes grow rapidly despite steady live row counts (high update/delete churn). Diagnoses and resolves PostgreSQL dead-tuple bloat, autovacuum starvation, and transaction ID (XID) wraparound risk on high-churn tables. Produces: Blocker audit (long transactions, inactive replication slots). | Kích hoạt khi cần: Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound - Chẩn đoán và xử lý tình trạng phình dead-tuple trên PostgreSQL, thiếu tài nguyên autovacuum và rủi ro tràn Transaction ID (XID) trên các bảng ghi xóa nhiều..
---

# Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound (Quản lý PostgreSQL Autovacuum, Phình Bảng và Rủi ro XID Wraparound)

> **Language Rule / Quy tắc ngôn ngữ:** Respond in the user's language (English or Vietnamese) or bilingually when requested.
> **Category / Danh mục:** Database & SQL Engineering | **Repository:** `vbc-official/sql-bloat-vacuum-maintenance`
> **VI Summary:** Chẩn đoán và xử lý tình trạng phình dead-tuple trên PostgreSQL, thiếu tài nguyên autovacuum và rủi ro tràn Transaction ID (XID) trên các bảng ghi xóa nhiều.

## 1. When to Use / Khi nào kích hoạt
- PostgreSQL table or index sizes grow rapidly despite steady live row counts (high update/delete churn).
- Monitoring shows rising dead tuples, long-running autovacuum workers, or age(relfrozenxid) approaching wraparound limits.
- Planning bloat reclamation without taking multi-hour ACCESS EXCLUSIVE downtime from VACUUM FULL.

## 2. Core Principles & Standards / Nguyên tắc & Tiêu chuẩn
- PostgreSQL MVCC writes new row versions on UPDATE/DELETE; without timely VACUUM, dead tuples accumulate as bloat.
- Default autovacuum thresholds (20% of table) are far too slow for 100M-row tables; tune per-table scale_factor and cost limits.
- Never ignore age(datfrozenxid) / XID wraparound warnings; PostgreSQL will refuse all writes to prevent data corruption if XID age hits 2 billion.

## 3. Required Inputs / Dữ liệu đầu vào
| Input Field | Requirement & Format |
| :--- | :--- |
| **Table Bloat & Activity Stats** | Output from pg_stat_user_tables (n_live_tup, n_dead_tup, last_autovacuum) and pgstattuple/bloat estimate. |
| **XID Age Metrics** | SELECT datname, age(datfrozenxid) FROM pg_database; and top tables by age(relfrozenxid). |
| **Blocker Diagnostics** | Long-running transactions, idle-in-transaction sessions, or inactive replication slots. |
| **Storage & Maintenance Window** | Available free disk space (pg_repack/VACUUM FULL needs ~2x table size) and IOPS headroom. |

## 4. Step-by-Step Workflow / Quy trình thực hiện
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

## 5. Rules, Formulas & Guardrails / Quy tắc kiểm soát
- Autovacuum Trigger Formula: Vacuum starts when dead_tuples > autovacuum_vacuum_threshold + (autovacuum_vacuum_scale_factor * reltuples).
- Disk Space Rule: pg_repack and VACUUM FULL require free disk space >= 1.2x the size of the target table + its indexes.
- Wraparound Threshold: Alert at XID age >= 500,000,000; emergency action at >= 1,200,000,000.

## 6. Common Pitfalls & Verification Checklist / Lỗi thường gặp & Checklist nghiệm thu
### Common Pitfalls to Avoid
- [!] Running VACUUM FULL on a live production table, locking all reads and writes for hours.
- [!] Leaving an orphaned logical/physical replication slot active = false, pinning xmin and WAL until disk fills.
- [!] Lowering autovacuum_freeze_max_age without increasing cost_limit, causing anti-wraparound workers to throttle endlessly.

### Verification Checklist
- [ ] Blocker audit (long transactions, inactive replication slots).
- [ ] Per-table ALTER TABLE ... SET (autovacuum_...) DDL for high-churn tables.
- [ ] Online bloat-reclamation plan (pg_repack / REINDEX CONCURRENTLY) with disk-space check.
- [ ] Monitoring alerts for n_dead_tup ratio and age(datfrozenxid).
