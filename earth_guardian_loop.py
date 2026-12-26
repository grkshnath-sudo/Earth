import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from build_owner_digest import build_digest

ROOT = Path(__file__).resolve().parent
LOCK_FILE = ROOT / ".earth_guardian.lock"
STATE_FILE = ROOT / "earth_guardian_state.json"
BHAIRAV_DIR = ROOT / "Bhairav"
OUTBOX_FILE = BHAIRAV_DIR / "outbox_from_earth.json"
ALERT_QUEUE = BHAIRAV_DIR / "telegram_alert_queue.json"
CANDIDATES_DIR = ROOT / "Brhmaa" / "candidates"

INTERVAL_SEC = int(os.environ.get("EARTH_BG_INTERVAL", "900"))  # 15 min default


def acquire_lock() -> bool:
    if LOCK_FILE.exists():
        try:
            pid = int(LOCK_FILE.read_text().strip())
            os.kill(pid, 0)
            return False
        except Exception:
            LOCK_FILE.unlink(missing_ok=True)
    LOCK_FILE.write_text(str(os.getpid()))
    return True


def check_bhairav_and_brhmaa(digest: dict) -> dict:
    issues = []
    for req in ("Earth_main.py", "Bhairav/guard_router.py", "Bhutnath/gateway.py"):
        if not (ROOT / req).exists():
            issues.append(f"missing_core:{req}")

    candidate_count = 0
    if CANDIDATES_DIR.exists():
        candidate_count = sum(1 for p in CANDIDATES_DIR.rglob("*.py"))

    directive = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "from": "Earth",
        "to": "Bhairav",
        "mode": "autonomous_safe_cycle",
        "brhmaa_policy": "proposal_only_no_direct_edit",
        "quarantined_candidate_py_files": candidate_count,
        "issues": issues,
        "next_step": digest.get("state", {}).get("next_step"),
    }
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
    OUTBOX_FILE.write_text(json.dumps(directive, ensure_ascii=False, indent=2), encoding="utf-8")

    # Telegram alert ONLY when intervention/approval is genuinely needed
    if issues:
        alerts = []
        if ALERT_QUEUE.exists():
            try:
                alerts = json.loads(ALERT_QUEUE.read_text(encoding="utf-8"))
            except Exception:
                alerts = []
        alerts.append({"ts": directive["ts"], "level": "approval_needed", "issues": issues})
        ALERT_QUEUE.write_text(json.dumps(alerts[-20:], ensure_ascii=False, indent=2), encoding="utf-8")

    return directive



PAUSE_FLAG = BHAIRAV_DIR / "pause_guardian.flag"

def _heavy_allowed() -> bool:
    if PAUSE_FLAG.exists():
        return False
    try:
        from battery_guard import is_heavy_work_allowed
        return is_heavy_work_allowed(20)
    except Exception:
        return True

def run_loop():
    if not acquire_lock():
        print("Guardian already running.")
        return
    try:
        while True:
            digest = build_digest()
            if _heavy_allowed():
                directive = check_bhairav_and_brhmaa(digest)
            else:
                directive = {'issues': [], 'quarantined_candidate_py_files': 0, 'paused_or_low_battery': True}
            summary = {
                "last_run": datetime.now(timezone.utc).isoformat(),
                "checksum": digest.get("source_checksum"),
                "issues": directive["issues"],
                "quarantined_candidates": directive["quarantined_candidate_py_files"],
            }
            STATE_FILE.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            print("CYCLE_OK:", summary)
            time.sleep(INTERVAL_SEC)
    finally:
        LOCK_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    run_loop()
