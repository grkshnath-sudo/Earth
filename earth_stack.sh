#!/data/data/com.termux/files/usr/bin/bash
set -e

ROOT="$HOME/Earth"
cd "$ROOT"
mkdir -p "$ROOT/neon_backup"

GUARDIAN_LOG="$ROOT/neon_backup/guardian.log"
POSTMAN_LOG="$ROOT/neon_backup/postman.log"

start_all() {
  echo "Earth stack start ho raha hai..."
  termux-wake-lock 2>/dev/null || true

  # 1. Guardian loop (Earth -> Bhairav -> Brhmaa digest check)
  if ! pgrep -f "earth_guardian_loop.py" >/dev/null 2>&1; then
    EARTH_BG_INTERVAL=900 nohup python3 -u "$ROOT/earth_guardian_loop.py" < /dev/null > "$GUARDIAN_LOG" 2>&1 &
    echo "Guardian start ho gaya (background)."
  else
    echo "Guardian pehle se chal raha hai."
  fi

  # 2. Telegram postman (courier only)
  if [ -f "$ROOT/telegram_postman.py" ]; then
    if ! pgrep -f "telegram_postman.py" >/dev/null 2>&1; then
      nohup python3 -u "$ROOT/telegram_postman.py" < /dev/null > "$POSTMAN_LOG" 2>&1 &
      echo "Telegram postman start ho gaya (background)."
    else
      echo "Telegram postman pehle se chal raha hai."
    fi
  fi

  sleep 2
  status_all
}

stop_all() {
  echo "Earth stack band ho raha hai..."
  pkill -f "earth_guardian_loop.py" 2>/dev/null || true
  pkill -f "telegram_postman.py" 2>/dev/null || true
  rm -f "$ROOT/.earth_guardian.lock"
  termux-wake-unlock 2>/dev/null || true
  echo "Sab kuch cleanly band ho gaya."
}

status_all() {
  echo "--- Earth Stack Status ---"
  pgrep -af "earth_guardian_loop.py" || echo "Guardian: BAND"
  pgrep -af "telegram_postman.py" || echo "Postman: BAND"
  if [ -f "$ROOT/earth_guardian_state.json" ]; then
    echo "Guardian state:"
    cat "$ROOT/earth_guardian_state.json"
  fi
}

case "${1:-status}" in
  start) start_all ;;
  stop) stop_all ;;
  status) status_all ;;
  *) echo "Use: ./earth_stack.sh {start|stop|status}" ;;
esac
