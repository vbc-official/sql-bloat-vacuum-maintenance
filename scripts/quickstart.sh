#!/usr/bin/env bash
set -euo pipefail

SKILL_ID="073"
SKILL_SLUG="sql-bloat-vacuum-maintenance"
REPO_URL="https://github.com/vbc-official/sql-bloat-vacuum-maintenance.git"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

show_help() {
  cat <<EOF
Usage: bash scripts/quickstart.sh [--info | --inputs | --checklist | --template FILE | --validate FILE | --install DIR]
Skill: [${SKILL_ID}] ${SKILL_SLUG}
EOF
}

show_info() {
  printf 'Skill ID: %s\n' "${SKILL_ID}"
  printf 'Slug:     %s\n' "${SKILL_SLUG}"
  printf 'Repo:     %s\n' "${REPO_URL}"
}

show_inputs() {
  printf 'Required inputs for %s:\n' "${SKILL_SLUG}"
  printf '  - %s: %s\n' "Table Bloat & Activity Stats" "Output from pg_stat_user_tables (n_live_tup, n_dead_tup, last_autovacuum) and pgstattuple/bloat estimate."
  printf '  - %s: %s\n' "XID Age Metrics" "SELECT datname, age(datfrozenxid) FROM pg_database; and top tables by age(relfrozenxid)."
  printf '  - %s: %s\n' "Blocker Diagnostics" "Long-running transactions, idle-in-transaction sessions, or inactive replication slots."
  printf '  - %s: %s\n' "Storage & Maintenance Window" "Available free disk space (pg_repack/VACUUM FULL needs ~2x table size) and IOPS headroom."
}

show_checklist() {
  printf 'Verification checklist for %s:\n' "${SKILL_SLUG}"
  printf '%s\n' "1. [ ] Blocker audit (long transactions, inactive replication slots)."
  printf '%s\n' "2. [ ] Per-table ALTER TABLE ... SET (autovacuum_...) DDL for high-churn tables."
  printf '%s\n' "3. [ ] Online bloat-reclamation plan (pg_repack / REINDEX CONCURRENTLY) with disk-space check."
  printf '%s\n' "4. [ ] Monitoring alerts for n_dead_tup ratio and age(datfrozenxid)."
}

MODE="${1:---info}"
case "${MODE}" in
  --help|-h) show_help ;;
  --info) show_info ;;
  --inputs) show_inputs ;;
  --checklist) show_checklist ;;
  --template)
    OUT_FILE="${2:-input-template.json}"
    if command -v python >/dev/null 2>&1; then python "${SCRIPT_DIR}/run_skill.py" --template "${OUT_FILE}"; else node "${SCRIPT_DIR}/validate_skill.js" --template "${OUT_FILE}"; fi
    ;;
  --validate)
    IN_FILE="${2:?Missing input JSON file path}"
    if command -v python >/dev/null 2>&1; then python "${SCRIPT_DIR}/run_skill.py" --validate "${IN_FILE}"; else node "${SCRIPT_DIR}/validate_skill.js" --validate "${IN_FILE}"; fi
    ;;
  --install)
    TARGET_DIR="${2:-.agents/skills/${SKILL_SLUG}}"
    git clone "${REPO_URL}" "${TARGET_DIR}"
    ;;
  *)
    show_help
    exit 1
    ;;
esac
