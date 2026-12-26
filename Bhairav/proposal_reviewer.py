import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BHAIRAV_DIR = ROOT / "Bhairav"
OUTBOX = BHAIRAV_DIR / "outbox_from_brhmaa.json"
FEEDBACK_FILE = BHAIRAV_DIR / "feedback_from_bhairav.json"
EARTH_REPORT = BHAIRAV_DIR / "bhairav_to_earth_report.json"
ALERT_QUEUE = BHAIRAV_DIR / "telegram_alert_queue.json"
BACKUP_DIR = ROOT / "neon_backup" / "proposal_approvals"


def _load_list(path: Path) -> list:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _queue_earth_alert(level: str, target: str, reason: str) -> None:
    alerts = _load_list(ALERT_QUEUE)
    alerts.append(
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "target": target,
            "reason": reason,
        }
    )
    ALERT_QUEUE.write_text(json.dumps(alerts[-30:], ensure_ascii=False, indent=2), encoding="utf-8")



def _write_joy_signal(target: str, backup_dir: str) -> None:
    joy = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": "bhairav_approval_joy",
        "guardian": "Bhairav",
        "target": target,
        "backup_dir": backup_dir,
        "notify": ["Earth", "Brhmaa"],
        "message": f"Bhairav ko {target} pasand aaya; Brhmaa agli file ka proposal bhej sakta hai.",
    }
    (BHAIRAV_DIR / "approval_joy_event.json").write_text(
        json.dumps(joy, ensure_ascii=False, indent=2), encoding="utf-8"
    )

def _write_earth_report(payload: dict) -> None:
    EARTH_REPORT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def list_pending() -> None:
    items = _load_list(OUTBOX)
    pending = [p for p in items if p.get("status") in ("proposed", "failed_validation")]
    print(json.dumps(pending, ensure_ascii=False, indent=2))


def reject_target(target: str, reason: str) -> None:
    items = _load_list(OUTBOX)
    match = next(
        (p for p in reversed(items) if p.get("target") == target and p.get("status") in ("proposed", "failed_validation")),
        None,
    )
    if not match:
        print(f"NO_PENDING_PROPOSAL: {target}")
        return

    match["status"] = "rejected_by_bhairav"
    match["reject_reason"] = reason
    match["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    OUTBOX.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    fb = _load_list(FEEDBACK_FILE)
    fb.append(
        {
            "ts": match["reviewed_at"],
            "target": target,
            "from": "Bhairav",
            "reason": reason,
            "needs_rework": True,
        }
    )
    FEEDBACK_FILE.write_text(json.dumps(fb[-30:], ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "ts": match["reviewed_at"],
        "guardian": "Bhairav",
        "decision": "rejected_returned_to_brhmaa",
        "target": target,
        "reason": reason,
        "earth_message": f"Bhairav ne {target} ka proposal roka aur sudhar ke liye Brhmaa ko wapas bheja: {reason}",
    }
    _write_earth_report(report)
    _queue_earth_alert("approval_needed", target, reason)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def approve_target(target: str) -> None:
    items = _load_list(OUTBOX)
    match = next(
        (p for p in reversed(items) if p.get("target") == target and p.get("status") == "proposed"),
        None,
    )
    if not match:
        print(f"NO_PENDING_PROPOSAL: {target}")
        return
    if not match.get("compile_ok"):
        reject_target(target, f"compile_check_failed:{match.get('compile_msg')}")
        return

    cand_path = ROOT / match["candidate_path"]
    dest_path = ROOT / target
    if not cand_path.exists():
        reject_target(target, f"missing_candidate:{cand_path}")
        return

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if dest_path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        shutil.copy2(dest_path, BACKUP_DIR / f"{dest_path.name}.{stamp}.bak")

    shutil.copy2(cand_path, dest_path)
    match["status"] = "approved_and_applied"
    match["approved_at"] = datetime.now(timezone.utc).isoformat()
    OUTBOX.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "ts": match["approved_at"],
        "guardian": "Bhairav",
        "decision": "explained_to_earth_and_applied",
        "target": target,
        "backup_dir": str(BACKUP_DIR.relative_to(ROOT)),
        "earth_message": f"Bhairav ne backup ke saath {target} ko Earth mein sthapit kiya.",
    }
    _write_earth_report(report)
    _write_joy_signal(target, str(BACKUP_DIR.relative_to(ROOT)))
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--approve", type=str, default="")
    ap.add_argument("--reject", type=str, default="")
    ap.add_argument("--reason", type=str, default="needs_better_quality")
    ap.add_argument("--ack-alerts", action="store_true")
    args = ap.parse_args()
    if args.ack_alerts:
        ALERT_QUEUE.write_text("[]\n", encoding="utf-8")
        print("ALERTS_ACKED")
        return
    if args.approve:
        approve_target(args.approve)
    elif args.reject:
        reject_target(args.reject, args.reason)
    else:
        list_pending()


if __name__ == "__main__":
    main()
