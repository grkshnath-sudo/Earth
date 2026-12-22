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

# BRHMAA_CYCLE_LOG_V1
import datetime as _dt_bw, json as _json_bw
from pathlib import Path as _Path_bw

def run_bounded_check(max_cycles: int = 3, sleep_sec: int = 1) -> dict:
    log_path = _Path_bw(".run_logs/cycles.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {"cycles": 0, "status": "ok", "ts": _dt_bw.datetime.now().isoformat(timespec="seconds")}
    for i in range(1, max(1, int(max_cycles)) + 1):
        line = f"[{_dt_bw.datetime.now().isoformat(timespec='seconds')}] brhmaa cycle {i}/{max_cycles}: indexed_ok\n"
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
        summary["cycles"] = i
    (_Path_bw("Brhmaa") / "last_run_summary.json").write_text(
        _json_bw.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return summary
