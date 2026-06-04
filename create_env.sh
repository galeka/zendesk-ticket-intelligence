#!/usr/bin/env bash
# ============================================================
#  AI Ticket Summarizer: Environment Setup – Mac / Linux
#  Equivalent dari create_env.ps1 untuk pengguna Windows
# ============================================================
set -e

CYAN='\033[0;36m'; YELLOW='\033[1;33m'; GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'; BOLD='\033[1m'

echo ""
echo -e "${CYAN}${BOLD}== AI Ticket Summarizer: Environment Setup ==${NC}"
echo ""

# ── Cek Python ───────────────────────────────────────────────
PYTHON_BIN=""
for cmd in python3 python; do
  if command -v "$cmd" &>/dev/null; then
    ver=$("$cmd" --version 2>&1 | awk '{print $2}')
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    if [[ "$major" -ge 3 ]] && [[ "$minor" -ge 8 ]]; then
      PYTHON_BIN="$cmd"
      break
    fi
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  echo -e "${RED}[ERROR]${NC} Python 3.8+ tidak ditemukan di PATH."
  echo "Install Python dari https://python.org atau via Homebrew:"
  echo "  brew install python"
  exit 1
fi

echo -e "${GREEN}[OK]${NC}   Python ditemukan: $("$PYTHON_BIN" --version)"

# ── Buat venv ────────────────────────────────────────────────
if [[ ! -d "venv" ]]; then
  echo -e "${YELLOW}[INFO]${NC} Membuat virtual environment..."
  "$PYTHON_BIN" -m venv venv
else
  echo -e "${YELLOW}[INFO]${NC} Virtual environment sudah ada. Lewati pembuatan venv."
fi

# ── Aktifkan venv ─────────────────────────────────────────────
echo -e "${YELLOW}[INFO]${NC} Mengaktifkan virtual environment..."
# shellcheck disable=SC1091
source venv/bin/activate

# ── Upgrade pip ───────────────────────────────────────────────
echo -e "${YELLOW}[INFO]${NC} Upgrade pip..."
python -m pip install --upgrade pip --quiet

# ── Install dependencies ──────────────────────────────────────
if [[ -f "requirements.txt" ]]; then
  echo -e "${YELLOW}[INFO]${NC} Menginstall dependency dari requirements.txt..."
  pip install -r requirements.txt
else
  echo -e "${RED}[WARN]${NC}  requirements.txt tidak ditemukan. Dependency belum terinstall."
fi

echo ""
echo -e "${GREEN}${BOLD}Setup selesai.${NC}"
echo -e "Jalankan pipeline dengan: ${CYAN}./run_weekly_pipeline.sh${NC}"
echo ""
