#!/usr/bin/env bash
# AI Ticket Pipeline - Monthly Run (macOS / Linux)
#
# Usage:
#   ./run_monthly_pipeline.sh                  # previous calendar month
#   ./run_monthly_pipeline.sh 2026 4           # specific month (April 2026)
#   ./run_monthly_pipeline.sh 2026 4 skip_ai   # aggregate only, no OpenAI call
#   ./run_monthly_pipeline.sh help

set -e

# ── move to script directory (portable) ──────────────────────────────────────
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

mkdir -p logs
RUN_TS="$(date +%Y%m%d_%H%M%S)"
LOG_FILE="logs/monthly_pipeline_${RUN_TS}.log"

# ── help ─────────────────────────────────────────────────────────────────────
if [[ "${1:-}" == "help" || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  cat <<EOF
Usage:
  ./run_monthly_pipeline.sh                       (previous calendar month)
  ./run_monthly_pipeline.sh YYYY MM               (specific month, e.g. 2026 4)
  ./run_monthly_pipeline.sh YYYY MM skip_ai       (skip AI call, only aggregates)

Outputs (in outputs/):
  monthly_performance_report_YYYY-MM.md
  monthly_performance_report_YYYY-MM.json
  monthly_recommendations_YYYY-MM.csv
  monthly_aggregates_YYYY-MM.json
  monthly_clevel_report_YYYY-MM.html
EOF
  exit 0
fi

# ── prerequisites ────────────────────────────────────────────────────────────
if [[ ! -f ".env" ]]; then
  echo "[ERROR] File .env tidak ditemukan di root project."
  echo "Buat .env dan isi credential OpenAI (dan Zendesk jika perlu)."
  exit 1
fi

# ── activate venv if present (optional on mac) ───────────────────────────────
if [[ -f "venv/bin/activate" ]]; then
  echo "Activating virtual environment..."
  # shellcheck disable=SC1091
  source venv/bin/activate
elif [[ -f ".venv/bin/activate" ]]; then
  echo "Activating .venv..."
  # shellcheck disable=SC1091
  source .venv/bin/activate
else
  echo "[INFO] No venv found, using system python."
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"

# ── default = previous calendar month ────────────────────────────────────────
ARG_YEAR="${1:-}"
ARG_MONTH="${2:-}"
ARG_FLAG="${3:-}"

if [[ -z "$ARG_YEAR" ]]; then
  # Previous calendar month, cross-platform (BSD date on macOS, GNU date on Linux)
  if date -v-1m +%Y >/dev/null 2>&1; then
    TARGET_YEAR="$(date -v-1m +%Y)"
    TARGET_MONTH="$(date -v-1m +%-m)"
  else
    TARGET_YEAR="$(date -d 'last month' +%Y)"
    TARGET_MONTH="$(date -d 'last month' +%-m)"
  fi
else
  TARGET_YEAR="$ARG_YEAR"
  TARGET_MONTH="$ARG_MONTH"
fi

if [[ -z "$TARGET_MONTH" ]]; then
  echo "[ERROR] Month argument tidak diberikan. Usage: ./run_monthly_pipeline.sh YYYY MM"
  exit 1
fi

EXTRA_ARGS=""
if [[ "$ARG_FLAG" == "skip_ai" || "$ARG_FLAG" == "nofetch_ai" ]]; then
  EXTRA_ARGS="--skip-ai"
fi

{
  echo "=============================================="
  echo "AI Ticket Pipeline Monthly Run - $(date)"
  echo "Working directory: $(pwd)"
  echo "Target year  : $TARGET_YEAR"
  echo "Target month : $TARGET_MONTH"
  echo "Extra args   : $EXTRA_ARGS"
  echo "=============================================="
} | tee -a "$LOG_FILE"

echo
echo "Running Monthly AI Ticket Pipeline..."

set +e
"$PYTHON_BIN" -m src.run_monthly_pipeline \
  --year "$TARGET_YEAR" \
  --month "$TARGET_MONTH" \
  $EXTRA_ARGS 2>&1 | tee -a "$LOG_FILE"
PIPE_RC=${PIPESTATUS[0]}
set -e

if [[ $PIPE_RC -ne 0 ]]; then
  echo
  echo "[ERROR] Monthly pipeline gagal. Cek detail di $LOG_FILE."
  exit "$PIPE_RC"
fi

echo
echo "Monthly pipeline completed successfully."
echo "Output files tersedia di folder outputs (suffix YYYY-MM)."
echo "Detail log tersimpan di: $LOG_FILE"
