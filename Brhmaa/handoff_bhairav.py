import json, time
from pathlib import Path

BHAIRAV_DIR = Path(__file__).resolve().parents[1] / "Bhairav"
OUTBOX = BHAIRAV_DIR / "outbox_from_brhmaa.json"

def send_proposal_to_bhairav(proposal: dict) -> Path:
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"ts": int(time.time()), "kind": "proposal", "proposal": proposal}
    OUTBOX.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OUTBOX

def send_khushi_alert(file_rel: str, check_result: dict) -> Path:
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"ts": int(time.time()), "kind": "khushi_alert", "file": file_rel, "sandbox": check_result}
    OUTBOX.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OUTBOX

def send_fail_report_to_bhairav(file_rel: str, reason: str) -> Path:
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"ts": int(time.time()), "kind": "fail_needs_approval", "file": file_rel, "reason": reason[:240]}
    OUTBOX.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OUTBOX
