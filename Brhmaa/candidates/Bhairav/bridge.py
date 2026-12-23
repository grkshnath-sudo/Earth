# BRHMAA_CANDIDATE ts=2026-12-23T14:33:58 feedback="{'status': 'completed_khushi', 'sandbox': {'ok': True, 'file': 'Bhairav/bridge.p"
import json, time
from pathlib import Path
from Bhairav.guard_router import (
    backup_status,
    fail_file_stop_and_alert,
    khushi_alert,
    request_initial_project_backup,
    restore_from_backup_approved_by_earth,
    route_event,
    send_retry_to_brhmaa_approved_by_earth,
    take_project_backup_approved_by_earth,
)

HERE = Path(__file__).resolve().parent
OUTBOX = HERE / "outbox_from_brhmaa.json"
DECISIONS = HERE / "decisions_log.json"

def read_brhmaa_outbox() -> dict:
    if not OUTBOX.exists():
        return {}
    try:
        return json.loads(OUTBOX.read_text(encoding="utf-8"))
    except Exception:
        return {}

def earth_fail_needs_approval_prompt(rel_file: str, reason: str) -> str:
    fail_file_stop_and_alert(rel_file, reason)
    return f"'{rel_file}' fail aur stop hai ({reason[:90]}). Backup restore ya Brhmaa retry: haan/na?"

def forward_decision_from_earth_main(file_rel: str, decision: str, action: str = "retry") -> dict:
    d = decision.strip().lower()
    approved = d in ("haan", "ha", "yes", "ok", "y")
    if action == "initial_backup":
        res = take_project_backup_approved_by_earth(approved)
    elif action == "restore_backup":
        res = restore_from_backup_approved_by_earth(file_rel, approved)
    else:
        from Brhmaa.brahma_core import record_approval
        res = record_approval(file_rel, decision)
        if approved:
            send_retry_to_brhmaa_approved_by_earth(file_rel, True, "Earth approved retry")
    log = []
    if DECISIONS.exists():
        try:
            log = json.loads(DECISIONS.read_text(encoding="utf-8"))
        except Exception:
            log = []
    log.append({"ts": int(time.time()), "file": file_rel, "action": action, "decision": decision, "result": res})
    DECISIONS.write_text(json.dumps(log[-60:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    route_event("Bhairav", "Brhmaa", "earth_decision", {"file": file_rel, "action": action, "decision": decision})
    return res

def check_backup_gate() -> dict:
    st = backup_status()
    if not st["has_backup_folder"]:
        request_initial_project_backup()
    return st

def send_khushi_alert(file_rel: str, note: str = "verified") -> dict:
    return khushi_alert(file_rel, note)

# BHAIRAV_PIPELINE_SYNC_V1
def sync_earth_verdict_to_pipeline(rel_file: str, decision: str, khushi: bool = False) -> None:
    p = Path(__file__).resolve().parent.parent / "Brhmaa" / "pipeline_state.json"
    if not p.exists():
        return
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    st["last_verdict"] = "khushi_alert" if khushi else decision
    st["updated_at"] = str(int(time.time()))
    p.write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
