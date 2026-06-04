#!/usr/bin/env bash
# AI Ticket Pipeline - Weekly Run (macOS / Linux)
#
# Usage:
#   ./run_weekly_pipeline.sh             # fetch mode (default)
#   ./run_weekly_pipeline.sh fetch       # fetch mode
#   ./run_weekly_pipeline.sh nofetch     # skip Zendesk fetch, use existing data
#   ./run_weekly_pipeline.sh help        # show usage

set -e

# ── move to script directory (portable) ──────────────────────────────────────
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

mkdir -p logs
RUN_TS="$(date +%Y%m%d_%H%M%S)"
LOG_FILE="logs/pipeline_${RUN_TS}.log"

MODE="${1:-fetch}"
MODE_LC="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]')"
case "$MODE_LC" in
  help|-h|--help)
    cat <<EOF
Usage:
  ./run_weekly_pipeline.sh                 (fetch mode, default)
  ./run_weekly_pipeline.sh fetch           (fetch from Zendesk then run pipeline)
  ./run_weekly_pipeline.sh nofetch         (skip fetch, use existing outputs/)

Environment variables:
  FETCH_YEAR     Year to fetch from Zendesk (default: current year)

Outputs (in outputs/):
  zendesk_tickets_YYYYweekWW.csv
  clean_tickets_YYYYweekWW.csv
  analyzed_tickets_YYYYweekWW.csv
  ticket_clusters_YYYYweekWW.csv
  root_cause_analysis_YYYYweekWW.{csv,md}
  country_summary_YYYYweekWW.csv
  country_findings_YYYYweekWW.csv
  country_analysis_YYYYweekWW.{md,json}
  clevel_country_report_YYYYweekWW.html
  weekly_insight_report_YYYYweekWW.{md,json}
  weekly_recommendations_YYYYweekWW.csv
  clevel_report_YYYYweekWW.html
EOF
    exit 0
    ;;
  fetch|nofetch) ;;
  *)
    echo "[ERROR] Unknown mode: $MODE"
    echo "Try: ./run_weekly_pipeline.sh help"
    exit 1
    ;;
esac

# ── prerequisites ────────────────────────────────────────────────────────────
if [[ ! -f ".env" ]]; then
  echo "[ERROR] File .env tidak ditemukan di root project."
  echo "Buat .env dan isi credential Zendesk/OpenAI terlebih dahulu."
  exit 1
fi

# ── activate venv if present ─────────────────────────────────────────────────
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

# ── compute ISO year + ISO week (works on macOS BSD date and GNU date) ──────
YEAR="$(date +%G)"
WEEK="$(date +%V)"

# strip leading zero for arg, but keep zero-padded suffix
WEEK_NUM=$((10#$WEEK))

# ── fetch year default ──────────────────────────────────────────────────────
FETCH_YEAR="${FETCH_YEAR:-$YEAR}"

PIPELINE_SUFFIX="${YEAR}week${WEEK}"
export PIPELINE_SUFFIX

{
  echo "=============================================="
  echo "AI Ticket Pipeline Run - $(date)"
  echo "Working directory: $(pwd)"
  echo "Pipeline mode    : $MODE"
  echo "Pipeline suffix  : $PIPELINE_SUFFIX"
  echo "Fetch year       : $FETCH_YEAR"
  echo "=============================================="
} | tee -a "$LOG_FILE"

echo
echo "Running AI Ticket Pipeline..."

set +e
if [[ "$MODE_LC" == "nofetch" ]]; then
  "$PYTHON_BIN" -m src.run_weekly_pipeline \
    --year "$YEAR" --week "$WEEK_NUM" --skip-fetch 2>&1 | tee -a "$LOG_FILE"
  PIPE_RC=${PIPESTATUS[0]}
else
  "$PYTHON_BIN" -m src.run_weekly_pipeline \
    --year "$YEAR" --week "$WEEK_NUM" --fetch-year "$FETCH_YEAR" 2>&1 | tee -a "$LOG_FILE"
  PIPE_RC=${PIPESTATUS[0]}
fi
set -e

if [[ $PIPE_RC -ne 0 ]]; then
  echo
  echo "[ERROR] Pipeline gagal. Cek detail di $LOG_FILE."
  exit "$PIPE_RC"
fi

echo
echo "Pipeline completed successfully."
echo "Output files tersedia di folder outputs."
echo "Detail log tersimpan di: $LOG_FILE"
