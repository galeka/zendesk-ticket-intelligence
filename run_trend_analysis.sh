#!/usr/bin/env bash
# AI Ticket Pipeline - Trend Analysis (macOS / Linux)
#
# Usage:
#   ./run_trend_analysis.sh                 # weekly + monthly, with AI
#   ./run_trend_analysis.sh weekly          # only weekly
#   ./run_trend_analysis.sh monthly         # only monthly
#   ./run_trend_analysis.sh both            # weekly + monthly (explicit)
#   ./run_trend_analysis.sh both skip_ai    # aggregates only, no AI call
#   ./run_trend_analysis.sh help

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

mkdir -p logs
RUN_TS="$(date +%Y%m%d_%H%M%S)"
LOG_FILE="logs/trend_${RUN_TS}.log"

MODE="${1:-both}"
FLAG="${2:-}"
MODE_LC="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]')"

case "$MODE_LC" in
  help|-h|--help)
    cat <<EOF
Usage:
  ./run_trend_analysis.sh                 (weekly + monthly, with AI)
  ./run_trend_analysis.sh weekly          (only weekly)
  ./run_trend_analysis.sh monthly         (only monthly)
  ./run_trend_analysis.sh both skip_ai    (no AI call, aggregates only)

Outputs (in outputs/, suffix YYYYMMDD):
  weekly_trend_analysis_YYYYMMDD.{md,json,html}
  weekly_trend_aggregates_YYYYMMDD.json
  monthly_trend_analysis_YYYYMMDD.{md,json,html}
  monthly_trend_aggregates_YYYYMMDD.json
EOF
    exit 0
    ;;
  weekly|monthly|both) ;;
  *)
    echo "[ERROR] Unknown mode: $MODE"
    echo "Try: ./run_trend_analysis.sh help"
    exit 1
    ;;
esac

if [[ ! -f ".env" ]]; then
  echo "[ERROR] File .env tidak ditemukan di root project."
  exit 1
fi

if [[ -f "venv/bin/activate" ]]; then
  source venv/bin/activate
elif [[ -f ".venv/bin/activate" ]]; then
  source .venv/bin/activate
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"

GRAN_ARGS=""
case "$MODE_LC" in
  weekly)  GRAN_ARGS="--weekly" ;;
  monthly) GRAN_ARGS="--monthly" ;;
  both)    GRAN_ARGS="--weekly --monthly" ;;
esac

EXTRA_ARGS=""
if [[ "$FLAG" == "skip_ai" || "$FLAG" == "nofetch_ai" ]]; then
  EXTRA_ARGS="--no-ai"
fi

{
  echo "=============================================="
  echo "AI Ticket Trend Analysis - $(date)"
  echo "Mode       : $MODE"
  echo "Extra args : $EXTRA_ARGS"
  echo "=============================================="
} | tee -a "$LOG_FILE"

set +e
"$PYTHON_BIN" -m src.run_trend_analysis $GRAN_ARGS $EXTRA_ARGS 2>&1 | tee -a "$LOG_FILE"
PIPE_RC=${PIPESTATUS[0]}
set -e

if [[ $PIPE_RC -ne 0 ]]; then
  echo
  echo "[ERROR] Trend analysis gagal. Cek $LOG_FILE."
  exit "$PIPE_RC"
fi

echo
echo "Trend analysis completed. Output di folder outputs (suffix YYYYMMDD)."
echo "Log: $LOG_FILE"
