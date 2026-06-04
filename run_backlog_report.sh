#!/usr/bin/env bash
# ============================================================
#  Backlog & Aging Ticket Report – Mac / Linux
#  Advance.AI | Zendesk Weekly Statistics
#
#  Usage (non-interactive):
#    ./run_backlog_report.sh                  # interactive menu
#    ./run_backlog_report.sh sample           # data sampel
#    ./run_backlog_report.sh existing         # data CSV existing
#    ./run_backlog_report.sh fetch            # tarik dari Zendesk
#
#  Dengan tanggal custom:
#    ./run_backlog_report.sh sample  2026-04-25 2026-05-01
#    ./run_backlog_report.sh fetch   2026-04-25 2026-05-01
# ============================================================
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# ── Colours ──────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

# ── Banner ───────────────────────────────────────────────────
print_banner() {
  echo ""
  echo -e "${BLUE}╔══════════════════════════════════════════════════╗${NC}"
  echo -e "${BLUE}║${NC}  ${BOLD}Backlog & Aging Ticket Report${NC}                    ${BLUE}║${NC}"
  echo -e "${BLUE}║${NC}  Advance.AI · Zendesk Weekly Statistics          ${BLUE}║${NC}"
  echo -e "${BLUE}╚══════════════════════════════════════════════════╝${NC}"
  echo ""
}

# ── Python detection ─────────────────────────────────────────
detect_python() {
  for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
      ver=$("$cmd" --version 2>&1 | awk '{print $2}')
      major=$(echo "$ver" | cut -d. -f1)
      minor=$(echo "$ver" | cut -d. -f2)
      if [[ "$major" -ge 3 ]] && [[ "$minor" -ge 8 ]]; then
        echo "$cmd"
        return 0
      fi
    fi
  done
  echo ""
}

# ── venv activation ──────────────────────────────────────────
activate_venv() {
  if [[ -f "venv/bin/activate" ]]; then
    echo -e "${CYAN}[INFO]${NC} Aktivasi virtual environment (venv)..."
    # shellcheck disable=SC1091
    source venv/bin/activate
  elif [[ -f ".venv/bin/activate" ]]; then
    echo -e "${CYAN}[INFO]${NC} Aktivasi virtual environment (.venv)..."
    # shellcheck disable=SC1091
    source .venv/bin/activate
  fi
}

# ── Check .env for fetch mode ────────────────────────────────
check_env_file() {
  if [[ ! -f ".env" ]]; then
    echo -e "${RED}[ERROR]${NC} File .env tidak ditemukan."
    echo ""
    echo "Buat file .env di root project dengan isi:"
    echo "  ZENDESK_SUBDOMAIN=your-subdomain"
    echo "  ZENDESK_USER_EMAIL=your@email.com"
    echo "  ZENDESK_API_TOKEN=your_api_token"
    echo ""
    exit 1
  fi

  local missing=0
  for key in ZENDESK_SUBDOMAIN ZENDESK_USER_EMAIL ZENDESK_API_TOKEN; do
    if ! grep -q "^${key}=" .env 2>/dev/null; then
      echo -e "${YELLOW}[WARN]${NC}  ${key} tidak ditemukan di .env"
      missing=$((missing+1))
    fi
  done

  if [[ $missing -gt 0 ]]; then
    echo -e "${YELLOW}[WARN]${NC}  Lengkapi .env sebelum menggunakan mode fetch."
    echo ""
  fi
}

# ── Run report ───────────────────────────────────────────────
run_report() {
  local mode="$1"
  local start_date="$2"
  local end_date="$3"

  PYTHON_BIN="$(detect_python)"
  if [[ -z "$PYTHON_BIN" ]]; then
    echo -e "${RED}[ERROR]${NC} Python 3.8+ tidak ditemukan."
    echo "Install Python dari https://python.org"
    exit 1
  fi

  activate_venv
  PYTHON_BIN="$(detect_python)"  # recheck after venv

  echo -e "${CYAN}[INFO]${NC} Python: $("$PYTHON_BIN" --version)"
  echo ""

  # Build command
  CMD=("$PYTHON_BIN" generate_backlog_report.py --mode "$mode")

  if [[ -n "$start_date" ]]; then
    CMD+=(--start-date "$start_date")
  fi
  if [[ -n "$end_date" ]]; then
    CMD+=(--end-date "$end_date")
  fi

  # Make sure logs dir exists
  mkdir -p logs
  LOG_FILE="logs/backlog_report_$(date +%Y%m%d_%H%M%S).log"

  echo -e "${CYAN}[INFO]${NC} Menjalankan: ${CMD[*]}"
  echo ""

  set +e
  "${CMD[@]}" 2>&1 | tee "$LOG_FILE"
  EXIT_CODE=${PIPESTATUS[0]}
  set -e

  echo ""
  if [[ $EXIT_CODE -eq 0 ]]; then
    echo -e "${GREEN}[OK]${NC}   Report berhasil dibuat. Cek folder ${BOLD}outputs/${NC}"
    echo -e "${CYAN}[LOG]${NC}  Log tersimpan di: $LOG_FILE"

    # Auto-open HTML in default browser
    LATEST_HTML=$(ls -t outputs/backlog_report_*.html 2>/dev/null | head -1)
    if [[ -n "$LATEST_HTML" ]]; then
      echo ""
      read -rp "Buka laporan di browser? [Y/n]: " OPEN_IT
      OPEN_IT="${OPEN_IT:-Y}"
      OPEN_IT="$(echo "$OPEN_IT" | tr '[:lower:]' '[:upper:]')"
      if [[ "$OPEN_IT" == "Y" ]]; then
        if command -v open &>/dev/null; then
          open "$LATEST_HTML"
        elif command -v xdg-open &>/dev/null; then
          xdg-open "$LATEST_HTML"
        fi
      fi
    fi
  else
    echo -e "${RED}[ERROR]${NC} Script gagal (exit code: $EXIT_CODE)"
    echo "Cek detail di: $LOG_FILE"
    exit "$EXIT_CODE"
  fi
}

# ── Interactive menu ─────────────────────────────────────────
interactive_menu() {
  echo -e "${BOLD}Pilih sumber data:${NC}"
  echo ""
  echo -e "  ${CYAN}1${NC}) ${BOLD}Sample Data${NC}    – data contoh bawaan (tidak perlu file/API)"
  echo -e "  ${CYAN}2${NC}) ${BOLD}Existing CSV${NC}   – pakai CSV tiket yang sudah ada di project"
  echo -e "  ${CYAN}3${NC}) ${BOLD}Fetch Zendesk${NC}  – tarik data live dari Zendesk API"
  echo ""
  read -rp "Pilihan [1/2/3]: " CHOICE

  case "$CHOICE" in
    1) MODE="sample" ;;
    2) MODE="existing" ;;
    3) MODE="fetch" ; check_env_file ;;
    *)
      echo -e "${RED}[ERROR]${NC} Pilihan tidak valid."
      exit 1
      ;;
  esac

  echo ""
  echo -e "${BOLD}Periode laporan:${NC}"
  echo -e "  Kosongkan untuk default (7 hari terakhir)"
  echo ""
  read -rp "Start date (YYYY-MM-DD) [Enter=auto]: " START_DATE
  read -rp "End date   (YYYY-MM-DD) [Enter=hari ini]: " END_DATE
  echo ""

  run_report "$MODE" "$START_DATE" "$END_DATE"
}

# ── Entry point ───────────────────────────────────────────────
print_banner

ARG_MODE="${1:-}"

case "$ARG_MODE" in
  "")
    interactive_menu
    ;;
  sample)
    run_report "sample" "${2:-}" "${3:-}"
    ;;
  existing)
    run_report "existing" "${2:-}" "${3:-}"
    ;;
  fetch)
    check_env_file
    run_report "fetch" "${2:-}" "${3:-}"
    ;;
  help|-h|--help)
    echo "Usage:"
    echo "  ./run_backlog_report.sh                     # interactive menu"
    echo "  ./run_backlog_report.sh sample              # data sampel"
    echo "  ./run_backlog_report.sh existing            # CSV existing"
    echo "  ./run_backlog_report.sh fetch               # fetch Zendesk API"
    echo ""
    echo "Dengan tanggal custom:"
    echo "  ./run_backlog_report.sh sample  2026-04-25 2026-05-01"
    echo "  ./run_backlog_report.sh fetch   2026-04-25 2026-05-01"
    echo ""
    ;;
  *)
    echo -e "${RED}[ERROR]${NC} Mode tidak dikenal: $ARG_MODE"
    echo "Gunakan: sample | existing | fetch | help"
    exit 1
    ;;
esac
