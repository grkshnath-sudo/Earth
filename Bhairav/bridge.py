import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HERE = Path(__file__).resolve().parent
OUTBOX = HERE / "outbox_from_brhmaa.json"
DECISIONS = HERE / "decisions_log.json"

from Bhairav.guard_router import backup_status, route_event

def read_brhmaa_outbox() -> dict:
    if not OUTBOX.exists():
        return {}
    try:
        return json.loads(OUTBOX.read_text(encoding="utf-8"))
    except Exception:
        return {}

def forward_decision_from_earth_main(file_rel: str, decision: str) -> dict:
    from Brhmaa.brahma_core import record_approval
    res = record_approval(file_rel, decision)
    log = []
    if DECISIONS.exists():
        try:
            log = json.loads(DECISIONS.read_text(encoding="utf-8"))
        except Exception:
            log = []
    log.append({"ts": int(time.time()), "file": file_rel, "decision": decision, "result": res.get("status")})
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    DECISIONS.write_text(json.dumps(log[-50:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    route_event("Bhairav", "Brhmaa", "earth_decision", {"file": file_rel, "decision": decision})
    return res

def send_khushi_alert(file_rel: str, note: str = "verified") -> dict:
    route_event("Bhairav", "Earth", "khushi_alert", {"file": file_rel, "note": note})
    return route_event("Bhairav", "Brhmaa", "khushi_alert", {"file": file_rel, "note": note})

def check_backup_gate() -> dict:
    return backup_status()
