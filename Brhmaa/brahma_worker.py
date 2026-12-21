import json, signal, time
from pathlib import Path
from Brhmaa.proposal_engine import record_study_note

ROOT = Path(__file__).resolve().parents[1]
STOP_FLAG = ROOT / ".run_logs/stop.flag"
QUEUE_FILE = ROOT / "Brhmaa/approvals_queue.json"
RUNNING = True

def _stop(signum, frame):
    global RUNNING
    RUNNING = False

signal.signal(signal.SIGTERM, _stop)
signal.signal(signal.SIGINT, _stop)

def step_once() -> dict:
    note = record_study_note("Python & Termux resilience", "Non-blocking study without waiting on Bhairav approval")
    q = {"pending": [], "approved": [], "deferred_naa": []}
    if QUEUE_FILE.exists():
        try:
            q = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    if q.get("pending"):
        return {"ts": int(time.time()), "state": "studying_awaiting_bhairav", "pending_count": len(q["pending"]), "study_id": note["ts"]}
    return {"ts": int(time.time()), "state": "studying_idle_bounded", "approved_count": len(q.get("approved", [])), "study_id": note["ts"]}

def run_loop(max_cycles: int = 3, sleep_sec: int = 2):
    out = []
    for _ in range(max_cycles):
        if not RUNNING or STOP_FLAG.exists():
            break
        out.append(step_once())
        time.sleep(sleep_sec)
    return out

if __name__ == "__main__":
    print(json.dumps(run_loop(max_cycles=1, sleep_sec=0), ensure_ascii=False))
